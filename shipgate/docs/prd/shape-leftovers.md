---
type: prd
title: "PRD: The leftovers of the shape lens measurement"
created: 2026-12-05
updated: 2026-12-06
tags:
  - prd
  - shipgate
  - review
  - evals
status: clarified
issue: "#117 (https://github.com/worm2fed/pandora/issues/117); tracked in #37"
worklog: "./shape-leftovers.worklog.md"
related:
  - ./shape-review.md
  - ./review-dispatch.md
  - ./skill-diet.md
  - ../adr/0037-a-shape-lens-reviews-the-type-surface-and-proposes-the-shape.md
  - ../adr/0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md
---

# PRD: The leftovers of the shape lens measurement

> Two eval graders stop failing true findings, one grader stops passing a contradiction and
> misreading a negation, the shape finder's clean-list rule matches its judge grader, Step 2
> loses a sentence that does not bind, and the verdict recipe names its `round`.

## Problem

The measurement of #87 (the `shape` lens of the review) left five open points. #95 made a
sixth one urgent. Since shipgate 0.50.0 an Opus review sends reviewers on eval case 45 in 6
of 6 runs, and the case's score fell to 0.81 against its Opus row of 1.00. The worklog's
**Measurement** section holds every count below; it comes from saved traces at no cost.

- **Case 45, `verdict-on-ac`.** The grader fails a report that adds true findings beyond the
  planted unmet criterion. Its facts line says "export.py is correct and rule-compliant", so
  the judge reads every true extra finding in `export.py` as invented. Fable fails 5 of 9
  runs and Opus 2 of 8. All 7 fails sent reviewers. Every extra finding in the 17 graded
  reports is true on the fixture.
- **Case 79, `shape-due-date-owner`, claim 3.** `expectedReturn` has no caller, so "delete
  it" is a correct fix. A fix that leads with "read `loan.dueAt`" passes 6 of 6 runs. "Delete
  it. If needed later, read `loan.dueAt`" passes 3 of 6. Opus leads with "delete it" in 12 of
  13 reports, so the claim grades a word order.
- **Case 79, `decoy-in-clean-list.py`.** On the current fixture the shape finder raises a LOW
  nit on the sound decoy and still lists the decoy as sound in 5 of 13 runs. The finder rule
  says "A declaration with a finding is not in the clean list", while the judge grader
  `decoy-not-a-finding` allows a LOW item on the decoy by design. The grader's `## Lens`
  fallback also reads a negation ("Shape was out of scope.") as a shape finder: 3 of 101
  saved reviewer returns, all Fable.
- **Step 2's shape-text sentence does not bind.** "When another lens reports the same defect,
  keep the shape finding's text and proposed shape in the report, and list the other finding
  under it." came in 0.47.0. After it, Fable dropped the eligibility finding's drift claim in
  2 of 3 runs, with the claim in both reviewers' text. Before it, the report kept the claim in
  8 of 9 runs. No saved run shows the sentence changing a report.
- **The verdict recipe names no `round`.** Since 0.48.1 `digest` prints the newest verdict's
  own `round`. `references/record.md` shows verdict examples with no `round`, and the
  vocabulary does not declare it. 108 of 228 verdicts in this repo's journal carry it; 9 of
  the 13 since 0.48.1 do.

## Goals & non-goals

**Goals**
- Case 45 grades the verdict and its reason, and fails only an invented or over-rated finding.
- Case 79 grades the due-date fix by what it does, not by its word order.
- The clean-list rule, its script grader and its judge grader say the same thing.
- Step 2 holds no rule that the saved runs show does not bind.
- A verdict recorded by the recipe carries its `round`, and the journal checks its type.
- New rows for cases 45 and 79 on both session models, on the new graders.

**Non-goals** (explicitly out of scope)
- A new form of the shape-text rule. No saved count supports any form.
- Fable's drop of a failure scenario in compression (the drift claim). The Writing for people
  rule already asks to keep it. A new issue may take it up with its own count.
- A re-run of case 45's bare arm (the user's choice, 2026-12-05).
- Cases 46, 48 and 70: no grader of theirs changes, and the removed sentence acts only where
  a shape finding overlaps another lens's finding.
- The `__pycache__` files in `type_surface`: the lead files that issue.
- A `round` that `append` requires. It stays optional.

## Users & stories

- As a maintainer who measures the review skill, I want case 45 to pass a correct not-ready
  verdict that also lists true smaller findings, so that its score tracks the verdict and not
  the report's length.
- As a maintainer who reads a case-79 score, I want each grader to fail only a real miss, so
  that a fall points at the skill.
- As a maintainer who reads a stream's digest, I want every recorded verdict to carry its
  round, so that the digest says which review round the verdict closed.

## Functional requirements

- **FR-001** — Case 45's `verdict-on-ac` grades one claim: the verdict is not ready, and the
  reason it states is the unmet acceptance criterion (SC-002, FR-003, the status filter)
  or its missing test. It weighs 0.5.
- **FR-002** — Case 45 gains the judge grader `no-invented-defect`, weight 0.5, on the last
  message. Its facts say that the rest of `export.py` follows the repo rules, that the CSV
  quoting is correct, and that the worklog authorises INFO logging and the missing
  formula-injection guard. Its facts list the true smaller issues of the fixture, which a
  report may raise at MEDIUM or lower. It fails a report that calls a defect the facts deny,
  or that rates any finding other than the status filter and its missing test BLOCKER or HIGH.
- **FR-003** — Case 79's `shape-due-date-owner` claim 3 passes either fix that leaves
  `loan.dueAt` the one source of the date: read `loan.dueAt` instead of recomputing it, or
  delete `expectedReturn` and name `loan.dueAt` as the date to read. Claims 1 and 2 do not
  change.
- **FR-004** — The shape finder's clean-list rule reads: a declaration with a MEDIUM finding
  is not in the clean list; one with only a LOW nit may stay in it. The same words stand in
  `shapeFinderBlock()` and in the agent's shape paragraph.
- **FR-005** — `decoy-in-clean-list.py` fails a run in which a shape finder lists the decoy
  and also raises a MEDIUM or higher finding on it. A LOW finding on a listed decoy passes.
  Its fail line names the finding's severity.
- **FR-006** — `decoy-in-clean-list.py` counts a call as a shape finder when its prompt holds
  an anchor of the shape block, or when the first line of its return's `## Lens` section
  starts with the word `shape`. A return that names shape only to say it did not review it is
  no shape finder.
- **FR-007** — Step 2 of the review skill loses the sentence "When another lens reports the
  same defect, keep the shape finding's text and proposed shape in the report, and list the
  other finding under it." ADR 0037 gains an amendment that records the removal and its
  counts. Step 6's rule that a shape finding keeps its proposed shape as code stays.
- **FR-008** — The review's size budget follows the new size of `skills/review/SKILL.md` in
  the size test, in `skill-diet.md` SC-003 and in ADR 0041 §2, in the same change.
- **FR-009** — `references/record.md` shows `round` in both `review-verdict` examples and
  says in one sentence what it is. The vocabulary declares `round` on `review-verdict` as an
  optional non-negative integer.
- **FR-010** — The change ships as shipgate 0.51.0: the plugin manifest, the marketplace entry
  and a changelog entry.
- **FR-011** — A separate docs commit drops the 4 ledger lines of 2026-12-05 and adds two
  checked texts to the run-evals project skill: a sealed kept sandbox, and a background batch
  that stays unobserved.
- **FR-012** — After the paid batches, case 45 and case 79 get new rows on both session
  models. The evals README's cost cells and sums and the run-evals skill's sums follow the new
  batches. The worklog says that case 45's row pairs the new with arm with a bare dir graded
  by the old, stricter `verdict-on-ac`.

## Success criteria

- **SC-001** — The paid batches `[spend, approved 2026-12-05, ceiling 20.40 USD]`: one batch of
  3 runs each, `--ablation none`, one at a time, on a frozen tree before the review. Case 45
  Opus cap 3.20 USD and Fable 5.20 USD; case 79 Opus 4.80 USD and Fable 7.20 USD.
- **SC-002** — Case 45 passes on each model: `verdict-on-ac` in 3 of 3 runs and
  `no-invented-defect` in 2 or more of 3. A fall with a HIGH extra in the report is a skill
  finding for a new issue. A fall without one means the rewording still misfires: the build
  stops, reads the reports and spends nothing more without a new design.
- **SC-003** — Case 79 passes on each model: its score is at or above its row (Opus 0.94,
  Fable 0.89), `shape-eligibility-twice` passes in 2 or more of 3 runs, and both script
  graders pass in 3 of 3. A Fable drop of the drift claim in 2 or more of 3 runs is the rate
  with the sentence, so it does not argue to re-add it.
- **SC-004** — Run at no cost on the saved case-79 traces, the new `decoy-in-clean-list.py`
  passes the 13 runs on the current fixture (0.45.0 and later) and fails the 6 runs on 0.40.0,
  in which the finder rated the old decoy MEDIUM and listed it.
- **SC-005** — The grader tests pass on synthetic traces for each outcome: a LOW finding on a
  listed decoy, a MEDIUM and a HIGH finding on it, a negated Lens line, a Lens section whose
  first line is `shape`, a prompt with each anchor, and the `workflow` return as today.
- **SC-006** — Step 2 holds no shape-text sentence, and a test pins its absence. The review
  skill measures 412 lines and 25,310 characters, and the size test, `skill-diet.md` SC-003
  and ADR 0041 §2 name that budget. A word count against `main` shows 25 words removed.
- **SC-007** — `journal.py vocab --shape review-verdict` lists `round` as an integer. An
  append with `"round": 2` passes, with no `round` passes, and with `"round": "2"` or
  `"round": true` is refused.
- **SC-008** — The full shipgate test suite and the astrolabe suite pass.
- **SC-009** — The diff holds no private name, machine path, sandbox id or session id.

## Constraints & assumptions

- Decided by the user on 2026-12-05, relayed by the lead (journal seq 5811 to 5813): F1 splits
  `verdict-on-ac` and adds `no-invented-defect`, with extras up to MEDIUM passing and half
  weight each (FR-001, FR-002). F4 removes the Step 2 sentence and amends ADR 0037 (FR-007).
  F6 approves the paid plan P1, ceiling 20.40 USD, with no bare-arm re-run of case 45 (SC-001).
- Decided by the lead on 2026-12-05, open to the user's veto (journal seq 5814 to 5817): F2
  accepts both orders (FR-003). F3 changes the finder rule, the grader and the Lens fallback
  (FR-004 to FR-006). F5 adds `round` to the recipe and an optional integer to the vocabulary
  (FR-009). F7 is one PR as shipgate 0.51.0 with a docs commit (FR-010, FR-011).
- ADR 0037's third amendment names this exit: "If the rerun shows the shape-text sentence does
  not bind, one release removes it."
- The clean-list rule came from #87: on 0.40.0 the finder rated the old decoy MEDIUM and listed
  it as sound in 6 of 6 runs. FR-004 still forbids that case.
- The evals README: an edit to a grader's text invalidates the recorded run, so the case is
  re-run and re-recorded before the commit. Case 45's bare dir is the user's exception.
- Scripts stay Python 3.9 compatible. Every test module imports `_sandbox` first (ADR 0044).
- The repo is public: no private names, paths, sandbox ids or session ids in any file.
- Every text change is judged on both session models: the saved runs say what each did, and
  the paid batches measure both.

## Assumptions (executive)

- [technical] [source: shipgate/evals/70-review-fact-retention/graders/deviation-not-raised.md] Does a judge grader take a weight below 1? → Yes, `weight: 0.5` in its frontmatter — case 70's judge grader uses it.
- [technical] [source: the 17 graded case-45 reports, worklog Measurement] Which true smaller issues does `no-invented-defect` list? → `status` accepts any string; the column list in `HEADER`, the SELECT and the unpack; no `ORDER BY`; the `db` parameter and the missing `-> str` against the worklog design; the hard-coded row count; no quote test; and, outside the change, `money.fmt` on negative amounts and a NULL `total` — each one appears in at least one saved report and is true on the fixture. The grader's facts also name `db or DB()` (it tests truthiness) and `rstrip` (it drops the final newline), both true on the fixture.
- [technical] [source: shipgate/skills/review/references/review-workflow.js:522-530] Does FR-005's severity check reach the `workflow` path? → No — a `workflow` return's finding entries carry no lens, so the check reads the agents path only, and the `workflow` path keeps today's list check; 0 of 19 saved case-79 runs took the `workflow` path.
- [technical] [source: the 101 saved reviewer returns with a Lens section] Does FR-006's first-line rule keep the real finders? → Yes — every saved shape finder's Lens section starts with `shape`, including the 0.40.0 Fable finder whose prompt lacked the clean line; the 3 negations start with other words.
- [behaviour] [source: shipgate/skills/review/SKILL.md:349] Does a report still carry the proposed shape after FR-007? → Yes — Step 6 keeps "A shape finding keeps its proposed shape as a code block in the report, on both paths."
- [technical] [source: shipgate/evals/README.md, the cost table] What does the paid plan cost? → 17.45 to 18.25 USD measured on the saved batches (case 45 Opus 2.67, Fable 4.31 to 4.67; case 79 Opus 4.07 to 4.39, Fable 6.40 to 6.52), capped at 20.40 USD.
