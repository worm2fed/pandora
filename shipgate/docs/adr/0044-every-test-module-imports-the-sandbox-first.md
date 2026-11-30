---
type: adr
title: "0044. Every test module imports the sandbox first"
created: 2026-11-30
updated: 2026-11-30
tags:
  - adr
  - shipgate
  - tests
status: accepted
date: 2026-11-30
issue: "#77 (shipgate)"
related:
  - "../prd/test-sandbox.md"
  - "./0031-a-ui-task-is-done-with-screenshots-on-disk.md"
  - "./0032-the-bash-hooks-log-each-observed-run-by-session.md"
---

# 0044. Every test module imports the sandbox first

> `shipgate/tests/_sandbox.py` points `HOME` and `CLAUDE_CONFIG_DIR` at a new temporary
> directory for the whole test process, and checks each child process before it starts.
> Every test module imports it as its first statement, and a test pins that.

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
