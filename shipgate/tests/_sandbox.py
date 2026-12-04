"""The suite-wide sandbox (#77, ADR 0044). Every test module imports it as its first
statement; `test_sandbox.py` checks that.

At import, `HOME` and `CLAUDE_CONFIG_DIR` point at two new directories inside one temporary
directory, removed at exit. So every child that inherits the environment, and every hook or
journal module a test loads into its own process, misses the developer's real files: the
journal prunes the evidence root under the config directory (ADR 0031), and the Bash hooks
write and prune the run log under `$HOME/.claude` (ADR 0032, #81). `INHERITED` keeps the
values the suite started with. `inherited()` runs the plugin's own root rule under them,
for the module guards that watch the developer's real roots.

`subprocess.Popen.__init__` is wrapped, so an explicit `env=` is checked too. A child does
not start when its `HOME` or `CLAUDE_CONFIG_DIR` starts with `~`, which the child expands, or
is an absolute path outside the system temporary directory. An unset, empty or relative
value passes: the #81 tests start hooks that way on purpose, and the writers then have no
root.

The sandbox pins the interpreters the suite starts by name (#118). A version-manager shim
(mise, for one) reads its state under `HOME`, so under any other `HOME` it exits 1. Before
it changes `HOME`, the sandbox resolves `python3` to `sys.executable` and asks `node` on
`PATH` for its real binary. `PINNED` keeps the answers. For each, a small `exec` wrapper in
`BIN`, first on `PATH`, runs the real binary; a wrapper, unlike a symlink, keeps a virtual
environment. A `node` that is missing or fails pins nothing, so a missing `node` stays a
skip. That one `node -p process.execPath` is the only child with the inherited `HOME`: the
sandbox starts it itself, before the check exists, with no `CLAUDE_CONFIG_DIR`.
"""
import atexit
import inspect
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from types import MappingProxyType

SUBDIRS = MappingProxyType({"HOME": "home", "CLAUDE_CONFIG_DIR": "config"})
VARIABLES = tuple(SUBDIRS)
TEMP = os.path.realpath(tempfile.gettempdir())
INHERITED = MappingProxyType({name: os.environ.get(name) for name in VARIABLES})


class SandboxViolation(BaseException):
    """Not an `Exception`, so code under test that catches `Exception` around a process
    start cannot swallow it."""


def inside(path, root):
    path, root = os.path.realpath(path), os.path.realpath(root)
    return os.path.commonpath([path, root]) == root


def _set_variables(values):
    for name, value in values.items():
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value


def inherited(rule):
    """RULE's result with HOME and CLAUDE_CONFIG_DIR as the suite inherited them: RULE is
    the plugin's own root rule (`runs_root`, `evidence_root`), which reads them."""
    sandbox = {name: os.environ.get(name) for name in set(VARIABLES) | set(INHERITED)}
    try:
        _set_variables(INHERITED)
        return rule()
    finally:
        _set_variables(sandbox)


def _check(env):
    """Every entry of ENV the child receives for a guarded variable, in any key spelling:
    execve passes them all, and the child keeps the first of two."""
    for key, value in env.items():
        name, value = os.fsdecode(key), os.fsdecode(value)
        if name not in SUBDIRS or not value:
            continue
        if value.startswith("~") or (os.path.isabs(value) and not inside(value, TEMP)):
            raise SandboxViolation(
                f"a test started a process with {name}={value}, outside {TEMP}; "
                "give it a temporary directory (see shipgate/tests/_sandbox.py)")


def real_binary(name, args, timeout=10):
    """The absolute path NAME on PATH prints when run with ARGS, or None when it does not
    start, fails, hangs or prints no executable file's path. A shim answers with the binary
    it runs, as long as HOME is the one the shim was set up under. The child gets HOME as it
    is now and no CLAUDE_CONFIG_DIR, which no shim needs."""
    env = {key: value for key, value in os.environ.items() if key != "CLAUDE_CONFIG_DIR"}
    try:
        proc = subprocess.run([name, *args], env=env, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=timeout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    path = proc.stdout.strip()
    if (proc.returncode != 0 or not os.path.isabs(path) or not os.path.isfile(path)
            or not os.access(path, os.X_OK)):
        return None
    return path


def _pins():
    pins = {"python3": sys.executable} if sys.executable else {}
    node = real_binary("node", ["-p", "process.execPath"])
    if node:
        pins["node"] = node
    return pins


PINNED = MappingProxyType(_pins())  # before HOME changes: a shim needs the inherited one

ROOT = os.path.realpath(tempfile.mkdtemp(prefix="shipgate-tests-"))
atexit.register(shutil.rmtree, ROOT, True)
for _name, _sub in SUBDIRS.items():
    os.makedirs(os.path.join(ROOT, _sub))
    os.environ[_name] = os.path.join(ROOT, _sub)

BIN = os.path.join(ROOT, "bin")
os.makedirs(BIN)
for _name, _target in PINNED.items():
    _wrapper = os.path.join(BIN, _name)
    with open(_wrapper, "w", encoding="utf-8") as _file:
        _file.write(f'#!/bin/sh\nexec {shlex.quote(_target)} "$@"\n')
    os.chmod(_wrapper, 0o755)
os.environ["PATH"] = BIN + os.pathsep + os.environ.get("PATH", os.defpath)

_popen_init = subprocess.Popen.__init__
_signature = inspect.signature(_popen_init)


def _sandboxed_init(self, *args, **kwargs):
    env = _signature.bind(self, *args, **kwargs).arguments.get("env")
    _check(os.environ if env is None else env)
    _popen_init(self, *args, **kwargs)


subprocess.Popen.__init__ = _sandboxed_init
