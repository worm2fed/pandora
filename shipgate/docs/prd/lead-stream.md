---
type: prd
title: "PRD: A lead session in the journal"
created: 2026-12-09
updated: 2026-12-15
tags:
  - prd
  - shipgate
  - journal
status: clarified
issue: "#138 (https://github.com/worm2fed/pandora/issues/138); follow-up of #137; tracked in #37"
worklog: "./lead-stream.worklog.md"
related:
  - ../adr/0053-a-lead-stream-is-marked-when-it-opens-and-lifts-no-gate.md
  - ../adr/0054-a-lead-records-its-briefs-and-next-steps-as-events.md
  - ../adr/0055-a-lead-stream-renders-as-a-lead-computed-from-its-children.md
  - ../adr/0056-a-lead-resumes-through-a-skill-that-only-the-user-starts.md
  - ../adr/0021-the-handoff-brief-is-computed-not-written.md
  - ../adr/0023-the-users-go-is-recorded-where-the-user-answers.md
  - ../adr/0040-setup-runs-only-when-the-user-invokes-it.md
---

# PRD: A lead session in the journal

> A lead session gets a stream of its own kind. The journal computes the lead's handoff from
> the streams it runs. The lead's rules go in a skill that only the user starts. A session
> that is no lead sees no change.

## Problem

A lead session runs other sessions. It writes their briefs, relays the user's decisions,
records each go request on the other session's stream, merges, and asks the close-out
question. The plugin knows a lead only as a string: a stream's `report_to` names it.

The measurement on this repo's journal (2026-12-08, read-only; the worklog's
**Measurement** section holds every count):

- The lead's stream is an ordinary work stream. It holds 217 rows: 183 gate decisions, 31
  deviations, 2 phase entries and 1 `flow-started`. It has stood in `explore` since
  2026-11-15. `status`, `position`, `handoff`, `digest` and the HUD print a child's
  worklog, "0/50" tasks and build rules for it.
- After a `/clear` the journal does not bring a lead back. 6 of 6 lead session starts bound
  no stream. Each `/clear` gives a new session id, and the lead's checkout is on the
  integration branch. The lead resumes from a hand-written note and a folder of briefs.
- The journal already holds most of a lead's state. For 32 child streams it can compute
  the phase, the last event, the open go request, the last verdict and its round, the PR,
  and whether the stream is done. At most 5 children were open at one time.
- The rest has no event. 35 rows on the lead's stream are state notes and 6 record the
  start of a session. They stand in for which sessions run, what each waits for, the next
  step and the plan across streams.
- `report_to` names a terminal and a command, never a stream. It comes in 3 forms over 32
  streams, so it cannot find a lead's stream.
- The analysis of #137 found that no plugin file holds 4 of 9 lead practices. These are
  the brief as the other session's whole context, "every question goes to the lead", how
  the lead records a relayed decision, and the split of a design session and a build
  session.

## Goals & non-goals

**Goals**
- A fresh lead session, after a `/clear` or a new start, resumes from the journal and the
  plugin's text alone. It reads its own notes only for what the journal cannot hold.
- The journal knows a lead's stream and its children. The lead records what it now keeps by
  hand: the sessions it briefed and the next step for each.
- A lead's stream prints a lead's position, never a build's.
- A session that is no lead pays nothing. Its status brief text does not change by one byte.
- No gate becomes weaker on any stream.

**Non-goals**
- No change to a hook script. The reply hook's rule for a gate word with no open go request
  waits for v2.
- No HUD view of a lead. The HUD's code does not change; only its contract fixture follows
  the journal's new keys.
- No `stats` section for a lead, and no change to the retro. Lead rows stay in their counts.
- No status brief line for a session that is not bound to a lead stream. There is no count-line
  tag either.
- No new journal command. `report_to` stays a free string, and the plugin names no
  terminal tool.

## Users & stories

- As the user, I clear a lead session and type `/shipgate:lead`. The new session prints the
  lead's handoff and goes on, with no note from me.
- As a lead, I see in one brief which sessions wait on the user and which wait on me.
- As a lead, I record the session I briefed and the next step for each report, so the next
  lead session knows them.
- As a session that a lead briefed, I see no change. My brief carries my lead's rules.
- As a user with no lead, I see nothing new in any session.

## Functional requirements

- **FR-001** — A stream is declared a lead stream when it opens: `flow-started` takes an
  optional `kind` whose one value is `lead`. A stream with no `kind` is a work stream, as
  today.
- **FR-002** — An existing stream becomes a lead stream with one `deviation` of
  `kind: lead-stream`. Its earlier rows stay. The mark is one-way.
- **FR-003** — The journal refuses the lead mark, in either form, on a stream that holds
  build evidence. Build evidence is a `clarify-passed`, `design-committed`,
  `design-queued`, `task-done`, `verify-run`, `review-verdict`, `review-disposition`,
  `mr-opened`, `capture-done`, `bug-reproduced` or `debug-root-cause` row. On a lead stream
  it refuses those events, `phase-entered` and `go-requested`. `--force` acts here as on
  every gate.
- **FR-004** — A lead mark lifts no gate. The Stop gate, the command gate, the reply hook,
  the approval path and `authorize` act on a lead stream as on any stream. The one change
  in evidence: on a lead stream, a `gate-decision`'s refs claim no artifact. Refs of every
  other event type keep their claim on every stream.
- **FR-005** — A lead records each session it briefs with `brief-sent` on its lead stream.
  The row names the child stream (required), the brief's path, the session's role
  (`analysis`, `design` or `build`) and a note.
- **FR-006** — A lead records a next step with `next-step` on its lead stream. The row
  names a child stream (optional), what the step waits for (`user`, `lead`, `session` or
  `merge`), a note (required) and refs. The newest row for a stream wins. A row with no
  stream is the lead's own next step or plan.
- **FR-007** — The journal refuses `brief-sent` and `next-step` on a work stream. Both keep
  the 1 KB payload cap.
- **FR-008** — `gate-decision` takes an optional `stream` key. It names the child stream
  that a relay or a ruling governs. Relays and rulings stay gate decisions on the lead
  stream, and the child keeps its own copy. The plugin's text never records one at gate
  `commit` or `publish`.
- **FR-009** — The children of a lead stream are each stream a `brief-sent` row on it names.
  When it is the only live lead stream, they also include each work stream with a
  `report_to` that opened at or after the lead stream's first row and that no other lead
  stream names.
- **FR-010** — `handoff --stream <lead>` prints the lead handoff, in this order: the header;
  the role, which names `/shipgate:lead`; the request; `report to`; waiting on the user;
  waiting on the lead; the open children; the done and suspended children; the plan; the
  decisions; the rules that bind. It prints no phase, task, worklog, open gate or build
  rule. `--json` prints the same document with `kind: lead`.
- **FR-011** — Each open child prints on one line: the stream, its phase, its last event
  and its age in days, its last verdict and round, its open go request (gate and seq), its
  PR, its newest `next-step` (what it waits for and the note) and its brief's path.
- **FR-012** — The lead handoff is bounded. Every line is at most 160 characters. Done and
  suspended children print at most 5 lines and a count. Decisions print at most 10, each
  with its seq, a relay marked as the user's.
- **FR-013** — The status brief prints a bound lead stream as a lead. It shows the header
  marked `lead`, one line of child counts, the last event and the last decisions. A last
  line names the handoff command and says that the user starts `/shipgate:lead`. It prints
  no phase, task or verify line.
- **FR-014** — A session that wrote on a live lead stream has that stream bound in its
  status brief, beside the stream it drives. The stream it drives is chosen as today.
- **FR-015** — With no bound lead stream, the status brief text is byte-identical to the
  text before this change.
- **FR-016** — `position` for a lead stream prints `kind: lead` and no phases, worklog, PRD,
  ADRs, tasks or verdict. `--json` gains `kind` for every stream. Its other keys keep their
  meaning on every stream, `publish` and `go` included.
- **FR-017** — `digest --stream <lead>` prints one line: a lead stream has no go digest,
  and each child has its own. It exits 0.
- **FR-018** — `streams --open` prints `lead` in place of a lead stream's phase.
- **FR-019** — A skill `lead` that only the user starts, as `/shipgate:lead`. The model
  never loads it on its own. Its body holds, standing rules first:
  - what the lead never does on its own;
  - start or resume: find or open the lead stream, and run its handoff first, before the
    lead's own notes. Its first row binds the session;
  - brief a session: one worktree and one stream per issue, and a `brief-sent` row. The
    brief carries the four rules that no other file holds, and `report_to`;
  - relay: the consequential forks go to the user in one dialog, the lead rules the routine
    ones, and each is recorded;
  - the go and the merge: pointers to the plugin text that covers them;
  - keep the record: a `next-step` at each report, and the plan. At each idle point the lead
    suggests a fresh lead session.
    *Amended 2026-12-15 (the user's correction, tracked in #37):* the lead suggests a fresh
    lead session only when the session is long: its context is past the `handoff` threshold,
    or it was compacted (ADR 0056, amendment B).

  It names no terminal tool.
- **FR-020** — In a project with no lead stream, and in a project with no journal, the
  status brief, the hooks and every gate act as before.

## Success criteria

- **SC-001** — On a copy of this repo's journal with its lead stream converted, `handoff
  --stream chore/agent-harness-audit` names no child worklog, no task and no build rule. It
  lists every open child with its phase, its last verdict and its open go request. All
  217 earlier rows stay.
- **SC-002** — A golden test pins the status brief text of a scripted journal with no lead
  stream. The text is byte-identical before and after the change, in every scenario of the
  HUD contract journal.
- **SC-003** — The lead handoff of a fixture with 30 open children prints at most 60 lines
  and under 8 KB, and no line is longer than 160 characters.
  *Amended 2026-12-11 (the lead's ruling during the build):* the 8 KB cap is the binding
  bound. The 60-line bound holds for 30 open children with no done child and no config
  section (measured: 60 lines, 7,035 bytes). Each done or suspended child (at most 5, then a
  count) and each line of a config section adds a line, so a fuller fixture prints more than
  60 lines under 8 KB (measured with 7 done children and a config: 71 lines, 7,716 bytes). No
  content is cut to fit the line count.
- **SC-004** — The journal refuses a lead mark on a stream with a `task-done`. With `--force`,
  the Stop gate still blocks a session that ticked that stream's worklog boxes with no
  `task-done`.
- **SC-005** — The skill's body is 3,000 to 4,500 characters. Its frontmatter keeps the model
  from loading it. It holds the anchor phrase of each rule. It names no terminal tool and no
  private name.
- **SC-006** — The full shipgate test suite passes. The HUD contract fixture is regenerated,
  and the HUD's tests pass.
- **SC-007** — The full `/security-review` of the change ends with no open finding.
- **SC-008** — The next real lead session resumes after a `/clear` from `/shipgate:lead`. It
  records a gate decision on its lead stream that names what it still had to read from its
  own notes.

## Constraints & assumptions

- The status brief is hook output on every user's machine. A session that is no lead pays
  nothing new, and the no-op path does not change (#138 Constraints;
  `.claude/shipgate.md` Security-sensitive areas).
- `report_to` stays a free string. The plugin names no terminal tool (#138 Constraints).
- The model writes no `source` marker on a gate decision: the forgery net refuses it at any
  gate (`shipgate/hooks/pre_tool_use.py:19-40`, `judge_event`). So no skill rule can make a
  lead's own row non-binding.
- Each `/clear` starts a new session id. Measured: 3 of 3 `clear` session ids wrote their
  first row right after their own `session-started`.
- The orchestrator skill is renamed to `flow` by #137, which lands before this build. The
  build takes `main` in first.
- The user decided forks 1 and 5 and that the build starts after the design with no new
  question (stream seq 6650 to 6652). The lead ruled forks 2, 3, 4, 6, 7, 8 and the plan,
  open to the user's veto (seq 6653 to 6658).

## Assumptions (executive)

- [data] [source: forks report, Fork 1 table; extended by the orchestrator] Which events does a lead stream refuse, and which rows block the lead mark? → a lead stream refuses every build event, `phase-entered` and `go-requested`; build evidence blocks the mark, and a `phase-entered` row does not — a lead stream has no phase or go of its own, and a stream that only entered workspace, route-and-map or explore built nothing, as the existing lead stream shows (2 such rows)
- [behaviour] [source: forks report, Fork 5; corrected by the forgery net, `pre_tool_use.py:19-40`] When a lead's row on a child (a close-out decision) is its newest row, which streams does its brief bind? → both: the child binds as today, and the lead stream binds beside it — the report's skill rule (`source: question`) is refused by the forgery net, and the child stays bound only until it completes, minutes later
- [behaviour] [source: forks report, Fork 1 link (iii); narrowed by the orchestrator] When do derived children count? → only when the lead stream is the only live lead stream, and only for streams no other lead stream's `brief-sent` names — with two live leads, `report_to` cannot tell their children apart
- [behaviour] [source: forks report, Fork 4; `shipgate-hud/hooks/publish.ts:190-206`] What does `position --json` give for `publish` and `go` on a lead stream? → the same values as on any stream; only the text drops the publish line — the HUD publish gate reads `publish` for a push from a branch with no stream, and the lead ruled that the HUD and the reply hook wait for v2
- [technical] [source: the lead's ruling, seq 6656] Where does the lead's rule set live? → `shipgate/skills/lead/SKILL.md`, `disable-model-invocation: true`, as `setup` and `retro` — ADR 0040 and ADR 0048 set the precedent
- [technical] [source: the lead's ruling, seq 6657] How is the change proven? → tests first, a golden test for the byte-identical brief, hook tests under the sandbox home with the nested layout, prose pins, the full `/security-review`, no eval — a user-only skill has no trigger to probe
- [technical] [source: `shipgate/tests/test_hud_contract.py:1-49`] What happens to the HUD contract fixture? → it is regenerated in the same change, because `status --json` and `position --json` gain keys; no HUD code changes — #124 set the precedent
- [technical] [source: the lead's ruling, seq 6658] Which version and ADR numbers? → shipgate 0.58.0; ADR 0053 to 0056 — 0048 to 0052 belong to other streams
