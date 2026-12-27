"""Shared parts of the release check: the two versions, scratch projects, calls of the real hooks
and of `journal.py`, snapshots and the result file.

Every hook and journal call runs under a temporary HOME and Claude config directory, in a work
directory that the caller names. Standard library only, Python 3.9 or newer."""

from __future__ import annotations

import difflib
import hashlib
import importlib.util
import json
import os
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
BUILD, OTHER, LEAD, LEAD2 = (f"00000000-0000-4000-8000-00000000000{n}" for n in (1, 2, 3, 4))
WORK_STREAM, LEAD_STREAM = "feat/x", "chore/lead"
SETTINGS = {"version": 2, "db": ".claude/shipgate.db", "enforce": {"stop_gate": True, "auto_capture": True},
            "artifact_homes": {"prd": "docs/prd/*.md", "worklog": "docs/prd/*.worklog.md"}}
# One file per event: the journal drops a second write of one file within a few seconds, so on a
# slow machine two events on one file could differ between the versions with no defect.
ARTIFACTS = ("write", "edit", "notebook", "changed")
# The limit of a call. A SessionEnd hook with no limit of its own gets about 1.5 seconds from Claude
# Code; 5 leave room for a slow start.
HOOK_SECONDS, SESSION_END_SECONDS, JOURNAL_SECONDS = 30, 5, 60
PASS_DETAIL, FAIL_DETAIL = 200, 1200
# Python's write, not a hook's: Apple's /usr/bin/python3 keeps its bytecode cache here, below HOME.
APPLE_CACHE = re.compile(r"(?:^|/)Library/Caches/com\.apple\.python(?:/|$)")
APPLE_CACHE_PARENT = re.compile(r"(?:^|/)Library(?:/Caches)?$")
TIMESTAMP = re.compile(r"\d{4}-\d\d-\d\dT\d\d:[\d:.]+(?:\+00:00|Z)?")
CASE_NAMES = {"EVENTS", "EXPECTED", "NET", "WIRING", "LIVE", "run"}


class Refusal(Exception):
    """A usage error: nothing ran. The scripts exit 64."""


# --- the two versions ---------------------------------------------------------------------


def git(repo, *args, env=None):
    done = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, env=env)
    if done.returncode:
        raise Refusal(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout.strip()


def new_directory(path):
    """PATH as a directory of this run. One that holds files is refused, never cleared."""
    path = Path(path).resolve()
    if path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise Refusal(f"the work directory is not empty: {path}")
    path.mkdir(parents=True, exist_ok=True)
    return path


def not_tracked(directory, names):
    """The names below a working tree that no archive holds."""
    left = {".git", "__pycache__", "node_modules", *(["results"] if Path(directory).name == "evals" else [])}
    return [name for name in names if name in left or name.startswith("shipgate.db")]


class Version:
    """One version under test: a whole-repository copy in the work directory. `plugin` is the
    shipgate directory that runs; `sha` is None for a directory, which is no commit."""

    def __init__(self, name, given, repo, work):
        self.name, self.given, self.root = name, str(given), work / name
        self.root.mkdir()
        if Path(given).is_dir():
            self.sha, self.given = None, "a directory"
            shutil.copytree(given, self.root, dirs_exist_ok=True, symlinks=True, ignore=not_tracked)
        else:
            try:
                self.sha = git(repo, "rev-parse", "--verify", "--quiet", f"{given}^{{commit}}")
            except Refusal:
                raise Refusal(f"{given} is no commit of the repository and no directory") from None
            archive = work / f"{name}.tar"
            git(repo, "archive", "--format=tar", "-o", str(archive), self.sha)
            with tarfile.open(archive) as handle:
                if hasattr(tarfile, "data_filter"):
                    handle.extractall(self.root, filter="data")
                else:
                    handle.extractall(self.root)
            archive.unlink()
        self.plugin = self.root / "shipgate"
        try:
            self.version = json.loads((self.plugin / ".claude-plugin" / "plugin.json").read_text("utf-8"))["version"]
        except (OSError, ValueError, KeyError) as error:
            raise Refusal(f"{given}: no shipgate manifest ({error})") from error

    def files(self):
        return {path: digest for path, (_, digest) in snapshot(self.root).items()
                if digest and "__pycache__" not in path.split("/")}


def registrations(plugin):
    """Each hook that the plugin's manifest registers, as {event, matcher, script, hook}. `script`
    is the path in the plugin that the command names, or the whole command."""
    manifest = json.loads((plugin / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    given = manifest.get("hooks", "./hooks/hooks.json")
    found = []
    for item in given if isinstance(given, list) else [given]:
        config = json.loads((plugin / item).read_text(encoding="utf-8")) if isinstance(item, str) else item
        for event, groups in config["hooks"].items():
            for group in groups:
                for hook in group["hooks"]:
                    words = [hook.get("command", ""), *hook.get("args", ())]
                    script = next((w for w in reversed(words) if w.endswith(".py")), " ".join(words))
                    found.append({"event": event, "matcher": group.get("matcher") or "",
                                  "script": script.replace("${CLAUDE_PLUGIN_ROOT}/", ""), "hook": hook})
    return found


def time_limit(plugin, script, event):
    """The seconds that Claude Code gives the hook: past them it goes on without an answer."""
    given = [r["hook"].get("timeout") for r in registrations(plugin) if r["event"] == event and Path(r["script"]).name == script]
    return min([seconds for seconds in given if seconds] or [SESSION_END_SECONDS if event == "SessionEnd" else HOOK_SECONDS])


def changed_paths(old, new):
    a, b = old.files(), new.files()
    return sorted(path for path in a.keys() | b.keys() if a.get(path) != b.get(path))


# --- files --------------------------------------------------------------------------------


def snapshot(root):
    """{path: (mode, content digest or None for a directory)} of all below ROOT."""
    found = {}
    for path in root.rglob("*"):
        name = path.relative_to(root).as_posix()
        mode = path.lstat().st_mode
        if APPLE_CACHE.search(name) or stat.S_ISDIR(mode) and APPLE_CACHE_PARENT.search(name):
            continue
        if stat.S_ISLNK(mode):
            digest = "-> " + os.readlink(path)
        elif stat.S_ISREG(mode):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
        else:
            digest = None if stat.S_ISDIR(mode) else "special"
        found[name] = (stat.S_IMODE(mode), digest)
    return found


def difference(before, after):
    """The first few paths that differ, in words."""
    words = [f"{'extra' if p not in before else 'missing' if p not in after else 'changed'} {p}"
             for p in sorted(before.keys() | after.keys()) if before.get(p) != after.get(p)]
    return ", ".join(words[:8]) + (f" and {len(words) - 8} more" if len(words) > 8 else "")


# --- calls --------------------------------------------------------------------------------


def clean_env(home, session=None, **more):
    """The environment of a call: HOME, the config directory and the temporary directory are HOME's."""
    temporary = Path(home) / "tmp"
    temporary.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "GIT_", "SHIPGATE_"))}
    env.update(HOME=str(home), CLAUDE_CONFIG_DIR=str(Path(home) / ".claude"), TMPDIR=str(temporary), **more)
    if session:
        env["CLAUDE_CODE_SESSION_ID"] = session
    return env


class Result:
    """What one call did. A call past its time limit has the exit `timeout`."""

    def __init__(self, exit, out, err, ms):
        self.exit, self.out, self.err, self.ms = exit, out, err, ms

    @property
    def silent(self):
        return self.exit == 0 and self.out == "" and self.err == ""

    @property
    def json(self):
        """The object that the call printed, or {} for anything else."""
        try:
            found = json.loads(self.out)
        except ValueError:
            return {}
        return found if isinstance(found, dict) else {}

    @property
    def denied(self):
        """Claude Code reads the decision only on exit 0. After any other exit the command runs."""
        return self.exit == 0 and (self.json.get("hookSpecificOutput") or {}).get("permissionDecision") == "deny"

    @property
    def reason(self):
        return (self.json.get("hookSpecificOutput") or {}).get("permissionDecisionReason", "")

    def __str__(self):
        return f"exit {self.exit}, {self.ms:.0f} ms, {self.err + self.out!r}"


def call(argv, *, cwd, env, stdin="", seconds=JOURNAL_SECONDS):
    started = time.monotonic()
    try:
        done = subprocess.run(argv, input=stdin, cwd=cwd, env=env, capture_output=True, text=True, timeout=seconds)
        found = (done.returncode, done.stdout, done.stderr)
    except subprocess.TimeoutExpired:
        found = ("timeout", "", f"no answer in {seconds} s")
    return Result(*found, (time.monotonic() - started) * 1000)


def real_python(name):
    """(path, version) of the interpreter behind NAME, asked before HOME changes: a
    version-manager shim finds its state only under the real HOME."""
    try:
        done = subprocess.run([name, "-c", "import sys; print(sys.executable); print(sys.version.split()[0])"],
                              capture_output=True, text=True, timeout=30)
        path, version = done.stdout.split("\n")[:2]
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return (path, version) if done.returncode == 0 and path else None


# --- one Python's run ---------------------------------------------------------------------


class Run:
    """The checks of one Python. A case file gets it as `rc`."""

    BUILD, OTHER, LEAD, LEAD2 = BUILD, OTHER, LEAD, LEAD2
    WORK_STREAM, LEAD_STREAM = WORK_STREAM, LEAD_STREAM

    def __init__(self, python, old, new, work, frozen=False, corpus=None):
        self.python, self.old, self.new, self.work = python, old, new, work
        self.corpus = corpus or (lambda: ([], "no corpus"))
        self.journals, self.case_journals, self.limits = {}, [], {}
        self.frozen = frozen  # an installed copy runs: write no bytecode into it
        self.checks, self.part = [], ""
        work.mkdir(parents=True)

    def check(self, name, ok, detail=""):
        """Records one check. The paths go before the cut: half a path matches no replacement."""
        detail = self.generic(str(detail))[:PASS_DETAIL if ok else FAIL_DETAIL]
        self.checks.append({"part": self.part, "name": name, "ok": bool(ok), "detail": detail})
        return bool(ok)

    def version(self, name):
        return self.old if name == "old" else self.new

    def generic(self, text):
        for version in (self.old, self.new):
            text = text.replace(str(version.plugin), "<plugin>")
        return text.replace(str(self.work), "<work>")

    def home(self, name):
        home = self.work / f"home-{name}"
        (home / ".claude").mkdir(parents=True)
        return home

    def env(self, home, session=None):
        return clean_env(home, session, **({"PYTHONDONTWRITEBYTECODE": "1"} if self.frozen else {}))

    def hook(self, version, script, event, session, cwd, home, payload):
        """One hook call as Claude Code makes it, with the time limit that its registration gives."""
        plugin = self.version(version).plugin
        if (plugin, script, event) not in self.limits:
            self.limits[plugin, script, event] = time_limit(plugin, script, event)
        sent = {"hook_event_name": event, "session_id": session, "cwd": str(cwd), **payload}
        env = {**self.env(home, session), "CLAUDE_PLUGIN_ROOT": str(plugin), "CLAUDE_PROJECT_DIR": str(cwd)}
        return call([self.python, str(plugin / "hooks" / script)], stdin=json.dumps(sent), cwd=cwd, env=env,
                    seconds=self.limits[plugin, script, event])

    def project(self, name, settings=None, branch=WORK_STREAM, flat=False):
        """A new scratch project; the old version makes its journal. It is an umbrella with the
        settings file and a nested repository on BRANCH, so a test can tell the two apart (#102).
        With FLAT one directory is both. SETTINGS are merged into the default ones."""
        project = Project(self, name, flat)
        (project.path / ".claude").mkdir(parents=True)
        (project.path / "docs" / "prd").mkdir(parents=True)
        for artifact in ARTIFACTS:
            (project.path / "docs" / "prd" / f"{artifact}.md").write_text("# PRD\n", encoding="utf-8")
        (project.home / ".claude").mkdir(parents=True)
        project.repo.mkdir(exist_ok=True)
        project.settings(settings or {})
        project.tokens(900_000)
        make_repository(project.repo, branch, self.env(project.home))
        made = project.journal("old", BUILD, "init")
        if made.exit != 0:
            raise Refusal(f"the old version made no journal in {name}: {made}")
        return project


def make_repository(path, branch, env):
    # A commit starts git's maintenance in the background: its lock file would come and go in a snapshot.
    for args in (["init", "-q", "-b", branch], ["config", "maintenance.auto", "false"], ["config", "gc.auto", "0"],
                 ["-c", "user.name=probe", "-c", "user.email=probe@example.com", "-c", "commit.gpgsign=false",
                  "commit", "-q", "--allow-empty", "-m", "probe"]):
        git(path, *args, env=env)


class Project:
    """`root` holds all that a session can write: `path` (the settings file, the journal and the
    documents), `repo` (the working directory), `home` and the transcript."""

    def __init__(self, run, name, flat):
        self.run, self.name, self.flat = run, name, flat
        self.root = run.work / name
        self.path, self.home, self.transcript = self.root / "umbrella", self.root / "home", self.root / "session.jsonl"
        self.repo = self.path if flat else self.path / "one"

    def settings(self, more):
        """The settings file: the default ones with MORE merged in."""
        (self.path / ".claude" / "shipgate.json").write_text(json.dumps({**SETTINGS, **more}), encoding="utf-8")

    def copy(self, name):
        """The same project, journal and HOME at another path."""
        project = Project(self.run, name, self.flat)
        shutil.copytree(self.root, project.root, symlinks=True)
        return project

    def hook(self, version, script, event, session, /, **payload):
        return self.run.hook(version, script, event, session, self.repo, self.home,
                             {"transcript_path": str(self.transcript), **payload})

    def journal(self, version, session, *args, stdin=""):
        script = self.run.version(version).plugin / "scripts" / "journal.py"
        return call([self.run.python, str(script), *map(str, args)], stdin=stdin, cwd=self.repo,
                    env=self.run.env(self.home, session))

    def append(self, version, session, stream, kind, data, *more):
        return self.journal(version, session, "append", "--stream", stream, "--type", kind, "--data", json.dumps(data), *more)

    def authorize(self, version, gate, stream):
        """The verdict of `authorize`, or a word that is no verdict."""
        return self.journal(version, OTHER, "authorize", "--gate", gate, "--branch", stream, "--json").json.get(
            "verdict", "unreadable")

    def type_words(self, version, session, words):
        """The user's typed prompt, through the real recorder hook."""
        return self.hook(version, "reply.py", "UserPromptSubmit", session, prompt=words)

    def tokens(self, count):
        """The transcript says that the context holds COUNT tokens."""
        usage = {"input_tokens": 10, "cache_creation_input_tokens": 990, "cache_read_input_tokens": count - 1000,
                 "output_tokens": 7}
        record = {"type": "assistant", "isSidechain": False,
                  "message": {"model": "claude-probe", "role": "assistant", "usage": usage}}
        self.transcript.write_text(json.dumps(record) + "\n", encoding="utf-8")

    def rows(self, kind=None):
        """[(stream, type, data, actor)] in order, of one type or of all."""
        connection = sqlite3.connect(f"file:{self.path / '.claude' / 'shipgate.db'}?mode=ro", uri=True)
        try:
            found = connection.execute("select stream, type, data, actor from events order by seq").fetchall()
        finally:
            connection.close()
        return [(s, t, json.loads(d), a) for s, t, d, a in found if kind in (None, t)]

    def normal(self, version, text):
        """TEXT with this project's paths and all times replaced, to compare two versions."""
        for path, word in ((self.run.version(version).plugin, "<plugin>"), (self.path, "<project>"), (self.root, "<root>")):
            text = text.replace(str(path), word)
        return TIMESTAMP.sub("<time>", text)


# --- the case file and the result -----------------------------------------------------------


def load_cases(path):
    """The case file of a release as a module, refused when its form is wrong."""
    path = Path(path).resolve()
    spec = importlib.util.spec_from_file_location("release_cases", path)
    if spec is None or spec.loader is None:
        raise Refusal(f"{path.name} is no Python file")
    module = importlib.util.module_from_spec(spec)
    written, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    except Exception as error:  # the file is the caller's code: any error in it is a wrong form
        raise Refusal(f"{path.name} does not load: {type(error).__name__}: {error}") from error
    finally:
        sys.dont_write_bytecode = written
    if not callable(getattr(module, "run", None)):
        raise Refusal(f"{path.name}: it needs a function run(rc)")
    for name in vars(module).keys() - CASE_NAMES:
        # A misspelt name would leave its cases out without a word.
        if name.isupper() and difflib.get_close_matches(name, CASE_NAMES, 1, 0.75):
            raise Refusal(f"{path.name}: {name} is read by nothing; the names are {', '.join(sorted(CASE_NAMES))}")
    for entry in getattr(module, "EXPECTED", ()):
        if not (isinstance(entry, tuple) and len(entry) == 4 and entry[2] and isinstance(entry[3], int) and entry[3] > 0):
            raise Refusal(f"{path.name}: an EXPECTED entry is (pattern, old text, new text, count), with a new text that is "
                          f"not empty and a count above 0: {entry!r}")
    return module


def main_checkout(repo):
    """The main checkout of REPO, or REPO itself outside git."""
    try:
        return Path(git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")).parent
    except Refusal:
        return Path(repo)


def generic(text, replacements):
    """TEXT with each path of this machine as a word: a whole path as its own word, the longest
    first, and any other path below the same top directories as <path>. A caller can cut a text in
    the middle of a path, and such a rest matches no whole one."""
    known = sorted(((str(path), word) for path, word in replacements), key=lambda pair: -len(pair[0]))
    for path, word in known:
        text = text.replace(path, word)
    tops = sorted({"/" + path.split("/")[1] for path, _ in known if path.count("/") > 1})
    if not tops:
        return text

    found, at = [], 0
    for match in re.finditer("(?:" + "|".join(map(re.escape, tops)) + ")/", text):
        if match.start() >= at:
            # A known path can hold a space, so its own start goes before the characters of any path.
            shared = max(len(os.path.commonprefix([text[match.start():], path])) for path, _ in known)
            found += [text[at:match.start()], "<path>"]
            at = re.compile(r"[^\s\"'`\\]*").match(text, max(match.start() + shared, match.end())).end()
    return "".join([*found, text[at:]])


def all_generic(value, replacements):
    """VALUE of a result with `generic` on every text in it, the keys included."""
    if isinstance(value, str):
        return generic(value, replacements)
    if isinstance(value, dict):
        return {generic(str(key), replacements): all_generic(item, replacements) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [all_generic(item, replacements) for item in value]
    return value


def write_result(out, name, result, text, replacements):
    """The JSON file and its text copy. This is the one place that keeps the paths of this machine
    out of them, whatever a check or a case file writes."""
    replacements = [*replacements, (tempfile.gettempdir(), "<tmp>"), (os.path.realpath(tempfile.gettempdir()), "<tmp>")]
    out.mkdir(parents=True, exist_ok=True)
    body = json.dumps(all_generic(result, replacements), indent=1, ensure_ascii=False) + "\n"
    (out / f"{name}.json").write_text(body, encoding="utf-8")
    (out / f"{name}.txt").write_text(generic(text, replacements), encoding="utf-8")
    return out / f"{name}.json"
