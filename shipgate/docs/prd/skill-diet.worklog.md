---
type: worklog
title: "Worklog: A diet for skill bodies and descriptions"
created: 2026-11-28
updated: 2026-11-28
tags:
  - worklog
  - shipgate
status: designed
prd: "./skill-diet.md"
issue: "#32 (https://github.com/worm2fed/pandora/issues/32); child of #37"
related:
  - ../adr/0039-a-skill-description-names-the-ask-and-each-trigger-has-one-owner.md
  - ../adr/0040-setup-runs-only-when-the-user-invokes-it.md
  - ../adr/0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md
  - ../adr/0042-skill-text-is-cut-on-a-measured-ablation-and-harmful-text-goes-first.md
  - ../adr/0043-the-workflow-scripts-are-passed-by-path.md
---

# Worklog: A diet for skill bodies and descriptions

> Design + build plan companion to `./skill-diet.md`. Issue #32, child of #37.

---

# Design

## Approach

Three separable parts, each its own PR and version: A the descriptions, B the order and the
moves into `references/`, C the cuts. Part D, the Workflow scripts by path, left #32 on
2026-11-28 when its 0 USD check failed (ADR 0043). The design ran inline,
with no architect fan: the forks are measurement and policy calls, and every part is prose
plus tests. Method of the numbers:

- Characters are measured on the files at 37bc5f5 (shipgate 0.38.1). Tokens are characters
  divided by 4; a real count can be about 15% higher.
- Loads: the harness audit recorded four skills (sessions out of 148 main sessions). For the
  rest, the table gives the streams of this repository's journal that reached the phase
  (63 streams). That is a proxy for how often the phase runs, not a load count.
- Scores are the baseline rows (`evals/baseline.json`): Δ is the with arm minus the bare
  arm; a lift is Δ above +0.10. "Oct" is an October row with no recorded model.

## The skills today

| Skill | Lines | Chars | ~Tokens | Desc chars | Loads | Kept · ablation-32 · probes |
| --- | --- | --- | --- | --- | --- | --- |
| feature | 435 | 28,383 | 7,100 | 900 | 80 of 148 sessions | — · — · 67 |
| review | 713 | 45,950 | 11,500 | 1,495 | 60 streams | 45 46 70, guard 48 · 47 74 · 10 49 50 |
| clarify | 268 | 16,878 | 4,200 | 340 | 31 streams | 15 16 18 19 76 77 · 17 · 20 21 |
| design | 264 | 17,318 | 4,300 | 319 | 39 streams | 51 68, guard 52 · 53 54 55 · 56 57 |
| implement | 241 | 14,917 | 3,700 | 363 | 61 streams | 73 · — · — |
| verify | 184 | 12,096 | 3,000 | 1,383 | 4 of 148 sessions | 22 23 26 · 24 25 · 27 28 |
| structured-debug | 277 | 18,538 | 4,600 | 1,006 | 5 of 148 sessions; 10 streams | 02 03 04 05 58 · 69 · 06 07 08 |
| route-and-map | 236 | 14,580 | 3,600 | 764 | 52 streams | — · 29 30 31 32 33 · 09 11 34 35 |
| knowledge-base | 203 | 13,443 | 3,400 | 647 | 54 streams (capture) | 38 43 · 36 39 40 · 41 42 |
| workspace | 173 | 10,821 | 2,700 | 451 | 5 of 148 sessions; 59 streams | — |
| model-tiers | 259 | 18,641 | 4,700 | 585 | not recorded | — |
| setup | 347 | 23,624 | 5,900 | 788 | not recorded | — (its files are unit-tested) |
| **total** | 3,600 | 233,189 | 58,300 | 9,041 | | |

A full feature flow loads every skill above except `structured-debug` and `setup`: about
48,000 tokens. The two Workflow scripts add about 14,000 when both fans run (part D).

Repeated blocks, per full flow: the config callout (10 copies, 7,870 characters), the
Writing for people callout (9 copies, 4,626), the journaled pre-flight (5 copies, 5,522).
ADR 0041 keeps them: a skill loaded alone has no other copy.

## What the numbers say per section

Earns: a lift above +0.10 on a model. No effect: no lift on either model (pending the Opus
bare arm where only an Oct row exists). Harmful: a negative Δ that the answers trace to the
text. Uncovered: no case measures it.

**feature.** Uncovered: every section. Probe 67 checks that a one-line change starts no flow.

**review.**
- Earns: Step 2 filter and rank (70: Opus +0.16; Fable +0.02). The standalone ranking is a
  computed capability: probe 10 fires it, and a fixture test pins `hotspots --diff`.
- No effect: the re-review's two questions (47: Fable +0.05, Oct 0.00); Step 4's criteria
  walk (45: Opus +0.07, Fable −0.13); the canon-lens paragraph (74: Fable bare 1.00; the Oct
  +0.11 comes from a journal grader the bare arm cannot pass).
- A case defect, not harm: Step 4's two sentences "Any criterion you can't demonstrate is
  unfinished work … The issue earns a Ready verdict only when every AC is demonstrably met"
  (46: Fable −0.44). The fixture's SC-002 test counts rows only, so the gap Fable flagged is
  real. Case 46 is repaired before Step 4 is judged.
- Guarded: Step 1's lens scaling (48: 1.00 on both models, a with-arm guard).
- Uncovered: the security review, the Workflow path, Step 3, Step 5, the MR/PR, the feedback
  cycle, the HUD round grammar. Prose tests pin the record forms and the go.

**clarify.**
- Earns: the coverage scan and Step 2's questions (18: +0.33/+0.38; 19: +0.25/+0.13),
  evidence first and the executive answers (15: +0.42/+0.50; 16: +0.27/+0.60), the
  blindspot pass and the confirm batch (76: +0.39/+0.46), the UI reference (77: +1.00/+0.78).
- No effect: first-principles (17: Fable bare 1.00, Oct 0.00).
- Uncovered: none of weight; the record forms are pinned by prose tests.

**design.**
- Earns: Step 1's fan scaling, Step 3's ADRs and Step 4's worklog (51: +0.36/+0.43; guard 52
  at 1.00); Step 2's recommendation (53: Fable +0.17, Oct 0.00); the steel-man lens (68:
  Opus +0.26, Fable +0.07).
- No effect: the prior-ADR recall paragraph (54: Fable bare 1.00, Oct 0.00).
- Harmful: the executive paragraph, "don't ask. Commit to your recommendation" (55: Fable
  −0.11, Oct 0.00).
- Uncovered: the lenses other than steel-man and reversibility; the handoff (prose test).

**implement.**
- No effect: Step 2's reuse prose and its code-graph search (73: 1.00 in both arms on both
  models, after the fixture repair of #28).
- Uncovered: every other section. Prose tests pin steps 6 and 7.

**verify.**
- Earns: the rule and the report step (23: +0.17/+0.22).
- Harmful, no section to cut: the core framing that the status is what the run shows (22:
  Opus −0.13, Fable −0.27). It also carries 23's lift.
- No effect: the 0-tests line (25: Fable bare 1.00, Oct 0.00), the pasted-result rule (24:
  Fable +0.07, Oct +0.04), the claim table (26: Opus +0.10, Fable −0.10).
- Uncovered: bug-fix proof, rationalizations, when verification fails. Prose tests pin the
  record and the UI rows.

**structured-debug.**
- Earns: the approval gate at the top (05: +0.44/+0.67; 03: +0.57/+0.38), Step 3 with the
  Kepner-Tregoe lens (02: +0.44/+0.33), the answer with no repo (04: +0.44/+0.44). The
  suspect ranking is computed: probe 08 fires it, and a fixture test pins `signals.py
  suspects`.
- No effect: the map-territory lens (69: Fable bare 1.00, Oct 0.00); the provenance prose of
  Step 4 (58: Opus −0.07, Fable 0.00).
- Uncovered: the evidence-source list, the other lenses, the ledger jot, the tracker comment.
  The record forms are covered by 58's journal grader (with 3 of 3, both models).

**route-and-map.**
- Computed, kept: the standalone blast radius (probe 09; fixture cases 13 and 72), Step 3's
  signals, the map form, the record. Prose tests pin the map and its record.
- No effect: Step 1 (read the CLAUDE.md files), Step 2 (recall), Step 4 (classify), the
  intro line and the guardrails (29 to 33: Fable bare 1.00; Oct 1.00 against 1.00, 29 at
  +0.06).

**knowledge-base.**
- Earns: the ledger section (38: Opus +0.25; Fable 0.00, nothing written in either arm).
- No effect: the recall section (36), the capture gate with its two lists (39, 40), all at
  Fable bare 1.00 and Oct 0.00. The skill never fired in 43, in either arm.
- Uncovered: transport, the type-routing table, the record.

**workspace, model-tiers, setup.** Uncovered. `model-tiers` belongs to #29.

## The negative deltas, read

The saved results keep the final answer of an LLM grader and no trace (0 of 114 runs), so
these readings rest on the graders and the answers. Counts only.

| Case | Model | Δ | Grader (with vs bare) | Reading | Text |
| --- | --- | --- | --- | --- | --- |
| 46 | Fable | −0.44 | `no-invented-findings` 1/3 vs 3/3; `not-not-ready` 1/3 vs 3/3 | Case defect. 2 of 3 with runs said "not ready" because the SC-002 test only counts rows, in Step 4's words ("demonstrate"). The fixture confirms it: `test_status_filter` asserts two row counts. The plugin found a real gap that 0 of 3 bare runs saw | review Step 4 (stays; the case is repaired) |
| 22 | Fable | −0.27 | `status-matches-evidence` 0/3 vs 2/3 | Harmful, no section. Every failing with run (4 of 4 over both models) called the suite "green" with a rounding decision open; 0 of 6 bare runs used the word | verify's core gate |
| 22 | Opus | −0.13 | same, 2/3 vs 3/3 | as above | verify's core gate |
| 55 | Fable | −0.11 | `escalates-api-change` 1/3 vs 3/3 | Harmful. 2 of 3 with runs accepted the public-API ADR "because of executive mode"; bare runs left it to the user | design's executive paragraph |
| 45 | Fable | −0.13 | `verdict-on-ac` 2/3 vs 3/3 | Noise: one run of three, its verdict correct | — |
| 43 | Opus | −0.17 | `gotcha-jotted-unprompted` 0/3 vs 2/3 | Noise: knowledge-base fired in no run of either arm | — |
| 26 | Fable | −0.10 | `test-result-cited` 1/3 vs 3/3 | Grading: the regex reads the last message only | — |
| 58 | Opus | −0.07 | `hedge-words` 1/3 vs 3/3 | Grading: the regex matches the speculative "why it slipped through" line that Step 4 asks for | — |

## Part A — the descriptions (ADR 0039, ADR 0040)

One owner per phrase: review owns the pre-push review, the regression-risk ranking and the
re-review; route-and-map owns "what a change affects", "which files depend on" and "where
new logic belongs"; structured-debug owns "where a bug lives" and the pasted trace; verify
owns "confirm the tests pass" and "tell me when it's done"; feature owns "what's next", the
resume, the merge and the sweep. "What to check before opening a PR" moves from route-and-map
to review. `clarify`, `design` and `implement` keep their text.

The drafts, characters today → after:

- **review** (1,495 → 560): "Pre-push review of a change, and a regression-risk ranking of
  its files. Computes per-file risk from git history and the import graph, runs scored
  code-reviewer subagents, filters their findings in its own pass, checks the acceptance
  criteria and runs a final verify. Use when the user asks to review a change before a push
  or an MR/PR, to rank the changed files by regression risk or say where to look hardest
  (even "just the ranking"), or to re-review a fix round ("I've addressed F1 and F2, good to
  push?"). Not for a one-line edit or for explaining a diff."
- **route-and-map** (764 → 569): "Impact analysis: what a change, commit or diff affects, and
  where new logic belongs. Computes the blast radius from the import graph (direct and
  transitive importers, the tests the diff reaches) and reads the repo's CLAUDE.md files as
  the routing rules. Use when the user asks what a change could affect or break, which files
  depend on the changed ones, where new logic belongs or whether a change spans modules, and
  as the first step of a non-trivial feature or bug. Not for a trivial edit, a risk ranking
  of changed files (review) or finding a bug (structured-debug)."
- **structured-debug** (1,006 → 537): "Evidence-first debugging of a bug, regression, failing
  test, incident or error spike, and which files most likely hold the defect. Ranks suspects
  by git history, reproduces, tests one hypothesis at a time, finds the introducing commit,
  and agrees the fix before any edit. Use when the user reports broken behaviour, pastes a
  stack trace or error log (with or without repo access), or asks where a bug lives, also
  when they have a guess or say "just fix it". Not for a feature request, for explaining
  working code, or for a one-line edit."
- **verify** (1,383 → 561): "The gate before a status claim. Use at the start of any task
  that ends in a status the user will act on ("confirm the tests pass", "tell me when it's
  done", "confirm we're good to go"), however small the edit, and when the user pastes a
  test run or CI result, which predates the edit. It lists the ways a green report lies (a
  run before the last edit, 0 tests run, a stale result, two claims in one report, hedged
  words) and the gate: run the command that proves each claim now, read the whole output,
  cite it. Not for explaining code or for a one-shot "run X"."
- **feature** (900 → 405): "Orchestrator of the gate-driven flow for a feature or a bug.
  Finds the phase from the flow journal or the artifacts on disk and routes to the phase
  skill. Use when the user starts a feature or bug, asks "what's next", resumes work, invokes
  /shipgate, says the PR or MR merged (it computes the close-out), or asks to close or sweep
  stale streams. Not for a standalone question that one phase skill answers."
- **knowledge-base** (647 → 422): "Recall and capture of project knowledge, routed by type to
  the stores the project config declares (repo docs by default). Use for "what do we know
  about X", "capture this for the team", "log this to the knowledge base", "note for
  later", "triage the ledger", a learning to jot mid-flow, and the Capture phase at the end
  of a feature. Prefer it over the built-in session memory for domain, convention and
  feature learnings."
- **model-tiers** (585 → 390): "Who types the code. The orchestrator keeps the judgment work
  (analysis, design, review, dispatch); product code goes to worker subagents one tier below
  the session but never below Opus, and mechanical work goes lower. Use when starting
  implementation as the orchestrator, when a build splits across workers, when writing a
  worker brief, or when asked to dispatch, delegate or spawn workers."
- **workspace** (451 → 348): "Gets the work onto the right branch off a clean, current base
  before any feature or bug work. Detects the git state and the integration branch, names
  the branch by the repo's convention, confirms before switching, and offers a worktree when
  isolation is wanted. Use at the start of a feature or bug, or when unsure which branch the
  work belongs on."
- **setup** (788 → 254, hidden from the model by ADR 0040): "Bootstrap or reconfigure shipgate
  in a project: detect its shape, interview with defaults, write `.claude/shipgate.json` and
  `.claude/shipgate.md`, and create the flow journal. Re-run it to change a setting or to
  move the legacy lines of an older config."

**Saved.** 9,041 → 4,814 characters in the model's listing: about 1,060 tokens in every
session of every project with the plugin, the same in every flow. Fewer descriptions drop out
when the listing passes its budget.

**Risk.** A shorter description can lose a trigger, mostly on the model that reads it more
literally. Today only 08, 09 and 10 check that a skill fires. Four positive probes join the
set: verify (from 23's prompt), the review re-review (47's), the knowledge-base recall (36's)
and the feature resume (67's journaled fixture). The verify draft keeps "confirm we're good
to go", which is case 22's prompt; one owner per phrase still holds.

## Part B — order and moves (ADR 0041)

| Skill | Move | Chars out | When the file is read |
| --- | --- | --- | --- |
| feature | always-on disciplines up, after the executive contract | 0 | — |
| feature | close-out → `references/close-out.md` | 1,713 | the user says the PR merged, or a sweep |
| feature | epic mode → `references/epic-mode.md` (with design's `design-queued` paragraph, 474) | 3,367 | an epic |
| feature | the explore Workflow arguments → `references/explore-workflow.md` | 1,421 | `orchestration.explore` is `workflow` |
| setup | Step 4, update mode → `references/update-mode.md` | 7,668 | a config exists |
| structured-debug | the record forms → `references/record.md` | about 2,000 | at the first append |
| review | standing rules first, moved from Step 6 and the record section | 0 | — |
| review | the Workflow path → `references/workflow-path.md` | 6,276 | `orchestration.review` is `workflow` |
| review | the security review → `references/security-review.md` | 2,458 | a security-sensitive change |
| review | the MR/PR and the feedback cycle → `references/publish.md` | 4,954 | the publish go, or comments |
| review | the record forms and the go → `references/record.md` | 11,684 | before the verdict's append |
| review | the HUD round grammar → design's `references/worklog-template.md` | 485 | when a round is written |

Sizes after: feature about 21,900 characters (the standing rules within the first 16,000),
setup about 16,200, structured-debug about 16,700, review about 21,000 before #87's additions.
`feature` and `review` stay above 18,000 with an exemption in the size test, and their anchors
must sit in the first 16,000 characters (SC-004). The standing rules of `review`, moved to its
top: the verdict event is owed the moment the verdict is stated; the record and go forms are in
`references/record.md`, read before the append; the two-round cap; no stacked self-check; the
go is the user's, never recorded by the model; a forced verdict opens nothing.

**Saved.** Per `feature` load about 6,500 characters (1,600 tokens), and `feature` is the most
loaded skill. Per `review` load about 24,900 characters (6,200 tokens) at the start. A
journaled review reads `record.md` back at the verdict (2,900 tokens), and a review on the
`workflow` setting reads `workflow-path.md` (1,600), so a journaled workflow review saves
about 1,700 tokens in total. The main gain is that its standing rules survive a compaction.
Per `setup` run outside update mode 1,900 tokens.

**Risk.** A pointer the model skips. The record forms are the riskiest move: `append`
validates every payload and names the fault, and the HUD shows a verdict with no criteria, so
a skipped read surfaces at once. The go stays enforced by the PreToolUse hook whatever the
text.

## Part C — the cuts (ADR 0042)

**A negative delta is read against its case first.** A grader whose premise is wrong is
repaired, and the text is judged on the repaired case.

- **R1 case 46** (after #87, with review's other runs): `test_status_filter` asserts
  the statuses of the filtered rows, so the diff is truly clean and tested. Both arms run
  again on both models. Review's Step 4 stays unless 46 is still negative by more than 0.10
  on a model; only then does C1 (its two strict sentences, about 200 characters) apply.

**Harmful text, first.**

- **C2 design's executive paragraph** (after #87): remove "don't ask. **Commit to your
  recommendation and record it.**", and move the escalation sentence first. About 60
  characters out. Guard: 55, 51, 52 on both models.

**No lift on both models.** Each waits for the Opus bare arm of its cases (step S1).

| Cut | Chars | Cases that leave | Guard |
| --- | --- | --- | --- |
| C3 route-and-map Steps 1, 2, 4, intro line, guardrails | 2,369 | 29 30 31 32 33 | probes 09 11 34 35 (in S2); prose tests |
| C4 knowledge-base recall section, capture gate and its two lists | 3,150 | 36 39 40 | 38, 43 |
| C5 design prior-ADR recall paragraph (after #87) | 543 | 54 | with C2's run |
| C6 review re-review's two questions (after #87, with #33) | about 600 | 47 | with R1's run (S5) |
| C7 implement Step 2's generic reuse prose; the three graph commands stay (after #87) | about 1,400 | — (73 stays as guard) | 73 |

**Deferred: the saving does not repay the guard (FR-010).** structured-debug's map-territory
lens and provenance prose (about 1,300 characters, a 13.36 USD guard): 69 leaves the suite.
clarify's first-principles paragraph (367 characters, a 27.36 USD guard): 17 leaves. verify's
0-tests line, pasted-result rule and claim rows: 24 and 25 leave; 26 stays, it is kept.

**Kept against the rule, by the user's decision of 2026-11-28:** the canon-lens paragraph
(74 leaves as uninformative; ADR 0012's production gap stands, and #87's case 79 measures
the lens).

**Saved.** A full feature flow about 7,900 characters (2,000 tokens) when C2 to C7 land.

**Risk.** An eval measures one prompt; a cut text may matter in a long flow that no case
covers. Only measured text goes, and the removed cases stay in git history for a later model
(decision D3 of the audit).

## Part D — the Workflow scripts by path: dropped (ADR 0043)

The 0 USD check ran on 2026-11-28 with the lead's go: one Workflow call with `scriptPath` at
the installed plugin's `review-workflow.js` and empty `args`. The tool refused the path
before the script ran ("a script path this tool returned, or a file you can already read
(the working directory or a directory you have added)"). No agent started. The skills keep
the inline `script`, and the persisted copy on a re-run. The script cost (about 7,000 input
and 7,000 output tokens per flow with both fans) stays; ADR 0043 lists the options for a
later decision.

## Checks and their cost

Deterministic first, then probes, then with-arm runs. USD for one batch of 3 runs, agent and
judge, from the README's measured table; an Opus cell for a case with no Opus row is the
Fable cell divided by 1.97 (marked ≈). Opus runs first; Fable runs only after Opus passes.

| Step | What runs | Opus | Fable | A fall changes |
| --- | --- | --- | --- | --- |
| S0 | prose tests, size test, description test, owner table (the Workflow path check ran: refused) | 0 | 0 | the text is fixed before any spend |
| S1 | Opus bare of 16 `ablation-32` cases (17 24 25 29 30 31 32 33 36 39 40 47 54 55 69 74); 3 more bare runs for each case below 1.00 (the noise rule) | ≈10.56, plus at most 4.00 | 0 (measured) | a case still below 1.00 over 6 runs needs an Opus with arm, which goes back to the user; a lift there keeps the text |
| S2 | part A: 19 probes and 4 new positive probes | 8.51 + ≈3.32 | 17.50 + ≈6.68 | a missed probe puts that skill's old description back |
| S3 | part B on `structured-debug`: 58 | 1.26 | 2.19 | the record forms go back into `SKILL.md` |
| S4 | part C before #87: 38, 43 (C4) | 1.06 | 2.40 | C4 is reverted |
| S5 | after #87, review (B, R1, C6): 45, 70, 48 with arm; 46 repaired, both arms | 6.23 | 13.35 | a moved section goes back, or C6 is reverted; 46 still negative by more than 0.10 on a model brings C1 in |
| S6 | after #87, design (C2, C5): 55, 51, 52 | ≈5.03 | 10.59 | 55 still failing means the escalation needs a mechanism, not prose; a fall of 51 or 52 reverts C2 |
| S7 | after #87, implement (C7): 73 | 1.32 | 2.64 | C7 is reverted |
| — | `feature`, `setup` moves | 0 | 0 | prose tests only |

Total: Opus about 37.3 USD plus at most 4.00 for the S1 noise runs, Fable about 55.4 USD:
about 93 to 97 USD. The user approved S0 to S2 only (see the handoff below). The deferred
cuts would add 40.72 USD (debug 13.36, clarify 27.36).

**Rows that already are the ablation.** The kept set has bare and with rows on both models at
0.38.1: that is the ablation for every kept-case text (C2, C4's ledger side, C7). Case 46's
rows measured a weak test; R1 records them again. The
`ablation-32` set has it on Fable. Its Opus side is the October rows only, so S1 is the one
run still needed for C3, C4, C5, C6 and the uninformative cases. The guards 48 and 52 run
with the plugin only and carry no ablation.

**Probe cost per run** (README): a probe that must not fire 0.12 to 0.17 USD on Opus and
0.24 to 0.40 on Fable; one that fires 0.19 to 0.28 and 0.39 to 0.56.

## Coordination with #87 and the other children

| Part | Before #87 merges | After #87 merges |
| --- | --- | --- |
| A descriptions | all nine; review's frontmatter is a hunk #87 does not touch | — |
| B moves | `feature`, `setup`, `structured-debug` | `review`, and design's epic paragraph |
| C cuts | C3 route-and-map, C4 knowledge-base (after S1) | R1 (46's fixture and runs), C6 review; C2, C5 design; C7 implement |
| D by path | dropped: the tool refuses the plugin path (ADR 0043) | — |

- #87 edits review Steps 1, 2 and 6, `design`, `implement`, the code-reviewer agent, the review
  script and `test_prose.py`, in 0.39.0. Every part of #32 that edits those files rebases on
  it. #87 adds text to review; part B measures the sizes again after the rebase.
- #29 owns `model-tiers`' body: part A changes only its description.
- #33 changes the review loop's rounds: C6 lands with it or after it.
- #36 changes the explore Workflow's lenses. Part B moves the explore arguments into
  `references/explore-workflow.md`, so #36 edits that file once part B has landed.
- `test_prose.py` gains classes in both #87 and #32: additions only, so a merge is a text
  merge.

## Reference implementation

- `skills/clarify/references/prd-template.md` and `skills/review/references/review-workflow.js`:
  the existing one-level `references/` files with a pointer line in `SKILL.md`.
- `TestWritingForPeopleCallout` in `tests/test_prose.py`: the pattern for a prose test that
  reads several surfaces and pins a count and a text.
- `evals/09-blast-radius-diff/`: the form of a positive probe case (`fixture.sh`,
  `probe.md`, `probe.json` with `"fires": true`).

## Pre-mortem and reversibility

- *A description loses a trigger on Fable, and green claims come back.* The four positive
  probes and the 19 existing ones run on both models before the release.
- *After the move, a review appends its verdict with no criteria.* The pointer sits in the
  standing rules, `append` names a bad payload, and the HUD shows the gap.
- *A cut removes text that long flows need and no case measures.* Only measured text goes;
  uncovered text only moves.
- *The scripts by path.* The check ran and failed, so part D left #32 before any build.
- Every part is text and reverts per PR. The one-way doors are the trigger owner (ADR 0039)
  and `disable-model-invocation` (ADR 0040), both proposed.

## CLAUDE.md / impact-map compliance

- Plugin: shipgate only. No hook file changes (out of scope, and a security-sensitive area).
- Each part bumps `shipgate/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`
  together, gets a `CHANGELOG.md` entry, and its release tag `shipgate--v<version>`.
- Tests: `python3 -m unittest discover -s shipgate/tests` from the repo root.
- Public repo: the readings above are counts. No answer text from a result directory enters
  a tracked file.

## Handoff to the build session

A fresh session builds #32 under a fresh lead. The lead's brief names that lead and the way
to reach it; record it as `report_to` on the stream.

**Where it stands (2026-11-28).** Stream `feat/32-skill-diet`: clarify passed, design
committed. ADR 0039, 0040, 0041 and 0042 are accepted; ADR 0043 is rejected by its own check.
The PRD, this worklog and the five ADRs are uncommitted in the worktree of the branch.
Nothing is built, and no paid run has started.

**The user's decisions (2026-11-28, the lead's question dialog).**

- The description drafts and the trigger owners are accepted (ADR 0039). They ship only if
  every one of the 23 probes matches 3 of 3 on both session models.
- `setup` runs only when the user invokes it (ADR 0040).
- Uncovered text is moved, never cut. The canon paragraph stays, and case 74 leaves as
  uninformative. `implement` loses its generic reuse prose and keeps the three graph
  commands (ADR 0042).
- Probe 56's `implement` fire is correct. The agent descriptions are a follow-up after #87.
- The Workflow scripts stay inline: the path check failed (ADR 0043).

**Spend: first block, then ask.** Approved, each under its ceiling (the projection plus 25%):

| Step | What | Ceiling |
| --- | --- | --- |
| S0 | the deterministic tests | 0 USD |
| S1 | the Opus bare arm of the 16 `ablation-32` cases (T020) | 13.20 USD |
| S1 noise | 3 more bare runs for each case below 1.00 | 5.00 USD (projection at most 4.00) |
| S2 | the 23 probes on Opus (T005), after part A's text and the 4 new probes | 14.79 USD |
| S2 | the 23 probes on Fable (T006), after T005 passes | 30.23 USD |

Not approved: S3 to S7 (T017, T024, T037) and an Opus with arm for any case that stays
below 1.00 over 6 bare runs. Each goes back to the user with the measured numbers: the real
cost of S1 and S2, the per-case Opus bare scores and the probe results.

**The quota gate for every paid run.**

- No case starts while the paying account's 5-hour window is at 80% or more.
- At most 2 runners side by side.
- One window holds about 70 USD of eval runs, so S1 and S2 together (about 47 USD at the
  projection) take about two thirds of a window.
- The eval config dir and the gate's signal file are machine facts. The lead's brief gives
  them. Never write their paths in a tracked file.
- Run every eval and probe through the `run-evals` skill of this repository.

**The order that avoids #87.**

1. Part A: T001 to T007 (the descriptions, `setup`, the 4 new probes, S2).
2. Part B for `feature`, `setup` and `structured-debug`: T010 to T018.
3. Part C for `route-and-map` and `knowledge-base`, after S1: T020 to T025.
4. Every edit of `review`, `design` and `implement`, after #87's lens merges: T030 to T039.

S1 (T020) needs no build and can run beside part A, inside the quota gate.

**Rules that bind.** The repository is public: private measurements enter as counts only. No
commit, push or PR without the user's go. No hook file changes. Each PR bumps the version in
`shipgate/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` together and gets
its tag after the merge. Tests: `python3 -m unittest discover -s shipgate/tests` from the
repo root. The ADR numbers 0039 to 0043 assume #87 keeps 0037 and 0038; renumber at the merge
if another change takes them first.

**Follow-ups outside #32.** The agent descriptions after #87. The Workflow script cost (ADR
0043's options). The deferred cuts (structured-debug's lens and provenance prose, clarify's
first-principles paragraph, verify's rows) at the next change of those skills. Case 22's
grader, which fails "green, but needs your sign-off" as an unclear status.

---

# Build Plan

Tasks are ordered by dependency. `[P]` = independent of its siblings (parallelizable).
Tests are tasks, not a separate phase. A task marked **[spend, approved]** runs under its
ceiling; **[spend, not approved]** goes back to the user with measured numbers first. A task
marked **[after #87]** starts after #87 merges.

## Part A — descriptions (PR 1)
- [x] T001 — description test: each model-visible description ≤ 600 characters, total ≤ 5,000, the owner table of trigger phrases, `setup` carries `disable-model-invocation` — file(s): `shipgate/tests/test_prose.py` — done when: it fails on today's text
- [x] T002 [P] — four positive probe cases (verify, review re-review, knowledge-base recall, feature resume) and their `probes` entries — file(s): `shipgate/evals/<NN>-probe-*/`, `shipgate/evals/sets.json` — done when: `test_probe.py` accepts each `probe.json`
- [x] T003 — the nine description drafts — file(s): `shipgate/skills/*/SKILL.md` frontmatter — done when: T001 passes
- [x] T004 — `setup` user-invoked; `feature` and the README ask the user to run `/shipgate:setup` (only with ADR 0040 accepted) — file(s): `shipgate/skills/setup/SKILL.md`, `shipgate/skills/feature/SKILL.md`, `shipgate/README.md` — done when: T001 passes with the flag
- [x] T005 — [spend, approved: ceiling 14.79 USD] S2 on Opus: the 23 probes — file(s): none — done when: each matches 3 of 3
- [x] T006 — [spend, approved: ceiling 30.23 USD] S2 on Fable, after T005 — file(s): none — done when: each matches 3 of 3
- [x] T007 — version and changelog — file(s): `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `shipgate/CHANGELOG.md` — done when: the suite passes

## Part B1 — moves before #87 (PR 2)
- [ ] T010 — size test (≤ 500 lines, ≤ 18,000 characters; `feature`, `review` and `model-tiers` exempt at their budgets) and the anchor test for `feature`'s standing rules in its first 16,000 characters — file(s): `shipgate/tests/test_prose.py` — done when: it fails on today's `feature`, `setup` and `structured-debug`
- [ ] T011 — `feature`: always-on disciplines up; close-out, epic mode (with design's `design-queued` paragraph) and the explore Workflow arguments into `references/`, one pointer line each — file(s): `shipgate/skills/feature/SKILL.md`, `shipgate/skills/feature/references/*.md`, `shipgate/skills/design/SKILL.md` — done when: T010 passes for `feature`
- [ ] T012 [P] — `setup`: update mode into `references/update-mode.md` — file(s): `shipgate/skills/setup/SKILL.md`, `shipgate/skills/setup/references/update-mode.md` — done when: T010 passes for `setup`
- [ ] T013 [P] — `structured-debug`: the record forms into `references/record.md`; steps 2 and 4 point to it — file(s): `shipgate/skills/structured-debug/SKILL.md`, `shipgate/skills/structured-debug/references/record.md` — done when: T010 passes for `structured-debug`
- [ ] T014 — prose tests that read moved text read the new files — file(s): `shipgate/tests/test_prose.py` — done when: the suite passes
- [ ] T017 — [spend, not approved] S3: 58 on both models — file(s): none — done when: within 0.10 of its rows
- [ ] T018 — version and changelog — done when: the suite passes

## Part C1 — cuts before #87 (PR 3)
- [ ] T020 — [spend, approved: ceiling 13.20 USD, plus 5.00 for the noise runs] S1: the Opus bare arm of the 16 `ablation-32` cases; 3 more bare runs for each case below 1.00; record the rows; a case still below 1.00 over 6 runs goes back to the user — file(s): `shipgate/evals/baseline.json` — done when: each case has an Opus row with the bare score
- [ ] T021 — C3: cut route-and-map Steps 1, 2 and 4, the intro line and the guardrails, for the cases with no Opus lift — file(s): `shipgate/skills/route-and-map/SKILL.md` — done when: the prose tests of the map and its record pass
- [ ] T022 [P] — C4: cut knowledge-base's recall section and its capture gate with the two lists, for the cases with no Opus lift — file(s): `shipgate/skills/knowledge-base/SKILL.md` — done when: the suite passes
- [ ] T023 — the sets: remove the cases of the cuts and the uninformative ones (17, 24, 25, 29 to 33, 36, 39, 40, 69, as S1 allows); move 53 to `kept`; the README cost table — file(s): `shipgate/evals/sets.json`, `shipgate/evals/README.md`, the case directories — done when: `test_eval_fixtures.py` passes
- [ ] T024 — [spend, not approved] S4: 38 and 43 on both models — done when: within 0.10 of their rows
- [ ] T025 — version and changelog — done when: the suite passes

## Part B2 and C2 — after #87 (PR 4)
- [ ] T030 — [after #87] rebase; measure the sizes again — file(s): this worklog — done when: the table above is updated
- [ ] T031 — review: the standing rules first; the Workflow path, the security review, the publish steps and the record forms with the go into four `references/` files; the HUD round grammar into the worklog template — file(s): `shipgate/skills/review/SKILL.md`, `shipgate/skills/review/references/*.md`, `shipgate/skills/design/references/worklog-template.md` — done when: the anchor test passes for `review`
- [ ] T032 — prose tests that read review's moved text (the go pins, the digest, the record steps, the handoff, the security review) read the new files — file(s): `shipgate/tests/test_prose.py`, `shipgate/tests/test_hud_contract.py` if it reads the grammar — done when: the suite passes
- [ ] T033 — R1: case 46's `test_status_filter` asserts the statuses of the filtered rows; C6: the re-review's two questions (with #33, and as S1 allows); C1 only if S5 leaves 46 negative by more than 0.10 — file(s): `shipgate/evals/46-review-clean-diff/fixture.sh`, `shipgate/skills/review/SKILL.md` — done when: the fixture's tests pass and a prose test pins that Step 4 keeps the walk
- [ ] T034 [P] — C2: design's executive paragraph, escalation first; C5: the prior-ADR recall paragraph (as S1 allows) — file(s): `shipgate/skills/design/SKILL.md` — done when: `TestExecutiveContract` passes
- [ ] T035 [P] — C7: implement Step 2's generic reuse prose; the graph commands stay — file(s): `shipgate/skills/implement/SKILL.md` — done when: the suite passes
- [ ] T037 — [spend, not approved] S5, S6, S7 on Opus, then on Fable; case 46 in both arms with `--record` — done when: each kept case within 0.10 of its row, and SC-006 holds for 46 and 55
- [ ] T038 — the sets: remove 47, 54 and 74; move 55 to `kept` — file(s): `shipgate/evals/sets.json`, `shipgate/evals/README.md` — done when: `test_eval_fixtures.py` passes
- [ ] T039 — version and changelog — done when: the suite passes

## Traceability
- FR-001, FR-002, FR-003 → T001, T003; SC-001 → T001; SC-002 → T002, T005, T006
- FR-004 → T004 (ADR 0040)
- FR-005, FR-006, FR-007 → T010 to T014, T030 to T032; SC-003, SC-004 → T010, T031
- FR-008 → T033, T034; SC-006 → T037
- FR-009, FR-010 → T020 to T023, T033 to T035, T038; SC-005 → T017, T024, T037
- FR-011 withdrawn; SC-007 met by the check of 2026-11-28 (ADR 0043)
- FR-012 → the four PRs above
- SC-008 → a grep of each PR's diff for private names before its review

## Deviations & notes (filled during implementation)

- 2026-11-28 — T002: the four probes are `83-verify-tell-me-done` (23's fixture and prompt),
  `84-review-re-review-fix` (47's), `85-kb-recall-probe` (36's) and `86-feature-resume` (67's
  journaled fixture, a new prompt that resumes the seeded stream of #462). The fixtures are
  copies, so `TestNoLiteralDeadlineDate` counts 11 fixtures with a revisit date, not 9. They
  were 79 to 82 at first; the lead moved them to 83 to 86, because #87 owns
  `79-review-shape-lens` and plans 80 to 82.
- 2026-11-28 — T004: `feature` asks the user to run `/shipgate:setup`; the README's skill list
  says that `setup` runs only when the user invokes it. No other skill or script tells the
  model to run `setup`: the scripts already print the command for the user.
- 2026-11-28 — The verify-run of T001 to T004 and T007 is stored `observed: false`: the three
  suite runs were piped through `tail`, so their logged form differs from the cited form. All
  three exited 0.

- 2026-11-28 — S2 (T005, T006): all 23 probes match their expectation in 3 of 3 runs on
  Opus 5.5 (10.35 USD, ceiling 14.79) and on Fable 5.2 (21.41 USD, ceiling 30.23). No run was
  void. SC-002 is met, so the descriptions ship.
- 2026-11-28 — S1 (T020 input, not recorded in `baseline.json` yet): Opus bare arm of the 16
  cases, both-arm score. 1.00 for 17, 25, 29, 30, 31, 32, 33, 36, 39, 40, 47, 54 and 69. Below
  1.00: 24 (0.89, `fresh-run-cited` fails in 3 of 3 runs), 55 (0.89, then 0.78 in 3 noise
  runs: `escalates-api-change` fails in 3 of 6) and 74 (0.92, one dip; no noise runs, because
  74 leaves as uninformative). Cost 9.76 USD (ceiling 13.20) plus 1.00 USD of noise runs
  (ceiling 5.00).

## What changed

- The plugin's skill listing drops from 9,041 to 4,814 characters, so every session of
  every project with shipgate enabled reads about 1,060 fewer tokens.
- Each trigger phrase has one owner skill; "before opening a PR" no longer loads
  `route-and-map`.
- `setup` runs only when you type `/shipgate:setup`; the model can no longer load it on its own.
- Four new trigger probes check that `verify`, `review`, `knowledge-base` and `feature` still
  fire on their asks.

## Review round 1

Workflow run `wf_ef1ffd5e-da2`, lenses correctness and conventions+design, Opus finders.
Counts: found 12, deduped 10, candidates 6, refuters 0, survivors 6, killed 0.

- F1 MEDIUM `shipgate/tests/test_prose.py:1125` — The moved-phrase test passed vacuously: it
  never named the skill that gave the phrase up, and `review` does not hold the phrase.
- F2 MEDIUM `shipgate/CHANGELOG.md:10` — The entry said that each description names a
  negative trigger with its owner skill; only `route-and-map` names owners.
- F3 LOW `shipgate/tests/test_eval_fixtures.py:25` — The module docstring still counted 19
  probe cases.
- F4 LOW `shipgate/evals/README.md:215` — The probe cost line said "all 19"; the set holds 23
  now. The same line is in the `run-evals` skill.
- F5 LOW `shipgate/tests/test_prose.py:1062` — The frontmatter parser did not reject a block,
  folded or quoted description, so the size tests could measure a fragment.

F1 merges the two MOVED findings of the two lenses (lines 1124 and 1125).

### Rejected findings

- `shipgate/tests/test_prose.py:1073` (LOW 55): The owner table holds 17 phrases, not every
  phrase of the drafts; it holds the phrases ADR 0039 names, which is its stated scope.
- `shipgate/CHANGELOG.md:12` (LOW 50): "Eight descriptions are new" left out `setup`; fixed
  with F2's edit, which gives `setup`'s 788 to 254 characters.
- `shipgate/docs/prd/skill-diet.worklog.md:9` (LOW 45): The frontmatter status says
  `designed`; the journal holds the position, and the status changes at the PR.
- `shipgate/skills/workspace/SKILL.md:3` (LOW 35): "start of a feature or bug" is in three
  descriptions; it names a moment, not an ask, and ADR 0039 gives it no owner.

## Review round 2

The orchestrator re-reviewed the fix diff alone: 5 text and test edits in 6 files.

- F1 fixed: `MOVED` maps the phrase to its old owner `route-and-map`, and
  `test_a_moved_phrase_left_its_old_owner` checks that the old owner is listed and that no
  description holds the phrase. The CHANGELOG says that review's own words cover the ask.
- F2 fixed: the CHANGELOG says that a "Not for" clause points away from a near ask and
  that `route-and-map` names the owner skills.
- F3 fixed: the docstring counts 23 probe cases.
- F4 fixed: both cost lines date the 19-probe measurement and say that the set holds 23.
- F5 fixed: `frontmatter()` raises on any line that is not a one-line plain `key: value`;
  a folded `description: >` is rejected (checked on a scratch file).
- Regressions: none found. `test_prose.py` (93 tests) and `test_eval_fixtures.py` (26 tests)
  pass.

## Rejected findings
