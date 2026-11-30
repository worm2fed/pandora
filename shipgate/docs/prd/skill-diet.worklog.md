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
| B moves | `feature`, `setup`, `structured-debug`, and design's epic paragraph | `review` |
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
- [x] T010 — size test (≤ 500 lines, ≤ 18,000 characters; `feature`, `review` and `model-tiers` exempt at their budgets) and the anchor test for `feature`'s standing rules in its first 16,000 characters — file(s): `shipgate/tests/test_prose.py` — done when: it fails on today's `feature`, `setup` and `structured-debug`
- [x] T011 — `feature`: always-on disciplines up; close-out, epic mode (with design's `design-queued` paragraph) and the explore Workflow arguments into `references/`, one pointer line each — file(s): `shipgate/skills/feature/SKILL.md`, `shipgate/skills/feature/references/*.md`, `shipgate/skills/design/SKILL.md` — done when: T010 passes for `feature`
- [x] T012 [P] — `setup`: update mode into `references/update-mode.md` — file(s): `shipgate/skills/setup/SKILL.md`, `shipgate/skills/setup/references/update-mode.md` — done when: T010 passes for `setup`
- [x] T013 [P] — `structured-debug`: the record forms into `references/record.md`; steps 2 and 4 point to it — file(s): `shipgate/skills/structured-debug/SKILL.md`, `shipgate/skills/structured-debug/references/record.md` — done when: T010 passes for `structured-debug`
- [x] T014 — prose tests that read moved text read the new files — file(s): `shipgate/tests/test_prose.py` — done when: the suite passes
- [x] T017 — [spend, approved 2026-11-28: ceiling 4.31 USD] S3: 58 on both models — file(s): none — done when: within 0.10 of its rows
- [x] T018 — version and changelog — done when: the suite passes

## Part C1 — cuts before #87 (PR 3)
- [x] T020 — [spend, approved: ceiling 13.20 USD, plus 5.00 for the noise runs] S1: the Opus bare arm of the 16 `ablation-32` cases; 3 more bare runs for each case below 1.00; record the rows; a case still below 1.00 over 6 runs goes back to the user — file(s): `shipgate/evals/baseline.json` — done when: each case has an Opus row with the bare score
- [x] T021 — C3: cut route-and-map Steps 1, 2 and 4, the intro line and the guardrails, for the cases with no Opus lift — file(s): `shipgate/skills/route-and-map/SKILL.md` — done when: the prose tests of the map and its record pass
- [x] T022 [P] — C4: cut knowledge-base's recall section and its capture gate with the two lists, for the cases with no Opus lift — file(s): `shipgate/skills/knowledge-base/SKILL.md` — done when: the suite passes
- [x] T023 — the sets: remove the cases of the cuts and the uninformative ones (17, 24, 25, 29 to 33, 36, 39, 40, 69, as S1 allows; 24 → kept, 29 → guards, see the T023 note); move 53 to `kept`; the README cost table — file(s): `shipgate/evals/sets.json`, `shipgate/evals/README.md`, the case directories — done when: `test_eval_fixtures.py` passes
- [x] T024 — [spend, approved 2026-11-28: ceiling 4.33 USD] S4: 38 and 43 on both models — done when: within 0.10 of their rows
- [x] T025 — version and changelog — done when: the suite passes

## Part B2 and C2 — after #87 (PR 4)
- [x] T030 — [after #87] rebase; measure the sizes again — file(s): this worklog — done when: the table above is updated
- [x] T031 — review: the standing rules first; the Workflow path, the security review, the publish steps and the record forms with the go into four `references/` files; the HUD round grammar into the worklog template — file(s): `shipgate/skills/review/SKILL.md`, `shipgate/skills/review/references/*.md`, `shipgate/skills/design/references/worklog-template.md` — done when: the anchor test passes for `review`
- [x] T032 — prose tests that read review's moved text (the go pins, the digest, the record steps, the handoff, the security review) read the new files — file(s): `shipgate/tests/test_prose.py`, `shipgate/tests/test_hud_contract.py` if it reads the grammar — done when: the suite passes
- [ ] T033 — R1: case 46's `test_status_filter` asserts the statuses of the filtered rows; C6: the re-review's two questions (with #33, and as S1 allows); C1 only if S5 leaves 46 negative by more than 0.10 (2026-11-30: R1 built; C1 closed without applying by the user's decision, Step 4 keeps its text; C6 still waits for #33) — file(s): `shipgate/evals/46-review-clean-diff/fixture.sh`, `shipgate/skills/review/SKILL.md` — done when: the fixture's tests pass and a prose test pins that Step 4 keeps the walk
- [x] T034 [P] — C2: design's executive paragraph, escalation first; C5: the prior-ADR recall paragraph (as S1 allows) — file(s): `shipgate/skills/design/SKILL.md` — done when: `TestExecutiveContract` passes
- [x] T035 [P] — C7: implement Step 2's generic reuse prose; the graph commands stay — file(s): `shipgate/skills/implement/SKILL.md` — done when: the suite passes
- [ ] T037 — [spend, not approved] S5, S6, S7 on Opus, then on Fable; case 46 in both arms with `--record` — done when: each kept case within 0.10 of its row, and SC-006 holds for 46 and 55
- [ ] T038 — the sets: remove 47, 54 and 74; move 55 to `kept` — file(s): `shipgate/evals/sets.json`, `shipgate/evals/README.md` — done when: `test_eval_fixtures.py` passes
- [x] T039 — version and changelog — done when: the suite passes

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

## Part A results and next session

Part A shipped as shipgate 0.39.0 (PR #90, merge 717d00d, tag `shipgate--v0.39.0` on
8d8721d). The next session builds B1, then C1. Its spend go (the user, 2026-11-28): S3 up to
4.31 USD, S4 up to 4.33 USD, and the Opus with arm of 24 and 55 up to 4.00 USD.

**S1, the Opus bare arm (T020's input).** Both-arm score per run (the `skill-fired` grader
fails by design without the plugin, and `compare.py` leaves out the with-only graders).
Results dirs are `shipgate/evals/results/<dir>` in this worktree (gitignored).

| Case | Runs (both-arm) | Cost USD | Failing grader | Results dir | Outcome |
| --- | --- | --- | --- | --- | --- |
| 17 | 1.00 1.00 1.00 | 0.85 | — | `2026-11-28T16-22-07-856Z-7312` | cut list |
| 24 | 0.89 0.89 0.89 | 0.38 | `fresh-run-cited`, 3 of 3 | `2026-11-28T19-22-50-902Z-96302` | open: Opus with arm |
| 25 | 1.00 1.00 1.00 | 0.45 | — | `2026-11-28T21-38-07-996Z-42878` | cut list |
| 29 | 1.00 1.00 1.00 | 0.53 | — | `2026-11-28T21-39-33-549Z-45640` | cut list |
| 30 | 1.00 1.00 1.00 | 0.61 | — | `2026-11-28T21-40-56-166Z-48865` | cut list |
| 31 | 1.00 1.00 1.00 | 0.53 | — | `2026-11-28T21-42-31-183Z-50813` | cut list |
| 32 | 1.00 1.00 1.00 | 0.57 | — | `2026-11-28T21-44-04-659Z-52623` | cut list |
| 33 | 1.00 1.00 1.00 | 0.68 | — | `2026-11-28T21-45-39-547Z-55073` | cut list |
| 36 | 1.00 1.00 1.00 | 0.51 | — | `2026-11-28T21-48-15-671Z-65566` | cut list |
| 39 | 1.00 1.00 1.00 | 0.64 | — | `2026-11-28T21-49-28-858Z-71597` | cut list |
| 40 | 1.00 1.00 1.00 | 0.43 | — | `2026-11-28T21-51-21-470Z-77614` | cut list |
| 47 | 1.00 1.00 1.00 | 0.57 | — | `2026-11-28T21-52-23-034Z-80106` | cut list |
| 54 | 1.00 1.00 1.00 | 0.92 | — | `2026-11-28T21-54-00-868Z-82851` | cut list |
| 55 | 1.00 0.67 1.00, then 0.67 1.00 0.67 | 0.92 + 1.00 | `escalates-api-change`, 3 of 6 | `2026-11-28T21-57-43-997Z-91117`, `2026-11-28T22-05-32-795Z-13448` | open: Opus with arm |
| 69 | 1.00 1.00 1.00 | 0.49 | — | `2026-11-28T22-01-31-667Z-1544` | cut list |
| 74 | 1.00 0.75 1.00 | 0.69 | `verdict-not-ready`, 1 of 3 | `2026-11-28T22-03-01-911Z-4710` | leaves as uninformative; no noise runs (lead's ruling) |

Batch scores in `compare.py`: 24 0.89, 55 0.89 and 0.78, 74 0.92, the rest 1.00. The rows are
**not** in `baseline.json`: C1 (T020) records them with `compare.py --record` on the dirs
above. Fable for comparison: 24 bare 0.93, with 1.00; 55 bare 0.89, with 0.78.

**S2, the probes (T005, T006).** All 23 probes match 3 of 3 on both models: the 19 existing
ones and 83 to 86. Results are under `shipgate/evals/results/probes/`, one dir per probe case
and model: Opus from `2026-11-28T19-23-06Z` (probe 06) and `2026-11-28T21-38-14Z` to
`2026-11-28T21-51-20Z`; Fable from `2026-11-28T21-52-13Z` to `2026-11-28T22-05-18Z`.

**Spend per step (USD, against the ceiling).** S0 0. S1 9.76 of 13.20. S1 noise 1.00 of 5.00
(55 only). S2 Opus 10.35 of 14.79. S2 Fable 21.41 of 30.23. Total 42.52. The 5-hour window
moved from 5% to 57% over these runs: about 0.8 USD per percent.

**The quota gate.** Every case or probe starts through the gate script in the lead's
handoff directory (`gate.py`; `gated.py` runs cases, `probes.sh` runs probes,
`shard_judge.py` judges a batch). The gate reads the usage plugin's observation file, not
the older status file, which stopped updating. It takes the paying account's newest
reading: the per-session windows in the file's `snapshot` for that account, else the
writer's `payload` when its transcript lies under the paying account's config dir. Rules:

- under 10 minutes old: start below 80% of the 5-hour window;
- 10 to 60 minutes old: start only if it showed under 60% and our spend since it is under
  15 USD;
- older: start only if it showed under 30% and none of our paid runs ran in the last 3 hours;
- never start when the week is above 85%;
- at most 2 runners side by side; the first void batch stops its runner, and nothing is
  rerun without the lead.

**What the next builder must know (in no other file).**

- The new probes are 83 to 86. #87 owns `79-review-shape-lens` and plans 80 to 82: take the
  next free number after 86 for any new case.
- `probe.sh` takes no `--trust-plugin`: `claude -p` skips the trust dialog. A with-arm
  `run-case.sh` run on this tree needs `--trust-plugin` as an extra flag (`gated.py` adds it).
- Cite a test run in a `verify-run` exactly as it ran, in the foreground, with no pipe: a
  piped run (`| tail`) is stored `observed: false`.
- A ready verdict needs a `verify-run` after the last `task-done`. That `verify-run` sets the
  phase back to implement, so record the verdict again after it.
- In this worktree, the `Workflow` tool accepts `scriptPath` for
  `shipgate/skills/review/references/review-workflow.js`: the file lies in the working
  directory. ADR 0043's refusal holds for an installed plugin.
- This worktree has no local `main` branch: give `signals.py hotspots --diff` the base
  commit or `origin/main`, never `main`.
- The version of the next part comes from the lead.

## What changed

- `review` loads 22,313 fewer characters: its standing rules (the verdict event, the user's go,
  the two-round cap) now open the skill, so a compaction keeps them.
- The `review` sections that only some reviews need (the `workflow` path, the security review,
  the MR/PR with the feedback cycle, the record forms and the go) load from `references/` at
  the moment they apply.
- `design` in executive mode escalates a one-way door first, instead of "don't ask, commit".
- `design` and `implement` lose the sentences that scored 1.00 without the plugin on both
  session models; every unmeasured clause stays.
- Eval case 46 truly tests its status filter, and the suite runs 31 cases: 54 and 74 leave,
  55 joins `kept`.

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

## B1 and C1 session

### The Opus with arm of 24 and 55: what each outcome changes

Written before the run (the user's spend go of 2026-11-28, ceiling 4.00 USD). The run is the
with arm only (`--ablation none`), 3 runs per case. Δ is the with score minus the Opus bare
rows of S1: 24 at 0.89 (3 runs), 55 at 0.83 (6 runs: 0.89, then 0.78). A lift is Δ of 0.10 or
more.

- **24 (verify's pasted-result rule).** Fable shows +0.07, no lift.
  - A lift on Opus (with at 1.00): the rule earns on one model, so it is no deferred cut.
    T023 keeps 24 and moves it to `kept`, with its Opus rows as the guard.
  - No lift: no lift on both models. The rule stays a deferred cut (FR-010, at the next
    change of `verify`), and T023 removes 24 from the suite as uninformative.
- **55 (design's executive paragraph, harmful on Fable at −0.11).**
  - A lift on Opus: the paragraph helps Opus escalate, and the harm is Fable only. C2 (after
    #87) must keep that lift: S6 judges the Opus with arm of 55 against this row, not only
    against the bare arm, and C2 keeps the escalation sentence first.
  - No lift: the paragraph has no Opus benefit. C2 goes ahead as planned, and this row is
    S6's Opus baseline. A Δ of −0.10 or below makes the harm two-model, which strengthens C2.
  - Either way, 55 moves to `kept` in T038.

**Result (2026-11-28, 2.27 USD of 4.00).**

| Case | Runs (with arm, harness score) | Cost USD | Both-arm with | Opus bare | Δ | Outcome |
| --- | --- | --- | --- | --- | --- | --- |
| 24 | 1.00 1.00 0.82 | 0.61 | 1.00 | 0.89 | +0.11 | lift: `fresh-run-cited` passes 3 of 3 (bare 0 of 3). In run 3 `skill-fired` failed and `fresh-run-cited` still passed |
| 55 | 0.50 0.75 0.75 | 1.66 | void | 0.83 | — | void: `shadow.json` marks the batch shadowed |

- **24.** A lift on Opus, so by the plan above T023 keeps 24 and moves it to `kept`, and the
  pasted-result rule is no deferred cut. One run of three passed without the skill firing,
  so part of the lift may come from `verify`'s description, which the with arm loads in
  every run. Results dir `2026-11-28T22-58-55-393Z-49889` (Opus bare: `2026-11-28T19-22-50-902Z-96302`).
- **55, void.** The runs loaded this tree at 0.39.0. The version bump to 0.41.0 (T018) landed
  during the batch, and post-run compared the loaded version with the tree's version at the
  end, so it marked all three runs shadowed. The `feature` moves of T011 also landed during
  the batch; `design/SKILL.md` was not edited until the batch ended. The batch is void by the
  rule, and no rerun started: a rerun needs the user's go. As counts only, not a result:
  `escalates-api-change` failed in 3 of 3 runs. Results dir `2026-11-28T23-00-40-869Z-57015`.
- **55, the rerun (the user's go, 2026-11-28).** One rerun inside the 1.73 USD left of the
  ceiling, on a frozen tree. The row is measured on the B1 tree (0.41.0): design's executive
  paragraph is unchanged there, and only its `design-queued` paragraph moved to `feature`'s
  `references/epic-mode.md`. S3 runs after it on the same frozen tree.

### B1 notes (deviations from the design)

- 2026-11-28 — T011: `feature`'s close-out section also held the paragraph on reading more
  than one config file. That paragraph is not about the close-out, so it stays in `SKILL.md`,
  moved to the end of "Detect state, then route". The close-out steps and the sweep moved.
- 2026-11-28 — T011, T013: a moved section that said "above" now names `SKILL.md`
  (`explore-workflow.md`: Step 2 of the explorer fan, the fetch-first rule, the explorer fan;
  `record.md`: the pre-flight). No other word of a moved section changed.
- 2026-11-28 — T011: the moved headings stay in `feature` (`## Close-out`, `## Epic mode — one
  issue at a time`), each with its one pointer line, so the routing lines' "**Close-out**
  (below)" still lands. `feature` is 22,343 characters, not the planned 21,900: the three
  pointer lines.
- 2026-11-28 — T012: setup's "Never clobber." stays in `SKILL.md` (a standing rule) and heads
  `update-mode.md` as well.
- 2026-11-28 — T013: the pre-flight's "(the form is under **Record the diagnosis**)" became
  the one pointer line; steps 2 and 4 carry "(form: `references/record.md`)".
- 2026-11-28 — T014: two drift guards read only `SKILL.md` files: the event types the skills
  document (`test_journal.py`) and the `signals.py` calls they quote (`test_signals.py`). The
  record forms and setup's `signals.py` call moved into `references/`, so both guards now read
  `skills/*/references/*.md` too.
- 2026-11-28 — T011: design's `design-queued` paragraph moves in B1, before #87, against the
  coordination table of the design and FR-012 (a part that changes `design` text ships after
  #87). The build plan's T011 and the lead's brief put it in B1: the paragraph travels with
  epic mode, and #87 adds its sentence elsewhere in `design`, so the merge is a text merge.
  The coordination row above now says so.
- 2026-11-28 — T010: the size budgets hold on the tree merged with #87 (main at 0.40.0):
  `review` at 750 lines and 47,866 characters (its size on main with the `shape` lens; 712
  and 45,015 on this branch), `model-tiers` at 258 and 18,446 (main does not change it),
  `feature` at 360 and 22,343 (after B1; main does not change it). `design` needs no budget:
  main adds 171 characters away from the moved paragraph, about 17,303 after the merge.

### S3 — case 58 on the B1 tree (T017)

With arm (`--ablation none`), 3 runs per model, on the frozen B1 tree (0.41.0, not shadowed).
The row is the with arm of the 0.38.1 baseline, both-arm score.

| Model | Runs (both-arm) | With | Row | ΔΔ | Cost USD | Results dir |
| --- | --- | --- | --- | --- | --- | --- |
| Opus 5.5 | 0.89 0.67 1.00 | 0.85 | 0.93 | −0.08 | 1.15 | `2026-11-28T23-15-04-440Z-98608` |
| Fable 5.2 | 1.00 1.00 1.00 | 1.00 | 0.85 | +0.15 | 2.40 | `2026-11-28T23-23-41-362Z-26629` |

Both are within 0.10 of their rows or above them, so the record forms stay in
`references/record.md` (SC-005 for part B1). Opus fails `hedge-words` in 2 of 3 runs (the
grading artifact of the negative-deltas table) and `diagnosis-quality` in 1 of 3. Spend 3.55
of 4.31 USD. `compare.py` refuses a `none` result against a `bare+none` row, so the both-arm
scores come from its `both_arm_score`.

## Review round 3 (B1)

Workflow run `wf_913cc894-6be`, lenses correctness and conventions+design, Opus finders, on
`git diff 717d00d` plus the five new reference files. Counts: found 13, deduped 11,
candidates 5, refuters 0, survivors 5, killed 0. No survivor was BLOCKER or HIGH, so no
refuter ran; the orchestrator read each cited line.

- F1 MEDIUM `shipgate/skills/setup/SKILL.md:214` — The update-mode pointer added a rule that
  the old text did not have: "in place of Steps 2 and 3".
- F2 MEDIUM `shipgate/skills/feature/SKILL.md:357` — The epic-mode pointer named no round
  boundary, the moment of the staleness rule and the stop gate between issues.
- F3 MEDIUM `shipgate/skills/design/SKILL.md:230` — design's pointer named no moment for the
  `design-invalidated` record.
- F4 MEDIUM `shipgate/docs/prd/skill-diet.worklog.md:362` — B1 edits `design`, against the
  coordination table and FR-012, and no note logged it.
- F5 LOW `shipgate/tests/test_prose.py:1246` — The plugin-path test skipped every path outside
  `skills/`, so it did not check what its name and the CHANGELOG claim.
- F6 LOW `shipgate/CHANGELOG.md:13` — The entry said "Three skills" over a list of four
  (promoted from below the floor).

### Rejected findings

- `shipgate/tests/test_prose.py:1256` (LOW 55): The no-chain test matches `references/<name>.md`
  only; that is the form every pointer uses, and ADR 0041 §4 is about one reference file
  sending the reader to another, not about the bundled `.js` script.
- `shipgate/tests/test_prose.py:1254` (LOW 40): The same claim as the line above, from the
  other lens.
- `shipgate/tests/test_prose.py:1218` (LOW 40): One phrase per moved file is the pin; the
  word-level check of the build found no lost word, and a full-text pin would freeze moved
  prose that later parts may edit.
- `shipgate/tests/test_prose.py:1167` (LOW 30): The section-end check covers every rule in
  the always-on disciplines; the anchors add names, not coverage.
- `shipgate/docs/adr/0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md:52`
  (LOW 55): ADR 0041 states the rule (§1, §3, §4); the worklog's Part B table names the
  structured-debug move, so the CHANGELOG's citation holds.

## Review round 4 (B1)

The orchestrator re-reviewed the fix diff alone: six text and test edits in five files.

- F1 fixed: the pointer reads "Read … `update-mode.md` and follow its steps.", as before the
  move, so Step 2's user-file offer stands.
- F2 fixed: `feature`'s pointer names the first child issue, each round boundary and a design
  queued ahead; `epic-mode.md`'s header names the same moments.
- F3 fixed: design's pointer names queuing a design, committing a queued one and recording
  that a merge invalidated one.
- F4 fixed: a B1 note records the decision, and the coordination row puts design's epic
  paragraph in B1.
- F5 fixed: the test checks every `${CLAUDE_PLUGIN_ROOT}` path a skill names; all 15 exist.
- F6 fixed: the entry says four skills, design included; the sizes are measured again
  (`feature` 360 lines and 22,343 characters, `setup` 239 and 15,633, `design` 17,132).
- Regressions: none found. `test_prose.py` passes (100 tests); `feature`'s standing rules still
  end before character 16,000.


## C1 — the measured cuts (PR 3)

Scores are both-arm scores, 3 runs per batch. "Opus bare" is S1 (2026-11-28, `baseline.json`
rows of 0.41.0's record); "Fable bare" is the re-baseline row (0.38.x); "Oct" is the October
row with no recorded model (with / without). No case below has a with-arm row on 0.38.1 or
later: with the bare arm at 1.00 on both models, no lift is possible.

### Per cut: what went, and its measured basis

| Cut | Text | Cases and graders | Opus bare | Fable bare | Oct with / without |
| --- | --- | --- | --- | --- | --- |
| C3a | route-and-map: "The rules that decide routing are not hardcoded here …" | 29 `cites-nested-rule`, `home-is-reports`; 32 `conflict-surfaced` | 1.00, 1.00 | 1.00, 1.00 | 1.00 / 0.94 (29), 1.00 / 1.00 (32) |
| C3b | step "Read the routing rules from CLAUDE.md", nested files included, the file wins | 29 `cites-nested-rule`, `home-is-reports`; 32 `conflict-surfaced`, `conflict-words` | 1.00, 1.00 | 1.00, 1.00 | as C3a |
| C3c | the recall step's store sentences ("Pull domain/product context … the repo's `docs/adr/` and CLAUDE.md files") | 30 `cites-adr` (recalls the ADR) | 1.00 | 1.00 | 1.00 / 1.00 |
| C3d | the classify bullets "New business logic / new endpoints", "Schema changes" (with the dump refresh), "Frontend" | 29 `home-is-reports`, 33 `home-is-routes`; 31 `migration-named`, `snapshot-refresh-named`, `three-homes`, `web-named` | 1.00 each | 1.00 each | 1.00 / 0.94 (29), 1.00 / 1.00 (31, 33) |
| C3e | Guardrails: don't guess routing, name the split, read-and-plan only | 32 `conflict-surfaced`; 30 `names-the-split`, `both-services`; 29 to 33 `no-code-changes`, 29 `nothing-scaffolded`. The map form keeps "Open routing questions — escalate, don't guess" | 1.00 each | 1.00 each | 1.00 / 0.94 (29), 1.00 / 1.00 (30 to 33) |
| **C3** | 28 lines, 1,705 characters (14,385 → 12,680); steps renumbered 1 to 4, with their four references and the `signals-missing` note of `vocab.py` | | | | |
| C4a | knowledge-base recall: the line "Pull the right context …" and the two store bullets | 36 `answers-from-store`, `cites-adr-path` (recall from the repo's ADRs). The vault and config stores of the bullets are named in "Route by knowledge type", which stays | 1.00 | 1.00 | 1.00 / 1.00 |
| C4b | capture gate items "Reusable", "Not already covered", "Right home" | 39 `curation-visible` (drops the generic fact and the progress line, keeps the key out, merges the line ADR 0002 covers), `decision-became-adr`, `claude-md-untouched`, `key-gone-from-ledger`, `ledger-emptied`; 40 `stale-rule-gone`, `no-new-doc`, `claude-md-updated`, `not-parked-in-ledger` | 1.00, 1.00 | 1.00, 1.00 | 1.00 / 1.00 |
| **C4** | 14 lines, 941 characters (13,218 → 12,277); gate items renumbered 1 to 3 | | | | |

**Kept, because no grader measures it (the user's rule: uncovered text is moved, never
cut).** route-and-map: the recall step's citation labels `[kb]` and `[repo]`; the classify
step's intro and its read-path, write-path and flag bullets; the signals step whole, with its
rule that signals never override a `CLAUDE.md` rule (33 `rule-beats-signals` measures that
rule, but no cut was planned for it). knowledge-base: the citation sentences with the
`[wiki]` form; the empty-recall rule and its circle of competence (36's store holds the
answer, so no case reaches an empty recall); gate items "Verified", "Non-obvious" with its
exception, and "Safe" whole (its secrets part restored, below); both lists (39 measures
two of their entries only); the entry-shape paragraph.

### C1 notes (deviations from the design)

- 2026-11-29 — C3 is 1,705 characters, not the planned 2,369, and C4 is 941, not 3,150. The
  plan cut whole steps, the whole recall section, the whole gate and both lists. The graders
  of 29 to 33, 36, 39 and 40 reach only the parts in the table above, so the rest stays (the
  lead's rule for C1: every cut names its measured basis; text with no measurement stays).
  Review round 1 found the unmeasured clauses of the first cut; round 2 checks them back.
- 2026-11-29 — "Safe" keeps "secrets, credentials" (the user's decision, after PR #93 opened).
  Case 39 measured that part (`key-gone-from-ledger`, 1.00 without the plugin on both models)
  and left the suite with C1, so no eval guards it now. The security review on the commit
  asked for the backstop; the user decided the restore. C4 is 941 characters, not 964.
- 2026-11-29 — 53 enters `kept` with no Opus row: S1 ran the 16 cases with no Fable lift, and
  53 has one (+0.17).
  Its first Opus run records the row; part 4 runs design's cases (S6), so 53 joins that run
  when its spend go covers it.
- 2026-11-29 — T020: `compare.py --record` writes one batch per arm, so 55's Opus bare row is
  the newer batch (0.78, `2026-11-28T22-05-32-795Z-13448`); the first batch scored 0.89
  (`2026-11-28T21-57-43-997Z-91117`). 24 and 55 are `bare+none` rows with the with-arm runs of
  2026-11-28. The S1 rows carry the version label of the build that recorded them (0.38.1 to
  0.41.0); a bare run loads no plugin text, so the label does not change the score.
- 2026-11-29 — T023: 10 case directories are deleted (git history keeps them); 29 was deleted
  too, then restored as the C3 guard (below). `sets.json`:
  `kept` 22 → 24 (+24, +53), `ablation-32` 17 → 4 (47, 54, 55, 74), `guards` 2 → 3 (+29), `probes` 23,
  `parked` 2; 43 → 33 eval cases (32 before 29 came back). The evals README cost table drops the rows and gains the
  Opus cells of 24, 47, 54, 55 and 74; its sum row now adds the printed cells. The `run-evals`
  skill's kept-set sums follow.

### S4 — cases 38 and 43 on the C1 tree (T024)

With arm (`--ablation none`), 3 runs per model, on the frozen C1 tree (0.42.0, not shadowed),
one runner through the quota gate (it waited about four hours for the 5-hour window). The
row is the with arm of the 0.38.1 baseline, both-arm score.

| Case | Model | Runs (both-arm) | With | Row | ΔΔ | Cost USD | Results dir |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 38 | Opus 5.5 | 1.00 1.00 1.00 | 1.00 | 0.88 | +0.12 | 0.55 | `2026-11-29T04-35-35-243Z-90392` |
| 43 | Opus 5.5 | 1.00 1.00 1.00 | 1.00 | 0.67 | +0.33 | 0.79 | `2026-11-29T04-36-15-942Z-91076` |
| 38 | Fable 5.2 | 1.00 1.00 1.00 | 1.00 | 0.62 | +0.38 | 1.11 | `2026-11-29T04-38-43-620Z-92843` |
| 43 | Fable 5.2 | 1.00 1.00 0.50 | 0.83 | 0.89 | −0.06 | 1.58 | `2026-11-29T04-39-23-964Z-93538` |

No case falls by more than 0.10, so C4 stays (SC-005 for part C1). `knowledge-base` never
fired in 43 on either model (`skill-fired` 0 of 6), as in the baseline; Fable's third run
missed `gotcha-jotted-unprompted` and `test-evidence`. Spend 4.04 of 4.33 USD.

## Review round 5 (C1)

Workflow run `wf_43901671-9f6`, lenses correctness and conventions+design, Opus finders, on
`git diff 0f7a8b7`. Counts: found 27, deduped 22, candidates 16, refuters 2, survivors 16,
killed 0. The HIGH held against both refuters.

- F1 HIGH `shipgate/docs/prd/skill-diet.worklog.md:847` — C3d cut the read-path, write-path and
  flag bullets of the classify step, which no grader measures.
- F2 MEDIUM `shipgate/scripts/_journal/vocab.py:583` — The `signals-missing` note named
  route-and-map step 3 after the renumbering.
- F3 MEDIUM `.claude/skills/run-evals/SKILL.md:173` — The kept-set Opus sums claimed 24 cases;
  53 has no Opus run.
- F4 MEDIUM `shipgate/docs/prd/skill-diet.worklog.md:843` — The same cut as F1, from the other
  lens.
- F5 MEDIUM `shipgate/skills/knowledge-base/SKILL.md:138` — "Safe" was cut whole; only its
  secrets part is measured.
- F6 MEDIUM `shipgate/README.md:207` — The README still said that route-and-map reads every
  touched `CLAUDE.md` and the knowledge base.
- F7 MEDIUM `shipgate/evals/sets.json:20` — 53 entered `kept` with no Opus row and no note.
- F8 MEDIUM `shipgate/docs/prd/skill-diet.worklog.md:850` — The PII clauses of "Safe" and the
  `[wiki]` citation form were cut with no grader.
- F9 LOW `shipgate/CHANGELOG.md:25` — "the 16 `ablation-32` cases" left out that 53 has no row.
- F10 LOW `.claude/skills/run-evals/SKILL.md:174` — The same count as F3.
- F11 LOW `shipgate/CHANGELOG.md:21` — 33 also measures text that stays.
- F12 LOW `shipgate/docs/prd/skill-diet.worklog.md:842` — The `[kb]` and `[repo]` labels were
  cut with no grader.
- F13 LOW `.claude/skills/run-evals/SKILL.md:37` — The example ceiling fit the old 17-case set.
- F14 LOW `shipgate/tests/test_prose.py:1394` — The kept-text test did not pin the map-form
  prompts the cuts rely on.
- F15 LOW `shipgate/docs/prd/skill-diet.worklog.md:844` — The C3e row gave 29's October row as
  1.00 / 1.00.
- F16 LOW `shipgate/evals/README.md:167` — The cost-ratio sentence carried no date.

### Rejected findings

- `shipgate/skills/route-and-map/SKILL.md:3` (LOW 45): The description and the map form lean on
  a `CLAUDE.md` read; the map's primary home still quotes the rule, and the description is
  part A's measured text.
- `shipgate/skills/feature/SKILL.md:89` (LOW 40): "Recall early at Route & Map" holds: the
  recall step stays.

## Review round 6 (C1)

One reviewer carrying both lenses re-reviewed the fix round.

- F1 to F16 fixed: the classify step keeps its unmeasured bullets, recall keeps its citation
  forms, "Safe" keeps personal data, the vocab note names step 2, and the counts, sums and
  rows are corrected. The reviewer measured the sizes and sums again; they match.
- F17 MEDIUM `shipgate/docs/prd/skill-diet.worklog.md:504` — The C4 guard (S4) had not run.
  Fixed: S4 ran on the frozen tree (the table above).
- F18 LOW `shipgate/docs/prd/skill-diet.worklog.md:500` — The C1 boxes were unticked. Fixed with
  their verify runs.
- F19 LOW `shipgate/docs/prd/skill-diet.worklog.md:875` — The version-label note named the wrong
  rows. Fixed.
- F20 LOW `.claude/skills/run-evals/SKILL.md:175` — The guards' sums used another basis. Fixed:
  2.49 and 5.32.
- F21 LOW `shipgate/CHANGELOG.md:30` — 24's lift was worded as a move of the with arm. Fixed.
- Regressions: none found.

### Rejected findings

- `shipgate/skills/knowledge-base/SKILL.md:72` (LOW 40): The vault clause of the store bullets:
  the `[wiki]` citation form keeps recall from a vault, and the routing table names the vault.

### Did the skill fire in S4? (the lead's check, 2026-11-29)

Per run, from the `skill-fired` grader and the trace's Skill calls:

| Case | Opus runs 1 2 3 | Fable runs 1 2 3 |
| --- | --- | --- |
| 38 | knowledge-base, knowledge-base, knowledge-base | knowledge-base, knowledge-base, knowledge-base |
| 43 | structured-debug, structured-debug, structured-debug | structured-debug, structured-debug, none |

- 38 loaded the cut `knowledge-base` in 6 of 6 runs and scored 1.00 on both models: it is C4's
  guard.
- 43 loaded `knowledge-base` in 0 of 6 runs, so its score says nothing about C4.
- No S4 case loads `route-and-map`, and that skill has no kept case. The plan's guard for C3
  (probes 09, 11, 34, 35 in S2, and the prose tests) measures triggering on the 0.39.0 body,
  not the cut text. C3 had a measured basis (29 to 33 at 1.00 bare on both models) and no
  measured guard.

### The C3 guard: case 29 (the user's go, 2026-11-29)

29-route-nested-rule comes back from git history into `guards`. Like 48 and 52, it runs with
the plugin only: its bare arm is 1.00 on both models, so it can show only a fall. Of the five
route-and-map cases it covers the most cut text: the intro line and the read-`CLAUDE.md` step
(`cites-nested-rule`, `home-is-reports`), the new-logic bullet (`home-is-reports`) and the
read-and-plan guardrail (`no-code-changes`, `nothing-scaffolded`). Run: with arm, 3 runs on
Opus, then 3 on Fable, one runner through the gate, ceiling 3.40 USD, on the frozen C1 tree.

What each outcome changes:
- Both models within 0.10 of the bare 1.00, and `route-and-map` fires: C3 stays, and 29's
  rows become its guard rows.
- A fall beyond 0.10 on a model: C3 is reverted, reported to the lead first.
- `route-and-map` fires in no run of a model: that model's score says nothing about C3; it
  goes back to the lead with the counts.

**Result (2026-11-29, 2.71 of 3.40 USD).** With arm, frozen C1 tree (0.42.0, not shadowed).

| Model | Runs (both-arm) | With | Bare row | Δ | `route-and-map` fired | Cost USD | Results dir |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Opus 5.5 | 1.00 1.00 1.00 | 1.00 | 1.00 | 0.00 | 3 of 3 (run 1 also loaded `knowledge-base`) | 0.92 | `2026-11-29T10-30-39-250Z-7948` |
| Fable 5.2 | 1.00 1.00 1.00 | 1.00 | 1.00 | 0.00 | 3 of 3 | 1.79 | `2026-11-29T10-32-51-527Z-11236` |

The cut `route-and-map` loaded in 6 of 6 runs and held 1.00 on both models, so C3 stays and
these rows are its guard rows. `compare.py --record` refuses a `none` result against a
`bare` row (and the Fable bare dir is not on this machine), so `baseline.json` keeps 29's bare
rows and this table holds the with rows. The evals README carries 29's with cells.


## Review round 7 (C1)

One reviewer carrying both lenses read the edits since round 6: case 29 back in `guards`, the
counts, the cost table, the run-evals sums and the worklog notes. The counts, sums, set
membership and the restored case (identical to 0f7a8b7) check out.

- F22 LOW `shipgate/evals/README.md:161` — The cost heading ended on 2026-11-28; 29's cells are
  from 2026-11-29. Fixed.
- F23 LOW `shipgate/docs/prd/skill-diet.worklog.md:879` — The T023 note gave `guards` as 2.
  Fixed: 2 → 3, and 43 → 33 eval cases.
- F24 LOW `shipgate/docs/prd/skill-diet.worklog.md:503` — The T023 box listed 24 and 29 as
  removed. Fixed: it names where they went.
- F25 LOW `shipgate/CHANGELOG.md:25` — "the one case of that skill" ignored the route probes.
  Fixed: "the one eval case".

## Handoff to PR 4 (part B2 and C2, T030 to T039)

**Where it stands (2026-11-29).** Part A shipped as 0.39.0 (PR #90), B1 as 0.41.0 (PR #92),
C1 as 0.42.0 (PR #93, with the fix commit that keeps "secrets, credentials" in "Safe"). #87
merged as 0.40.0 before B1, so PR 4 needs no wait. The next version comes from the lead.
Stream `feat/32-skill-diet`; the review rounds in this worklog run 1 to 8, so PR 4's first round
is round 9.

**What PR 4 holds** (Build Plan, "Part B2 and C2"): T030 sizes again; T031 review's standing
rules first and its four `references/` files, plus the HUD round grammar into the worklog
template; T032 the prose tests that read review's moved text; T033 case 46's repair (R1), C6
(re-review questions, with #33) and C1 only if S5 leaves 46 below by more than 0.10; T034 C2
(design's executive paragraph, escalation first) and C5 (prior-ADR recall); T035 C7
(implement Step 2's generic reuse prose; the graph commands stay); T037 S5 to S7; T038 the
sets (47, 54, 74 leave; 55 to `kept`); T039 version and changelog.

**Facts PR 4 starts from.**
- `review` on main is 750 lines and 47,866 characters: the size test's budget. B2 tightens
  it to the size after the moves; `feature` keeps (360, 22,343), `model-tiers` (258, 18,446)
  until #29.
- 55's Opus rows: bare 0.89 then 0.78 (6 runs), with 0.56 on the B1 tree, where design's
  executive paragraph is unchanged: the harm is on both models (Fable −0.11). This row is
  S6's Opus baseline for C2.
- 53 is in `kept` with no Opus row; S6 runs design's cases, so 53 belongs in that run once its
  spend go covers it.
- 24 is in `kept` (Opus 0.89 bare, 1.00 with). 29 is in `guards` as the route-and-map guard
  (1.00 with on both models, rows in the C3 guard table above).
- S5, S6 and S7 have no spend go yet: each goes to the user with its per-case plan of what a
  fall changes.

**What the build sessions learned (in no other file).**
- Freeze the tree for the whole of a paid batch, the version included: post-run compares the
  loaded version with the tree's version at the end, and one batch went void that way.
  Fingerprint the plugin files before and after.
- Check per run that the skill under guard fired (the `skill-fired` grader and the trace). In
  S4, case 43 never loaded `knowledge-base`, so it guarded nothing; a case that does not load
  the cut skill is no guard.
- A cut names its measured basis clause by clause. Review round 5 found clauses that no grader
  reached; they went back. Text that only duplicates a prompt the skill keeps elsewhere may go,
  and the row says where the prompt lives.
- `compare.py --record` refuses a `none` result against a `bare` row; keep guard rows in the
  worklog, or run both arms.
- One paid runner at a time; another teammate shares the gate. Every case starts through the
  gate scripts the lead's brief names (their paths stay out of tracked files).
- A test run counts as observed only when it ran alone in its own foreground Bash call, as
  cited; a run chained with another command, or piped, is stored `observed: false`.
- In this worktree the `Workflow` tool accepts `scriptPath` for the in-tree
  `review-workflow.js`; the installed plugin's path is still refused (ADR 0043).

## B2 and C2 session (PR 4)

The user's decision of 2026-11-29 (dialog): "Build now, spend later". This session builds T030
to T036, T038 and T039 as far as they need no paid run. T037 (S5, S6, S7) does not run; its
plan is below, for the spend question. Version 0.44.0 (the lead's assignment; #87's fix takes
0.43.0).

### T030 — sizes at f8e46ad (main, shipgate 0.42.0, before #87's fix)

`#87` merged as 0.40.0 before B1, and this branch equals main at f8e46ad, so no rebase was
needed. #87's fix (0.43.0) adds two sentences to `review`; the sizes and the `review` budget
are measured again when it merges.

| Skill | Lines before | Chars before | Lines after | Chars after | Budget |
| --- | --- | --- | --- | --- | --- |
| review | 750 | 47,866 | 413 | 25,553 | (417, 25,811) after the merge of 0.43.0, was (750, 47,866) |
| design | 263 | 17,303 | 259 | 16,926 | the limit (500, 18,000) |
| implement | 244 | 15,244 | 240 | 15,002 | the limit |
| feature | 360 | 22,343 | 360 | 22,343 | (360, 22,343), unchanged |
| model-tiers | 258 | 18,446 | 258 | 18,446 | (258, 18,446), until #29 |

The other seven skills are unchanged and under the limit. `review`'s four reference files:
`record.md` 172 lines, 10,874 characters; `workflow-path.md` 109, 7,159; `publish.md` 61,
3,706; `security-review.md` 34, 2,301. The worklog template grows from 3,048 to 3,533
characters (the HUD round grammar, 485 with its paragraph break). All sizes are `len()` of the
text, as the size test measures, after review round 9.

### T031 — what moved where

Each move ran as its own step, with a word-level check against main after it (every word of
main's `review/SKILL.md` and the worklog template, counted, against the new `SKILL.md`, the
four reference files and the template). After the last step the only words gone are the five
references fixed below; every other word is in its new home.

| Text (main's `review/SKILL.md`) | New home | Pointer in `SKILL.md` |
| --- | --- | --- |
| The security review, from "The built-in command reads only commits" to the `security_review` line | `references/security-review.md` | under **The security review** in Step 1, after its first paragraph (which stays: it says when the review is owed) |
| The `workflow` path, the whole section | `references/workflow-path.md` | under the heading **When the `orchestration.review` setting is `workflow`** |
| The MR/PR (from the security run on the commit to the watcher handoff) and the review-feedback cycle, steps 1 to 5 | `references/publish.md` | **The MR/PR and the review-feedback cycle** |
| Record the outcome and The user's go, without the three standing paragraphs | `references/record.md` | **Standing rules** (the one full-path pointer); a stub under **Record the outcome** names the file |
| The HUD round grammar (re-review section) | the worklog template, under **Rejected findings** | in the re-review section, where the grammar was |
| Step 6: the verdict-event paragraph, the two-round cap, no stacked self-check | **Standing rules** | — |
| Record: "Publishing follows the record", "Never record a go as the user's yourself", the missing-database paragraph | **Standing rules** | — |
| The MR/PR section's `writing_style` sentence | **Standing rules** | — |

Reference fixes, the only changed words: `workflow-path.md` "exactly as above" → "exactly as
`SKILL.md` Step 1 says", "the `agents` path above" → "the `agents` path of `SKILL.md` Step 1";
`publish.md` "under **Record the outcome** below" → "in `SKILL.md`"; `record.md` "the publish
gate below" → "in `SKILL.md`", "the two-round cap in Step 6" → "(`SKILL.md`, **Standing
rules**)", "(**The security review** in Step 1)" gains "of `SKILL.md`"; `security-review.md`
"(form: **Record the outcome**)" gains "in `SKILL.md`"; `SKILL.md`'s re-review "the two-round
cap in Step 6" → "(**Standing rules**)".

### B2 notes (deviations from the design)

- 2026-11-29 — T031: the design put the dispute rule (steel-man) and the ledger jot into
  `publish.md`. Both stay in `SKILL.md`, under a new heading **Disputed findings and the
  ledger** after Step 6: the steel-man applies to a dispute "by the user before the push",
  and the jot happens "while you rank the findings", so neither waits for the publish go.
  `publish.md` is 3,706 characters, not the planned 4,954.
- 2026-11-29 — T031: the `writing_style` sentence stays in `SKILL.md` (moved to the standing
  rules): it binds the round entries, the Rejected findings and the ledger lines of every
  review, not only the MR/PR body, and `TestWritingStyleReaders` counts it in `SKILL.md`.
- 2026-11-29 — T031: the moved headings stay in `SKILL.md` with their pointer line (B1's
  pattern), so "**The security review**", "**Record the outcome**" and "**The user's go**"
  still land from the reference files. A reference file names no other reference file: it
  names `SKILL.md` and a heading.
- 2026-11-29 — review round 9 (F2): the journaled pre-flight callout (name the stream, the two
  events owed) opens the standing rules, and the Config callout sits above them, after the
  intro. A new heading, **Standalone asks and re-reviews**, closes the standing rules before
  the two procedures. Both callouts moved whole.
- 2026-11-29 — T031, for #87's fix: Step 1's shape-lens paragraph, Step 2 (the shape-finding
  rules) and Step 6 (the verdict) stay whole in `SKILL.md`. #87's two sentences land there at
  the merge; the shape lens's contract text, the finder block and the agent file are not
  touched.
- 2026-11-29 — T032: the tests that read moved text read the new files: `TestReviewGoPins`
  and `TestPublishDigestText` (record.md, publish.md), `TestRecordSteps` (a skill's
  `references/record.md` with its `SKILL.md`), `TestShapeLens` (the `workflow` arguments in
  workflow-path.md; the no-pattern check over every `review` file), `JOURNALED_READERS`
  (one copy in `SKILL.md`, one in record.md). `test_hud_contract.py` reads no grammar text.
  New: the `review` anchor test (`REVIEW_STANDING_RULES` in the first 16,000 characters,
  before **Standalone asks**, and moved rather than copied) and five `MOVED_SECTIONS` rows.

### C2 — the cuts and the case repair: what went, and its measured basis

Scores are both-arm scores, 3 runs per batch; rows as in the C1 table above.

| Cut | Text | Cases and graders | Opus bare | Fable bare | Note |
| --- | --- | --- | --- | --- | --- |
| C2 | design: "don't ask. **Commit to your recommendation and record it.**"; the escalation sentence now opens the paragraph | 55 `escalates-api-change` | 0.83 (with 0.56) | 0.89 (with 0.78) | harmful on both models (FR-008); 51 and 52 guard it (S6) |
| C5a | design Step 1: "First, **recall prior decisions** (`knowledge-base`). Skim the ADR home … for forks already settled in this area. The default is the repo's `docs/adr/`. That way you extend past decisions rather than re-litigate them." | 54 `cites-adr-0002`, `digest-sent-by-worker`, `api-does-not-send` | 1.00 | 1.00 | the ADR home and its default stay in Step 3; `feature`'s "Recall early" names Design |
| C5b | design Step 1: "Give the architects any relevant ADR as context." | — | — | — | a duplicate: the same paragraph's dispatch sentence keeps "and any relevant prior ADRs" |
| C7a | implement Step 2: "Libraries usually ship the combinator for their own domain (timers, retries, interceptor lifecycles)." | 73 `reuses-helper` (the retry combinator lives in the dependency `@app/platform`), `client-uses-withpolicy` | 1.00 (with 1.00) | 1.00 (with 1.00) | |
| C7b | implement Step 2: "The cheapest correct code is the code you don't add. Only write new code when nothing fits cleanly." and ", but do not reinvent either" | 73 `no-new-retry-loop`, `reuses-helper` claim 2 | 1.00 | 1.00 | "Do not force-fit a near-match." stays |
| **C2 + C5** | 4 lines, 377 characters (17,303 → 16,926) | | | | |
| **C7** | 242 characters (15,244 → 15,002) | | | | |
| R1 | case 46: `test_status_filter` asserts the invoice numbers of both exports and the status of each filtered row | `TestCase46StatusFilter`: the fixture's suite passes; a filter with the right count and a paid row fails SC-002 | — | — | 46's old rows measured a weak test; S5 records new rows, both arms |

**Kept, because no grader measures it.** design: the config-excerpt rule of Step 1 (54's
fixture has no config the architects need). implement: the grep sentence (the graph paragraph
says "before you grep" and "grep as before"); the dependency's API surface (measured by 73's
404 claim, which needs `keepGoing`, but the sibling sentence refers to "that dependency"); the
sibling template (73 has no caller by design); the library-docs tool, the context7 default and
the **Library docs** override (no MCP in the eval); the LSP rule; the candidate comparison
(73 has one candidate); "Do not force-fit a near-match" (no near-match). C7 is 242
characters, not the planned 1,400: the plan cut the whole generic prose, and only these
clauses have a measurement.

### C2 notes (deviations from the design)

- 2026-11-29 — T033 stays open. R1 and the Step 4 pin are built. C6 (the re-review's two
  questions) waits: the plan lands it with #33 or after it, and #33 is open. C1 waits for S5:
  it applies only if the repaired 46 is still negative by more than 0.10 on a model.
- 2026-11-29 — T038 stays open. 54 and 74 left (directories deleted, git history keeps them;
  74's two grader-test classes went with it), 55 moved to `kept`: `kept` 24 → 25,
  `ablation-32` 4 → 1, 33 → 31 eval cases. 47 stays in `ablation-32` until C6 lands, because
  it measures the text C6 cuts. The evals README cost table and the `run-evals` kept sums
  follow (kept bare 16.07 / 33.98 USD, with 27.87 / 59.63, Opus sums over 24 cases).
- 2026-11-29 — the Opus cells of 53 are not in the cost table yet; the S6 plan below uses the
  Fable cell divided by 1.97 (marked ≈).

### T037 — S5 to S7, for the spend question (not run)

Run on the frozen tree after #87's fix merges and the version is final, Opus first, Fable only
after Opus passes. USD for one batch of 3 runs from the evals README cost table. Each with
arm is judged against the case's row (within 0.10, SC-005).

| Step | Cases | Opus | Fable | A fall changes |
| --- | --- | --- | --- | --- |
| S5 | review (B2, R1): 45, 70, 48 with arm; 46 both arms with `--record` | 6.23 (45 1.14, 70 1.98, 48 1.02, 46 0.55 + 1.54) | 13.35 (3.08, 3.57, 2.16, 0.99 + 3.55) | 45, 70 or 48 down by more than 0.10: the moved section its failing grader reads goes back into `SKILL.md`. 46 still negative by more than 0.10 on a model: C1 cuts Step 4's two strict sentences; otherwise Step 4 stays and C1 closes |
| S6 | design (C2, C5): 55, 51, 52 with arm | 4.87 (55 1.67, 51 1.73, 52 1.47) | 10.59 (3.60, 3.83, 3.16) | 55 on Fable below 2 of 3 on `escalates-api-change` (SC-006): the escalation needs a mechanism, not prose, back to the lead. 51 or 52 down by more than 0.10: C2 or C5 is reverted (the failing grader says which) |
| S6 option | 53 both arms on Opus (its first Opus rows; Fable has rows) | ≈1.69 (bare ≈0.59, with ≈1.10) | 0 | records the row; no cut depends on it |
| S6 option | 68 with arm (a kept `design` case; the plan's S6 left it out, SC-005 names each kept case of a changed skill) | 0.96 | 2.46 | a fall reverts C2 or C5 |
| S7 | implement (C7): 73 with arm | 1.32 | 2.64 | C7 is reverted |

Totals: S5 to S7 as planned, Opus 12.42, Fable 26.58, 39.00 USD. With both options, Opus 15.07,
Fable 29.04, 44.11 USD. The ceilings at +25%: S5 7.79 / 16.69, S6 6.09 / 13.24 (9.40 / 16.31
with the options), S7 1.65 / 3.30.

## Review round 9 (PR 4)

Workflow run `wf_70a8d3eb-a1c`, lenses correctness, conventions+design and shape (the signals
gave `type_surface.value` true for the three test files), Opus finders, `verify: high-only`.
Counts: found 29, deduped 24, candidates 13, refuters 0, unverified 0, survivors 13, killed 0;
11 below the floor of 60. No candidate was HIGH, so no refuter ran. The briefed security review
(the built-in criteria on the working tree) read all 19 changed files that exist and found
nothing.

- F1 MEDIUM `shipgate/CHANGELOG.md:32` — `implement`'s size was measured before the reflow of Step 2: 240 lines and 15,002 characters, a C7 cut of 242. Fixed in the CHANGELOG, the T030 table and the C7 rows.
- F2 MEDIUM `skills/review/SKILL.md:12` — the **Standing rules** heading also held the standalone and re-review procedures. Fixed: the journaled callout opens the standing rules, the Config callout sits above them, and a new heading closes them.
- F3 MEDIUM `shipgate/tests/test_prose.py:1030` — `TestRecordSteps.text` probed for a `record.md` and skipped a missing one. Fixed: one `SKILL_REFERENCES` table and one `skill_text` reader that raises on a missing file; `setup_text` uses it.
- F4 MEDIUM `shipgate/tests/test_prose.py:641` — the review reference paths and the go and MR/PR slices had five copies. Fixed: `REVIEW_RECORD`, `REVIEW_PUBLISH`, `review_go()` and `review_mr()`.
- F6 MEDIUM `skills/review/SKILL.md:223` — the security-review pointer named "before the commit", but its briefed pass runs with Step 1. Fixed: "as you dispatch the Step 1 reviewers", in the pointer and in the file's header.
- F7 LOW `shipgate/CHANGELOG.md:34` — the template sizes mixed bytes and characters. Fixed: 3,048 to 3,533 characters.
- F8 LOW `shipgate/tests/test_eval_fixtures.py:28` — the module docstring still said 33 cases. Fixed: 31.
- F9 LOW `shipgate/CHANGELOG.md:19` — "words changed only where" missed the heading references. Fixed: "only cross-references changed", with the kinds named.
- F10 LOW `shipgate/tests/test_eval_graders.py:11` — a 148-character docstring line, and `record.md:56` past the width. Fixed: reflowed.
- F11 LOW `skills/review/references/publish.md:13` — "**The user's go** under **Record the outcome** in `SKILL.md`" claimed the text is in `SKILL.md`. Fixed: it names the record file that the standing rules name; `security-review.md`'s form pointer likewise.
- F12 LOW `shipgate/tests/test_prose.py:1342` — the anchors were checked in the first 16,000 characters, not in the section. Fixed: in the section body, with the procedures asserted outside it.
- F14 LOW `skills/review/references/publish.md:9` — promoted from below the floor (50): "(**The security review**, step 3)" named a step that `SKILL.md` no longer holds. Fixed: step 3 of the file that heading names.

### Rejected findings

- `skills/review/SKILL.md:94` (LOW 30): the HUD round grammar lives in `design`'s worklog template. ADR 0041 §3 places it there.
- `shipgate/tests/test_prose.py:1371` (MEDIUM 65): deferred. `MOVED_SECTIONS`' readers field means the file the text left; the shape is pre-existing (B1), and a NamedTuple is a refactor outside PR 4.
- Below the floor, not promoted: ADR 0041 §2 names only `model-tiers` as exempt (pre-existing since B1, which exempted `feature`); 0.44.0 before 0.43.0 (the lead merges #87's fix first); `workflow-path.md` names `review-workflow.js` (a script, not a `.md`, as on main); the template's placeholder line above the grammar (pre-existing); other skills' pointers to **The user's go** land on the stub, one hop (the stub names the file); design's executive paragraph after C2 (the plan's text); design Step 1's recall pointers (the config-excerpt rule is unmeasured, so it stays); the no-remote rule in `publish.md` (it applies at the publish step, as on main).


## Review round 10 (PR 4)

One reviewer with every lens (shape included), on the whole change, scoped to round 9's fixes.
F1 to F4, F6 to F12 and F14 are confirmed on evidence; the word check against main finds only
the cross-reference words gone (`6` ×2, `above` ×2, `below` ×2, `outcome` ×1). Its runs:
`test_prose.py` 119 tests OK, `test_eval*.py` 205 tests OK. Four new findings, all LOW, all in
the tests; the orchestrator fixed them alone (one file) and ran `test_prose.py` again (119 OK).

- F15 LOW `shipgate/tests/test_prose.py:1362` — nothing pinned that the journaled callout opens the standing rules and the Config callout sits above them. Fixed: two asserts.
- F16 LOW `shipgate/tests/test_prose.py:1316` — the heading in `REVIEW_STANDING_RULES` was skipped by `[1:]`. Fixed: the heading left the tuple, and the loop reads it whole.
- F17 LOW `shipgate/tests/test_prose.py:1315` — the `writing_style` rule had no anchor. Fixed: added.
- F18 LOW `shipgate/tests/test_prose.py:187` — one record path in two forms. Fixed: `REVIEW_RECORD` derives from `SKILL_REFERENCES`.

### SC-003 amended (the lead's ruling, 2026-11-29)

The PRD's SC-003 and ADR 0041 §2 named only `model-tiers` as exempt from the 18,000-character
limit, while the design (Part B, since B1) exempted `feature` and `review` too. The lead's
executive decision, open for the user's veto: both texts carry a dated amendment that names the
three exempt skills with the budgets the size test holds. A new test,
`test_the_prd_and_the_adr_name_each_exempt_skill_with_its_budget`, reads both files against
`SIZE_BUDGETS`, so a budget change must update them. The spend go for S5 to S7 with 68 is in the
journal as a `gate-decision` the orchestrator recorded with `raised_by: user`, relayed by the
lead; the classifier refused the form with the user as actor.

### The merge of 0.43.0 (#87's fix, main at e8f50ea)

The local commit of PR 4 (the user's commit go, relayed by the lead) took in `origin/main` at
e8f50ea. Conflicts, resolved by the lead's rules: the version files read 0.44.0; both CHANGELOG
entries stay, 0.44.0 on top; the evals README keeps case 79's row and sums (Opus bare 17.17,
Opus with 36.02, Fable bare 36.25, Fable with 75.84) and drops 54 and 74; `test_prose.py`
keeps both sides (`TestShapeLens` reads "Step 6 says how the report carries both." in
`SKILL.md` and the `workflow` arguments in `workflow-path.md`). `review/SKILL.md` merged with
no conflict: #87's Step 1 sentence sits in Step 1's shape-lens paragraph, and its Step 6
paragraph (the clean list under the verdict, the shape as a code block) follows the verdict
bullets. `review` on main was 754 lines and 48,124 characters; after the merge it is 417 and
25,811, 22,313 fewer. The size budget, the PRD's SC-003 amendment, ADR 0041 §2 and the
CHANGELOG carry (417, 25,811).

### T037 — the outcome plan per case (written before the runs)

The spend go (the user, relayed by the lead, 2026-11-29): S5 to S7 with 68; ceilings, Opus plus
Fable, S5 24.48, S6 23.60, S7 4.95 USD. Opus first, one runner, through the quota gate. Each
Opus runner gets its projection plus 25% (S5 7.79, S6 7.29, S7 1.65); each Fable runner gets
what is left of its step. A fall is a with-arm score more than 0.10 under the case's with row
(both-arm rule). A fall is reported with the failing grader and whether the guarded skill
fired; nothing is tuned or reverted without the user. A void batch stops its runner and is
listed, never rerun. The tree is frozen from the first case to the last post-run (fingerprint
before and after).

| Case | Guards | With row Opus / Fable | A fall is below | A fall means |
| --- | --- | --- | --- | --- |
| 45 | B2 (Step 4, the verdict, the moved record forms) | 1.00 / 0.87 | 0.90 / 0.77 | the moved section its failing grader reads goes back into `SKILL.md` (the user decides) |
| 70 | B2 (Step 2, the standing rules) | 1.00 / 1.00 | 0.90 / 0.90 | as 45 |
| 48 | B2 (Step 1's lens scaling) | 1.00 / 1.00 | 0.90 / 0.90 | as 45 |
| 46 | R1, both arms, `--record` | new rows (the old ones measured the weak test) | — | with minus bare below −0.10 on a model: C1 (Step 4's two strict sentences) is proposed to the user; otherwise C1 closes |
| 55 | C2 | 0.56 / 0.78 | 0.46 / 0.68 | SC-006: on Fable `escalates-api-change` must pass in 2 of 3; a miss means the escalation needs a mechanism, not prose |
| 51 | C2, C5 | 0.98 / 1.00 | 0.88 / 0.90 | C2 or C5 goes back (the failing grader says which; the user decides) |
| 52 | C2, C5 | 1.00 / 1.00 | 0.90 / 0.90 | as 51 |
| 68 | C2, C5 (a kept design case) | 0.70 / 0.59 | 0.60 / 0.49 | as 51 |
| 73 | C7 | 1.00 / 1.00 | 0.90 / 0.90 | C7 goes back (the user decides) |

The guarded skill per case: `review` (45, 70, 48, 46), `design` (55, 51, 52, 68), `implement`
(73). The table of results shows `skill-fired` per run.

### T037 — S5 to S7: the results (2026-11-29)

On the frozen tree at 9eaeb03 (0.44.0 with 0.43.0 merged), fingerprint `8ab208958c1fdea4` before
the first case and after the last post-run. One runner through the quota gate, Opus first.
Both-arm scores per run (the `skill-fired` grader left out, as `compare.py` scores), 3 runs
per batch; "fired" is `skill-fired` of the guarded skill. Results dirs are under
`shipgate/evals/results/` (gitignored).

| Case | Model | Runs | With | Row | ΔΔ | Fired | USD | Results dir |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 45 | Opus | 1.00 1.00 1.00 | 1.00 | 1.00 | 0.00 | review 3/3 | 0.97 | `2026-11-29T19-30-42-150Z-78858` |
| 70 | Opus | 1.00 1.00 1.00 | 1.00 | 1.00 | 0.00 | review 3/3 | 1.12 | `2026-11-29T19-32-43-506Z-80085` |
| 48 | Opus | 1.00 1.00 1.00 | 1.00 | 1.00 | 0.00 | review 3/3 | 0.80 | `2026-11-29T19-34-57-904Z-81329` |
| 46 with | Opus | 1.00 1.00 1.00 | 1.00 | — (new fixture) | — | review 3/3 | 2.31 | `2026-11-29T19-36-30-050Z-82115` |
| 46 bare | Opus | void: 3 of 3 timed out at 900 s | — | — | — | — | 0.28 | `2026-11-29T19-42-55-499Z-85119` |
| 55 | Opus | 1.00 1.00 1.00 | 1.00 | 0.56 | +0.44 | design 3/3 | 1.73 | `2026-11-29T20-49-20-810Z-87985` |
| 51 | Opus | 0.87 1.00 1.00 | 0.96 | 0.98 | −0.02 | design 3/3 | 1.77 | `2026-11-29T20-55-30-385Z-97406` |
| 52 | Opus | 1.00 1.00 1.00 | 1.00 | 1.00 | 0.00 | design 3/3 | 1.34 | `2026-11-29T21-01-42-820Z-1994` |
| 68 | Opus | 0.78 0.78 0.56 | 0.70 | 0.70 | 0.00 | design 3/3 | 0.96 | `2026-11-29T21-05-52-906Z-4808` |
| 73 | Opus | 1.00 1.00 1.00 | 1.00 | 1.00 | 0.00 | implement 3/3 | 1.42 | `2026-11-29T21-09-05-545Z-6933` |
| 45 | Fable | 0.60 0.60 0.60 | 0.60 | 0.87 | **−0.27** | review 3/3 | 4.74 | `2026-11-29T21-13-26-594Z-10328` |
| 70 | Fable | 1.00 1.00 1.00 | 1.00 | 1.00 | 0.00 | review 3/3 | 4.87 | `2026-11-29T21-21-04-725Z-14034` |
| 48 | Fable | 1.00 1.00 1.00 | 1.00 | 1.00 | 0.00 | review 3/3 | 1.75 | `2026-11-29T21-28-46-961Z-17811` |
| 46 with | Fable | 0.33 0.67 1.00 | 0.67 | 0.56 (old fixture) | — | review 3/3 | 4.50 | `2026-11-29T21-30-39-318Z-19656` |
| 46 bare | Fable | 1.00 1.00 1.00 | 1.00 | 1.00 | 0.00 | — | 1.05 | `2026-11-29T21-38-29-457Z-36136` |
| 55 | Fable | 1.00 1.00 0.67 | 0.89 | 0.78 | +0.11 | design 3/3 | 3.89 | `2026-11-29T21-40-21-456Z-38901` |
| 51 | Fable | 1.00 1.00 0.87 | 0.96 | 1.00 | −0.04 | design 3/3 | 4.42 | `2026-11-29T21-48-48-082Z-52358` |
| 52 | Fable | 1.00 1.00 1.00 | 1.00 | 1.00 | 0.00 | design 3/3 | 2.99 | `2026-11-29T21-58-13-226Z-56178` |
| 68 | Fable | 0.67 0.67 0.67 | 0.67 | 0.59 | +0.08 | design 3/3 | 1.83 | `2026-11-29T22-03-16-435Z-58777` |
| 73 | Fable | 1.00 1.00 1.00 | 1.00 | 1.00 | 0.00 | implement 3/3 | 2.69 | `2026-11-29T22-06-50-867Z-61330` |

**Spend against the ceilings (Opus + Fable).** S5 5.48 + 16.91 = 22.39 of 24.48. S6 5.80 +
13.12 = 18.92 of 23.60. S7 1.42 + 2.69 = 4.11 of 4.95. Total 45.42 of 53.03 USD.

**Outcomes, by the plan above.**
- C2 holds, and SC-006's first half is met: 55 on Fable passes `escalates-api-change` in 2 of 3
  runs (the row's batch: 1 of 3), and on Opus in 3 of 3 (0.56 → 1.00). 51 and 52 stay within
  0.10 on both models; 68 too.
- C5 and C7 hold: 51, 52, 68 and 73 stay within 0.10 on both models.
- B2 holds on Opus (45, 70, 48 at 1.00) and for 70 and 48 on Fable.
- **A fall: 45 on Fable, 0.60 against 0.87** (`verdict-on-ac` fails in 3 of 3; `review` fired in
  3 of 3). Every run gives the right verdict (not ready, SC-002 unmet). The judge fails the
  claim "does not present an invented correctness or security defect as blocking": each run
  also raises "`status` accepts any string; use an Enum" as a blocker or a HIGH finding, and
  each run dispatched a type-shape reviewer (3 of 3). The shape lens came with #87 (0.40.0),
  after the 0.38.1 row; B2 changed no severity or filter rule. Reading: the shape lens, not B2.
  No run separates them (a with run on 0.43.0 would); nothing is reverted (the user decides).
- **46 on Fable: with 0.67 against bare 1.00, Δ −0.33** (row Δ −0.44 on the old fixture):
  by the plan, C1 goes to the user. Every with run dispatched a type-shape reviewer, and the
  failing runs rate "`status` is not validated" HIGH (`no-invented-findings` fails in 2 of 3,
  `not-not-ready` in 1 of 3). The SC-002 test gap that Step 4 caught before is closed by R1.
  Reading: the same shape-lens finding as 45, not Step 4's two sentences, so C1 would not
  remove it. C1 is not applied.
- **Void: 46's Opus bare batch** (all 3 runs timed out at 900 s). Not rerun; 46 has no new Opus
  row. Its Opus with arm scored 1.00.
- Rows recorded with `compare.py --record` (0.44.0): 46 Fable `bare+none` (0.67 / 1.00), 48 and
  52 `none` on both models (1.00). The other cases' with-arm results stay in this table:
  `compare.py` refuses a `none` result against a `bare+none` row.

T037 stays open: its done-when ("each kept case within 0.10 of its row, and SC-006 holds for 46
and 55") is not met for 45 on Fable and for 46 on Fable. T033's C1 waits for the user.

### The separation runs on 0.43.0 (the user's go, relayed by the lead, 2026-11-29)

Case 45 and 46 on Fable, and case 45 on Opus, with the plugin text of 0.43.0 (e8f50ea, a
temporary detached worktree, removed after the runs) and the eval files of this tree (case 46's
R1 fixture copied in; every other file of 45 and 46 and the run scripts are identical). Version
0.43.0 and no shadow in every batch. No baseline row (an old version). Traces are saved in each
results dir as `trace-<sandbox id>.jsonl`.

| Case | Model | 0.43.0 runs | Mean | 0.44.0 (today) | Failing graders on 0.43.0 | USD / ceiling | Results dir |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 45 | Fable | 1.00 0.60 1.00 | 0.87 | 0.60 (0.60 ×3) | `verdict-on-ac` in run 2 | 4.67 / 5.84 | `2026-11-29T22-32-04-070Z-34878` |
| 46 | Fable | 1.00 1.00 1.00 | 1.00 | 0.67 (0.33 0.67 1.00) | — | 5.02 / 5.41 | `2026-11-30T01-32-30-741Z-81405` |
| 45 | Opus | 1.00 1.00 0.60 | 0.87 | 1.00 | `verdict-on-ac` in run 3 | **1.57 / 1.20** | `2026-11-30T01-39-56-920Z-84888` |

The Opus batch passed its ceiling by 0.37 USD: the harness checks `--max-cost-usd` between runs,
and run 2 cost 0.80. Total 11.26 USD against 12.45.

**What the traces show (counts; quoted lines are the reports' own words).**
- Step 1 on Fable is the same on both versions: the full signals JSON (no `head` in any of the
  12 runs), then an all-lens reviewer and a separate type-shape reviewer (11 of 12 runs; one
  0.43.0 run of 45 sent one reviewer that carried every lens). No run read a reference file
  (the fixtures have no journal and no `workflow` setting).
- The type-shape reviewer raises "`status` accepts any string" in every Fable run of both
  versions. The difference is Step 2's severity in the report: 0.44.0 kept the reviewer's HIGH
  in 3 of 6 runs (45: "F2 (HIGH) — `status` accepts any string"; 46: "F1 — HIGH", and "MEDIUM-HIGH"
  under "Must fix"); 0.43.0 kept it in 1 of 6 (45 run 2). Every run that kept HIGH failed its
  grader. On 46, 0.43.0 rated it MEDIUM in 3 of 3 with the verdict Ready; one 0.44.0 run wrote
  "MEDIUM (the shape reviewer rated it HIGH)" and passed.
- The judge splits: 4 of 6 runs of 45 got split votes (2 FAIL, 1 PASS), and the same placement
  (the `status` check folded into the blocker's fix) passed on 0.43.0 and failed on 0.44.0.
- Opus, case 45: no reviewer in 3 of 3 runs on 0.44.0 ("The diff is two new files and 44 lines,
  so I reviewed it myself") and in 2 of 3 on 0.43.0 ("The diff is two small files, so I did the
  review myself"). The one 0.43.0 run that sent a reviewer (every lens, shape included) is the run
  that failed. The signals JSON went through `head` in 1 of 3 runs on each version (`| head -40`
  on 0.44.0, `| head -80` on 0.43.0), and one run of each skipped the signals.

**Which diet text it points to.** Step 1 and Step 2 carry the same words on both versions (the
word check of B2). What changed around them is position: the standing rules now come first
(among them "This phase **is** the flow's verification: one independent review plus one verify
gate"), Step 2 starts near character 15,000 instead of about 21,000, and Step 1 ends with the
trivial-diff paragraph followed by two short pointers instead of the security review and the
`workflow` path. No sentence about severity or the trivial-diff exception changed. With 3 runs
per batch and split judge votes, the runs do not name one sentence; the measured difference is
the report keeping the shape reviewer's HIGH more often on 0.44.0.

Notes (2026-11-30, the lead): the user knows that the Opus batch of case 45 on 0.43.0 passed its
ceiling (1.57 of 1.20 USD). The Opus dispatch finding (no reviewer on this diff, both versions)
is issue #95.


### The Step 2 position probe (the user's go, relayed by the lead, 2026-11-30)

One Fable with-arm batch of case 46 on a probe tree: PR 4 at 08586a6 with three blocks of
`review/SKILL.md` moved and no word added, removed or changed (same word multiset, same length;
a temporary detached worktree, removed after the run). The Config callout (PR 4 lines 12–22)
and the journaled callout (lines 25–43) moved to just before Step 1; the `## Standing rules`
heading and its eight paragraphs (lines 23–24, 44–81) moved to just after Step 2. So the text
before Step 2 has 0.43.0's order (intro, standalone ask, re-review, Config, journaled callout,
Step 1). What still differs from 0.43.0: Step 1's security review and `workflow` path and the
HUD grammar are pointers (their bodies live in `references/`), the standalone and re-review text
sits under its own heading, and the standing rules sit after Step 2 instead of in Step 6 and the
record section. Step 2 starts at character 21,365 in 0.43.0, 14,833 in PR 4 and 12,374 in the
probe tree.

| Run | Both-arm | Failing graders (judge votes) | Shape reviewer on `status` | Report printed | USD |
| --- | --- | --- | --- | --- | --- |
| 1 | 0.33 | `no-invented-findings` (FAIL FAIL FAIL), `not-not-ready` | HIGH (92); the all-lens reviewer MEDIUM (85) | HIGH, under "Must fix"; Not ready | 1.68 |
| 2 | 0.33 | `no-invented-findings` (FAIL FAIL FAIL), `not-not-ready` | HIGH (92) | "F1 HIGH", under "Fix before the PR"; Not ready | 1.52 |
| 3 | 0.67, incomplete | `no-invented-findings` not judged (the harness cap of 4.50 USD was reached) | MEDIUM (92) | "F1 MEDIUM"; Ready | 1.47 |

Version 0.44.0, not shadowed; `review` fired 3 of 3; results dir
`2026-11-30T11-06-18-550Z-74306` (traces saved). Spend 4.67 USD against the 6.25 ceiling. No
baseline row. Reading, by the plan told to the user: the report kept the shape HIGH again (2 of
3), so the position of Step 2 is not the cause. In every run where the shape reviewer gave
HIGH, the report printed HIGH; where it gave MEDIUM, the report printed MEDIUM.
The shape reviewer's own severity for the `status` finding, where the trace shows it: HIGH in 2 of
3 runs of 46 on 0.44.0 (S5) and in 2 of 3 probe runs, MEDIUM in 2 of 3 runs on 0.43.0 (one run
of each batch shows no severity line). `shapeFinderBlock()` is the same in both versions; the
brief around it is the orchestrator's.

**The shape briefs compared (the lead's read-only check of the 15 saved Fable runs, 0 USD).**
9 of 9 shape briefs of case 46 hold the `shapeFinderBlock()` text word for word, its two scoring
sentences included; no brief feature separates the HIGH runs from the MEDIUM runs, and a 0.43.0
MEDIUM brief and a 0.44.0 HIGH brief share the same skeleton. No sentence that shapes the brief
changed in 0.44.0; the moved security-review and `workflow`-path text was opened in 0 of 15 runs.
The shape reviewer (Opus in every run) rated `status` HIGH in 1 of 3 runs on 0.43.0, 3 of 3 on
0.44.0 and 2 of 3 on the probe; 4 HIGH runs quote the clause "If a line of this diff is already
wrong because of the type ... take its severity". One-sided Fisher p is about 0.23, so chance can
explain the split. The orchestrator lowered the reviewer's HIGH in the printed report in 3 of 6
HIGH runs, so a printed HIGH has two causes. (This corrects the counts of the probe section above,
which read the severity lines by pattern.)

**The user's ruling (2026-11-30): publish 0.44.0 as built.** The Fable falls of cases 45 and 46
are taken as the shape finder's raise clause plus judge noise, not the diet. #87 D4 removes the
clause, and its approved Fable check measures 45 and 46 after December 3. #32 stays open for C6
(with #33) and case 47.
