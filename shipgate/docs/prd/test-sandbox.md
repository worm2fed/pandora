---
type: prd
title: "PRD: A suite-wide sandbox for shipgate's tests"
created: 2026-11-30
updated: 2026-11-30
tags:
  - prd
  - shipgate
status: clarified
issue: "#77"
worklog: "./test-sandbox.worklog.md"
related:
  - "../adr/0031-a-ui-task-is-done-with-screenshots-on-disk.md"
  - "../adr/0032-the-bash-hooks-log-each-observed-run-by-session.md"
---

# PRD: A suite-wide sandbox for shipgate's tests

> No test process, and no process a test starts, reads or writes the developer's real Claude
> config directory or home directory.

## Problem

Since 0.36.0 (ADR 0031) a stream's start or end and `journal.py screens --prune` prune the
evidence root under the Claude config directory. Since 0.38.1 (#81) the Bash hooks write the
run log under `$HOME/.claude/shipgate/runs`, and the first two appends prune it. Every hook
reads the user's settings in the config directory.

The root `CLAUDE.md` asks each test to give such a process a temporary `CLAUDE_CONFIG_DIR`
and a temporary `HOME`. Nothing enforces the rule. An audit of `shipgate/tests` at
`e8f50ea` found:

- 120 process starts in 23 test modules: 115 `subprocess.run`, 5 `subprocess.Popen`.
- 52 of them pass no `env=`, so the child inherits the test process's environment.
- 68 pass an explicit `env=`, built by 22 different expressions.
- 17 `exec_module` loads of a script or hook module into the test process, in 14 modules,
  and one plain-name import of `hooks/_common.py` (`test_hooks.py`).
- `astrolabe/tests` starts no process and loads no hook module.

A baseline run of the three suite slices, with a temporary `HOME` and `CLAUDE_CONFIG_DIR`,
wrote 0 files into either directory. So the risk is latent today. One new helper that
inherits the environment, or one hook that starts to prune on a new event, makes it real.

## Goals & non-goals

**Goals**
- One guard for the whole suite, not one edit per site.
- The guard covers a test module that does not exist yet.

**Non-goals**
- No plugin behaviour change, no version bump, no hook, skill or eval file.
- No change to how the suite is run: `python3 -m unittest discover -s shipgate/tests`.
- `astrolabe/tests` stays out: it starts no process.

## Functional requirements

- **FR-001** — Before any test module's own code runs, the test process's `HOME` and
  `CLAUDE_CONFIG_DIR` name two new directories inside the system temporary directory. So
  every child that inherits the environment, and every module the test loads into its own
  process, sees them.
- **FR-002** — Every process the test process starts through `subprocess`, from a test or
  from code under test loaded into the test process, is checked before it starts. Each
  entry of its environment counts, whatever the key's type. When its `HOME` or
  `CLAUDE_CONFIG_DIR` starts with `~` or is an absolute path outside the system temporary
  directory, the start raises an error that names the variable and the value, and no
  process starts. A process that a child starts inherits the child's checked environment.
- **FR-003** — A child whose `HOME` or `CLAUDE_CONFIG_DIR` is unset, empty or relative
  (and does not start with `~`) may start. The #81 tests run hooks that way on purpose: the writers then have no root.
- **FR-004** — A test fails when a test module in `shipgate/tests` does not import the guard
  as its first statement after the docstring and `from __future__` imports.
- **FR-005** — The guard's temporary directory is removed when the test process exits.
- **FR-006** — The guard and its test stay Python 3.9 compatible.
- **FR-007** — The module guards that check the developer's real roots (`test_hooks.py`,
  `test_journal_runs.py`, `test_journal_screens.py` and its importers) compute those roots
  with the plugin's own `runs_root()` and `evidence_root()`, run under the `HOME` and
  `CLAUDE_CONFIG_DIR` the suite inherited. A guard with no real root watches nothing.

## Success criteria

- **SC-001** — The guard's test fails before the guard exists and passes after.
- **SC-002** — The three suite slices pass. Each slice's count is the baseline count
  (958 with 1 skip, 1190, 722) plus the new tests in that slice.
- **SC-003** — A run of the three slices with the guard writes 0 files into the `HOME` and
  `CLAUDE_CONFIG_DIR` it inherits.
- **SC-004** — No private project name, path or tracker id in the diff.

## Assumptions (executive)

- [technical] [source: #81 tests; shipgate/hooks/_common.py:97; shipgate/scripts/_journal/screens.py:63] May a child start with HOME unset (FR-003)? → yes — the writers read HOME from the environment only and take no root without it; one reader, shipgate/scripts/_config.py:327, falls back to Path.home() and so reads the real user settings file, never writes it; that stays out of scope (Open questions)
- [technical] [source: the tempfile docs] What does "inside the system temporary directory" mean (FR-002)? → the real path lies under the real path of tempfile.gettempdir() — every test that makes its own scratch directory makes it there
- [technical] [source: the audit of shipgate/tests at e8f50ea] Must os.system and the os.exec* and os.spawn* calls be banned (FR-002)? → no — the suite has 0 such calls, and a call with no explicit environment still inherits the sandbox of FR-001

## Open questions

- `shipgate/scripts/_config.py:327` reads `Path.home()` when `HOME` is unset (A1). A child
  started with no `HOME` then reads the real user settings file. A follow-up can make that
  reader take no user file without `HOME`, as the writers do. It is a plugin behaviour
  change, so it is out of this test-only change.
