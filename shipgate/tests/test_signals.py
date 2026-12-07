#!/usr/bin/env python3
"""Contract + unit tests for shipgate's ``scripts/signals.py``.

Run from the repo root:

    python3 -m unittest discover -s shipgate/tests -p 'test_signals.py'

Every fixture is a synthetic git repository built here in a temp directory, with
fixed 2020 commit dates so the numbers are exact.
"""

from __future__ import annotations
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import atexit
import importlib.util
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
SIGNALS = TESTS_DIR.parent / "scripts" / "signals.py"

# Exit-code contract (mirrors signals.py --help).
OK = 0
INFRA = 1
USAGE = 2

AUTHOR = ("Fixture Author", "fixture@example.test")
ALICE = ("Alice Fixture", "user@alice")


def load_signals_module():
    """Import signals.py directly, for unit tests of its helpers."""
    spec = importlib.util.spec_from_file_location("shipgate_signals", SIGNALS)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _holds_codegraph(directory: str) -> bool:
    candidate = os.path.join(directory or ".", "codegraph")
    return os.path.isfile(candidate) and os.access(candidate, os.X_OK)


_EMPTY_CONFIG_DIR = []


def empty_config_dir() -> str:
    """A directory that holds no `shipgate.md`, for `CLAUDE_CONFIG_DIR` (SC-007): the
    maintainer's real user file must never reach a test."""
    if not _EMPTY_CONFIG_DIR:
        path = tempfile.mkdtemp(prefix="shipgate-no-user-config-")
        atexit.register(shutil.rmtree, path, True)
        _EMPTY_CONFIG_DIR.append(path)
    return _EMPTY_CONFIG_DIR[0]


def hermetic_env(base=None):
    """The environment with no `codegraph` in reach and no user config file: a real
    binary on the maintainer's PATH, or their `shipgate.md`, must not change what these
    tests see."""
    env = dict(os.environ if base is None else base)
    env.pop("SHIPGATE_CODEGRAPH_BIN", None)
    entries = env.get("PATH", "").split(os.pathsep)
    env["PATH"] = os.pathsep.join(e for e in entries if not _holds_codegraph(e))
    env["CLAUDE_CONFIG_DIR"] = empty_config_dir()
    return env


def run_signals(args, cwd=None, env=None):
    return subprocess.run(
        [sys.executable, str(SIGNALS)] + [str(a) for a in args],
        cwd=str(cwd) if cwd else None,
        env=hermetic_env() if env is None else env,
        capture_output=True,
        text=True,
    )


CODEGRAPH_SHIM = TESTS_DIR / "fixtures" / "codegraph_shim.py"


def make_codegraph_shim(bin_dir, mode="ok"):
    """Write `bin_dir/codegraph`, which runs the shim in MODE; returns its path.
    Writing it again with another mode switches the mode."""
    import shlex

    bin_dir = Path(bin_dir)
    bin_dir.mkdir(parents=True, exist_ok=True)
    target = bin_dir / "codegraph"
    target.write_text(
        "#!/bin/sh\n"
        f"SHIM_MODE={shlex.quote(mode)}\n"
        "export SHIM_MODE\n"
        f'exec {shlex.quote(sys.executable)} {shlex.quote(str(CODEGRAPH_SHIM))} "$@"\n',
        encoding="utf-8")
    target.chmod(0o755)
    return target


def ts(year, month, day, hour=0, minute=0, second=0):
    return int(datetime(year, month, day, hour, minute, second,
                        tzinfo=timezone.utc).timestamp())


class FixtureRepo:
    """A synthetic git repository with deterministic commit dates."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.mkdir(parents=True, exist_ok=True)
        self.git("init", "-q", "-b", "main")

    def git(self, *args, when=None, author=AUTHOR):
        env = dict(os.environ)
        env.pop("GIT_DIR", None)
        env.pop("GIT_WORK_TREE", None)
        if when is not None:
            env["GIT_AUTHOR_DATE"] = f"@{when} +0000"
            env["GIT_COMMITTER_DATE"] = f"@{when} +0000"
        command = [
            "git",
            "-c", f"user.name={author[0]}",
            "-c", f"user.email={author[1]}",
            "-c", "commit.gpgsign=false",
            "-c", "core.hooksPath=/dev/null",
            # No detached auto-maintenance: it writes under .git after the commit
            # returns and races the no-write snapshots.
            "-c", "maintenance.auto=false",
            "-c", "gc.auto=0",
            *args,
        ]
        try:
            result = subprocess.run(command, cwd=str(self.path), env=env,
                                    capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.SubprocessError) as error:
            raise unittest.SkipTest(f"git unavailable: {error}") from error
        if result.returncode != 0:
            raise unittest.SkipTest(f"git {args[0]} failed: {result.stderr}")
        return result.stdout

    def write(self, relpath, text):
        target = self.path / relpath
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def commit(self, message, when, writes=None, removes=(), moves=(), author=AUTHOR):
        for src, dst in moves:
            self.git("mv", src, dst)
        for relpath in removes:
            self.git("rm", "-q", relpath)
        for relpath, text in (writes or {}).items():
            self.write(relpath, text)
            self.git("add", relpath)
        self.git("commit", "-q", "--allow-empty", "-m", message,
                 when=when, author=author)


def build_standard(path: Path) -> FixtureRepo:
    """The shared fixture; the numbers in the tests below are derived by hand from it.

    Population (after default excludes): docs/{a,b,c}.md, src/{hot,new_name,one_fix,
    stable}.py. HEAD is 2020-12-01T00:00Z.
    """
    repo = FixtureRepo(path)
    body = "line\n" * 20
    repo.commit("initial import", ts(2020, 1, 1), writes={
        "src/stable.py": "stable\n",
        "src/hot.py": "hot 1\n",
        "src/old_name.py": body,
        "src/gone.py": "gone\n",
        "docs/a.md": "a\n",
        "docs/b.md": "b\n",
        "docs/c.md": "c 1\n",
        "vendor/x.js": "x 1\n",
        "yarn.lock": "lock 1\n",
    })
    repo.commit("fix: handle empty input", ts(2020, 2, 1), writes={
        "src/hot.py": "hot 2\n", "src/old_name.py": body + "more\n"})
    repo.commit("fix(parser): off by one", ts(2020, 3, 1),
                writes={"src/hot.py": "hot 3\n"}, author=ALICE)
    repo.commit("hotfix for crash", ts(2020, 4, 1), writes={
        "src/hot.py": "hot 4\n", "vendor/x.js": "x 2\n", "yarn.lock": "lock 2\n"})
    repo.commit("move old_name to new_name", ts(2020, 5, 1),
                moves=[("src/old_name.py", "src/new_name.py")])
    repo.commit("feat: extend new_name", ts(2020, 6, 1),
                writes={"src/new_name.py": body + "more\nextended\n"})
    repo.commit("chore: remove gone", ts(2020, 7, 1), removes=["src/gone.py"])
    repo.commit("fix: add one_fix", ts(2020, 8, 1), writes={"src/one_fix.py": "one\n"})
    repo.commit("docs: c", ts(2020, 9, 1), writes={"docs/c.md": "c 2\n"})
    repo.commit("feat: more", ts(2020, 10, 1), writes={
        "docs/c.md": "c 3\n", "src/hot.py": "hot 5\n"})
    repo.commit("docs: c again", ts(2020, 12, 1), writes={"docs/c.md": "c 4\n"})
    # An untracked config whose section holds only placeholders: all defaults apply,
    # and the no-write snapshot covers `.claude/`.
    repo.write(".claude/shipgate.md",
               "# cfg\n\n## Code signals\n\n- Window: `<months>`\n"
               "- Fix pattern: `<regex>`\n- Exclude: `<globs>`\n")
    return repo


class SignalsCase(unittest.TestCase):
    def signals(self, *args, cwd=None, env=None, rc=OK):
        proc = run_signals(args, cwd=cwd, env=env)
        if rc is not None:
            self.assertEqual(
                proc.returncode, rc,
                msg=f"rc={proc.returncode} args={args!r}\nstdout: {proc.stdout}\n"
                    f"stderr: {proc.stderr}")
        return proc

    def signals_json(self, *args, cwd=None, env=None):
        proc = self.signals(*args, "--json", cwd=cwd, env=env)
        self.assertEqual(proc.stderr, "")
        return json.loads(proc.stdout)


class StandardRepoCase(SignalsCase):
    """One standard fixture per class, built once."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls._tmp.name) / "repo"
        cls.repo = build_standard(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def hotspots(self, *args):
        return self.signals_json("hotspots", "--repo", self.root, *args)

    def rows(self, *args):
        return {f["path"]: f for f in self.hotspots(*args)["files"]}


# ---------------------------------------------------------------------------
# T003 — degradation, exit codes, config
# ---------------------------------------------------------------------------


class TestDegradation(SignalsCase):
    """FR-015 / SC-002: every unavailable case is exit 0, silent on stderr."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def assert_unavailable(self, repo, reason, env=None, commands=("hotspots",)):
        for command in commands:
            extra = ["x.py"] if command in ("blast", "suspects") else []
            proc = self.signals(command, *extra, "--repo", repo, "--json",
                                env=env, rc=OK)
            self.assertEqual(proc.stderr, "", msg=command)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["version"], 1)
            self.assertIs(payload["available"], False, msg=command)
            self.assertEqual(payload["reason"], reason, msg=command)
            table = self.signals(command, *extra, "--repo", repo, env=env, rc=OK)
            self.assertEqual(table.stderr, "", msg=command)
            self.assertEqual(table.stdout, f"signals unavailable: {reason}\n",
                             msg=command)

    def test_a_directory_without_git_is_unavailable_no_git(self):
        plain = self.tmp / "plain"
        plain.mkdir()
        (plain / "a.py").write_text("x\n")
        self.assert_unavailable(plain, "no-git",
                                commands=("hotspots", "blast", "suspects"))

    def test_an_empty_repository_is_unavailable_empty_history(self):
        FixtureRepo(self.tmp / "empty")
        self.assert_unavailable(self.tmp / "empty", "empty-history",
                                commands=("hotspots", "blast", "suspects"))

    def test_a_shallow_clone_has_no_trajectory(self):
        source = FixtureRepo(self.tmp / "src")
        source.commit("one", ts(2020, 1, 1), writes={"a.txt": "1\n"})
        source.commit("two", ts(2020, 2, 1), writes={"a.txt": "2\n"})
        dst = self.tmp / "shallow"
        result = subprocess.run(
            ["git", "clone", "-q", "--depth", "1", f"file://{source.path}", str(dst)],
            capture_output=True, text=True)
        if result.returncode != 0:
            raise unittest.SkipTest(f"shallow clone failed: {result.stderr}")
        self.assert_unavailable(dst, "shallow")
        payload = self.signals_json("hotspots", "--repo", dst)
        self.assertIs(payload["trajectory"]["available"], False)
        self.assertEqual(payload["trajectory"]["reason"], "shallow")

    def test_git_missing_from_path_is_unavailable_no_git(self):
        source = FixtureRepo(self.tmp / "src")
        source.commit("one", ts(2020, 1, 1), writes={"a.py": "1\n"})
        empty_bin = self.tmp / "bin"
        empty_bin.mkdir()
        env = dict(hermetic_env(), PATH=str(empty_bin))
        self.assert_unavailable(source.path, "no-git", env=env,
                                commands=("hotspots", "blast", "suspects"))

    def test_usage_errors_exit_2(self):
        FixtureRepo(self.tmp / "r").commit("one", ts(2020, 1, 1),
                                           writes={"a.py": "1\n"})
        repo = self.tmp / "r"
        self.signals("hotspots", "--repo", repo, "--window", "0", rc=USAGE)
        self.signals("hotspots", "--repo", repo, "--fix-pattern", "(", rc=USAGE)
        self.signals("hotspots", "--repo", repo, "--by-dir", "0", rc=USAGE)
        self.signals("hotspots", "--repo", repo, "--top", "-1", rc=USAGE)
        self.signals("suspects", "--repo", repo, rc=USAGE)  # FILE is required
        self.signals("hotspots", "--repo", self.tmp / "missing", rc=USAGE)
        self.signals("nonsense", rc=USAGE)

    def test_blast_without_any_adapter_file_is_unavailable_no_adapter(self):
        repo = FixtureRepo(self.tmp / "r")
        repo.commit("one", ts(2020, 1, 1), writes={"a.rb": "1\n"})
        payload = self.signals_json("blast", "a.rb", "--repo", repo.path)
        self.assertIs(payload["available"], False)
        self.assertEqual(payload["reason"], "no-adapter")
        self.assertEqual(payload["structure"]["reason"], "no-adapter")
        table = self.signals("blast", "a.rb", "--repo", repo.path)
        self.assertEqual(table.stdout, "signals unavailable: no-adapter\n")
        # hotspots still has trajectory, so it is available with unknown structure
        payload = self.signals_json("hotspots", "--repo", repo.path)
        self.assertIs(payload["available"], True)
        self.assertEqual(payload["files"][0]["structure"], "unknown")


class TestHermeticUserConfig(unittest.TestCase):
    """SC-007: no test reads a real user file."""

    def test_hermetic_env_points_claude_config_dir_at_a_directory_without_a_config(self):
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": "/real/config"}):
            env = hermetic_env()
        directory = Path(env["CLAUDE_CONFIG_DIR"])
        self.assertTrue(directory.is_dir())
        self.assertFalse((directory / "shipgate.md").exists())
        self.assertEqual(hermetic_env({"PATH": ""})["CLAUDE_CONFIG_DIR"], str(directory))


# The Code tooling and Code signals sections of the 0.32.0 template, word for word. Since
# #60 (ADR 0028) both are settings and the template no longer holds them, but a project
# config copied from that template still does: its legacy lines are read until the
# grace date.
LEGACY_TEMPLATE_CODE_TOOLING = (
    '## Code tooling\n'
    '\n'
    '<!-- Usually personal: belongs in the user file. -->\n'
    '\n'
    '<!-- Default when absent: library docs from a context7-style MCP (reso'
    'lve a library id,\n'
    '     then query its docs) when the session has one, else training know'
    'ledge / WebFetch; no\n'
    '     LSP preference (grep/read); code graph `auto`. The Library docs l'
    'ine is the personal\n'
    '     one. A project file that declares this section replaces the user '
    "file's section whole,\n"
    '     so repeat the Library docs line there when you add a project line. -->\n'
    '\n'
    "- Library docs: <the docs tool/MCP to consult for a dependency's curre"
    'nt API before\n'
    '  hand-rolling around it or answering from memory. Leave it out to use'
    ' a context7-style\n'
    '  MCP when the session has one; this line overrides that default. Used'
    " by implement's\n"
    '  reuse step and structured-debug.>\n'
    '- Code navigation: <the LSP tool, if one is configured for the languag'
    'e — prefer\n'
    '  goToDefinition / findReferences / hover over grep-and-read for symbo'
    'l work in typed\n'
    '  code; note any workspace quirks (root, server version) here>\n'
    '- Code graph: <auto, off or root. Leave it out for auto: scripts/signa'
    'ls.py uses\n'
    '  codegraph when it is installed and builds the index once. off always'
    ' uses the regex\n'
    '  scanner. root uses the index at the umbrella root and never builds it.>\n'
    '\n'
)
LEGACY_TEMPLATE_CODE_SIGNALS = (
    '## Code signals\n'
    '\n'
    '<!-- Default when absent: 12-month window, the built-in fix pattern (c'
    'onventional-commit fix\n'
    '     types + fix/bug/hotfix/revert/regression words), the built-in exc'
    'ludes (vendor,\n'
    '     node_modules, dist, build, lockfiles, generated), and the built-i'
    'n ranking excludes\n'
    '     (**/CHANGELOG.md, **/.claude-plugin/plugin.json, .claude-plugin/m'
    'arketplace.json).\n'
    '     Values must be in backticks; a <placeholder> counts as absent. A '
    'Ranking exclude\n'
    '     value replaces the built-in ranking excludes. An empty value (``)'
    ' turns them off. -->\n'
    '\n'
    'The one section a script reads rather than the model: `scripts/signals'
    '.py` takes these four\n'
    "bullets' backticked values (command-line flags still win), so the term"
    'inal and the flow\n'
    'compute the same numbers.\n'
    '\n'
    '- Window: `<months, e.g. 18>`\n'
    '- Fix pattern: `<regex over the commit subject>`\n'
    '- Exclude: `<extra globs, comma-separated, e.g. generated/, *.snap>`\n'
    '- Ranking exclude: `<globs the ranking leaves out, comma-separated, e.'
    'g. **/CHANGELOG.md>`\n'
    '\n'
)

class TestConfig(SignalsCase):
    """FR-002 / FR-008: `## Code signals` in .claude/shipgate.md, flags win. ADR 0018:
    the layers resolve per section, nearest first, the user file last."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        patcher = mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": empty_config_dir()})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.umbrella = Path(tmp.name) / "umbrella"
        FixtureRepo(self.umbrella)  # an umbrella is itself a git work tree
        self.repo = FixtureRepo(self.umbrella / "repo")
        self.repo.commit("one", ts(2020, 1, 1), writes={
            "a.py": "1\n", "generated/g.py": "g\n", "b.snap": "s\n"})

    def config(self, *args, env=None):
        return self.signals_json("hotspots", "--repo", self.repo.path, *args,
                                 env=env)["config"]

    def write_config(self, where: Path, body: str):
        target = where / ".claude" / "shipgate.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")
        return target

    def user_env(self, body: str):
        """An environment whose `CLAUDE_CONFIG_DIR` holds a user file with BODY."""
        directory = self.tmp / "config-dir"
        directory.mkdir(exist_ok=True)
        (directory / "shipgate.md").write_text(body, encoding="utf-8")
        return dict(hermetic_env(), CLAUDE_CONFIG_DIR=str(directory))

    def test_defaults_when_no_config_file(self):
        mod = load_signals_module()
        cfg = self.config()
        self.assertEqual(cfg["window_months"], 12)
        self.assertEqual(cfg["fix_pattern"], mod.DEFAULT_FIX_PATTERN)
        self.assertEqual(cfg["exclude"], list(mod.DEFAULT_EXCLUDES))
        self.assertEqual(cfg["source"], {"window_months": "default",
                                         "fix_pattern": "default",
                                         "exclude": "default",
                                         "ranking_exclude": "default",
                                         "code_graph": "default"})
        self.assertEqual((cfg["files"], cfg["inherit"]), ([], "umbrella"))

    def test_file_values_are_read_from_the_code_signals_section(self):
        self.write_config(self.repo.path, (
            "# Project\n\n## Other\n\n- Window: `99`\n\n"
            "## Code signals\n\n<!-- Default when absent: ... -->\n\n"
            "- Window: `18`\n- Fix pattern: `^(fix|bug)`\n"
            "- Exclude: `generated/`, `*.snap`\n\n## After\n\n- Window: `77`\n"))
        cfg = self.config()
        self.assertEqual(cfg["window_months"], 18)
        self.assertEqual(cfg["fix_pattern"], "^(fix|bug)")
        self.assertEqual(cfg["exclude"][-2:], ["generated/", "*.snap"])
        self.assertEqual(cfg["source"], {"window_months": "shipgate.md",
                                         "fix_pattern": "shipgate.md",
                                         "exclude": "shipgate.md",
                                         "ranking_exclude": "default",
                                         "code_graph": "default"})
        paths = [f["path"] for f in self.signals_json(
            "hotspots", "--repo", self.repo.path)["files"]]
        self.assertEqual(paths, ["a.py"])

    def test_flags_override_the_file(self):
        self.write_config(self.repo.path, "## Code signals\n- Window: `18`\n"
                                          "- Fix pattern: `^(fix|bug)`\n")
        cfg = self.config("--window", "6", "--exclude", "*.py")
        self.assertEqual(cfg["window_months"], 6)
        self.assertEqual(cfg["source"]["window_months"], "flag")
        self.assertEqual(cfg["fix_pattern"], "^(fix|bug)")
        self.assertEqual(cfg["source"]["fix_pattern"], "shipgate.md")
        self.assertEqual(cfg["exclude"][-1], "*.py")
        self.assertEqual(cfg["source"]["exclude"], "flag")
        cfg = self.config("--fix-pattern", "^oops")
        self.assertEqual(cfg["fix_pattern"], "^oops")
        self.assertEqual(cfg["source"]["fix_pattern"], "flag")

    def test_placeholders_and_unbackticked_values_count_as_absent(self):
        self.write_config(self.repo.path, (
            "## Code signals\n- Window: 18\n- Fix pattern: `<regex>`\n"
            "- Exclude: <globs>\n"))
        cfg = self.config()
        self.assertEqual(cfg["window_months"], 12)
        self.assertEqual(cfg["source"], {"window_months": "default",
                                         "fix_pattern": "default",
                                         "exclude": "default",
                                         "ranking_exclude": "default",
                                         "code_graph": "default"})

    def test_an_umbrella_config_applies_when_the_repo_has_none(self):
        self.write_config(self.umbrella, "## Code signals\n- Window: `9`\n")
        cfg = self.config()
        self.assertEqual(cfg["window_months"], 9)
        self.assertEqual(cfg["source"]["window_months"], "shipgate.md")

    def test_a_sidecar_marks_a_plain_parent_as_the_umbrella(self):
        """An umbrella bootstrapped by setup is not always a git work tree: the sidecar
        it wrote is the marker, and the nested repo reads the umbrella's config."""
        root = Path(self.umbrella.parent) / "plain-umbrella"
        repo = FixtureRepo(root / "repo")
        repo.commit("one", ts(2020, 1, 1), writes={"a.py": "1\n"})
        sidecar = root / ".claude" / "shipgate.json"
        sidecar.parent.mkdir(parents=True)
        sidecar.write_text('{"version": 1, "db": ".claude/shipgate.db"}', encoding="utf-8")
        self.write_config(root, "## Code signals\n- Window: `9`\n- Exclude: `gen/`\n")
        cfg = self.signals_json("hotspots", "--repo", repo.path)["config"]
        self.assertEqual(cfg["window_months"], 9)
        self.assertIn("gen/", cfg["exclude"])  # the file's excludes add to the defaults
        self.assertEqual(cfg["source"], {"window_months": "shipgate.md",
                                         "fix_pattern": "default",
                                         "exclude": "shipgate.md",
                                         "ranking_exclude": "default",
                                         "code_graph": "default"})

    def test_a_sidecar_below_a_git_umbrella_adds_a_config_without_dropping_the_umbrellas(self):
        """A sidecar between the repo and the umbrella's git toplevel: both configs are
        read, nearer first, and the nearer one's section replaces the farther one's
        whole (ADR 0018)."""
        repo = FixtureRepo(self.umbrella / "source" / "repo")
        repo.commit("one", ts(2020, 1, 1), writes={"a.py": "1\n"})
        sidecar = self.umbrella / "source" / ".claude" / "shipgate.json"
        sidecar.parent.mkdir(parents=True)
        sidecar.write_text("{}", encoding="utf-8")
        self.write_config(self.umbrella / "source", "## Code signals\n- Window: `5`\n")
        self.write_config(self.umbrella, "## Code signals\n- Window: `9`\n"
                                         "- Fix pattern: `^umbrella`\n")
        cfg = self.signals_json("hotspots", "--repo", repo.path)["config"]
        mod = load_signals_module()
        self.assertEqual((cfg["window_months"], cfg["fix_pattern"]),
                         (5, mod.DEFAULT_FIX_PATTERN))
        self.assertEqual([f["role"] for f in cfg["files"]], ["umbrella", "umbrella"])

    def test_a_sidecar_above_a_git_umbrella_is_read_after_the_umbrella(self):
        """The sidecar walk passes the umbrella's git toplevel, as the hooks' and
        journal.py's walk does: the journal's project is the one whose config applies.
        The git umbrella is nearer, so its section wins whole."""
        outer = self.umbrella.parent
        sidecar = outer / ".claude" / "shipgate.json"
        sidecar.parent.mkdir(parents=True)
        sidecar.write_text("{}", encoding="utf-8")
        self.write_config(outer, "## Code signals\n- Window: `4`\n"
                                 "- Fix pattern: `^outer`\n")
        self.write_config(self.umbrella, "## Code signals\n- Window: `9`\n")
        cfg = self.config()
        mod = load_signals_module()
        self.assertEqual((cfg["window_months"], cfg["fix_pattern"]),
                         (9, mod.DEFAULT_FIX_PATTERN))

    def test_the_sidecar_is_found_above_a_nested_parent_directory(self):
        """`source/<service>` layouts: the sidecar sits two levels up, not in the parent."""
        root = Path(self.umbrella.parent) / "plain-umbrella"
        repo = FixtureRepo(root / "source" / "repo")
        repo.commit("one", ts(2020, 1, 1), writes={"a.py": "1\n"})
        sidecar = root / ".claude" / "shipgate.json"
        sidecar.parent.mkdir(parents=True)
        sidecar.write_text("{}", encoding="utf-8")
        self.write_config(root, "## Code signals\n- Window: `7`\n")
        cfg = self.signals_json("hotspots", "--repo", repo.path)["config"]
        self.assertEqual(cfg["window_months"], 7)

    def test_the_repo_section_replaces_the_umbrellas_section_whole(self):
        """SC-002: a repo `## Code signals` with one value hides the umbrella's other
        values of that section."""
        mod = load_signals_module()
        self.write_config(self.umbrella, "## Code signals\n- Window: `9`\n"
                                         "- Fix pattern: `^umbrella`\n")
        self.write_config(self.repo.path, "## Code signals\n- Window: `3`\n")
        cfg = self.config()
        self.assertEqual((cfg["window_months"], cfg["fix_pattern"]),
                         (3, mod.DEFAULT_FIX_PATTERN))
        self.assertEqual((cfg["source"]["window_months"], cfg["source"]["fix_pattern"]),
                         ("shipgate.md", "default"))

    def test_a_repo_section_with_placeholders_only_lets_the_umbrellas_section_through(self):
        self.write_config(self.umbrella, "## Code signals\n- Window: `9`\n"
                                         "- Fix pattern: `^umbrella`\n")
        self.write_config(self.repo.path, "# Repo\n\n## Code signals\n\n"
                                          "- Window: `<months>`\n- Fix pattern: <regex>\n"
                                          "- Exclude:\n")
        cfg = self.config()
        self.assertEqual((cfg["window_months"], cfg["fix_pattern"]), (9, "^umbrella"))

    def test_a_repo_code_tooling_section_copied_from_the_template_keeps_the_umbrellas(self):
        section = LEGACY_TEMPLATE_CODE_TOOLING
        self.assertIn("- Code graph: <", section)
        self.write_config(self.umbrella, "## Code tooling\n- Code graph: `off`\n")
        self.write_config(self.repo.path, "# Repo\n\n" + section)
        cfg = self.config()
        self.assertEqual((cfg["code_graph"], cfg["source"]["code_graph"]),
                         ("off", "shipgate.md"))

    def test_a_repo_code_signals_section_with_no_usable_value_lets_the_umbrellas_through(self):
        """`## Code signals` counts as present only with a usable backticked value."""
        self.write_config(self.umbrella, "## Code signals\n- Window: `9`\n")
        self.write_config(self.repo.path, "## Code signals\n- Window: 18\n")
        cfg = self.config()
        self.assertEqual((cfg["window_months"], cfg["source"]["window_months"]),
                         (9, "shipgate.md"))

    def test_a_repo_empty_ranking_exclude_alone_still_owns_code_signals(self):
        self.write_config(self.umbrella, "## Code signals\n- Window: `9`\n"
                                         "- Ranking exclude: `x/`\n")
        self.write_config(self.repo.path, "## Code signals\n- Ranking exclude: ``\n")
        cfg = self.config()
        self.assertEqual((cfg["window_months"], cfg["ranking_exclude"]), (12, []))
        self.assertEqual(cfg["source"]["ranking_exclude"], "shipgate.md")

    def test_the_module_shares_the_config_readers_names(self):
        mod = load_signals_module()
        self.assertEqual(mod.CONFIG_RELPATH, mod._config.CONFIG_RELPATH)
        self.assertIs(mod._BACKTICK_RE, mod._config.BACKTICK_RE)
        self.assertIs(mod.section_bullets, mod._config.section_bullets)

    def test_sections_resolve_independently(self):
        """The repo owns `## Code signals`; the umbrella still owns `## Code tooling`."""
        self.write_config(self.umbrella, "## Code signals\n- Window: `9`\n"
                                         "## Code tooling\n- Code graph: `off`\n")
        self.write_config(self.repo.path, "## Code signals\n- Window: `3`\n")
        cfg = self.config()
        self.assertEqual((cfg["window_months"], cfg["code_graph"]), (3, "off"))

    def test_the_user_file_applies_when_no_project_file_has_the_section(self):
        """SC-001: `$CLAUDE_CONFIG_DIR/shipgate.md`, labelled `user shipgate.md`."""
        env = self.user_env("# Me\n\n## Code signals\n- Window: `4`\n"
                            "- Fix pattern: `^user`\n\n## Code tooling\n"
                            "- Code graph: off\n")
        self.write_config(self.repo.path, "## Code signals\n- Window: `<months>`\n")
        cfg = self.config(env=env)
        self.assertEqual((cfg["window_months"], cfg["fix_pattern"], cfg["code_graph"]),
                         (4, "^user", "off"))
        self.assertEqual(cfg["source"], {"window_months": "user shipgate.md",
                                         "fix_pattern": "user shipgate.md",
                                         "exclude": "default",
                                         "ranking_exclude": "default",
                                         "code_graph": "user shipgate.md"})
        user = Path(env["CLAUDE_CONFIG_DIR"]) / "shipgate.md"
        self.assertEqual(cfg["files"][-1], {"path": str(user), "role": "user"})

    def test_the_home_user_file_applies_when_the_variable_is_unset(self):
        home = self.tmp / "home"
        self.write_config(home, "## Code signals\n- Window: `6`\n")
        env = dict(hermetic_env(), HOME=str(home))
        del env["CLAUDE_CONFIG_DIR"]
        cfg = self.config(env=env)
        self.assertEqual((cfg["window_months"], cfg["source"]["window_months"]),
                         (6, "user shipgate.md"))
        self.assertEqual(cfg["files"], [{"path": str(home / ".claude" / "shipgate.md"),
                                         "role": "user"}])
        env["CLAUDE_CONFIG_DIR"] = ""  # empty is unset
        self.assertEqual(self.config(env=env)["window_months"], 6)

    def test_a_set_variable_with_no_file_does_not_fall_back_to_the_home_file(self):
        home = self.tmp / "home"
        self.write_config(home, "## Code signals\n- Window: `6`\n")
        empty = self.tmp / "empty-config-dir"
        empty.mkdir()
        env = dict(hermetic_env(), HOME=str(home), CLAUDE_CONFIG_DIR=str(empty))
        cfg = self.config(env=env)
        self.assertEqual((cfg["window_months"], cfg["files"]), (12, []))

    def test_a_project_section_replaces_the_user_section_whole(self):
        mod = load_signals_module()
        env = self.user_env("## Code signals\n- Window: `4`\n- Fix pattern: `^user`\n")
        self.write_config(self.repo.path, "## Code signals\n- Window: `3`\n")
        cfg = self.config(env=env)
        self.assertEqual((cfg["window_months"], cfg["fix_pattern"]),
                         (3, mod.DEFAULT_FIX_PATTERN))
        self.assertEqual(cfg["source"]["window_months"], "shipgate.md")

    def test_an_umbrella_section_replaces_the_user_section_whole(self):
        mod = load_signals_module()
        env = self.user_env("## Code signals\n- Window: `4`\n- Fix pattern: `^user`\n")
        self.write_config(self.umbrella, "## Code signals\n- Window: `9`\n")
        cfg = self.config(env=env)
        self.assertEqual((cfg["window_months"], cfg["fix_pattern"]),
                         (9, mod.DEFAULT_FIX_PATTERN))
        self.assertEqual(cfg["source"]["window_months"], "shipgate.md")

    def test_inherit_none_drops_the_umbrellas_sections_and_keeps_the_users(self):
        """SC-003, FR-005: bare, as a bullet, backticked, any case."""
        umbrella = self.write_config(self.umbrella, "## Code signals\n- Window: `9`\n"
                                                    "## Code tooling\n- Code graph: `off`\n")
        env = self.user_env("## Code signals\n- Window: `4`\n")
        user = Path(env["CLAUDE_CONFIG_DIR"]) / "shipgate.md"
        for line in ("Inherit: none", "- Inherit: none", "- Inherit: `none`",
                     "inherit: NONE"):
            with self.subTest(line=line):
                repo = self.write_config(self.repo.path,
                                         f"# Repo\n\n{line}\n\n## Other\n- Key: `v`\n")
                cfg = self.config(env=env)
                self.assertEqual((cfg["window_months"], cfg["code_graph"]), (4, "auto"))
                self.assertEqual(cfg["source"]["window_months"], "user shipgate.md")
                self.assertEqual(cfg["inherit"], "none")
                self.assertEqual(
                    [(Path(f["path"]).resolve(), f["role"]) for f in cfg["files"]],
                    [(repo.resolve(), "project"), (user.resolve(), "user")])
        self.assertTrue(umbrella.is_file())

    def test_config_files_lists_the_files_read_in_precedence_order(self):
        """SC-003: `files` holds each file read with its role; `inherit` is `umbrella`
        without the line."""
        umbrella = self.write_config(self.umbrella, "# Umbrella\n")
        repo = self.write_config(self.repo.path, "# Repo\n- Inherit: umbrella\n")
        env = self.user_env("# Me\n")
        user = Path(env["CLAUDE_CONFIG_DIR"]) / "shipgate.md"
        cfg = self.config(env=env)
        self.assertEqual(
            [(Path(f["path"]).resolve(), f["role"]) for f in cfg["files"]],
            [(repo.resolve(), "project"), (umbrella.resolve(), "umbrella"),
             (user.resolve(), "user")])
        self.assertEqual(cfg["inherit"], "umbrella")
        self.assertEqual(set(cfg["source"].values()), {"default"})

    def test_load_config_layers_returns_the_files_and_inherit(self):
        mod = load_signals_module()
        self.write_config(self.repo.path, "# Repo\nInherit: none\n"
                                          "## Code signals\n- Window: `3`\n")
        self.write_config(self.umbrella, "## Code tooling\n- Code graph: `off`\n")
        loaded = mod.load_config_layers(self.repo.path)
        self.assertEqual((loaded.values, loaded.source),
                         ({"window_months": 3}, {"window_months": "shipgate.md"}))
        self.assertEqual([f["role"] for f in loaded.files], ["project"])
        self.assertEqual(loaded.inherit, "none")
        self.assertEqual(mod.load_config(self.repo.path), (loaded.values, loaded.source))

    def test_load_config_returns_values_and_sources(self):
        mod = load_signals_module()
        self.write_config(self.repo.path, "## Code signals\n- Exclude: `x/`,\n  `y/`\n")
        cfg, source = mod.load_config(self.repo.path)
        self.assertEqual(cfg.get("exclude"), ["x/", "y/"])
        self.assertNotIn("window_months", cfg)
        self.assertEqual(source["exclude"], "shipgate.md")
        self.write_config(self.repo.path, "## Code signals\n- Exclude: `a/, *.b`\n")
        self.assertEqual(mod.load_config(self.repo.path)[0]["exclude"], ["a/", "*.b"])

    def test_the_config_template_section_is_all_placeholders(self):
        mod = load_signals_module()
        template = (TESTS_DIR.parent / "config-template.md").read_text(encoding="utf-8")
        self.assertNotIn("## Code signals", template)  # a setting since #60
        self.assertEqual(mod.parse_code_signals(template), {})
        self.assertEqual(mod.parse_code_signals(LEGACY_TEMPLATE_CODE_SIGNALS), {})

    def test_a_filled_in_template_section_round_trips_through_load_config(self):
        """T013: the template's three bullets, values filled in, reach load_config."""
        mod = load_signals_module()
        section = LEGACY_TEMPLATE_CODE_SIGNALS
        values = {"Window": "`18`", "Fix pattern": "`^(fix|bug)`",
                  "Exclude": "`generated/`, `*.snap`"}
        lines = []
        for line in section.splitlines():
            for key, value in values.items():
                if line.startswith(f"- {key}:"):
                    line = f"- {key}: {value}"
            lines.append(line)
        self.write_config(self.repo.path, "# Project\n\n" + "\n".join(lines) + "\n")
        cfg, source = mod.load_config(self.repo.path)
        self.assertEqual(cfg, {"window_months": 18, "fix_pattern": "^(fix|bug)",
                               "exclude": ["generated/", "*.snap"]})
        self.assertEqual(set(source.values()), {"shipgate.md"})


class TestSettingsFiles(SignalsCase):
    """ADR 0028: `code_signals` and `code_graph` come from the settings files through
    the per-key resolver; the `shipgate.md` lines stay a legacy layer."""

    # The fixture of TestConfig, without running its tests a second time.
    setUp = TestConfig.setUp
    config = TestConfig.config
    write_config = TestConfig.write_config

    def write_settings(self, where: Path, data):
        target = where / ".claude" / "shipgate.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        text = data if isinstance(data, str) else json.dumps(data)
        target.write_text(text, encoding="utf-8")
        return target

    def user_settings_env(self, data):
        """An environment whose `CLAUDE_CONFIG_DIR` holds a user settings file."""
        directory = self.tmp / "settings-dir"
        directory.mkdir(exist_ok=True)
        target = directory / "shipgate.settings.json"
        target.write_text(json.dumps(data), encoding="utf-8")
        return dict(hermetic_env(), CLAUDE_CONFIG_DIR=str(directory)), target

    def test_a_settings_file_value_beats_the_code_signals_section(self):
        mod = load_signals_module()
        self.write_config(self.repo.path, "## Code signals\n- Window: `18`\n"
                                          "- Fix pattern: `^(fix|bug)`\n")
        self.write_settings(self.repo.path, {"version": 1,
                                             "code_signals": {"window_months": 3}})
        cfg = self.config()
        self.assertEqual((cfg["window_months"], cfg["fix_pattern"]), (3, "^(fix|bug)"))
        self.assertEqual(cfg["source"], {"window_months": "shipgate.json",
                                         "fix_pattern": "shipgate.md",
                                         "exclude": "default",
                                         "ranking_exclude": "default",
                                         "code_graph": "default"})
        loaded = mod.load_config_layers(self.repo.path)
        self.assertEqual(loaded.values, {"window_months": 3, "fix_pattern": "^(fix|bug)"})

    def test_a_settings_file_sets_every_code_signals_key_and_the_code_graph(self):
        self.write_settings(self.repo.path, {
            "code_signals": {"window_months": 6, "fix_pattern": "^oops",
                             "exclude": ["gen/"], "ranking_exclude": []},
            "code_graph": "off"})
        cfg = self.config()
        self.assertEqual((cfg["window_months"], cfg["fix_pattern"], cfg["exclude"][-1],
                          cfg["ranking_exclude"], cfg["code_graph"]),
                         (6, "^oops", "gen/", [], "off"))
        self.assertEqual(set(cfg["source"].values()), {"shipgate.json"})

    def test_unset_settings_keys_stay_defaults(self):
        """`fix_pattern` and `ranking_exclude` default to null (the built-in): a settings
        file without them leaves them out of the file values."""
        mod = load_signals_module()
        self.write_settings(self.repo.path, {"version": 1, "code_graph": "off"})
        loaded = mod.load_config_layers(self.repo.path)
        self.assertEqual((loaded.values, loaded.source),
                         ({"code_graph": "off"}, {"code_graph": "shipgate.json"}))
        cfg = self.config()
        self.assertEqual((cfg["fix_pattern"], cfg["ranking_exclude"]),
                         (mod.DEFAULT_FIX_PATTERN, list(mod.DEFAULT_RANKING_EXCLUDES)))

    def test_the_user_settings_file_sets_the_code_graph_only(self):
        env, _ = self.user_settings_env({"code_graph": "off",
                                         "code_signals": {"window_months": 4}})
        cfg = self.config(env=env)
        self.assertEqual((cfg["code_graph"], cfg["source"]["code_graph"]),
                         ("off", "user settings"))
        # `code_signals` is a project setting: the user file cannot set it.
        self.assertEqual((cfg["window_months"], cfg["source"]["window_months"]),
                         (12, "default"))

    def test_a_project_code_tooling_line_beats_the_user_settings_file(self):
        env, _ = self.user_settings_env({"code_graph": "root"})
        self.write_config(self.repo.path, "## Code tooling\n- Code graph: `off`\n")
        cfg = self.config(env=env)
        self.assertEqual((cfg["code_graph"], cfg["source"]["code_graph"]),
                         ("off", "shipgate.md"))

    def test_the_flags_beat_a_settings_file_value(self):
        self.write_settings(self.repo.path, {"code_signals": {"window_months": 3},
                                             "code_graph": "off"})
        cfg = self.config("--window", "6", "--graph", "root")
        self.assertEqual((cfg["window_months"], cfg["code_graph"]), (6, "root"))
        self.assertEqual((cfg["source"]["window_months"], cfg["source"]["code_graph"]),
                         ("flag", "flag"))

    def test_a_bad_settings_value_is_a_usage_error(self):
        for data, key, value, allowed in (
                ({"code_graph": "sometimes"}, "code_graph", '"sometimes"',
                 "auto, off, root"),
                ({"code_signals": {"window_months": 0}}, "code_signals.window_months",
                 "0", "an integer from 1 to 1200")):
            with self.subTest(data=data):
                target = self.write_settings(self.repo.path, data)
                proc = self.signals("hotspots", "--repo", self.repo.path, "--json",
                                    rc=USAGE)
                self.assertEqual(proc.stdout, "")
                for part in (str(target), key, value, allowed):
                    self.assertIn(part, proc.stderr)

    def test_a_bad_user_settings_value_is_a_usage_error(self):
        env, target = self.user_settings_env({"code_graph": "never"})
        proc = self.signals("hotspots", "--repo", self.repo.path, "--json", env=env,
                            rc=USAGE)
        self.assertIn(str(target), proc.stderr)
        self.assertIn("never", proc.stderr)

    def test_a_settings_file_that_is_not_json_does_not_stop_the_run(self):
        target = self.write_settings(self.repo.path, "{not json")
        self.write_config(self.repo.path, "## Code signals\n- Window: `5`\n")
        proc = self.signals("hotspots", "--repo", self.repo.path, "--json")
        cfg = json.loads(proc.stdout)["config"]
        self.assertEqual((cfg["window_months"], cfg["source"]["window_months"]),
                         (5, "shipgate.md"))
        self.assertIn(str(target), proc.stderr)
        self.assertIn("not valid JSON", proc.stderr)
        self.assertEqual(len(proc.stderr.strip().splitlines()), 1)

    def test_a_settings_file_that_is_not_utf8_does_not_stop_the_run(self):
        """Review round 1: before ADR 0028 signals.py never read the sidecar, so a file
        with bytes that are not UTF-8 must not stop it either."""
        target = self.write_settings(self.repo.path, "{}")
        Path(target).write_bytes(b'{"code_graph": "\xff"}')
        self.write_config(self.repo.path, "## Code signals\n- Window: `5`\n")
        proc = self.signals("hotspots", "--repo", self.repo.path, "--json")
        cfg = json.loads(proc.stdout)["config"]
        self.assertEqual(cfg["window_months"], 5)
        self.assertIn(str(target), proc.stderr)
        self.assertNotIn("schema", proc.stderr)

    def test_a_broken_file_no_read_key_reaches_says_nothing(self):
        """Review round 2: the project file sets every key this script reads, so the
        walk never reaches the broken user settings file."""
        env, target = self.user_settings_env({})
        target.write_text("{oops", encoding="utf-8")
        self.write_settings(self.repo.path, {"code_graph": "off"})
        proc = self.signals("hotspots", "--repo", self.repo.path, "--json", env=env)
        self.assertEqual(json.loads(proc.stdout)["config"]["code_graph"], "off")
        self.assertEqual(proc.stderr, "")

    def test_a_bad_code_signals_line_stays_silent(self):
        """A legacy Window outside 1..1200 is dropped with no message, as before."""
        self.write_config(self.umbrella, "## Code signals\n- Window: `9`\n")
        self.write_config(self.repo.path, "## Code signals\n- Window: `0`\n")
        cfg = self.config()  # `signals_json` checks that stderr is empty
        self.assertEqual((cfg["window_months"], cfg["source"]["window_months"]),
                         (9, "shipgate.md"))


class TestRankingExclude(SignalsCase):
    """ADR 0013, amended 0.22.0: release files churn on every release, so `ranking`
    leaves them out. The table and `files` keep every file."""

    RELEASE = ["CHANGELOG.md", "pkg/CHANGELOG.md", "pkg/.claude-plugin/plugin.json",
               ".claude-plugin/marketplace.json"]

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = FixtureRepo(Path(tmp.name) / "repo")
        self.repo.commit("feat: start", ts(2020, 1, 1), writes={
            "src/a.py": "a 1\n", "src/b.py": "b 1\n",
            **{path: "0\n" for path in self.RELEASE}})
        self.repo.commit("feat: a", ts(2020, 2, 1), writes={"src/a.py": "a 2\n"})
        # Each release touches every release file: they churn the most.
        for month in range(3, 9):
            self.repo.commit(f"chore: release {month}", ts(2020, month, 1),
                             writes={path: f"{month}\n" for path in self.RELEASE})

    def write_config(self, body: str):
        target = self.repo.path / ".claude" / "shipgate.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")

    def hotspots(self):
        return self.signals_json("hotspots", "--repo", self.repo.path, "--graph", "off")

    def ranked(self, payload):
        return [f["path"] for f in payload["ranking"]["files"]]

    def test_release_files_stay_out_of_the_ranking_and_in_the_table(self):
        mod = load_signals_module()
        payload = self.hotspots()
        self.assertEqual(self.ranked(payload), ["src/a.py", "src/b.py"])
        files = [f["path"] for f in payload["files"]]
        for path in self.RELEASE:
            self.assertIn(path, files)
        # They churn the most, so the table still shows them first.
        self.assertIn(files[0], self.RELEASE)
        self.assertEqual(payload["config"]["ranking_exclude"],
                         list(mod.DEFAULT_RANKING_EXCLUDES))
        self.assertEqual(payload["config"]["source"]["ranking_exclude"], "default")
        self.assertEqual(mod.DEFAULT_RANKING_EXCLUDES, (
            "**/CHANGELOG.md", "**/.claude-plugin/plugin.json",
            ".claude-plugin/marketplace.json"))

    def test_the_table_output_keeps_release_files(self):
        table = self.signals("hotspots", "--repo", self.repo.path, "--graph", "off").stdout
        self.assertIn("pkg/CHANGELOG.md", table)

    def test_a_config_value_replaces_the_built_in_patterns(self):
        self.write_config("## Code signals\n- Ranking exclude: `src/b.py`, `**/plugin.json`\n")
        payload = self.hotspots()
        ranked = self.ranked(payload)
        self.assertIn("CHANGELOG.md", ranked)
        self.assertIn("pkg/CHANGELOG.md", ranked)
        self.assertNotIn("src/b.py", ranked)
        self.assertNotIn("pkg/.claude-plugin/plugin.json", ranked)
        self.assertEqual(payload["config"]["ranking_exclude"],
                         ["src/b.py", "**/plugin.json"])
        self.assertEqual(payload["config"]["source"]["ranking_exclude"], "shipgate.md")

    def test_an_empty_backticked_value_disables_the_built_in_patterns(self):
        for value in ("``", "` `"):
            with self.subTest(value=value):
                self.write_config(f"## Code signals\n- Ranking exclude: {value}\n")
                payload = self.hotspots()
                self.assertEqual(payload["config"]["ranking_exclude"], [])
                self.assertEqual(payload["config"]["source"]["ranking_exclude"],
                                 "shipgate.md")
                self.assertEqual(len(self.ranked(payload)), 5)
                self.assertIn("CHANGELOG.md", self.ranked(payload))

    def test_a_placeholder_or_bare_value_keeps_the_built_in_patterns(self):
        mod = load_signals_module()
        for value in ("`<globs>`", "<globs>", "src/b.py", ""):
            with self.subTest(value=value):
                self.write_config(f"## Code signals\n- Ranking exclude: {value}\n")
                payload = self.hotspots()
                self.assertEqual(payload["config"]["ranking_exclude"],
                                 list(mod.DEFAULT_RANKING_EXCLUDES))
                self.assertEqual(payload["config"]["source"]["ranking_exclude"],
                                 "default")

    def test_the_parser_reads_the_bullet(self):
        mod = load_signals_module()
        parse = mod.parse_code_signals
        self.assertEqual(parse("## Code signals\n- Ranking exclude: ``\n"),
                         {"ranking_exclude": []})
        self.assertEqual(parse("## Code signals\n- Ranking exclude: `a/, *.md`\n"),
                         {"ranking_exclude": ["a/", "*.md"]})
        self.assertEqual(parse("## Code signals\n- Ranking exclude: `<globs>`\n"), {})
        # `Exclude` keeps its rule: an empty span is absent there.
        self.assertEqual(parse("## Code signals\n- Exclude: ``\n"), {})


class TestUiFlag(SignalsCase):
    """ADR 0031, FR-004: `hotspots --json` reports the UI files among the files it
    ranks, by the project's `ui.globs` setting and the one rule of `_ui.py`."""

    GLOBS = ["web/*.tsx", "*.css"]
    # Commits per file. They set the ranking order, which is not the path order.
    # `web/notes.md` sits beside the UI files but no glob names it.
    COMMITS = {"server/api.py": 6, "styles/main.css": 5, "web/d.tsx": 4,
               "web/c.tsx": 3, "web/b.tsx": 2, "web/a.tsx": 1, "web/notes.md": 1,
               "server/db.py": 1}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.repo = self.build(self.tmp / "repo")

    def build(self, path: Path) -> FixtureRepo:
        repo = FixtureRepo(path)
        for month in range(1, 7):
            repo.commit(f"feat: step {month}", ts(2020, month, 1), writes={
                p: f"{month}\n" for p, n in self.COMMITS.items() if n >= month})
        return repo

    def write_settings(self, where: Path, data):
        target = where / ".claude" / "shipgate.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(data if isinstance(data, str) else json.dumps(data),
                          encoding="utf-8")

    def hotspots(self, *args, repo=None):
        return self.signals_json("hotspots", "--repo", repo or self.repo.path,
                                 "--graph", "off", *args)

    def test_ui_is_null_without_globs(self):
        self.assertIsNone(self.hotspots()["ui"])
        self.write_settings(self.repo.path, {"ui": {"globs": [], "widths": [390]}})
        self.assertIsNone(self.hotspots()["ui"])

    def test_ui_counts_the_ui_files_and_samples_three_in_the_ranking_order(self):
        self.write_settings(self.repo.path, {"ui": {"globs": self.GLOBS}})
        payload = self.hotspots()
        self.assertEqual(payload["ui"], {
            "files": 5, "sample": ["styles/main.css", "web/d.tsx", "web/c.tsx"]})
        shown = [f["path"] for f in payload["files"]]
        self.assertEqual([p for p in shown if p in payload["ui"]["sample"]],
                         payload["ui"]["sample"])

    def test_a_path_outside_the_globs_is_not_counted(self):
        self.write_settings(self.repo.path, {"ui": {"globs": ["web/*.tsx"]}})
        ui = self.hotspots()["ui"]
        self.assertEqual(ui, {"files": 4,
                              "sample": ["web/d.tsx", "web/c.tsx", "web/b.tsx"]})
        self.assertEqual(self.hotspots("server")["ui"], {"files": 0, "sample": []})

    def test_ui_counts_the_whole_population_not_the_rows_shown(self):
        self.write_settings(self.repo.path, {"ui": {"globs": self.GLOBS}})
        payload = self.hotspots("--top", "1")
        self.assertEqual([f["path"] for f in payload["files"]], ["server/api.py"])
        self.assertEqual(payload["ui"]["files"], 5)

    def test_ui_counts_the_touched_files_of_a_diff(self):
        self.write_settings(self.repo.path, {"ui": {"globs": self.GLOBS}})
        self.repo.write("web/a.tsx", "edited\n")
        self.repo.write("server/db.py", "edited\n")
        self.assertEqual(self.hotspots("--diff", "HEAD")["ui"],
                         {"files": 1, "sample": ["web/a.tsx"]})

    def test_the_text_form_gains_only_the_ui_line(self):
        for args in ((), ("--by-dir", "1")):
            with self.subTest(args=args):
                self.write_settings(self.repo.path, {})
                argv = ("hotspots", *args, "--repo", self.repo.path, "--graph", "off")
                plain = self.signals(*argv).stdout
                self.write_settings(self.repo.path, {"ui": {"globs": self.GLOBS}})
                self.assertEqual(
                    self.signals(*argv).stdout,
                    "ui: 5 files match ui.globs "
                    "(styles/main.css, web/d.tsx, web/c.tsx)\n" + plain)

    def test_a_ui_setting_that_cannot_be_read_leaves_ui_null_and_nothing_else(self):
        plain = self.hotspots()
        for value in ("web/*.tsx", [""], [3]):
            with self.subTest(globs=value):
                self.write_settings(self.repo.path, {"ui": {"globs": value}})
                self.assertEqual(self.hotspots(), plain)
        self.write_settings(self.repo.path, "{not json")
        proc = self.signals("hotspots", "--repo", self.repo.path, "--graph", "off",
                            "--json")
        self.assertIsNone(json.loads(proc.stdout)["ui"])

    def test_unavailable_signals_leave_ui_null(self):
        plain = self.tmp / "plain"
        (plain / "web").mkdir(parents=True)
        (plain / "web" / "a.tsx").write_text("x\n", encoding="utf-8")
        self.write_settings(plain, {"ui": {"globs": self.GLOBS}})
        payload = self.hotspots(repo=plain)
        self.assertIs(payload["available"], False)
        self.assertIsNone(payload["ui"])

    def test_an_umbrella_reads_the_settings_file_that_sets_code_signals(self):
        umbrella = self.tmp / "umbrella"
        FixtureRepo(umbrella)
        nested = self.build(umbrella / "repo")
        self.write_settings(umbrella, {"code_signals": {"window_months": 6},
                                       "ui": {"globs": ["web/*.tsx"]}})
        payload = self.hotspots(repo=nested.path)
        self.assertEqual((payload["config"]["window_months"],
                          payload["config"]["source"]["window_months"]),
                         (6, "shipgate.json"))
        self.assertEqual(payload["ui"]["files"], 4)

    # FR-025: the UI flag moves to the head of the output; nothing else changes.
    KEYS = {"available", "config", "files", "head", "own_reason", "ranking", "reason",
            "structure", "trajectory", "ui", "version"}
    UI = {"files": 5, "sample": ["styles/main.css", "web/d.tsx", "web/c.tsx"]}

    def raw(self, command, *args, repo=None):
        return self.signals(command, *args, "--repo", repo or self.repo.path,
                            "--graph", "off").stdout

    @staticmethod
    def key_orders(text):
        """The key order of each JSON object in TEXT; the outermost object is last."""
        orders = []

        def hook(pairs):
            orders.append([key for key, _ in pairs])
            return dict(pairs)

        json.loads(text, object_pairs_hook=hook)
        return orders

    def test_the_json_keeps_its_keys_its_ui_value_and_sorted_nested_objects(self):
        self.write_settings(self.repo.path, {"ui": {"globs": self.GLOBS}})
        for args, extra in (((), set()), (("--by-dir", "1"), {"dirs"}),
                            (("--blast",), {"blast"})):
            with self.subTest(args=args):
                text = self.raw("hotspots", "--json", *args)
                payload = json.loads(text)
                self.assertEqual(set(payload), self.KEYS | extra)
                self.assertEqual(payload["ui"], self.UI)
                for order in self.key_orders(text)[:-1]:
                    self.assertEqual(order, sorted(order))

    def test_blast_and_suspects_print_sorted_json(self):
        self.write_settings(self.repo.path, {"ui": {"globs": self.GLOBS}})
        for command in ("blast", "suspects"):
            with self.subTest(command=command):
                text = self.raw(command, "web/a.tsx", "--json")
                self.assertNotIn("ui", json.loads(text))
                self.assertEqual(
                    text, json.dumps(json.loads(text), sort_keys=True, indent=2) + "\n")

    def test_a_null_ui_leaves_the_table_unchanged(self):
        for args in ((), ("--by-dir", "1")):
            with self.subTest(args=args):
                self.write_settings(self.repo.path, {})
                plain = self.raw("hotspots", *args)
                for value in ("web/*.tsx", [""], [3], []):
                    self.write_settings(self.repo.path, {"ui": {"globs": value}})
                    self.assertEqual(self.raw("hotspots", *args), plain)
        bare = self.tmp / "bare"
        (bare / "web").mkdir(parents=True)
        (bare / "web" / "a.tsx").write_text("x\n", encoding="utf-8")
        plain = self.raw("hotspots", repo=bare)
        self.write_settings(bare, {"ui": {"globs": self.GLOBS}})
        self.assertEqual(self.raw("hotspots", repo=bare), plain)

    def test_ui_is_the_first_key_of_the_json(self):
        self.write_settings(self.repo.path, {"ui": {"globs": self.GLOBS}})
        for args in ((), ("--by-dir", "1"), ("--blast",)):
            with self.subTest(args=args):
                text = self.raw("hotspots", "--json", *args)
                self.assertEqual(text.splitlines()[:3],
                                 ["{", '  "ui": {', '    "files": 5,'])
                top = self.key_orders(text)[-1]
                self.assertEqual(top, ["ui"] + sorted(set(top) - {"ui"}))

    def test_a_null_ui_is_the_first_key_too(self):
        bare = self.tmp / "bare"
        bare.mkdir()
        for repo in (self.repo.path, bare):
            with self.subTest(repo=repo):
                text = self.raw("hotspots", "--json", repo=repo)
                self.assertEqual(text.splitlines()[:2], ["{", '  "ui": null,'])

    # #95 T001: the `--diff` JSON before the change; it holds after it too.
    def test_the_diff_json_has_type_surface_ui_first_and_sorted_nested_objects(self):
        self.write_settings(self.repo.path, {"ui": {"globs": self.GLOBS}})
        self.repo.write("web/a.tsx", "edited\n")
        for args in ((), ("--by-dir", "1"), ("--blast",)):
            with self.subTest(args=args):
                text = self.raw("hotspots", "--json", "--diff", "HEAD", *args)
                payload = json.loads(text)
                self.assertEqual(set(payload) - {"dirs", "blast"},
                                 self.KEYS | {"type_surface"})
                self.assertIsInstance(payload["type_surface"], dict)
                orders = self.key_orders(text)
                self.assertEqual(orders[-1][0], "ui")
                for order in orders[:-1]:
                    if set(order) != {"value", "files"}:
                        self.assertEqual(order, sorted(order))

    def test_the_ui_line_counts_one_file_in_the_singular_and_zero_without_a_sample(self):
        self.write_settings(self.repo.path, {"ui": {"globs": ["web/*.tsx"]}})
        self.repo.write("web/a.tsx", "edited\n")
        self.repo.write("server/db.py", "edited\n")
        first = self.raw("hotspots", "--diff", "HEAD").splitlines()[0]
        self.assertEqual(first, "ui: 1 file matches ui.globs (web/a.tsx)")
        first = self.raw("hotspots", "server").splitlines()[0]
        self.assertEqual(first, "ui: 0 files match ui.globs")

    def test_the_ui_line_comes_before_the_notes(self):
        dst = shallow_clone(self.repo.path, self.tmp / "shallow")
        self.write_settings(dst, {"ui": {"globs": self.GLOBS}})
        lines = self.raw("hotspots", repo=dst).splitlines()
        # No trajectory, so the sample order is not pinned here.
        self.assertTrue(lines[0].startswith("ui: 5 files match ui.globs ("), lines[0])
        self.assertEqual(lines[1], "trajectory unavailable: shallow")


# ---------------------------------------------------------------------------
# #87 T010 — type surface in `hotspots --diff`
# ---------------------------------------------------------------------------


class TestTypeSurface(SignalsCase):
    """`hotspots --diff --json` reports `type_surface`: each changed file's family, its
    surface from the family alone (a code or interface file is surface, whatever the
    change), and one value — true when any file has surface, null when none has and one
    is unknown, false when every file has none. The rules live in signals.py only; one
    fixture repository per family pins them (ADR 0037, amended 2026-11-28).

    Each fixture commits BASE on `main`, then works on `feature/x`: COMMITTED changes
    are a commit there, CHANGES stay in the working tree. A file maps to its contents;
    None removes it."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()

    def fixture(self, base, committed=None, changes=None, name="repo"):
        repo = FixtureRepo(self.tmp / name)
        repo.commit("initial import", ts(2020, 1, 1), writes=base)
        repo.git("checkout", "-q", "-b", "feature/x")
        if committed:
            writes = {p: t for p, t in committed.items() if t is not None}
            removes = [p for p, t in committed.items() if t is None]
            repo.commit("feat: change the library", ts(2020, 2, 1), writes=writes,
                        removes=removes)
        for path, text in (changes or {}).items():
            if text is None:
                (repo.path / path).unlink()
            else:
                repo.write(path, text)
        return repo

    def payload(self, repo, *args):
        return self.signals_json("hotspots", "--repo", repo.path, "--graph", "off",
                                 *args)

    def surface(self, repo, rev="main"):
        return self.payload(repo, "--diff", rev)["type_surface"]

    def assert_surface(self, repo, expected, value, rev="main"):
        """EXPECTED maps each path to (family, surface); `files` is in path order."""
        got = self.surface(repo, rev)
        self.assertEqual(set(got), {"value", "files"})
        for entry in got["files"]:
            self.assertEqual(set(entry), {"path", "family", "surface"}, entry)
        self.assertEqual({f["path"]: (f["family"], f["surface"]) for f in got["files"]},
                         expected)
        self.assertEqual([f["path"] for f in got["files"]], sorted(expected))
        self.assertIs(got["value"], value)
        return got

    def test_typescript_and_javascript(self):
        repo = self.fixture(
            base={"src/books.ts": "const shelf = 'A';\n",
                  "src/schema.ts": "import { z } from 'zod';\n",
                  "src/states.ts": "import { Type } from '@sinclair/typebox';\n",
                  "types/library.d.ts": "declare namespace Library {\n}\n",
                  "src/count.js": "function count(books) {\n  return books.length;\n}\n",
                  "web/BookCard.vue": "<script setup lang=\"ts\">\n</script>\n",
                  "src/loans.mts": "const days = 14;\n",
                  "src/members.tsx": "const shelf = 'B';\n"},
            committed={
                "src/loans.mts": "const days = 14;\n"
                                 "export function dueIn(d: number): number { return d; }\n",
                "src/members.tsx": "const shelf = 'B';\n"
                                   "type MemberProps = { name: string };\n"},
            changes={
                "src/books.ts": "const shelf = 'A';\n"
                                "export interface Book {\n  title: string;\n}\n",
                "src/schema.ts": "import { z } from 'zod';\n"
                                 "const loanSchema = z.object({ days: z.number() });\n",
                "src/states.ts": "import { Type } from '@sinclair/typebox';\n"
                                 "const LoanState = Type.Union([Type.Literal('open')]);\n",
                "types/library.d.ts": "declare namespace Library {\n"
                                      "  dueDate: string;\n}\n",
                "src/count.js": "function count(books) {\n"
                                "  const total = books.length;\n"
                                "  return books.length;\n}\n",
                "web/BookCard.vue": "<script setup lang=\"ts\">\n"
                                    "const props = defineProps<{ title: string }>();\n"
                                    "</script>\n"})
        self.assert_surface(repo, {
            "src/books.ts": ("typescript", True),
            "src/schema.ts": ("typescript", True),
            "src/states.ts": ("typescript", True),
            "types/library.d.ts": ("typescript", True),
            "src/count.js": ("typescript", True),
            "web/BookCard.vue": ("typescript", True),
            "src/loans.mts": ("typescript", True),
            "src/members.tsx": ("typescript", True)}, True)

    def test_python(self):
        repo = self.fixture(
            base={"library/models.py": "\"\"\"Models.\"\"\"\n",
                  "library/service.py": "def renew(loan):\n    return loan\n",
                  "library/limits.py": "import os\n",
                  "library/_helpers.py": "import os\n",
                  "library/kinds.py": "from typing import Literal\n",
                  "library/stubs.pyi": "import os\n"},
            committed={"library/stubs.pyi": "import os\n"
                                            "def due(days: int) -> int: ...\n"},
            changes={
                "library/models.py": "\"\"\"Models.\"\"\"\nclass Member:\n    pass\n",
                "library/service.py": "def renew(loan):\n    days = 14\n"
                                      "    return loan\n",
                "library/limits.py": "import os\nMAX_LOANS = 5\n",
                "library/_helpers.py": "import os\ndef _fold(rows):\n    return rows\n",
                "library/kinds.py": "from typing import Literal\n"
                                    "LoanState = Literal[\"open\", \"closed\"]\n"})
        self.assert_surface(repo, {
            "library/models.py": ("python", True),
            "library/service.py": ("python", True),
            "library/limits.py": ("python", True),
            "library/_helpers.py": ("python", True),
            "library/kinds.py": ("python", True),
            "library/stubs.pyi": ("python", True)}, True)

    def test_go(self):
        head = "package loans\n"
        repo = self.fixture(
            base={f"loans/{n}.go": head
                  for n in ("loan", "fees", "calc", "limits", "methods")},
            changes={
                "loans/loan.go": head + "type Loan struct {\n\tDays int\n}\n",
                "loans/fees.go": head + "func LateFee(days int) int {\n"
                                        "\treturn days\n}\n",
                "loans/calc.go": head + "func lateDays(days int) int {\n"
                                        "\treturn days\n}\n",
                "loans/limits.go": head + "const MaxRenewals = 3\n",
                "loans/methods.go": head + "func (l Loan) Renew() Loan {\n"
                                           "\treturn l\n}\n"})
        self.assert_surface(repo, {
            "loans/loan.go": ("go", True),
            "loans/fees.go": ("go", True),
            "loans/calc.go": ("go", True),
            "loans/limits.go": ("go", True),
            "loans/methods.go": ("go", True)}, True)

    def test_rust(self):
        head = "use std::fmt;\n"
        repo = self.fixture(
            base={f"src/{n}.rs": head
                  for n in ("member", "fees", "calc", "limits", "shelf")},
            changes={
                "src/member.rs": head + "struct Card {\n    id: u32,\n}\n",
                "src/fees.rs": head + "pub fn late_fee(days: u32) -> u32 {\n"
                                      "    days\n}\n",
                "src/calc.rs": head + "fn days_between(a: u32, b: u32) -> u32 {\n"
                                      "    b - a\n}\n",
                "src/limits.rs": head + "pub const MAX_LOANS: u32 = 5;\n",
                "src/shelf.rs": head + "pub(crate) trait Shelved {}\n"})
        self.assert_surface(repo, {
            "src/member.rs": ("rust", True),
            "src/fees.rs": ("rust", True),
            "src/calc.rs": ("rust", True),
            "src/limits.rs": ("rust", True),
            "src/shelf.rs": ("rust", True)}, True)

    def test_jvm_and_dotnet(self):
        repo = self.fixture(
            base={"src/Book.java": "package library;\n",
                  "src/Shelf.kt": "package library\n",
                  "src/Loans.cs": "namespace Library;\n",
                  "src/Fees.scala": "package library\n",
                  "src/Branch.swift": "import Foundation\n",
                  "src/Catalog.fs": "module Catalog\n"},
            changes={
                "src/Book.java": "package library;\npublic record Book(String title) {}\n",
                "src/Shelf.kt": "package library\ndata class Shelf(val code: String)\n",
                "src/Loans.cs": "namespace Library;\n"
                                "    public Loan Renew(Loan loan) => loan;\n",
                "src/Fees.scala": "package library\n"
                                  "  private def lateDays(a: Int): Int = a\n",
                "src/Branch.swift": "import Foundation\n"
                                    "struct Branch {\n    let code: String\n}\n",
                "src/Catalog.fs": "module Catalog\nlet count = 3\n"})
        self.assert_surface(repo, {
            "src/Book.java": ("jvm", True),
            "src/Shelf.kt": ("jvm", True),
            "src/Loans.cs": ("jvm", True),
            "src/Fees.scala": ("jvm", True),
            "src/Branch.swift": ("jvm", True),
            "src/Catalog.fs": ("jvm", True)}, True)

    def test_interface_definitions_and_a_schema_json_over_plain_json(self):
        repo = self.fixture(
            base={"api/library.proto": "syntax = \"proto3\";\n",
                  "api/schema.graphql": "type Query {\n  books: [Book]\n}\n",
                  "schemas/loan.schema.json": "{\n  \"type\": \"object\"\n}\n",
                  "openapi.yaml": "openapi: 3.0.0\n",
                  "api/member.avsc": "{\"type\": \"record\", \"name\": \"Member\"}\n",
                  "config/app.json": "{}\n"},
            changes={
                "api/library.proto": "syntax = \"proto3\";\n"
                                     "message Book {\n  string isbn = 1;\n}\n",
                "api/schema.graphql": "# lists every book\n"
                                      "type Query {\n  books: [Book]\n}\n",
                "schemas/loan.schema.json": "{\n  \"type\": \"object\",\n"
                                            "  \"required\": [\"days\"]\n}\n",
                "openapi.yaml": "openapi: 3.0.0\ninfo:\n  title: Library\n",
                "api/member.avsc": "{\"type\": \"record\", \"name\": \"Patron\"}\n",
                "config/app.json": "{\"shelves\": 3}\n"})
        self.assert_surface(repo, {
            "api/library.proto": ("interface", True),
            "api/schema.graphql": ("interface", True),
            "schemas/loan.schema.json": ("interface", True),
            "openapi.yaml": ("interface", True),
            "api/member.avsc": ("interface", True),
            "config/app.json": ("none", False)}, True)

    def test_untracked_files_count_by_family_and_excludes_apply(self):
        repo = self.fixture(
            base={"src/catalog.ts": "const shelf = 'A';\n",
                  "dist/bundle.js": "const x = 1;\n",
                  ".gitignore": "out/\n"},
            changes={
                "src/members.ts": "// members\nexport type MemberId = string;\n",
                "src/scratch.py": "print('hello')\n",
                "notes/todo.md": "- shelve the returns\n",
                # Excluded by the default excludes, tracked or not: not listed.
                "vendor/lib.js": "export const v = 1;\n",
                "dist/bundle.js": "export const y = 2;\n",
                # Ignored by .gitignore: not untracked for git, not listed.
                "out/gen.ts": "export interface Gen {}\n"})
        self.assert_surface(repo, {
            "src/members.ts": ("typescript", True),
            "src/scratch.py": ("python", True),
            "notes/todo.md": ("none", False)}, True)

    def test_untracked_python_caches_are_left_out(self):
        """#122: a tree with no `.gitignore` after its tests ran. The untracked
        `__pycache__/` files and a stray `.pyc` are not listed, so they cannot turn the
        value null; a tracked `.pyc` that changed still counts."""
        repo = self.fixture(
            base={"README.md": "# Library\n", "legacy/loans.pyc": "one\n"},
            changes={"README.md": "# Library\n\nBooks and loans.\n",
                     "legacy/loans.pyc": "two\n"})
        for path in ("__pycache__/books.cpython-312.pyc",
                     "library/__pycache__/loans.cpython-39.opt-1.pyc",
                     "library/__pycache__/notes.txt", "scratch/old.pyc"):
            (repo.path / path).parent.mkdir(parents=True, exist_ok=True)
            (repo.path / path).write_bytes(b"\x00\x01")
        self.assert_surface(repo, {"README.md": ("none", False),
                                   "legacy/loans.pyc": ("unknown", None)}, None)
        repo.write("legacy/loans.pyc", "one\n")
        self.assert_surface(repo, {"README.md": ("none", False)}, False)

    def test_a_removed_file_counts(self):
        """A deleted code file has surface: the family decides, not the lines left."""
        repo = self.fixture(
            base={"src/catalog.ts": "export function findBook(isbn: string) {\n"
                                    "  return isbn;\n}\nconst shelf = 'A';\n",
                  "loans/shelf.go": "package loans\n\ntype Shelf struct{}\n"},
            committed={"loans/shelf.go": None},
            changes={"src/catalog.ts": "const shelf = 'A';\n"})
        self.assert_surface(repo, {
            "src/catalog.ts": ("typescript", True),
            "loans/shelf.go": ("go", True)}, True)

    def test_any_change_to_a_code_file_counts(self):
        """No line is read: a body edit and a comment-only edit of a code file are surface,
        because the review errs toward looking (the user's decision of 2026-11-28)."""
        repo = self.fixture(
            base={"src/count.ts": "function count(books: string[]): number {\n"
                                  "  return books.length;\n}\n",
                  "library/models.py": "import os\n"},
            changes={"src/count.ts": "function count(books: string[]): number {\n"
                                     "  return books.length + 0;\n}\n",
                     "library/models.py": "import os\n\n# class Member:\n#   pass\n"})
        self.assert_surface(repo, {"src/count.ts": ("typescript", True),
                                   "library/models.py": ("python", True)}, True)

    def test_a_docs_only_diff_is_false(self):
        names = ("README.md", "docs/guide.rst", ".github/workflows/ci.yml",
                 "db/migrations/0002_loans.sql", "styles/site.css",
                 "scripts/release.sh", "config/library.toml", ".env.example")
        repo = self.fixture(base={n: "one\n" for n in names},
                            changes={n: "two\n" for n in names})
        logo = repo.path / "assets" / "logo.png"
        logo.parent.mkdir(parents=True)
        logo.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x01")
        expected = {n: ("none", False) for n in names}
        expected["assets/logo.png"] = ("none", False)
        self.assert_surface(repo, expected, False)

    def test_an_unknown_extension_is_null(self):
        repo = self.fixture(
            base={"lib/loans.ex": "defmodule Loans do\nend\n",
                  "README.md": "# Library\n", "src/books.ts": "const a = 1;\n"},
            changes={"lib/loans.ex": "defmodule Loans do\n  def renew, do: 1\nend\n",
                     "README.md": "# Library\n\nBooks and loans.\n"})
        self.assert_surface(repo, {"lib/loans.ex": ("unknown", None),
                                   "README.md": ("none", False)}, None)
        # Surface anywhere wins over an unknown file.
        repo.write("src/books.ts", "const a = 2;\n")
        self.assert_surface(repo, {"lib/loans.ex": ("unknown", None),
                                   "README.md": ("none", False),
                                   "src/books.ts": ("typescript", True)}, True)

    def test_an_empty_diff_is_false_with_no_files(self):
        repo = self.fixture(base={"src/books.ts": "const a = 1;\n"})
        self.assertEqual(self.surface(repo, "HEAD"), {"value": False, "files": []})

    def test_the_key_is_present_with_diff_only(self):
        repo = self.fixture(base={"src/books.ts": "const a = 1;\n"},
                            changes={"src/books.ts": "export const a = 1;\n"})
        self.assertNotIn("type_surface", self.payload(repo))
        self.assertNotIn("type_surface", self.payload(repo, "--by-dir", "1"))
        self.assertIn("type_surface", self.payload(repo, "--diff", "main"))
        self.assertIs(self.payload(repo, "--diff", "main", "--by-dir", "1")
                      ["type_surface"]["value"], True)

    def test_no_repository_leaves_it_null(self):
        plain = self.tmp / "plain"
        plain.mkdir()
        (plain / "books.ts").write_text("export const a = 1;\n", encoding="utf-8")
        payload = self.signals_json("hotspots", "--repo", plain, "--diff", "HEAD")
        self.assertIs(payload["available"], False)
        self.assertIn("type_surface", payload)
        self.assertIsNone(payload["type_surface"])

    # #95 FR-004: `type_surface` is the second key, after `ui`, and its `value` comes
    # before its `files`, so a reader of the head sees it. Nothing else changes.
    def raw(self, repo, *args):
        return self.signals("hotspots", "--repo", repo, "--graph", "off", "--json",
                            *args).stdout

    def test_type_surface_is_on_line_3_and_its_value_on_line_4(self):
        repo = self.fixture(base={"src/books.ts": "const a = 1;\n"},
                            changes={"src/books.ts": "export const a = 1;\n"})
        for args in ((), ("--by-dir", "1"), ("--blast",)):
            with self.subTest(args=args):
                lines = self.raw(repo.path, "--diff", "main", *args).splitlines()
                self.assertEqual(lines[:4], ["{", '  "ui": null,',
                                             '  "type_surface": {', '    "value": true,'])

    def test_a_null_type_surface_is_on_line_3(self):
        plain = self.tmp / "plain"
        plain.mkdir()
        (plain / "books.ts").write_text("export const a = 1;\n", encoding="utf-8")
        lines = self.raw(plain, "--diff", "HEAD").splitlines()
        self.assertEqual(lines[:3], ["{", '  "ui": null,', '  "type_surface": null,'])

    def test_the_json_without_diff_does_not_change(self):
        repo = self.fixture(base={"src/books.ts": "const a = 1;\n"},
                            changes={"src/books.ts": "export const a = 1;\n"})
        for args in ((), ("--by-dir", "1"), ("--blast",)):
            with self.subTest(args=args):
                text = self.raw(repo.path, *args)
                ordered = json.loads(json.dumps(json.loads(text), sort_keys=True))
                expected = {"ui": ordered.pop("ui"), **ordered}
                self.assertEqual(text, json.dumps(expected, indent=2) + "\n")

    def test_only_the_order_changes(self):
        """The text is the sorted-key payload with `ui` first, `type_surface` second and
        `value` before `files`; the parsed payload is the payload."""
        repo = self.fixture(base={"src/books.ts": "const a = 1;\n", "README.md": "x\n"},
                            changes={"src/books.ts": "export const a = 1;\n",
                                     "README.md": "y\n"})
        text = self.raw(repo.path, "--diff", "main")
        ordered = json.loads(json.dumps(json.loads(text), sort_keys=True))
        surface = ordered.pop("type_surface")
        expected = {"ui": ordered.pop("ui"),
                    "type_surface": {"value": surface.pop("value"), **surface},
                    **ordered}
        self.assertEqual(set(surface), {"files"})
        self.assertEqual(text, json.dumps(expected, indent=2) + "\n")

    def test_it_is_computed_when_trajectory_and_structure_are_unavailable(self):
        # Rust only: no adapter reads it, so structure is unavailable; shallow: no
        # trajectory. The repository is there, so the surface still is.
        source = self.fixture(base={"src/fees.rs": "use std::fmt;\n"}, name="source")
        dst = shallow_clone(source.path, self.tmp / "shallow")
        (dst / "src" / "fees.rs").write_text(
            "use std::fmt;\npub fn late_fee() -> u32 { 1 }\n", encoding="utf-8")
        payload = self.signals_json("hotspots", "--repo", dst, "--graph", "off",
                                    "--diff", "HEAD")
        self.assertIs(payload["available"], False)
        self.assertEqual(payload["type_surface"], {
            "value": True,
            "files": [{"path": "src/fees.rs", "family": "rust", "surface": True}]})

    def test_the_table_does_not_change(self):
        repo = self.fixture(base={"src/books.ts": "const a = 1;\n"},
                            changes={"src/books.ts": "export interface Book {}\n"})
        text = self.signals("hotspots", "--graph", "off", "--diff", "main",
                            "--repo", repo.path).stdout
        self.assertNotIn("surface", text)
        self.assertIs(self.surface(repo)["value"], True)

    def test_a_migrations_directory_is_no_surface_in_any_case(self):
        repo = self.fixture(base={"README.md": "library\n"},
                            changes={"Data/Migrations/0001_Books.cs":
                                     "public class Books { }\n"})
        self.assert_surface(repo, {"Data/Migrations/0001_Books.cs": ("none", False)}, False)

    def test_a_git_failure_leaves_the_flag_null_not_the_call_failed(self):
        """`hotspots --diff` with a git whose untracked-file listing fails: the call keeps
        its ranking, and only `type_surface` is null."""
        repo = self.fixture(base={"src/books.ts": "const a = 1;\n"},
                            changes={"src/books.ts": "const a = 2;\n"})
        shim_dir = self.tmp / "bin"
        shim_dir.mkdir()
        shim, real_git = shim_dir / "git", shutil.which("git")
        shim.write_text('#!/bin/sh\nfor arg in "$@"; do [ "$arg" = "--others" ] && exit 128; '
                        f'done\nexec "{real_git}" "$@"\n', encoding="utf-8")
        shim.chmod(0o755)
        base = hermetic_env()
        env = dict(base, PATH=f"{shim_dir}{os.pathsep}{base['PATH']}")
        args = ("hotspots", "--repo", repo.path, "--graph", "off", "--diff", "main")
        control = self.signals_json(*args)
        broken = self.signals_json(*args, env=env)
        self.assertIsNotNone(control["type_surface"])
        self.assertIsNone(broken["type_surface"])
        del control["type_surface"], broken["type_surface"]
        self.assertEqual(broken, control)


# ---------------------------------------------------------------------------
# T005 — trajectory + labels
# ---------------------------------------------------------------------------


class TestFixPattern(unittest.TestCase):
    """FR-001 / FR-002: the default fix pattern, subject line only."""

    @classmethod
    def setUpClass(cls):
        mod = load_signals_module()
        cls.regex = re.compile(mod.DEFAULT_FIX_PATTERN, re.IGNORECASE)

    def test_positives(self):
        for subject in ("fix(x): guard nulls", "fix!: drop legacy", "fix: typo",
                        'Revert "feat: add x"', "revert: bad change",
                        "bug in parser", "hotfix", "Fixes the loader",
                        "fixed the build", "regression in export", "HOTFIX now",
                        "bugfix: null deref", "bugfixes for the loader",
                        "bugs in export", "hotfixes rolled up", "hot fix for x",
                        "fixing the parser"):
            self.assertRegex(subject, self.regex)

    def test_negatives(self):
        for subject in ("prefix the thing", "bugle call", "suffix handling",
                        "debug logging", "feat: fixture helpers",
                        "affix labels", "reverted? no: reverting",
                        "fixup! feat: x", "fixtures only", "rename fix_parser",
                        "debugs the loader"):
            self.assertIsNone(self.regex.search(subject), msg=subject)


class TestLabels(unittest.TestCase):
    """FR-003: nearest-rank quartiles, ties stable."""

    @classmethod
    def setUpClass(cls):
        cls.mod = load_signals_module()

    def test_quartiles_over_a_known_population(self):
        self.assertEqual(self.mod.quartile_labels([1, 1, 1, 1, 4, 4, 5]),
                         ["low", "low", "low", "low", "high", "high", "top"])

    def test_equal_values_get_equal_labels(self):
        labels = self.mod.quartile_labels([3, 7, 3, 9, 7, 1, 3, 7])
        by_value = {}
        for value, label in zip([3, 7, 3, 9, 7, 1, 3, 7], labels):
            by_value.setdefault(value, set()).add(label)
        self.assertTrue(all(len(s) == 1 for s in by_value.values()), by_value)

    def test_all_equal_is_all_low_and_none_passes_through(self):
        # no spread among the non-zero values (q1 == q3): `mid`, like the few-values rule
        self.assertEqual(self.mod.quartile_labels([2, 2, 2, 2]), ["mid"] * 4)
        self.assertEqual(self.mod.quartile_labels([0, 2, 2, 2, 2]), ["low"] + ["mid"] * 4)
        # ... but a value above that plateau still ranks `top`
        self.assertEqual(self.mod.quartile_labels([1] * 8 + [9]), ["mid"] * 8 + ["top"])
        self.assertEqual(self.mod.quartile_labels([2, 2, 2]), ["mid"] * 3)  # < 4 non-zero
        self.assertEqual(self.mod.quartile_labels([None, 1, 2, 3, 4]),
                         [None, "low", "mid", "high", "top"])
        self.assertEqual(self.mod.quartile_labels([]), [])

    def test_zeros_are_low_and_quartiles_run_over_the_non_zero_values(self):
        values = [0] * 30 + [1, 2, 3, 9]
        labels = self.mod.quartile_labels(values)
        self.assertEqual(labels[:30], ["low"] * 30)
        self.assertEqual(labels[30:], ["low", "mid", "high", "top"])

    def test_fewer_than_four_non_zero_values_are_mid_never_top(self):
        self.assertEqual(self.mod.quartile_labels([0] * 50 + [1]), ["low"] * 50 + ["mid"])
        self.assertEqual(self.mod.quartile_labels([0, 0, 5, 1, None]),
                         ["low", "low", "mid", "mid", None])


class TestTrajectory(StandardRepoCase):
    """FR-001 / FR-003 / FR-007 / FR-008 on the standard fixture."""

    def test_population_excludes_vendored_lockfiles_and_deleted_and_renamed_away(self):
        paths = set(self.rows())
        self.assertEqual(paths, {"docs/a.md", "docs/b.md", "docs/c.md", "src/hot.py",
                                 "src/new_name.py", "src/one_fix.py", "src/stable.py"})

    def test_counts_are_exact(self):
        rows = self.rows()
        hot = rows["src/hot.py"]
        self.assertEqual((hot["commits"], hot["fixes"], hot["fix_rate"]), (5, 3, 0.6))
        self.assertEqual((hot["authors"], hot["top_share"]), (2, 0.8))
        self.assertEqual((hot["age_days"], hot["stale_days"]), (335, 61))
        stable = rows["src/stable.py"]
        self.assertEqual((stable["age_days"], stable["stale_days"]), (335, 335))
        self.assertEqual((stable["commits"], stable["authors"], stable["top_share"]),
                         (1, 1, 1.0))
        self.assertEqual(rows["docs/c.md"]["stale_days"], 0)
        self.assertEqual(rows["src/one_fix.py"]["age_days"], 122)

    def test_rename_history_lands_on_the_new_path(self):
        new = self.rows()["src/new_name.py"]
        self.assertEqual((new["commits"], new["fixes"]), (4, 1))
        self.assertEqual((new["age_days"], new["stale_days"]), (335, 183))

    def test_labels_and_risk(self):
        rows = self.rows()
        self.assertEqual(rows["src/hot.py"]["labels"]["commits"], "top")
        # three non-zero fix rates (< 4): all `mid`, never `top`
        self.assertEqual(rows["src/hot.py"]["labels"]["fix_rate"], "mid")
        self.assertEqual(rows["src/hot.py"]["risk"], "top")
        self.assertEqual(rows["src/new_name.py"]["risk"], "high")
        self.assertEqual(rows["docs/c.md"]["risk"], "high")
        self.assertEqual(rows["docs/a.md"]["labels"],
                         rows["docs/b.md"]["labels"])  # ties
        self.assertEqual(rows["docs/a.md"]["labels"]["stale_days"], "high")
        self.assertIsNone(rows["docs/a.md"]["labels"]["fan_in"])
        self.assertIsNone(rows["docs/a.md"]["fan_in"])
        self.assertEqual(rows["docs/a.md"]["structure"], "unknown")

    def test_few_commits_force_fix_rate_low(self):
        one = self.rows()["src/one_fix.py"]
        self.assertEqual((one["commits"], one["fix_rate"]), (1, 1.0))
        self.assertEqual(one["labels"]["fix_rate"], "low")
        self.assertEqual(one["risk"], "low")

    def test_sort_order(self):
        paths = [f["path"] for f in self.hotspots()["files"]]
        self.assertEqual(paths, ["src/hot.py", "src/new_name.py", "docs/c.md",
                                 "src/one_fix.py", "docs/a.md", "docs/b.md",
                                 "src/stable.py"])

    def test_top_truncates(self):
        paths = [f["path"] for f in self.hotspots("--top", "2")["files"]]
        self.assertEqual(paths, ["src/hot.py", "src/new_name.py"])

    def test_positional_paths_filter_rows_not_labels(self):
        full = self.rows()
        filtered = self.rows("src/hot.py", "docs")
        self.assertEqual(set(filtered), {"src/hot.py", "docs/a.md", "docs/b.md",
                                         "docs/c.md"})
        for path, row in filtered.items():
            self.assertEqual(row, full[path], msg=path)

    def test_scope_changes_the_population(self):
        scoped = self.rows("--scope", "docs")
        self.assertEqual(set(scoped), {"docs/a.md", "docs/b.md", "docs/c.md"})
        self.assertEqual(scoped["docs/a.md"]["labels"]["stale_days"], "mid")
        self.assertNotEqual(scoped["docs/a.md"]["labels"],
                            self.rows()["docs/a.md"]["labels"])

    def test_diff_filters_to_changed_and_uncommitted_files(self):
        paths = {f["path"] for f in self.hotspots("--diff", "HEAD~2")["files"]}
        self.assertEqual(paths, {"docs/c.md", "src/hot.py"})
        target = self.root / "src" / "stable.py"
        original = target.read_text()
        target.write_text("changed\n")
        try:
            paths = {f["path"] for f in self.hotspots("--diff", "HEAD~1")["files"]}
        finally:
            target.write_text(original)
        self.assertEqual(paths, {"docs/c.md", "src/stable.py"})
        self.signals("hotspots", "--repo", self.root, "--diff", "no-such-rev",
                     rc=USAGE)

    def test_json_shape(self):
        payload = self.hotspots()
        self.assertEqual(payload["version"], 1)
        self.assertIs(payload["available"], True)
        self.assertEqual(payload["head"], self.repo.git("rev-parse", "HEAD").strip())
        self.assertEqual(payload["trajectory"],
                         {"available": True, "reason": None, "commits_scanned": 11})
        self.assertEqual(payload["structure"], {
            "available": True, "reason": None, "languages": ["python"],
            "files_scanned": 4, "source": "regex", "graph": {
                "state": "absent", "reason": "graph-not-installed", "version": None,
                "index_root": None, "built": None, "sync": "none",
                "outside_repo": None, "reexport_edges": None}})
        self.assertEqual(set(payload["files"][0]), {
            "path", "commits", "fixes", "fix_rate", "age_days", "stale_days",
            "authors", "top_share", "fan_in", "fan_out", "unresolved", "structure",
            "labels", "risk"})
        self.assertEqual(set(payload["files"][0]["labels"]), {
            "commits", "fix_rate", "age_days", "stale_days", "authors", "top_share",
            "fan_in", "fan_out"})

    def test_table(self):
        proc = self.signals("hotspots", "--repo", self.root)
        self.assertEqual(proc.stderr, "")
        lines = proc.stdout.splitlines()
        self.assertEqual(lines[0].split(), ["path", "commits", "fix%", "age", "stale",
                                            "auth", "top%", "in", "out", "risk"])
        self.assertEqual(lines[1].split(),
                         ["src/hot.py", "5", "60", "335", "61", "2", "80", "0", "0",
                          "top"])
        docs_a = next(line for line in lines if line.startswith("docs/a.md"))
        self.assertEqual(docs_a.split()[-3:], ["-", "-", "low"])  # no adapter

        self.assertEqual(len(lines), 8)

    def test_default_repo_is_the_cwd_toplevel(self):
        proc = self.signals("hotspots", "--json", cwd=self.root / "src")
        self.assertEqual(len(json.loads(proc.stdout)["files"]), 7)


class TestWindow(SignalsCase):
    """The window edge is inclusive; 'now' is HEAD's committer time."""

    def test_window_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = FixtureRepo(Path(tmp) / "r")
            repo.commit("fix: old", ts(2019, 12, 31, 23, 59, 59), writes={"b.txt": "b"})
            repo.commit("fix: edge", ts(2020, 1, 1), writes={"a.txt": "a"})
            repo.commit("head", ts(2020, 7, 1), writes={"c.txt": "c"})
            rows = {f["path"]: f for f in self.signals_json(
                "hotspots", "--repo", repo.path, "--window", "6")["files"]}
            self.assertEqual((rows["a.txt"]["commits"], rows["a.txt"]["fixes"]), (1, 1))
            self.assertEqual((rows["b.txt"]["commits"], rows["b.txt"]["fixes"]), (0, 0))
            self.assertEqual(rows["b.txt"]["age_days"], 182)
            self.assertEqual(rows["b.txt"]["authors"], 0)
            rows = {f["path"]: f for f in self.signals_json(
                "hotspots", "--repo", repo.path, "--window", "7")["files"]}
            self.assertEqual(rows["b.txt"]["commits"], 1)


# ---------------------------------------------------------------------------
# T007 — structure: adapters, graph, blast
# ---------------------------------------------------------------------------

TSCONFIG = """{
  // project config: comments and trailing commas are legal here
  "compilerOptions": {
    "baseUrl": ".",
    /* aliases */
    "paths": { "@lib/*": ["web/lib/*"], },
  },
}
"""

STRUCTURE_FILES = {
    # TS / JS
    "tsconfig.json": TSCONFIG,
    "web/lib/util.ts": "export const u = 1;\n",
    "web/lib/index.ts": "export * from './util';\n",
    "web/lib/aliased.ts": "export const only = 'reached through the alias only';\n",
    "web/app.ts": (
        "import { u } from './lib';\n"
        "import x from './helper.js';\n"
        "import '@lib/aliased';\n"
        "import React from 'react';\n"
        "// import y from './commented';\n"
        "const z = require('./legacy');\n"
        "const lazy = () => import('./lazy');\n"
        "import {\n  a,\n  b,\n} from './lib/util';\n"
    ),
    "web/helper.ts": "export default 1;\n",
    "web/legacy.js": "module.exports = {};\n",
    "web/lazy.tsx": "export const L = 1;\n",
    "web/broken.ts": "import a from './missing';\n",
    "cyc/x.ts": "import { y } from './y';\n",
    "cyc/y.ts": "import { x } from './x';\n",
    # Python
    "src/pkg/__init__.py": "from .core import run\n",
    "src/pkg/core.py": "import os\nfrom . import helpers\n",
    "src/pkg/helpers.py": "# import pkg.core\nX = 1\n",
    "tools/cli.py": "import pkg\nfrom pkg.core import run\n",
    "tools/bad.py": "from .missing import x\n",
    "lib/shared.py": "from pkg import helpers\n",
    "top.py": "import tools.cli\n",
    "chain/a.py": "A = 1\n",
    "chain/b.py": "from . import a\n",
    "chain/c.py": "from . import b\n",
    # Go
    "go.mod": "module example.com/svc\n\ngo 1.22\n",
    "cmd/main.go": (
        "package main\n\nimport (\n\t\"fmt\"\n\t\"example.com/svc/internal/store\"\n"
        "\talias \"example.com/svc/internal/util\"\n)\n"
    ),
    "cmd/other.go": "package main\n\nimport \"example.com/svc/internal/missing\"\n",
    "internal/store/store.go": "package store\n",
    "internal/store/db.go": "package store\n",
    "internal/store/store_test.go": "package store\n",
    "internal/util/util.go": "package util\n\nimport \"example.com/svc/internal/store\"\n",
    # no adapter
    "app/model.rb": "require 'thing'\n",
}


class TestStructure(SignalsCase):
    """FR-004: adapters, fan-in/out, partial/unknown, blast."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls._tmp.name) / "repo"
        cls.repo = FixtureRepo(cls.root)
        cls.repo.commit("initial import", ts(2020, 1, 1), writes=STRUCTURE_FILES)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def rows(self, *args):
        payload = self.signals_json("hotspots", "--repo", self.root, "--top", "100",
                                    *args)
        return {f["path"]: f for f in payload["files"]}

    def blast(self, *args):
        return self.signals_json("blast", "--repo", self.root, *args)

    def test_structure_summary(self):
        payload = self.signals_json("hotspots", "--repo", self.root)
        structure = payload["structure"]
        self.assertIs(structure["available"], True)
        self.assertEqual(structure["languages"], ["go", "python", "ts-js"])
        self.assertEqual(structure["files_scanned"], 26)

    def test_ts_js_resolution(self):
        rows = self.rows()
        # index, helper, aliased (tsconfig alias), legacy, lazy, util (multi-line import)
        self.assertEqual(rows["web/app.ts"]["fan_out"], 6)
        self.assertEqual(rows["web/app.ts"]["structure"], "ok")
        self.assertEqual(rows["web/lib/util.ts"]["fan_in"], 2)  # index.ts + app.ts
        self.assertEqual(rows["web/lib/index.ts"]["fan_in"], 1)
        self.assertEqual(rows["web/lib/aliased.ts"]["fan_in"], 1)  # commented tsconfig
        self.assertEqual(rows["web/helper.ts"]["fan_in"], 1)  # './helper.js' -> .ts
        self.assertEqual(rows["web/legacy.js"]["fan_in"], 1)  # require()
        self.assertEqual(rows["web/lazy.tsx"]["fan_in"], 1)  # import()

    def test_unresolved_relative_import_is_partial(self):
        broken = self.rows()["web/broken.ts"]
        self.assertEqual((broken["structure"], broken["unresolved"], broken["fan_out"]),
                         ("partial", 1, 0))
        self.assertEqual(self.rows()["tools/bad.py"]["structure"], "partial")
        self.assertEqual(self.rows()["cmd/other.go"]["unresolved"], 1)

    def test_tsconfig_that_does_not_parse_skips_aliases_silently(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = FixtureRepo(Path(tmp) / "r")
            repo.commit("one", ts(2020, 1, 1), writes={
                "tsconfig.json": "{ this is not json",
                "a.ts": "import '@lib/b';\nimport './b';\n", "b.ts": "export {};\n"})
            proc = self.signals("hotspots", "--repo", repo.path, "--json")
            self.assertEqual(proc.stderr, "")
            rows = {f["path"]: f for f in json.loads(proc.stdout)["files"]}
            self.assertEqual((rows["a.ts"]["fan_out"], rows["a.ts"]["structure"]),
                             (1, "ok"))

    def test_python_resolution(self):
        rows = self.rows()
        self.assertEqual(rows["src/pkg/core.py"]["fan_in"], 2)  # __init__ + tools/cli
        self.assertEqual(rows["src/pkg/helpers.py"]["fan_in"], 2)  # core + lib/shared
        self.assertEqual(rows["src/pkg/__init__.py"]["fan_in"], 1)  # `import pkg`
        self.assertEqual(rows["tools/cli.py"]["fan_in"], 1)  # top.py, repo root
        self.assertEqual(rows["tools/cli.py"]["fan_out"], 2)
        self.assertEqual(rows["src/pkg/core.py"]["fan_out"], 1)  # os is external

    def test_go_resolution(self):
        rows = self.rows()
        self.assertEqual(rows["cmd/main.go"]["fan_out"], 3)  # store.go, db.go, util.go
        self.assertEqual(rows["internal/store/store.go"]["fan_in"], 2)
        self.assertEqual(rows["internal/store/db.go"]["fan_in"], 2)
        self.assertEqual(rows["internal/store/store_test.go"]["fan_in"], 0)

    def test_no_adapter_is_unknown_with_null_counts(self):
        model = self.rows()["app/model.rb"]
        self.assertEqual(model["structure"], "unknown")
        self.assertEqual((model["fan_in"], model["fan_out"], model["unresolved"]),
                         (None, None, None))
        self.assertIsNone(model["labels"]["fan_in"])

    def test_fan_labels_are_populated(self):
        rows = self.rows()
        # non-zero fan-ins are 1s and 2s: the 2s are the top quarter's value, so `high`
        self.assertEqual(rows["web/lib/util.ts"]["labels"]["fan_in"], "high")
        self.assertEqual(rows["web/app.ts"]["labels"]["fan_out"], "top")
        self.assertEqual(rows["chain/c.py"]["labels"]["fan_in"], "low")

    def test_blast_follows_the_chain_and_excludes_seeds(self):
        blast = self.blast("chain/a.py")["blast"]
        self.assertEqual(blast, {"size": 2, "files": ["chain/b.py", "chain/c.py"],
                                 "truncated": False, "by_dir": {"chain": 2},
                                 "unknown_seeds": [], "tests": None,
                                 "tests_reason": None})

    def test_blast_terminates_on_a_cycle(self):
        blast = self.blast("cyc/x.ts")["blast"]
        self.assertEqual((blast["size"], blast["files"]), (1, ["cyc/y.ts"]))

    def test_blast_limit_truncates(self):
        blast = self.blast("chain/a.py", "--limit", "1")["blast"]
        self.assertEqual((blast["size"], blast["files"], blast["truncated"]),
                         (2, ["chain/b.py"], True))

    def test_blast_reports_unknown_seeds(self):
        blast = self.blast("app/model.rb", "nope/missing.py", "chain/a.py")["blast"]
        self.assertEqual(blast["unknown_seeds"], ["app/model.rb", "nope/missing.py"])
        self.assertEqual(blast["size"], 2)

    def test_blast_table(self):
        proc = self.signals("blast", "chain/a.py", "--repo", self.root)
        self.assertEqual(proc.stderr, "")
        self.assertIn("blast radius: 2 files", proc.stdout)
        self.assertIn("chain/c.py", proc.stdout)

    def test_hotspots_blast_attaches_the_radius_of_the_selected_rows(self):
        payload = self.signals_json("hotspots", "--repo", self.root, "chain/a.py",
                                    "--blast")
        self.assertEqual(payload["blast"]["files"], ["chain/b.py", "chain/c.py"])
        table = self.signals("hotspots", "--repo", self.root, "chain/a.py", "--blast")
        self.assertIn("blast radius: 2 files", table.stdout)

    def test_structure_works_on_a_shallow_clone(self):
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp) / "shallow"
            result = subprocess.run(
                ["git", "clone", "-q", "--depth", "1", f"file://{self.root}", str(dst)],
                capture_output=True, text=True)
            if result.returncode != 0:
                raise unittest.SkipTest(f"shallow clone failed: {result.stderr}")
            payload = self.signals_json("hotspots", "--repo", dst, "chain")
            self.assertIs(payload["available"], True)
            self.assertEqual(payload["trajectory"]["reason"], "shallow")
            rows = {f["path"]: f for f in payload["files"]}
            self.assertEqual(rows["chain/a.py"]["fan_in"], 1)
            self.assertIsNone(rows["chain/a.py"]["commits"])
            self.assertIsNone(rows["chain/a.py"]["risk"])
            self.assertEqual(self.blast_at(dst)["blast"]["size"], 2)

    def blast_at(self, repo):
        return self.signals_json("blast", "chain/a.py", "--repo", repo)


# ---------------------------------------------------------------------------
# T008 — --by-dir, suspects
# ---------------------------------------------------------------------------


class TestByDir(SignalsCase):
    """FR-005: directories union distinct commits; labels are the max."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls._tmp.name) / "repo"
        repo = cls.repo = FixtureRepo(cls.root)
        repo.commit("fix: five files at once", ts(2020, 1, 1), writes={
            "d1/a.py": "A = 1\n", "d1/b.py": "from . import a\n", "d1/c.py": "C\n",
            "d1/d.py": "D\n", "d1/e.py": "E\n", "README.md": "r\n"})
        repo.commit("feat: a", ts(2020, 2, 1), writes={"d1/a.py": "A = 2\n"})
        repo.commit("fix: x", ts(2020, 3, 1), writes={
            "d2/x.py": "X\n", "d2/y.py": "from d1 import a\n"})
        repo.commit("docs", ts(2020, 4, 1), writes={"deep/er/z.py": "Z\n"})

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def dirs(self, *args):
        payload = self.signals_json("hotspots", "--repo", self.root, *args)
        self.assertEqual(payload["files"], [])
        return {d["dir"]: d for d in payload["dirs"]}

    def test_a_multi_file_commit_counts_once(self):
        d1 = self.dirs("--by-dir", "1")["d1"]
        self.assertEqual((d1["files"], d1["commits"], d1["fixes"], d1["fix_rate"]),
                         (5, 2, 1, 0.5))

    def test_fan_in_is_the_importer_union_minus_own_files(self):
        dirs = self.dirs("--by-dir", "1")
        self.assertEqual(dirs["d1"]["fan_in"], 1)  # d2/y.py; d1/b.py is internal
        self.assertEqual(dirs["d2"]["fan_in"], 0)
        self.assertIsNone(dirs["."]["fan_in"])  # README.md only: no adapter

    def test_labels_are_the_max_over_member_files(self):
        files = self.signals_json("hotspots", "--repo", self.root)["files"]
        dirs = self.dirs("--by-dir", "1")
        rank = {"low": 0, "mid": 1, "high": 2, "top": 3}
        for name in ("commits", "fix_rate", "stale_days"):
            members = [f["labels"][name] for f in files if f["path"].startswith("d1/")]
            self.assertEqual(dirs["d1"]["labels"][name],
                             max(members, key=rank.get), msg=name)
        self.assertEqual(dirs["d1"]["risk"],
                         max((f["risk"] for f in files if f["path"].startswith("d1/")),
                             key=rank.get))

    def test_depth_and_root_files(self):
        self.assertIn("deep", self.dirs("--by-dir", "1"))
        dirs = self.dirs("--by-dir", "2")
        self.assertIn("deep/er", dirs)
        self.assertIn(".", dirs)
        self.assertEqual(dirs["d1"]["files"], 5)

    def test_by_dir_respects_the_row_filter_and_top(self):
        self.assertEqual(set(self.dirs("--by-dir", "1", "d2")), {"d2"})
        self.assertEqual(len(self.dirs("--by-dir", "1", "--top", "1")), 1)

    def test_dir_row_keys_are_pinned(self):
        # Additive changes extend this set on purpose; a drop or a rename breaks
        # route-and-map and clarify, which read these rows.
        for row in self.dirs("--by-dir", "2").values():
            self.assertEqual(set(row), {"dir", "files", "commits", "fixes", "fix_rate",
                                        "fan_in", "labels", "risk", "own_share",
                                        "unfamiliar"}, msg=row["dir"])

    def test_by_dir_table(self):
        proc = self.signals("hotspots", "--repo", self.root, "--by-dir", "1")
        lines = proc.stdout.splitlines()
        self.assertEqual(lines[0].split(), ["dir", "files", "commits", "fix%", "in",
                                            "risk"])
        self.assertTrue(any(line.split()[:3] == ["d1", "5", "2"] for line in lines))


OWNER = ("Owner Fixture", "owner@example.test")
ME = ("Me Fixture", "me@example.test")


def no_git_identity_env(base=None):
    """The hermetic environment with git's global and system files out of reach, so
    only a repo-local `user.email` gives an identity: the maintainer's own must never
    reach a test."""
    env = hermetic_env(base)
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    return env


class TestOwnShare(SignalsCase):
    """#24 FR-014, FR-015 / SC-001: the current identity's share of a directory's
    in-window commits, and `unfamiliar` below 0.10. HEAD is 2021-06-01; the default
    12-month window starts 2020-06-01.

    mine/   2 commits, both by ME                         -> 1.0,  familiar
    theirs/ 20 by OWNER, 1 by ME touching both its files  -> 1/21, unfamiliar
    edge/   9 by OWNER, 1 by ME                           -> 0.10, familiar (not below)
    old/    2 by ME, both before the window               -> 0.0,  unfamiliar
    near/   19 by OWNER, 2 by ME                          -> 2/21 = 0.095, shown 0.1,
                                                             familiar: the flag follows
                                                             the number the row shows
    """

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls._tmp.name) / "repo"
        repo = cls.repo = FixtureRepo(cls.root)
        repo.commit("old one", ts(2019, 1, 1), writes={"old/o.py": "1\n"}, author=ME)
        repo.commit("old two", ts(2019, 2, 1), writes={"old/o.py": "2\n"}, author=ME)
        for i in range(20):
            repo.commit(f"theirs {i}", ts(2020, 7, 1) + i * 3600,
                        writes={"theirs/a.py": f"{i}\n"}, author=OWNER)
        repo.commit("fix: both theirs files", ts(2020, 8, 1),
                    writes={"theirs/a.py": "me\n", "theirs/b.py": "me\n"}, author=ME)
        for i in range(9):
            repo.commit(f"edge {i}", ts(2020, 9, 1) + i * 3600,
                        writes={"edge/e.py": f"{i}\n"}, author=OWNER)
        repo.commit("edge mine", ts(2020, 10, 1), writes={"edge/e.py": "me\n"}, author=ME)
        for i in range(19):
            repo.commit(f"near {i}", ts(2020, 11, 1) + i * 3600,
                        writes={"near/n.py": f"{i}\n"}, author=OWNER)
        for i in range(2):
            repo.commit(f"near mine {i}", ts(2020, 12, 1) + i * 3600,
                        writes={"near/n.py": f"me {i}\n"}, author=ME)
        repo.commit("mine one", ts(2021, 5, 1), writes={"mine/m.py": "1\n"}, author=ME)
        repo.commit("mine two", ts(2021, 6, 1), writes={"mine/m.py": "2\n"}, author=ME)
        # Upper case on purpose: `%aE` is lower-cased, so the identity must be too.
        repo.git("config", "user.email", ME[1].upper())
        repo.git("config", "user.name", ME[0])

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def payload(self, root=None, *args, env=None):
        return self.signals_json("hotspots", "--repo", root or self.root, "--by-dir", "1",
                                 *args, env=env or no_git_identity_env())

    def dirs(self, root=None, env=None):
        return {d["dir"]: d for d in self.payload(root, env=env)["dirs"]}

    def test_the_threshold_is_a_pinned_constant(self):
        self.assertEqual(load_signals_module().UNFAMILIAR_OWN_SHARE, 0.10)

    def test_an_owned_directory_is_familiar(self):
        mine = self.dirs()["mine"]
        self.assertEqual((mine["own_share"], mine["unfamiliar"]), (1.0, False))

    def test_a_foreign_directory_is_unfamiliar_and_a_multi_file_commit_counts_once(self):
        theirs = self.dirs()["theirs"]
        self.assertEqual(theirs["commits"], 21)
        self.assertEqual((theirs["own_share"], theirs["unfamiliar"]),
                         (round(1 / 21, 2), True))

    def test_a_share_of_exactly_the_threshold_is_not_unfamiliar(self):
        edge = self.dirs()["edge"]
        self.assertEqual((edge["own_share"], edge["unfamiliar"]), (0.1, False))

    def test_the_flag_follows_the_rounded_share_the_row_shows(self):
        near = self.dirs()["near"]
        self.assertEqual((near["commits"], near["own_share"], near["unfamiliar"]),
                         (21, 0.1, False))

    def test_a_directory_with_no_in_window_commits_is_unfamiliar(self):
        old = self.dirs()["old"]
        self.assertEqual((old["commits"], old["own_share"], old["unfamiliar"]),
                         (0, 0.0, True))

    def test_own_reason_is_null_when_the_share_is_known(self):
        self.assertIsNone(self.payload()["own_reason"])

    def test_own_reason_is_on_every_hotspots_payload(self):
        payload = self.signals_json("hotspots", "--repo", self.root,
                                    env=no_git_identity_env())
        self.assertIn("own_reason", payload)
        for row in payload["files"]:  # file rows do not change
            self.assertNotIn("own_share", row)
            self.assertNotIn("unfamiliar", row)

    def test_no_identity_gives_nulls_and_says_why(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        bare = FixtureRepo(Path(tmp.name) / "repo")  # no repo-local user.email
        bare.commit("one", ts(2020, 1, 1), writes={"a/x.py": "1\n"}, author=ME)
        payload = self.payload(bare.path)
        self.assertEqual(payload["own_reason"], "no-identity")
        for row in payload["dirs"]:
            self.assertIsNone(row["own_share"])
            self.assertIsNone(row["unfamiliar"])

    def test_no_trajectory_gives_nulls_and_the_trajectory_reason(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        source = FixtureRepo(Path(tmp.name) / "src")
        source.commit("one", ts(2020, 1, 1), writes={"a/x.py": "1\n"}, author=ME)
        source.commit("two", ts(2020, 2, 1), writes={"a/x.py": "2\n"}, author=ME)
        dst = Path(tmp.name) / "shallow"
        result = subprocess.run(
            ["git", "clone", "-q", "--depth", "1", f"file://{source.path}", str(dst)],
            capture_output=True, text=True)
        if result.returncode != 0:
            raise unittest.SkipTest(f"shallow clone failed: {result.stderr}")
        subprocess.run(["git", "-C", str(dst), "config", "user.email", ME[1]], check=True)
        payload = self.payload(dst)
        self.assertEqual(payload["own_reason"], "shallow")
        for row in payload["dirs"]:
            self.assertIsNone(row["own_share"])
            self.assertIsNone(row["unfamiliar"])

    def test_a_mailmap_entry_maps_the_configured_email(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo = FixtureRepo(Path(tmp.name) / "repo")
        repo.commit("mine", ts(2020, 1, 1), writes={"mine/m.py": "1\n"}, author=ME)
        repo.git("config", "user.email", "old-me@example.test")
        # Unmapped, the configured email matches no commit.
        self.assertEqual(self.dirs(repo.path)["mine"]["own_share"], 0.0)
        repo.write(".mailmap", f"{ME[0]} <{ME[1]}> <old-me@example.test>\n")
        self.assertEqual(self.dirs(repo.path)["mine"]["own_share"], 1.0)

    def test_a_name_keyed_mailmap_entry_maps_the_configured_identity(self):
        # `Proper <p> Old Name <old>` matches only with the name, as `%aE` does.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo = FixtureRepo(Path(tmp.name) / "repo")
        repo.commit("mine", ts(2020, 1, 1), writes={"mine/m.py": "1\n"}, author=ME)
        repo.git("config", "user.email", "old-me@example.test")
        repo.git("config", "user.name", "Old Name")
        repo.write(".mailmap", f"{ME[0]} <{ME[1]}> Old Name <old-me@example.test>\n")
        payload = self.payload(repo.path)
        self.assertEqual(payload["dirs"][0]["own_share"], 1.0)
        self.assertNotIn("Old Name", json.dumps(payload))

    def test_a_name_with_angle_brackets_falls_back_to_the_email(self):
        # R3-5: `git check-mailmap "A <b> c <email>"` echoes `A <b>`; the name must not
        # be used when it holds `<` or `>`.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo = FixtureRepo(Path(tmp.name) / "repo")
        repo.commit("mine", ts(2020, 1, 1), writes={"mine/m.py": "1\n"}, author=ME)
        repo.git("config", "user.email", ME[1])
        repo.git("config", "user.name", "A <b> c")
        payload = self.payload(repo.path)
        self.assertEqual(payload["dirs"][0]["own_share"], 1.0)
        self.assertNotIn("<b>", json.dumps(payload))

    def test_the_identity_reaches_no_output_form(self):
        # SC-002: the identity matches commits here, so it is live in the scan.
        needles = ("Me Fixture", "me@example.test", "ME@EXAMPLE.TEST", "Owner Fixture",
                   "owner@example.test", "example.test")
        env = no_git_identity_env()
        for argv in (["hotspots"], ["hotspots", "--by-dir", "1"],
                     ["hotspots", "--by-dir", "1", "--blast"],
                     ["blast", "mine/m.py"], ["suspects", "mine/m.py"]):
            for mode in ([], ["--json"]):
                proc = self.signals(*argv, "--repo", self.root, *mode, env=env)
                for needle in needles:
                    self.assertNotIn(needle, proc.stdout + proc.stderr,
                                     msg=f"{argv} {mode}")


class TestSuspects(SignalsCase):
    """FR-011: fix_rate x min(1, commits/3) x recency x proximity."""

    HEAD = ts(2020, 12, 1)

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls._tmp.name) / "repo"
        repo = cls.repo = FixtureRepo(cls.root)
        sib_last = cls.HEAD - 200 * 86400
        for i in range(4):  # 4 fixes, last one 200 days before HEAD
            repo.commit(f"fix: sib {i}", sib_last - (3 - i) * 86400,
                        writes={"svc/sib.py": f"S = {i}\n"})
        for i in range(5):  # unrelated and hot: must not be a candidate
            repo.commit(f"fix: far {i}", sib_last + i, writes={"far/far.py": f"{i}\n"})
        repo.commit("feat: nbr", cls.HEAD - 3000, writes={
            "other/nbr.py": "from svc import core\n"})
        repo.commit("feat: nbr 2", cls.HEAD - 2000, writes={
            "other/nbr.py": "from svc import core\nN = 2\n"})
        for i in range(3):  # 3 fixes, fresh
            repo.commit(f"fix: core {i}", cls.HEAD - 1000 + i,
                        writes={"svc/core.py": f"C = {i}\n"})
        repo.commit("fix: nbr", cls.HEAD, writes={
            "other/nbr.py": "from svc import core\nN = 3\n"})

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def suspects(self, *args):
        payload = self.signals_json("suspects", "svc/core.py", "--repo", self.root,
                                    *args)
        self.assertIs(payload["available"], True)
        return payload["suspects"]

    def test_order_and_scores(self):
        suspects = self.suspects()
        self.assertEqual([s["path"] for s in suspects],
                         ["svc/core.py", "other/nbr.py", "svc/sib.py"])
        self.assertEqual([s["score"] for s in suspects], [1.0, 0.25, 0.16])
        self.assertEqual([s["proximity"] for s in suspects], [1.0, 0.75, 0.5])
        self.assertEqual(set(suspects[0]), {"path", "score", "proximity", "fix_rate",
                                            "commits", "stale_days", "fan_in"})
        self.assertEqual(suspects[0]["fan_in"], 1)
        self.assertEqual(suspects[2]["stale_days"], 200)

    def test_top(self):
        self.assertEqual([s["path"] for s in self.suspects("--top", "1")],
                         ["svc/core.py"])

    def test_table(self):
        proc = self.signals("suspects", "svc/core.py", "--repo", self.root)
        lines = proc.stdout.splitlines()
        self.assertEqual(lines[0].split(), ["path", "score", "prox", "fix%", "commits",
                                            "stale", "in"])
        self.assertEqual(lines[1].split()[:2], ["svc/core.py", "1.00"])

    def test_suspects_need_trajectory(self):
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp) / "shallow"
            result = subprocess.run(
                ["git", "clone", "-q", "--depth", "1", f"file://{self.root}", str(dst)],
                capture_output=True, text=True)
            if result.returncode != 0:
                raise unittest.SkipTest(f"shallow clone failed: {result.stderr}")
            payload = self.signals_json("suspects", "svc/core.py", "--repo", dst)
            self.assertEqual((payload["available"], payload["reason"]),
                             (False, "shallow"))


# ---------------------------------------------------------------------------
# T012 — skill-prose drift guard
# ---------------------------------------------------------------------------

SKILLS_DIR = TESTS_DIR.parent / "skills"
_PLACEHOLDER_VALUES = {"<repo>": ".", "<base>": "HEAD~1"}


def prose_invocations():
    """(skill, line, argv) for every `scripts/signals.py` invocation in a SKILL.md or in a
    skill's `references/*.md` (ADR 0041 moved some sections there)."""
    import shlex

    found = []
    for skill in sorted([*SKILLS_DIR.glob("*/SKILL.md"), *SKILLS_DIR.glob("*/references/*.md")]):
        for number, line in enumerate(skill.read_text(encoding="utf-8").splitlines(), 1):
            if "scripts/signals.py" not in line:
                continue
            marker = 'signals.py"'
            if marker not in line:
                continue
            tail = line.split(marker, 1)[1].split("`", 1)[0]
            argv = [_PLACEHOLDER_VALUES.get(tok, "x") if re.fullmatch(r"<[^>]+>", tok)
                    else tok for tok in shlex.split(tail)]
            found.append((f"{skill.relative_to(SKILLS_DIR).as_posix()}:{number}", argv))
    return found


class TestProseDrift(unittest.TestCase):
    """FR-014 / SC-002: every invocation the skills quote parses with build_parser()."""

    @classmethod
    def setUpClass(cls):
        cls.mod = load_signals_module()

    def parses(self, argv):
        import contextlib
        import io

        with contextlib.redirect_stderr(io.StringIO()):
            try:
                self.mod.build_parser().parse_args(argv)
            except SystemExit:
                return False
        return True

    def test_the_guard_rejects_a_broken_flag(self):
        self.assertFalse(self.parses(["hotspots", "--by-dirr", "2", "--json"]))
        self.assertFalse(self.parses(["suspects", "--json"]))
        self.assertFalse(self.parses(["hotspots", "--by", "2"]))  # no abbreviations
        self.assertTrue(self.parses(["hotspots", "--repo", ".", "x", "--by-dir", "2",
                                     "--blast", "--json"]))

    def test_every_skill_invocation_parses(self):
        invocations = prose_invocations()
        # The count the skills quote today: a dropped invocation fails here, not silently.
        self.assertGreaterEqual(len(invocations), 21, invocations)
        for where, argv in invocations:
            with self.subTest(where=where, argv=argv):
                self.assertTrue(self.parses(argv), f"{where}: {argv}")

    def test_graph_invocations_put_shipgate_flags_before_the_action(self):
        # Everything after ACTION goes to codegraph, so a shipgate flag there is lost.
        graph = [(w, a) for w, a in prose_invocations() if a[:1] == ["graph"]]
        self.assertGreaterEqual(len(graph), 12, graph)
        for where, argv in graph:
            with self.subTest(where=where, argv=argv):
                parsed = self.mod.build_parser().parse_args(argv)
                self.assertIn(parsed.action, self.mod.GRAPH_ACTIONS, where)
                self.assertFalse({"--repo", "--graph", "--json"} & set(parsed.args), where)


# ---------------------------------------------------------------------------
# T014 / T015 — privacy, reproducibility, no-write
# ---------------------------------------------------------------------------


class TestCrossCutting(StandardRepoCase):
    def all_outputs(self):
        outputs = []
        for argv in (["hotspots"], ["blast", "src/hot.py"], ["suspects", "src/hot.py"]):
            for mode in ([], ["--json"]):
                proc = self.signals(*argv, "--repo", self.root, *mode)
                outputs.append(proc.stdout + proc.stderr)
        return outputs

    def test_privacy_no_author_identity_in_any_output(self):
        for output in self.all_outputs():
            for needle in ("Fixture Author", "fixture@example.test", "example.test",
                           "Alice", "alice"):
                self.assertNotIn(needle, output)

    def test_reproducible_across_runs_and_mtime_changes(self):
        first = self.signals("hotspots", "--repo", self.root, "--json").stdout
        second = self.signals("hotspots", "--repo", self.root, "--json").stdout
        self.assertEqual(first, second)
        later = datetime.now().timestamp() + 1000
        for dirpath, _, filenames in os.walk(self.root):
            if ".git" in Path(dirpath).parts:
                continue
            for name in filenames:
                os.utime(os.path.join(dirpath, name), (later, later))
        third = self.signals("hotspots", "--repo", self.root, "--json").stdout
        self.assertEqual(first, third)



class TestWrites(SignalsCase):
    """FR-017 / SC-003: `--graph off` writes nothing; without codegraph the one
    write is the advisory marker; with codegraph, the index, the exclude line and
    the files under `<git-common-dir>/shipgate/`."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.root = self.tmp / "repo"
        self.repo = build_standard(self.root)

    def snapshot(self):
        state = {}
        for dirpath, dirnames, filenames in os.walk(self.root):
            for name in dirnames + filenames:
                full = os.path.join(dirpath, name)
                state[os.path.relpath(full, self.root)] = os.lstat(full).st_mtime_ns
        return state

    def run_all(self, *extra, env=None):
        for argv in (["hotspots"], ["blast", "src/hot.py"], ["suspects", "src/hot.py"],
                     ["hotspots", "--diff", "HEAD~1"]):
            for mode in ([], ["--json"]):
                self.signals(*argv, "--repo", self.root, *extra, *mode, env=env)

    def changes(self, before, after):
        added = set(after) - set(before)
        changed = {p for p in set(before) & set(after) if before[p] != after[p]}
        self.assertEqual(set(before) - set(after), set())
        return added, changed

    def test_graph_off_writes_nothing(self):
        before = self.snapshot()
        self.assertIn(os.path.join(".claude", "shipgate.md"), before)
        self.run_all("--graph", "off")
        self.assertEqual(self.snapshot(), before)

    def test_absent_writes_only_the_advisory_marker_once(self):
        before = self.snapshot()
        self.run_all()
        after = self.snapshot()
        added, changed = self.changes(before, after)
        state = os.path.join(".git", "shipgate")
        self.assertEqual(added, {state, os.path.join(state, "codegraph-advised")})
        self.assertEqual(changed, {".git"})  # the new directory's parent
        self.run_all()
        self.assertEqual(self.snapshot(), after)

    def test_present_writes_only_the_index_the_exclude_line_and_the_lock(self):
        shim = make_codegraph_shim(self.tmp / "bin", "ok")
        env = dict(hermetic_env(), SHIPGATE_CODEGRAPH_BIN=str(shim))
        exclude = self.root / ".git" / "info" / "exclude"
        exclude_before = exclude.read_text(encoding="utf-8")
        porcelain = self.repo.git("status", "--porcelain", "--untracked-files=all")
        before = self.snapshot()
        self.run_all(env=env)
        added, changed = self.changes(before, self.snapshot())
        state = os.path.join(".git", "shipgate")
        self.assertEqual({p for p in added if not p.startswith(".codegraph")},
                         {state, os.path.join(state, "codegraph.lock")})
        self.assertIn(os.path.join(".codegraph", "codegraph.db"), added)
        self.assertEqual(changed, {".git", os.path.join(".git", "info", "exclude")})
        self.assertEqual(exclude.read_text(encoding="utf-8"),
                         exclude_before + "/.codegraph/\n")
        self.assertEqual(self.repo.git("status", "--porcelain",
                                       "--untracked-files=all"), porcelain)


# ---------------------------------------------------------------------------
# Review round 1 — hardening
# ---------------------------------------------------------------------------


def shallow_clone(source: Path, dst: Path, *extra):
    result = subprocess.run(
        ["git", "clone", "-q", "--depth", "1", *extra, f"file://{source}", str(dst)],
        capture_output=True, text=True)
    if result.returncode != 0:
        raise unittest.SkipTest(f"shallow clone failed: {result.stderr}")
    return dst


class TestReviewRound1(SignalsCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def rows(self, repo, *args):
        payload = self.signals_json("hotspots", "--repo", repo, "--top", "100", *args)
        return {f["path"]: f for f in payload["files"]}

    # H1 — never read a symlink, device or FIFO
    def test_symlinks_devices_and_fifos_are_never_read(self):
        if not hasattr(os, "mkfifo") or not os.path.exists("/dev/zero"):
            raise unittest.SkipTest("needs POSIX /dev/zero and mkfifo")
        repo = FixtureRepo(self.tmp / "r")
        os.symlink("/dev/zero", repo.path / "evil.ts")
        repo.git("add", "evil.ts")
        repo.commit("one", ts(2020, 1, 1), writes={
            "pipe.ts": "export {};\n", "ok.ts": "import './pipe';\n"})
        (repo.path / "pipe.ts").unlink()
        os.mkfifo(repo.path / "pipe.ts")
        proc = subprocess.run(
            [sys.executable, str(SIGNALS), "hotspots", "--repo", str(repo.path),
             "--json"], capture_output=True, text=True, timeout=10)
        self.assertEqual((proc.returncode, proc.stderr), (OK, ""))
        rows = {f["path"]: f for f in json.loads(proc.stdout)["files"]}
        for path in ("evil.ts", "pipe.ts"):
            self.assertEqual(rows[path]["structure"], "unknown", msg=path)
            self.assertIsNone(rows[path]["unresolved"], msg=path)
        self.assertEqual(rows["ok.ts"]["structure"], "ok")

    def test_read_text_caps_the_bytes_read(self):
        mod = load_signals_module()
        (self.tmp / "big.ts").write_bytes(b"x" * (mod.MAX_SCAN_BYTES + 1))
        (self.tmp / "small.ts").write_bytes(b"ok \xff\n")
        self.assertIsNone(mod._read_text(self.tmp, "big.ts"))
        self.assertEqual(mod._read_text(self.tmp, "small.ts"), "ok �\n")

    # H2 — exact tsconfig aliases and the catch-all
    def test_an_exact_alias_does_not_match_by_prefix(self):
        repo = FixtureRepo(self.tmp / "r")
        repo.commit("one", ts(2020, 1, 1), writes={
            "tsconfig.json": '{"compilerOptions": {"paths": '
                             '{"config": ["src/config/index.ts"]}}}',
            "src/config/index.ts": "export {};\n",
            "a.ts": "import x from 'config-lib';\n",
            "b.ts": "import c from 'config';\n"})
        rows = self.rows(repo.path)
        self.assertEqual((rows["a.ts"]["fan_out"], rows["a.ts"]["structure"]), (0, "ok"))
        self.assertEqual((rows["b.ts"]["fan_out"], rows["b.ts"]["structure"]), (1, "ok"))

    def test_an_unresolved_catch_all_alias_is_external(self):
        repo = FixtureRepo(self.tmp / "r")
        repo.commit("one", ts(2020, 1, 1), writes={
            "tsconfig.json": '{"compilerOptions": {"paths": {"*": ["types/*"]}}}',
            "types/shared.ts": "export {};\n",
            "a.ts": "import React from 'react';\nimport s from 'shared';\n"})
        a = self.rows(repo.path)["a.ts"]
        self.assertEqual((a["structure"], a["unresolved"], a["fan_out"]), ("ok", 0, 1))

    # H3 — --diff on a shallow clone
    def diverged_source(self):
        source = FixtureRepo(self.tmp / "src")
        source.commit("one", ts(2020, 1, 1), writes={"a.py": "A = 1\n", "b.py": "B\n"})
        source.git("checkout", "-q", "-b", "other")
        source.commit("other", ts(2020, 2, 1), writes={"b.py": "B = 2\n"})
        source.git("checkout", "-q", "main")
        source.commit("two", ts(2020, 3, 1), writes={"a.py": "A = 2\n"})
        return source

    def test_diff_on_a_shallow_clone_falls_back_to_two_dot(self):
        source = self.diverged_source()
        dst = shallow_clone(source.path, self.tmp / "shallow", "--no-single-branch")
        proc = self.signals("hotspots", "--repo", dst, "--diff", "origin/other",
                            "--json")
        self.assertEqual(proc.stderr, "")
        paths = {f["path"] for f in json.loads(proc.stdout)["files"]}
        self.assertEqual(paths, {"a.py", "b.py"})
        self.signals("hotspots", "--repo", dst, "--diff", "no-such-rev", rc=USAGE)
        self.signals("hotspots", "--repo", dst, "--diff", "--output=x", rc=USAGE)
        self.assertFalse((dst / "x").exists())

    # H4 — --top does not truncate a --diff
    def test_diff_shows_every_changed_file_unless_top_is_given(self):
        repo = FixtureRepo(self.tmp / "r")
        repo.commit("one", ts(2020, 1, 1), writes={"base.txt": "b\n"})
        repo.commit("many", ts(2020, 2, 1),
                    writes={f"f{i:02d}.txt": f"{i}\n" for i in range(25)})
        self.assertEqual(len(self.signals_json(
            "hotspots", "--repo", repo.path, "--diff", "HEAD~1")["files"]), 25)
        self.assertEqual(len(self.signals_json(
            "hotspots", "--repo", repo.path, "--diff", "HEAD~1", "--top", "5")["files"]),
            5)
        self.assertEqual(len(self.signals_json(
            "hotspots", "--repo", repo.path)["files"]), 20)

    # H6 — a leading `./` is a prefix, not a character set
    def test_exclude_strips_only_a_leading_dot_slash(self):
        mod = load_signals_module()
        self.assertTrue(mod.is_excluded(".github/x.py", [".github/"]))
        self.assertTrue(mod.is_excluded("a/.github/x.py", [".github/"]))
        self.assertFalse(mod.is_excluded("github/x.py", [".github/"]))
        self.assertFalse(mod.is_excluded("src/github/x.py", [".github/"]))
        self.assertFalse(mod.is_excluded("cfg/env", [".env"]))
        self.assertTrue(mod.is_excluded("cfg/.env", [".env"]))
        self.assertTrue(mod.is_excluded("src/gen/x.py", ["./gen/"]))

    # H7 — out-of-range windows
    def test_an_out_of_range_window_flag_is_a_usage_error(self):
        repo = FixtureRepo(self.tmp / "r")
        repo.commit("one", ts(2020, 1, 1), writes={"a.py": "1\n"})
        for value in ("1201", "99999999"):
            proc = self.signals("hotspots", "--repo", repo.path, "--window", value,
                                rc=USAGE)
            self.assertNotIn("Traceback", proc.stderr)
        self.signals_json("hotspots", "--repo", repo.path, "--window", "1200")

    def test_an_out_of_range_window_in_the_file_falls_back_to_the_default(self):
        mod = load_signals_module()
        self.assertEqual(mod.parse_code_signals("## Code signals\n- Window: `99999999`\n"),
                         {})
        self.assertEqual(mod.parse_code_signals("## Code signals\n- Window: `1200`\n"),
                         {"window_months": 1200})

    # H8 — config.source comes from load_config's source map
    def test_effective_config_takes_the_source_from_load_config(self):
        mod = load_signals_module()
        args = mod.build_parser().parse_args(["hotspots"])
        cfg = mod.effective_config({"window_months": 3}, {"window_months": "shipgate.md"},
                                   args)
        self.assertEqual(cfg.source["window_months"], "shipgate.md")
        self.assertEqual(cfg.source["fix_pattern"], "default")

    # H9 — CR in a subject or a path
    def test_carriage_returns_do_not_split_log_or_path_streams(self):
        repo = FixtureRepo(self.tmp / "r")
        repo.commit("one", ts(2020, 1, 1), writes={"a.py": "A = 1\n"})
        repo.write("a.py", "A = 2\n")
        repo.git("add", "a.py")
        message = self.tmp / "msg"
        message.write_bytes(b"chore: tidy\rfix the crash\n")
        repo.git("commit", "-q", "--cleanup=verbatim", "-F", str(message),
                 when=ts(2020, 2, 1))
        cr_name = "cr\rname.py"
        try:
            (repo.path / cr_name).write_text("C = 1\n")
        except OSError:
            cr_name = None
        if cr_name is not None:
            repo.git("add", cr_name)
            repo.commit("add cr", ts(2020, 3, 1))
        payload = self.signals_json("hotspots", "--repo", repo.path)
        expected = 3 if cr_name else 2
        self.assertEqual(payload["trajectory"]["commits_scanned"], expected)
        rows = {f["path"]: f for f in payload["files"]}
        self.assertEqual((rows["a.py"]["commits"], rows["a.py"]["fixes"]), (2, 1))
        if cr_name is not None:
            self.assertEqual(rows[cr_name]["commits"], 1)

    # H10 — fenced code blocks inside the config section
    def test_a_heading_inside_a_fence_does_not_end_the_section(self):
        mod = load_signals_module()
        text = ("## Code signals\n\n```sh\n# not a heading\n- Window: `99`\n```\n\n"
                "~~~\n## nor this\n~~~\n- Window: `18`\n\n## Next\n- Exclude: `x/`\n")
        self.assertEqual(mod.parse_code_signals(text), {"window_months": 18})

    # H12 — table mode says which half is missing
    def test_table_notes_a_missing_half(self):
        source = FixtureRepo(self.tmp / "src")
        source.commit("one", ts(2020, 1, 1), writes={"a.py": "A = 1\n"})
        source.commit("two", ts(2020, 2, 1), writes={"a.py": "A = 2\n"})
        dst = shallow_clone(source.path, self.tmp / "shallow")
        # --graph off: a first run in auto mode adds the one-time advisory line.
        lines = self.signals("hotspots", "--repo", dst, "--graph", "off"
                             ).stdout.splitlines()
        self.assertEqual(lines[0], "trajectory unavailable: shallow")
        self.assertEqual(lines[1].split()[0], "path")
        docs = FixtureRepo(self.tmp / "docs")
        docs.commit("one", ts(2020, 1, 1), writes={"a.md": "a\n"})
        lines = self.signals("hotspots", "--repo", docs.path, "--graph", "off"
                             ).stdout.splitlines()
        self.assertEqual(lines[0], "structure unavailable: no-adapter")
        self.assertEqual(lines[1].split()[0], "path")

    # H13 — a plain parent directory is not an umbrella
    def test_a_parent_that_is_not_a_git_tree_is_not_read(self):
        parent = self.tmp / "home"
        repo = FixtureRepo(parent / "repo")
        repo.commit("one", ts(2020, 1, 1), writes={"a.py": "1\n"})
        target = parent / ".claude" / "shipgate.md"
        target.parent.mkdir(parents=True)
        target.write_text("## Code signals\n- Window: `9`\n", encoding="utf-8")
        cfg = self.signals_json("hotspots", "--repo", repo.path)["config"]
        self.assertEqual((cfg["window_months"], cfg["source"]["window_months"]),
                         (12, "default"))

    # R1 — a tsconfig target outside the repo maps to nothing, never the root
    def test_an_alias_target_outside_the_repo_is_external(self):
        repo = FixtureRepo(self.tmp / "r")
        repo.commit("one", ts(2020, 1, 1), writes={
            "tsconfig.json": '{"compilerOptions": {"paths": '
                             '{"@shared/*": ["../shared/*"], "@abs/*": ["/opt/x/*"]}}}',
            "index.ts": "export {};\n",
            "a.ts": "import x from '@shared/x';\nimport y from '@abs/y';\n"})
        rows = self.rows(repo.path)
        a = rows["a.ts"]
        self.assertEqual((a["structure"], a["unresolved"], a["fan_out"]), ("ok", 0, 0))
        self.assertEqual(rows["index.ts"]["fan_in"], 0)

    # R2 / R4 — fences: inline triple backticks, indented fences in the section
    def test_an_inline_triple_backtick_line_is_not_a_fence(self):
        mod = load_signals_module()
        text = "# P\n\n```code``` inline\n\n## Code signals\n- Window: `18`\n"
        self.assertEqual(mod.parse_code_signals(text), {"window_months": 18})

    def test_an_indented_fence_inside_the_section_is_inert(self):
        mod = load_signals_module()
        text = ("## Code signals\n- Exclude: `a/`\n\n    ```md\n    - Window: `3`\n"
                "    ```\n- Fix pattern: `^oops`\n")
        self.assertEqual(mod.parse_code_signals(text),
                         {"exclude": ["a/"], "fix_pattern": "^oops"})

    # R6 — --diff on an unborn HEAD
    def test_diff_on_an_unborn_head_uses_the_status_entries(self):
        repo = FixtureRepo(self.tmp / "r")
        repo.commit("one", ts(2020, 1, 1), writes={"a.py": "A = 1\n", "b.py": "B\n"})
        repo.git("checkout", "-q", "--orphan", "x")
        proc = self.signals("hotspots", "--repo", repo.path, "--diff", "main", "--json")
        self.assertEqual(proc.stderr, "")
        paths = {f["path"] for f in json.loads(proc.stdout)["files"]}
        self.assertEqual(paths, {"a.py", "b.py"})  # staged on the orphan branch

    # H14 — sub-reasons are reported independently
    def test_sub_reasons_on_a_shallow_clone_without_adapter_files(self):
        source = FixtureRepo(self.tmp / "src")
        source.commit("one", ts(2020, 1, 1), writes={"a.txt": "1\n"})
        source.commit("two", ts(2020, 2, 1), writes={"a.txt": "2\n"})
        dst = shallow_clone(source.path, self.tmp / "shallow")
        for argv in (["hotspots"], ["blast", "a.txt"], ["suspects", "a.txt"]):
            payload = self.signals_json(*argv, "--repo", dst)
            self.assertEqual(payload["structure"]["reason"], "no-adapter", msg=argv)
            self.assertEqual(payload["trajectory"]["reason"], "shallow", msg=argv)


# ---------------------------------------------------------------------------
# T016 — performance (SC-001)
# ---------------------------------------------------------------------------

PERF_END = ts(2025, 6, 1)
PERF_SPAN = 730 * 86400  # 24 months of history ending at PERF_END
PERF_AUTHORS = (("Dev A", "dev-a@example.test"), ("Dev B", "dev-b@example.test"),
                ("Dev C", "dev-c@example.test"))
PERF_HUBS = 5


def _fi_data(payload: bytes) -> bytes:
    return b"data %d\n%s\n" % (len(payload), payload)


def _perf_body(path, imports, lines):
    """Final content of a generated TS module: relative imports, then filler."""
    import posixpath

    head = []
    for target in imports:
        rel = posixpath.relpath(target, posixpath.dirname(path))[: -len(".ts")]
        if not rel.startswith("."):
            rel = "./" + rel
        head.append(f"import {{ v0 as m{len(head)} }} from '{rel}';")
    body = [f"export const v{j} = {j} * {len(imports) + 1}; // generated line"
            for j in range(max(1, lines - len(head)))]
    return ("\n".join(head + body) + "\n").encode()


def build_perf_repo(path: Path, commits: int, files: int, lines: int, seed: int = 16):
    """A synthetic TS repository written as one `git fast-import` stream.

    `files` modules in directories of ~20 plus PERF_HUBS hub modules under
    src/core/; `commits` change commits (1-3 files each, ~15% `fix(...)` subjects,
    ~5% carrying an exact rename) after the adding commits, then one commit that
    writes every file's final content (~`lines` lines, 2-4 relative imports to the
    same or a sibling directory, ~30% also importing a hub). Returns
    (hub path, commit count). Deterministic for a given seed.
    """
    repo = FixtureRepo(path)  # SkipTest when git is missing
    rng = random.Random(seed)
    hubs = [f"src/core/hub{k}.ts" for k in range(PERF_HUBS)]
    dirs = max(1, files // 20)
    current = hubs + [f"src/mod{i % dirs:03d}/f{i:05d}.ts" for i in range(files)]
    ident = list(range(len(current)))  # module id -> index into `current`
    chunks = []
    count = 0
    total = commits + (len(current) + 49) // 50 + 1

    def commit(subject, ops):
        nonlocal count
        name, email = PERF_AUTHORS[rng.randrange(len(PERF_AUTHORS))]
        when = PERF_END - PERF_SPAN + (PERF_SPAN * count) // max(1, total - 1)
        chunks.append(b"commit refs/heads/main\n")
        for role in (b"author", b"committer"):
            chunks.append(b"%s %s <%s> %d +0000\n" % (
                role, name.encode(), email.encode(), when))
        chunks.append(_fi_data(subject.encode()))
        chunks.extend(ops)
        chunks.append(b"\n")
        count += 1

    def modify(p, payload):
        return b"M 100644 inline %s\n%s" % (p.encode(), _fi_data(payload))

    for start in range(0, len(current), 50):
        commit(f"feat: add modules {start}", [
            modify(p, b"// new\n") for p in current[start:start + 50]])
    renamed = 0
    for c in range(commits):
        touched = rng.sample(range(len(current)), rng.randint(1, 3))
        ops = [modify(current[m], b"// rev %d\n" % c) for m in touched]
        if rng.random() < 0.05:
            m = rng.randrange(PERF_HUBS, len(current))
            old = current[m]
            new = f"src/mod{rng.randrange(dirs):03d}/r{renamed:05d}.ts"
            renamed += 1
            ops.append(b"R %s %s\n" % (old.encode(), new.encode()))
            current[m] = new
        scope = current[touched[0]].split("/")[1]
        kind = "fix" if rng.random() < 0.15 else rng.choice(("feat", "chore", "perf"))
        commit(f"{kind}({scope}): change {c}", ops)
    by_dir = {}
    for p in current[PERF_HUBS:]:
        by_dir.setdefault(int(p.split("/")[1][3:]), []).append(p)
    final = []
    for m, p in enumerate(current):
        imports = []
        if m >= PERF_HUBS:
            d = int(p.split("/")[1][3:])
            pool = [q for q in by_dir.get(d, []) + by_dir.get((d + 1) % dirs, [])
                    if q != p]
            imports = rng.sample(pool, min(len(pool), rng.randint(2, 4)))
            if rng.random() < 0.3:
                imports.append(hubs[rng.randrange(PERF_HUBS)])
        final.append(modify(p, _perf_body(p, imports, lines)))
    commit("chore: regenerate modules", final)
    stream = tempfile.NamedTemporaryFile(delete=False, dir=path.parent,
                                         suffix=".fi")
    with stream:
        stream.write(b"".join(chunks))
    with open(stream.name, "rb") as handle:
        result = subprocess.run(["git", "-C", str(path), "fast-import", "--quiet"],
                                stdin=handle, capture_output=True)
    os.unlink(stream.name)
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    repo.git("reset", "-q", "--hard", "main")
    return hubs[0], count


class TestPerf(SignalsCase):
    """SC-001: one streamed log pass and one file scan — linear in history and tree.

    The always-on bounds are loose (a CI box never flakes on them) but a quadratic
    regression — a `git log` per file, or re-walking history per rename — blows
    them. The SC-001 bound itself runs with SHIPGATE_PERF=1.
    """

    def timed(self, *args):
        started = time.monotonic()
        payload = self.signals_json(*args)
        return payload, time.monotonic() - started

    def measure(self, commits, files, lines):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name) / "repo"
        hub, total = build_perf_repo(root, commits, files, lines)
        hot, hot_s = self.timed("hotspots", "--repo", root)
        blast, blast_s = self.timed("blast", "--repo", root, hub)
        self.assertEqual(hot["trajectory"]["commits_scanned"], total)
        self.assertGreater(blast["blast"]["size"], 0)
        return hot, hot_s, blast, blast_s

    def test_small_repo_stays_linear(self):
        hot, hot_s, blast, blast_s = self.measure(2000, 300, 20)
        self.assertGreaterEqual(hot["trajectory"]["commits_scanned"], 2000)
        self.assertGreaterEqual(hot["structure"]["files_scanned"], 300)
        self.assertLess(hot_s, 5.0)
        self.assertLess(blast_s, 3.0)

    @unittest.skipUnless(os.environ.get("SHIPGATE_PERF") == "1",
                         "set SHIPGATE_PERF=1 to run the SC-001 bound (~20k commits)")
    def test_large_repo_meets_sc_001(self):
        hot, hot_s, blast, blast_s = self.measure(20000, 3000, 100)
        self.assertGreaterEqual(hot["trajectory"]["commits_scanned"], 20000)
        self.assertGreaterEqual(hot["structure"]["files_scanned"], 3000)
        sys.stderr.write(f"\nSC-001: hotspots {hot_s:.2f}s (trajectory + structure), "
                         f"blast {blast_s:.2f}s (structure)\n")
        self.assertLess(hot_s, 15.0)
        self.assertLess(blast_s, 10.0)


if __name__ == "__main__":
    unittest.main()
