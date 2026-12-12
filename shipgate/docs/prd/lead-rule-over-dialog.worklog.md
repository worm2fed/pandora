---
type: worklog
title: "Worklog: The lead rule overrides the dialog sentences; retro's stale context line"
created: 2026-12-12
updated: 2026-12-12
tags:
  - worklog
  - shipgate
status: in-progress
issue: "#150 (shipgate); tracked in #37"
related:
  - "./asks-name-the-tool.worklog.md"
---

# Worklog: The lead rule overrides the dialog sentences; retro's stale context line

> Build plan for #150. No PRD and no ADR: two sentences of skill text. The flow skips explore,
> clarify and design. Release: shipgate 0.59.1.

# Cause

1. `flow`'s standing rule says that a session that a lead's brief started asks its lead every
   question, in place of `AskUserQuestion`. Several phase-skill sentences name the dialog with
   "in both autonomy modes", which reads as an override of that rule. A session that opens the
   dialog waits in a pane that nobody watches.
2. `retro` step 5 says the journal does not record the maximum context of a flow session.
   Since 0.56.0 the `session-ended` row records `context_max`, and `journal.py stats` prints
   its median. `retro.py` does not count it.

# Design

- One sentence after the lead rule in `flow`'s always-on disciplines: the lead rule overrides
  every `AskUserQuestion` that a shipgate skill names, "in both autonomy modes" included; the
  commit and publish gos stay with the user, and the lead asks for them. The
  phase-skill sentences stay as they are. "A shipgate skill" and not "a phase skill": the
  issue's list holds `flow`'s own reference `epic-mode.md`, and `close-out.md` and `flow`'s
  phase-start ask are `flow`'s own text, not a phase skill's.
- `flow` is at its size budget (317 lines, 19,712 characters). The sentence takes words cut
  from the same section, the always-on disciplines. The budget does not change. Before: 317
  lines, 19,712 characters. After: 317 lines, 19,708 characters. The cuts, each with no rule
  change: "so no skill has to quote it"; "yet" after "exists"; "has made" to "makes"; the One
  batch bullet ("that produces" to "with", "read each new `version` from its append's
  output", "also ... too, and that transition moves the version as well" dropped); "asked it
  or decided it" to "asked or decided it"; the Hooks sentence ("what the harness can see");
  "ever" in "nobody ever writes"; "code changes" to "code"; the `/simplify` sentence ("is there
  for" to "does"); the Structured thinking bullet ("the idea", "actual", "to invoke", "the
  early, judgment-dense phases"). The glossary term "very mechanical" stays (review round 1).
- `retro` step 5: the retro does not count the maximum context. `journal.py stats` prints its
  median, and the user runs that command, not the retro: the retro's **Counts only** rule
  allows no other `journal.py` command.

# Build Plan

- [x] T001 Pins in `shipgate/tests/test_prose.py`, red before the edit: the new `flow`
  sentence, and `retro`'s new context line with the old one gone.
- [x] T002 The `flow` sentence, with cuts in the same section to stay within the budget.
- [x] T003 The `retro` step 5 line.
- [x] T004 Release 0.59.1: `plugin.json`, `marketplace.json`, the CHANGELOG entry.
- [x] T005 Review round 1 fixes: F1, F3 to F7 (pins first, red before the edit).
- [x] T006 F2, on the lead's ruling: the README's measure-4 sentence, with a pin (red first).
- [x] T007 The user's decision after PR #154 opened: restore two cuts word for word, raise
  `flow`'s budget to the new size (pin first, red before the edit).

## What changed

- A session that a lead started now asks its lead, also where a skill says `AskUserQuestion`, "in both autonomy modes".
- The commit and publish gos stay with the user, and the lead asks for them.
- The retro report and the README no longer say that the journal does not record the maximum context; they point to `journal.py stats`.

# Review round 1

Three finders (correctness, conventions+design, shape) on `git diff 35840e7`; one refuter on
the HIGH finding, which held.

- F1 HIGH `shipgate/skills/flow/SKILL.md:150` — a size cut dropped "very" from the glossary term "very mechanical"; fixed: the term is back and a pin holds it.
- F2 MEDIUM `shipgate/README.md:669` — the README repeats the stale claim that measure 4 is in no journal yet; fixed on the lead's ruling (fold): the README says what the retro says, and a pin holds it.
- F3 MEDIUM `shipgate/skills/retro/SKILL.md:145` — the new line named `journal.py stats`, which the retro's Counts only rule forbids it to run; fixed: the line says the user runs that command, not the retro.
- F4 MEDIUM `shipgate/skills/flow/SKILL.md:103` — "This rule" could point at the bullet's own rule; fixed: "The lead rule".
- F5 LOW `shipgate/tests/test_prose.py:2262` — the new pin repeated the end of the old pin; fixed: it starts at the new sentence.
- F6 LOW `shipgate/CHANGELOG.md:13` — the entry told an unrecorded failure in the past tense; fixed: "could read", "No such case is on record".
- F7 LOW `shipgate/docs/prd/lead-rule-over-dialog.worklog.md:37` — the worklog did not list the size cuts; fixed in the Design section.

## Rejected findings

- `shipgate/docs/prd/lead-rule-over-dialog.worklog.md:53` (LOW 45): the What changed items are one line each because `journal.py digest` reads one line per item.
- `shipgate/skills/flow/SKILL.md:120` (LOW 40): "Don't assume +1" already states that the version can move by more than one; the dropped clause only restated it.
- `shipgate/skills/flow/SKILL.md:136` (LOW 35): the Hooks sentence names the same three captures as before; "what the harness can see" added no capture.
- `shipgate/skills/flow/SKILL.md:162` (LOW 35): "map phases to lens skills" in a config section about lenses keeps the purpose; the next sentence names the lens again.

# Fix round after the PR (the user's decision)

The user read the cut list and restored two cuts in `flow` word for word, as at 35840e7:

- the One batch bullet: "a phase-owning event may write its implied `phase-entered` too, and
  that transition moves the version as well.";
- the Structured thinking bullet: "may map phases to actual lens skills to invoke (typically
  the early, judgment-dense phases: clarify, design)".

The other cuts stay. The budget pays for the two: `flow` rises from (317, 19712) to (317, 19807)
in `SIZE_BUDGETS`, with #150 and the reason in the comment above it. ADR 0041 §2 and the
skill-diet PRD's SC-003 name each budget, and a test checks them, so both get an amendment.
Two paragraphs are rewrapped, with no word change, to keep 317 lines: the Record as you go
lead-in and the One batch bullet. By the ADR's estimate (4 characters a token) `flow` is about
4,952 tokens of the 5,000 that a compaction keeps: a margin of 193 characters. The always-on
disciplines still end inside the 16,000-character anchor window. Main moved first (#153, #155);
the branch took it in with a merge. A pin holds both restored clauses.
