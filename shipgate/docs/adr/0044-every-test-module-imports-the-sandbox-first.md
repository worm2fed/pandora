---
type: adr
title: "0044. Every test module imports the sandbox first"
created: 2026-11-30
updated: 2026-12-04
tags:
  - adr
  - shipgate
  - tests
status: accepted
date: 2026-11-30
issue: "#77 (shipgate); amended by #118"
related:
  - "../prd/test-sandbox.md"
  - "./0031-a-ui-task-is-done-with-screenshots-on-disk.md"
  - "./0032-the-bash-hooks-log-each-observed-run-by-session.md"
  - "../prd/sandbox-shims.worklog.md"
---

# 0044. Every test module imports the sandbox first

> `shipgate/tests/_sandbox.py` points `HOME` and `CLAUDE_CONFIG_DIR` at a new temporary
> directory for the whole test process, and checks each child process before it starts.
> Every test module imports it as its first statement, and a test pins that.
>
> **Amended 2026-12-04 (#118):** the sandbox also pins the interpreters the suite starts by
> name, `python3` and `node`, so a version-manager shim on `PATH` still runs. See the
> Amendment section.

Accepted in executive mode on 2026-11-30. The user can veto it at the publish go.

## Context

- The journal prunes the evidence root under the Claude config directory (ADR 0031). The
  Bash hooks write and prune the run log under `$HOME/.claude/shipgate/runs` (ADR 0032, #81).
  A test that starts one of them with the inherited environment can reach the developer's
  real files.
- `shipgate/tests` starts 120 processes in 23 modules. 52 of them inherit the environment.
  17 `exec_module` loads and one plain-name import put script and hook modules into the
  test process itself.
- `shipgate/tests` has no `__init__.py`, and the command line stays
  `python3 -m unittest discover -s shipgate/tests`. So no file runs before every module
  unless each module asks for it.

## Decision

1. `_sandbox.py`, at import, makes one temporary directory and sets `HOME` and
   `CLAUDE_CONFIG_DIR` in `os.environ` to two directories inside it. An `atexit` handler
   removes it.
2. It wraps `subprocess.Popen.__init__`. Before a child starts, the wrapper reads every
   entry of the child's environment (the `env=` argument, else `os.environ`) whose key,
   str or bytes, is `HOME` or `CLAUDE_CONFIG_DIR`. A value that starts with `~`, or an
   absolute value whose real path is outside `tempfile.gettempdir()`, raises
   `SandboxViolation`, and no process starts. An unset, empty or relative value passes:
   the #81 tests run hooks that way on purpose. A process that a child starts inherits the
   child's checked environment.
3. `SandboxViolation` derives from `BaseException`, so code under test that catches
   `Exception` around a process start cannot swallow it.
4. Every `test*.py` imports `_sandbox` as its first statement after the docstring and the
   `from __future__` imports. `test_sandbox.py` fails on a module that does not.
5. `_sandbox.INHERITED` keeps the values the suite started with, read-only. The module
   guards that check the developer's real roots compute them with the plugin's own rules,
   `runs_root()` and `evidence_root()`, which `_sandbox.inherited()` runs under those
   values. So the guards keep watching the real files, with no copy of either rule.

## Alternatives considered

- **A. A sandbox module that each test module imports first (chosen).** One new module,
  one new test module, one line in each test module. It covers inherited and explicit
  environments, process starts inside the code under test, and in-process loads. It holds
  for a single-module run (`-p test_x.py`). A new module without the line fails the pin
  test. It checks the processes that the test process starts, not those a child starts;
  those inherit the child's checked environment.
- **B. One shared run helper, and a test that bans direct `subprocess` calls elsewhere
  (rejected).** It edits 120 call sites in 23 modules, the top-risk directory of the repo.
  It does not cover the in-process loads, nor the processes that the code under test
  starts. Each indirection (`real = subprocess.run`, `mock.patch("subprocess.run")`) needs
  an exception in the ban.
- **C. Set the environment once, in a `load_tests` hook or in the first module that
  discovery imports (rejected).** It depends on the import order. A run of one module
  skips it. With no `__init__.py` there is no package file that always runs.
- **D. Change how the suite is run: a `sitecustomize.py`, `PYTHONSTARTUP` or a run script
  (not taken).** It changes the command line, which is the user's call, and A needs no
  such change.

## Consequences

- A new test module that starts a process needs no per-test environment to be safe. A test
  still gives each process its own temporary directories when it needs isolation from
  other tests.
- `os.system` and the `os.exec*` and `os.spawn*` calls do not go through `subprocess`. With
  no explicit environment they inherit the sandbox. The suite has 0 such calls.
- `shipgate/scripts/_config.py:327` reads `Path.home()` when `HOME` is unset. For a child
  started without `HOME`, that read finds the password database's home. It is a read, never
  a write, and stays out of this decision.

## Amendment (2026-12-04, #118): the sandbox pins the suite's interpreters

### Context

A version-manager shim (mise, for one) reads its state under `HOME`. Under the sandbox
`HOME`, or under a test's own temporary `HOME`, it exits 1. With a fake shim first on `PATH`,
`test_workflow_scripts.py` failed 66 tests (it starts `node`), `test_evalrun.py` 100 tests
with 3 errors and `test_probe.py` 10 tests with 1 error (their eval scripts start `python3`).
The last two give their children their own `HOME`, so they failed with a shim before this
ADR too.

### Decision

6. Before it changes `HOME`, `_sandbox.py` resolves the interpreters the suite starts by
   name. `python3` resolves to `sys.executable`. `node` resolves to the path that
   `node -p process.execPath` prints under the inherited environment, so a shim answers
   while it still finds its state. `PINNED` keeps the answers. A `node` that is missing,
   fails, takes more than 10 seconds or prints no executable file's path pins nothing.
   This probe is the one child that runs with the inherited `HOME`. The sandbox starts it
   itself at import, before the check of decision 2 exists, with a fixed command, stdin from
   `/dev/null` and no `CLAUDE_CONFIG_DIR`. FR-002 of the PRD covers the processes a test or
   the code under test starts, so this child is outside it; this decision names it.
7. For each pin, an `exec` wrapper in `<sandbox root>/bin` runs the real binary, and that
   directory goes first on `PATH`. The tests that start `python3` or `node` by name under
   their own `PATH` (`test_probe.py`, `test_evalrun.py`) build it from
   `os.environ["PATH"]`, so the pin reaches those children too.

### Alternatives considered

- **Each interpreter's own directory first on `PATH` (rejected).** It moves the siblings
  forward too: with `/usr/bin/node`, all of `/usr/bin` would shadow `/usr/local/bin`.
- **A symlink per interpreter (rejected).** A symlink to a venv's `python3` loses the venv:
  its `sys.prefix` is the base installation. The wrapper keeps it.
- **The version manager's own variables in the child's environment (rejected).** It ties
  the suite to one version manager.

### Consequences

- The suite passes from a shell whose `python3` and `node` are shims; `test_sandbox.py`
  pins that with a fake shim that refuses a foreign `HOME`.
- A child `python3` is now the interpreter that runs the suite, not the first `python3` on
  `PATH`. A run under Python 3.9 starts its scripts under 3.9 too.
- Each test process starts `node` once at import, before the first test.
- A new interpreter that the suite starts by name, and that a version manager can shim,
  joins the pins. `git`, `bash`, `sh`, `ps` and `rm` are system tools; `gh` and `claude`
  are stubs in the tests that start them.
- If a platform reports a shim path as `sys.executable`, the `python3` pin runs that shim,
  as `PATH` did before: no worse than without the pin.
