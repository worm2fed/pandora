---
type: prd
title: "PRD: A context line for a lead session"
created: 2026-12-26
updated: 2026-12-26
tags:
  - prd
  - shipgate
  - hooks
  - journal
status: clarified
issue: "#167 (https://github.com/worm2fed/pandora/issues/167)"
worklog: "./lead-context-line.worklog.md"
related:
  - "../adr/0022-the-context-nudge-rides-the-posttooluse-bash-hook.md"
  - "../adr/0056-a-lead-resumes-through-a-skill-that-only-the-user-starts.md"
  - "../adr/0054-a-lead-records-its-briefs-and-next-steps-as-events.md"
  - "../adr/0051-a-session-records-its-maximum-context-at-its-end.md"
  - "./phase-handoff.md"
  - "./lead-stream.md"
---

# PRD: A context line for a lead session

> When a lead's context is past the `handoff` threshold, its next `next-step` append brings one
> advice line. The line suggests a fresh lead session. It comes once per session start, and again
> for each 100k tokens more. It never blocks. A session that is no lead sees and pays nothing new.

## Problem

The `lead` skill says that a lead suggests a fresh lead session only when the session is long: its
context is past the `handoff` threshold, or it was compacted (ADR 0056, amendment B). A lead cannot
read its own context size:

- The context nudge (ADR 0022) speaks only after an append of `design-committed` or of a
  `not-ready` verdict. A lead stream refuses both.
- shipgate-hud shows the context to the user, not to the model.

So the rule works only after a compaction or on the user's word. A lead can use up its context with
no warning.

Evidence from this repository's journal, as counts only (2026-12-26):

- 12 sessions wrote on a lead stream. 6 of them have an end record. 2 of those 6 ended past 500k
  tokens, at 607k and 946k. Neither appended a phase boundary event, so neither could get a line.
- Leads appended 141 `next-step` rows. The 4 lead sessions with an end record and 16 or more of
  them wrote one row per 15k to 17k tokens of context.

## Goals & non-goals

**Goals**

- A lead learns from a measured number that its context is past the threshold, at a moment when it
  reports anyway.
- The user can start a fresh lead session before the context runs out.
- The line stays rare enough that nobody learns to skip it.

**Non-goals**

- No change to the context nudge of a work stream: when it fires, what it measures, what it prints.
- No block, no question and no new hook event.
- No own threshold for a lead, and no new setting.
- No change in shipgate-hud or astrolabe.
- No line for a session that appends no `next-step`.

## Users & stories

- As a lead session, I want to know that my context is past the threshold, so that I can follow my
  own rule.
- As a user, I want one timely suggestion of a fresh lead session, so that I choose the moment.
- As a user with no lead session, I want no new output and no slower call.

## Functional requirements

**The line**

- **FR-001** — After a Bash call whose output shows a lead's own append of `next-step`, the lead
  gets the line when its context is equal to or more than the `handoff` threshold. The text form and
  the `--json` form of the append both count, alone or in a batch.
- **FR-002** — "Own" means four things. The row is the newest `next-step` of its stream. The stream
  is a lead stream. The row names the session of the hook call. The call is not a subagent's call.
- **FR-003** — The measure, the setting and the switch are those of the context nudge. The measure
  is the last main-thread usage record of the transcript. The setting is `handoff`. With `off` there
  is no line and no row.
- **FR-004** — The line comes once per session start: a start, a resume and a compaction each open
  it again. After a line, it comes again when the context is 100k tokens or more above the number
  of the last line. A context 100k tokens or more below that number counts as a new start. No other
  `next-step` brings it.
- **FR-005** — The line names the measured context and the threshold. It asks the lead to finish the
  step, and at the next idle point to bring each open stream's `next-step` up to date and to suggest
  a fresh lead session to the user. It names `/clear` and `/shipgate:lead`.
- **FR-006** — The user and the model get the same line. It is advice: it never blocks a call.

**The record**

- **FR-007** — Each line leaves one row in the journal, of the new type `handoff-advised`. The row
  holds the session, the stream, the tokens and the threshold. It holds no text of the transcript
  and no path.
- **FR-008** — The row changes nothing else. It binds no session, revives no finished stream and
  ends no go. An older shipgate that reads a journal with this row works as before.
- **FR-009** — When the row cannot be written, the line still comes. The next `next-step` can then
  bring it again. The wait for a locked journal is about 1 second.

**What stays**

- **FR-010** — A session that is no lead gets no output and writes no row. Its ordinary Bash call
  opens no new file and starts no process.
- **FR-011** — An unreadable transcript, a journal that cannot be opened, a project with
  `"db": null` and a project with no journal give no line, no error and no new file.

**The texts**

- **FR-012** — The `lead` skill says that a shipgate line tells the lead when its context is past
  the threshold. It also says "the open lead stream" where it says "the live lead stream", because
  `streams --open` lists dormant streams too.
- **FR-013** — The two texts of the command hook that ask for the gate question name the gate word
  as its first option. No decision of the hook changes.
- **FR-014** — The README, ADR 0022, ADR 0056 and the changelog describe the line, the row and the
  switch.

## Success criteria

- **SC-001** — Through the real hook, a lead session gets no line at 499,999 tokens and one line at
  500,000.
- **SC-002** — One session that reports at 612k, 640k, 711k and 712k gets a line at 612k and at
  712k only. After a resume or a compaction it gets the next one at the first report past the
  threshold.
- **SC-003** — For a session that is no lead, two A/B runs of the hook against 0.63.1 show a paired
  median difference within 1 ms in either direction, with the same files opened and no process.
- **SC-004** — Every reader of the journal prints the same with the row and without it. The
  exceptions are the readers that list or count raw rows: `log`, `export`, plain `streams` and
  `doctor`.
- **SC-005** — With a locked journal, the call ends in under 2 seconds with exit 0 and the line. The
  next report writes the row.
- **SC-006** — The command hook gives the same decision, old against new, for every command of its
  test corpus.
- **SC-007** — The body of the `lead` skill has at most 4,500 characters.
- **SC-008** — After the release, at least half of the lead sessions that got a line end within 100k
  tokens of their first line. It is read once 5 such sessions have ended. The worklog holds the
  query.

## Constraints & assumptions

- The user chose the trigger, the repeat rule and the row on 2026-12-26 (stream
  `feat/167-lead-context-line`, seq 8771 to 8773). The lead ruled the text, the skill sentence, the
  ride-alongs, the record and the release (seq 8774 to 8778).
- **The honest limit.** A session that is no lead, but whose output shows a lead's append line,
  pays the lead's cost and gets no line and no row. A child that reads a log is an example. The
  measured cost is about 80 ms for that one call. The words `design-committed` have the same limit
  today. The call opens the journal as every journal command does: a journal in DELETE mode turns
  to WAL.
- **A session with no `session-started` row.** An older session, or a SessionStart hook that did not
  run, has no such row. The line then comes once, and again for each 100k tokens more.
- **After a `/clear`** the session has a new id, so nothing was said yet. Its context is small, so
  the line stays silent until the threshold.
- **After a compaction** the context is usually far below the threshold. The line stays silent until
  the context passes the threshold again. The `lead` skill's own rule covers the time between: a
  compacted session is long.
- **Right after a compaction** the transcript can still end with the old number until the next
  response (ADR 0022, amendment of #85). The line can then come once with that number. The fall
  rule of FR-004 opens it again. The line stays silent only within 100k tokens of the old number:
  after a line at 612k, 505k brings it and 513k to 711k do not.
- **A small window.** A session with a 200k window never reaches the default threshold of 500k. A
  user of such a window sets `handoff` lower. The nudge has the same limit.
- **An output the hook does not read.** An append brings no line when a helper hides its output or
  prints compact JSON, or when other text stands beside the `--json` output in the same call.
- **An own actor label.** An append with `--actor orchestrator@<label>` names the label, not the
  session, so it brings no line. The `lead` skill's command has no `--actor`.
- **A journal that nobody can read.** With an exclusive lock on the whole file, the nudge waits about
  1 second and brings no line. When the call also claims an artifact, that claim waits up to 5
  seconds of its own, as before.
- **A slow config file.** #182 removed this limit for a `shipgate.md` of normal size: the parse
  takes time in proportion to the file. A file or a `Fix pattern` of some hundred KB can still take
  seconds. A lead then waits for it on each `next-step`, up to the hook's limit of 10 seconds. The
  session start waits too, up to its limit of 15 seconds. A session that is no lead does not pay it.
- No eval has shown how the two session models act on the line. The brief allows no paid eval.
  SC-008 measures it in use.

## Assumptions (executive)

- [behaviour] [source: issue #167] Does a subagent's `next-step` append bring the line? → no — the hook's context would go to the subagent, and the line is for the lead session
- [behaviour] [source: ADR 0022, Decision, "Never blocks"] What does a journal that cannot be opened bring? → nothing — the hook cannot check that the session is a lead
- [behaviour] [source: ADR 0022, Decision, "What it prints"] Is the second line's text the same as the first? → yes, with the new number — one text for the models to learn
- [technical] [no source found in the journal code] How long does the write wait for a lock? → 1 second, not the journal's 5 — the hook has 10 seconds for all its work
- [technical] [no source found in the journal code] Can two parallel calls bring the line twice? → rarely, and that is accepted — a lock across both would cost more than one extra line
