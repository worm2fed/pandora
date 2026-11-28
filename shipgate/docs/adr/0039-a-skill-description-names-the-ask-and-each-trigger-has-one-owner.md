---
type: adr
title: "0039. A skill description names the ask, and each trigger phrase has one owner"
created: 2026-11-28
updated: 2026-11-28
tags:
  - adr
  - shipgate
  - skills
status: accepted
date: 2026-11-28
issue: "#32 (shipgate); child of #37"
related:
  - "../prd/skill-diet.md"
  - "../research/2026-11-25-eval-suite-audit.md"
---

# 0039. A skill description names the ask, and each trigger phrase has one owner

> Each description says the ask that loads the skill, the capability it computes, and a
> negative trigger where another skill owns a near phrase. It is at most 600 characters. A
> test holds the table of trigger phrases and their one owner.

Accepted by the user on 2026-11-28, in the lead's question dialog. The drafts ship only if
every one of the 23 probes matches its expectation in 3 of 3 runs on both session models.

## Context

- The 12 descriptions hold 9,041 characters in every session. `review` has 1,495 and
  `verify` 1,383; the listing caps an entry at 1,536.
- The listing budget is 1% of the context window. Over it, Claude Code drops the
  descriptions of the least-invoked skills first. `verify`, `structured-debug` and
  `workspace` are the least invoked (4, 5 and 5 loads in 148 sessions).
- `route-and-map` claims "what to check before opening a PR", review's ask. `feature`
  repeats three other skills' trigger phrases as its negative trigger. `verify` quotes five
  example asks, one of them the prompt of eval case 22 word for word.
- All 19 trigger probes pass 3 of 3 on both models today. 16 of them are negative; only 08,
  09 and 10 check that a skill fires.

## Decision

- Each model-visible description states the ask, the computed capability where one exists,
  and a negative trigger that names the owner skill, not its phrases. At most 600
  characters; at most 5,000 in total.
- One owner per phrase: review owns "review before a push or an MR/PR", "rank the changed
  files by regression risk" and the re-review; route-and-map owns "what a change affects or
  breaks", "which files depend on" and "where new logic belongs"; structured-debug owns "where
  a bug lives" and the pasted trace; verify owns "confirm the tests pass" and "tell me when
  it's done"; feature owns "what's next", the resume, the merge and the sweep.
- "What to check before opening a PR" moves from route-and-map to review.
- `clarify`, `design` and `implement` keep their descriptions: they are short, and their
  probes pass.
- Four positive probes join the set before the change ships: verify, the review re-review,
  the knowledge-base recall and the feature resume.

The drafts and their sizes are in the worklog: 9,041 characters become 4,814 in the model's
listing (5,068 with `setup`'s, which ADR 0040 hides).

## Alternatives considered

- **Keep the long descriptions.** No trigger risk. The cost stays at about 1,060 tokens per
  session, and the least-invoked skills stay the first to lose their descriptions.
- **A `when_to_use` field.** It counts toward the same 1,536-character cap and the same
  budget, so it saves nothing.
- **Cut to the bare ask, with no capability.** Shorter still, but the capability ("ranks by
  git history", "computes the blast radius") is what tells the model that the skill can do
  what a plain read cannot.

## Consequences

- About 4,200 fewer characters in every session of every project with the plugin.
- A description change can lose a trigger. The 23 probes on both models guard it; a probe
  that misses puts that skill's old description back.
- A test pins the length, the total and the owner table, so a later edit cannot add a
  phrase that another skill owns.
