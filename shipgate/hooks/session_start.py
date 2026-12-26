#!/usr/bin/env python3
"""SessionStart hook — hand the session its position before it thinks to ask.

Injects the journal's resume brief as context and records `session-started`. It runs on
every source Claude Code names for the event: `startup`, `resume`, `clear`, `compact` and
`fork`. A `/clear` and a compaction drop the context that held the brief, so they get it
again. One session can therefore hold several `session-started` rows. `journal.py nudge`
reads the newest one: a lead's context line can come again after it (ADR 0022, amendment
B). Nothing else reads them as a window: `journal.py check` selects a session's rows by
their session id, and `stats` counts sessions as a set.
"""

from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _common import (  # noqa: E402
    MAX_BRANCH_LENGTH,
    branch_name,
    append_event,
    current_branch,
    emit,
    likely_journaled,
    read_hook_input,
    resolve_project_or_unreadable,
    run_journal,
    safe_main,
    sidecar_version_note,
    watch_paths,
)

META_STREAM = "shipgate"
# Where an umbrella keeps its nested repos — the same three places `setup` looks.
NESTED_REPO_PARENTS = ("", "source", "packages")
# Where `workspace` puts a git worktree: `.worktrees/<slug>` beside the repos or inside one.
WORKTREES_DIR = ".worktrees"
NESTED_REPO_LIMIT = 64
NESTED_ENTRY_LIMIT = 512  # directory entries examined per parent
HEAD_REF_PREFIX = "ref: refs/heads/"
# A Claude Code session id is a UUID; anything else (absent, empty, odd characters) is not
# passed to `status --session`. The id is the evidence the journal binds the session's own
# stream on, so a strange payload loses that evidence, never the brief.
SESSION_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
# The brief's line limit: BRIEF_LINE_CHARS in scripts/_journal/vocab.py (a test holds
# the two equal).
DETAIL_CHARS = 160
# The most of a settings file's path the unreadable-file line shows: its end.
PATH_CHARS = 96


def _read_first_line(path):
    """The first line of a regular file, or None.

    A checkout is untrusted content: `path` may be a FIFO, a device or a symlink to one,
    and a plain `open()` would block the hook on it. Open non-blocking, refuse anything
    that is not a regular file, read a bounded number of bytes.
    """
    import stat

    fd = None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        raw = os.read(fd, MAX_BRANCH_LENGTH + len(HEAD_REF_PREFIX) + 8)
    except (OSError, ValueError):
        return None
    finally:
        if fd is not None:
            os.close(fd)
    return raw.split(b"\n", 1)[0].decode("utf-8", "replace").strip()


def _within(path, root):
    """True when `path` resolves to somewhere under `root` (symlinks followed)."""
    real_root = os.path.realpath(root)
    return os.path.realpath(path).startswith(real_root.rstrip(os.sep) + os.sep)


def head_branch(git_entry, root):
    """The branch a nested repo's `.git` names, read from its HEAD file — no subprocess.

    `.git` is a directory, or (a worktree, a submodule) a file `gitdir: <path>`, followed
    once and only when it stays under `root`, the session's directory — a checkout must
    not point the hook at files elsewhere on disk. A detached HEAD holds a hash, not a
    `ref:` line, and names no branch; so does anything unreadable, over-long or not a
    regular file. The branch is evidence for journal.py's nested rule: None loses that
    evidence, never the brief.
    """
    git_dir = git_entry
    if os.path.isfile(git_entry):
        line = _read_first_line(git_entry)
        if not line or not line.startswith("gitdir:"):
            return None
        target = line[len("gitdir:"):].strip()
        if not target:
            return None
        git_dir = os.path.join(os.path.dirname(git_entry), target)
        if not _within(git_dir, root):
            return None
    line = _read_first_line(os.path.join(git_dir, "HEAD"))
    if not line or not line.startswith(HEAD_REF_PREFIX):
        return None
    return branch_name(line[len(HEAD_REF_PREFIX):])


def _is_repo(directory):
    """A `.git` entry of its own (directory or `gitdir:` file), never through a symlink."""
    git_entry = os.path.join(directory, ".git")
    return os.path.lexists(git_entry) and not os.path.islink(git_entry)


def _child_dirs(base):
    """Real (unlinked) child directories of `base`, sorted, dot-names and node_modules
    left out, at most NESTED_ENTRY_LIMIT entries examined; [] when unreadable or when
    `base` is itself a symlink (a checkout must not point the scan elsewhere)."""
    if os.path.islink(base):
        return []
    try:
        with os.scandir(base) as entries:
            return sorted(
                os.path.join(base, entry.name)
                for entry in _bounded(entries, NESTED_ENTRY_LIMIT)
                if entry.is_dir(follow_symlinks=False)
                and not entry.name.startswith(".")
                and entry.name != "node_modules"
            )
    except OSError:
        return []


def nested_branches(cwd, own=None):
    """Branches checked out in the nested repos of an umbrella checkout, deduplicated.

    An umbrella holds the real repos one level down (`*/`, `source/*`, `packages/*`);
    its own directory is a plain folder or a repo on a branch that carries no stream.
    A git worktree made by `workspace` sits in `.worktrees/<slug>` beside the repos or
    inside one, so each parent's and each repo's `.worktrees/` is looked into as well.
    Other dot-directories, `node_modules` and symlinked entries are not; the first
    NESTED_ENTRY_LIMIT entries of a directory are examined (sorted among themselves) and
    NESTED_REPO_LIMIT repos read in all, top level first, a repo's worktrees right after
    it, and the scan stops where the reads do. A single repo with no nested `.git` costs
    a few directory scans. Nothing here may raise. The branches are the evidence
    journal.py's nested rule binds on (a stream binds only when exactly one live stream
    matches them, shipgate-hud ADR 0004); failing to read them loses that evidence,
    never the brief.
    """
    if not isinstance(cwd, str):
        return []
    seen = {own} if own else set()
    found = []
    try:
        for directory in _bounded(_nested_repo_dirs(cwd), NESTED_REPO_LIMIT):
            branch = head_branch(os.path.join(directory, ".git"), cwd)
            if branch and branch not in seen:
                seen.add(branch)
                found.append(branch)
    except Exception:  # noqa: BLE001 — lose the evidence, never the brief
        return found
    return found


def _nested_repo_dirs(cwd):
    """Yield each nested repo and worktree directory once, in brief order, lazily — so a
    cap on the consumer bounds the scanning too."""
    visited = set()

    def fresh(directory):
        if directory in visited or not _is_repo(directory):
            return False
        visited.add(directory)
        return True

    for parent in NESTED_REPO_PARENTS:
        base = os.path.join(cwd, parent) if parent else cwd
        for repo in _child_dirs(base):
            if not fresh(repo):
                continue
            yield repo
            for worktree in _child_dirs(os.path.join(repo, WORKTREES_DIR)):
                if fresh(worktree):
                    yield worktree
        for worktree in _child_dirs(os.path.join(base, WORKTREES_DIR)):
            if fresh(worktree):
                yield worktree


def _bounded(iterable, limit):
    for index, item in enumerate(iterable):
        if index >= limit:
            return
        yield item


def _clip(text):
    """`text` on one line and at most DETAIL_CHARS long: the rule of `_clip` in
    scripts/_journal/text.py.

    The failure detail is the journal's stderr, and it can echo the sidecar's `db` path. A
    checkout is untrusted content, so a line break in that path must not add a line under
    the heading of the authoritative position.
    """
    flat = " ".join(text.split())
    return flat if len(flat) <= DETAIL_CHARS else flat[:DETAIL_CHARS - 1] + "…"


def _clip_path(path):
    """`path` on one line, each character that does not print as `?`, and at most
    PATH_CHARS long, its end kept (the file name). A checkout names its directories."""
    flat = "".join(c if c.isprintable() else "?" for c in " ".join(path.split()))
    return flat if len(flat) <= PATH_CHARS else "…" + flat[-(PATH_CHARS - 1):]


def unreadable_notice(path):
    """The one line for a settings file the hooks cannot read (#60, T053). The hooks
    fail open, so the file never blocks a session; the line says what that costs. It
    names the file and never echoes its content."""
    return (
        f"shipgate: the settings file {_clip_path(path)} cannot be read, so the shipgate "
        "gates are off in this project. Run `journal.py doctor` to see why."
    )


def main() -> None:
    if likely_journaled() is None:
        sys.exit(0)

    payload = read_hook_input()
    project, unreadable = resolve_project_or_unreadable(payload)
    if project is None:
        if unreadable is not None:
            emit({"hookSpecificOutput": {
                "hookEventName": "SessionStart",
                "additionalContext": unreadable_notice(unreadable),
            }})
        sys.exit(0)

    session_id = payload.get("session_id") or "unknown"
    append_event(
        project,
        META_STREAM,
        "session-started",
        {"session": session_id, "source": payload.get("source") or "startup"},
    )
    # A sidecar from a newer shipgate: say so once, here, and keep reading the keys
    # this shipgate knows. Computed only once a project is found.
    version_note = sidecar_version_note(project.sidecar)
    notice = f"shipgate: {version_note}\n\n" if version_note else ""

    watched = watch_paths(project)

    branch = current_branch(payload.get("cwd"))
    # `--branch=<name>`, never two tokens: a branch may be literally named `--all`,
    # and argparse would read the second token as a flag. In an umbrella checkout the
    # nested repos' branches go along as `--nested-branch=<name>`; whether they bind a
    # stream (only when exactly one live stream matches) is the journal's call, not the
    # hook's.
    status_args = ["status"] + ([f"--branch={branch}"] if branch else [])
    # The stream this session last wrote to leads the brief, ahead of the branch's: after a
    # compaction or a resume, that is the work in hand, branch or no branch.
    raw_session = payload.get("session_id")
    if isinstance(raw_session, str) and SESSION_ID_RE.fullmatch(raw_session):
        status_args.append(f"--session={raw_session}")
    status_args += [
        f"--nested-branch={nested}"
        for nested in nested_branches(payload.get("cwd"), own=branch)
    ]
    result = run_journal(project, status_args)
    if result is None or result.returncode != 0:
        # The journal is configured but unreachable. Say so rather than starting the
        # session silently blind — the orchestrator treats this as an infrastructure
        # problem needing acknowledgement, not as an un-journaled project.
        detail = (result.stderr or "").strip() if result else "journal CLI unavailable"
        if version_note:
            # journal.py prints the same note on its stderr; the notice already carries it.
            detail = "\n".join(
                line for line in detail.splitlines()
                if line.strip() != f"journal.py: {version_note}"
            )
        detail = _clip(detail)
        emit(
            {
                "hookSpecificOutput": {
                    "hookEventName": "SessionStart",
                    "watchPaths": watched,
                    "additionalContext": notice + (
                        "shipgate: this project declares a flow journal, but reading it "
                        f"failed ({detail or 'unknown error'}). Do NOT silently fall back "
                        "to inferring phase from artifacts — surface this, suggest "
                        "`journal.py doctor`, and continue only with the user's "
                        "acknowledgement."
                    ),
                }
            }
        )
        sys.exit(0)

    brief = (result.stdout or "").strip()
    if not brief:
        specific = {"hookEventName": "SessionStart", "watchPaths": watched}
        if notice:
            specific["additionalContext"] = notice.strip()
        emit({"hookSpecificOutput": specific})
        sys.exit(0)

    emit(
        {
            "hookSpecificOutput": {
                "hookEventName": "SessionStart",
                "watchPaths": watched,
                "additionalContext": notice
                + (
                    "shipgate flow journal — this is the authoritative position for "
                    "work in this project. Route from it; do not re-derive phase by "
                    "scanning worklog checkboxes.\n\n" + brief
                ),
            }
        }
    )


safe_main(main)
