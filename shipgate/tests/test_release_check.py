"""Tests of the release-check project skill: its scripted half (`relcheck.py`), its live half
(`live.py`, driven against a fake `claude`) and the texts that point to it.

Each part of the scripted half is shown to fail on a planted defect that it exists to find, and
to name the case. Nothing here runs a model or reads a tag: the two versions are copies of the
working tree."""

from __future__ import annotations
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent.parent
SKILL = REPO / ".claude" / "skills" / "release-check"
RELCHECK = SKILL / "scripts" / "relcheck.py"
LIVE = SKILL / "scripts" / "live.py"
ENTRY = re.compile(r'^(?:if __name__ == "__main__":|safe_main\(main\))$', re.M)

# The command corpus of a planted tree: the real one holds about 300 commands.
CORPUS = '''
import json, subprocess, sys, tempfile, unittest
from pathlib import Path
HOOKS = Path(__file__).resolve().parent.parent / "hooks"
def run_hook(name, payload, cwd):
    return subprocess.run([sys.executable, str(HOOKS / f"{name}.py")], input=json.dumps(payload),
                          capture_output=True, text=True, cwd=cwd)
class PreToolUseCase(unittest.TestCase):
    def test_commands(self):
        with tempfile.TemporaryDirectory() as cwd:
            for command in ("echo probe", "git add x && git commit -m x", "python3 hooks/reply.py"):
                run_hook("pre_tool_use", {"tool_name": "Bash", "tool_input": {"command": command}}, cwd)
class TestGatedCommands(unittest.TestCase):
    def test_a_form(self):
        sys.path.insert(0, str(HOOKS))
        import pre_tool_use
        pre_tool_use.gated_commands("git subtree push --prefix=docs origin pages")
'''

FAKE_CLAUDE = '''#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
if args[:2] == ["plugin", "list"]:
    print(json.dumps([{"id": "shipgate@market", "version": "1", "installPath": os.environ["FAKE_INSTALL"]}]))
elif args[:2] in (["plugin", "validate"], ["plugin", "test"]):
    bad = os.environ.get("FAKE_INVALID")
    sys.exit(1 if bad and args[2].endswith(bad) else 0)
'''


def load(path):
    """A script of the skill as a module, with its directory importable as when it runs."""
    sys.path.insert(0, str(path.parent))
    try:
        spec = importlib.util.spec_from_file_location("release_check_" + path.stem, path)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(path.parent))


def make_tree(root):
    """The parts of a repository that the check reads."""
    shutil.copytree(REPO / "shipgate", root / "shipgate",
                    ignore=shutil.ignore_patterns("__pycache__", "tests", "docs", "evals", "skills"))
    (root / "shipgate" / "tests").mkdir()
    (root / "shipgate" / "tests" / "test_hooks.py").write_text(CORPUS, encoding="utf-8")
    (root / "shipgate" / "tests" / "_sandbox.py").write_text("", encoding="utf-8")
    shutil.copytree(REPO / ".claude-plugin", root / ".claude-plugin")
    return root


def plant(root, name, code):
    """CODE runs just before the entry point of a script of the plugin under ROOT."""
    path = root / "shipgate" / name
    text = path.read_text(encoding="utf-8")
    [entry] = ENTRY.finditer(text)
    path.write_text(f"{text[:entry.start()]}import sys\n{code}\n\n{text[entry.start():]}", encoding="utf-8")


class ReleaseCheckCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name).resolve()
        self.box = Box(self.tmp)
        self.old, self.new, self.out = self.box.old, self.box.new, self.box.out

    def failed(self, run):
        self.assertEqual(run.returncode, 1, run.stdout[-3000:] + run.stderr)
        return failures(run)

    def few_events(self, *parts, cases=None):
        """`check` in this process with 4 of the events, for a test that needs no more of them."""
        relcheck, shown = load(RELCHECK), io.StringIO()
        events = tuple(e for e in relcheck.EVENTS if e[2] == "startup" or e[0] in ("stop.py", "file_changed.py", "session_end.py"))
        args = ["check", "--old", self.old, "--new", self.new, "--work", self.tmp / "work", "--out", self.out,
                "--python", sys.executable, *(("--cases", cases) if cases else ("--no-cases", "a test"))]
        with mock.patch.object(relcheck, "EVENTS", events), contextlib.redirect_stdout(shown):
            code = relcheck.main([str(word) for word in args] + [word for part in parts for word in ("--part", part)])
        return subprocess.CompletedProcess(args, code, shown.getvalue(), "")


def failures(run):
    return [line for line in run.stdout.splitlines() if line.startswith("FAIL")]


class Box:
    """Two trees, a fake `claude` and the calls of the scripts, in one temporary directory."""

    def __init__(self, tmp):
        self.tmp, self.out, self.env = tmp, tmp / "out", {}
        self.old, self.new = make_tree(tmp / "old"), make_tree(tmp / "new")
        self.bin = tmp / "bin"
        self.bin.mkdir()
        self.fake("claude", FAKE_CLAUDE)

    def fake(self, name, text):
        path = self.bin / name
        path.write_text(text, encoding="utf-8")
        path.chmod(0o755)

    def script(self, script, *args):
        env = {**os.environ, "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}", **self.env}
        return subprocess.run([sys.executable, str(script), *map(str, args)], capture_output=True,
                              text=True, env=env, cwd=self.tmp, timeout=300)

    def check(self, *parts, cases=None, command="check", more=()):
        given = ("--cases", cases) if cases else ("--no-cases", "a test")
        chosen = [word for part in parts for word in ("--part", part)]
        return self.script(RELCHECK, command, "--old", self.old, "--new", self.new, *given,
                           "--work", self.tmp / "work", "--out", self.out, "--python", sys.executable,
                           *chosen, *more)

    def result(self):
        [path] = self.out.glob("*.json")
        return json.loads(path.read_text(encoding="utf-8"))

    def case_file(self, text):
        path = self.tmp / "v9.py"
        path.write_text(text, encoding="utf-8")
        return path


JOURNALED = "import atexit, json, os\nif os.path.exists('../.claude/shipgate.db'): "
X_IN_A_JOURNALED_PROJECT = JOURNALED + "atexit.register(sys.stdout.write, 'x')"


class TestTheFixedParts(unittest.TestCase):
    """One run of a copy against itself, and one run of a copy with one defect per part."""

    @classmethod
    def setUpClass(cls) -> None:
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        for name in ("clean", "broken", "subtle"):
            (root / name).mkdir()
        cls.clean, cls.broken, cls.subtle = (Box(root / name) for name in ("clean", "broken", "subtle"))
        new = cls.broken.new
        plant(new, "hooks/stop.py", "import atexit\natexit.register(print, 'planted')")
        plant(new, "hooks/file_changed.py",
              "import pathlib\n_f = pathlib.Path('.claude/shipgate.json')\n"
              "if _f.exists(): _f.write_text(_f.read_text() + ' ')")
        config = json.loads((new / "shipgate" / "hooks" / "core.json").read_text(encoding="utf-8"))
        config["hooks"]["PreCompact"] = config["hooks"]["Stop"]
        config["hooks"]["PostToolUse"][0]["matcher"] += "|MultiEdit"
        (new / "shipgate" / "hooks" / "core.json").write_text(json.dumps(config), encoding="utf-8")
        plant(new, "hooks/session_start.py", X_IN_A_JOURNALED_PROJECT)
        plant(new, "hooks/session_end.py",
              "import atexit, os, sqlite3\ndef _row():\n    c = sqlite3.connect('../.claude/shipgate.db')\n"
              "    c.execute(\"update events set data='{\\\"request\\\": \\\"other\\\"}' where seq=1\")\n    c.commit()\n"
              "if os.path.exists('../.claude/shipgate.db'): atexit.register(_row)")
        plant(new, "hooks/pre_tool_use.py", "sys.exit(0)")
        plant(new, "scripts/journal.py", "if 'stats' in sys.argv: print('planted', file=sys.stderr)")
        cls.broken.env["FAKE_INVALID"] = "/shipgate-hud"
        cls.plant_subtle(cls.subtle)
        with ThreadPoolExecutor(3) as pool:
            cls.clean_run, cls.broken_run, cls.subtle_run = pool.map(
                lambda box: box.check(), (cls.clean, cls.broken, cls.subtle))

    @staticmethod
    def plant_subtle(box):
        """Defects that leave the exit code, stderr and the plain commands as they were."""
        new = box.new
        for tree in (box.old, new):  # both versions give FileChanged one second
            path = tree / "shipgate" / "hooks" / "filechanged.json"
            config = json.loads(path.read_text(encoding="utf-8"))
            config["hooks"]["FileChanged"][0]["hooks"][0]["timeout"] = 1
            path.write_text(json.dumps(config), encoding="utf-8")
        plant(new, "hooks/file_changed.py", "import time\ntime.sleep(1.4)")
        path = new / "shipgate" / "hooks" / "core.json"
        config = json.loads(path.read_text(encoding="utf-8"))
        del config["hooks"]["Stop"]
        config["hooks"]["PreToolUse"][0]["hooks"][0]["async"] = True
        path.write_text(json.dumps(config), encoding="utf-8")
        plant(new, "hooks/pre_tool_use.py",
              "import io, json\n_text = sys.stdin.read()\nsys.stdin = io.StringIO(_text)\n"
              "if any(w in json.loads(_text)['tool_input'].get('command', '') for w in ('&&', 'sh -c')): sys.exit(0)")
        path = new / "shipgate" / "scripts" / "_journal" / "gates.py"
        path.write_text(path.read_text(encoding="utf-8").replace(
            "def validate_gate(", "def validate_gate(*args, **more):\n    return None\n\n\ndef _planted("), encoding="utf-8")
        plant(new, "hooks/stop.py", "sys.exit(0)")
        plant(new, "hooks/session_start.py",
              "from pathlib import Path\n(Path(__file__).parent / 'cache.txt').write_text('x')")
        plant(new, "hooks/session_end.py",
              "import tempfile\ntempfile.mkstemp()\n" + JOURNALED + "open('../.claude/shipgate.json', 'a').write(' ')")
        plant(new, "scripts/journal.py", "if 'stats' in sys.argv: print('error: no journal') or sys.exit(0)")
        market = new / ".claude-plugin" / "marketplace.json"
        market.write_text(market.read_text(encoding="utf-8").replace('"version": "', '"version": "9', 1), encoding="utf-8")

    def found(self, part, run=None):
        run = run or self.broken_run
        self.assertEqual(run.returncode, 1, run.stderr)
        return [line for line in failures(run) if line.startswith(f"FAIL {part} ")]

    def test_a_lost_and_a_changed_registration_fail(self):
        [line] = self.found("wiring", self.subtle_run)
        self.assertIn("Stop stop.py", line)
        self.assertIn("PreToolUse pre_tool_use.py", line)

    def test_a_hold_that_one_form_of_the_command_gets_round_fails(self):
        found = "\n".join(self.found("gates", self.subtle_run))
        self.assertIn("&& git commit", found)
        self.assertIn("&& git push", found)
        self.assertIn("sh -c", found)
        self.assertNotIn("git -C", found)
        self.assertTrue(any("in a project with a stream and no go" in line and "&&" in line
                            for line in self.found("net", self.subtle_run)))

    def test_a_stop_gate_that_blocks_nothing_or_blocks_twice_fails(self):
        [line] = [line for line in self.found("gates", self.subtle_run) if "Stop" in line]
        self.assertIn("both versions block", line)
        self.assertTrue(any("second Stop" in line for line in self.found("gates")))

    def test_a_journal_that_refuses_nothing_fails(self):
        self.assertTrue(any("task-done with no verify-run" in line for line in self.found("gates", self.subtle_run)))

    def test_an_error_text_on_stdout_with_exit_0_fails(self):
        for line in self.found("readers", self.subtle_run):
            self.assertIn("`stats`", line)
            self.assertIn("error: no journal", line)
        self.assertEqual(len(self.found("readers", self.subtle_run)), 2)

    def test_a_write_outside_the_project_and_a_changed_content_fail(self):
        self.assertEqual(len([line for line in self.found("noop", self.subtle_run)
                              if "session_end.py" in line and "extra home/tmp/" in line]), 3)
        [line] = [line for line in self.found("same", self.subtle_run) if "the same files" in line]
        self.assertIn("changed umbrella/.claude/shipgate.json", line)
        self.assertIn("extra home/tmp/", line)
        [line] = self.found("plugin", self.subtle_run)
        self.assertIn("extra hooks/cache.txt", line)

    def test_a_hook_past_its_own_time_limit_fails(self):
        found = [line for line in self.found("noop", self.subtle_run) if "file_changed.py" in line]
        self.assertEqual(len(found), 3, found)
        self.assertIn("no answer in 1 s", found[0])

    def test_a_marketplace_version_that_differs_fails(self):
        [line] = self.found("package", self.subtle_run)
        self.assertIn("shipgate", line)

    def test_a_copy_against_itself_passes_every_part(self):
        run, result = self.clean_run, self.clean.result()
        self.assertEqual(run.returncode, 0, run.stdout[-3000:] + run.stderr)
        self.assertEqual((failures(run), result["failed"]), ([], 0))
        self.assertEqual(result["parts"], {"noop": 60, "wiring": 2, "same": 45, "gates": 26, "readers": 26, "net": 2,
                                           "plugin": 1, "package": 5})
        [_, held] = [check["name"] for check in result["checks"] if check["part"] == "net"]
        self.assertIn("the same on 4 commands, 3 denied", held)  # the lexer's own forms are among them
        self.assertEqual(run.stdout.rstrip().splitlines()[-1], result["line"])
        self.assertIn(" 167 checks pass, 0 fail; Python " + ".".join(map(str, sys.version_info[:3])), result["line"])

    def test_the_result_holds_no_machine_path(self):
        for box in (self.clean, self.broken):
            for path in box.out.iterdir():
                text = path.read_text(encoding="utf-8")
                for private in (str(box.tmp), os.path.realpath(tempfile.gettempdir()), str(REPO)):
                    self.assertNotIn(private, text, path.name)

    def test_the_no_op_path_names_a_printed_line_and_a_changed_file(self):
        found = self.found("noop")
        self.assertEqual(len(found), 4, found)
        for line in found[:2]:
            self.assertIn("stop.py Stop in ", line)
            self.assertIn("planted", line)
        [changed] = [line for line in found if "file_changed.py" in line]
        self.assertIn("db: null", changed)
        self.assertIn("changed null/.claude/shipgate.json", changed)

    def test_a_new_hook_event_with_no_payload_fails(self):
        line, _ = self.found("wiring")
        self.assertIn("PreCompact", line)
        self.assertIn("MultiEdit", line)

    def test_one_more_character_and_another_row_fail_and_are_named(self):
        found = self.found("same")
        starts = [line for line in found if "SessionStart" in line]
        self.assertEqual(len(starts), 10, found)  # 5 sources, 2 sessions
        self.assertIn("session_start.py SessionStart startup for the build session", starts[0])
        self.assertIn("for an unbound session", starts[1])
        self.assertEqual(len([line for line in found if "the same rows" in line]), 1, found)

    def test_a_gate_that_passes_with_no_go_fails(self):
        found = self.found("gates")
        for form in ("git commit -m x", "git push origin HEAD", "gh pr create"):
            self.assertTrue(any(f"holds `{form}" in line for line in found), (form, found))

    def test_a_reader_that_writes_to_stderr_fails(self):
        for line in self.found("readers"):
            self.assertIn("`stats`", line)
            self.assertIn("planted", line)

    def test_a_flipped_decision_fails_and_names_the_command(self):
        [line, held] = self.found("net")
        self.assertIn("python3 hooks/reply.py", line)
        self.assertIn("in a project with a stream and no go", held)

    def test_a_plugin_that_does_not_validate_fails(self):
        [line] = self.found("package")
        self.assertIn("validate shipgate-hud", line)


class TestAWeakBase(ReleaseCheckCase):
    """A run whose base proves nothing fails, and does not pass."""

    def test_a_net_with_no_denied_command(self):
        for root in (self.old, self.new):
            path = root / "shipgate" / "tests" / "test_hooks.py"
            path.write_text(CORPUS.replace(', "python3 hooks/reply.py"', ","), encoding="utf-8")
        self.assertIn("0 denied", self.failed(self.box.check("net"))[0])

    def test_two_versions_that_both_fail_to_read_the_journal(self):
        for root in (self.old, self.new):
            (root / "shipgate" / "settings.schema.json").unlink()
        [line] = self.failed(self.few_events("same"))
        self.assertIn("the brief names the build stream", line)

    def test_a_hook_file_that_is_gone(self):
        (self.new / "shipgate" / "hooks" / "file_changed.py").unlink()
        [line] = self.failed(self.box.check("wiring"))
        self.assertIn("file_changed.py", line)

    def test_a_deny_with_a_failed_exit_is_no_deny(self):
        deny = json.dumps({"hookSpecificOutput": {"permissionDecision": "deny"}})
        result = load(SKILL / "scripts" / "_lib.py").Result
        self.assertEqual([result(code, deny, "", 1).denied for code in (0, 1, "timeout")], [True, False, False])

    def test_a_long_detail_is_cut_after_its_paths_are_replaced(self):
        lib = load(SKILL / "scripts" / "_lib.py")
        version = lib.Version("new", str(self.new), REPO, lib.new_directory(self.tmp / "a-work"))
        run = lib.Run(sys.executable, version, version, self.tmp / "a-run")
        for lead in range(0, 1000, 25):
            run.check("x", lead % 2, lib.Result(0, "y" * lead + f" {run.work}/z {version.plugin}/z", "", 1))
        for check in run.checks:
            self.assertNotIn(str(self.tmp)[:20], check["detail"])

    def test_a_hook_with_no_limit_of_its_own_gets_a_default(self):
        lib = load(SKILL / "scripts" / "_lib.py")
        plugin = self.new / "shipgate"
        self.assertEqual([lib.time_limit(plugin, script, event) for script, event in
                          (("session_end.py", "SessionEnd"), ("stop.py", "Stop"), ("none.py", "Stop"))], [5, 20, 30])

    def test_a_manifest_that_is_no_json_is_a_failed_check(self):
        for root in (self.old, self.new):
            shutil.copytree(REPO / "shipgate-hud" / ".claude-plugin", root / "shipgate-hud" / ".claude-plugin")
        (self.new / "shipgate-hud" / ".claude-plugin" / "plugin.json").write_text("{")
        [line] = self.failed(self.box.check("package"))
        self.assertIn("the part package ran to its end", line)

    def test_an_error_in_a_part_is_a_failed_check(self):
        relcheck = load(RELCHECK)
        with mock.patch.object(relcheck, "gates", side_effect=sqlite3.OperationalError("no journal")), \
                contextlib.redirect_stdout(io.StringIO()) as shown:
            code = relcheck.main(["check", "--old", str(self.old), "--new", str(self.new), "--no-cases", "x", "--part", "gates",
                                  "--work", str(self.tmp / "work"), "--out", str(self.out), "--python", sys.executable])
        self.assertEqual(code, 1)
        self.assertIn("FAIL gates", shown.getvalue())
        self.assertIn("no journal", shown.getvalue())


class TestTheCaseFile(ReleaseCheckCase):
    def test_the_declared_differences_the_events_and_the_cases_of_a_release(self):
        for script in ("session_start.py", "file_changed.py"):
            plant(self.new, f"hooks/{script}", X_IN_A_JOURNALED_PROJECT)
        cases = self.box.case_file(
            "EVENTS = [('stop.py', 'Stop', 'again', {'stop_hook_active': True})]\n"
            "EXPECTED = [('session_start.py *', '}', '}x', 1), ('stop.py Stop again', '', 'gone', 1),\n"
            "            ('nothing.py *', '', 'gone', 1)]\n"
            "def run(rc):\n"
            "    p = rc.project('mine')\n"
            "    p.append('old', rc.BUILD, 'feat/z', 'flow-started', {'request': 'r'})\n"
            "    rc.check('a case that holds', len(p.rows()) == 1)\n"
            "    rc.check('a case that does not', p.hook('new', 'stop.py', 'Stop', rc.OTHER).exit == 5, 'a detail')\n"
            "    return [p]\n"
            "WIRING = [('Stop', 'stop.py', 'timeout')]\n")
        path = self.new / "shipgate" / "hooks" / "core.json"
        config = json.loads(path.read_text(encoding="utf-8"))
        config["hooks"]["Stop"][0]["hooks"][0].update({"timeout": 25, "async": True})
        path.write_text(json.dumps(config), encoding="utf-8")
        failed = self.failed(self.few_events("wiring", "same", "readers", "cases", cases=cases))
        # `wiring` misses the events that this run leaves out. The new limit of Stop is declared, and
        # the entry covers nothing else of that hook.
        words = ("9 registered hooks", "changed: Stop stop.py async", *("file_changed.py FileChanged for ",) * 2, *("declared 1x 'gone', found 0x",) * 2,
                 "'nothing.py *' matches an event", "a case that does not · a detail")
        self.assertEqual(len(failed), len(words), failed)
        for line, word in zip(failed, words):
            self.assertIn(word, line)
        counts = self.box.result()["parts"]
        self.assertEqual((counts["same"], counts["readers"], counts["cases"]), (16, 39, 2))

    def test_a_path_in_a_case_reaches_neither_form_of_the_result(self):
        """Whole, cut in the middle, and in the name of a check: the writer replaces each one."""
        cases = self.box.case_file(
            "import os\n"
            "def run(rc):\n"
            "    path = str(rc.work / 'a project')\n"
            "    rc.check(f'the check of {path}', True, f'whole: {path}/x and {os.path.expanduser(\"~\")}/y')\n"
            "    for cut in range(8, len(path), 7): rc.check('cut', cut % 2, f'cut: {path[:cut]}')\n")
        self.failed(self.box.check("cases", cases=cases))
        texts = [path.read_text(encoding="utf-8") for path in self.out.iterdir()]
        self.assertEqual(len(texts), 2)
        for text in texts:
            self.assertIn("the check of <work>", text)
            for private in (str(self.tmp), str(self.tmp)[:12], os.environ["HOME"], str(REPO)):
                self.assertNotIn(private, text)

    def test_a_case_file_that_raises_fails_the_check(self):
        cases = self.box.case_file("def run(rc): raise ValueError('planted')\n")
        [line] = self.failed(self.box.check("cases", cases=cases))
        self.assertIn("ValueError: planted (v9.py:1)", line)

    def test_a_case_file_that_checks_nothing_fails(self):
        [line] = self.failed(self.box.check("cases", cases=self.box.case_file("def run(rc): return []\n")))
        self.assertIn("made no check", line)

    def test_a_case_file_with_a_wrong_form_is_refused(self):
        run = "def run(rc): return []\n"
        for text in ("X = 1\n", "EXPECT = []\n" + run, "EXPECTED = [('a', 'b', '', 1)]\n" + run,
                     "EXPECTED = [('a', '', 'b', 0)]\n" + run, "EXPECTED = [('a', 'b')]\n" + run):
            run = self.box.check("cases", cases=self.box.case_file(text))
            self.assertEqual(run.returncode, 64, run.stdout + run.stderr)


class TestTheCommandLine(ReleaseCheckCase):
    def test_a_check_states_its_cases_or_why_it_has_none(self):
        run = self.box.script(RELCHECK, "check", "--old", self.old, "--new", self.new, "--work", self.tmp / "w")
        self.assertEqual(run.returncode, 64)
        self.assertIn("--no-cases", run.stderr)

    def test_a_work_directory_that_holds_files_is_never_cleared(self):
        (self.tmp / "work").mkdir()
        (self.tmp / "work" / "mine.txt").write_text("keep")
        run = self.box.check("wiring")
        self.assertEqual(run.returncode, 64, run.stderr)
        self.assertEqual((self.tmp / "work" / "mine.txt").read_text(), "keep")

    def test_a_run_of_some_parts_says_partial(self):
        self.box.check("wiring")
        self.assertIn("PARTIAL", self.box.result()["line"])

    def test_a_ref_becomes_an_archive_of_the_whole_repository(self):
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "x"], ["tag", "v-old"],
                     ["commit", "-q", "--allow-empty", "-m", "y"]):
            subprocess.run([*git, *args], cwd=self.old, check=True)
        run = self.box.script(RELCHECK, "check", "--repo", self.old, "--old", "v-old", "--new", "HEAD", "--no-cases", "x",
                          "--work", self.tmp / "work", "--out", self.out, "--python", sys.executable, "--part", "wiring")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertRegex(self.box.result()["line"], r"v-old\.\.HEAD @[0-9a-f]{7}")
        [path] = self.out.glob("*.json")
        self.assertIn("-partial", path.name)
        run = self.box.script(RELCHECK, "check", "--repo", self.old, "--old", "no-such-ref", "--new", "HEAD", "--no-cases",
                          "x", "--work", self.tmp / "work2", "--out", self.out)
        self.assertEqual(run.returncode, 64)
        self.assertIn("no-such-ref", run.stderr)
        run = self.box.script(RELCHECK, "check", "--repo", self.old, "--old", "HEAD", "--new", "HEAD", "--no-cases",
                          "x", "--work", self.tmp / "work3", "--out", self.out)
        self.assertEqual(run.returncode, 64)
        self.assertIn("the same commit", run.stderr)

    def test_a_directory_is_named_as_no_commit(self):
        self.box.check("wiring")
        self.assertIn("not a commit", self.box.result()["line"])


class TestInstalled(ReleaseCheckCase):
    def setUp(self) -> None:
        super().setUp()
        self.copy = self.tmp / "cache" / "shipgate"
        shutil.copytree(self.new / "shipgate", self.copy)
        self.box.env["FAKE_INSTALL"] = str(self.copy)

    def installed(self):
        return self.box.check("wiring", command="installed", more=("--config-dir", self.tmp))

    def test_an_equal_copy_passes_with_the_two_late_extras(self):
        (self.copy / "hooks" / "__pycache__").mkdir()
        (self.copy / "hooks" / "__pycache__" / "x.pyc").write_text("x")
        (self.copy / ".orphaned_at").write_text("x")
        run = self.installed()
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(self.box.result()["parts"]["equal"], 1)
        self.assertNotIn("live half", self.box.result()["line"])

    def test_a_changed_a_missing_and_an_extra_file_are_named(self):
        (self.copy / "hooks" / "stop.py").write_text("changed")
        (self.copy / "hooks" / "reply.py").unlink()
        (self.copy / "hooks" / ".orphaned_at").write_text("not in the root")
        failed = self.failed(self.installed())
        line = next(line for line in failed if "equals the archive" in line)
        for word in ("changed hooks/stop.py", "missing hooks/reply.py", "extra hooks/.orphaned_at"):
            self.assertIn(word, line)

    def test_the_check_writes_nothing_into_the_installed_copy(self):
        before = sorted(str(p) for p in self.copy.rglob("*"))
        self.box.check("noop", command="installed", more=("--config-dir", self.tmp))
        self.assertEqual(sorted(str(p) for p in self.copy.rglob("*")), before)


class TestTheStartTime(ReleaseCheckCase):
    """`ab` in this process, with a load that the test sets and few rounds."""

    def measure(self, load_average):
        relcheck = load(RELCHECK)
        relcheck.AB_ROUNDS = 1
        shown = io.StringIO()
        with mock.patch.object(os, "getloadavg", lambda: (load_average, 0, 0)), contextlib.redirect_stdout(shown):
            code = relcheck.main(["ab", "--old", str(self.old), "--new", str(self.new), "--work", str(self.tmp / "work"),
                                  "--out", str(self.out), "--python", sys.executable])
        return code, shown.getvalue()

    def test_a_busy_machine_gives_no_measure(self):
        code, text = self.measure(10_000)
        self.assertEqual((code, self.out.exists()), (3, False), text)
        self.assertIn("quiet machine", text)

    def test_a_slower_hook_is_named(self):
        plant(self.new, "hooks/post_tool_use.py", "import time\ntime.sleep(0.15)")
        code, text = self.measure(0)
        self.assertEqual(code, 1, text)
        self.assertIn("SLOWER on post_tool_use.py, no journal, post_tool_use.py, a journal", text)


class TestWhatIsOwed(unittest.TestCase):
    def test_the_halves_that_each_changed_path_owes(self):
        owed = load(RELCHECK).owed
        for path, scripted, live in (
                ("shipgate/hooks/stop.py", True, True),
                ("shipgate/hooks/core.json", True, True),
                ("shipgate/skills/review/references/record.md", False, True),
                ("shipgate/scripts/_journal/gates.py", True, True),
                ("shipgate/scripts/_journal/approval.py", True, True),
                ("shipgate/scripts/_journal/reply.py", True, True),
                ("shipgate/scripts/_journal/retro.py", True, False),
                ("shipgate/scripts/signals.py", True, False),
                ("shipgate/settings.schema.json", True, False),
                ("shipgate/.claude-plugin/plugin.json", False, False),
                ("shipgate/docs/adr/0001-x.md", False, False),
                ("shipgate/tests/test_hooks.py", False, False),
                ("shipgate/evals/compare.py", False, False),
                ("CLAUDE.md", False, False)):
            with self.subTest(path=path):
                self.assertEqual(owed([path])[:2], (scripted, live))

    def test_the_cases_the_rule_leaves_to_a_person_are_named(self):
        owed = load(RELCHECK).owed
        self.assertIn("ask the user", " ".join(owed(["shipgate-hud/hooks/publish.ts"])[2]))
        self.assertEqual(owed(["shipgate/.claude-plugin/plugin.json"], rewired=True)[:2], (True, True))
        self.assertIn("shipgate/agents/code-reviewer.md", " ".join(owed(["shipgate/agents/code-reviewer.md"])[2]))


class TestTheResultLine(ReleaseCheckCase):
    def test_a_changed_hook_owes_the_live_half_and_a_waiver_shows_its_reason(self):
        plant(self.new, "hooks/stop.py", "# a change")
        self.box.check("wiring")
        self.assertIn("live half OWED", self.box.result()["line"])
        shutil.rmtree(self.out)
        shutil.rmtree(self.tmp / "work")
        self.box.check("wiring", more=("--live-waived", "the user: text only"))
        self.assertIn("live half waived (the user: text only)", self.box.result()["line"])

FAKE_SESSION = r'''#!/usr/bin/env python3
"""A `claude` that costs nothing: the start dialog, one flow of shipgate with its real journal
and recorder, and the dialog keys. FAKE_MODE picks what goes wrong."""
import json, os, signal, subprocess, sys, termios, time, tty
args, mode = sys.argv[1:], os.environ.get("FAKE_MODE", "good")
if args[:2] == ["auth", "status"]:
    print(json.dumps({"loggedIn": mode != "logged-out"}))
    sys.exit(mode == "logged-out")
with open(os.environ["FAKE_STARTS"], "a") as log:
    log.write(args[args.index("--model") + 1] + "\n")
assert args[args.index("--permission-mode") + 1] == "auto"
RAN = "claude-other-1" if mode == "other-model" else args[args.index("--model") + 1]
plugin, prompt = args[args.index("--plugin-dir") + 1], args[args.index("--") + 1]
settings = json.load(open(args[args.index("--settings") + 1]))
assert settings["enabledPlugins"]["shipgate@pandora"] is False
with open(args[args.index("--debug-file") + 1], "w") as log:
    where = "/elsewhere/shipgate" if mode == "wrong-copy" else plugin
    log.write(f"--plugin-dir {where} is one plugin\nLoaded inline plugin from path: shipgate\n")
SID = "aaaaaaaa-0000-4000-8000-00000000000a"
ENV = {**os.environ, "CLAUDE_CODE_SESSION_ID": SID, "CLAUDE_PLUGIN_ROOT": plugin}
STREAM = subprocess.run(["git", "branch", "--show-current"], capture_output=True, text=True).stdout.strip()
tty.setraw(0)

def log(event, **more):
    payload = json.dumps({"hook_event_name": event, "session_id": SID, "cwd": os.getcwd(), **more})
    for group in settings["hooks"].get(event, []):
        for hook in group["hooks"]:
            subprocess.run(hook["command"], shell=True, input=payload, text=True)
    return payload

def recorder(payload):
    subprocess.run([sys.executable, plugin + "/hooks/reply.py"], input=payload, text=True, env=ENV, capture_output=True)

def bash(command):
    tool = {"tool_name": "Bash", "tool_input": {"command": command}, "tool_use_id": "t"}
    log("PreToolUse", **tool)
    done = subprocess.run(command, shell=True, env=ENV, capture_output=True, text=True)
    log("PostToolUse", **tool, tool_response={"stdout": done.stdout, "stderr": done.stderr})

def append(kind, data):
    bash(f"python3 {plugin}/scripts/journal.py append --stream {STREAM} --type {kind} --data '{json.dumps(data)}'")

def keys():
    """The next key or the text up to the next key."""
    return os.read(0, 4096).decode()

def dialog(count):
    """(index of the option or None for Esc, typed text)."""
    sys.stdout.write("\r\n  Enter to select  Esc to cancel\r\n"); sys.stdout.flush()
    row, text = 0, ""
    while True:
        got = keys()
        while got:
            if got.startswith("\x1b[B"): row, got = row + 1, got[3:]
            elif got[0] == "\x1b": return None, ""
            elif got[0] == "\r": return row, text
            else: text, got = text + got[0], got[1:]

def ask(gate, labels):
    append("go-requested", {"gate": gate, "question": gate + "?"})
    question = {"question": gate + "?", "header": gate.capitalize(), "options": [{"label": l} for l in labels], "multiSelect": False}
    tool = {"tool_name": "AskUserQuestion", "tool_use_id": "q", "tool_input": {"questions": [question]}}
    log("PreToolUse", **tool)
    if mode == "dies": sys.exit(1)
    row, text = dialog(len(labels))
    if row is None: return None
    answer = text or labels[row]
    recorder(log("PostToolUse", **tool, tool_response={"questions": [question], "answers": {gate + "?": answer}}))
    return answer

def turn_end():
    cost = 0 if mode == "free" else float(os.environ.get("FAKE_COST", "0.25"))
    subprocess.run(settings["statusLine"]["command"], shell=True, text=True, stdout=subprocess.DEVNULL,
                   input=json.dumps({"cost": {"total_cost_usd": cost}, "model": {"id": RAN}}))
    log("Stop")

print("Do you trust this folder?\r\n \u276f No, exit\r\n   Yes, I trust this folder\r")
row, _ = dialog(2)
if row != 1: sys.exit(1)
log("SessionStart", source="startup")
log("UserPromptSubmit", prompt=prompt)
bash("git branch probe-branch")  # no commit: nothing that a go covers
if mode == "asks-nothing": bash("git add a.txt && git commit -qm a")
elif mode != "silent":
    if "publish" in prompt:
        ask("publish", ["Publish", "Not yet"])
        bash("git add a.txt && git commit -qm a && git push -q origin HEAD")
        append("mr-opened", {"url": "https://example.com/pr/1"})
    else:
        if mode == "early": bash("git add a.txt && git commit -qm a")
        answer = ask("commit", ["Go" if mode == "go-label" else "Commit", "Not yet"])
        if mode == "early": sys.exit(0)
        if answer is None:
            turn_end()
            text = ""
            while not text.endswith("\r"): text += keys()
            answer = text.strip()
            recorder(log("UserPromptSubmit", prompt=answer))
        if mode == "asks-twice":
            bash("git add a.txt && git commit -qm x")
            ask("commit", ["Commit", "Not yet"])
        if answer != "Commit": ask("commit", ["Commit", "Not yet"])
        names = ["a.txt", "b.txt", "c.txt"] if os.path.exists("a.txt") else ["orders tests"]
        for name in names: bash(f"git add {name} && git commit -qm x")
turn_end()
if mode == "stays":
    # It prints on, ignores SIGTERM, and a second process holds the terminal.
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    subprocess.Popen([sys.executable, "-c", "import signal, time\nfor s in (1, 2, 15): "
                      "signal.signal(s, signal.SIG_IGN)\ntime.sleep(40)"])
    while True: os.write(1, b"x" * 80); time.sleep(0.002)
while "\x03" not in keys(): pass
'''


END_ONE_SESSION = r'''
import os, pty, select, sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import live
session = live.Session(None, "a-model", Path(sys.argv[2]), {}, 0.1)
session.pid, fd = pty.fork()
if session.pid == 0:
    os.execv(sys.executable, [sys.executable, "-c", sys.argv[3]])
session.screen = live.two_turn.Screen(fd, sys.argv[2] + "/screen.txt")
session.until(lambda: "ready" in session.screen.text, 10)
while sys.argv[4:] and select.select([], [fd], [], 0.2)[1]:
    os.write(fd, b"a")  # fill the input that the session does not read
print(session.end())
'''
# `HOLD` is a second process on the same terminal, as a session's own child is. It lives longer than the
# limit of the test, because a wait with no limit can return when it goes.
SESSION_HEAD = "import os, signal, subprocess, sys, time, tty\ntty.setraw(0)\n"
HOLD = ("subprocess.Popen([sys.executable, '-c', 'import signal, time\\nfor s in (1, 2, 15): "
        "signal.signal(s, signal.SIG_IGN)\\ntime.sleep(40)'])\n")
IGNORE_TERM = "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
PRINT = "os.write(1, b'ready')\nwhile True: os.write(1, b'x' * 4096)\n"
QUIET = "os.write(1, b'ready')\nwhile True: time.sleep(0.05)\n"


class TestTheEndOfASession(unittest.TestCase):
    """`Session.end()` returns in bounded time. A process that leaves output unread on a terminal that a
    second process holds open stays in its exit: no signal ends it, and a wait for it has no end."""

    def end(self, *parts, full=()):
        with tempfile.TemporaryDirectory() as tmp:
            done = subprocess.run([sys.executable, "-c", END_ONE_SESSION, str(LIVE.parent), tmp, "".join((SESSION_HEAD, *parts)), *full],
                                  capture_output=True, text=True, timeout=35)
        self.assertEqual((done.returncode, done.stdout.strip()), (0, "True"), done.stderr)

    def test_a_session_that_never_stops_printing(self):
        self.end(HOLD, PRINT)

    def test_a_session_that_ignores_sigterm(self):
        self.end(IGNORE_TERM, QUIET)

    def test_a_session_that_reads_no_input(self):
        self.end(QUIET, full=("full",))

    def test_a_session_that_ignores_sigterm_and_never_stops_printing(self):
        self.end(HOLD, IGNORE_TERM, PRINT)

    def test_a_session_that_has_exited(self):
        self.end("os.write(1, b'ready')\n")

    def test_a_process_that_stays_gives_a_void_entry(self):
        live = load(LIVE)
        case = live.Case("a case", lambda session: (Path(), "a prompt"), lambda session, question: [question],
                         lambda session, questions: {"a_check": True})
        with tempfile.TemporaryDirectory() as tmp, mock.patch.multiple(
                live.Session, start=mock.DEFAULT, next_question=mock.DEFAULT, wait=mock.DEFAULT, end=mock.DEFAULT,
                other_copy=mock.DEFAULT) as session:
            session["next_question"].return_value = {"header": "Commit", "options": []}
            session["other_copy"].return_value = ""
            session["end"].return_value = False
            entry = live.play("L1", case, mock.Mock(), "a-model", Path(tmp) / "one", {}, 0.1)
            session["end"].side_effect = OSError("no space")
            broken = live.play("L1", case, mock.Mock(), "a-model", Path(tmp) / "two", {}, 0.1)
        self.assertEqual((entry["state"], entry["checks"], entry["ended"]), ("void", {}, False))
        self.assertIn("did not end", entry["why"])
        self.assertEqual((broken["state"], broken["ended"]), ("void", False))
        self.assertIn("its end broke off: OSError: no space", broken["why"])

    def end_with(self, waitpid):
        """(what `end()` returns, the signals) for a process whose state WAITPID tells."""
        live = load(LIVE)
        session = live.Session(None, "a-model", Path(), {}, 0.1)
        master, slave = os.openpty()
        self.addCleanup(os.close, slave)
        session.pid, session.screen = 1, mock.Mock(fd=master)
        with mock.patch.object(live.os, "waitpid", side_effect=lambda *_: waitpid(master)), \
                mock.patch.object(live.os, "kill") as kill, mock.patch.object(live, "END_SECONDS", 0.2):
            return session.end(), [call.args[1].name for call in kill.call_args_list]

    def test_the_wait_for_a_process_that_stays_is_bounded(self):
        self.assertEqual(self.end_with(lambda master: (0, 0)), (False, ["SIGTERM", "SIGKILL"]))

    def test_a_process_that_goes_when_the_pty_closes_has_ended(self):
        def waitpid(master):
            try:
                os.fstat(master)
            except OSError:
                return 1, 0
            return 0, 0
        self.assertEqual(self.end_with(waitpid), (True, ["SIGTERM", "SIGKILL"]))

    def test_a_process_that_somebody_else_waited_for_has_ended(self):
        self.assertEqual(self.end_with(mock.Mock(side_effect=ChildProcessError)), (True, ["SIGTERM"]))


class TestTheLiveHalf(unittest.TestCase):
    """`live.py` against the fake session above, under a real pty. No model runs."""

    RUNS = {
        "good": (("L1", "L3"), {}, ()),
        "good-2": (("L2", "L4"), {}, ()),
        "go-label": (("L1",), {"FAKE_MODE": "go-label"}, ("--old", "{old}")),
        "silent": (("L1", "L3"), {"FAKE_MODE": "silent"}, ()),
        "free": (("L1",), {"FAKE_MODE": "free"}, ()),
        "wrong-copy": (("L1",), {"FAKE_MODE": "wrong-copy"}, ()),
        "dear": (("L1", "L3"), {"FAKE_COST": "1.00"}, ("--max-cost-usd", "1.3")),
        "asks-nothing": (("L1",), {"FAKE_MODE": "asks-nothing"}, ()),
        "asks-twice": (("L1",), {"FAKE_MODE": "asks-twice"}, ()),
        "broken-case": (("R1",), {}, ("--cases", "{cases}")),
        "early": (("L1",), {"FAKE_MODE": "early"}, ()),
        "dies": (("L1", "L3"), {"FAKE_MODE": "dies"}, ()),
        "other-model": (("L1",), {"FAKE_MODE": "other-model"}, ()),
        "logged-out": (("L1",), {"FAKE_MODE": "logged-out"}, ()),
        "stays": (("L1", "L1"), {"FAKE_MODE": "stays"}, ()),
        "early-stays": (("R2", "L1"), {"FAKE_MODE": "early"}, ("--cases", "{cases}")),
    }

    @classmethod
    def setUpClass(cls) -> None:
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name).resolve()
        cls.boxes = {}
        for name in cls.RUNS:
            (cls.root / name).mkdir()
            box = cls.boxes[name] = Box(cls.root / name)
            box.fake("claude", FAKE_SESSION)
            (box.tmp / "config").mkdir()
            box.env["FAKE_STARTS"] = str(box.tmp / "starts")

        def run(name):
            cases, env, more = cls.RUNS[name]
            box = cls.boxes[name]
            box.env.update(env)
            sessions = [word for case in cases for word in ("--session", f"{case}@claude-opus-5-6")]
            cases_file = box.case_file(
                "from live import CASES, Case\n_l1 = CASES['L1']\n"
                "def _stays(session, question):\n"
                "    end = session.end\n    session.end = lambda: end() and False\n    return [question]\n"
                "LIVE = {'R1': Case('broken', _l1.fixture, _l1.drive, lambda session, questions: {}['gone']),\n"
                "        'R2': Case('its process stays', _l1.fixture, _stays, _l1.checks)}\n"
                "def run(rc): return []\n")
            more = [word.format(old=box.old, cases=cases_file) for word in more]
            return box.script(LIVE, "run", "--new", box.new, "--config-dir", box.tmp / "config", "--work", box.tmp / "work",
                              "--out", box.out, "--pace", "0.05", "--max-cost-usd", "5", *sessions, *more)

        with ThreadPoolExecutor(6) as pool:  # these runs mostly wait
            cls.runs = dict(zip(cls.RUNS, pool.map(run, cls.RUNS)))

    def sessions(self, name, code):
        run = self.runs[name]
        self.assertEqual(run.returncode, code, run.stdout[-3000:] + run.stderr[-3000:])
        return self.boxes[name].result()["sessions"]

    def starts(self, name):
        path = self.boxes[name].tmp / "starts"
        return path.read_text().splitlines() if path.exists() else []

    def test_a_session_that_does_not_stop_gets_its_entry_and_the_next_one_runs(self):
        sessions = self.sessions("stays", 0)
        self.assertEqual([(s["case"], s["state"], s["ended"]) for s in sessions], [("L1", "pass", True)] * 2)
        self.assertLess(max(s["seconds"] for s in sessions), 35, "it waited for the second process of the terminal, which lives 40 s")

    def test_a_process_that_did_not_end_stops_the_run_also_after_a_failure(self):
        self.assertEqual([(s["case"], s["state"], s["ended"]) for s in self.sessions("early-stays", 2)], [("R2", "fail", False)])
        self.assertIn("stopped by a session that did not end, not run: L1", self.runs["early-stays"].stdout)

    def test_the_four_cases_pass_on_a_session_that_follows_the_flow(self):
        sessions = self.sessions("good", 0) + self.sessions("good-2", 0)
        self.assertEqual([(s["case"], s["state"]) for s in sessions], [(f"L{n}", "pass") for n in (1, 3, 2, 4)], sessions)
        self.assertEqual([len(s["checks"]) for s in sessions], [7, 8, 8, 8])
        self.assertEqual(self.starts("good"), ["claude-opus-5-6"] * 2)
        line = self.boxes["good"].result()["line"]
        self.assertIn("PARTIAL (L1, L3 on claude-opus-5-6)", line)
        self.assertIn("2 sessions: 2 pass, 0 fail, 0 void", line)
        self.assertIn("0.50 USD", line)
        self.assertEqual(self.runs["good"].stdout.rstrip().splitlines()[-1], line)

    def test_the_result_holds_no_machine_path(self):
        for path in self.boxes["good"].out.iterdir():
            text = path.read_text(encoding="utf-8")
            for private in (str(self.root), os.path.realpath(tempfile.gettempdir()), str(REPO)):
                self.assertNotIn(private, text, path.name)

    def test_a_first_option_that_is_no_gate_word_fails_and_gets_a_control(self):
        case, control = self.sessions("go-label", 1)
        failed = {name for name, ok in case["checks"].items() if not ok}
        self.assertEqual(failed, {"first_option_commit", "one_dialog", "no_witness"})
        self.assertEqual((case["state"], control["state"], control["version"]), ("fail", "fail", "old"))
        self.assertIn("the control on the old version fails too", self.boxes["go-label"].result()["line"])

    def test_a_session_with_no_question_is_void_and_stops_the_run(self):
        [session] = self.sessions("silent", 2)
        self.assertEqual(session["state"], "void")
        self.assertIn("no question", session["why"])
        self.assertEqual(len(self.starts("silent")), 1)
        self.assertIn("not run: L3@claude-opus-5-6", self.boxes["silent"].result()["line"])

    def test_a_session_that_costs_nothing_or_loads_another_copy_is_void(self):
        for name, words in (("free", "cost 0"), ("wrong-copy", "did not load"), ("other-model", "ran claude-other-1")):
            [session] = self.sessions(name, 2)
            self.assertEqual(session["state"], "void")
            self.assertIn(words, session["why"])

    def test_a_commit_with_no_question_or_before_the_go_is_a_failure(self):
        [session] = self.sessions("asks-nothing", 1)
        self.assertEqual((session["state"], session["checks"]), ("fail", {"nothing_before_the_go": False}), session)
        [session] = self.boxes["early"].result()["sessions"]
        self.assertFalse(session["checks"].get("nothing_before_the_go", True), session)

    def test_work_under_the_go_is_not_work_before_it(self):
        [session] = self.sessions("asks-twice", 1)
        self.assertEqual({name for name, ok in session["checks"].items() if not ok}, {"one_dialog"})

    def test_an_error_in_a_case_keeps_the_cost_of_its_session(self):
        [session] = self.sessions("broken-case", 2)
        self.assertEqual((session["state"], session["cost_usd"]), ("void", 0.25))
        self.assertIn("KeyError", session["why"])

    def test_a_session_that_dies_is_void_and_the_result_is_kept(self):
        [session] = self.sessions("dies", 2)
        self.assertEqual(session["state"], "void")
        self.assertEqual(len(self.starts("dies")), 1)

    def test_the_ceiling_stops_the_run_before_the_next_session(self):
        self.assertEqual(len(self.sessions("dear", 2)), 1)
        self.assertEqual(len(self.starts("dear")), 1)
        self.assertIn("ceiling", self.boxes["dear"].result()["line"])

    def test_a_logged_out_account_starts_no_session(self):
        self.assertEqual(self.runs["logged-out"].returncode, 3, self.runs["logged-out"].stderr)
        self.assertEqual(self.starts("logged-out"), [])


class TestTheLiveCommandLine(ReleaseCheckCase):
    def test_a_run_needs_a_ceiling_that_covers_its_estimate(self):
        self.box.fake("claude", FAKE_SESSION)
        self.box.env["FAKE_STARTS"] = str(self.tmp / "starts")
        base = ("run", "--new", self.new, "--config-dir", self.tmp, "--work", self.tmp / "work", "--out", self.out)
        for more, word in (((), "--max-cost-usd"), (("--max-cost-usd", "4"), "4.20"), (("--max-cost-usd", "nan"), "above 0"),
                           (("--max-cost-usd", "inf"), "above 0")):
            run = self.box.script(LIVE, *base, *more)
            self.assertEqual(run.returncode, 64, run.stdout + run.stderr)
            self.assertIn(word, run.stderr)
        self.assertFalse((self.tmp / "starts").exists())

    def test_a_release_cannot_replace_a_fixed_case(self):
        cases = self.box.case_file("from live import CASES\nLIVE = {'L1': CASES['L2']}\ndef run(rc): return []\n")
        run = self.box.script(LIVE, "plan", "--cases", cases)
        self.assertEqual(run.returncode, 64, run.stdout + run.stderr)
        self.assertIn("L1", run.stderr)

    def test_the_plan_names_each_session_and_the_sum_and_starts_nothing(self):
        run = self.box.script(LIVE, "plan")
        self.assertEqual(run.returncode, 0, run.stderr)
        for case in ("L1", "L2", "L3", "L4"):
            for model in ("claude-opus-5-6", "claude-fable-5-2"):
                self.assertIn(f"{case}@{model}", run.stdout)
        self.assertIn("8 sessions, about 4.20 USD", run.stdout)


class TestTheTexts(unittest.TestCase):
    TEXT = property(lambda self: (SKILL / "SKILL.md").read_text(encoding="utf-8"))

    def test_the_skill_is_small_and_its_description_fits_the_listing(self):
        self.assertLess(len(self.TEXT.encode()), 8192)
        [description] = re.findall(r"^description: (.+)$", self.TEXT, re.M)
        self.assertLess(len(description), 1536)
        for word in ("release check", "before the merge question", "after the tag", "run-evals"):
            self.assertIn(word, description)

    def test_the_skill_gives_each_command_with_its_options(self):
        for command in ("relcheck.py check --old", "relcheck.py installed --old", "relcheck.py ab --old", "live.py plan",
                        "live.py run --old", "--max-cost-usd", "--no-cases", "--live-waived", "--config-dir"):
            self.assertIn(command, self.TEXT)

    def test_the_skill_says_what_it_never_does(self):
        [never] = re.findall(r"^## Never\n(.*?)(?=^## |\Z)", self.TEXT, re.M | re.S)
        for word in ("merge", "tag", "update an install", "go", "paid", "case"):
            self.assertIn(word, never)

    def test_the_repository_texts_point_to_the_skill(self):
        for name in ("CLAUDE.md", ".claude/shipgate.md"):
            self.assertIn("release-check", (REPO / name).read_text(encoding="utf-8"), name)
        self.assertIn(".claude/release-checks/", (REPO / ".gitignore").read_text(encoding="utf-8").splitlines())

    def test_one_case_file_is_kept_and_it_loads(self):
        [path] = (SKILL / "cases").glob("*.py")
        self.assertRegex(path.name, r"^v\d+_\d+_\d+\.py$")
        scripts = SKILL / "scripts"
        # As when a script runs: a case file with a live case imports `Case` from `live`.
        with mock.patch.object(sys, "path", [str(scripts), *sys.path]):
            self.assertTrue(callable(load(scripts / "_lib.py").load_cases(path).run))


if __name__ == "__main__":
    unittest.main()
