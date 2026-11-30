---
type: worklog
title: "Worklog: A suite-wide sandbox for shipgate's tests"
created: 2026-11-30
updated: 2026-11-30
tags:
  - worklog
  - shipgate
status: review
prd: "./test-sandbox.md"
related:
  - "../adr/0044-every-test-module-imports-the-sandbox-first.md"
---

# Worklog: A suite-wide sandbox for shipgate's tests

> Design + build plan companion to `./test-sandbox.md`.

---

# Design

## Approach

Option A of ADR 0044: a sandbox module, `shipgate/tests/_sandbox.py`, that each test module
imports as its first statement. At import it sets `HOME` and `CLAUDE_CONFIG_DIR` to a new
temporary directory and wraps `subprocess.Popen.__init__` with a check of the child's two
variables. `test_sandbox.py` pins the import line in every module and the guard's behaviour.

Options B (one run helper and a ban), C (`load_tests` or the first imported module) and D (a
change to the command line) are compared in ADR 0044.

## Files

| File | Change |
|---|---|
| `shipgate/tests/_sandbox.py` | new: the sandbox (FR-001, FR-002, FR-003, FR-005) |
| `shipgate/tests/test_sandbox.py` | new: the guard's tests and the import pin (FR-004) |
| `shipgate/tests/test_*.py` (35 modules) | one line: `import _sandbox  # noqa: F401` |
| `test_hooks.py`, `test_journal_runs.py`, `test_journal_screens.py` | the real-root module guards call `runs_root()` / `evidence_root()` through `_sandbox.inherited()` (FR-007) |
| `CLAUDE.md` | "Working here": the rule bullet now states the guard |

## Tests that drop `HOME` on purpose

`test_hooks.py` (the #81 no-root test) and `test_journal_gates.py` (`env(root=False)`) start
children with no `HOME`. FR-003 lets them start. The in-process `mock.patch.dict(...,
clear=True)` tests in `test_hooks.py`, `test_journal_runs.py` and `test_journal_screens.py`
start no process, so the wrapper never sees them.

## CLAUDE.md / impact-map compliance

- Test-only: no plugin code, hook, skill or eval file changes, so no version bump.
- The suite command stays `python3 -m unittest discover -s shipgate/tests`.
- `astrolabe/tests` starts no process and loads no hook module, so it stays out.

## Traceability

| Requirement | Task | Evidence |
|---|---|---|
| FR-001, FR-005 | T002 | `test_sandbox.py`: environment, inheriting child, removal at exit |
| FR-002, FR-003 | T002, T005 | `test_sandbox.py`: real path, tilde, bytes keys, unset/empty/relative |
| FR-004 | T001, T003 | `test_sandbox.py`: the pin over `test*.py` |
| FR-006 | T002, T005 | `test_sandbox.py` on Python 3.9.6 |
| FR-007 | T005, T006 | `test_sandbox.py`: the inherited values, the plugin rules under them, no root |
| SC-001..SC-004 | T001..T006 | verify-runs on the stream |

## Deviations & notes

- A run of `test_sandbox.py` on Apple's Python 3.9 left `relative/home/Library/Caches/...`
  in the repo root: the relative-HOME child ran in the repo root, and that Python writes its
  bytecode cache under `HOME`. The child now runs in a temporary directory, and the stray
  directory is gone.
- T001's red run cannot tick a box alone (the gate wants a passing run), so T001 ticked
  with T002's green run.
- Not #77 work, carried in this PR as its own commit on the user's ruling (2026-11-30,
  relayed by the lead): the four capture texts of #32. Texts 1 to 3 went into
  `.claude/skills/run-evals/SKILL.md` at their named anchors: the cost-cap paragraph after
  "Set `--max-cost-usd` on every run.", a new "Testing an older plugin version" section
  before "Running many cases", and the trace sentence after "Pass `--keep-temp` yourself to
  keep them." `shipgate/README.md` has no development section, so text 4 is a two-line
  bullet in the root `CLAUDE.md` "Working here" list. No Build Plan task covers them.

---

# Build Plan

- [x] **T001** — `test_sandbox.py`: the pin test and the guard tests (FR-001..FR-005). Verify: red before T002 (`_sandbox` does not exist, SC-001), green with T002.
- [x] **T002** — `_sandbox.py` (FR-001, FR-002, FR-003, FR-005, FR-006). Verify: `test_sandbox.py` passes except the pin test.
- [x] **T003** — the import line in each test module (FR-004). Verify: `test_sandbox.py` passes.
- [x] **T004** — `CLAUDE.md` "Working here": the guard in one sentence. Verify: the three slices pass (SC-002) and write 0 files into the inherited `HOME` and `CLAUDE_CONFIG_DIR` (SC-003); the private-name grep over the diff is empty (SC-004).
- [x] **T005** — review round 1 fixes: tilde values, every env entry, `INHERITED` for the real-root guards (FR-007), one `inside`, docs. Verify: `test_sandbox.py` red then green on 3.15 and 3.9; the three slices pass.
- [x] **T006** — review round 3 (the user's ruling on R2-1..R2-4): the real-root guards call `runs_root()` and `evidence_root()` under the inherited values; `INHERITED` and `SUBDIRS` read-only; own subTest labels. Verify: `test_sandbox.py` red then green on 3.15 and 3.9; the three slices pass.

---

# Review round 1

Workflow run `wf_15b86cd5-1e9`: lenses correctness, conventions+design, shape; 22 found,
15 survivors, 0 killed; 1 HIGH held its refuters, 14 reached the orchestrator unchallenged
and were checked by hand.

- F1 HIGH `shipgate/tests/_sandbox.py:39` — a `~` value passed as relative, and the child expands it to a real home; now refused.
- F2 MEDIUM `shipgate/tests/_sandbox.py:35` — the bytes-key fallback raised TypeError on `os.environ` when a variable was gone; `_check` now walks the entries.
- F3 MEDIUM `shipgate/tests/_sandbox.py:31` — one lookup per name missed a bytes key placed before the str key; every entry is checked.
- F4 MEDIUM `shipgate/tests/test_hooks.py:78` — the real-root module guards read the sandbox after the import; they now read `_sandbox.INHERITED`.
- F5 MEDIUM `shipgate/tests/test_hooks.py:76` — the same guards could not see a write to the real root; same fix as F4.
- F6 MEDIUM `shipgate/tests/test_sandbox.py:34` — the containment rule and `TEMP` had two definitions; the test imports them from `_sandbox`.
- F7 MEDIUM `CLAUDE.md:42` — the rule bullet still asked every test for its own directories; it now states the guard first.
- F8 LOW `shipgate/docs/adr/0044-every-test-module-imports-the-sandbox-first.md:?` — `## Options` renamed to the template's `## Alternatives considered`.
- F9 LOW `shipgate/docs/prd/test-sandbox.worklog.md:8` — the status `implement` is no worklog value; now `review`.
- F10 LOW `shipgate/docs/prd/test-sandbox.md:?` — FR-002 claimed grandchildren are checked; the wording now names the test process's own starts.
- F11 LOW `shipgate/docs/prd/test-sandbox.md:88` — A1 named an open item with no home; the PRD has an Open questions section.
- F12 LOW `shipgate/docs/prd/test-sandbox.worklog.md:?` — the worklog lacked the compliance, traceability and deviations sections; added.
- F13 LOW `shipgate/tests/test_sandbox.py:66` — the inheritance test split stdout on whitespace; it splits lines.
- F14 LOW `shipgate/tests/_sandbox.py:49` — parallel tuples joined by zip; one `SUBDIRS` mapping.
- F15 LOW `shipgate/tests/test_sandbox.py:41` — the pin globbed `test_*.py`, discovery takes `test*.py`; the pin globs `test*.py`.

## Rejected findings

- `shipgate/tests/_sandbox.py:23` (LOW 45): a `TMPDIR` at or above the real home is a machine misconfiguration that `tempfile` never produces by default, and on such a machine every test's scratch directory is under the home already.

# Review round 2

One `code-reviewer` (Opus) with all lenses on the whole working tree. F1..F15 confirmed fixed,
each on a line or a test that fails without its fix. New findings, open; the brief stops the
flow at a new MEDIUM after fixes:

- R2-1 MEDIUM `shipgate/tests/test_journal_screens.py:40` — `_ambient_root` expands a `~` value of the inherited `CLAUDE_CONFIG_DIR` against the sandbox `HOME`, so six modules' real-root guards would watch the sandbox; introduced by the F4/F5 fix.
- R2-2 LOW `shipgate/tests/test_hooks.py:76` — the real runs root is built by hand twice (`test_hooks.py:76`, `test_journal_runs.py:39`) and the evidence-root rule a third time, instead of calling `_common.runs_root()` and `evidence_root()` under the inherited environment.
- R2-3 LOW `shipgate/tests/_sandbox.py:24` — `INHERITED` and `SUBDIRS` are mutable dicts; a test could edit them after import.
- R2-4 LOW `shipgate/tests/test_sandbox.py:95` — two cases of the bytes-key test share one subTest label.

# Review round 3

The user's ruling on R2-1..R2-4 (relayed by the lead): fix by reuse. One `code-reviewer`
(Opus), correctness lens, on the round-3 fix diff only. R2-1..R2-4 confirmed fixed; R2-1 and
R2-3 on tests that fail without the fix. No new MEDIUM or higher. New LOW findings:

- R3-1 LOW `shipgate/tests/test_sandbox.py:152` — the `_old_files(None)` assertion passed without the None guard in a fresh checkout; `os.listdir` is now patched to fail inside that test.
- R3-2 LOW `shipgate/tests/test_sandbox.py:142` — `test_hooks._REAL_RUNS` equals the round-2 formula when `HOME` is absolute, so the test pins the change only for an unset or relative `HOME`; deferred.
- R3-3 LOW `shipgate/tests/_sandbox.py:54` — `inherited()` set the variables before its `try` and restored only `VARIABLES`; the set is inside the `try`, and the restore covers every key.
- R3-4 LOW `shipgate/tests/test_journal_runs.py:37` — the type hints said `str` where the guards now take None; `Optional[str]` in both modules.

## Rejected findings

- `shipgate/tests/test_sandbox.py:142` (LOW 80): deferred. Only a revert of the one line `_REAL_RUNS = _sandbox.inherited(_common.runs_root)` would slip past, and only on a machine with an absolute `HOME`, where the old formula gives the same path.

---

## What changed

- shipgate's test suite can no longer reach the developer's real Claude config directory or home: every test process runs with both pointed at a temporary directory.
- A process a test starts with `HOME` or `CLAUDE_CONFIG_DIR` set to a real path, or to a `~` value, fails the test before it starts.
- A new test module without `import _sandbox` as its first statement fails the suite.
