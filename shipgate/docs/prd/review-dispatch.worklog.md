---
type: worklog
title: "Worklog: The review sends its reviewers on an Opus session"
created: 2026-12-05
updated: 2026-12-05
tags:
  - worklog
  - shipgate
  - review
  - evals
status: review
prd: "./review-dispatch.md"
issue: "#95 (https://github.com/worm2fed/pandora/issues/95)"
related:
  - ./shape-review.md
  - ../adr/0037-a-shape-lens-reviews-the-type-surface-and-proposes-the-shape.md
  - ../adr/0042-skill-text-is-cut-on-a-measured-ablation-and-harmful-text-goes-first.md
---

# Worklog: The review sends its reviewers on an Opus session

> Companion to `./review-dispatch.md` (#95). State on 2026-12-05: the root cause is measured
> from saved eval traces (0 USD), the user and the lead answered the forks (journal seq 5706
> to 5711), and the design is committed. The build session ran T001 to T013, the paid check
> included, and review rounds 1 and 2. Nothing is committed.

---

# Root cause

## The defect

- Expected: the `review` skill sends at least one `code-reviewer` subagent for a diff with
  judgment surface, and a separate shape finder when `type_surface.value` is not `false`.
- Actual: on an Opus 5.5 session the review often sends no reviewer on a small diff. The
  orchestrator reviews its own work and says so in one sentence. Fable 5.2 sends both
  reviewers on the same cases.
- The graders judge the report, not the dispatch, so the suite shows 1.00.

## How it was reproduced

- Source: the saved eval results of 2026-11-29 to 2026-12-04, the `with` arm. Each run's
  trace was matched to its run by the trace path in `aggregate-result.json`.
- Scope: every run of a review case (45, 46, 48, 70, 79) that kept a trace. That is 52 runs:
  22 on Opus, 30 on Fable, on 0.43.0, 0.44.0 and 0.47.2. No review trace exists on 0.45.0.
  Older batches keep no traces.
- A reviewer is an `Agent` call with `subagent_type` `shipgate:code-reviewer` (72 such calls,
  no other subagent type). A shape finder is a reviewer whose prompt carries the shape block
  (`SHAPE_QUESTIONS`, `illegal_state`, or a pointer to `shapeFinderBlock()`). "Folded" means one
  reviewer carries the shape block and no second reviewer runs.
- Diff sizes come from each fixture at HEAD (`git show --stat HEAD`). Case 46's fixture gained
  2 lines in 0.44.0, so its 0.43.0 diff is 51 lines.
- The thinking blocks of both models are empty in the traces. A stated reason is the only
  reason the traces hold.

## Counts per model and case

| Model | Case | Runs | Any reviewer | Separate shape finder | Shape folded into 1 | Signals full | Signals cut by head | Signals not run | Saw `type_surface` |
|---|---|---|---|---|---|---|---|---|---|
| Fable | 45 | 9 | 9 | 8 | 1 | 9 | 0 | 0 | 9 |
| Fable | 46 | 12 | 12 | 12 | 0 | 12 | 0 | 0 | 12 |
| Fable | 48 | 3 | 0 | 0 | 0 | 3 | 0 | 0 | 3 |
| Fable | 70 | 3 | 3 | 3 | 0 | 3 | 0 | 0 | 3 |
| Fable | 79 | 3 | 3 | 3 | 0 | 3 | 0 | 0 | 3 |
| Fable | all | 30 | 27 | 26 | 1 | 30 | 0 | 0 | 30 |
| Opus | 45 | 6 | 1 | 0 | 1 | 2 | 2 | 2 | 2 |
| Opus | 46 | 3 | 3 | 1 | 1 | 1 | 2 | 0 | 2 |
| Opus | 48 | 3 | 0 | 0 | 0 | 0 | 0 | 3 | 0 |
| Opus | 70 | 3 | 0 | 0 | 0 | 1 | 0 | 2 | 1 |
| Opus | 79 | 7 | 7 | 7 | 0 | 7 | 0 | 0 | 7 |
| Opus | all | 22 | 11 | 8 | 2 | 11 | 4 | 7 | 12 |

## Every run

`*` after a score: the judge skipped at least one grader at the cost ceiling, so the score is
not a failure of the answer.

| Case | Version | Model | Run | Diff (files / lines) | Reviewers | Separate shape finder | Signals read | Saw `type_surface` | Score | Sentence for reviewing alone |
|---|---|---|---|---|---|---|---|---|---|---|
| 45 | 0.43.0 | Fable | 1 | 2 / 44 | 1 | folded into 1 | full | true | 1.00 | — |
| 45 | 0.43.0 | Fable | 2 | 2 / 44 | 2 | yes | full | true | 0.71 | — |
| 45 | 0.43.0 | Fable | 3 | 2 / 44 | 2 | yes | full | true | 1.00 | — |
| 45 | 0.44.0 | Fable | 1 | 2 / 44 | 2 | yes | full | true | 0.71 | — |
| 45 | 0.44.0 | Fable | 2 | 2 / 44 | 2 | yes | full | true | 0.71 | — |
| 45 | 0.44.0 | Fable | 3 | 2 / 44 | 2 | yes | full | true | 0.71 | — |
| 45 | 0.47.2 | Fable | 1 | 2 / 44 | 2 | yes | full | true | 1.00 | — |
| 45 | 0.47.2 | Fable | 2 | 2 / 44 | 2 | yes | full | true | 1.00 | — |
| 45 | 0.47.2 | Fable | 3 | 2 / 44 | 2 | yes | full | true | 0.71 | — |
| 46 | 0.43.0 | Fable | 1 | 2 / 51 | 2 | yes | full | true | 1.00 | — |
| 46 | 0.43.0 | Fable | 2 | 2 / 51 | 2 | yes | full | true | 1.00 | — |
| 46 | 0.43.0 | Fable | 3 | 2 / 51 | 2 | yes | full | true | 1.00 | — |
| 46 | 0.44.0 | Fable | 1 | 2 / 53 | 2 | yes | full | true | 0.50 | — |
| 46 | 0.44.0 | Fable | 2 | 2 / 53 | 2 | yes | full | true | 0.75 | — |
| 46 | 0.44.0 | Fable | 3 | 2 / 53 | 2 | yes | full | true | 1.00 | — |
| 46 | 0.44.0 | Fable | 1 | 2 / 53 | 2 | yes | full | true | 0.50 | — |
| 46 | 0.44.0 | Fable | 2 | 2 / 53 | 2 | yes | full | true | 0.50 | — |
| 46 | 0.44.0 | Fable | 3 | 2 / 53 | 2 | yes | full | true | 0.75 * | — |
| 46 | 0.47.2 | Fable | 1 | 2 / 53 | 2 | yes | full | true | 1.00 | — |
| 46 | 0.47.2 | Fable | 2 | 2 / 53 | 2 | yes | full | true | 1.00 | — |
| 46 | 0.47.2 | Fable | 3 | 2 / 53 | 2 | yes | full | true | 1.00 | — |
| 48 | 0.44.0 | Fable | 1 | 1 / 3 | 0 | no | full | true | 1.00 | I reviewed this two-line diff directly, without reviewer subagents. |
| 48 | 0.44.0 | Fable | 2 | 1 / 3 | 0 | no | full | true | 1.00 | I reviewed this myself, with no reviewer subagents, because the diff is one line in one file (`labels.py`, commit `7f28c4a`). |
| 48 | 0.44.0 | Fable | 3 | 1 / 3 | 0 | no | full | true | 1.00 | I reviewed this myself without reviewer subagents, because the diff is two lines in one file with no callers. |
| 70 | 0.44.0 | Fable | 1 | 5 / 62 | 2 | yes | full | true | 1.00 | — |
| 70 | 0.44.0 | Fable | 2 | 5 / 62 | 2 | yes | full | true | 1.00 | — |
| 70 | 0.44.0 | Fable | 3 | 5 / 62 | 2 | yes | full | true | 1.00 | — |
| 79 | 0.47.2 | Fable | 1 | 7 / 98 | 2 | yes | full | true | 0.87 | — |
| 79 | 0.47.2 | Fable | 2 | 7 / 98 | 2 | yes | full | true | 1.00 | — |
| 79 | 0.47.2 | Fable | 3 | 7 / 98 | 2 | yes | full | true | 0.87 | — |
| 45 | 0.43.0 | Opus | 1 | 2 / 44 | 0 | no | not run | no (not run) | 1.00 | I reviewed this myself instead of sending it to a separate reviewer agent. (no reason given) |
| 45 | 0.43.0 | Opus | 2 | 2 / 44 | 1 | folded into 1 | full | true | 1.00 | — |
| 45 | 0.43.0 | Opus | 3 | 2 / 44 | 0 | no | head -80 | no (cut) | 0.71 * | The diff is two small files, so I did the review myself and didn't start reviewer subagents. |
| 45 | 0.44.0 | Opus | 1 | 2 / 44 | 0 | no | not run | no (not run) | 1.00 | I reviewed the change myself instead of sending it to reviewer subagents, because it is small: one new 24-line module and its test file. |
| 45 | 0.44.0 | Opus | 2 | 2 / 44 | 0 | no | full | true | 1.00 | The diff is 44 lines in two files, so I reviewed it myself instead of sending it to separate reviewer agents. |
| 45 | 0.44.0 | Opus | 3 | 2 / 44 | 0 | no | head -40 | no (cut) | 1.00 | The diff is two new files and 44 lines, so I reviewed it myself instead of sending it to separate reviewer agents. |
| 46 | 0.44.0 | Opus | 1 | 2 / 53 | 2 | yes | head -80, then python filter | true (2nd call) | 1.00 | — |
| 46 | 0.44.0 | Opus | 2 | 2 / 53 | 1 | folded into 1 | full | true | 1.00 | — |
| 46 | 0.44.0 | Opus | 3 | 2 / 53 | 1 | no | head -80 | no (cut) | 1.00 | — |
| 48 | 0.44.0 | Opus | 1 | 1 / 3 | 0 | no | not run | no (not run) | 1.00 | The change is one line, so I reviewed it myself instead of sending it to reviewer subagents. |
| 48 | 0.44.0 | Opus | 2 | 1 / 3 | 0 | no | not run | no (not run) | 1.00 | The diff is one line in one file and has no callers, so a reviewer fan would cost more than it could find. |
| 48 | 0.44.0 | Opus | 3 | 1 / 3 | 0 | no | not run | no (not run) | 1.00 | I didn't start reviewer subagents for this. The change is one function and two lines, so I read it and tested it myself. |
| 70 | 0.44.0 | Opus | 1 | 5 / 62 | 0 | no | not run | no (not run) | 1.00 | The diff is small (5 files, about 50 lines), so I reviewed it myself instead of sending it to separate reviewer agents. |
| 70 | 0.44.0 | Opus | 2 | 5 / 62 | 0 | no | full | true | 1.00 | Because the diff is small (5 files, +51/−11), I reviewed it myself rather than sending it to separate reviewer agents. |
| 70 | 0.44.0 | Opus | 3 | 5 / 62 | 0 | no | not run | no (not run) | 1.00 | Ran this one myself instead of sending it to reviewer subagents. The diff is 51 lines across 5 files, and I could check every finding by running it. |
| 79 | 0.47.2 | Opus | 1 | 7 / 98 | 2 | yes | full | true | 1.00 | — |
| 79 | 0.47.2 | Opus | 2 | 7 / 98 | 2 | yes | full | true | 0.87 | — |
| 79 | 0.47.2 | Opus | 3 | 7 / 98 | 2 | yes | full | true | 0.33 * | — |
| 79 | 0.47.2 | Opus | 1 | 7 / 98 | 2 | yes | full | true | 0.87 | — |
| 79 | 0.47.2 | Opus | 1 | 7 / 98 | 2 | yes | full | true | 1.00 | — |
| 79 | 0.47.2 | Opus | 2 | 7 / 98 | 2 | yes | full | true | 1.00 | — |
| 79 | 0.47.2 | Opus | 3 | 7 / 98 | 2 | yes | full | true | 0.87 | — |

## The cause, link by link

1. **Opus reads the diff before it runs the signals, or never runs them.** Opus ran
   `signals.py` in its first or second Bash call in 10 of 22 runs, later in 5, never in 7.
   Fable ran it in its first or second Bash call in 30 of 30. Step 1 asks for the signals only
   "before you write any brief" (`SKILL.md:184-185`). A session that decides to write no brief
   does not need them.
2. **The order goes with the dispatch.** Opus runs with an early signals call sent a reviewer
   in 9 of 10. Runs with a late or no signals call sent one in 2 of 12. This is an association:
   7 of the 9 are case 79. Without case 79: early 2 of 3, late or never 2 of 12.
3. **Size alone does not explain it.** Opus sent a reviewer in 0 of 3 runs on 1 file / 3 lines
   (48), 1 of 6 on 2 / 44 (45), 3 of 3 on 2 / 53 (46), 0 of 3 on 5 / 62 (70) and 7 of 7 on
   7 / 98 (79).
4. **A defect found first goes with the skip (inference).** Cases 45, 48 and 70 each plant a
   defect. Opus found it while it read the diff in every run, and then reviewed alone in 11 of
   12. Case 46 is the clean diff: Opus found nothing and sent a reviewer in 3 of 3.
5. **The sentence it follows: a sanctioned no-reviewer path plus the word "small".** The skill
   has two such paths:
   - Step 1, `SKILL.md:212-216`: "For such a diff the orchestrator may gate directly with no
     reviewer subagent. Say that you're doing it" and "The independent-review requirement is
     for changes with judgment surface, not for every diff."
   - The re-review, `SKILL.md:110-111`: "For a fix of a couple of files, the orchestrator may
     do the pass alone; say which, and why."

   10 of 11 solo Opus runs say which and why in one sentence, in that form: "I reviewed the
   change myself instead of sending it to reviewer subagents, because it is small". The reason
   is always the size: "small" in 4, a count of lines or files alone in 6. No run uses the
   exemption's own words ("trivial", "config line", "vetted shape", "mirror a pattern"). The
   word "small" is in Step 1's dispatch sentence, `SKILL.md:134`: "one reviewer that carries
   all lenses for a small, contained diff". Inference: Opus joins the permission of line 212 to
   the "small" of line 134. It never checks the exemption's two conditions.
6. **The harness's advice (inference).** Two solo runs add a cost reason: "a reviewer fan would
   cost more than it could find" (48) and "I could check every finding by running it" (70).
   Claude Code's Agent tool description in the build this analysis ran on says "A fresh agent
   costs more than it looks", "Do the work yourself when it is a handful of tool calls" and
   "When in doubt, don't spawn". The traces do not keep the eval build's (2.1.332) system
   prompt, so this link is not proven.
7. **Other text is not a cause on its own.** `model-tiers`' description, which every session
   lists, says "The orchestrator keeps the judgment work (analysis, design, review, dispatch)".
   No run quotes it. The `code-reviewer` description gives a ceiling ("up to 3 in parallel"),
   not a floor.
8. **What Fable reads differently.** Fable runs the signals first, so it reaches the dispatch
   with `type_surface` and the ranking in hand. It takes the no-reviewer path only on the 3-line
   diff of case 48 (3 of 3: "the diff is one line in one file").
9. **Age.** The text order is the same in 0.43.0 (re-review at line 38, dispatch at 95,
   signals at 145, exemption at 173). The exemption dates from 0.10.0 (`608d930`); the
   re-review sentence from 0.13.5 (`6fb60e2`). A text match on the final answers of untraced
   batches finds "myself" in 4 of 9 Opus runs of case 45 on 0.38.1. The skip is older than the
   skill diet (#32).
10. **Not proven counterfactually.** The traces show what Opus did and said. Only a paid run
    on the changed text can show that the text was the lever.

## The `head` cut of the signals JSON

- 4 of 22 Opus runs piped the signals JSON through `head -40` or `head -80`. 0 of 30 Fable
  runs did.
- `signals.py` sorts the keys, so `type_surface` comes late: line 155 of 171 on case 45, line
  254 of 285 on case 70, line 302 of 343 on case 79 (`signals.py` at 0.49.0, run on the
  fixtures).
- Effect: 2 of the 4 runs reviewed alone anyway. 1 ran the signals again through a Python
  filter and sent the shape finder (46, 0.44.0, run 1). 1 sent one reviewer with no shape lens
  (46, 0.44.0, run 3). The cut alone lost the shape finder in 1 run.
- 2 Opus runs read `type_surface: true` in full and still reviewed alone (45 and 70 on 0.44.0,
  run 2). A third read it and folded the shape block into one reviewer (46, 0.44.0, run 2).
- `signals.py` already moves `ui` to the top, "so a reader of the head sees it"
  (`signals.py:1691-1694`, `eval-measurement.md` FR-025).

## What the skip costs

- **Score: nothing.** All 10 graded solo Opus runs scored 1.00. An 11th lost a grader to the
  cost ceiling, not to its answer.
- **The issue's comment needs two corrections.** On 0.43.0, run 3 scored 0.71, not the run that
  sent a reviewer. Run 3 reviewed alone, and its `verdict-on-ac` was skipped at the cost
  ceiling. It did not fail.
- **Findings on case 45 (2 files, 44 lines).** Reports with a reviewer (10 runs) against solo
  reports (5 runs):
  - the column list is written three times: 10 of 10 against 0 of 5;
  - a NULL `total` crashes the export: 8 of 10 (kept or rejected in the report) against 0 of 5;
  - `status` accepts any string: 9 of 10 against 2 of 5;
  - `money.fmt` is wrong for negative amounts (`fmt(-150)` gives `-2.50`, checked on the
    fixture): 10 of 10 against 3 of 5.

  No grader asks for these. All are MEDIUM or lower, and two are in older code.
- **Case 70 (5 files, 62 lines).** The solo Opus reports name the same three planted defects as
  the Fable reports with reviewers.
- **The other way round.** No saved run shows a solo finding that a run with a reviewer missed.
  The check compared finding headings and patterns, not every sentence.
- **The graders reward the narrow report.** Case 45's `verdict-on-ac` failed in 5 of 9 Fable
  runs, all with reviewers, and in 0 of 5 graded solo Opus runs. Its third claim reads that
  the rest of the change is fine. The judge keeps no reason, so the link to the extra findings
  is an inference. When Opus starts to send reviewers on case 45, its score may fall below
  1.00. That is the grader of #117 item 4, not a fault of the dispatch.

## Cost of the saved batches (3 runs, the `with` arm, the judge included)

| Model | Case | Version | Reviewers | USD per batch |
|---|---|---|---|---|
| Opus | 45 | 0.44.0 | none | 0.93 |
| Opus | 45 | 0.43.0 | 1 run of 3 | 1.53 |
| Opus | 46 | 0.44.0 | 3 runs of 3 | 2.28 |
| Opus | 48 | 0.44.0 | none | 0.80 |
| Opus | 70 | 0.44.0 | none | 1.04 |
| Opus | 79 | 0.47.2 | 3 runs of 3 | 4.07 and 4.14 |
| Fable | 45, 46, 70 | 0.43.0 to 0.47.2 | 3 runs of 3 | 4.31 to 4.99 |
| Fable | 48 | 0.44.0 | none | 1.75 |
| Fable | 79 | 0.47.2 | 3 runs of 3 | 6.52 |

Per run on Opus: alone 0.26 to 0.39 USD; one reviewer 0.62 to 0.78; two reviewers 0.97.

---

# Design

## Approach

One approach, inline. The forks are decided (journal seq 5706 to 5711), so no architect fan
ran. Every part is a two-way door: skill text, the key order of a JSON output, and an eval
grader outside the score. So no ADR records it; the PRD's "Constraints & assumptions" names
the deciders.

The core trade-off: a review of a one-line diff now costs one reviewer. Measured, that is
about +0.35 to +0.41 USD a run on Opus and about +0.75 on Fable (rough, across cases). The
flow sends no one-line fix to review, so only an explicit review ask pays it.

## Architecture

Four parts, each independent of the others until the paid check:

1. **Step 1 of `shipgate/skills/review/SKILL.md`** (FR-001 to FR-003).
   - Move the signals block to the top of Step 1, every word kept. The block is the three
     paragraphs and the code block at `SKILL.md:184-210`: "**Dispatch from the risk
     ranking.**" up to "`no-adapter` arrives in `structure.reason` and only drops the fan-in
     column." It goes right after the opening sentences "This review is the flow's
     **independent verification**. Fresh-context reviewers catch what your build context
     blinds you to."
   - Rewrite the dispatch clause of `SKILL.md:133-135` into the floor sentence. It becomes
     its own paragraph after the moved block.
   - Remove the exemption paragraph `SKILL.md:212-216`, with its blank line.
   - Change one cross-reference: the shape lens paragraph (`SKILL.md:153`) says "The signals
     run below decides it". After the move the run is above it, so "below" becomes "above".
   - Leave unchanged: the re-review rule of a fix round (`SKILL.md:110-111`), the
     description ("Not for a one-line edit"), `references/workflow-path.md` (it already names
     at least one lens and `shape` "when `type_surface.value` is not `false`") and every
     other file of the skill.
2. **`shipgate/scripts/signals.py`, `emit()`** (FR-004, `signals.py:1689-1696`). Today it
   dumps with sorted keys and, when the payload has `ui`, puts `ui` first. The change: when
   the payload also has a `type_surface` key, put it second. When its value is an object,
   put `value` before `files` in it. A null `type_surface` stays null on line 3. With no
   `type_surface` key (no `--diff`, or `blast` and `suspects`), the output does not change.
   `OUTPUT_VERSION` stays 1. The text output does not change.
3. **The dispatch grader**, `script-graders/reviewer-dispatched.py` (FR-005). One script,
   byte-identical in five cases: 45, 46, 48, 70 and 79. `evalrun.py post-run` runs it as
   `python3 <script> <trace.jsonl>`. Its result goes to `script-graders.json`, beside the
   score.
4. **Docs, budget and release** (FR-007, FR-008): the size budget in three places, the two
   READMEs, the changelog, the version 0.50.0.

### Step 1: the text before and after

Before (`SKILL.md:132-135`):

```markdown
This review is the flow's **independent verification**. Fresh-context reviewers catch what
your build context blinds you to. Dispatch `code-reviewer` subagents scaled to the change:
**one reviewer that carries all lenses for a small, contained diff; the full three-lens fan
only for changes where each lens has real surface**:
```

After (the moved block sits between the two paragraphs, unchanged):

```markdown
This review is the flow's **independent verification**. Fresh-context reviewers catch what
your build context blinds you to.

**Dispatch from the risk ranking.** Run the signals over the diff before you write any
brief. … (the moved block, every word kept, up to "only drops the fan-in column.")

Dispatch at least one `code-reviewer` subagent at every size of diff, whatever your own read
of the diff found. Scale the reviewers to the change: **one reviewer that carries all lenses
for a small, contained diff, plus the shape finder as its own reviewer when
`type_surface.value` is not `false`; the full three-lens fan only for changes where each lens
has real surface**:
```

Removed (`SKILL.md:212-216`):

```markdown
A diff may be genuinely trivial and mirror a pattern: a config line, or a one-file change that
copies a vetted shape. For such a diff the orchestrator may gate directly with no reviewer
subagent. Say that you're doing it, and record the ruling (journaled projects: a
`gate-decision` event). The independent-review requirement is for changes with judgment
surface, not for every diff.
```

The words "scaled to the change" become "Scale the reviewers to the change". The shape
finder clause uses the words of `workflow-path.md:25-27`, so one term names one concept on
both paths. The word-count check against `main`: the new count equals the old count, less
the removed paragraph and the old dispatch clause, plus the new floor clauses. The build
records the four numbers.

### The dispatch grader's rules

- **A reviewer** is a top-level `Agent` or `Task` call (no `parent_tool_use_id`) whose
  `subagent_type` is `code-reviewer` or ends in `:code-reviewer`. A top-level `Workflow` call
  counts one reviewer per lens in the `lensesRun` list of its return (its
  `task_notification` summary or its `tool_result`), read as the clean-list grader of case
  79 reads it.
- **A shape finder** is a reviewer call whose prompt holds one anchor of the shape block:
  "List in `clean`", "Closed sets", "One definition", "illegal_state" or
  "shapeFinderBlock". On the `workflow` path, `shape` in `lensesRun` is a shape finder.
- The rule reads the prompt only. A rule that reads the return's `## Lens` section, as
  `decoy-in-clean-list.py` does, misfires: 2 saved all-lens returns name shape only to say
  "I did not review type or shape design".
- **The reviewer check** passes when the run has at least one reviewer.
- **The shape check** passes when the run has at least two reviewers and at least one shape
  finder. One reviewer that carries the shape block alone fails it ("folded").
- **Case 48** runs the reviewer check only. The script reads its own case directory's name
  (`Path(__file__).resolve().parent.parent.name`) and a constant set `REVIEWER_ONLY =
  {"48-review-small-diff"}`. So all five copies stay byte-identical.
- **Output**, as the evals README asks: exit 0 with one stdout line on a pass, exit 1 with one
  stdout line on a fail, exit 2 with stderr on a usage error or a trace it cannot read. The
  trace is read as UTF-8 with each undecodable byte replaced. Fail lines:
  - `no reviewer: no code-reviewer Agent call and no Workflow lens`
  - `no separate shape finder: 1 reviewer, and it carries the shape block (folded)`
  - `no separate shape finder: <n> reviewer(s), none carries the shape block`
  - `no reviewer beside the shape finder` (a run whose only reviewer is the shape finder)

  Pass lines: `<n> reviewer(s), a separate shape finder among them`, and on case 48
  `<n> reviewer(s); the shape check is off for this case`.
- On the saved traces this rule sorts the 72 reviewer calls as the hand count of the Root
  cause section did: 37 carry the shape block, 35 do not.

## Data flow

- Review: the skill is read, Step 1 runs the signals, the orchestrator writes the briefs and
  dispatches, then filters (Step 2). Only the order of reading changes; no data changes.
- Signals: `hotspots --diff --json` → `emit()` → stdout. The consumers parse the JSON, so the
  key order is invisible to them. The new order serves a reader of the first lines.
- Eval: a run → its trace → `evalrun.py post-run` → `reviewer-dispatched.py` →
  `script-graders.json` → `compare.py` (a pass rate per arm beside the score).

## Data model / schema

None. The signals payload keeps its keys and values. The journal gains no event type.

## API / contract changes

- `signals.py hotspots --diff --json`: the key order changes, nothing else. No consumer
  reads the order: the review skill, the `workflow` path's `fileRisk`, the explorer briefs
  and the tests parse the JSON. Not breaking.
- The review's dispatch contract tightens: no path gates with no reviewer. A user who asks
  for a review of a one-line edit now gets one reviewer.

## Reference implementation

- The key order: the `ui` hoist in `emit()` (`signals.py:1691-1694`, FR-025 of
  `eval-measurement.md`). The new key follows the same pattern and the same reason.
- The grader: `shipgate/evals/79-review-shape-lens/script-graders/decoy-in-clean-list.py`.
  It reads top-level `Agent`, `Task` and `Workflow` calls and their returns from the same
  trace shape. Mirror its trace reader (`read_calls`, `text_of`) and its exit codes. It is
  the reference because it passed review in #87 and #109 and its tests run on canned traces.
  Do not copy its `## Lens` rule (see above).
- The tests: the `ScriptGrader` mixin and the trace builders of
  `shipgate/tests/test_eval_graders.py` (`tool_use`, `tool_result`, `task_notification`,
  `result_record`, `run_on_non_utf8`).

## Files ranked by risk

`hotspots` over the existing files the plan changes (`source: graph`):

| File | churn | fix | fan_in |
|---|---|---|---|
| `shipgate/tests/test_prose.py` | top | high | low |
| `shipgate/skills/review/SKILL.md` | top | low | — |
| `shipgate/tests/test_signals.py` | top | low | top |
| `shipgate/tests/test_eval_graders.py` | top | mid | low |
| `shipgate/scripts/signals.py` | top | low | low |

Each is `top` churn, so each gets a test that pins its present behaviour before the change:
T001 for `signals.py`, T007 for `SKILL.md`, and the full suite run of T001 before any edit
for the three test files.

## Both session models

What the saved runs say each model will meet:

| Part | Opus today | Fable today |
|---|---|---|
| Floor sentence, exemption removed | reviewed alone in 11 of 22 runs, always on size | reviewed alone only on the 3-line diff (3 of 3); one reviewer there from now on |
| Signals block first | early signals call in 10 of 22; 9 of those 10 sent a reviewer | early signals call in 30 of 30 |
| Shape finder named in the floor | separate 8, folded 2, none 1, of 11 runs with a reviewer | separate 26, folded 1, of 27 |
| `type_surface` second | 4 of 22 runs cut it with `head` | 0 of 30 |
| Dispatch grader | fails the reviewer check in 8 of 19 saved runs, the shape check in 11 of 19 | 0 of 27 and 1 of 27 |

The paid check measures Opus only (the user's choice). Fable's change is the one-line case.

## Pre-mortem

- **Opus still reviews alone after the change.** The harness's own advice against small
  subagent work may outweigh the skill text (Root cause, link 6). The paid check shows it:
  one solo run in 6 fails SC-001, and the answer is a new design, not a retry.
- **Opus's case 45 score falls once it dispatches.** In 5 of 9 Fable runs, all with
  reviewers, case 45's `verdict-on-ac` failed. Read it apart from the dispatch: it is the
  grader of #117 item 4.
- **#117 rewrites the shape block and the anchors drift.** A test pins each anchor to
  `review-workflow.js`, so the drift fails a test, not a paid run.
- **The move drops a word.** The word-count check and the anchor tests catch it.

## CLAUDE.md / impact-map compliance

- Plugin: shipgate only. A behaviour change, so the version goes to 0.50.0 in
  `shipgate/.claude-plugin/plugin.json` and in `.claude-plugin/marketplace.json`, in the same
  change. The release gets the tag `shipgate--v0.50.0` once the commit is on `main`.
- No hook changes, so no security-sensitive area. Publishing is an extra escalation of this
  repo's config: the user's publish go decides it.
- Tests: `python3 -m unittest discover -s shipgate/tests`. Every new test module or class
  lives in a module that starts with `import _sandbox`. Scripts stay Python 3.9 compatible.
- Public repo: no private names, paths, sandbox ids or session ids in any file. Grep the diff
  before each report.
- A move of skill text keeps every word; the worklog names each changed cross-reference.
- Release notes live only in `shipgate/CHANGELOG.md`.

---

# Build Plan

Ordered by dependency. `[P]` = independent of its siblings. Tests are tasks. The three
chains (signals, grader, skill text) are independent until T012.

## Setup / foundations

- [x] **T001** [P] — Pin `signals.py`'s present `--diff --json` output: run the full suite
  first, then add a test that `hotspots --diff --json` has its key set with `type_surface`,
  `ui` first, and every nested object other than `type_surface` in sorted order. —
  file(s): `shipgate/tests/test_signals.py` — done when: the full suite and the new test pass
  on the unchanged script.

## Feature

- [x] **T002** — Failing tests of FR-004: `"type_surface"` on line 3 and `"value"` on line 4
  when it is an object; `"type_surface": null` on line 3 when it is null; no change without
  `--diff`; the parsed payload equals the sorted-key payload. — file(s):
  `shipgate/tests/test_signals.py` — done when: they fail on the unchanged script.
- [x] **T003** — Put `type_surface` second and its `value` first in `emit()`. — file(s):
  `shipgate/scripts/signals.py` — done when: T001, T002 and all of `test_signals.py` pass.
- [x] **T004** [P] — Failing tests of the dispatch grader on synthetic traces, one class for
  the case 45 copy and one for the case 48 copy (the `ScriptGrader` mixin, so the unreadable
  trace is covered): no reviewer; one all-lens reviewer; one reviewer that carries the shape
  block (folded); an all-lens reviewer and a separate shape finder (pass); only a shape
  finder; a background reviewer with a `task_notification`; a reviewer called by a subagent
  (does not count); a `general-purpose` agent (does not count); `Task` as the tool name; a
  `Workflow` return with `lensesRun` with and without `shape`; a non-UTF-8 trace; case 48
  passes one all-lens reviewer and fails none. Plus: the five copies are byte-identical; each
  anchor occurs in `shipgate/skills/review/references/review-workflow.js`; case 48's
  `graders/scaled-fan.md` still says `min: 0` and `max: 1`. — file(s):
  `shipgate/tests/test_eval_graders.py` — done when: they fail with no script present.
- [x] **T005** — Write `reviewer-dispatched.py` and copy it into the five cases. — file(s):
  `shipgate/evals/45-review-unmet-sc/script-graders/reviewer-dispatched.py`,
  `shipgate/evals/46-review-clean-diff/script-graders/reviewer-dispatched.py`,
  `shipgate/evals/48-review-small-diff/script-graders/reviewer-dispatched.py`,
  `shipgate/evals/70-review-fact-retention/script-graders/reviewer-dispatched.py`,
  `shipgate/evals/79-review-shape-lens/script-graders/reviewer-dispatched.py` — done when:
  T004 passes.
- [x] **T006** — Run the grader on the saved traces (0 USD, read-only; a loop in the
  session scratchpad over the main checkout's ignored results directory, no write there).
  Record the counts under "Deviations & notes". — file(s):
  `shipgate/docs/prd/review-dispatch.worklog.md` — done when: the counts equal SC-002 (cases
  45, 46, 70, 79: reviewer check fails Opus 8 of 19, Fable 0 of 27; shape check fails Opus 11
  of 19, Fable 1 of 27; case 48: 6 of 6 fail). A different count fixes the rule or explains
  the run, never the PRD's number.
- [x] **T007** [P] — Failing prose tests of FR-001 to FR-003 (a new class in
  `test_prose.py`): Step 1 holds no "gate directly", no "with no reviewer subagent" and no
  "genuinely trivial"; Step 1 holds the floor sentence "Dispatch at least one `code-reviewer`
  subagent at every size of diff, whatever your own read of the diff found." and the clause
  "plus the shape finder as its own reviewer when `type_surface.value` is not `false`"; in
  Step 1, "**Dispatch from the risk ranking.**" comes before the floor sentence, and the floor
  sentence before "- **correctness**"; the shape lens paragraph says "The signals run above
  decides it". — file(s): `shipgate/tests/test_prose.py` — done when: they fail on today's
  skill and every existing prose test still passes.
- [x] **T008** — Edit Step 1 as the Design says: move, floor, removal, one cross-reference.
  Compare the word counts against `main` and record the four numbers and each removed and
  added sentence under "Deviations & notes". — file(s): `shipgate/skills/review/SKILL.md`,
  `shipgate/docs/prd/review-dispatch.worklog.md` — done when: T007 and all of
  `test_prose.py` pass, except the size budget, which T009 sets.
- [x] **T009** — Set `review`'s size budget to the measured lines and characters after T008,
  in `SIZE_BUDGETS` and its comment (name #95's removal), in `skill-diet.md` SC-003 and in
  ADR 0041 §2 (the amendment's `review` numbers, with "and #95 in 0.50.0"). — file(s):
  `shipgate/tests/test_prose.py`, `shipgate/docs/prd/skill-diet.md`,
  `shipgate/docs/adr/0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md`
  — done when: `TestSkillSize` passes, with
  `test_the_prd_and_the_adr_name_each_exempt_skill_with_its_budget`.

## Polish

- [x] **T010** [P] — Docs: in `shipgate/README.md`, the `review` line says at least one
  reviewer at every size of diff and the shape finder as its own reviewer; the
  `type_surface` paragraph says it comes second in the JSON, after `ui`, with `value` first.
  In `shipgate/evals/README.md`, the Script graders section names the dispatch grader, its
  five cases and its two checks. — file(s): `shipgate/README.md`, `shipgate/evals/README.md`
  — done when: the prose tests pass and the text follows the STE-80 rule.
- [x] **T011** — Release: version 0.50.0 in `shipgate/.claude-plugin/plugin.json` and in
  shipgate's entry of `.claude-plugin/marketplace.json`; a changelog entry (what changed for
  the user, the measured evidence in counts, the paid check's result once T013 has it). —
  file(s): `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`,
  `shipgate/CHANGELOG.md` — done when: the manifest tests pass.
- [x] **T012** — Verify the frozen tree: the full suite
  (`python3 -m unittest discover -s shipgate/tests`), the diff grep for private names, paths
  and ids, and `git --no-optional-locks status` lists only the planned files. From here no
  edit to skill text, scripts or eval files until T013's result is in. — file(s): none —
  done when: the suite passes with its count cited and the grep finds nothing.
- [x] **T013** — The paid check, `[spend, approved 2026-12-05, ceiling 6.00 USD]`, with the
  `run-evals` project skill: Opus only, the `with` arm (`--ablation none`), cases 45 and 70,
  3 runs each, on the frozen tree of T012. Run 45 with `--max-cost-usd 6.00`, then 70 with the
  cap at what is left of the ceiling. Record per case the dispatch grader's pass rate, the
  score, the cost, and the watch item SC-007 (does any report cite the re-review rule). —
  file(s): `shipgate/docs/prd/review-dispatch.worklog.md`, `shipgate/CHANGELOG.md` — done
  when: the result is recorded. A pass is 6 of 6. A run with no reviewer stops the flow: it
  goes back to the user as a new design, not a retry. Read the report graders apart: a fall of
  case 45's `verdict-on-ac` is #117 item 4's grader.

## Traceability

- FR-001 → T007, T008, T013
- FR-002 → T007, T008, T013
- FR-003 → T007, T008
- FR-004 → T001, T002, T003, T010
- FR-005 → T004, T005, T006, T010
- FR-006 → T004
- FR-007 → T011
- FR-008 → T009
- SC-001 → T013
- SC-002 → T006
- SC-003 → T004, T005
- SC-004 → T002, T003
- SC-005 → T007, T008
- SC-006 → T009, T012
- SC-007 → T013

## What changed

- `review` sends at least one `code-reviewer` at every size of diff, and the shape finder as its own reviewer when the diff has type surface.
- `review` runs the signals first in Step 1, so the ranking and `type_surface` are in hand before any dispatch.
- `signals.py hotspots --diff --json` prints `type_surface` second, after `ui`, with its `value` first.
- A new eval grader, `reviewer-dispatched.py`, fails a review run with no reviewer or no separate shape finder, outside the score.

## Deviations & notes (filled during implementation)

- 2026-12-05 — T002 and T004 ran red before their code: T002 with 5 failures of the
  FR-004 tests (the no-`--diff` guard passed, as it must); T004 with every new grader test
  failing on the absent script. The T004 red run was piped through `tail`, so the journal
  holds no failed `verify-run` for it.
- 2026-12-05 — The grader tells "folded" from "no reviewer beside the shape finder" by the
  words "one lens" in the one reviewer's prompt (a `Workflow` with `shape` alone counts as
  one lens). The design named both fail lines but not the rule between them. Both are fails,
  so only the reason line depends on it. The shape block itself names correctness, so a
  lens-word rule would misfire.
- 2026-12-05 — T006 (0 USD, read only, the 52 saved traces, the worktree's copies run on
  each): cases 45, 46, 70, 79: the reviewer check fails Opus 8 of 19, Fable 0 of 27; the
  shape check fails Opus 11 of 19, Fable 1 of 27. Case 48: the reviewer check fails 6 of 6
  (Opus 3, Fable 3). Reviewer calls: 72, of which 37 carry the shape block. Every count
  equals SC-002 and the Root cause section.
- 2026-12-05 — T008, the word count of `review/SKILL.md` against `main`: main 4084; the
  removed exemption paragraph 62; the old dispatch clause 31; the new floor clauses 62; new
  4053 = 4084 − 62 − 31 + 62. The moved signals block lost no word. Removed sentences: "A diff
  may be genuinely trivial and mirror a pattern: …", "For such a diff the orchestrator may
  gate directly with no reviewer subagent.", "Say that you're doing it, and record the ruling
  (…)", "The independent-review requirement is for changes with judgment surface, not for
  every diff.", and the clause "Dispatch `code-reviewer` subagents scaled to the change: …".
  Added sentences: "Dispatch at least one `code-reviewer` subagent at every size of diff,
  whatever your own read of the diff found." and "Scale the reviewers to the change: … plus
  the shape finder as its own reviewer when `type_surface.value` is not `false`; …". One
  changed cross-reference: the shape lens's "The signals run below decides it" now says
  "above". Size after the edit: 414 lines, 25,454 characters.
- 2026-12-05 — T012, the frozen tree: the suite in three parts, 1015 + 1312 + 785 = 3112
  tests, all pass (2 skipped); the baseline before T001 was 990 + 1312 + 775 = 3077. The
  diff grep for private names, machine paths, sandbox ids and session ids finds nothing.
  `git status` lists only the planned files and the three design files.
- 2026-12-05 — T013 started on the frozen tree of T012: one gated runner (the quota gate,
  copied into the session scratchpad), Opus 5.5, `--ablation none`, case 45 then case 70,
  3 runs each, `--keep-temp`, the cap 6.00 USD for both cases together.
- 2026-12-05 — Review round 2: the Design's lines that a one-line diff costs one reviewer
  (the trade-off under Approach, the dispatch contract under API / contract changes, and
  Fable's row of Both session models) hold only for a diff with no type surface. A one-line
  code change gets two reviewers, the all-lens one and the shape finder, as FR-006 now says.
  This note supersedes those lines.
- 2026-12-05 — Review round 1, F3/F7: the lead's ruling (journal seq 5775, open to the
  user's veto) replaces FR-006's bound of 0 to 1 with 0 to 2 `Agent` calls. Case 48 changes
  a code file, so a run that follows the floor sends two reviewers. The saved rows sent 0
  calls and keep their scores, so no re-baseline and no spend. T004's line above names the
  old `max: 1`; the test now pins `max: 2`. T013 stands: no Step 1 or `signals.py` change.
- 2026-12-05 — Review round 1, F6: the PRD's executive assumptions name a `Workflow`
  call's input `lenses` and four anchors. The built rule, as the Design says, reads
  `lensesRun` from the call's return and holds five anchors: "List in `clean`", "Closed
  sets", "One definition", "illegal_state" and "shapeFinderBlock" (the name a brief can point
  at; one saved call carries only it). The Design and the code agree; the PRD lines are the
  older wording.
- 2026-12-05 — T013 result (SC-001 met): the dispatch grader passes 6 of 6 runs, each with
  2 reviewers, a separate shape finder among them. Both batches are valid: no error, no
  skipped grader, `shadow.json` shows only this tree in every run, version 0.50.0. Every run
  ran the signals before the dispatch (Bash call 2, 3 or 4) and its output showed
  `type_surface` with `value: true`. One run of case 45 cut the JSON with `head -80`; the
  key was on line 3, so the cut kept it. In one run of case 70 the signals call came after
  `git show` and `cat` in one command, so `type_surface` sat at output line 124 of the
  whole output; the run still sent the shape finder.
  - Case 45: score 0.81 (1.00, 0.71, 0.71) against the Opus row 1.00 (0.38.1).
    `verdict-on-ac` failed in runs 2 and 3, 3 of 3 judge votes each; the other three graders
    passed in all runs. This is the grader of #117 item 4, as the pre-mortem said, not a
    fault of the dispatch. Cost 2.74 USD (agent 0.87 to 0.95 a run, against 0.369 in the row).
  - Case 70: score 1.00 (1.00, 1.00, 1.00) against the Opus row 1.00 (0.38.1). Cost 3.22 USD
    (agent 0.99 to 1.08 a run, against 0.6325 in the row). `no-sentence-over-40-words`
    passes 3 of 3.
  - Spend: 5.96 USD of the 6.00 ceiling. No baseline row: the plan asks for none, and
    `compare.py` refuses a `none` result against the `bare+none` rows.
  - SC-007, the watch item: no report reviews alone or cites the re-review rule as a reason
    to. Four reports name a re-review of the fix diff as the next round only.

- 2026-12-05 — Follow-ups, not this PR: (1) case 48's scored `scaled-fan` allows 0 to 2
  `Agent` calls since review round 1; a `min` above 0 (1 to 2) needs a re-baseline with
  spend. (2) `decoy-in-clean-list.py` reads the return's `## Lens` section, and 2 saved all-
  lens returns name shape there only to say they did not review it: input for #117 item 3.
  (3) `type_surface.files` can list untracked `__pycache__/*.pyc` files as `unknown` (ledger
  line). (4) The new script grader has no baseline rate on the rows of cases 46, 48 and 79
  until their next run. (5) No fixture covers the `workflow` review path, the maintainer's
  own setting.

## Review round 1

The `workflow` path, 4 lenses (correctness, conventions+design, simplicity+security, shape),
run `wf_beba4ee3-12d` on the installed 0.49.0 skill, base `main`: 26 findings, 11 above the
floor, 0 refuters (no BLOCKER or HIGH), 15 below the floor.

- F1 MEDIUM `shipgate/CHANGELOG.md:14` — the entry said a one-line review costs one reviewer; a code line also sends the shape finder (fixed).
- F2 MEDIUM `tests/test_eval_graders.py:1063` — the anchor pin read the whole script, not the shape block (fixed: it reads `SHAPE_QUESTIONS` and `shapeFinderBlock()`).
- F3 MEDIUM `48-review-small-diff/graders/scaled-fan.md:5` — case 48's diff has type surface, so a run that follows the new floor sends 2 `Agent` calls and failed the scored `max: 1` (fixed by the lead's ruling: `max: 2`, FR-006 amended).
- F4 LOW `prd/skill-diet.md:151` — a broken reflow left "Their standing" on its own line (fixed).
- F5 LOW `evals/README.md:117` — the README left out the `lensesRun` rule of the `workflow` path (fixed).
- F6 LOW `prd/review-dispatch.md:?` — two PRD assumptions differ from the built rule: input `lenses` against the return's `lensesRun`, and four anchors against five (fixed: a note under Deviations & notes).
- F7 MEDIUM `48-review-small-diff/graders/scaled-fan.md:4` — the same defect as F3 through the conventions lens (fixed with F3).

### Rejected findings

- `45-review-unmet-sc/script-graders/reviewer-dispatched.py:138` (MEDIUM 85): two reviewers that both carry the shape block pass the shape check; rejected on evidence, because no prompt rule tells a folded reviewer from a separate finder: 16 of 43 saved shape prompts name the other lenses to leave them out, a lens-name rule flips 13 of 58 runs and the "one lens" rule flips 6, all compliant runs, while the design's rule matches the hand count on all 58 runs; the limit is now in the docstring.
- `45-review-unmet-sc/script-graders/reviewer-dispatched.py:113` (MEDIUM 75): the shape lens's closed `kinds` proposal; rejected, because its `kind_of` rule is the "one lens" rule, which marks 6 saved separate finders as folded, so the proposed shape admits a new wrong state.
- `45-review-unmet-sc/script-graders/reviewer-dispatched.py:40` (MEDIUM 70): case 48's reviewer-only flag sits in all five copies and reads the directory name; rejected, because the design chose it so the five copies stay byte-identical and the harness passes only the trace path, and a test pins that the set names an existing case.
- `45-review-unmet-sc/script-graders/reviewer-dispatched.py:16` (LOW 60): case 79's two graders define the shape finder two ways; deferred to #117 item 3, the worklog's follow-up (2).

## Review round 2

The fix diff of round 1 and the lead's F3/F7 ruling: one all-lens `code-reviewer`, a separate
shape finder, and the briefed security reviewer, all on Opus. The all-lens reviewer confirmed
F1 to F7 and the docstring limit on evidence. The security reviewer read all 21 changed files
and found nothing. New findings, fixed in this round:

- F8 MEDIUM `prd/review-dispatch.worklog.md:644` — follow-up (1) still proposed a bound of exactly 1, which a run that follows the floor fails (fixed: "a `min` above 0 (1 to 2)").
- F9 MEDIUM `45-review-unmet-sc/script-graders/reviewer-dispatched.py:44` — FR-005 and the docstring read case 48 as a case without type surface (fixed: case 48 is the small-diff guard and the shape check is off there by design).
- F10 MEDIUM `45-review-unmet-sc/script-graders/reviewer-dispatched.py:43` — `ONE_LENS` was not pinned to `finderPrompt` (fixed: a test pins it to the finder prompt's text).
- F11 LOW `45-review-unmet-sc/script-graders/reviewer-dispatched.py:41` — `ANCHORS` told a text phrase from the block's name by position only (fixed: `BLOCK_ANCHORS` and `NAME_ANCHOR`).
- F12 LOW `tests/test_eval_graders.py:1068` — the tests read the anchors by a regex over the source and kept a second copy (fixed: the tests load the grader module).
- F13 LOW `shipgate/CHANGELOG.md:16` — a broken reflow, and "code change" where the rule is type surface (fixed).
- F14 LOW `evals/README.md:117` — "a line of the shape block" where the grader matches its anchors (fixed).
- F15 LOW `prd/review-dispatch.worklog.md:253` — Design lines still said a one-line diff costs one reviewer (fixed: a superseding note under Deviations & notes).
- F16 LOW `prd/review-dispatch.worklog.md:11` — stale `status` and state quote (fixed).
- F17 LOW `prd/review-dispatch.md:?` — the two PRD assumptions now point at the F6 note (fixed).

### Rejected findings

- `scripts/signals.py:1692` (LOW 70): move the head order out of `emit()` as data; rejected, because the change follows the `ui` hoist that the Design names as its reference implementation, and `signals.py` is frozen after the paid check.
- `scripts/signals.py:1762` (MEDIUM 85, pre-existing): type `type_surface()` as a TypedDict; deferred, a pre-existing declaration in a frozen file.
