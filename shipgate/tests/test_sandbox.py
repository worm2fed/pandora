"""The suite-wide sandbox (#77, ADR 0044): no test process, and no process a test starts,
reaches the developer's real HOME or Claude config directory."""
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import ast
import os
import pwd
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


if __name__ == "__main__":
    unittest.main()
