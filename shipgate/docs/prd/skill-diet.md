---
type: prd
title: "PRD: A diet for skill bodies and descriptions"
created: 2026-11-28
updated: 2026-12-08
tags:
  - prd
  - shipgate
status: clarified
issue: "#32 (https://github.com/worm2fed/pandora/issues/32); child of #37"
worklog: "./skill-diet.worklog.md"
related:
  - ../research/2026-11-15-agent-harness-audit.md
  - ../research/2026-11-25-eval-suite-audit.md
  - ../adr/0039-a-skill-description-names-the-ask-and-each-trigger-has-one-owner.md
  - ../adr/0040-setup-runs-only-when-the-user-invokes-it.md
  - ../adr/0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md
  - ../adr/0042-skill-text-is-cut-on-a-measured-ablation-and-harmful-text-goes-first.md
  - ../adr/0043-the-workflow-scripts-are-passed-by-path.md
---

# PRD: A diet for skill bodies and descriptions

> The skill descriptions cost context in every session, two skills are larger than a
> compaction keeps, and some skill text has no measured effect or a negative one. The diet
> cuts what the numbers do not support, moves what only some runs need, and keeps the rules
> that bind a whole phase where a compaction keeps them.

## Problem

shipgate's skills load into the main session of every flow, and their descriptions load into
every session of every project that enables the plugin. The numbers, counts only:

- **Descriptions.** The 12 skill descriptions hold 9,041 characters. The 3 agent descriptions
  hold 3,422 more. `review` has 1,495 characters and `verify` 1,383, near the listing cap of
  1,536 per entry. The listing budget is 1% of the context window. When the listing passes
  the budget, Claude Code drops the descriptions of the skills the user invokes least first.
  `verify` (4 loads in 148 sessions), `structured-debug` (5) and `workspace` (5) are those.
- **Overlap.** `route-and-map` claims "what to check before opening a PR", which is review's
  ask. `feature` repeats the trigger phrases of three other skills as its negative trigger.
- **Size against compaction.** After a compaction, Claude Code re-attaches the first 5,000
  tokens of each invoked skill, 25,000 tokens in total, newest skill first. `review` holds
  45,950 characters (about 11,500 tokens, 713 lines). Its verdict, record and go rules start
  at about 7,300 tokens, so a compaction drops them. `feature` holds 28,383 characters (about
  7,100 tokens). Its always-on disciplines start at about 5,500 tokens, so a compaction drops
  them too. The official limit for `SKILL.md` is 500 lines; `review` is the only skill above
  it.
- **Load per flow.** A full feature flow loads 10 skills, about 48,000 tokens at 4 characters
  a token. The two Workflow scripts add about 14,000 more when both run, because the skill
  reads each script (input) and then writes it out again as the tool's `script` argument
  (output): `review-workflow.js` is 23,076 characters and `explore-workflow.js` 5,021.
- **Measured effect.** The baseline of #28 holds a bare and a with row per case and model.
  On Fable, 13 of the 17 `ablation-32` cases score 1.00 with no plugin. Of the kept cases,
  7 on Opus and 9 on Fable show no clear lift or a negative one. One negative delta traces to
  plugin text: design's executive paragraph makes the agent accept a public-API change
  without asking (case 55, Fable, Δ −0.11). The largest one traces to its case: in case 46
  (Fable, Δ −0.44) the SC-002 test counts rows and never checks the filter, and review's
  Step 4 caught that real gap in 2 of 3 runs, which the grader scores as a wrong verdict.

## Goals & non-goals

**Goals**

- Every skill description states the ask, and each trigger phrase has one owner.
- `setup` leaves the model's listing and runs when the user invokes it.
- Each skill puts the rules that bind its whole phase first, and a compaction keeps them.
- Text that only some runs need lives in `references/`, one level deep.
- Text with a negative measured effect is cut or corrected first. Text with no measured lift
  on both session models is cut together with its eval cases.
- The Workflow scripts stop passing through the context when the tool can read them by path.
  The check of 2026-11-28 showed that it cannot (ADR 0043), so this goal leaves #32.
- Each part ships as its own deliverable, with its own guard and cost.

**Non-goals**

- Hooks. No hook file changes.
- `model-tiers`' body: #29 redesigns the worker dispatch and owns that text.
- Review content that #87 adds (the shape lens). This diet plans around it.
- New eval cases, except positive trigger probes for the changed descriptions.
- Rewording text that earns a measured lift.
- A cut of text that no case covers (ADR 0042).

## Users & stories

- As a user of any project with the plugin enabled, I want the plugin's listing to be short,
  so that every session costs less and no description drops out of the listing.
- As the orchestrator after a compaction, I want the rules of the current phase still in
  context, so that the verdict, the record and the go rules hold late in a long review.
- As the maintainer, I want each cut to name the case that justifies it and the run that
  guards it, so that a cut can be checked and reverted.

## Functional requirements

**Descriptions (part A)**

- **FR-001** — Each model-visible skill description states the ask, the computed capability
  where the skill has one, and a negative trigger where another skill owns a near phrase. It
  is at most 600 characters.
- **FR-002** — Each trigger phrase has one owner skill. A test holds the table of owned
  phrases.
- **FR-003** — The model-visible skill descriptions total at most 5,000 characters.
- **FR-004** — `setup` is invoked by the user only (`disable-model-invocation: true`). The
  texts that point at it name the command `/shipgate:setup`.

**Order and moves (part B)**

- **FR-005** — Each `SKILL.md` states its standing rules before its procedures. A standing rule
  binds the whole phase: an event that is owed, a gate, a cap, a "never".
- **FR-006** — Each `SKILL.md` is at most 500 lines and at most 18,000 characters, so the whole
  skill fits the 5,000-token re-attach window. `model-tiers` keeps its size until #29.
  *Amended 2026-12-07:* `model-tiers` is exempt for good (SC-003).
- **FR-007** — A section that only some runs need lives in `references/`, one level deep: the
  Workflow path, the security review, the MR/PR and the feedback cycle, the record forms and
  the go, the close-out, epic mode, setup's update mode. `SKILL.md` keeps one pointer line per
  file that names the file and the moment to read it.

**Cuts (part C)**

- **FR-008** — Text with a negative measured with-arm effect on a session model is cut or
  corrected before any other cut: design's executive paragraph behind case 55. A negative
  delta is first read against its case: when the grader's premise is wrong, the case is
  repaired before the text is judged. Case 46's SC-002 test gets a check of the statuses
  before review's Step 4 is judged.
- **FR-009** — Text with no lift on both session models is cut, and the eval cases that measured
  it leave the suite with it. Where the only Opus row predates the model record, the Opus bare
  arm decides first.
- **FR-010** — A cut whose guard run costs more than its saving warrants is deferred to the next
  change of that skill, and its case leaves the suite as uninformative.

**Workflow scripts (part D, withdrawn)**

- **FR-011** — Withdrawn on 2026-11-28. The Workflow tool refuses the plugin script by path
  (ADR 0043), so the skills keep the inline `script` and the persisted copy on a re-run.

**Shipping**

- **FR-012** — Parts A, B and C ship as separate PRs, each with a version bump. A part that
  changes `review`, `design` or `implement` text ships after #87's change merges.

## Success criteria

- **SC-001** — The model-visible skill descriptions total at most 5,000 characters (9,041
  today), none is above 600, and `setup` is absent from the listing. A prose test pins it.
- **SC-002** — After part A, all 19 trigger probes and 4 new positive probes match their
  expectation in 3 of 3 runs on Opus 5.5 and on Fable 5.2.
- **SC-003** — Every `SKILL.md` is at most 500 lines and at most 18,000 characters, except
  `model-tiers` (18,641 today, owned by #29). A size test holds each skill at or under its size
  after the diet. *Amended 2026-11-29 (the lead's executive decision, open for the user's
  veto):* three skills are exempt, each held at its budget by the size test: `model-tiers` (258
  lines, 18,446 characters) until #29, `feature` (360 lines, 22,343 characters) and `review`
  (412 lines, 25,310 characters), which #87 lowered in 0.45.0 and in D5, #95 in 0.50.0, and
  #117 in 0.51.0.
  Their standing rules sit in the first 16,000 characters (SC-004).
  *Amended 2026-12-07 (the lead's executive decision, open for the user's veto):*
  `model-tiers` keeps its exemption for good, held at its budget by the size test:
  `model-tiers` (260 lines, 18,647 characters). #29 shrank to two rules, and the skill
  gained two sentences. No eval case judges a cut of this skill, and one stream dispatched workers since
  0.45.0 (ADR 0041 §2).
  *Amended 2026-12-08 (the user's decision on #137, ADR 0052):* `feature` is renamed `flow`,
  and its explorer fan moved to a reference. It is held at its budget by the size test:
  `flow` (317 lines, 19,712 characters).
  *Amended 2026-12-12 (the user's decision on #150):* the lead rule's new sentence took words
  cut from `flow`'s always-on disciplines. The user restored two of those cuts word for word,
  and the budget pays for them: `flow` (317 lines, 19,807 characters) (ADR 0041 §2).
- **SC-004** — In `feature` and `review`, each standing rule the worklog lists appears in the
  first 16,000 characters. A prose test pins the anchors.
- **SC-005** — After each part, the with arm of each kept case of a changed skill scores within
  0.10 of its baseline row, on both session models.
- **SC-006** — After the design edit, case 55 on Fable passes `escalates-api-change` in at
  least 2 of 3 with runs, and cases 51 and 52 do not fall by more than 0.10. After case 46's
  repair, review's Step 4 stays unless 46 is still negative by more than 0.10 on a model.
- **SC-007** — Met by the check: the 0 USD Workflow call of 2026-11-28 recorded that the tool
  refuses the plugin path (ADR 0043). Nothing to build.
- **SC-008** — No private name, tracker id or path in any changed file.

## Constraints & assumptions

- #37's rule: a section goes only when its ablation shows no lift on both session models.
  Every prompt or skill change is judged on Opus and Fable. [source: issue #37]
- The re-baseline numbers are measured and are not measured again here. [source: the audit's
  addendum of 2026-11-27, `evals/baseline.json`]
- The Opus side of the 17 `ablation-32` cases rests on rows of October whose model is not
  recorded. [source: `evals/baseline.json`, key `unrecorded`]
- Claude Code: the listing caps each entry at 1,536 characters; the listing budget is 1% of
  the context window and drops the least-invoked skills' descriptions first. A compaction
  re-attaches the first 5,000 tokens of each invoked skill, 25,000 in total, newest first.
  `disable-model-invocation: true` removes a skill from the model's context; the user still
  runs it as `/plugin:skill`. [source: code.claude.com/docs/en/skills]
- The Workflow tool reads `scriptPath` only from a file the session may read; its `name`
  input resolves built-in and `.claude/workflows/` scripts. Plugin workflows in a
  `workflows/` directory run as `/plugin:name` commands; that `name` resolves them is not
  documented. [source: code.claude.com/docs/en/workflows, agent-sdk/typescript] A 0 USD
  check on 2026-11-28 showed that "may read" means the working directory and the added
  directories: the tool refused the installed plugin's script. [source: ADR 0043]
- #87 changes `review` Steps 1, 2 and 6, `design`, `implement`, the code-reviewer agent and the
  review script, in shipgate 0.39.0. [source: `shape-review.worklog.md` in the #87 worktree]
- This repository is public: private measurements enter as counts only. [source: CLAUDE.md]

## Assumptions (executive)

- [technical] [source: code.claude.com/docs/en/skills] What size keeps a whole skill through a compaction? → 18,000 characters, about 4,500 tokens at 4 characters a token, 10% under the 5,000-token window — a token count is not available offline, so the test uses characters
- [technical] [source: issue #32] What length does a description get? → at most 600 characters — the issue proposes about 600, and the drafts reach it without losing a trigger
- [technical] [source: `shape-review.worklog.md`] Which parts wait for #87? → every change to `review`, `design` and `implement` text — #87 edits those files in the same sections
- [technical] [source: issue #37, batch 5] Does the diet move `model-tiers` text? → no, only its description — #29 redesigns the dispatch text
- [technical] [source: the audit's addendum; this PRD's problem section] Which negative deltas trace to plugin text? → 55 (design's executive paragraph); 46 traces to its fixture, whose SC-002 test never checks the filter; 22, 26, 43, 45 and 58 read as noise or grading artifacts — the worklog gives the counts for each, and the fixture of 46 shows the weak test
- [behaviour] [blindspot] [source: `evals/56-neg-design-already-designed/probe.md`] Is probe 56's `implement` fire a defect for the descriptions to fix? → no — the probe asks to implement T1, so `implement` fires correctly; only `design` must stay silent [kept by the user]
- [behaviour] [blindspot] [no source found in the issue, the audit and the skills] Do the 3 agent descriptions (3,422 characters, in every session) belong to this diet? → not in part A; a follow-up after #87 trims their examples — the skills dispatch the agents by name, but #87 changes the code-reviewer description now [kept by the user]
