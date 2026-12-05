---
type: prd
title: "PRD: The review sends its reviewers on an Opus session"
created: 2026-12-05
updated: 2026-12-05
tags:
  - prd
  - shipgate
  - review
  - evals
status: clarified
issue: "#95 (https://github.com/worm2fed/pandora/issues/95); tracked in #37"
worklog: "./review-dispatch.worklog.md"
related:
  - ./shape-review.md
  - ./skill-diet.md
  - ./eval-measurement.md
  - ../adr/0037-a-shape-lens-reviews-the-type-surface-and-proposes-the-shape.md
  - ../adr/0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md
---

# PRD: The review sends its reviewers on an Opus session

> The `review` skill sends at least one fresh-context reviewer at every size of diff, and the
> shape finder as its own reviewer when the diff has type surface. An eval script grader
> checks the dispatch from the trace.

## Problem

The `review` skill exists so that a reviewer without the build context checks the change.
On an Opus session it often sends no reviewer. The orchestrator then reviews its own work,
which is the failure the skill exists to prevent. Opus is the session model of most of the
maintainer's flows.

The evidence is in the worklog's **Root cause** section. It comes from saved eval traces, at
no cost. In counts:

- 52 review runs have a trace: 22 Opus, 30 Fable, on 0.43.0, 0.44.0 and 0.47.2.
- Opus sent a reviewer in 11 of 22 runs, Fable in 27 of 30. On cases 45, 46 and 70 (2 to 5
  files, 44 to 62 lines): Opus 4 of 12, Fable 24 of 24.
- Opus sent a separate shape finder in 8 of 22 runs (7 of them on case 79). It folded the
  shape questions into its one reviewer in 2 more. Fable: separate 26 of 30, folded 1.
- 10 of 11 solo Opus runs say why in one sentence, and the reason is always the size of the
  diff: "I reviewed the change myself instead of sending it to reviewer subagents, because it
  is small". No run uses the words of Step 1's exemption ("trivial", "config line", "vetted
  shape").
- Opus ran `signals.py` in its first or second Bash call in 10 of 22 runs. Fable did in 30 of
  30. Opus runs with an early signals call sent a reviewer in 9 of 10; late or never, 2 of 12.
- 4 of 22 Opus runs cut the signals JSON with `head`. `type_surface` sits near the end (line
  155 of 171 on case 45), so the cut hid it. 0 of 30 Fable runs cut it.
- The graders judge the report, not the dispatch. All 10 graded solo Opus runs scored 1.00.

Two statements in the issue's comment are wrong. On 0.43.0 the run that scored 0.71 (run 3)
reviewed alone; the run that sent a reviewer (run 2) scored 1.00. And run 3's
`verdict-on-ac` did not fail on its answer: the judge skipped it at the cost ceiling.

## Goals & non-goals

**Goals**
- Every review sends at least one reviewer, on both session models, at every size of diff.
- The shape finder runs as its own reviewer whenever the signals say the diff has type
  surface.
- The eval suite sees a review with no reviewer, without a change to today's scores.

**Non-goals** (explicitly out of scope)
- The re-review rule of a fix round ("For a fix of a couple of files, the orchestrator may do
  the pass alone"). It stays as it is. It is a watch item of the paid check.
- A tighter bound for case 48's scored `scaled-fan` grader. A `min` above 0 needs a
  re-baseline with spend (a follow-up).
- An eval fixture for the `workflow` review path, Step 2's shape-text sentence and the graders
  of #117, and the asks in skill text of #110.
- The untracked `__pycache__` files that `type_surface.files` can list, and Claude Code's own
  advice against small subagent work.

## Users & stories

- As a maintainer who runs shipgate on Opus, I want every review to send a fresh reviewer so
  that my build context does not review my own change.
- As a maintainer who measures the skills, I want an eval grader that fails a review with no
  reviewer so that a 1.00 score cannot hide the skip.

## Functional requirements

- **FR-001** — The review sends at least one `code-reviewer` subagent at every size of diff,
  whatever the orchestrator's own read of the diff found. The skill holds no path that gates a
  review with no reviewer, on the `agents` path and on the `workflow` path.
- **FR-002** — When the signals give a `type_surface.value` other than `false`, the review
  sends the shape finder as its own reviewer, beside the reviewer that carries the other
  lenses, at every size of diff. The rule for a null or missing `type_surface` stays as it is.
- **FR-003** — Step 1's first action is the signals run over the diff. The orchestrator has
  the ranking and `type_surface` before it reads the diff itself. The text of that run moves
  to the top of Step 1 with every word kept.
- **FR-004** — `signals.py hotspots --diff --json` prints `type_surface` as the second key,
  after `ui`, and prints its `value` before its `files`. Its keys and values do not change.
  The other keys keep their order. The text output and the other commands do not change.
- **FR-005** — Each review eval case (45, 46, 70, 79) holds a script grader that fails a run
  with no reviewer, and a run with no separate shape finder. Its fail line names the check
  that failed. Case 48 holds the same grader with the reviewer check only: it is the
  small-diff guard, and its diff has type surface too, so the shape check is off there by
  design. The grader's result stays outside the score.
- **FR-006** — Case 48's scored `scaled-fan` grader allows 0 to 2 `Agent` calls. *Amended
  2026-12-05 (the lead's ruling after review round 1, open to the user's veto; it replaces the
  bound of 0 to 1):* case 48's diff changes a code file, so a run that follows the floor sends
  two reviewers, the all-lens one and the shape finder, and a `max` of 1 failed it. The
  saved rows sent 0 calls, so they keep their scores and need no re-baseline. The floor
  itself is the dispatch grader's job, outside the score.
- **FR-007** — The change ships as shipgate 0.50.0, with the version in the plugin manifest and
  the marketplace entry, and a changelog entry.
- **FR-008** — The size budget of `review` follows the skill's new size in the size test, in
  `skill-diet.md` SC-003 and in ADR 0041 §2, in the same change.

## Success criteria

- **SC-001** — The paid check `[spend, approved 2026-12-05, ceiling 6.00 USD]`: Opus only,
  cases 45 and 70, 3 runs each, on a frozen tree after the build, capped at the ceiling. The
  dispatch grader passes 6 of 6 runs. A run with no reviewer means a new design, not a retry.
  No Fable guard run.
- **SC-002** — Run on the saved traces at no cost, the dispatch grader gives this PRD's counts.
  On cases 45, 46, 70 and 79 the reviewer check fails 8 of 19 Opus runs and 0 of 27 Fable runs,
  and the shape check fails 11 of 19 Opus runs and 1 of 27 Fable runs. On case 48 the reviewer
  check fails 6 of 6 runs.
- **SC-003** — The grader's tests pass on synthetic traces for each outcome: no reviewer, one
  reviewer with no shape finder, one reviewer that carries the shape questions, a reviewer and a
  separate shape finder, the reviewer-only check of case 48, and a trace it cannot read.
- **SC-004** — On a test repository with type surface, the `hotspots --diff --json` output has
  `"type_surface"` on line 3 and its `value` on line 4. The parsed payload equals the payload
  before the change.
- **SC-005** — `review`'s `SKILL.md` holds no sentence that lets the orchestrator gate a review
  with no reviewer. A test pins the floor sentence and its shape-finder clause. A word count
  against `main` shows that the move kept every word, and the worklog lists each removed and
  added sentence.
- **SC-006** — The full shipgate test suite passes, and the size test holds `review` at the
  budget that `skill-diet.md` SC-003 and ADR 0041 §2 name.
- **SC-007** — The watch item: in the paid check's 6 runs, no report cites the re-review rule of
  a fix round as its reason to review alone. A citation opens a follow-up, not a fail.

## Constraints & assumptions

- Decided by the user on 2026-12-05, relayed by the lead (journal seq 5706 to 5708): F1 removes
  Step 1's exemption, adds the floor sentence and moves the signals run to the top of Step 1
  with every word kept. F2 says the separate shape finder again in the floor sentence. F5 is
  the paid check of SC-001.
- Decided by the lead on 2026-12-05, open to the user's veto (journal seq 5709 to 5711): F3 is
  FR-004, with its tests. F4 is FR-005 and FR-006. F6: #95 ships first and alone, as one PR,
  shipgate 0.50.0. No ADR unless the design departs from these.
- Scripts stay Python 3.9 compatible. Every test module imports `_sandbox` first (ADR 0044).
- A move of skill text keeps every word (the repo's CLAUDE.md). The worklog names each changed
  cross-reference.
- The repo is public: no private names, paths, sandbox ids or session ids in any file.
- Every text change is judged on both session models. The saved runs say what each model did
  with today's text; the paid check measures Opus only, by the user's choice.

## Assumptions (executive)

- [technical] [source: shipgate/evals/README.md, Script graders] How does one grader script know whether its case needs the shape check? → It reads its own case directory's name; a reviewer-only set names case 48, and the script is byte-identical in all five cases — the harness passes only the trace path.
- [technical] [source: the saved traces, 72 reviewer calls] What counts as a reviewer? → An `Agent` call whose `subagent_type` is `code-reviewer`, with or without a plugin prefix; a `Workflow` call with a non-empty `lenses` list counts one reviewer per lens — every saved reviewer call is an `Agent` call with `shipgate:code-reviewer`. *(Built differently, 2026-12-05: the grader reads `lensesRun` from a `Workflow` call's return and holds five anchors; see the worklog's Deviations & notes, review round 1, F6.)*
- [technical] [source: the saved traces; shipgate/skills/review/references/review-workflow.js] What makes a reviewer the shape finder? → Its prompt carries an anchor of the shape block (`Closed sets`, `One definition`, `illegal_state` or `shapeFinderBlock`); a separate finder is such a call beside at least one other reviewer, or `shape` in a `Workflow` call's lenses — this rule sorts the 72 saved calls as the hand count did. *(Built differently, 2026-12-05: the grader reads `lensesRun` from a `Workflow` call's return and holds five anchors; see the worklog's Deviations & notes, review round 1, F6.)*
- [technical] [source: shipgate/scripts/signals.py:1691-1694] Does the new key order change the output version? → No, `version` stays 1 — the keys and values do not change, as with `ui` under FR-025 of `eval-measurement.md`.
- [behaviour] [source: shipgate/skills/review/references/workflow-path.md:25-30] Does the floor change the `workflow` path? → No text change there — it already names at least one lens, and `shape` when `type_surface.value` is not `false`; the removed exemption was its only no-reviewer path.
- [domain] [source: shipgate/skills/feature/SKILL.md, Scale ceremony to the change] Does the floor reach a one-line fix in the flow? → No — the flow sends a one-line fix to `verify`, not to review; only an explicit review ask reaches the floor.
- [technical] [source: shipgate/evals/README.md, Script graders] Does the dispatch grader enter the score? → No — `script-graders.json` sits beside the score (ADR 0016), so today's rows keep their scores.
- [technical] [no source found in test_prose.py, skill-diet.md and ADR 0041] What is the new size budget of `review`? → The line and character counts measured after the edit — the budget holds the skill at its size, as the diet did.
