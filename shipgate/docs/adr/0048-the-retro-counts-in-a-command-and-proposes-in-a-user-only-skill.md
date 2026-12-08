---
type: adr
title: "0048. The retro counts in a command and proposes in a user-only skill"
created: 2026-12-08
updated: 2026-12-08
tags:
  - adr
  - shipgate
  - journal
  - skills
status: accepted
date: 2026-12-08
issue: "#35 (https://github.com/worm2fed/pandora/issues/35); tracked in #37"
related: ["../prd/retro.md", "0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md", "0040-setup-runs-only-when-the-user-invokes-it.md", "0042-skill-text-is-cut-on-a-measured-ablation-and-harmful-text-goes-first.md"]
---

# 0048. The retro counts in a command and proposes in a user-only skill

> `journal.py retro` prints counts and the previous window, and no proposal. A skill that
> only the user starts, `/shipgate:retro`, turns the counts into proposals by a fixed mapping
> and applies #37's follow-up bar to each. Neither changes anything on its own.

The user decided the form on 2026-12-08 (fork 1). The lead ruled that the command prints no
proposals (fork 3), open to the user's veto.

## Context

- On 2026-12-07 the lead wrote three counts-only scripts by hand, 798 lines, to decide 17
  items of #37. A replay on this repository's journal shows that a standing count gave the
  deciding number for 7 of the 17. A person shaped the rule or overruled the count in 5.
  The counts never wrote a rule, a threshold or a trigger.
- The model's skill listing holds 4,814 characters in 11 descriptions. The cap is 5,000
  (`LISTING_MAX` in `shipgate/tests/test_prose.py`). A skill that the model loads on its own
  would have 186 characters for its description, and it would need trigger probes on both
  session models: 0.35 to 0.83 USD a probe on Opus, 0.71 to 1.67 on Fable.
- A skill with `disable-model-invocation: true` is not in the listing, as `setup` is not (ADR
  0040). Nothing triggers it but the user, so there is no trigger to probe.
- The batch 5 triage found that #35 "as written adds to the list" of follow-ups: the rate was
  1.7 to 2.0 new follow-ups per deliverable. What stopped them was the follow-up bar.

## Decision

1. **The command counts.** `journal.py retro` prints counts over a window and the window
   before it, for each journal it reads. It prints no proposal, no threshold and no verdict.
   Its output is the same every time for the same rows and window.
2. **The skill proposes.** `skills/retro/SKILL.md` carries `disable-model-invocation: true`.
   It runs the command, maps each count to a kind of proposal by a fixed table, and writes
   for each proposal: the count and its previous value, the kind, the bar verdict (a wrong
   result or a blocked real flow), the reason in one sentence, and the home (a new issue, an
   existing issue, the wait list, closed unbuilt, or `sweep`).
3. **Neither acts.** The skill never edits a file, opens or closes an issue, closes a stream,
   appends to a journal or calls the network on its own. It ends with its report.
4. **No schedule.** The retro runs when the user starts it. Every retro so far came at a
   decision point, not on a date.

## Alternatives considered

- **The command only.** It replaces the scripts, which was the measured need. But the
  mapping from a count to a proposal and the bar would then live in the lead's head, and the
  user chose to write them down.
- **A model-visible skill.** It could start when the user asks for "a retro" in other words.
  It would cost most of the 186 free characters of the listing and probes on both models,
  for a skill that runs at most a few times a month.
- **Proposals in the command.** A threshold in code would decide what is a problem. On
  2026-12-07 each threshold was a person's choice per issue, so a fixed threshold would be
  wrong for most of them.
- **A weekly schedule.** A cloud task cannot read the local journal, and a local schedule
  writes counts that nobody reads.

## Consequences

- The command is testable as a pure count: fixture journals, exact numbers, no model.
- The skill is proven by real use, not by an eval: its first two uses are the gate review of
  2026-12-22 and #37's definition-of-done retro. It adds 0 characters to the listing.
- `test_prose.py`'s check that `setup` is the only skill out of the listing changes to name
  both user-only skills.
- A user who does not know the skill exists will not find it from the listing. The README
  names it, and the `feature` skill does not route to it.
