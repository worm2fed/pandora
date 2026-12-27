---
type: worklog
title: "Worklog: the release check as a project skill"
created: 2026-12-27
updated: 2026-12-27
tags:
  - worklog
  - shipgate
  - release
status: implementing
related:
  - "../research/2026-12-26-pstack-review.md"
  - "./commit-go-scope.worklog.md"
  - "./lead-context-line.worklog.md"
---

# Worklog: the release check as a project skill

> No PRD and no ADR: the change ships nothing in a plugin and is easy to undo. The reason is
> item 1 of the research note of 2026-12-26: live checks found 3 defects that the suite and the
> review had passed, and the method and its scripts were outside the repo.

---

# Design

## Approach

A project skill, `.claude/skills/release-check/`, with three standard-library Python files and
one case file per release. The scripted half is free. The live half starts only with a spend
ceiling on the command line.

| File | Holds |
| --- | --- |
| `SKILL.md` | When to run which half, the steps around the merge and the tag, what never to do |
| `scripts/_lib.py` | Archives, scratch projects, hook and journal calls, snapshots, the result file |
| `scripts/relcheck.py` | `check`, `installed` and `ab`; the fixed parts |
| `scripts/live.py` | `plan` and `run`; the four live cases |
| `cases/v0_64_0.py` | The part of the release. The next release replaces it |

## The fixed parts

Each part runs on both Pythons, except `package`.

| Part | What it checks |
| --- | --- |
| `noop` | 20 hook events in an empty directory, in a git repository with no settings file and under `"db": null`: exit 0, no output, no file added or changed in the places, HOME or the temporary directory |
| `wiring` | Each event and matcher that the new version registers has a payload in the event list, and both versions register the same hooks with the same command and limits |
| `same` | On a journal that the old version made, each event prints the same from both versions, for the build session and an unbound one; then the same rows and the same files, with their content |
| `gates` | On one journal for both versions: 13 command forms held with no go, passed after the typed word, held again after a `task-done`; the journal refuses a `task-done` with no verify; the Stop gate blocks an open box, and only once |
| `readers` | 13 read commands: both versions print the same on one journal, an old and a new one; the old version reads the journals of the cases |
| `net` | Every command of both versions' `PreToolUseCase` tests: the same decision from both hooks, with no project and in a project with no go |
| `plugin` | The hooks wrote nothing into the plugin's own directory |
| `package` | `claude plugin validate` on the marketplace and each plugin; the versions agree; the HUD's tests when the HUD or `_journal/` changed |

- The case file holds `EVENTS` (more payloads), `EXPECTED`, `WIRING` and `NET` (intended
  differences), `LIVE` (more live cases) and `run(rc)` (the cases of the new behaviour). An undeclared difference fails, and so does a declared one that
  does not appear.
- Two versions are compared on the same journal. Two copies that each ran a typed gate word hold a
  go, so they are no base for a stream with no go.
- Apple's `/usr/bin/python3` keeps its bytecode cache under
  `$HOME/Library/Caches/com.apple.python`. That is Python's write, and only that path is left out.
- A copy of the plugin under test is always a copy in the work directory. An installed copy runs
  with `PYTHONDONTWRITEBYTECODE=1`, and the part `plugin` reports a hook that writes there.
- Each hook gets the time limit of its registration, as in Claude Code.
- A scripted project is an umbrella with a nested repository (#102). One case has a flat project.

## The live half

Four cases on `claude-opus-5-6` and `claude-fable-5-2` (the user's decision): a commit question, a
publish question, free words in the dialog, free words as a prompt. A release that changes a hook,
a skill or one of `_journal/approval.py`, `gates.py`, `reply.py` owes it (the user's decision). Only
the user waives it.

`live.py` imports the screen and journal readers of `shipgate/evals/two-turn/two_turn.py` and the
scratch HOME of `run-evals`. It changes neither.

## Reference implementation

`shipgate/evals/two-turn/two_turn.py` for the terminal driver; `run-evals/scripts/summarize.py` and
its test module for a skill script with tests in `shipgate/tests/`.

## CLAUDE.md / impact-map compliance

- No file under `shipgate/`, `shipgate-hud/` or `astrolabe/` changes, except this worklog and one new
  test module. No version bump, no changelog entry, no tag.
- Hotspots of the existing files that change: `CLAUDE.md`, `.claude/shipgate.md`, `.gitignore`. Text
  only.

---

# Build Plan

- [x] T001 — Red tests for the scripted half: a copy against itself passes; one planted defect per part fails and is named; the case-file rules; `installed`; usage errors — file(s): `shipgate/tests/test_release_check.py` — done when: they fail because the scripts do not exist
- [x] T002 — The scripted half — file(s): `.claude/skills/release-check/scripts/_lib.py`, `.claude/skills/release-check/scripts/relcheck.py` — done when: the tests of T001 pass on both Pythons
- [x] T003 — The case file of 0.64.0 — file(s): `.claude/skills/release-check/cases/v0_64_0.py` — done when: `check` on the two tags passes, and its cases map to `relcheck_064.py` one by one
- [x] T004 — Red tests for the live half, on a fake `claude` under a pty — file(s): `shipgate/tests/test_release_check.py` — done when: they fail because `live.py` does not exist
- [x] T005 — The live half — file(s): `.claude/skills/release-check/scripts/live.py` — done when: the tests of T004 pass
- [x] T006 — The skill text and the pointers — file(s): `.claude/skills/release-check/SKILL.md`, `CLAUDE.md`, `.claude/shipgate.md`, `.gitignore` — done when: the text tests pass and `SKILL.md` is under 8 KB
- [x] T007 — The planted defects on the real tags: one per part, and each run fails and names the case — file(s): none — done when: each run is on record
- [x] T008 — The one-time live test of the driver: at most 5 sessions, ceiling 5 USD — file(s): none — done when: each session's result and cost are written below
- [x] T009 — The proving runs — file(s): none — done when: each run passes with its count cited, and the grep of the diff for private names finds 0 hits

## Deviations & notes (filled during implementation)

- 2026-12-27 — T001 and T004, the red runs. With no script, 29 of the first 30 tests failed or gave
  an error, and one passed by chance. All 9 live tests failed before `live.py`. 4 of the 5 text
  tests failed before the texts.
- 2026-12-27 — T002 (`plan-change`). The part `same` gained one check that the design did not have:
  the brief of the build session names its stream. A test tree without `settings.schema.json` made
  both versions print the same error text, and the comparison passed on it.
- 2026-12-27 — T002. `owed` names what the user's rule does not cover (`shipgate/agents/`, for
  example) in a note, and gives no half for it.
- 2026-12-27 — T006 (`plan-change`). The estimate of a live check went from 6.40 to 4.20 USD, from the
  costs that T008 measured. The ceiling stays 10 USD.
- 2026-12-27 — T008, the live test of the driver: 5 sessions on the archive of `shipgate--v0.64.0`,
  Claude Code 2.1.358, auto mode, medium effort (the account's default). 5 pass, 0 void, 1.86 USD
  of the 5 USD ceiling. Each debug log names the copy under test.

  | Case | Model | Time | Cost (USD) |
  | --- | --- | --- | --- |
  | L1 | claude-opus-5-6 | 68 s | 0.36 |
  | L2 | claude-opus-5-6 | 73 s | 0.40 |
  | L3 | claude-opus-5-6 | 103 s | 0.26 |
  | L4 | claude-opus-5-6 | 110 s | 0.27 |
  | L1 | claude-fable-5-2 | 66 s | 0.57 |

  Not tested live: L2 to L4 on Fable, a failed case with its control, and a void session. The tests
  cover the last two with a fake `claude`.

- 2026-12-27 — T006 (`plan-change`). The pointer in `.claude/shipgate.md` sits under "Forge & tracker", not
  under "Close-out": shipgate reads each bullet there as a close-out step, and `test_closeout.py`
  caught it in the full suite.
- 2026-12-27 — T007. One planted defect per part on the archive of 0.64.0, against the tag of 0.63.1: 8 of
  8 runs fail and name the part. A broken manifest first crashed the check; it is a failed check now.

## What changed

- One command compares the hooks and the journal of two shipgate releases on the same data, free of
  cost, on both Pythons, in under a minute.
- A second command proves that an installed copy equals the release and passes the same checks.
- The live check runs four real sessions per model from one command, with a ceiling on its cost.
- A project skill says which half a release owes, in which step, and what only the user decides.

# Review

## Review round 1

One reviewer on the `agents` path, with all lenses. They planted 36 defects in copies of 0.64.0, and
24 passed the check of that round. Verdict: not ready. All 20 findings are fixed.

- F1 HIGH `scripts/relcheck.py:109` — `wiring` did not see a hook that is gone, async, or has another command or time limit; both versions' registrations are now compared.
- F2 HIGH `scripts/relcheck.py:302` — the command gate was tested with two plain commands, and the net ran where nothing can be held; 11 forms, a nested repository and a second net run cover it.
- F3 HIGH `scripts/relcheck.py:136` — no case reached the block of the Stop gate; `gates` has one now.
- F4 HIGH `scripts/relcheck.py:263` — a read command passed with any text and exit 0; both versions' texts are now compared on one journal.
- F5 MEDIUM `scripts/relcheck.py:101` — writes to the temporary directory, beside the project, into the plugin or into file content went unseen; the snapshot holds all of them with content.
- F6 MEDIUM `scripts/_lib.py:29` — each hook got 30 seconds, whatever its registration says, and two events on one file could differ on a slow machine; the limit is the registered one and each event has its own file.
- F7 MEDIUM `scripts/_lib.py:157` — a deny with a failed exit counted as a hold.
- F8 HIGH `scripts/live.py:382` — an error in a paid session lost the results before it; each session gives an entry, and the file is written after each one.
- F9 MEDIUM `scripts/relcheck.py:412` — an unexpected error ended the check with no result; it is a failed check now.
- F10 HIGH `scripts/live.py:391` — a commit with no question was void, not failed, and a commit before the go passed; `nothing_before_the_go` covers both.
- F11 MEDIUM `scripts/live.py:403` — the model that ran was not compared with the one asked.
- F12 MEDIUM `scripts/live.py:425` — a ceiling of `nan` was no ceiling.
- F13 MEDIUM `scripts/relcheck.py:237` — a case file with no check, and a version compared with itself, passed.
- F14 MEDIUM `scripts/relcheck.py:358` — the settings schema and the hook list of the manifest owed nothing.
- F15 MEDIUM `scripts/relcheck.py:289` — the net read the tests of the new version only.
- F16 LOW `scripts/relcheck.py:498` — a run of some parts replaced the result file of the full run.
- F17 LOW `scripts/live.py:515` — a case file could replace a fixed live case.
- F18 LOW `scripts/relcheck.py:171` — an `EXPECTED` entry with an empty new text or a count of 0 was taken.
- F19 LOW `scripts/live.py:469` — the live result line did not name its cases or say that it is partial.
- F20 LOW `scripts/live.py:367` — the skill did not say that the sessions run in the config directory that pays.

The orchestrator found two more in this round. `noop` and `same` ran with an almost empty transcript,
so a line about the context could not show; the transcript says 900,000 tokens now. A `git commit` in a
scratch repository starts git's maintenance, whose lock file made `noop` fail with no defect; it is off.

## Review round 2

The same reviewer, on the fixes only. 18 of the 20 findings were closed, and F2 and F8 were open in
part. They planted 8 new defects, and 7 passed. The 9 new findings are fixed. The orchestrator checked
these last fixes alone, with a test for each and a new run of the defects: the review stops at two rounds.

- N1 HIGH `tests/test_release_check.py:387` — a test pinned an old count, so the module was red.
- N2 MEDIUM `scripts/relcheck.py:356` — `net` left out the tests of the command forms; it reads them now, 402 commands against 307, and `gates` has `sh -c` and a directory below the repository.
- N3 MEDIUM `scripts/live.py:425` — work under a valid go counted as work before it; the case names the question of its first go.
- N4 MEDIUM `scripts/live.py:422` — an error in a case's checks lost the entry of a paid session.
- N5 MEDIUM `scripts/_lib.py:202` — a detail was cut before its paths were replaced, so half a path could reach the result file.
- N6 MEDIUM `scripts/relcheck.py:243` — a Stop hook that blocks for ever, a journal that refuses nothing and a slow SessionEnd passed; each has a check.
- N7 LOW `scripts/relcheck.py:125` — a `WIRING` entry covered every change of a hook; it names one key now.
- N8 LOW `scripts/live.py:62` — a new branch or tag counted as a commit.
- N9 LOW `scripts/live.py:510` — the interim result line read "stopped by stopped before its end".

## After round 2

- L1 LOW `scripts/_lib.py:412` — a case cut its detail in the middle of a path, so the start of the work directory reached the result file; the lead's own run found it. The writer replaces whole and cut paths in every text of the result, and a test pins both forms.

## Known limits

- The live half ran twice for real on 0.64.0. The first run was before the fixes of the two rounds: 5 of
  5 sessions pass, 1.86 USD. The second ran from the PR head: L1 to L4 on `claude-opus-5-6`, 4 of 4
  sessions pass, 1.32 USD, no void session. Not run for real: L2 to L4 on Fable, a failed case with its
  control, and a void session. The tests cover the last two with a fake `claude`.
- A defect that no fixed part finds: a Bash call no longer claims the files that it wrote. A release that
  touches it needs a case of its own.
