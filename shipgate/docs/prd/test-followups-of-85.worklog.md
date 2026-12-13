---
type: worklog
title: "Worklog: three follow-ups of #85 — HUD type errors, hook tests on Python 3.9, flaky tests"
created: 2026-12-12
updated: 2026-12-12
tags:
  - worklog
  - shipgate
  - shipgate-hud
  - tests
status: review
issue: "#144 (shipgate, shipgate-hud), follow-ups of #85, under #37"
related:
  - "../../../shipgate-hud/README.md"
  - "../adr/0032-the-bash-hooks-log-each-observed-run-by-session.md"
  - "../../CHANGELOG.md"
---

# Worklog: three follow-ups of #85

> Issue #144. No PRD. Items 1, 2, 3b and 3c repair tests so that they prove what they
> always meant to prove. Item 3a found a product bug in a hook file: the user chose one
> retry of the open (relayed by the lead), so this is a hook change. It amends ADR 0032 and
> releases shipgate 0.59.2. This file holds the cause analysis, the short design, the
> security notes and the build plan.

---

# Cause analysis

## Item 1 — the HUD's tests and the newest engine declarations

**The report.** With the engine 2.1.345 declarations, `tsc` gives 25 `TS2345` errors: the test
band `BAND` in `shipgate-hud/tests/world.ts:15` has no `isCollapsed` prop, which the newer
`AbovePrompt` props require. Against the 2.1.292 copy in the checkout the count is 0.

**The cause.** The engine added a required prop to the band's render site. The test band is a
hand-written copy of the props and did not follow.

**The declarations.** A fresh worktree has no `shipgate-hud/.claude-plugin/types/`.
`claude plugin test` and `claude plugin validate` do not write it. Only a live
`claude --plugin-dir` run makes the engine write its current declarations there. One such run,
with no prompt, wrote the engine 2.1.346 set. Against it `tsc` gave 25 `TS2345` errors, all
in `register.test.ts`, all for `isCollapsed`. The prop is read-only engine state, and the
HUD's band hook returns a tree whether the band is collapsed or not, so no product code
changes.

## Item 2 — 7 `pre_tool_use` tests on `/usr/bin/python3` (3.9)

**The repro.** `/usr/bin/python3 -m unittest discover -s shipgate/tests -p 'test_hooks.py'` on
Python 3.9.6: 8 failures. 7 are the `pre_tool_use` failures of the issue; the 8th is item 3a.

**First question: newer than 3.9?** No. The tests and the hook use nothing newer than 3.9.

**The cause.** Apple's `/usr/bin/python3` sets `sys.pycache_prefix` to
`$HOME/Library/Caches/com.apple.python`. Homebrew's `python3` sets none.

- 6 failures: `TestPreToolUseNoOpPath.test_the_fast_path_reads_no_file` and the 5 subtests of
  `TestCommandGateReadsNoFile.test_the_fast_path_reads_no_file`. Their audit driver allows the
  files of the stdlib roots only. The hook's `from __future__ import annotations` imports
  `__future__`, and Python opens `__future__.cpython-39.pyc` under the prefix: a path outside
  the stdlib roots. The hook itself opens no file.
- 1 failure: `TestPreToolUseWritesTheStartRow.test_no_absolute_home_writes_nothing_whatever_the_config_dir_says`,
  subtest `home='relative/home'`. With a relative `HOME` the prefix is relative too, so Python
  writes its bytecode cache under the working directory and makes `relative/`. The hook writes
  nothing.

**Introduced.** e274f33 (0.23.0, the first fast-path test and the hook's `__future__` import),
143d652 (0.28.0, the command-gate copy of the driver), 3528d37 (0.38.1, the relative-`HOME`
subtest).

**Why it slipped through.** The suite ran on Homebrew's `python3`, which has no prefix. The 3.9
promise was never run on Apple's build.

## Item 3a — `TestRunLogWriter`, 999 != 1000

**The repro.** A loop of the two-writer case through the real `_runs` module: 27 of 60 runs
lost a row on 3.9.6, 32 of 60 on 3.15. The lost row is always row 0 of one writer.

**The cause.** A copy of the writer that prints the swallowed error shows
`FileNotFoundError` from `os.open(name, _FILE_FLAGS, 0o600, dir_fd=dir_fd)` in `_open_file`
(`shipgate/hooks/_runs.py:165`). A probe of two processes that open one new file at the same
moment, on macOS 27.2 (APFS):

| Open | Races | `ENOENT` |
| --- | --- | --- |
| `openat(dir_fd, name, O_CREAT …)`, directory made before | 100 | 92 |
| `openat(dir_fd, name, O_CREAT …)`, directory made by the writers | 100 | 98 |
| `open(path, O_CREAT …)` | 100 | 0 |

No flag changes it: `O_NOFOLLOW`, `O_NONBLOCK` and `O_CLOEXEC` each give 59 or 60 of 60. The
writer does not retry, and `record_end` swallows the error, so the row is lost.

**The effect in a session.** Two parallel Bash hooks that create a session's run-log file at
the same moment lose one row. So does the first write after a rotation at 256 KB. A
`verify-run` that cites the lost command then reads as not observed. The test is right: it
caught a real lost row.

**Introduced.** 717adb2 (0.37.0, the run-log writer).

**Why it slipped through.** The 1000-line test catches the race only when the first writes of
both processes meet.

## Item 3b — `test_open_order_is_ro_then_immutable`

**The repro.** With a `TMPDIR` whose name holds `rw`, the test fails every time.

**The cause.** `_open_ro` builds each URI with `Path.as_uri()`, so the random temporary path is
part of the URI. The test asserts that `rw` is nowhere in the joined URIs
(`shipgate/tests/test_codegraph.py:938`). It meant: no URI asks for a read-write mode.

**Introduced.** 72ef5d1 (0.17.0).

## Item 3c — `flowchartGrid > grid law`, 5000 ms

**The repro.** Idle, 5 runs of `claude plugin test`: 4,596 to 4,670 ms, 92% of the 5,000 ms
budget. With 4 suites at once on 10 cores: 4 of 4 timed out, at 8.6 to 8.9 s.

**The cause.** The workload is fixed (seed 20261020, 500 inputs, 5 directions). No input is
slow: Deno runs the 2,500 grids in 383 ms, the slowest input in 5.2 ms. Under the test runner:

| Probe | Time |
| --- | --- |
| the 2,500 grids, no `expect` | 1,933 ms |
| 100,000 `expect(i).toBe(i)` calls alone | 3,313 ms |
| the law as written: 64,632 `expect` calls | 4,387 ms |
| the same law, one `expect` per input | 2,158 ms |

An `expect` call costs about 33 µs in the test kit, and the law makes one per grid row.

**Also found.** `review: rounds > pushBoard law` (`shipgate-hud/tests/review.test.ts:580`)
has the same shape: 2,280 to 2,340 ms idle, about 6 `expect` calls per push, and it timed
out 5 times in 16 loaded runs. The lead added it to the scope.

---

# Design

## What changed

- A run-log row is no longer lost when two Bash hooks create the session's log file at the same moment on macOS (shipgate 0.59.2).
- The shipgate suite passes on Apple's `/usr/bin/python3` (3.9), so the suite proves the repo's Python 3.9 promise.
- The HUD's tests type-check against the current engine declarations (2.1.346) and still against the 2.1.292 copy.
- Four flaky tests now give the same result on every run: the 1000-line run-log test, the codegraph open-order test, the HUD's grid law and its pushBoard law.

## Approach

- **Item 2.** The two audit drivers also allow the stdlib's mirror under
  `sys.pycache_prefix`: the prefix joined with each stdlib root. A pyc of a module outside the
  stdlib under the prefix is still a stray. The relative-`HOME` test runs the hooks with
  `PYTHONDONTWRITEBYTECODE=1`, so only a write of the hook can make `relative/`. Each test gets
  a case with `PYTHONPYCACHEPREFIX`, so Apple's condition is red on every Python before the fix.
- **Item 3c, the pushBoard law.** The same law on the same 500 inputs: each input collects
  the violations of all its pushes and makes one `expect`.
- **Item 3b.** The test asserts the query of each URI: exactly `mode=ro`, then `immutable=1`.
  That is stricter than the old check, and the path no longer matters.
- **Item 3c.** The same law on the same inputs, as one test per direction: each test draws
  the same 500 inputs in its direction, so every input is still drawn in all five. Each input
  collects its violations (the row, its columns, the width) and makes one `expect`.
- **Item 1.** The test band gets `isCollapsed: false`. `BAND.props` is not a fresh object
  literal at the `$.ui.mount` calls, so the older declarations accept the extra key. Proof: `tsc`
  against both declaration sets.
- **Item 3a.** `_open_file` in `shipgate/hooks/_runs.py` runs the open once more after a
  `FileNotFoundError`, with the same name, flags, mode and directory descriptor (ADR 0032,
  amended by #144). Both callers get it: the first open and the open after a rotation.
  Three tests make the race deterministic: a stand-in for `os.open` lets the other writer
  make the file, then fails with ENOENT.

## Security notes (item 3a, a hook change)

- **What the retry trusts.** The same directory descriptor, opened with `O_DIRECTORY |
  O_NOFOLLOW`: the retry opens in the same runs directory as the first open, even if a path
  above it changes in between. The same name, `<session>.jsonl`, whose session id passed the
  writer's token check (letters, digits, `_` and `-`, at most 128). The same flags:
  `O_NOFOLLOW` fails a link in the file's place with ELOOP, never ENOENT, so a link is never
  retried; `O_NONBLOCK` fails a FIFO; `O_CREAT` makes a missing file with mode 0600. The
  regular-file check after the open stays.
- **The bound.** One retry, no loop and no wait: at most two opens per `_open_file`, so at
  most four per row with a rotation. No new path, no new file and no new error class: only
  `FileNotFoundError` retries, a second one drops the row as before, and the callers still
  swallow every error. A test pins each part: the same flags and descriptor, no third open,
  no retry after `PermissionError`.
- **Who can race the file.** The runs directory is `$HOME/.claude/shipgate/runs`, mode 0700.
  Only the user's own processes can make the file between the two opens, and they could
  write it before this change too.
- **The no-op path.** Unchanged. `pre_tool_use.py` imports `_runs` only after its settings
  walk finds `.claude/shipgate.json`; `post_tool_use.py` only after `likely_journaled()` and
  `find_project`. The 19 no-op pins (`TestPreToolUseNoOpPath`, `TestCommandGateReadsNoFile`,
  the inert-project classes, the no-`HOME` and the `db: null` tests) passed on 3.15.3 and
  3.9.6 before the edit.

## Deviations & notes

- **T003, second step.** One `expect` per input alone took the law from 4,387 ms to 2,265 ms
  idle, but with 4 suites at once it still timed out 6 of 12 runs: the 2,500 grids alone take
  about 1.9 s under the runner. One test per direction then gave 472 to 562 ms per test idle,
  and 0 failures in 60 test runs under the same load (slowest 1,509 ms).
- **T003, test of the test.** The new law ran on a copy of `diagram.ts` whose grid reports a
  width 1 too wide past 60 rows: it failed at run 10 and named each row,
  `TD row 0: 36 columns, the width is 37`.
- **T004.** `tsc` against the engine 2.1.346 set: 25 errors before, 0 after. Against the
  2.1.292 copy in the checkout: 0 before and 0 after. With the HUD's own `tsconfig.json` and
  the 2.1.346 set in place: 0.
- **T006.** The pushBoard law went from 2,340 ms to 178 ms idle. It ran on copies of
  `review.ts` with two planted faults: six rounds kept per stream, and a round number used
  again. It failed on each at run 3 and named each push. With both law fixes, 3 rounds of 4
  suites at once: 12 of 12 suites passed, the slowest test 1,966 ms.
- **T008.** The three T007 tests failed before the fix (1 open where 2 were due, 2 where 3
  were due) and pass after it on 3.15.3 and 3.9.6. The two-writer loop: 0 of 60 runs lost a
  row on each Python (before: 27 of 60 and 32 of 60). The 1000-line test: 30 of 30 runs
  passed on each Python.
- **T001, test of the test.** The new driver, on a hook that imports a module of its own dir
  with a warm bytecode cache under the prefix, still names that module's cache file as a
  stray: the mirror holds the standard library only.

---

# Build Plan

Tasks in dependency order. Each test is red before its fix.

- [x] T001 — Item 2: the fast-path audit drivers allow the stdlib's mirror under the bytecode cache prefix, with a `PYTHONPYCACHEPREFIX` case; the relative-`HOME` test turns off the interpreter's bytecode cache, with a relative `PYTHONPYCACHEPREFIX` — file(s): `shipgate/tests/test_hooks.py` — done when: the new cases fail before the fix on `python3`, and `/usr/bin/python3 -m unittest discover -s shipgate/tests -p 'test_hooks.py'` shows no `pre_tool_use` failure after it.
- [x] T002 — Item 3b: the open-order test asserts each URI's query — file(s): `shipgate/tests/test_codegraph.py` — done when: the test passes with a `TMPDIR` that holds `rw` (it failed before) and with the default one.
- [x] T003 — Item 3c: the grid law becomes one test per direction, with one `expect` per input — file(s): `shipgate-hud/tests/diagram.test.ts` — done when: `claude plugin test shipgate-hud` passes, and the law passes in 4 suites run at once (it timed out 4 of 4 before).
- [x] T004 — Item 1: the test band carries `isCollapsed` — file(s): `shipgate-hud/tests/world.ts` — done when: `tsc -p` shows 0 errors against the current engine declarations and against the copy in the checkout, each run naming its declarations.
- [x] T006 — Item 3c, the pushBoard law: one `expect` per input — file(s): `shipgate-hud/tests/review.test.ts` — done when: `claude plugin test shipgate-hud` passes, and the law passes in 4 suites run at once.
- [x] T005 — Item 3a, baseline: the no-op pins of the two hooks that import the writer pass before the hook edit — file(s): none — done when: the 19 pins pass on `python3` and on `/usr/bin/python3`.
- [x] T007 — Item 3a, red tests: a lost create race keeps the row with one more open (same flags and descriptor); a lost race after a rotation keeps the row; a second ENOENT makes no third open, and `PermissionError` makes no second — file(s): `shipgate/tests/test_hooks.py` — done when: the three tests fail on the unchanged writer.
- [x] T008 — Item 3a, the retry in `_open_file` — file(s): `shipgate/hooks/_runs.py` — done when: the T007 tests pass on both Pythons, the two-writer loop loses no row in 60 runs, and the no-op pins still pass.
- [x] T009 — Item 3a, the release: ADR 0032 amended, the CHANGELOG entry for 0.59.2, the version in both manifests — file(s): `shipgate/docs/adr/0032-the-bash-hooks-log-each-observed-run-by-session.md`, `shipgate/CHANGELOG.md`, `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` — done when: the manifest and prose tests pass, and a grep of the diff finds no private name.
- [x] T090 — Full checks: the three shipgate suite parts on `python3` and on `/usr/bin/python3`, the HUD's tests and `tsc`, the astrolabe suite, `claude plugin validate` for each touched plugin — file(s): none — done when: each run passes, or each failure is named with its cause.
- [x] T095 — Review: the review skill on the working tree, a ready verdict as the last event; no commit, no push — file(s): this worklog — done when: a verdict is recorded.

---

# Review

## Review round 1

The review workflow ran 3 lenses (correctness, simplicity+security, shape) on the Opus tier,
with refuters for BLOCKER and HIGH only. It found 11 findings: 4 above the confidence floor of
60, all LOW, so no refuter ran. A briefed security reviewer, with the criteria of the
built-in security review, read all 12 changed files and found nothing at confidence 8 or
more. Verdict: not ready, for four cheap fixes.

- F1 LOW `shipgate/tests/test_hooks.py:4936` — the command-gate fast-path test builds its subtests in a nested comprehension with a tuple unpack; nested loops read better, and each command keeps its own fresh environment, as before.
- F2 LOW `shipgate/hooks/_runs.py:170` — the retry repeats the `os.open` call, so a later edit could make the two opens differ; one local function makes both opens.
- F3 LOW `shipgate/tests/test_hooks.py:1346` — the two new stand-ins for `os.open` each write the test for an open of the session's file; one helper holds it.
- F4 LOW `shipgate/tests/test_hooks.py:110` — the label "no cache prefix" is wrong on Apple's `/usr/bin/python3`, which always has a prefix; the labels name what the test sets.
- F5 LOW `shipgate/hooks/_runs.py:161` — `_open_file` returns two parallel optionals, so a half-filled pair is a legal value; deferred, because the shape predates this change and the hook change stays at the retry.

### Rejected findings

- `shipgate-hud/tests/world.ts:16` (LOW 55): the comment says that 2.1.340 has `isCollapsed` with no evidence; the body of #144 reports 24 errors for that prop with the 2.1.340 declarations.
- `shipgate/tests/test_hooks.py:3404` (LOW 50): the relative-`HOME` test hides a write into the project on Apple's Python; that write is the interpreter's own bytecode cache, not a write of the hook, and a session always has an absolute `HOME` (listed as a follow-up).
- `shipgate/tests/test_hooks.py:91` (LOW 50): the standard library roots hold `site-packages`; the driver had these roots before this change, and the hooks import no third-party module.
- `shipgate-hud/tests/world.ts:14` (LOW 45): `BAND` has no type annotation; with one, the older declarations would refuse the new prop, and the missing annotation is what lets both declaration sets type-check.
- `shipgate/hooks/_runs.py:170` (LOW 25): three or more racing hooks could defeat one retry; 4 concurrent writers of 500 rows each lost no row in 40 runs on each Python (this location is F2's key too, and its state is `fixing`).

## Review round 2

The orchestrator re-reviewed the fix diff alone: 2 files and four small edits, so a new fan
would cost more than it finds. Each finding is closed on evidence at the cited place, and the
fix scope ran again.

- F1 LOW `shipgate/tests/test_hooks.py:4936` — fixed: two nested loops build the subtests, and each command still gets its own fresh environments.
- F2 LOW `shipgate/hooks/_runs.py:170` — fixed: the local function `open_it` makes both opens, so the retry cannot differ from the first open.
- F3 LOW `shipgate/tests/test_hooks.py:1346` — fixed: `opens_the_log` holds the test for the writer's open of the session's file, and both stand-ins call it; the stand-in now records the mode too, and the test pins flags, mode and descriptor.
- F4 LOW `shipgate/tests/test_hooks.py:110` — fixed: the cases are "the interpreter's own cache" and "PYTHONPYCACHEPREFIX".

What the fixes could break: the 41 writer tests and no-op pins passed on 3.15.3 and 3.9.6, and
the two-writer race lost no row in 40 runs on each Python.
