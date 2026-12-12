---
type: adr
title: "0041. A skill body puts its standing rules first and fits the compaction window"
created: 2026-11-28
updated: 2026-12-08
tags:
  - adr
  - shipgate
  - skills
status: accepted
date: 2026-11-28
issue: "#32 (shipgate); child of #37"
related:
  - "../prd/skill-diet.md"
  - "./0006-output-style-rule-as-a-repeated-callout.md"
  - "./0018-config-layers-resolve-per-section-nearest-first.md"
---

# 0041. A skill body puts its standing rules first and fits the compaction window

> Each `SKILL.md` states the rules that bind its whole phase before its procedures, and is at
> most 500 lines and 18,000 characters. A section that only some runs need moves into
> `references/`, one level deep, behind one pointer line that names the moment to read it.

Accepted as an executive decision: each move is reversible, and the guards are cheap.

## Context

- After a compaction, Claude Code re-attaches the first 5,000 tokens of each invoked skill,
  25,000 tokens in total, newest skill first.
- `review` holds 45,950 characters (713 lines). Its verdict record, its dispositions and the
  user's go start at about 7,300 tokens, so a compaction drops them. `feature` holds 28,383
  characters; its always-on disciplines start at about 5,500 tokens.
- `setup` (23,624), `model-tiers` (18,641) and `structured-debug` (18,538) are also above
  18,000 characters.
- Several `review` and `feature` sections apply to some runs only: the Workflow path (the
  `orchestration.review` setting), the security review (a security-sensitive change), the
  MR/PR and the feedback cycle (after the verdict), the close-out (after a merge), epic mode,
  and setup's update mode.
- The official guidance: keep `SKILL.md` under 500 lines and move detail to files that
  `SKILL.md` names, with the moment to load each.

## Decision

1. **Standing rules first.** A standing rule binds the whole phase: an event that is owed, a
   gate, a cap, a "never". `feature` moves its always-on disciplines up, after the flow and
   the executive contract. `review` opens with the rules it holds today in Step 6 and in its
   record section, moved, not reworded: the verdict event is owed as it is stated, the two-
   round cap, no stacked self-check, and the go is the user's.
2. **Size.** Each `SKILL.md` is at most 500 lines and 18,000 characters (about 4,500 tokens at
   4 characters a token). `model-tiers` keeps its size until #29 redesigns it.
   *Amended 2026-11-29 (the lead's executive decision, open for the user's veto):* three skills
   are exempt, each held at its budget by the size test: `model-tiers` (258 lines, 18,446
   characters) until #29, `feature` (360 lines, 22,343 characters) and `review` (412 lines,
   25,310 characters), which #87 lowered in 0.45.0 and in D5, #95 in 0.50.0, and #117 in
   0.51.0. Their standing rules sit in the first 16,000 characters (SC-004).
   *Amended 2026-12-07 (the lead's executive decision, open for the user's veto):* #29 did
   not redesign `model-tiers`. It shrank to two rules, and the skill gained two sentences.
   `model-tiers` keeps its exemption for good, held at its budget by the size test:
   `model-tiers` (260 lines, 18,647 characters).
   Two facts decide it. No eval case judges a cut of this skill, so a cut of 647 characters
   would go out unmeasured (ADR 0042). And one stream dispatched workers since 0.45.0, so a
   cut would help few flows.
   *Amended 2026-12-08 (the user's decision on #137, ADR 0052):* `feature` is renamed `flow`,
   and its explorer fan moved to a reference. It is held at its budget by the size test:
   `flow` (317 lines, 19,712 characters).
   *Amended 2026-12-12 (the user's decision on #150):* the lead rule's new sentence took
   words cut from `flow`'s always-on disciplines. The user restored two of those cuts word
   for word, and the budget pays for them: `flow` (317 lines, 19,807 characters). By the
   estimate of 4 characters a token, that is about 4,952 tokens of the 5,000 a compaction
   keeps.
3. **Moves.** `review`: the Workflow path, the security review, the MR/PR with the feedback
   cycle, and the record forms with the go move to four files under
   `skills/review/references/`. The worklog's review-round grammar for the HUD moves into the
   worklog template. `feature`: the close-out, epic mode and the explore Workflow arguments
   move to `skills/feature/references/`. `setup`: update mode moves to
   `skills/setup/references/`.
4. **Pointer form.** `SKILL.md` keeps one line per moved file: the file, and the moment to
   read it ("Before you append the verdict, read `references/record.md`"). A reference file
   names no other reference file.
5. **Copies stay.** The repeated callouts (ADR 0006, ADR 0018) stay in each skill: a skill
   loaded on its own has no other copy in context.

## Alternatives considered

- **Reorder only.** The standing rules survive a compaction, and no Read is added. But
  `review` stays at 713 lines, and every review pays for the sections it does not use.
- **Split `review` into several skills.** Each would need its own description in every
  session, and the trigger table would grow.
- **One shared callout in `feature`.** It saves about 3,100 tokens of repeated text per full
  flow, but a skill loaded alone (most `verify`, `review` and `structured-debug` loads) would
  lose the rule. ADR 0006 and ADR 0018 chose the copies for that reason.

## Consequences

- Each `feature` load carries about 6,500 fewer characters. A `review` load carries about
  25,000 fewer at the start. A journaled review reads the record file (about 11,700
  characters) at the verdict, and a review on the `workflow` setting reads the Workflow file
  (about 6,300). So the saving at the review's start is real, and the total per review is
  smaller than it looks: the gain is that the standing rules survive a compaction.
- A model can skip a pointer and write a payload without its form. `journal.py append`
  validates the payload and names the fault, so the error surfaces at once.
- Prose tests that read a moved section read it from its new file. A size test holds each
  skill at or under its size after the diet.
