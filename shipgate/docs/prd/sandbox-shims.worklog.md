---
type: worklog
title: "Worklog: The test sandbox pins the suite's interpreters (#118)"
created: 2026-12-04
updated: 2026-12-04
tags:
  - worklog
  - shipgate
status: review
prd: "./test-sandbox.md"
related:
  - "../adr/0044-every-test-module-imports-the-sandbox-first.md"
---

# Worklog: The test sandbox pins the suite's interpreters (#118)

> Bug fix on the test sandbox of `./test-sandbox.md` (#77, ADR 0044). Test code and docs
> only: no plugin behaviour changes, no version bump.

---

# Root cause

## Observed vs expected

- Expected: `python3 -m unittest discover -s shipgate/tests` passes from a developer shell,
  whether `python3` and `node` on `PATH` are version-manager shims or real binaries.
- Observed: in a shell where they are mise shims, every test that starts `python3` or `node`
  by name fails. A shim started with a `HOME` that is not the inherited one cannot find its
  trust state and exits 1:

  ```
  mise ERROR Config files in <home>/.config/mise/config.toml are not trusted.
  ```

## Reproduction

- A fake shim reproduces it in any shell: a directory first on `PATH` with a `python3` and a
  `node` script. Each script exits 1 with a message when `HOME` is not the value baked in at
  creation, and `exec`s the real binary otherwise. The real mise shims fail the same way
  under a temporary `HOME`.
- With the fake shims first on `PATH`, on `main` at e63afe8:

  | module | result |
  |---|---|
  | `test_probe.py` | 10 failures, 1 error |
  | `test_workflow_scripts.py` | 66 failures |
  | `test_evalrun.py` | 100 failures, 3 errors |
  | `test_sandbox.py` | OK |

- Environment: macOS, Python 3.15.2 and node 26.13.1 from Homebrew, mise 2026.11.15.

## Cause and provenance

- A child process looks up `python3` and `node` on `PATH`. When the first match is a shim,
  the shim reads its state under `HOME`. Under any `HOME` other than the inherited one, it
  exits 1.
- Two entry points share the cause:
  - `7c5f784` (#77, the sandbox) sets `HOME` for the whole test process. Every child that
    inherits the environment gets the sandbox `HOME`. `test_workflow_scripts.py` passes with
    the fake shims at `7c5f784^` and fails 66 tests at `7c5f784`.
  - `test_probe.py` and `test_evalrun.py` give their children their own temporary `HOME`.
    They already failed with the fake shims at `7c5f784^` (19 failures; 80 failures and
    28 errors). The sandbox did not start that; it only made it the common case.
- Why it slipped through: no test ran the suite with a shim first on `PATH`, and the
  sessions that ran the suite had real binaries first on `PATH`.

---

# Design

## Approach

`_sandbox` pins the interpreters the suite starts by name. At import, while the inherited
`HOME` is still set, it resolves each one to its real binary. It writes a small `exec`
wrapper per interpreter into `<sandbox root>/bin` and puts that directory first on `PATH`.

- `python3` resolves to `sys.executable`: the interpreter that runs the suite. No process
  start is needed.
- `node` resolves through `PATH` with `node -p process.execPath`, run with the inherited
  environment before the sandbox takes effect. A shim answers it with its real binary. A
  missing `node`, a failed start, a timeout or an empty answer pins nothing, so a missing
  `node` stays a skip, as today.
- Every test that sets its own `PATH` builds it from `os.environ["PATH"]`
  (`test_probe.py:380`, `test_evalrun.py:182`, `test_codegraph.py`, `test_signals.py`), so
  the pin reaches the children that get their own `HOME` too.
- The other tools the suite starts by name (`git`, `bash`, `sh`, `ps`, `rm`) are system
  tools, not version-manager shims. `gh` and `claude` are stubs in the tests that run them.

## Options

- **A. A pin directory of `exec` wrappers (chosen).** Only the two names change. A wrapper
  keeps a virtual environment: a venv's `python3` run through the wrapper reports the venv
  as `sys.prefix`.
- **B. Put each interpreter's directory first on `PATH` (rejected).** It moves every sibling
  of the interpreter forward too. With `/usr/bin/node` on Linux, all of `/usr/bin` would
  shadow `/usr/local/bin`. It also interacts with the tests that drop `PATH` entries holding
  `claude` or `codegraph` (`test_evalrun.py:137`, `test_signals.py:76`).
- **C. A symlink per interpreter (rejected).** A symlink to a venv's `python3` loses the
  venv: measured `sys.prefix` was the base install, not the venv.
- **D. Hand the child the version manager's own state, such as mise's trust and data
  variables (rejected).** It ties the suite to one version manager.

---

# Build Plan

- [x] T001 — tests first: a child that imports the sandbox, with the fake shims first on
  `PATH`, starts `python3 -c` and `node -e` by name and they succeed; the pin directory
  holds only the pinned names — file(s): `shipgate/tests/test_sandbox.py` — done when: red
  on the unfixed sandbox, for the shim reason.
- [x] T002 — the sandbox pins `python3` and `node` — file(s): `shipgate/tests/_sandbox.py`
  — done when: T001 green; `test_probe.py`, `test_workflow_scripts.py`, `test_evalrun.py`
  and `test_sandbox.py` pass with the fake shims first on `PATH`.
- [x] T003 — ADR 0044 gains a section on the pin; CLAUDE.md's sandbox bullet names it —
  file(s): `shipgate/docs/adr/0044-every-test-module-imports-the-sandbox-first.md`,
  `CLAUDE.md` — done when: the text matches the code.
- [x] T004 — the full suite passes as the three normal slices — file(s): none — done when:
  three green runs.

---

# Deviations

- 2026-12-04 — T001's first pass `verify-run` (seq 5544) cited a run that shared its Bash
  call with the edit script, so the run log matched the red run and stored it as
  contradicted. A fresh run alone (seq 5549) backs `task-done` T001.
- 2026-12-04 — review round 1 removed the ledger line of this stream: CLAUDE.md and the
  ADR 0044 amendment already hold the learning, and a promoted entry leaves the ledger.
- 2026-12-04 — three doc texts owed from the captures of #87 and #104, outside the Build
  Plan, for a separate commit:
  - `.claude/skills/run-evals/SKILL.md`, "Cost": the `--max-cost-usd` paragraph is replaced.
    The harness checks the cap before each run and skips all paid graders of a run that ends
    over it, so the cap goes at the ceiling (#87 worklog, "T059 and T060, the measurement").
  - Same section: a new paragraph says one baseline row needs one 3-run results dir. The
    capture said `--min-runs 3` refuses a short dir; `compare.py` ignores it
    (`load_results`), so the text says "ignores".
  - Same section: the kept-set sums now come from the evals README's cost table on `main`:
    26 kept cases; bare arm 16.07 USD on Opus (24 cases) and 33.98 on Fable (25), with arm
    32.23 (25) and 68.92 (26). 53 has no Opus run and 79 no bare run. The paragraph's date
    and harness range now match the README's heading, because the sums use its 2026-12-04
    cells.
  - `shipgate/docs/adr/0032-*.md`, Consequences: capture-104's result sentence is appended
    to the bullet on Workflow agents and resumed sessions.

---

## What changed

- The shipgate test suite now passes from a shell whose `python3` and `node` are mise-style shims.
- The test sandbox pins `python3` and `node` to their real binaries, and ADR 0044 records it.
- The run-evals skill gives the right `--max-cost-usd` rule and the 26-case kept-set sums.

## Review round 1

Workflow run `wf_20031bf5-e32`: lenses correctness, conventions+design and shape; 20 found,
19 after dedupe, 10 survivors over the floor, 0 refuters (no BLOCKER or HIGH), 9 below the
floor.

- F1 MEDIUM `tests/test_sandbox.py:260` — the node tests asked `shutil.which` and not the
  owner `_sandbox.PINNED`; fixed: both read `PINNED`.
- F2 MEDIUM `0044-every-test-module-imports-the-sandbox-first.md:12` — the frontmatter
  `issue:` did not name #118; fixed.
- F3 MEDIUM `run-evals/SKILL.md:186` — the cap paragraph contradicted itself on the last run;
  fixed, with the below-floor items at lines 187, 190 and 191 (worst case is one run's cost;
  a bare and a none dir pair; `--min-runs` counts runs).
- F4 MEDIUM `tests/_sandbox.py:101` — the `node` probe runs with the real `HOME` before the
  check exists; fixed: the probe drops `CLAUDE_CONFIG_DIR`, and the docstring and decision 6
  name the exception and FR-002's scope.
- F5 MEDIUM `docs/ledger.md:5` — the ledger line was promoted at birth; fixed: removed.
- F6 LOW `tests/_sandbox.py:94` — `real_binary` accepted a directory; fixed with
  `os.path.isfile`, and an undecodable answer now pins nothing (below-floor item at line 91).
- F7 LOW `0032-the-bash-hooks-log-each-observed-run-by-session.md:5` — `updated:` was old;
  fixed.
- F8 LOW `0044-every-test-module-imports-the-sandbox-first.md:115` — decision 7 claimed every
  test builds its own `PATH` from `os.environ`; fixed: it names the tests that start the
  interpreters by name, and CLAUDE.md says the same.
- F9 LOW `0044-every-test-module-imports-the-sandbox-first.md:13` — `related:` lacked this
  worklog; fixed.

### Rejected findings

- `tests/test_workflow_scripts.py:23` (LOW 60): pre-existing; a `node` on `PATH` that fails
  makes those tests fail with node's own message, which is the clear message the issue asks
  for, so a silent skip would hide a broken environment.
- `run-evals/SKILL.md:176` (LOW 45): case 79 joined the kept set in a data-only commit with
  no version bump, so "since #87" is the only accurate date.

