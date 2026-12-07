#!/usr/bin/env python3
"""shipgate code signals — per-file risk from git history and import structure.

Python 3 standard library only, no dependencies. Recomputes on demand. See
``shipgate/docs/prd/code-signals.md``, its worklog, and ADR 0004.

Import structure comes from the codegraph index when codegraph is installed, and
from a regex scanner when it is not (``shipgate/docs/prd/code-graph.md``, ADR 0007).
The script writes no tracked file. With codegraph, it builds the index in
``.codegraph/``, adds one line to ``info/exclude``, and keeps a lock and the advisory
markers in ``<git-common-dir>/shipgate/``. Without codegraph, it writes only the
advisory marker. ``--graph off`` writes nothing.

The ``graph`` subcommand runs one codegraph query (impact, callers, callees,
affected, query, node or explore) on the same index.

``hotspots --json`` reports ``ui``: how many of the files it ranks are UI files by the
project's ``ui.globs`` setting, with the rule of ``_ui.py`` (ADR 0031). ``ui`` is the
first key of that JSON, and the first table line when it is not null.

Exit codes (also printed by ``--help``):

    0  ok — including "signals unavailable" (no git, shallow clone, empty history)
    1  infrastructure failure (git failed unexpectedly)
    2  usage error
"""

from __future__ import annotations

import argparse
import calendar
import json
import os
import re
import stat
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import (Any, Dict, Iterable, List, Literal, NamedTuple, Optional, Sequence,
                    Tuple)

# --------------------------------------------------------------------------
# Constants / defaults
# --------------------------------------------------------------------------

EXIT_OK = 0
EXIT_INFRA = 1
EXIT_USAGE = 2

OUTPUT_VERSION = 1

TOOLING_SECTION = "code tooling"  # holds the one `Code graph` bullet
GRAPH_MODES = ("auto", "off", "root")
DEFAULT_GRAPH_MODE = "auto"


def _load_hooks_common():
    """The hooks' shared module, loaded by path: `hooks/` is not a package.

    The plugin always ships `hooks/` beside `scripts/`; without it this script cannot
    know which project a directory belongs to, so it stops with an infrastructure error
    (exit 1). The same loader sits in `_journal/plugin.py`: keep the two in step.
    """
    import importlib.util

    path = Path(__file__).resolve().parent.parent / "hooks" / "_common.py"
    try:
        spec = importlib.util.spec_from_file_location("shipgate_hooks_common", path)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
    except (OSError, ImportError) as exc:
        sys.exit(f"error: cannot load {path} (shipgate install incomplete): {exc}")
    return module


# The hooks' sidecar walk, the only one: hooks and scripts must name the same project.
_hooks_common = _load_hooks_common()
journaled_root = _hooks_common.journaled_root


def _load_codegraph():
    """`_codegraph.py`, the private module that holds every codegraph call, loaded by
    path beside this script (`scripts/` is not a package). It ships with the plugin;
    without it the install is incomplete (exit 1), as with `hooks/_common.py`."""
    import importlib.util

    path = Path(__file__).resolve().parent / "_codegraph.py"
    try:
        spec = importlib.util.spec_from_file_location("shipgate_codegraph", path)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
    except (OSError, ImportError) as exc:
        sys.exit(f"error: cannot load {path} (shipgate install incomplete): {exc}")
    return module


_codegraph = _load_codegraph()


def _load_config_module():
    """`_config.py`, the private module that reads `.claude/shipgate.md` and its layers
    (ADR 0018), loaded by path beside this script. It ships with the plugin; without
    it the install is incomplete (exit 1), as with `_codegraph.py`."""
    import importlib.util

    path = Path(__file__).resolve().parent / "_config.py"
    try:
        spec = importlib.util.spec_from_file_location("shipgate_config", path)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
    except (OSError, ImportError) as exc:
        sys.exit(f"error: cannot load {path} (shipgate install incomplete): {exc}")
    return module


_config = _load_config_module()
CONFIG_RELPATH = _config.CONFIG_RELPATH


def _load_ui_module():
    """`_ui.py`, the private module that decides which paths are UI files (ADR 0031),
    loaded by path beside this script. It ships with the plugin; without it the install
    is incomplete (exit 1), as with `_config.py`."""
    import importlib.util

    path = Path(__file__).resolve().parent / "_ui.py"
    try:
        spec = importlib.util.spec_from_file_location("shipgate_ui", path)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
    except (OSError, ImportError) as exc:
        sys.exit(f"error: cannot load {path} (shipgate install incomplete): {exc}")
    return module


_ui = _load_ui_module()

DEFAULT_WINDOW_MONTHS = 12
MAX_WINDOW_MONTHS = 1200  # 100 years; beyond it date arithmetic overflows
DEFAULT_FIX_PATTERN = (
    r"^(fix|hotfix|revert)(\(.+\))?!?:|^revert\b"
    r"|\b(bug(fix(es)?|s)?|hot ?fix(es)?|fix(e[sd]|ing)?|regression)\b"
)
DEFAULT_EXCLUDES: Tuple[str, ...] = (
    "vendor/",
    "node_modules/",
    "third_party/",
    "dist/",
    "build/",
    "*.min.*",
    "*.lock",
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "go.sum",
    "*.pb.go",
    "*_generated.*",
    "*.snap",
)
# Release files change on every release, so they would rank `top` and push product code out
# of the ranking (ADR 0013, amended 0.22.0). Only `ranking` leaves them out: the table and
# `files` keep every file. The config's `Ranking exclude:` bullet replaces this list.
DEFAULT_RANKING_EXCLUDES: Tuple[str, ...] = (
    "**/CHANGELOG.md",
    "**/.claude-plugin/plugin.json",
    ".claude-plugin/marketplace.json",
)

LABEL_RANK = {"low": 0, "mid": 1, "high": 2, "top": 3}
LABELLED_SIGNALS = (
    "commits", "fix_rate", "age_days", "stale_days", "authors", "top_share",
    "fan_in", "fan_out",
)
# A file needs this many in-window commits before its fix rate may rank above `low`.
MIN_COMMITS_FOR_FIX_RATE = 3
# A directory row is `unfamiliar` when the current identity authored less than this
# share of its in-window commits (#24, ADR 0029). Exactly this share is familiar.
UNFAMILIAR_OWN_SHARE = 0.10

SECONDS_PER_DAY = 86400

# Never let git prompt, colour, sign, or opportunistically refresh the index.
GIT_CONFIG = (
    "-c", "core.quotepath=off",
    "-c", "color.ui=never",
    "-c", "log.showSignature=false",
)


# --------------------------------------------------------------------------
# Errors
# --------------------------------------------------------------------------


class SignalsError(Exception):
    """Base error carrying the process exit code to use."""

    exit_code = EXIT_INFRA


class InfraError(SignalsError):
    exit_code = EXIT_INFRA


class UsageError(SignalsError):
    exit_code = EXIT_USAGE


class Unavailable(Exception):
    """Signals cannot be computed here; a reason, not an error (exit 0)."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# --------------------------------------------------------------------------
# Config — the `## Code signals` section of .claude/shipgate.md
# --------------------------------------------------------------------------

# The walk, the placeholder test and the layers live in `_config.py` (ADR 0018).
section_bullets = _config.section_bullets
_is_placeholder = _config.is_placeholder
_BACKTICK_RE = _config.BACKTICK_RE
USER_SOURCE = "user shipgate.md"
SETTINGS_SOURCE = "shipgate.json"  # the project settings file (ADR 0028)
USER_SETTINGS_SOURCE = "user settings"  # `$CLAUDE_CONFIG_DIR/shipgate.settings.json`
# The settings this script reads, and the key each fills in `LoadedConfig.values`.
_SETTINGS_KEYS = {"code_signals.window_months": "window_months",
                  "code_signals.fix_pattern": "fix_pattern",
                  "code_signals.exclude": "exclude",
                  "code_signals.ranking_exclude": "ranking_exclude",
                  "code_graph": "code_graph"}


def parse_code_signals(text: str) -> Dict[str, Any]:
    """Parse the `## Code signals` section; only backticked values count.

    Returns only the keys that carry a usable value — a `<placeholder>`, a
    non-backticked value, a non-integer window or an invalid regex is absent. One
    exception: a `Ranking exclude` whose backticked spans are all empty is `[]`, which
    turns the built-in ranking excludes off. The one parser is
    `_config.code_signals_lines`; the resolver reads the section through it too.
    """
    return _config.code_signals_lines(text, MAX_WINDOW_MONTHS)[0]


def parse_code_graph(text: str) -> Dict[str, str]:
    """The `Code graph` bullet of `## Code tooling`, lower-cased and not yet checked.

    A backticked value wins over the bare text; a `<placeholder>` or an empty value
    is absent. The one parser is `_config.legacy_code_graph`; the resolver ignores a
    value outside GRAPH_MODES (`load_config_layers` names it on stderr).
    """
    for key, value in section_bullets(text, TOOLING_SECTION):
        if key == "code graph":
            mode = _config.legacy_code_graph(value)
            return {} if mode is None else {"code_graph": mode}
    return {}


def _umbrella_roots(repo: Path) -> List[Path]:
    """The umbrella directories a nested repo sits in, nearest first (usually one).

    Two things mark an umbrella: the sidecar `/shipgate:setup` writes at its root
    (`.claude/shipgate.json`, the nearest one from the parent up to the filesystem root
    — `source/<service>` layouts put it two levels up — the walk the hooks and
    `journal.py` make, so the config read is the journal's project's), and the parent
    being inside a git work tree of its own. A plain parent with neither (say, $HOME)
    is not read.
    """
    parent = repo.parent
    if parent == repo:
        return []
    roots: List[Path] = []
    marked = journaled_root(str(parent))
    if marked is not None:
        roots.append(Path(marked).resolve())
    top = _git_toplevel(parent)
    if top is not None and top not in roots:
        roots.append(top)
    # Both are ancestors of the parent, so the deeper path is the nearer one.
    return sorted(roots, key=lambda root: len(root.parts), reverse=True)


def _config_candidates(repo: Path, start: Optional[Path]) -> List[Tuple[Path, str]]:
    """`(path, role)` for `.claude/shipgate.md` from start up to the repo root (role
    `project`), then the umbrella's (role `umbrella`), nearest first."""
    repo = repo.resolve()
    candidates: List[Tuple[Path, str]] = []
    current = (start or repo).resolve()
    while True:
        candidates.append((current / CONFIG_RELPATH, _config.ROLE_PROJECT))
        if current == repo or current.parent == current:
            break
        current = current.parent
    umbrellas = _umbrella_roots(repo)
    if umbrellas:
        candidates.append((repo.parent / CONFIG_RELPATH, _config.ROLE_UMBRELLA))
        candidates.extend((root / CONFIG_RELPATH, _config.ROLE_UMBRELLA)
                          for root in umbrellas)
    seen = set()
    unique = []
    for path, role in candidates:
        if path not in seen:
            seen.add(path)
            unique.append((path, role))
    return unique


class LoadedConfig(NamedTuple):
    values: Dict[str, Any]  # only the keys some file set
    # per key: `shipgate.json`, `user settings`, `shipgate.md` or `user shipgate.md`
    source: Dict[str, str]
    files: List[Dict[str, str]]  # the config files read, precedence order: {path, role}
    inherit: str  # umbrella | none
    ui_globs: Tuple[str, ...] = ()  # `ui.globs` (ADR 0031); empty when unset or unread


def _settings_file(repo: Path, start: Optional[Path]) -> Optional[Path]:
    """The project settings file: `.claude/shipgate.json` at the root the hooks' walk
    finds from START (else REPO), when it is a file."""
    root = journaled_root(str(start or repo))
    if root is None:
        return None
    path = Path(root) / _config.SETTINGS_RELPATH
    return path if path.is_file() else None


def load_config_layers(repo: Path, start: Optional[Path] = None) -> LoadedConfig:
    """Read `code_signals` and `code_graph` through the settings resolver (ADR 0028).

    Per key, nearest first: the project settings file, a project-side line in
    `shipgate.md`, the user settings file, a line in the user `shipgate.md`. The
    `shipgate.md` lines keep ADR 0018's rule: each section comes whole from the nearest
    file that holds it with a real value. A value outside its set in a settings file is
    a UsageError. A `Code graph` line outside GRAPH_MODES is named on stderr and the
    next layer applies. A settings file that is no JSON object is named on stderr, and
    the other layers apply. `ui.globs` comes from the same resolver: a value outside its
    set, or a file that cannot be read, gives its default, no globs, and no message."""
    files = _config.read_layers(_config_candidates(Path(repo), start),
                                _config.user_config_path())
    try:
        resolved = _config.resolve_settings(_settings_file(Path(repo), start), files,
                                            _config.user_settings_path())
    except OSError as exc:  # `load_schema`: the plugin's own file
        raise InfraError(str(exc)) from exc
    # A broken settings file is named once, and only when a key this script reads
    # reached it in the walk.
    broken = {}
    for key in _SETTINGS_KEYS:
        problem = resolved.get(key).problem
        if problem is not None and problem.kind == _config.NOT_JSON:
            broken.setdefault(problem.path, problem)
    for problem in broken.values():
        print(f"warning: {problem.message}; it is ignored", file=sys.stderr)
    for problem in resolved.problems:
        if problem.kind == _config.BAD_LEGACY and problem.key == "code_graph":
            print(f"warning: {problem.message}; it is ignored", file=sys.stderr)
    # A broken settings file is a warning here (exit 1 from `require`): the walk skips
    # it, so only a value outside its set stops the run.
    for key in ("code_signals", "code_graph"):
        try:
            resolved.require(key)
        except _config.SettingsError as exc:
            if exc.exit_code == EXIT_USAGE:
                raise UsageError(str(exc)) from exc

    roles = {str(f.path): f.role for f in files}

    def label(setting: Any) -> str:
        if setting.source == _config.SOURCE_PROJECT:
            return SETTINGS_SOURCE
        if setting.source == _config.SOURCE_USER:
            return USER_SETTINGS_SOURCE
        return USER_SOURCE if roles.get(setting.path) == _config.ROLE_USER \
            else "shipgate.md"

    cfg: Dict[str, Any] = {}
    source: Dict[str, str] = {}
    for key, name in _SETTINGS_KEYS.items():
        setting = resolved.get(key)
        if setting.source == _config.SOURCE_DEFAULT:
            continue
        cfg[name] = setting.value
        source[name] = label(setting)
    decider = _config.nearest_project_side(files)
    inherit = (_config.inherit_mode(decider.text) if decider is not None
               else _config.INHERIT_UMBRELLA)
    return LoadedConfig(cfg, source,
                        [{"path": str(f.path), "role": f.role} for f in files], inherit,
                        tuple(resolved.value("ui.globs")))


def load_config(repo: Path, start: Optional[Path] = None
                ) -> Tuple[Dict[str, Any], Dict[str, str]]:
    """`(values, source)` of `load_config_layers`."""
    loaded = load_config_layers(repo, start)
    return loaded.values, loaded.source


class Config(NamedTuple):
    window_months: int
    fix_pattern: str
    fix_regex: "re.Pattern[str]"
    exclude: List[str]
    # The globs `ranking` leaves out; the table and `files` keep those files.
    ranking_exclude: List[str]
    code_graph: str  # auto | off | root
    source: Dict[str, str]
    files: Sequence[Dict[str, str]] = ()  # the config files read: {path, role}
    inherit: str = "umbrella"  # umbrella | none
    # Not in `to_json`: `hotspots --json` reports what they match as `ui`.
    ui_globs: Tuple[str, ...] = ()

    def to_json(self) -> Dict[str, Any]:
        return {
            "window_months": self.window_months,
            "fix_pattern": self.fix_pattern,
            "exclude": list(self.exclude),
            "ranking_exclude": list(self.ranking_exclude),
            "code_graph": self.code_graph,
            "source": dict(self.source),
            "files": [dict(f) for f in self.files],
            "inherit": self.inherit,
        }


def effective_config(file_cfg: Dict[str, Any], file_source: Dict[str, str],
                     args: argparse.Namespace, files: Sequence[Dict[str, str]] = (),
                     inherit: str = "umbrella", ui_globs: Sequence[str] = ()) -> Config:
    """Flags override the file, the file overrides the defaults. Excludes are
    additive: defaults + file + flags. The ranking excludes are not: the file's list
    replaces the built-in one, and no flag sets them."""
    source = {"window_months": "default", "fix_pattern": "default",
              "exclude": "default", "ranking_exclude": "default",
              "code_graph": "default"}
    window = DEFAULT_WINDOW_MONTHS
    if "window_months" in file_cfg:
        window = file_cfg["window_months"]
        source["window_months"] = file_source.get("window_months", "shipgate.md")
    if args.window is not None:
        if not 1 <= args.window <= MAX_WINDOW_MONTHS:
            raise UsageError(f"--window must be 1 to {MAX_WINDOW_MONTHS} months")
        window, source["window_months"] = args.window, "flag"

    pattern = DEFAULT_FIX_PATTERN
    if "fix_pattern" in file_cfg:
        pattern = file_cfg["fix_pattern"]
        source["fix_pattern"] = file_source.get("fix_pattern", "shipgate.md")
    if args.fix_pattern is not None:
        pattern, source["fix_pattern"] = args.fix_pattern, "flag"
    try:
        regex = re.compile(pattern, re.IGNORECASE)
    except re.error as exc:
        raise UsageError(f"--fix-pattern is not a valid regex: {exc}") from exc

    exclude = list(DEFAULT_EXCLUDES)
    if file_cfg.get("exclude"):
        exclude += file_cfg["exclude"]
        source["exclude"] = file_source.get("exclude", "shipgate.md")
    if args.exclude:
        exclude += args.exclude
        source["exclude"] = "flag"

    ranking_exclude = list(DEFAULT_RANKING_EXCLUDES)
    if "ranking_exclude" in file_cfg:
        ranking_exclude = list(file_cfg["ranking_exclude"])
        source["ranking_exclude"] = file_source.get("ranking_exclude", "shipgate.md")

    code_graph = DEFAULT_GRAPH_MODE
    if "code_graph" in file_cfg:
        code_graph = file_cfg["code_graph"]
        source["code_graph"] = file_source.get("code_graph", "shipgate.md")
    if getattr(args, "graph", None) is not None:
        code_graph, source["code_graph"] = args.graph, "flag"
    return Config(window, pattern, regex, exclude, ranking_exclude, code_graph, source,
                  [dict(f) for f in files], inherit, tuple(ui_globs))


def _matches_glob(path: str, pattern: str) -> bool:
    # Copied from _journal/artifacts.py — scripts stay standalone.
    from fnmatch import fnmatch

    normalized = path.replace(os.sep, "/")
    if fnmatch(normalized, pattern):
        return True
    # Allow a project-relative glob to match an absolute or deeper path.
    return fnmatch(normalized, "*/" + pattern.removeprefix("./"))


def is_excluded(path: str, patterns: Iterable[str]) -> bool:
    """A trailing-slash pattern names a directory at any depth; others are globs."""
    parts = path.split("/")
    for pattern in patterns:
        if pattern.endswith("/"):
            directory = pattern.rstrip("/")
            if not directory:
                continue
            for i in range(1, len(parts)):
                if _matches_glob("/".join(parts[:i]), directory):
                    return True
        elif _matches_glob(path, pattern):
            return True
    return False


def ranking_excluded(path: str, patterns: Iterable[str]) -> bool:
    """A `Ranking exclude` pattern is read as an `Exclude` glob is. A leading `**/` is
    dropped first: `_matches_glob` already matches a glob at any depth."""
    return is_excluded(path, [p[3:] if p.startswith("**/") else p for p in patterns])


# --------------------------------------------------------------------------
# Git helpers
# --------------------------------------------------------------------------


def _git_env() -> Dict[str, str]:
    env = dict(os.environ)
    env["GIT_OPTIONAL_LOCKS"] = "0"  # read-only: no opportunistic index writes
    env["GIT_TERMINAL_PROMPT"] = "0"
    env.pop("GIT_DIR", None)
    env.pop("GIT_WORK_TREE", None)
    return env


def _git_argv(repo: Path, args: Sequence[str]) -> List[str]:
    return ["git", "-C", str(repo), *GIT_CONFIG, *args]


def _decode(data: bytes) -> str:
    # Decoded by hand: text mode's universal newlines would turn a CR inside a `-z`
    # path or a commit subject into a line break.
    return data.decode("utf-8", "surrogateescape")


def run_git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    """Run git; FileNotFoundError when git itself is missing."""
    proc = subprocess.run(
        _git_argv(repo, args), capture_output=True, env=_git_env(),
        stdin=subprocess.DEVNULL,
    )
    return subprocess.CompletedProcess(proc.args, proc.returncode,
                                       _decode(proc.stdout), _decode(proc.stderr))


def git_out(repo: Path, *args: str) -> str:
    """Run git and return stdout; a failure here is unexpected (infra, exit 1)."""
    try:
        proc = run_git(repo, *args)
    except OSError as exc:
        raise InfraError(f"git {args[0]} failed: {exc}") from exc
    if proc.returncode != 0:
        raise InfraError(f"git {args[0]} failed: {proc.stderr.strip()}")
    return proc.stdout


def _git_toplevel(directory: Path) -> Optional[Path]:
    try:
        proc = run_git(directory, "rev-parse", "--show-toplevel")
    except OSError:
        return None
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    return Path(proc.stdout.strip()).resolve()


def graph_select(root: Path, mode: str, tracked_count: Optional[int] = None):
    """The code graph preflight for the repository at ROOT (`_codegraph.select`,
    bound to this script's git runner and umbrella walk). Returns a Selection."""
    return _codegraph.select(root, mode, run_git=run_git,
                             umbrella_roots=_umbrella_roots(Path(root)),
                             tracked_count=tracked_count)


def _unquote(path: str) -> str:
    """Undo git's C-style quoting (kept even with core.quotepath=off for tabs etc)."""
    if len(path) >= 2 and path[0] == '"' and path[-1] == '"':
        body = path[1:-1].encode("utf-8", "surrogateescape")
        import codecs

        return codecs.escape_decode(body)[0].decode("utf-8", "replace")
    return path


class Repo(NamedTuple):
    root: Path
    head: Optional[str]  # None: no commits yet (empty-history)
    now: Optional[int]  # HEAD's committer time — the reference clock (SC-007)
    shallow: bool


def probe(start: Path) -> Repo:
    """Locate the repository or raise Unavailable(no-git).

    An empty history is not fatal here: structure only needs `ls-files`.
    """
    try:
        top = run_git(start, "rev-parse", "--show-toplevel")
    except OSError:
        raise Unavailable("no-git")
    if top.returncode != 0 or not top.stdout.strip():
        raise Unavailable("no-git")
    root = Path(top.stdout.strip()).resolve()
    head = run_git(root, "rev-parse", "--verify", "-q", "HEAD^{commit}")
    if head.returncode != 0 or not head.stdout.strip():
        return Repo(root, None, None, False)
    shallow = git_out(root, "rev-parse", "--is-shallow-repository").strip() == "true"
    now = int(git_out(root, "log", "-1", "--format=%ct", "HEAD").strip())
    return Repo(root, head.stdout.strip(), now, shallow)


def tracked_files(repo: Repo) -> List[str]:
    out = git_out(repo.root, "ls-files", "-z")
    return sorted({p for p in out.split("\0") if p})


def diff_files(repo: Repo, rev: str) -> set:
    """Files changed on REV...HEAD plus uncommitted (staged or not) changes.

    Plumbing plus `status` under GIT_OPTIONAL_LOCKS=0: porcelain `git diff HEAD`
    refreshes and rewrites .git/index when stat info is stale (FR-016).
    """
    known = run_git(repo.root, "rev-parse", "--verify", "-q", "--end-of-options",
                    f"{rev}^{{commit}}")
    if known.returncode != 0 or not known.stdout.strip():
        raise UsageError(f"--diff {rev}: bad revision")
    commit = known.stdout.strip()
    changed: set = set()
    if repo.head is not None:  # an unborn HEAD has no commits: status alone
        base = run_git(repo.root, "merge-base", "--end-of-options", commit, "HEAD")
        # No merge base (a shallow clone cut it off): fall back to a two-dot diff.
        start = base.stdout.strip() if base.returncode == 0 and base.stdout.strip() \
            else commit
        out = git_out(repo.root, "diff-tree", "-r", "--no-commit-id", "--name-only",
                      "-z", "--no-renames", "--end-of-options", start, "HEAD", "--")
        changed = {p for p in out.split("\0") if p}
    local = git_out(repo.root, "status", "--porcelain", "-z", "--no-renames",
                    "--untracked-files=no")
    changed |= {entry[3:] for entry in local.split("\0") if len(entry) > 3}
    return changed


# --------------------------------------------------------------------------
# Trajectory — one streamed `git log` pass
# --------------------------------------------------------------------------


class _Acc:
    __slots__ = ("first", "last", "commits", "fixes", "authors", "commit_ids",
                 "fix_ids", "own_ids")

    def __init__(self) -> None:
        self.first: Optional[int] = None
        self.last: Optional[int] = None
        self.commits = 0
        self.fixes = 0
        self.authors: Counter = Counter()  # in memory only — never emitted (FR-007)
        # In-window commit ordinals, so `--by-dir` can union instead of summing.
        self.commit_ids: set = set()
        self.fix_ids: set = set()
        # The in-window ordinals the current identity authored (#24): a count, no name.
        self.own_ids: set = set()


def months_before(epoch: int, months: int) -> int:
    """Calendar months back from `epoch`, in UTC, day clamped to the month's end."""
    dt = datetime.fromtimestamp(epoch, timezone.utc)
    years, month0 = divmod(dt.month - 1 - months, 12)
    year = dt.year + years
    month = month0 + 1
    day = min(dt.day, calendar.monthrange(year, month)[1])
    return int(dt.replace(year=year, month=month, day=day).timestamp())


class Trajectory(NamedTuple):
    stats: Dict[str, _Acc]
    commits_scanned: int


def current_identity(root: Path) -> Optional[str]:
    """The current git identity's email, lower-cased and mapped through `.mailmap`, or
    None when git has none. It only ever reaches `scan_trajectory`'s comparison: never
    a payload, a log line, an error text or the environment (code-signals FR-007)."""
    try:
        proc = run_git(root, "config", "user.email")
    except OSError:
        return None
    email = proc.stdout.strip().lower() if proc.returncode == 0 else ""
    if not email:
        return None
    # The name too: a `.mailmap` entry keyed on name and email matches only with both,
    # as it does for `%aE`. The argument starts with the name or `<`, never a dash.
    try:
        named = run_git(root, "config", "user.name")
        name = named.stdout.strip() if named.returncode == 0 else ""
        usable = name and not name.startswith("-") and not set(name) & {"<", ">"}
        contact = f"{name} <{email}>" if usable else f"<{email}>"
        mapped = run_git(root, "check-mailmap", contact)
    except OSError:
        return email
    if mapped.returncode == 0:
        line = mapped.stdout.strip()
        start, end = line.rfind("<"), line.rfind(">")
        if 0 <= start < end:
            return line[start + 1:end].strip().lower() or email
    return email


def scan_trajectory(repo: Repo, cfg: Config, own: Optional[str] = None) -> Trajectory:
    """One `git log` pass. OWN, the current identity from `current_identity`, only
    marks the commits it authored in each path's `own_ids`."""
    assert repo.now is not None
    cutoff = months_before(repo.now, cfg.window_months)
    argv = _git_argv(repo.root, [
        "log", "--no-merges", "-M", "--name-status",
        "--format=%x00%H%x1f%ct%x1f%aE%x1f%s", "HEAD",
    ])
    try:
        proc = subprocess.Popen(
            argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            stdin=subprocess.DEVNULL, env=_git_env(),
        )
    except OSError as exc:
        raise InfraError(f"git log failed: {exc}") from exc

    stats: Dict[str, _Acc] = {}
    alias: Dict[str, str] = {}
    scanned = 0
    ct = 0
    in_window = False
    is_fix = False
    email = ""
    touched: set = set()

    def flush() -> None:
        for path in touched:
            acc = stats.get(path)
            if acc is None:
                acc = stats[path] = _Acc()
            if acc.first is None or ct < acc.first:
                acc.first = ct
            if acc.last is None or ct > acc.last:
                acc.last = ct
            if in_window:
                acc.commits += 1
                acc.authors[email] += 1
                acc.commit_ids.add(scanned)
                if own is not None and email == own:
                    acc.own_ids.add(scanned)
                if is_fix:
                    acc.fixes += 1
                    acc.fix_ids.add(scanned)
        touched.clear()

    assert proc.stdout is not None
    for raw in proc.stdout:  # bytes: split on LF only, never on a CR
        line = _decode(raw.rstrip(b"\n"))
        if line.startswith("\0"):
            flush()
            fields = line[1:].split("\x1f", 3)
            while len(fields) < 4:
                fields.append("")
            _, ct_text, email, subject = fields
            try:
                ct = int(ct_text)
            except ValueError:
                ct = 0
            email = email.lower()
            in_window = ct >= cutoff
            is_fix = bool(cfg.fix_regex.search(subject))
            scanned += 1
            continue
        if not line:
            continue
        parts = line.split("\t")
        status = parts[0]
        if status[:1] in ("R", "C") and len(parts) >= 3:
            old, new = _unquote(parts[1]), _unquote(parts[2])
            target = alias.get(new, new)
            if status[0] == "R":
                alias[old] = target  # older history of `old` lands on the current path
            touched.add(target)
        elif len(parts) >= 2:
            path = _unquote(parts[1])
            touched.add(alias.get(path, path))
    flush()
    err = _decode(proc.stderr.read()) if proc.stderr else ""
    if proc.wait() != 0:
        raise InfraError(f"git log failed: {err.strip()}")
    return Trajectory(stats, scanned)


# --------------------------------------------------------------------------
# Labels — nearest-rank quartiles over the population
# --------------------------------------------------------------------------


def _nearest_rank(ordered: List[float], p: float) -> float:
    rank = max(1, -(-int(p * 100 * len(ordered)) // 100))  # ceil(p * n) without floats
    return ordered[rank - 1]


def quartile_labels(values: Sequence[Optional[float]]) -> List[Optional[str]]:
    """low|mid|high|top per value; equal values get equal labels; None stays None.

    Zero is always `low`, and the quartiles run over the non-zero values only — in a
    zero-heavy population (a dormant repo) one commit must not rank `top`. With fewer
    than four non-zero values, or no spread among them (q1 == q3), there are no
    quartiles to speak of: they are `mid` (a value above a flat q3 is still `top`).
    """
    nonzero = sorted(v for v in values if v is not None and v != 0)
    few = len(nonzero) < 4
    flat = False
    if not few:
        q1 = _nearest_rank(nonzero, 0.25)
        q2 = _nearest_rank(nonzero, 0.50)
        q3 = _nearest_rank(nonzero, 0.75)
        flat = q1 == q3  # no spread: the plateau is `mid`, as with few values
    out: List[Optional[str]] = []
    for v in values:
        if v is None:
            out.append(None)
        elif v == 0:
            out.append("low")
        elif few or (flat and v <= q3):
            out.append("mid")
        elif v > q3:
            out.append("top")
        elif v > q2:
            out.append("high")
        elif v > q1:
            out.append("mid")
        else:
            out.append("low")
    return out


def max_label(*labels: Optional[str]) -> Optional[str]:
    present = [label for label in labels if label is not None]
    if not present:
        return None
    return max(present, key=lambda label: LABEL_RANK[label])




# --------------------------------------------------------------------------
# Structure — adapter table, index, graph
# --------------------------------------------------------------------------

MAX_SCAN_BYTES = 1024 * 1024  # larger files are not scanned: structure unknown

TS_EXTS = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts")
# `.js` written in a TS import usually names a `.ts` source (ESM-style specifiers).
TS_SWAPS = {".js": (".ts", ".tsx"), ".jsx": (".tsx",), ".mjs": (".mts",),
            ".cjs": (".cts",)}
PY_ROOTS = ("", "src/", "lib/")

_TS_PATTERNS = (
    re.compile(r"""(?:^|[\s;}])from\s*['"]([^'"]+)['"]"""),  # import/export … from
    re.compile(r"""^\s*import\s*['"]([^'"]+)['"]"""),  # bare import 'x'
    re.compile(r"""\brequire\s*\(\s*['"]([^'"]+)['"]\s*\)"""),
    re.compile(r"""\bimport\s*\(\s*['"]([^'"]+)['"]\s*\)"""),
)
_PY_IMPORT_RE = re.compile(r"^\s*import\s+(.+)$")
_PY_FROM_RE = re.compile(r"^\s*from\s+(\.*)([\w.]*)\s+import\s+(.+)$")
_GO_SINGLE_RE = re.compile(r'^import\s+(?:[\w.]+\s+)?"([^"]+)"')
_GO_BLOCK_START_RE = re.compile(r"^import\s*\(\s*$")
_GO_BLOCK_LINE_RE = re.compile(r'^(?:[\w.]+\s+)?"([^"]+)"')
_GO_MODULE_RE = re.compile(r"^\s*module\s+\"?([^\s\"]+)\"?")


def _lines(text: str, comment: Tuple[str, ...]) -> Iterable[str]:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith(comment):
            yield line


def _extract_ts(text: str) -> List[Any]:
    specs: List[str] = []
    for line in _lines(text, ("//", "/*", "*")):
        for pattern in _TS_PATTERNS:
            specs.extend(pattern.findall(line))
    return list(dict.fromkeys(specs))


def _py_names(chunk: str) -> List[str]:
    chunk = chunk.split("#", 1)[0].strip().strip("()\\").strip()
    names = []
    for part in chunk.split(","):
        name = part.strip().split(" as ", 1)[0].strip().strip("()")
        if name:
            names.append(name)
    return names


def _extract_py(text: str) -> List[Any]:
    specs: List[Tuple[int, str, Tuple[str, ...]]] = []
    for line in _lines(text, ("#",)):
        m = _PY_FROM_RE.match(line)
        if m:
            specs.append((len(m.group(1)), m.group(2),
                          tuple(n for n in _py_names(m.group(3)) if n != "*")))
            continue
        m = _PY_IMPORT_RE.match(line)
        if m:
            for name in _py_names(m.group(1)):
                specs.append((0, name, ()))
    return list(dict.fromkeys(specs))


def _extract_go(text: str) -> List[Any]:
    specs: List[str] = []
    in_block = False
    for line in _lines(text, ("//",)):
        stripped = line.strip()
        if in_block:
            if stripped.startswith(")"):
                in_block = False
                continue
            m = _GO_BLOCK_LINE_RE.match(stripped)
            if m:
                specs.append(m.group(1))
        elif _GO_BLOCK_START_RE.match(stripped):
            in_block = True
        else:
            m = _GO_SINGLE_RE.match(stripped)
            if m:
                specs.append(m.group(1))
    return list(dict.fromkeys(specs))


class GraphContext(NamedTuple):
    files: frozenset  # every tracked path (resolution targets)
    # (prefix, suffix, targets, wildcard); exact patterns first, then longest prefix
    ts_aliases: List[Tuple[str, str, List[str], bool]]
    py_index: Dict[str, str]  # dotted module -> path
    go_modules: List[Tuple[str, str]]  # (module path, dir), longest first
    go_packages: Dict[str, List[str]]  # dir -> non-test .go files


# A resolution outcome: a set of target paths, EXTERNAL (no edge, not counted),
# or UNRESOLVED (project-internal but not found -> `partial`).
EXTERNAL = "external"
UNRESOLVED = "unresolved"


def _join(base: str, spec: str) -> Optional[str]:
    import posixpath

    joined = posixpath.normpath(posixpath.join(base, spec)) if base else \
        posixpath.normpath(spec)
    if joined == ".." or joined.startswith("../") or joined.startswith("/"):
        return None
    return "" if joined == "." else joined


def _probe_ts(ctx: GraphContext, base: Optional[str]) -> Optional[str]:
    if base is None:
        return None
    candidates = [base] + [base + ext for ext in TS_EXTS]
    for ext, swaps in TS_SWAPS.items():
        if base.endswith(ext):
            candidates += [base[: -len(ext)] + swap for swap in swaps]
    prefix = base + "/" if base else ""
    candidates += [prefix + "index" + ext for ext in TS_EXTS]
    for candidate in candidates:
        if candidate in ctx.files:
            return candidate
    return None


def _resolve_ts(spec: Any, importer: str, ctx: GraphContext) -> Any:
    import posixpath

    if spec.startswith("./") or spec.startswith("../") or spec in (".", ".."):
        hit = _probe_ts(ctx, _join(posixpath.dirname(importer), spec))
        return {hit} if hit else UNRESOLVED
    for prefix, suffix, targets, wildcard in ctx.ts_aliases:
        if not wildcard:
            if spec != prefix:
                continue
            middle = ""
        elif spec.startswith(prefix) and spec.endswith(suffix) and \
                len(spec) >= len(prefix) + len(suffix):
            middle = spec[len(prefix): len(spec) - len(suffix)]
        else:
            continue
        if not targets:
            return EXTERNAL  # every target is outside the repository
        for target in targets:
            hit = _probe_ts(ctx, _join("", target.replace("*", middle, 1)))
            if hit:
                return {hit}
        if wildcard and not prefix:
            return EXTERNAL  # a catch-all `*` that names nothing: a bare package
        return UNRESOLVED  # a project alias that names nothing
    return EXTERNAL


def _py_module_path(ctx: GraphContext, dotted: str) -> Optional[str]:
    return ctx.py_index.get(dotted)


def _py_path_candidates(ctx: GraphContext, stem: str) -> Optional[str]:
    """`stem.py`, else the package `stem/__init__.py`."""
    candidates = [stem + ".py", stem + "/__init__.py"] if stem else ["__init__.py"]
    for candidate in candidates:
        if candidate in ctx.files:
            return candidate
    return None


def _resolve_py(spec: Any, importer: str, ctx: GraphContext) -> Any:
    import posixpath

    level, module, names = spec
    if level == 0:
        hits = set()
        if names:  # `from a.b import c`: a.b.c (a submodule) per name, else a.b
            for name in names:
                hit = _py_module_path(ctx, module + "." + name)
                if hit:
                    hits.add(hit)
            if len(hits) < len(names):
                hit = _py_module_path(ctx, module)
                if hit:
                    hits.add(hit)
        else:  # `import a.b.c`: the module, else its nearest indexed parent package
            parts = module.split(".")
            for i in range(len(parts), 0, -1):
                hit = _py_module_path(ctx, ".".join(parts[:i]))
                if hit:
                    hits.add(hit)
                    break
        return hits or EXTERNAL
    base: Optional[str] = posixpath.dirname(importer)
    for _ in range(level - 1):
        if not base:
            return UNRESOLVED
        base = posixpath.dirname(base)
    stem = "/".join(p for p in [base or ""] + module.split(".") if p)
    hits = set()
    for name in names:
        hit = _py_path_candidates(ctx, "/".join(p for p in (stem, name) if p))
        if hit:
            hits.add(hit)
    if not hits or len(hits) < len(names):
        hit = _py_path_candidates(ctx, stem)
        if hit:
            hits.add(hit)
    return hits or UNRESOLVED


def _resolve_go(spec: Any, importer: str, ctx: GraphContext) -> Any:
    for module, directory in ctx.go_modules:
        if spec == module or spec.startswith(module + "/"):
            rest = spec[len(module):].lstrip("/")
            pkg_dir = "/".join(p for p in (directory, rest) if p)
            members = ctx.go_packages.get(pkg_dir)
            return set(members) if members else UNRESOLVED
    return EXTERNAL


# name -> (extensions, extract(text) -> specs, resolve(spec, importer, ctx))
ADAPTERS: Dict[str, Tuple[Tuple[str, ...], Any, Any]] = {
    "ts-js": (TS_EXTS, _extract_ts, _resolve_ts),
    "python": ((".py",), _extract_py, _resolve_py),
    "go": ((".go",), _extract_go, _resolve_go),
}


def adapter_for(path: str) -> Optional[str]:
    for name, (exts, _, _) in ADAPTERS.items():
        if path.endswith(exts):
            return name
    return None


def _strip_jsonc(text: str) -> str:
    """Drop // and /* */ comments outside strings, then trailing commas."""
    out = []
    i, n = 0, len(text)
    in_string = False
    while i < n:
        ch = text[i]
        if in_string:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_string = False
            i += 1
        elif ch == '"':
            in_string = True
            out.append(ch)
            i += 1
        elif text.startswith("//", i):
            end = text.find("\n", i)
            i = n if end < 0 else end
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = n if end < 0 else end + 2
        else:
            out.append(ch)
            i += 1
    return re.sub(r",(\s*[}\]])", r"\1", "".join(out))


def _read_text(root: Path, path: str) -> Optional[str]:
    """A regular file's text, or None: never follows a symlink or opens a device,
    FIFO or socket (a tracked `x.ts -> /dev/zero` must not hang the scan)."""
    full = root / path
    try:
        if not stat.S_ISREG(os.lstat(full).st_mode):
            return None
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        fd = os.open(full, flags)
        with os.fdopen(fd, "rb") as handle:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                return None  # swapped between the lstat and the open
            data = handle.read(MAX_SCAN_BYTES + 1)  # a size lie cannot matter
    except OSError:
        return None
    if len(data) > MAX_SCAN_BYTES:
        return None
    return data.decode("utf-8", errors="replace")


def _ts_aliases(root: Path, files: frozenset
                ) -> List[Tuple[str, str, List[str], bool]]:
    for name in ("tsconfig.json", "jsconfig.json"):
        if name not in files:
            continue
        text = _read_text(root, name)
        try:
            config = json.loads(_strip_jsonc(text or ""))
            options = config.get("compilerOptions") or {}
            base_url = options.get("baseUrl") or "."
            paths = options.get("paths") or {}
            aliases = []
            for pattern, targets in paths.items():
                if not isinstance(targets, list):
                    continue
                wildcard = "*" in pattern
                prefix, _, suffix = pattern.partition("*")
                # A target outside the repo (`../x/*`, an absolute target or baseUrl)
                # maps to nothing — never to "" (the root), which hits a root index.ts.
                joined = [j for j in (_join("", f"{base_url}/{t}") for t in targets
                                      if isinstance(t, str) and not t.startswith("/"))
                          if j is not None]
                aliases.append((prefix, suffix, joined, wildcard))
            aliases.sort(key=lambda a: (a[3], -len(a[0])))
            return aliases
        except (ValueError, AttributeError, TypeError, RecursionError):
            return []  # an unparseable config skips aliases silently
    return []


def _py_index(files: Iterable[str]) -> Dict[str, str]:
    index: Dict[str, str] = {}
    for root in PY_ROOTS:
        for path in files:
            if not path.endswith(".py") or not path.startswith(root):
                continue
            rel = path[len(root):-3]
            if rel.endswith("/__init__"):
                rel = rel[: -len("/__init__")]
            elif rel == "__init__":
                continue
            dotted = rel.replace("/", ".")
            if all(part.isidentifier() for part in dotted.split(".")):
                index.setdefault(dotted, path)
    return index


def _go_context(root: Path, files: Iterable[str]
                ) -> Tuple[List[Tuple[str, str]], Dict[str, List[str]]]:
    import posixpath

    modules = []
    packages: Dict[str, List[str]] = {}
    for path in files:
        if posixpath.basename(path) == "go.mod":
            for line in (_read_text(root, path) or "").splitlines():
                m = _GO_MODULE_RE.match(line)
                if m:
                    modules.append((m.group(1), posixpath.dirname(path)))
                    break
        elif path.endswith(".go") and not path.endswith("_test.go"):
            packages.setdefault(posixpath.dirname(path), []).append(path)
    modules.sort(key=lambda m: -len(m[0]))
    return modules, packages


class Graph(NamedTuple):
    available: bool
    reason: Optional[str]
    languages: List[str]
    files_scanned: int
    out: Dict[str, set]
    inn: Dict[str, set]
    status: Dict[str, str]  # ok | partial (files with no entry: unknown)
    unresolved: Dict[str, int]
    source: str = "regex"  # graph | regex: who built the edges (FR-007)
    graph: Optional[Dict[str, Any]] = None  # the `structure.graph` block

    def summary(self) -> Dict[str, Any]:
        return {"available": self.available, "reason": self.reason,
                "languages": self.languages, "files_scanned": self.files_scanned,
                "source": self.source, "graph": self.graph}


def scan_structure(root: Path, tracked: List[str], graph_files: List[str]) -> Graph:
    """Import graph over `graph_files` (tracked minus excludes)."""
    all_files = frozenset(tracked)
    nodes = set(graph_files)
    go_modules, go_packages = _go_context(root, tracked)
    ctx = GraphContext(all_files, _ts_aliases(root, all_files), _py_index(tracked),
                       go_modules, go_packages)
    out: Dict[str, set] = {}
    inn: Dict[str, set] = {}
    status: Dict[str, str] = {}
    unresolved: Dict[str, int] = {}
    languages = set()
    scanned = 0
    for path in graph_files:
        name = adapter_for(path)
        if name is None:
            continue
        text = _read_text(root, path)
        if text is None:
            continue  # too large or unreadable: structure unknown
        _, extract, resolve = ADAPTERS[name]
        languages.add(name)
        scanned += 1
        targets: set = set()
        missing = 0
        for spec in extract(text):
            result = resolve(spec, path, ctx)
            if result == UNRESOLVED:
                missing += 1
            elif result != EXTERNAL:
                targets |= {t for t in result if t != path and t in nodes}
        out[path] = targets
        for target in targets:
            inn.setdefault(target, set()).add(path)
        status[path] = "partial" if missing else "ok"
        unresolved[path] = missing
    if not scanned:
        return Graph(False, "no-adapter", [], 0, {}, {}, {}, {})
    return Graph(True, None, sorted(languages), scanned, out, inn, status, unresolved)


# `export * from`, `export * as x from`, `export { … } from`, and each with `type` after
# `export`; DOTALL so a brace list over several lines matches. The brace list may hold no
# brace. That class keeps the scan linear: an unclosed `export {` stops at the next brace,
# so it never rescans to the end of the file.
_REEXPORT_RE = re.compile(
    r"""\bexport\s+(?:type\s*)?(?:\*(?:\s+as\s+[\w$]+)?|\{[^{}]*\})"""
    r"""\s*from\s*['"]([^'"]+)['"]""", re.DOTALL)
_GLOB_CHARS = frozenset("*?[]{}!")


def _package_entry(meta: Dict[str, Any]) -> Optional[str]:
    """The entry a package.json names: `exports["."]` (a string, or its `import` or
    `default` member), else `main`; None when it names neither."""
    exports = meta.get("exports")
    dot = exports.get(".") if isinstance(exports, dict) and "." in exports else exports
    if isinstance(dot, str):
        return dot
    if isinstance(dot, dict):
        for key in ("import", "default"):
            if isinstance(dot.get(key), str):
                return dot[key]
    main = meta.get("main")
    return main if isinstance(main, str) else None


def _workspace_entries(root: Path, ctx: GraphContext, nodes: set) -> Dict[str, str]:
    """Workspace package name -> its entry file, for entries in NODES. The packages come
    from the root package.json `workspaces` (a list, or `{packages: [...]}`): `dir/*` is
    every tracked `dir/<name>/package.json`, a literal pattern is that directory. Other
    globs are skipped; an unreadable or unparseable package.json gives nothing."""
    import posixpath

    def load(path: str) -> Dict[str, Any]:
        if path not in ctx.files:
            return {}
        try:
            meta = json.loads(_read_text(root, path) or "")
        except (ValueError, RecursionError):  # deep nesting raises RecursionError
            return {}
        return meta if isinstance(meta, dict) else {}

    patterns = load("package.json").get("workspaces")
    if isinstance(patterns, dict):
        patterns = patterns.get("packages")
    if not isinstance(patterns, list):
        return {}
    dirs = set()
    for pattern in patterns:
        norm = _join("", pattern) if isinstance(pattern, str) else None
        if not norm:
            continue
        wildcard = norm.endswith("/*")
        base = norm[:-2] if wildcard else norm
        if _GLOB_CHARS & set(base):
            continue  # `**`, `?`, `[…]`, `{…}`, `!`: not expanded
        if not wildcard:
            dirs.add(base)
            continue
        for path in ctx.files:
            pkg_dir = posixpath.dirname(path)
            if posixpath.basename(path) == "package.json" and \
                    posixpath.dirname(pkg_dir) == base:
                dirs.add(pkg_dir)
    entries: Dict[str, str] = {}
    for pkg_dir in sorted(dirs):
        meta = load(pkg_dir + "/package.json")
        name = meta.get("name")
        if not isinstance(name, str) or not name or name in entries:
            continue
        target = _package_entry(meta)
        entry = _probe_ts(ctx, _join(pkg_dir, target) if target is not None
                         else pkg_dir + "/index")
        if entry in nodes:
            entries[name] = entry
    return entries


def reexport_edges(root: Path, files: Sequence[str], tracked: Sequence[str]
                   ) -> Dict[str, set]:
    """The edges a codegraph index lacks (ADR 0017), importer -> imported, both in
    FILES: each `export … from` of a TS/JS file, resolved like the regex scanner does,
    and each bare import of a workspace package name, to that package's entry file.
    Each file is read once with `_read_text`; an unreadable file adds nothing, and
    nothing here counts as unresolved."""
    all_files = frozenset(tracked)
    ctx = GraphContext(all_files, _ts_aliases(root, all_files), {}, [], {})
    nodes = set(files)
    packages = _workspace_entries(root, ctx, nodes)
    edges: Dict[str, set] = {}
    for path in files:
        if adapter_for(path) != "ts-js":
            continue
        text = _read_text(root, path)
        if text is None:
            continue
        targets: set = set()
        code = "\n".join(_lines(text, ("//", "/*", "*")))
        for spec in _REEXPORT_RE.findall(code):
            result = _resolve_ts(spec, path, ctx)
            if isinstance(result, set):
                targets |= result
        if packages:
            for spec in _extract_ts(text):
                if spec in packages:
                    targets.add(packages[spec])
        targets = {t for t in targets if t != path and t in nodes}
        if targets:
            edges[path] = targets
    return edges


def graph_structure(root: Path, tracked: List[str], graph_files: List[str],
                    selection: Any) -> Tuple[Graph, Any]:
    """The provider swap: the codegraph index when SELECTION is available, else
    the regex scan. Returns the Graph and the Selection, marked `failed` when the
    database cannot be read, or holds none of GRAPH_FILES (`graph-empty`). Every
    row, label and blast runs on either."""
    if selection.available:
        try:
            found = _codegraph.read_file_graph(selection.index_root, root, graph_files)
            if not found.files:
                raise _codegraph.GraphUnavailable("graph-empty")
        except _codegraph.GraphUnavailable as exc:
            selection = selection._replace(available=False, source="regex",
                                           state="failed", reason=exc.reason)
        else:
            added = 0
            for a, targets in reexport_edges(root, found.files, tracked).items():
                mine = found.out.setdefault(a, set())
                for b in targets - mine:
                    mine.add(b)
                    found.inn.setdefault(b, set()).add(a)
                    added += 1
            block = dict(selection.to_json(), outside_repo=found.outside_repo,
                         reexport_edges=added)
            return Graph(True, None, found.languages, len(found.files), found.out,
                         found.inn, {p: "ok" for p in found.files},
                         {p: 0 for p in found.files}, "graph", block), selection
    block = dict(selection.to_json(), outside_repo=None, reexport_edges=None)
    return scan_structure(root, tracked, graph_files)._replace(graph=block), selection


def structure_unavailable(reason: str) -> Dict[str, Any]:
    return {"available": False, "reason": reason, "languages": [], "files_scanned": 0,
            "source": None, "graph": None}


def blast_radius(graph: Graph, seeds: Sequence[str], limit: int,
                 extra: Iterable[str] = ()) -> Dict[str, Any]:
    """Reverse-adjacency BFS from the seeds; cycle-safe; seeds excluded. EXTRA
    (the tests the graph reaches) joins the reached files."""
    import posixpath
    from collections import deque

    seen = set(seeds)
    queue = deque(sorted(seen))
    reached: set = set()
    while queue:
        current = queue.popleft()
        for importer in graph.inn.get(current, ()):
            if importer not in seen:
                seen.add(importer)
                reached.add(importer)
                queue.append(importer)
    reached |= set(extra) - set(seeds)
    files = sorted(reached)
    by_dir = Counter(posixpath.dirname(f) or "." for f in files)
    return {
        "size": len(files),
        "files": files[:limit],
        "truncated": len(files) > limit,
        "by_dir": dict(sorted(by_dir.items())),
        "unknown_seeds": sorted(s for s in set(seeds) if s not in graph.status),
        "tests": None,  # graph only: the test files the seeds reach
        "tests_reason": None,  # graph only: why `tests` is missing
    }


# --------------------------------------------------------------------------
# Aggregate — file rows and `--by-dir`
# --------------------------------------------------------------------------


def _days(now: Optional[int], then: Optional[int]) -> Optional[int]:
    if then is None or now is None:
        return None
    return max(0, (now - then) // SECONDS_PER_DAY)


def build_rows(repo: Repo, population: List[str], traj: Optional[Trajectory],
               graph: Optional[Graph]) -> List[Dict[str, Any]]:
    """One row per population file, labelled over the whole population."""
    rows: List[Dict[str, Any]] = []
    for path in population:
        row: Dict[str, Any] = {"path": path}
        if traj is not None:
            acc = traj.stats.get(path) or _Acc()
            commits = acc.commits
            top = max(acc.authors.values()) if acc.authors else 0
            row.update({
                "commits": commits,
                "fixes": acc.fixes,
                "fix_rate": round(acc.fixes / commits, 2) if commits else 0.0,
                "age_days": _days(repo.now, acc.first),
                "stale_days": _days(repo.now, acc.last),
                "authors": len(acc.authors),
                "top_share": round(top / commits, 2) if commits else 0.0,
            })
        else:
            row.update({k: None for k in ("commits", "fixes", "fix_rate", "age_days",
                                          "stale_days", "authors", "top_share")})
        known = graph is not None and path in graph.status
        row.update({
            "fan_in": len(graph.inn.get(path, ())) if known else None,
            "fan_out": len(graph.out.get(path, ())) if known else None,
            "unresolved": graph.unresolved[path] if known else None,
            "structure": graph.status[path] if known else "unknown",
        })
        rows.append(row)
    columns = {name: quartile_labels([r[name] for r in rows])
               for name in LABELLED_SIGNALS}
    for i, row in enumerate(rows):
        labels = {name: columns[name][i] for name in LABELLED_SIGNALS}
        if row["commits"] is not None and row["commits"] < MIN_COMMITS_FOR_FIX_RATE:
            labels["fix_rate"] = "low"
        row["labels"] = labels
        row["risk"] = max_label(labels["commits"], labels["fix_rate"])
    return rows


def _risk_rank(label: Optional[str]) -> int:
    return LABEL_RANK[label] if label is not None else -1


def sort_rows(rows: List[Dict[str, Any]], key: str = "path") -> List[Dict[str, Any]]:
    return sorted(rows, key=lambda r: (-_risk_rank(r["risk"]), -(r["fixes"] or 0),
                                       -(r["commits"] or 0), r[key]))


def dir_of(path: str, depth: int) -> str:
    parts = path.split("/")[:-1]
    return "/".join(parts[:depth]) or "."


def aggregate_dirs(rows: List[Dict[str, Any]], depth: int, traj: Optional[Trajectory],
                   graph: Optional[Graph], own_known: bool = False
                   ) -> List[Dict[str, Any]]:
    """Directory rows over the population rows: distinct commits (a multi-file
    commit is one commit), max labels, importer union minus the dir's own files.
    OWN_KNOWN: the trajectory marked the current identity's commits, so each row
    gets `own_share` and `unfamiliar`; otherwise both are null."""
    members: Dict[str, List[Dict[str, Any]]] = {}
    for row in rows:
        members.setdefault(dir_of(row["path"], depth), []).append(row)
    out = []
    for directory, group in members.items():
        own = {r["path"] for r in group}
        entry: Dict[str, Any] = {"dir": directory, "files": len(group)}
        if traj is not None:
            commit_ids: set = set()
            fix_ids: set = set()
            own_ids: set = set()
            for path in own:
                acc = traj.stats.get(path)
                if acc is not None:
                    commit_ids |= acc.commit_ids
                    fix_ids |= acc.fix_ids
                    own_ids |= acc.own_ids
            commits = len(commit_ids)
            entry.update({"commits": commits, "fixes": len(fix_ids),
                          "fix_rate": round(len(fix_ids) / commits, 2)
                          if commits else 0.0})
            if own_known:
                # The flag follows the rounded share the row shows, so a row never says
                # `own_share: 0.1` and `unfamiliar: true` at once.
                share = round(len(own_ids) / commits, 2) if commits else 0.0
                entry.update({"own_share": share,
                              "unfamiliar": share < UNFAMILIAR_OWN_SHARE})
            else:
                entry.update({"own_share": None, "unfamiliar": None})
        else:
            entry.update({"commits": None, "fixes": None, "fix_rate": None,
                          "own_share": None, "unfamiliar": None})
        known = [p for p in own if graph is not None and p in graph.status]
        if known:
            importers: set = set()
            for path in known:
                importers |= graph.inn.get(path, set())  # type: ignore[union-attr]
            entry["fan_in"] = len(importers - own)
        else:
            entry["fan_in"] = None
        entry["labels"] = {name: max_label(*(r["labels"][name] for r in group))
                           for name in LABELLED_SIGNALS}
        entry["risk"] = max_label(*(r["risk"] for r in group))
        out.append(entry)
    return out


# --------------------------------------------------------------------------
# Suspects
# --------------------------------------------------------------------------

PROXIMITY_SELF = 1.0
PROXIMITY_IMPORT = 0.75
PROXIMITY_SAME_DIR = 0.5
STALENESS_SCALE_DAYS = 90


def rank_suspects(rows: List[Dict[str, Any]], traj: Trajectory,
                  graph: Optional[Graph], symptoms: Sequence[str]
                  ) -> List[Dict[str, Any]]:
    """score = fix_rate × min(1, commits/3) × 1/(1 + stale/90) × proximity."""
    import posixpath

    by_path = {r["path"]: r for r in rows}
    proximity: Dict[str, float] = {}

    def offer(path: str, value: float) -> None:
        if path in by_path and proximity.get(path, 0.0) < value:
            proximity[path] = value

    for symptom in symptoms:
        offer(symptom, PROXIMITY_SELF)
        if graph is not None:
            for neighbour in graph.inn.get(symptom, set()) | graph.out.get(symptom, set()):
                offer(neighbour, PROXIMITY_IMPORT)
        parent = posixpath.dirname(symptom)
        for path in by_path:
            if posixpath.dirname(path) == parent:
                offer(path, PROXIMITY_SAME_DIR)
    out = []
    for path, prox in proximity.items():
        row = by_path[path]
        acc = traj.stats.get(path)
        commits = acc.commits if acc else 0
        fix_rate = acc.fixes / commits if acc and commits else 0.0
        stale = row["stale_days"]
        recency = 1.0 / (1.0 + stale / STALENESS_SCALE_DAYS) if stale is not None else 0.0
        score = fix_rate * min(1.0, commits / MIN_COMMITS_FOR_FIX_RATE) * recency * prox
        out.append({"path": path, "score": round(score, 2), "proximity": prox,
                    "fix_rate": row["fix_rate"], "commits": row["commits"],
                    "stale_days": stale, "fan_in": row["fan_in"]})
    out.sort(key=lambda s: (-s["score"], s["path"]))
    return out


# --------------------------------------------------------------------------
# Render
# --------------------------------------------------------------------------

TABLE_COLUMNS = ("path", "commits", "fix%", "age", "stale", "auth", "top%", "in",
                 "out", "risk")
DIR_COLUMNS = ("dir", "files", "commits", "fix%", "in", "risk")
SUSPECT_COLUMNS = ("path", "score", "prox", "fix%", "commits", "stale", "in")


def _cell(value: Any, percent: bool = False) -> str:
    if value is None:
        return "-"
    if percent:
        return str(int(round(value * 100)))
    return str(value)


def _grid(header: Sequence[str], body: List[Sequence[str]]) -> List[str]:
    """First column left-aligned, the last left-aligned, the rest right-aligned."""
    table = [tuple(header)] + [tuple(line) for line in body]
    widths = [max(len(line[i]) for line in table) for i in range(len(header))]
    lines = []
    for line in table:
        cells = [line[0].ljust(widths[0])]
        cells += [cell.rjust(widths[i + 1]) for i, cell in enumerate(line[1:-1])]
        cells.append(line[-1])
        lines.append("  ".join(cells).rstrip())
    if not body:
        lines.append("(no rows)")
    return lines


def render_files(rows: List[Dict[str, Any]]) -> List[str]:
    return _grid(TABLE_COLUMNS, [(
        r["path"], _cell(r["commits"]), _cell(r["fix_rate"], True),
        _cell(r["age_days"]), _cell(r["stale_days"]), _cell(r["authors"]),
        _cell(r["top_share"], True), _cell(r["fan_in"]), _cell(r["fan_out"]),
        _cell(r["risk"]),
    ) for r in rows])


def render_dirs(dirs: List[Dict[str, Any]]) -> List[str]:
    return _grid(DIR_COLUMNS, [(
        d["dir"], _cell(d["files"]), _cell(d["commits"]), _cell(d["fix_rate"], True),
        _cell(d["fan_in"]), _cell(d["risk"]),
    ) for d in dirs])


def render_blast(blast: Optional[Dict[str, Any]]) -> List[str]:
    if blast is None:
        return ["blast radius: unavailable (no import structure)"]
    more = f" (showing {len(blast['files'])})" if blast["truncated"] else ""
    lines = [f"blast radius: {blast['size']} files{more}"]
    lines += [f"  {path}" for path in blast["files"]]
    if blast["by_dir"]:
        lines.append("by dir: " + ", ".join(f"{d} {n}" for d, n in
                                           blast["by_dir"].items()))
    unknown = blast["unknown_seeds"]
    if unknown:
        more = f" (+{len(unknown) - 10} more)" if len(unknown) > 10 else ""
        lines.append(f"unknown seeds: {', '.join(unknown[:10])}{more}")
    if blast.get("tests") is not None:
        lines.append(f"tests reached: {len(blast['tests'])} files")
        lines += [f"  {path}" for path in blast["tests"]]
    elif blast.get("tests_reason"):
        lines.append(f"tests reached: unavailable ({blast['tests_reason']})")
    return lines


def render_suspects(suspects: List[Dict[str, Any]]) -> List[str]:
    return _grid(SUSPECT_COLUMNS, [(
        s["path"], f"{s['score']:.2f}", f"{s['proximity']:.2f}",
        _cell(s["fix_rate"], True), _cell(s["commits"]), _cell(s["stale_days"]),
        _cell(s["fan_in"]),
    ) for s in suspects])


def emit(payload: Dict[str, Any], as_json: bool, lines: Sequence[str] = ()) -> None:
    if as_json:
        text = json.dumps(payload, sort_keys=True, indent=2)
        if "ui" in payload:
            # `hotspots`: the UI flag first, so a reader of the head sees it (FR-025).
            ordered = json.loads(text)
            head = {"ui": ordered.pop("ui")}
            if "type_surface" in ordered:
                # `hotspots --diff`: the type surface second and its value first, so
                # the same reader sees it too (#95).
                surface = ordered.pop("type_surface")
                if isinstance(surface, dict) and "value" in surface:
                    surface = {"value": surface.pop("value"), **surface}
                head["type_surface"] = surface
            text = json.dumps({**head, **ordered}, indent=2)
        sys.stdout.write(text + "\n")
    elif not payload["available"]:
        advisory = f"{payload['advisory']}\n" if payload.get("advisory") else ""
        sys.stdout.write(f"{advisory}signals unavailable: {payload['reason']}\n")
    else:
        sys.stdout.write("\n".join(lines) + "\n")


# --------------------------------------------------------------------------
# Type surface — does a `--diff` change touch code? (#87, ADR 0037 amended 2026-11-28)
# --------------------------------------------------------------------------

# The rule lives here only. The review skill names the `type_surface` key and its three
# values (true, false, null), never these lists, so the two cannot drift. A file counts
# by its family alone: no line of it is read (the user's decision of 2026-11-28).

# The `type_surface` families: the code families below, `interface` (a schema file),
# `none` (no type surface) and `unknown`.
Family = Literal["typescript", "python", "go", "rust", "jvm", "interface", "none",
                 "unknown"]

_FAMILY_EXTS: Dict[Family, str] = {
    "typescript": ".ts .tsx .mts .cts .js .jsx .mjs .cjs .vue .svelte",
    "python": ".py .pyi",
    "go": ".go",
    "rust": ".rs",
    "jvm": ".java .kt .kts .scala .cs .fs .swift",
}
_EXT_FAMILY: Dict[str, Family] = {ext: family for family, exts in _FAMILY_EXTS.items()
                                  for ext in exts.split()}
_INTERFACE_EXTS = frozenset(".proto .graphql .gql .thrift .avsc .avdl".split())
_NO_SURFACE_EXTS = frozenset((
    ".md .rst .txt .adoc .json .yml .yaml .toml .ini .cfg .lock .sql .css .scss .html"
    " .sh .bash .zsh .ps1 .png .jpg .jpeg .gif .svg .webp .ico .bmp .avif"
    " .woff .woff2 .ttf .otf .eot").split())
_CI_DIRS = (".github/", ".circleci/")


def surface_family(path: str) -> Family:
    """The `type_surface` family of PATH. The interface patterns come first, because a
    schema file is JSON or YAML; CI paths and migrations come before the code
    extensions, because a migration or a CI script declares no API."""
    name = path.rsplit("/", 1)[-1].lower()
    ext = os.path.splitext(name)[1]
    if (ext in _INTERFACE_EXTS or name.endswith(".schema.json")
            or name.startswith(("openapi.", "swagger."))):
        return "interface"
    if (path.startswith(_CI_DIRS) or name == ".gitlab-ci.yml"
            or "migrations" in path.lower().split("/")[:-1]):
        return "none"
    if ext in _EXT_FAMILY:
        return _EXT_FAMILY[ext]
    if ext in _NO_SURFACE_EXTS or name.startswith(".env"):
        return "none"
    return "unknown"


def _is_python_cache(path: str) -> bool:
    """PATH is under a `__pycache__/` directory or names a `.pyc` file."""
    return "__pycache__" in path.split("/")[:-1] or path.endswith(".pyc")


def type_surface(repo: Repo, changed: Iterable[str],
                 exclude: Sequence[str]) -> Dict[str, Any]:
    """`hotspots --diff --json`'s `type_surface`: `{value, files: [{path, family,
    surface}]}` over CHANGED (from `diff_files`) plus the untracked files, without the
    paths EXCLUDE leaves out of the population. `surface` is true for a code or interface
    family, false for `none`, null for `unknown`. `value` is true when any file has
    surface, null when none has and one is unknown, false otherwise. It tells the review
    whether to run the shape lens. An untracked Python cache (a `__pycache__/` directory
    at any depth, a `.pyc` file) is not listed: a tree with no `.gitignore` holds one
    after its tests ran (#122)."""
    out = git_out(repo.root, "ls-files", "--others", "--exclude-standard", "-z")
    # A trailing slash is an untracked nested repository, not a file.
    untracked = {p for p in out.split("\0")
                 if p and not p.endswith("/") and not _is_python_cache(p)}
    files: List[Dict[str, Any]] = []
    for path in sorted(p for p in set(changed) | untracked if not is_excluded(p, exclude)):
        family = surface_family(path)
        surface = None if family == "unknown" else family != "none"
        files.append({"path": path, "family": family, "surface": surface})
    flags = [f["surface"] for f in files]
    value = True if True in flags else (None if None in flags else False)
    return {"value": value, "files": files}


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

EPILOG = """\
exit codes:
  0  ok — including "signals unavailable": outside a git repository or with
     git missing (no-git), no commits yet (empty-history), a shallow clone
     (shallow: no trajectory), or no file any adapter reads (no-adapter: no
     structure). Table mode then prints one line
     `signals unavailable: <reason>`; --json reports available:false and the
     reason. Nothing is printed on stderr. When only one half is missing,
     table mode prints `trajectory unavailable: <reason>` (or `structure
     unavailable: <reason>`) above the table.
  1  infrastructure failure (git failed unexpectedly)
  2  usage error

configuration:
  the `## Code signals` section of .claude/shipgate.md — backticked values on
  the `Window`, `Fix pattern`, `Exclude` and `Ranking exclude` bullets. The
  files are read nearest first: the repository's, then the umbrella's (a
  parent that holds the setup sidecar .claude/shipgate.json or is itself a git
  work tree; a plain parent is not read), then the user file
  $CLAUDE_CONFIG_DIR/shipgate.md (else ~/.claude/shipgate.md). Each section
  comes whole from the nearest file that holds it with a value that is not a
  <placeholder>; sections never merge. `## Code signals` counts as present
  only with a usable backticked value. `Inherit: none` before the first
  section of the nearest project-side file (the repository's, else the
  umbrella's) drops the umbrella's files. --json lists the files read in
  `config.files`. Flags override the file; --exclude adds to the defaults.
  `Ranking exclude` replaces the release files `ranking` leaves out
  (CHANGELOG.md, plugin.json, marketplace.json); an empty value (``) leaves
  out none. The `Code graph` bullet of `## Code tooling` takes auto, off or
  root, backticked or bare (default auto). --graph overrides it. Any other
  value is a usage error.
  Labels are quartiles over the whole repository (or --scope); zero is always
  `low` and the quartiles run over the non-zero values (fewer than four, or no
  spread: `mid`). Positional paths and --diff only filter the rows shown;
  --diff shows every changed file unless --top is given. "Now" is HEAD's commit time.

structure:
  When codegraph is installed, the import graph comes from its index in
  .codegraph/, and `structure.source` is `graph`. The first run builds the
  index. A repository with more than 10,000 tracked files is not indexed
  automatically. Without codegraph, or with --graph off, a regex scanner reads
  TS/JS, Python and Go imports, and `structure.source` is `regex`. Under the
  regex scanner, other files report structure `unknown` with null fan-in/out.
  An unresolved relative import marks a file `partial`. Files over 1 MB,
  symlinks and special files are not scanned. Under the graph, `blast` also
  lists the test files the seeds reach (`blast.tests`).
  Table mode adds at most these lines at the top. The first run without
  codegraph prints one advisory line, once per project. A graph that fails
  prints `structure: regex (<reason>)`, and the regex result follows. A run
  that builds the index prints `code graph: indexed N files in S s, M MB`.

graph:
  `graph ACTION ARGS...` runs one codegraph query on the repository's index.
  ACTION is impact, callers, callees, affected, query, node or explore. Put
  the shipgate flags (--repo, --graph, --json) before ACTION. Everything after
  ACTION goes to codegraph unchanged. shipgate adds `-p <index root>`, and
  `-j` for every action except node and explore. node and explore print text.
  --json wraps the answer with the command, its arguments, the graph state and
  the result. When the graph is unavailable, no query runs. Table mode then
  prints `graph unavailable: <reason>`, --json reports available:false, and
  the exit code is 0.
"""


def _common_flags() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    common.add_argument("--repo", metavar="DIR", default=None,
                        help="repository to analyse (default: the git toplevel of "
                             "the current directory)")
    common.add_argument("--scope", metavar="PATH", default=None,
                        help="restrict the label population (and the rows) to this "
                             "repo-relative directory or file")
    common.add_argument("--window", metavar="MONTHS", type=int, default=None,
                        help=f"trajectory window in months, 1 to "
                             f"{MAX_WINDOW_MONTHS} (default {DEFAULT_WINDOW_MONTHS})")
    common.add_argument("--fix-pattern", metavar="RE", default=None,
                        help="regex (case-insensitive) a commit subject must match "
                             "to count as a fix")
    common.add_argument("--exclude", metavar="GLOB", action="append", default=None,
                        help="extra path glob to skip (repeatable; adds to the "
                             "defaults; a trailing / names a directory)")
    common.add_argument("--graph", choices=GRAPH_MODES, default=None,
                        help="code graph mode. auto uses codegraph when it is "
                             "installed. off uses the regex scanner. root uses the "
                             "umbrella's index (default: the Code graph bullet, "
                             "else auto)")
    common.add_argument("--json", action="store_true",
                        help="machine-readable output")
    return common


DEFAULT_TOP = 20
# The `graph` actions, and the ones that take `-j`: codegraph knowledge, so they
# live in `_codegraph`.
GRAPH_ACTIONS = _codegraph.GRAPH_ACTIONS
GRAPH_JSON_ACTIONS = _codegraph.GRAPH_JSON_ACTIONS


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="signals.py",
        description="shipgate code signals — per-file risk from git history and "
                    "import structure.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        # Exact flags only: skill prose is checked against this parser, and an
        # abbreviation would let a renamed flag keep "parsing".
        allow_abbrev=False,
    )
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")
    subparsers.required = True
    common = _common_flags()

    p_hot = subparsers.add_parser(
        "hotspots", parents=[common], allow_abbrev=False,
        help="per-file trajectory and structure signals, ranked by risk")
    p_hot.add_argument("paths", nargs="*", metavar="PATH",
                       help="only show rows under these repo-relative paths")
    p_hot.add_argument("--diff", metavar="REV", default=None,
                       help="only show files changed on REV...HEAD or uncommitted")
    p_hot.add_argument("--by-dir", metavar="DEPTH", type=int, default=None,
                       help="aggregate to directories DEPTH levels deep")
    p_hot.add_argument("--blast", action="store_true",
                       help="add the blast radius of the selected files")
    p_hot.add_argument("--top", metavar="N", type=int, default=None,
                       help=f"show at most N rows (default {DEFAULT_TOP}; every "
                            f"selected row with --diff)")

    p_blast = subparsers.add_parser(
        "blast", parents=[common], allow_abbrev=False,
        help="transitive importers (blast radius) of a file set")
    p_blast.add_argument("files", nargs="*", metavar="FILE",
                         help="seed files (repo-relative)")
    p_blast.add_argument("--diff", metavar="REV", default=None,
                         help="add files changed on REV...HEAD or uncommitted")
    p_blast.add_argument("--limit", metavar="N", type=int, default=50,
                         help="list at most N importers (default 50)")

    p_sus = subparsers.add_parser(
        "suspects", parents=[common], allow_abbrev=False,
        help="ranked suspect files near a symptom, for debugging")
    p_sus.add_argument("files", nargs="+", metavar="FILE",
                       help="the symptom's files (repo-relative)")
    p_sus.add_argument("--top", metavar="N", type=int, default=10,
                       help="show at most N suspects (default 10)")

    p_graph = subparsers.add_parser(
        "graph", parents=[common], allow_abbrev=False,
        help="one codegraph query (impact, callers, callees, affected, query, "
             "node, explore) on the repository's index")
    p_graph.add_argument("action", choices=GRAPH_ACTIONS, metavar="ACTION",
                         help=f"one of {', '.join(GRAPH_ACTIONS)}")
    p_graph.add_argument("args", nargs=argparse.REMAINDER, metavar="ARGS",
                         help="passed to codegraph unchanged; put shipgate flags "
                              "before ACTION")
    return parser


def _norm_rel(root: Path, value: str) -> str:
    """A repo-relative POSIX path; '' means the whole repository."""
    p = Path(value)
    if p.is_absolute():
        try:
            p = p.resolve().relative_to(root)
        except ValueError as exc:
            raise UsageError(f"{value} is outside the repository {root}") from exc
    text = p.as_posix()
    while text.startswith("./"):
        text = text[2:]
    text = text.rstrip("/")
    return "" if text == "." else text


def _under(path: str, prefix: str) -> bool:
    return not prefix or path == prefix or path.startswith(prefix + "/")


def _start_dir(args: argparse.Namespace) -> Path:
    start = Path(args.repo).expanduser() if args.repo else Path.cwd()
    if not start.is_dir():
        raise UsageError(f"--repo {start}: not a directory")
    return start.resolve()


def _check_counts(args: argparse.Namespace) -> None:
    for name in ("top", "limit"):
        value = getattr(args, name, None)
        if value is not None and value < 0:
            raise UsageError(f"--{name} must be zero or more")
    by_dir = getattr(args, "by_dir", None)
    if by_dir is not None and by_dir < 1:
        raise UsageError("--by-dir must be 1 or more")


class Analysis(NamedTuple):
    repo: Optional[Repo]
    cfg: Config
    reason: Optional[str]  # repo-level: no-git | empty-history | shallow | None
    population: List[str]
    traj: Optional[Trajectory]
    traj_info: Dict[str, Any]
    graph: Optional[Graph]
    selection: Any = None  # the code graph preflight (`_codegraph.Selection`)
    # Why the dir rows' own share is unknown: no-identity, a trajectory reason, or
    # None when it is known. The identity itself is never kept here.
    own_reason: Optional[str] = None


def _configure(args: argparse.Namespace, repo: Path, start: Optional[Path] = None
               ) -> Config:
    loaded = load_config_layers(repo, start)
    return effective_config(loaded.values, loaded.source, args, loaded.files,
                            loaded.inherit, loaded.ui_globs)


def analyse(args: argparse.Namespace, want_traj: bool, want_struct: bool,
            want_own: bool = False) -> Analysis:
    start = _start_dir(args)
    try:
        repo = probe(start)
    except Unavailable as exc:
        cfg = _configure(args, start)
        return Analysis(None, cfg, exc.reason, [], None,
                        _unavailable_trajectory(exc.reason), None,
                        own_reason=exc.reason)
    cfg = _configure(args, repo.root, start)
    reason = "empty-history" if repo.head is None else (
        "shallow" if repo.shallow else None)
    tracked = tracked_files(repo)
    graph_files = [p for p in tracked if not is_excluded(p, cfg.exclude)]
    scope = _norm_rel(repo.root, args.scope) if args.scope else ""
    population = [p for p in graph_files if _under(p, scope)]
    traj = None
    traj_info = _unavailable_trajectory(reason or "not-requested")
    own_reason: Optional[str] = traj_info["reason"]
    if want_traj and reason is None:
        own = current_identity(repo.root) if want_own else None
        own_reason = (None if own is not None else "no-identity") if want_own \
            else "not-requested"
        traj = scan_trajectory(repo, cfg, own)
        traj_info = {"available": True, "reason": None,
                     "commits_scanned": traj.commits_scanned}
    graph = selection = None
    if want_struct:
        selection = graph_select(repo.root, cfg.code_graph, len(tracked))
        graph, selection = graph_structure(repo.root, tracked, graph_files, selection)
    return Analysis(repo, cfg, reason, population, traj, traj_info, graph, selection,
                    own_reason)


def _envelope(a: Analysis, reason: Optional[str]) -> Dict[str, Any]:
    payload = {
        "version": OUTPUT_VERSION,
        "available": reason is None,
        "reason": reason,
        "head": a.repo.head if a.repo else None,
        "config": a.cfg.to_json(),
    }
    if a.graph is not None:
        payload["structure"] = a.graph.summary()
    else:
        payload["structure"] = structure_unavailable(a.reason or "not-requested")
    if a.selection is not None and a.selection.advisory:
        payload["advisory"] = a.selection.advisory
    # JSON only: the table keeps the advisory-once rule (code-graph FR-004) for a
    # person reading it, and the map is built from the JSON.
    if a.selection is not None and a.selection.source != "graph":
        note = _codegraph.graph_note(a.selection.reason)
        if note:
            payload["graph_note"] = note
    return payload


# The risk ranking a phase carries into the journal (#10, ADR 0013): the top rows in
# this JSON's own order, each path cut to its last segments, three labels each.
RANKING_TOP = 5
RANKING_SEGMENTS = 3


def _ranking_path(path: str) -> str:
    return "/".join(path.split("/")[-RANKING_SEGMENTS:])


def ranking(rows: Sequence[Dict[str, Any]], structure: Dict[str, Any],
            reason: Optional[str] = None) -> Dict[str, Any]:
    """`{source, files: [{path, fix, churn, fan_in}]}` in ROWS' order, or `{source:
    none, unavailable}` when the signals are. ROWS must already be sorted. `files` is a
    list because the journal stores payloads with sorted keys. A path is its last
    segments unless another ranked file already holds that tail."""
    if reason is not None:
        return {"source": "none", "unavailable": reason}
    source = structure.get("source") if structure.get("available") else None
    files: List[Dict[str, Any]] = []
    seen = set()
    for row in rows:
        if len(files) == RANKING_TOP:
            break
        # Two files with one tail (`apps/a/src/index.ts`, `apps/b/src/index.ts`) are
        # two files: the later one keeps its full path instead of dropping out.
        path = _ranking_path(row["path"])
        if path in seen:
            path = row["path"]
        seen.add(path)
        labels = row.get("labels") or {}
        files.append({"path": path, "fix": labels.get("fix_rate"),
                      "churn": labels.get("commits"), "fan_in": labels.get("fan_in")})
    return {"source": source or "none", "files": files}


# How many UI paths `ui.sample` names (ADR 0031).
UI_SAMPLE = 3


def ui_flag(rows: Sequence[Dict[str, Any]], globs: Sequence[str]
            ) -> Optional[Dict[str, Any]]:
    """`hotspots --json`'s `ui`: null with no GLOBS; else `{files, sample}`, how many of
    ROWS are UI files by `_ui.is_ui` and the first UI_SAMPLE of them in ROWS' order.
    ROWS must already be sorted."""
    if not globs:
        return None
    paths = [row["path"] for row in rows if _ui.is_ui(row["path"], globs)]
    return {"files": len(paths), "sample": paths[:UI_SAMPLE]}


def _ui_line(ui: Optional[Dict[str, Any]]) -> List[str]:
    """Table mode: the first line when `ui` is not null (FR-025)."""
    if ui is None:
        return []
    count = ui["files"]
    verb = "file matches" if count == 1 else "files match"
    sample = f" ({', '.join(ui['sample'])})" if ui["sample"] else ""
    return [f"ui: {count} {verb} ui.globs{sample}"]


def _unavailable_trajectory(reason: str) -> Dict[str, Any]:
    return {"available": False, "reason": reason, "commits_scanned": 0}


def _graph(a: Analysis) -> Optional[Graph]:
    return a.graph if a.graph is not None and a.graph.available else None


def _half_notes(trajectory: Dict[str, Any], structure: Dict[str, Any]) -> List[str]:
    """Table mode: one line per missing half, so a column of dashes is explained."""
    lines = []
    if not trajectory["available"]:
        lines.append(f"trajectory unavailable: {trajectory['reason']}")
    if not structure["available"]:
        lines.append(f"structure unavailable: {structure['reason']}")
    return lines


def _megabytes(size: Any) -> str:
    return f"{size / 1_000_000:.1f}" if isinstance(size, (int, float)) else "-"


def _graph_notes(payload: Dict[str, Any]) -> List[str]:
    """Table mode: the advisory (once), a failed graph's reason, a fresh build."""
    lines = []
    if payload.get("advisory"):
        lines.append(payload["advisory"])
    structure = payload["structure"]
    graph = structure.get("graph") or {}
    if graph.get("state") == "failed":
        lines.append(f"structure: regex ({graph['reason']})")
    built = graph.get("built")
    if built and structure.get("source") == "graph":
        lines.append(f"code graph: indexed {_cell(built.get('files'))} files in "
                     f"{_cell(built.get('seconds'))} s, "
                     f"{_megabytes(built.get('bytes'))} MB")
    return lines


def _blast(a: Analysis, graph: Graph, seeds: Sequence[str], limit: int
           ) -> Dict[str, Any]:
    """The blast radius; under the graph, plus the tests `affected` finds. A failed
    `affected` call leaves `tests` null with its reason, never an exit."""
    tests: Optional[List[str]] = None
    reason = None
    if graph.source == "graph" and a.selection is not None and a.repo is not None:
        try:
            tests = _codegraph.tests_reached(a.selection.index_root, a.repo.root,
                                             seeds, graph.status)
        except _codegraph.GraphUnavailable as exc:
            reason = exc.reason
    blast = blast_radius(graph, seeds, limit, extra=tests or ())
    blast["tests"], blast["tests_reason"] = tests, reason
    return blast


def _surface_or_null(repo: Repo, changed: Iterable[str],
                     exclude: Sequence[str]) -> Optional[Dict[str, Any]]:
    """`type_surface`, or null when git fails while listing the untracked files: the flag
    must never cost the risk ranking it rides with."""
    try:
        return type_surface(repo, changed, exclude)
    except InfraError:
        return None


def _surface_without_rows(a: Analysis, rev: str) -> Optional[Dict[str, Any]]:
    """`type_surface` when the signals are unavailable: null with no repository; with
    one, it still lists the changed files, which needs neither trajectory nor structure.
    A REV that names no commit leaves it null here: this path never failed on one before."""
    if a.repo is None:
        return None
    try:
        return _surface_or_null(a.repo, diff_files(a.repo, rev), a.cfg.exclude)
    except (UsageError, InfraError):
        return None


def cmd_hotspots(args: argparse.Namespace) -> int:
    _check_counts(args)
    a = analyse(args, want_traj=True, want_struct=True, want_own=True)
    graph = _graph(a)
    reason = None
    if a.repo is None:
        reason = a.reason
    elif a.traj is None and graph is None:
        reason = a.reason or (a.graph.reason if a.graph else None)
    payload = _envelope(a, reason)
    payload["trajectory"] = a.traj_info
    payload["own_reason"] = a.own_reason
    if reason is not None:
        payload["files"] = []
        payload["ranking"] = ranking([], payload["structure"], reason)
        # No files were ranked, so whether the change is UI is unknown, not false.
        payload["ui"] = None
        if args.diff:
            payload["type_surface"] = _surface_without_rows(a, args.diff)
        emit(payload, args.json)
        return EXIT_OK
    assert a.repo is not None
    filters = [_norm_rel(a.repo.root, p) for p in args.paths]
    changed = diff_files(a.repo, args.diff) if args.diff else None
    # A review needs every changed file, so --diff is not truncated unless asked.
    top = args.top if args.top is not None else (None if args.diff else DEFAULT_TOP)

    rows = build_rows(a.repo, a.population, a.traj, graph)
    selected = rows
    if filters:
        selected = [r for r in selected if any(_under(r["path"], f) for f in filters)]
    if changed is not None:
        selected = [r for r in selected if r["path"] in changed]

    # Only the ranking leaves out release files; the table and `files` keep them.
    ranked = [r for r in selected
              if not ranking_excluded(r["path"], a.cfg.ranking_exclude)]
    payload["ranking"] = ranking(sort_rows(ranked), payload["structure"])
    payload["ui"] = ui_flag(sort_rows(selected), a.cfg.ui_globs)
    if changed is not None:
        payload["type_surface"] = _surface_or_null(a.repo, changed, a.cfg.exclude)
    lines = (_ui_line(payload["ui"]) + _graph_notes(payload)
             + _half_notes(a.traj_info, payload["structure"]))
    if args.by_dir is not None:
        wanted = {dir_of(r["path"], args.by_dir) for r in selected}
        dirs = [d for d in aggregate_dirs(rows, args.by_dir, a.traj, graph,
                                          own_known=a.own_reason is None)
                if d["dir"] in wanted]
        dirs = sort_rows(dirs, key="dir")[:top]
        payload["files"] = []
        payload["dirs"] = dirs
        lines += render_dirs(dirs)
    else:
        shown = sort_rows(selected)[:top]
        payload["files"] = shown
        lines += render_files(shown)
    if args.blast:
        seeds = [r["path"] for r in selected]
        payload["blast"] = _blast(a, graph, seeds, 50) if graph else None
        lines += [""] + render_blast(payload["blast"])
    emit(payload, args.json, lines)
    return EXIT_OK


def cmd_blast(args: argparse.Namespace) -> int:
    _check_counts(args)
    a = analyse(args, want_traj=False, want_struct=True)
    graph = _graph(a)
    reason = None
    if a.repo is None:
        reason = a.reason
    elif graph is None:
        reason = "empty-history" if a.reason == "empty-history" else (
            a.graph.reason if a.graph else "no-adapter")
    payload = _envelope(a, reason)
    payload["trajectory"] = a.traj_info  # not computed by blast; the reason says why
    if reason is not None:
        payload["blast"] = None
        emit(payload, args.json)
        return EXIT_OK
    assert a.repo is not None and graph is not None
    seeds = [_norm_rel(a.repo.root, f) for f in args.files]
    if args.diff:
        seeds += sorted(diff_files(a.repo, args.diff))
    if not seeds:
        raise UsageError("blast needs FILE arguments or --diff")
    payload["blast"] = _blast(a, graph, sorted(set(seeds)), args.limit)
    emit(payload, args.json, _graph_notes(payload) + render_blast(payload["blast"]))
    return EXIT_OK


def cmd_suspects(args: argparse.Namespace) -> int:
    _check_counts(args)
    a = analyse(args, want_traj=True, want_struct=True)
    reason = a.reason if a.traj is None else None
    payload = _envelope(a, reason)
    payload["trajectory"] = a.traj_info
    if reason is not None or a.traj is None:
        payload["suspects"] = []
        emit(payload, args.json)
        return EXIT_OK
    assert a.repo is not None
    graph = _graph(a)
    rows = build_rows(a.repo, a.population, a.traj, graph)
    symptoms = [_norm_rel(a.repo.root, f) for f in args.files]
    suspects = rank_suspects(rows, a.traj, graph, symptoms)[: args.top]
    payload["suspects"] = suspects
    emit(payload, args.json,
         _graph_notes(payload) + _half_notes(a.traj_info, payload["structure"])
         + render_suspects(suspects))
    return EXIT_OK


def _graph_unavailable(args: argparse.Namespace, reason: str,
                       advisory: Optional[str] = None) -> int:
    payload: Dict[str, Any] = {"version": OUTPUT_VERSION, "available": False,
                               "reason": reason, "source": "regex"}
    if advisory:
        payload["advisory"] = advisory
    note = _codegraph.graph_note(reason)
    if note:
        payload["graph_note"] = note
    if args.json:
        sys.stdout.write(json.dumps(payload, sort_keys=True, indent=2) + "\n")
    else:
        sys.stdout.write(f"graph unavailable: {reason}\n"
                         + (f"{advisory}\n" if advisory else ""))
    return EXIT_OK


def cmd_graph(args: argparse.Namespace) -> int:
    """`codegraph ACTION ARGS... -p <index root> [-j]` behind the same preflight as
    the structure. Unavailable: a reason, no query, exit 0 (FR-004)."""
    start = _start_dir(args)
    try:
        repo = probe(start)
    except Unavailable as exc:
        return _graph_unavailable(args, exc.reason)
    cfg = _configure(args, repo.root, start)
    selection = graph_select(repo.root, cfg.code_graph)
    if not selection.available:
        return _graph_unavailable(args, selection.reason, selection.advisory)
    wants_json = args.action in GRAPH_JSON_ACTIONS
    argv = [args.action, *args.args, "-p", str(selection.index_root)]
    try:
        out = _codegraph.run(argv + (["-j"] if wants_json else []),
                             selection.index_root, f"graph-{args.action}")
    except _codegraph.GraphUnavailable as exc:
        return _graph_unavailable(args, exc.reason)
    # Exit 0 is an answer. codegraph prints text, not JSON, for a symbol it does
    # not know, even with -j: that text goes to `result_text`.
    result: Any = out
    text: Optional[str] = None
    if wants_json:
        try:
            result = json.loads(out)
        except ValueError:
            result, text = None, out
    payload = {"version": OUTPUT_VERSION, "available": True, "source": "graph",
               "command": args.action, "args": list(args.args),
               "graph": selection.to_json(), "result": result, "result_text": text,
               "not_found": _codegraph.not_found(text if text is not None else
                                                 result if isinstance(result, str)
                                                 else "")}
    if args.json:
        sys.stdout.write(json.dumps(payload, sort_keys=True, indent=2) + "\n")
        return EXIT_OK
    notes = _graph_notes({"structure": {"source": "graph",
                                        "graph": payload["graph"]}})
    sys.stdout.write("".join(f"{line}\n" for line in notes))
    if text is not None:
        sys.stdout.write(text)
    else:
        sys.stdout.write(result if not wants_json
                         else json.dumps(result, indent=2) + "\n")
    return EXIT_OK


COMMANDS = {
    "hotspots": cmd_hotspots,
    "blast": cmd_blast,
    "suspects": cmd_suspects,
    "graph": cmd_graph,
}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return COMMANDS[args.command](args)
    except SignalsError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return exc.exit_code
    except BrokenPipeError:
        return EXIT_OK
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_INFRA


if __name__ == "__main__":
    sys.exit(main())
