"""The suite-wide sandbox (#77, ADR 0044): no test process, and no process a test starts,
reaches the developer's real HOME or Claude config directory."""
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import ast
import json
import os
import pwd
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from _sandbox import TEMP, VARIABLES, inside

TESTS = Path(__file__).resolve().parent
REAL_HOME = pwd.getpwuid(os.getuid()).pw_dir
PRINT_ENV = ("import os; print(os.environ.get('HOME')); "
             "print(os.environ.get('CLAUDE_CONFIG_DIR'))")
IMPORT_SANDBOX = "import sys; sys.path.insert(0, sys.argv[1]); import _sandbox; "
START_BY_NAME = IMPORT_SANDBOX + """
import json, subprocess
out = {}
for argv in json.loads(sys.argv[2]):
    proc = subprocess.run(argv, capture_output=True, text=True)
    out[argv[0]] = [proc.returncode, proc.stdout.strip(), proc.stderr.strip()]
print(json.dumps(out))
"""


def fake_shims(directory, home, targets):
    """A stand-in for a version-manager shim (#118): each script runs its real binary only
    when HOME is the value it was made under, as a mise shim needs its trust state there."""
    for name, real in targets.items():
        path = Path(directory) / name
        path.write_text("#!/bin/sh\n"
                        f'if [ "$HOME" != {shlex.quote(home)} ]; then\n'
                        f'  echo "fake shim: {name} refuses HOME=$HOME" >&2\n'
                        "  exit 1\n"
                        "fi\n"
                        f'exec {shlex.quote(real)} "$@"\n', encoding="utf-8")
        path.chmod(0o755)


def first_statement(path):
    """The first top-level statement after the docstring and the `__future__` imports."""
    body = ast.parse(path.read_text(encoding="utf-8")).body
    for node in body:
        if (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)):
            continue
        if isinstance(node, ast.ImportFrom) and node.module == "__future__":
            continue
        return node
    return None


class TestEveryModuleImportsTheSandbox(unittest.TestCase):
    def test_each_test_module_imports_the_sandbox_first(self):
        modules = sorted(TESTS.glob("test*.py"))
        self.assertGreater(len(modules), 30)
        missing = []
        for path in modules:
            node = first_statement(path)
            if not (isinstance(node, ast.Import)
                    and [alias.name for alias in node.names] == ["_sandbox"]):
                missing.append(path.name)
        self.assertEqual(missing, [], "these modules must start with `import _sandbox`")


class TestTheSandbox(unittest.TestCase):
    def test_the_process_environment_points_inside_the_temporary_directory(self):
        for name in VARIABLES:
            with self.subTest(name=name):
                value = os.environ[name]
                self.assertTrue(os.path.isdir(value))
                self.assertTrue(inside(value, _sandbox.ROOT))
                self.assertTrue(inside(_sandbox.ROOT, TEMP))
                self.assertFalse(inside(value, REAL_HOME))
        self.assertNotEqual(os.environ["HOME"], os.environ["CLAUDE_CONFIG_DIR"])

    def test_a_child_that_inherits_the_environment_sees_the_sandbox(self):
        proc = subprocess.run([sys.executable, "-c", PRINT_ENV], capture_output=True,
                              text=True, check=True)
        self.assertEqual(proc.stdout.splitlines(),
                         [os.environ["HOME"], os.environ["CLAUDE_CONFIG_DIR"]])

    def test_a_child_with_a_real_path_does_not_start(self):
        marker = Path(_sandbox.ROOT) / "started"
        probe = f"open({str(marker)!r}, 'w').close()"
        cases = (("HOME", REAL_HOME),
                 ("CLAUDE_CONFIG_DIR", os.path.join(REAL_HOME, ".claude")))
        for name, value in cases:
            for start in (subprocess.run, subprocess.Popen, subprocess.check_output):
                with self.subTest(name=name, start=start.__name__):
                    env = dict(os.environ, **{name: value})
                    with self.assertRaises(_sandbox.SandboxViolation) as raised:
                        start([sys.executable, "-c", probe], env=env)
                    self.assertIn(name, str(raised.exception))
                    self.assertIn(value, str(raised.exception))
                    self.assertFalse(marker.exists())

    def test_a_tilde_value_does_not_start(self):
        """A child expands `~` against its own HOME, or the password database without one."""
        for name in VARIABLES:
            for value in ("~", "~/.claude", "~root/.claude"):
                with self.subTest(name=name, value=value):
                    env = dict(os.environ, **{name: value})
                    with self.assertRaises(_sandbox.SandboxViolation):
                        subprocess.run([sys.executable, "-c", "pass"], env=env)

    def test_a_bytes_key_is_checked_in_any_order(self):
        """execve passes every entry, and the child keeps the first of two spellings."""
        real = os.fsencode(REAL_HOME)
        cases = {"bytes HOME first": {b"HOME": real, **os.environ},
                 "bytes HOME last": {**os.environ, b"HOME": real},
                 "bytes CLAUDE_CONFIG_DIR first": {b"CLAUDE_CONFIG_DIR": real, **os.environ}}
        for case, env in cases.items():
            with self.subTest(case=case):
                with self.assertRaises(_sandbox.SandboxViolation):
                    subprocess.run([sys.executable, "-c", "pass"], env=env)

    def test_an_inheriting_child_starts_when_a_variable_is_gone(self):
        for name in VARIABLES:
            with self.subTest(name=name), mock.patch.dict(os.environ):
                del os.environ[name]
                proc = subprocess.run([sys.executable, "-c", "pass"], cwd=_sandbox.ROOT)
                self.assertEqual(proc.returncode, 0)

    def test_the_inherited_values_are_kept_and_frozen(self):
        child = ("import sys; sys.path.insert(0, sys.argv[1]); import _sandbox; "
                 "print(dict(_sandbox.INHERITED))")
        env = dict(os.environ, HOME="/h", CLAUDE_CONFIG_DIR="/c")
        with mock.patch.object(_sandbox, "_check"):
            proc = subprocess.run([sys.executable, "-c", child, str(TESTS)], env=env,
                                  capture_output=True, text=True, check=True)
        self.assertEqual(proc.stdout.strip(), repr({"HOME": "/h", "CLAUDE_CONFIG_DIR": "/c"}))
        for mapping in (_sandbox.INHERITED, _sandbox.SUBDIRS):
            with self.subTest(mapping=mapping), self.assertRaises(TypeError):
                mapping["HOME"] = "/elsewhere"

    def test_the_real_root_guards_use_the_plugin_rules_under_the_inherited_values(self):
        """The module guards in test_hooks, test_journal_runs and test_journal_screens
        (and its importers) watch the developer's real roots, computed by `runs_root()`
        and `evidence_root()` themselves, never the sandbox."""
        import test_hooks
        import test_journal_runs
        import test_journal_screens
        cases = (({"HOME": "/h", "CLAUDE_CONFIG_DIR": "~/x"},
                  "/h/.claude/shipgate/runs", "/h/x/shipgate/evidence"),
                 ({"HOME": "/h", "CLAUDE_CONFIG_DIR": None},
                  "/h/.claude/shipgate/runs", "/h/.claude/shipgate/evidence"),
                 ({"HOME": None, "CLAUDE_CONFIG_DIR": "/c"},
                  None, "/c/shipgate/evidence"),
                 ({"HOME": "relative/home", "CLAUDE_CONFIG_DIR": None}, None, None))
        before = {name: os.environ.get(name) for name in VARIABLES}
        for values, runs, evidence in cases:
            with self.subTest(values=values), \
                    mock.patch.object(_sandbox, "INHERITED", values):
                self.assertEqual(test_journal_runs._ambient_runs_root(), runs)
                self.assertEqual(test_journal_screens._ambient_root(), evidence)
            self.assertEqual({name: os.environ.get(name) for name in VARIABLES}, before)
        self.assertEqual(test_hooks._REAL_RUNS, test_journal_runs._ambient_runs_root())

    def test_a_guard_with_no_real_root_watches_nothing(self):
        """`os.listdir(None)` lists the working directory, so None must stop early."""
        import test_hooks
        import test_journal_runs
        import test_journal_screens
        with mock.patch("os.listdir", side_effect=AssertionError("listed")):
            with mock.patch.object(test_hooks, "_REAL_RUNS", None):
                self.assertEqual(test_hooks._test_run_logs(), set())
            self.assertEqual(test_journal_runs._old_files(None), set())
            self.assertIsNone(test_journal_screens._tree(None))

    def test_the_violation_is_not_an_exception_the_code_under_test_can_swallow(self):
        self.assertFalse(issubclass(_sandbox.SandboxViolation, Exception))

    def test_an_unset_empty_or_relative_value_may_start(self):
        """#81: the no-root tests run hooks with HOME unset, empty or relative. The child
        runs in a scratch directory: a relative HOME resolves against its working
        directory, and Apple's Python 3.9 writes its bytecode cache under HOME."""
        for name in VARIABLES:
            for value in (None, "", "relative/home"):
                with self.subTest(name=name, value=value), \
                        tempfile.TemporaryDirectory() as scratch:
                    env = {k: v for k, v in os.environ.items() if k != name}
                    if value is not None:
                        env[name] = value
                    proc = subprocess.run([sys.executable, "-c", "pass"], env=env,
                                          cwd=scratch)
                    self.assertEqual(proc.returncode, 0)

    def test_a_scratch_directory_of_a_test_may_start(self):
        with tempfile.TemporaryDirectory() as scratch:
            env = dict(os.environ, HOME=scratch, CLAUDE_CONFIG_DIR=scratch)
            proc = subprocess.run([sys.executable, "-c", "pass"], env=env)
        self.assertEqual(proc.returncode, 0)

    def test_the_sandbox_is_removed_when_the_process_exits(self):
        child = ("import sys; sys.path.insert(0, sys.argv[1]); import _sandbox; "
                 "print(_sandbox.ROOT)")
        proc = subprocess.run([sys.executable, "-c", child, str(TESTS)],
                              capture_output=True, text=True, check=True)
        root = proc.stdout.strip()
        self.assertTrue(inside(root, TEMP))
        self.assertNotEqual(root, _sandbox.ROOT)
        self.assertFalse(os.path.exists(root))


class TestTheInterpreterPins(unittest.TestCase):
    """#118: a version-manager shim reads its state under HOME, so under the sandbox HOME, or
    a test's own, it exits 1. The sandbox pins the interpreters the suite starts by name."""

    def test_a_shimmed_interpreter_started_by_name_runs_under_the_sandbox(self):
        node = _sandbox.PINNED.get("node")
        starts = [["python3", "-c", "print('python ok')"]]
        targets = {"python3": sys.executable}
        if node:
            starts.append(["node", "-e", "console.log('node ok')"])
            targets["node"] = node
        with tempfile.TemporaryDirectory() as scratch:
            home, shims = os.path.join(scratch, "home"), os.path.join(scratch, "shims")
            os.makedirs(home)
            os.makedirs(shims)
            fake_shims(shims, home, targets)
            refused = subprocess.run([os.path.join(shims, "python3"), "-c", "pass"],
                                     env=dict(os.environ, HOME=scratch), capture_output=True,
                                     text=True)
            self.assertEqual(refused.returncode, 1, "the fake shim must refuse a foreign HOME")
            env = dict(os.environ, HOME=home, PATH=shims + os.pathsep + os.environ["PATH"])
            proc = subprocess.run([sys.executable, "-c", START_BY_NAME, str(TESTS),
                                   json.dumps(starts)], env=env, capture_output=True,
                                  text=True, check=True)
        got = json.loads(proc.stdout)
        self.assertEqual(got["python3"][:2], [0, "python ok"], got["python3"][2])
        if node:
            self.assertEqual(got["node"][:2], [0, "node ok"], got["node"][2])

    def test_the_pin_directory_comes_first_and_holds_only_the_pins(self):
        self.assertEqual(os.environ["PATH"].split(os.pathsep)[0], _sandbox.BIN)
        self.assertTrue(inside(_sandbox.BIN, _sandbox.ROOT))
        self.assertEqual(sorted(os.listdir(_sandbox.BIN)), sorted(_sandbox.PINNED))
        self.assertEqual(_sandbox.PINNED["python3"], sys.executable)
        for name in _sandbox.PINNED:
            with self.subTest(name=name):
                self.assertEqual(shutil.which(name), os.path.join(_sandbox.BIN, name))

    def test_a_pinned_python3_is_the_suite_interpreter(self):
        """An exec wrapper, not a symlink: a symlink to a venv's python3 loses the venv."""
        proc = subprocess.run(["python3", "-c", "import sys; print(sys.prefix); "
                               "print(tuple(sys.version_info))"],
                              capture_output=True, text=True, check=True)
        self.assertEqual(proc.stdout.splitlines(), [sys.prefix, str(tuple(sys.version_info))])

    @unittest.skipUnless("node" in _sandbox.PINNED, "node is not installed or does not start")
    def test_a_pinned_node_is_the_real_binary(self):
        target = _sandbox.PINNED["node"]
        self.assertTrue(os.path.isabs(target))
        self.assertFalse(inside(target, _sandbox.ROOT))
        proc = subprocess.run(["node", "-p", "process.execPath"], capture_output=True,
                              text=True, check=True)
        self.assertEqual(proc.stdout.strip(), target)

    def test_a_missing_or_failing_node_pins_nothing(self):
        """A missing node stays a skip; a node that fails stays on PATH as it was."""
        child = IMPORT_SANDBOX + ("import json, shutil; "
                                  "print(json.dumps([sorted(_sandbox.PINNED), "
                                  "shutil.which('node')]))")
        with tempfile.TemporaryDirectory() as scratch:
            empty, broken = os.path.join(scratch, "empty"), os.path.join(scratch, "broken")
            os.makedirs(empty)
            os.makedirs(broken)
            fake_shims(broken, os.path.join(scratch, "elsewhere"), {"node": "/bin/false"})
            for case, path, which in (("missing", empty, None),
                                      ("failing", broken, os.path.join(broken, "node"))):
                with self.subTest(case=case):
                    proc = subprocess.run([sys.executable, "-c", child, str(TESTS)],
                                          env=dict(os.environ, PATH=path),
                                          capture_output=True, text=True, check=True)
                    self.assertEqual(json.loads(proc.stdout), [["python3"], which])

    def test_an_answer_that_is_no_binary_pins_nothing(self):
        cases = {"no start": OSError("no such file"),
                 "timeout": subprocess.TimeoutExpired("node", 10),
                 "undecodable": UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid"),
                 "a directory": subprocess.CompletedProcess([], 0, TEMP + "\n", ""),
                 "exit 1": subprocess.CompletedProcess([], 1, "/usr/bin/node\n", ""),
                 "empty": subprocess.CompletedProcess([], 0, "\n", ""),
                 "relative": subprocess.CompletedProcess([], 0, "node\n", "")}
        for case, outcome in cases.items():
            with self.subTest(case=case), mock.patch.object(
                    _sandbox.subprocess, "run",
                    **({"side_effect": outcome} if isinstance(outcome, BaseException)
                       else {"return_value": outcome})):
                self.assertIsNone(_sandbox.real_binary("node", ["-p", "process.execPath"]))
        with mock.patch.object(_sandbox.subprocess, "run", return_value=(
                subprocess.CompletedProcess([], 0, sys.executable + "\n", ""))) as run:
            self.assertEqual(_sandbox.real_binary("node", []), sys.executable)
        env = run.call_args.kwargs["env"]
        self.assertNotIn("CLAUDE_CONFIG_DIR", env)
        self.assertEqual(env["HOME"], os.environ["HOME"])


if __name__ == "__main__":
    unittest.main()
