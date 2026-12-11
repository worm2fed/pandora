---
type: adr
title: "0054. A lead records its briefs and next steps as events; relays and rulings stay gate decisions"
created: 2026-12-09
updated: 2026-12-09
tags:
  - adr
  - shipgate
  - journal
status: accepted
date: 2026-12-09
issue: "#138 (https://github.com/worm2fed/pandora/issues/138)"
related:
  - ../prd/lead-stream.md
  - ./0053-a-lead-stream-is-marked-when-it-opens-and-lifts-no-gate.md
  - ./0023-the-users-go-is-recorded-where-the-user-answers.md
  - ./0010-a-user-row-records-its-writing-session.md
---

# 0054. A lead records its briefs and next steps as events; relays and rulings stay gate decisions

> Two new event types on a lead stream: `brief-sent` (the session a lead briefed) and
> `next-step` (what a stream waits for next). A relay of the user's answer and a ruling of the
> lead's own stay gate decisions on the lead stream, with an optional `stream` key.

The lead ruled this on 2026-12-09, open to the user's veto (stream
`feat/138-lead-in-journal`, seq 6654). It is option (a) of the analysis of #138.

## Context

A lead keeps by hand which sessions run, what each waits for, the next step for each report,
and the plan across streams. The journal has no event for any of them. So the lead's stream
holds stand-ins (measured 2026-12-08):

- 28 deviations of kind `epic-handoff`, `epic-log` or `epic-batch-done`, until 2026-11-25;
- 7 gate decisions that are state notes ("Idle point. …"), after that date;
- 6 gate decisions that record the start of a session ("How does #61 start?").

Since 2026-12-06 the lead also puts its brief paths in `refs`: 33 rows. That is the only
record of where the briefs are.

Relays and rulings already have a home. 133 gate decisions on the lead stream relay the
user's answers (actor `user`, `recorded_by` the lead's session), and 36 are rulings of the
lead's own. Since 2026-11-26 the child records its own copy of each relay (56 rows, actor
`orchestrator`, `raised_by: user`). Its digest and its retro read its own stream.

## Decision

1. **`brief-sent`**, on a lead stream only. It takes these keys:
   - `stream` (required): the child stream, by its exact name;
   - `brief`: the brief's path;
   - `role`: `analysis`, `design` or `build`;
   - `note`: one sentence.

   It is the lead's link to the child (ADR 0053 point 5). It records which sessions run and
   where their briefs are.
2. **`next-step`**, on a lead stream only. It takes these keys:
   - `stream` (optional): the child stream;
   - `waits_for`: `user`, `lead`, `session` or `merge`;
   - `note` (required);
   - `refs`.

   The newest row for a stream wins. A row with no `stream` is the lead's own next step. A
   plan across streams is such a row, with the plan file in `refs`. An idle point is such a
   row too.
3. **Relays and rulings stay gate decisions on the lead stream.** `gate-decision` gains an
   optional `stream` key that names the child the decision governs. A relay is the user's
   answer: actor `user`, as today. A ruling is the lead's own: actor `orchestrator` and
   `raised_by: orchestrator`. The child keeps its own copy. The plugin's text never records
   either one at gate `commit` or `publish`: only the user and the recorder hook record a go
   (ADR 0023).
4. **The cap.** Both new types keep the 1 KB payload cap. Each row is a pointer and one
   sentence. The journal refuses `brief-sent` and `next-step` on a work stream.
5. **Binding.** Both types bind the session that writes them, like any row of the lead's
   own. A lead session's first row on its lead stream binds that stream (ADR 0056).

## Alternatives considered

- **(b) A relay recorded once, on the child, with a non-binding marker.** One copy would sit
  where the decision governs. But it needs a new marker on `gate-decision`, and the approval
  path must never read that marker as a go. That is a change in a security-sensitive area.
  Also, the forgery net refuses any `source` a model writes, so the marker would need its own
  key and its own rule in the hook.
- **(c) The child records the relay, and the lead records nothing.** It adds no row. But the
  lead would then depend on the child's paraphrase of the user's words, and the lead's
  handoff would have to read every child to list the user's decisions.
- **One event type, `lead-note`, with a free `kind`.** It is smaller. But the handoff must
  find the link to a child and the newest step for each stream. Two shapes with required
  keys make both a lookup, not a parse of text.
- **A `plan-set` type of its own.** It is clearer. But no count yet shows that a plan needs
  more than a ref and one sentence. It waits until the retro shows a need.

## Consequences

- The lead's handoff can say which sessions run, where their briefs are and what each waits
  for (ADR 0055).
- State notes leave the gate decisions and the deviations. `gate-decision` keeps its meaning:
  a question and its answer.
- A relay still exists twice, on the lead stream and on the child. The `stream` key ties the
  two copies together.
- `stats` and the retro count the new rows with no special rule for now. A lead section in
  `stats`, and leaving lead streams out of the flow counts, are follow-ups.
- `journal.py vocab` lists two more types. Each is refused on a work stream, so a work flow
  never meets them.
