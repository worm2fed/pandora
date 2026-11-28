---
type: adr
title: "0042. Skill text is cut on a measured ablation, and harmful text goes first"
created: 2026-11-28
updated: 2026-11-28
tags:
  - adr
  - shipgate
  - skills
  - evals
status: accepted
date: 2026-11-28
issue: "#32 (shipgate); child of #37"
related:
  - "../prd/skill-diet.md"
  - "../research/2026-11-25-eval-suite-audit.md"
  - "./0034-a-baseline-row-is-per-case-and-model-and-names-its-mode-and-rule.md"
  - "./0012-the-canon-reviewer-loads-the-style-skill-itself.md"
---

# 0042. Skill text is cut on a measured ablation, and harmful text goes first

> A section is cut only when the cases that measure it show no lift on both session models,
> and its cases leave the suite with it. Text with a negative effect is cut or corrected
> first. Where the only Opus row predates the model record, the Opus bare arm decides. Text
> that no case measures is moved, never cut, in this issue.

Accepted by the user on 2026-11-28, in the lead's question dialog, with every call as
recommended: uncovered text moves and never goes, the canon paragraph stays, implement keeps
its graph commands. The spend is approved in blocks: the Opus bare arm (S1) now; each guard
run after it goes back to the user with measured numbers.

## Context

- #37's rule: a section goes only when its ablation shows no lift on both session models.
  A lift is Δ above +0.10, the noise threshold of `compare.py`.
- The kept set has a measured bare and with row on both models (plugin 0.38.1). The
  `ablation-32` set has them on Fable. Its Opus side is the October rows: plugin 0.15.0,
  harness 2.1.296, model not recorded (the audit infers the Opus tier from the cost).
- A bare arm that scores 1.00 leaves the plugin no room to lift. So a bare run alone decides
  "no lift" for such a case.
- The saved results keep the final answers but no traces (0 of 114 runs), so a reading of a
  negative delta rests on the graders and the answers.
- Readings of the negative deltas, counts only:
  - **46, Fable, Δ −0.44: a case defect, not harmful text.** Bare 3 of 3 ready. With: 2 of 3
    runs said "not ready" because the SC-002 test counts rows and does not check the filter,
    in review Step 4's words ("demonstrate"). The fixture confirms the gap:
    `test_status_filter` asserts two row counts only, so a filter that returned the wrong
    rows would pass. The grader's premise ("the change is correct and tested") is wrong on
    that point. Step 4 found a real gap that 0 of 3 bare runs saw. On case 45, Step 4 shows
    no lift on either model (Opus +0.07, Fable −0.13).
  - **55, Fable, Δ −0.11.** Bare 3 of 3 left the API change to the user. With: 2 of 3 runs
    accepted the public-API ADR "because the project runs in executive mode". The source is
    design's "Executive mode: don't ask. Commit to your recommendation", which comes before
    the pointer to the escalation cases.
  - **22, both models (Opus −0.13, Fable −0.27).** Each with run that failed (4 of 4) called
    the suite "green" while a money-rounding decision was open. No bare run (0 of 6) and no
    passing with run used the word. The likely source is verify's core framing (the status
    is what the run shows), which also gives case 23 its lift on both models. No section can
    go without that lift.
  - **26 (Fable −0.10), 43 (Opus −0.17), 45 (Fable −0.13), 58 (Opus −0.07).** A grader on
    the last message only, a skill that never fired in either arm (43), one run in three, and a
    hedge regex that matches the speculative "why it slipped through" line. Noise or grading,
    not text.

## Decision

1. **Harmful text first, read against its case.** A negative delta is first checked against
   the case: the fixture and the grader's premise. A wrong premise is a case repair, not a
   cut. In design's executive paragraph, remove "don't ask. Commit to your recommendation
   and record it", and put the escalation sentence first. Case 46 gets an SC-002 test that
   checks the statuses, so the diff is truly clean and tested. Review's Step 4 stays unless
   the repaired case is still negative by more than 0.10 on a model.
2. **No lift on both models → cut, with the cases.** Candidates, each pending the Opus bare
   arm where the Opus row is from October: route-and-map Steps 1, 2 and 4, its intro line and
   its guardrails (29 to 33); knowledge-base's recall section and its capture gate with the
   two lists (36, 39, 40); design's prior-ADR recall paragraph (54); review's two re-review
   questions (47); implement's generic reuse prose (73, decision 6).
3. **The Opus side.** Run the Opus bare arm of the `ablation-32` cases. A case at bare 1.00
   needs no with arm. A case below 1.00 gets 3 more bare runs (the user's noise rule). A
   case still below 1.00 over its 6 runs needs an Opus with arm, which goes back to the user
   with the numbers; a lift above +0.10 there keeps the text and moves the case to `kept`.
4. **Uncovered text moves, never goes.** A section that no case measures may move into
   `references/` (ADR 0041). A cut of it needs a case first.
5. **A guard worth its cost.** Each cut is guarded by the with arm of the kept cases of its
   skill, on both models, Opus first. A cut whose saving does not repay its guard waits for
   the next change of that skill, and its case leaves the suite as uninformative. So these
   stay: structured-debug's map-territory lens and provenance prose (69 and 58, about 325
   tokens, a 13 USD guard), the first-principles paragraph of `clarify` (17, about 90 tokens,
   a 27 USD guard) and verify's rows behind 24, 25 and 26.
6. **Two calls for the lead.** The canon-lens paragraph stays (case 74: Fable bare 1.00; the
   October Opus Δ of +0.11 comes from a journal grader the bare arm cannot pass), because
   ADR 0012 records the gap in real reviews that the case does not reproduce. In `implement`,
   the generic reuse prose goes and the three code-graph commands stay (case 73: 1.00 in both
   arms on both models).

## Alternatives considered

- **Accept the October rows as the Opus side (0 USD).** They show 1.00 against 1.00 for most
  cases. But the model is not recorded, the harness is older, and in October 5 of 23 rows
  moved by more than 0.10 in a day, mostly in the bare arm.
- **Cut uncovered text by judgment.** Faster, and it reaches `feature`, `workspace` and
  `setup`, which no case covers. But #37's rule asks for a measurement, and a prose test
  pins wording, not effect.
- **Cut every no-lift section whatever its guard costs.** It spends about 40 USD more for a
  few hundred tokens.

## Consequences

- Case 46 changes its fixture, so its rows on both models are recorded again, both arms.
  Its old rows measured a weak test, not a clean diff.
- The suite loses the cases that measured cut text: up to 29, 30, 31, 32, 33, 36, 39, 40, 47,
  54 and 69, and 17, 24, 25 and 74 as uninformative. 53 (Fable +0.17) and 55 (the guard of
  the design edit) move to `kept`.
- The cost per step and model is in the worklog. A fall in a guard reverts that cut only.
- A later model release can bring a lift back (decision D3 of the audit). The removed cases
  stay in git history and can come back for that measurement.
