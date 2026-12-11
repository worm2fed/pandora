---
type: prd
title: "PRD: The session's context line, and its maximum in the journal"
created: 2026-12-08
updated: 2026-12-11
tags:
  - prd
  - shipgate-hud
  - shipgate
status: clarified
issue: "#85 (https://github.com/worm2fed/pandora/issues/85)"
worklog: "./hud-context.worklog.md"
related:
  - "../adr/0012-the-context-line-reads-the-mod-runtime.md"
  - "../adr/0013-the-usage-windows-join-the-pane-header.md"
  - "./hud-usage-windows.md"
  - "../../../shipgate/docs/adr/0051-a-session-records-its-maximum-context-at-its-end.md"
  - "../../../shipgate/docs/adr/0022-the-context-nudge-rides-the-posttooluse-bash-hook.md"
---

# PRD: The session's context line, and its maximum in the journal

> The HUD shows the session's context in use, the handoff cap and the context window in one
> line. shipgate records each session's maximum context in the journal, and `journal.py
> stats` prints the median maximum context of the flow sessions.

## Problem

A long session can run out of context with no warning. On 2026-12-06 a session reached 1% of
its context window left, and nothing on screen said so. shipgate has a `handoff` cap (default
`500k`): past it, the PostToolUse hook recommends a fresh session, but only after a design
commit or a not-ready review verdict (shipgate ADR 0022). Between those boundaries the user
sees no number. shipgate-hud draws the flow's position and no context number.

The tracking issue #37 asks for the median maximum context of a flow session in its
definition of done. Today nothing records a session's maximum context: the nudge measures
the context once at a boundary and stores nothing.

## Goals & non-goals

**Goals**
- The user sees, at all times in a journaled project, how much context the session uses,
  how far that is from the handoff cap, and the size of the window.
- The journal keeps each session's maximum context, so `journal.py stats` can print the
  median maximum context of the flow sessions.

**Non-goals**
- No change to the handoff nudge: when it fires, what it measures, what it prints.
- No compaction window: the line shows the model's window, not the auto-compaction
  threshold.
- No display of the recorded maximum in the HUD. The HUD shows the live number only.
- No observed share of verify runs (#79): another source, another decision (2026-12-22).
- No line in a project without a shipgate journal.

## Users & stories

- As a user in a long session, I want to see the context in use against the cap and the
  window, so that I start a fresh session before the context runs out.
- As the maintainer judging #37, I want the median maximum context of the flow sessions
  from `journal.py stats`, so that the handoff cap is set from data.

## Functional requirements

**The context line (shipgate-hud, and the cap from shipgate)**

- **FR-001** — In every session of a journaled project, bound to a stream or not, the HUD
  shows one status line under the prompt: `context 312k · cap 500k · window 1M`. The first
  number is the context the session's last main-thread response was answered over. The
  second is the handoff cap. The third is the context window of the session's model.
  (Amended 2026-12-11 by #141: the pane's header shows this line at all times; the line under
  the prompt shows only at or past the cap, FR-002. HUD ADR 0013; PRD `hud-usage-windows`
  FR-010.)
- **FR-002** — When the context reaches the cap (context ≥ cap), the line reads
  `context 612k · past cap 500k · window 1M`. (Amended 2026-12-11 by #141: this is the only
  form under the prompt, drawn by the engine with its warning mark, name and colour; HUD ADR
  0013.)
- **FR-003** — When the `handoff` setting is `off`, or the shipgate in use does not report
  the cap, the line has no cap part: `context 312k · window 1M`. (Amended 2026-12-11 by #141:
  in the pane's header only; with no cap there is never a line under the prompt. HUD ADR
  0013.)
- **FR-004** — Before the first response of the live window (a fresh session, or within one
  60 s clock period after a compaction), the context part is `context -`:
  `context - · cap 500k · window 1M`. (Amended 2026-12-10: the engine fires no measure for a
  compaction and passes `session.compact` past user mods; HUD ADR 0012, amendment.)
  (Amended 2026-12-11 by #141: in the pane's header only; `context -` is never past the cap,
  so it sets no line under the prompt. HUD ADR 0013.)
- **FR-005** — The line follows the session: it changes after each main-thread turn, so it is
  at most one main-thread API response old, or one 60 s clock period after a compaction. It
  never shows a figure of another session.
- **FR-006** — The pane's header repeats the line. Past the cap, the pane draws it in the
  warning colour. (Amended 2026-12-11 by #141: the header carries the line at all times, then
  the usage windows; it also takes the warning colour when a window is at 100% or more. HUD
  ADR 0013; PRD `hud-usage-windows` FR-001, FR-009.)
- **FR-007** — Numbers read as thousands with `k` under a million and as millions with `M`
  from a million, rounded: `312k`, `1M`, `1.2M`.
- **FR-008** — shipgate computes the cap. `journal.py status --json` reports the resolved
  `handoff` setting with its value in tokens, or none for `off`. The HUD parses no setting
  text.
- **FR-009** — Numbers only. For the line, the HUD reads no transcript and writes no file,
  no store entry and no journal row.
- **FR-010** — In a project with no shipgate sidecar, or one whose sidecar says
  `"db": null`, the HUD shows no line, keeps no figure and runs no process. A session with
  no surface (`claude -p`) shows nothing, as today.
- **FR-011** — When the engine cannot report the figures (an engine older than the API, or a
  call that fails), the HUD shows no line and no error. The band, the pane and the publish
  gate work as before.

**The record (shipgate)**

- **FR-012** — When a session of a journaled project ends, shipgate records the session's
  maximum context in tokens as one journal row.
- **FR-013** — The maximum is taken over every main-thread response in the session's
  transcript, the responses before a compaction included.
- **FR-014** — The row holds numbers and the session's identity only: the session id, the
  end reason, the maximum, the last context, and whether the whole transcript was read. It
  holds nothing of the transcript's text and no window.
- **FR-015** — In a project with no journal, the record reads no transcript, writes nothing
  and starts no process.
- **FR-016** — The record never blocks the session's end and never shows an error. Any
  failure records nothing.
- **FR-017** — `journal.py stats` prints, per stream and in total, the median maximum context
  of the flow sessions (the sessions that touched a work stream), the count of flow sessions
  with a recorded maximum, and the count without one.
- **FR-018** — A session with several end rows (it was resumed) counts once, with its largest
  maximum.

## Success criteria

- **SC-001** — In a live interactive session of a journaled project, the status line shows
  the three numbers after the first response. The context number equals the number the
  handoff nudge measures from the transcript for the same response. (Amended 2026-12-11 by
  #141: the pane's header shows the three numbers; the line under the prompt shows them only
  past the cap.)
- **SC-002** — Every form of FR-001 to FR-004 and FR-006 has a view test that draws it, and a
  live session shows the line under the cap and `-` after `/compact`. (Amended 2026-12-11 by
  #141: the view tests draw these forms in the pane's header, and `promptLineOf` for the line
  under the prompt; the live check reads the header.)
- **SC-003** — In a project with no journal, a test shows that the HUD sets no status line
  and runs no process, and that the shipgate hook reads no transcript and starts no process.
- **SC-004** — In a journaled project, the session end with a 30 MB transcript takes at most
  0.5 s longer than without the record, measured on this machine.
- **SC-005** — After two sessions end on a work stream, `journal.py stats --json` reports
  their median maximum context, and the measured and unmeasured counts add up to the
  stream's session count.
- **SC-006** — A test feeds a transcript whose text holds a marker string. No journal row
  holds that string.
- **SC-007** — The full security review passes with no blocker, and the release check
  passes, for each release.

## Constraints & assumptions

- The user chose the place: the HUD's own status line under the prompt, in every session of
  a journaled project, bound or not; the pane header repeats it, warning colour past the cap;
  the forms of FR-001 to FR-004. [source: the user, relayed by the lead, journal seq 6380]
- The user chose that a shipgate hook writes the maximum context into the journal, knowing it
  is a hook-contract change with a full security review. [source: the user, seq 6381]
- The build starts after the design with no new question; the merge of a hook change keeps
  its own question. [source: the user, seq 6382]
- The lead ruled, open to the user's veto: the data source is the mod runtime; the cap comes
  from `status --json` in tokens; the HUD's dependency floor stays `shipgate >=0.32.0`; the
  privacy and no-op rules of FR-009 and FR-010. [source: the lead, seq 6383]
- No hook payload carries the context or the window. [source: the probe, report 1, live on
  Claude Code 2.1.339]
- A mod reads the figures for free: `$.session.usage()` returns `context: {tokens, window,
  percent}`, and a `session.measure` hook receives them after each main-thread turn.
  `tokens` is input, cache-write and cache-read tokens of the last response, the formula of
  the nudge. [source: the engine's type declarations, index.d.ts:2818, :4378, :10874; the
  probe's mod log]
- The user chose the hook: SessionEnd, one scan and one row at the end. No `timeout` key, so
  the 1.5 s default budget stays. The scan reads the transcript from the end backwards and
  stops at a 0.8 s deadline; the row marks a cut scan. `journal.py stats` counts the flow
  sessions with no row. A running maximum in the Stop hook is a follow-up only if more than
  1 flow session in 10 has no row. [source: the user, relayed by the lead, seq 6423]
- The cap is reached when the context is equal to or more than the cap, as for the nudge.
  [source: `shipgate/scripts/_journal/handoff.py:427`]
- The example line writes the window as `1M`. [source: issue #85]
- A compaction keeps the earlier records in the transcript and appends a `compact_boundary`
  record. [source: the probe, a `/compact` run]
- SessionEnd hooks share a 1.5 s budget at exit, `/clear` and interactive `/resume`; a
  longer per-hook `timeout` raises it, up to 60 s. Claude Code waits for the hook. SIGTERM
  fires SessionEnd; SIGKILL and a crash cannot. [source: code.claude.com/docs/en/hooks; the
  probe's SessionEnd runs]
- `status --json` resolves its settings from the project root only; the nudge resolves from
  the session's directory. In an umbrella whose nested repo sets its own `handoff`, the line
  can show the root's cap. [source: `shipgate/scripts/_journal/settings.py:170`]

## Assumptions (executive)

- [data] [source: the lead's part-2 brief: "numbers only, tokens and nothing of the transcript's text; the window is unknown to a hook"; the user's answer, seq 6423: "the row marks a cut scan"] Which keys does the end row carry? → `session`, `reason`, `context_max`, `context_last`, `complete`: ids, one word from Claude Code's closed set, integers and one boolean; no model, no window — the fewest keys that give #37's median and show a cut scan
- [behaviour] [source: the user's answer, seq 6380: "in every session of a journaled project, bound or not"] Does the line show when the HUD cannot read the journal, cannot find journal.py, or finds an outdated shipgate? → yes, in every view but `Off`, with no cap part when no status read gave one — the project declares a journal, and the context number does not depend on the journal
- [data] [source: `shipgate/hooks/session_start.py:245`] Which stream holds the end row? → the meta stream `shipgate`, as `session-started` does; `stats` joins sessions to work streams at read time — so the hook needs no binding rule
- [domain] [source: `shipgate/scripts/_journal/stats.py:36`] What is a flow session? → a session that `stats` counts for at least one work stream (`_counted_sessions`) — the same set the `sessions` count already uses
- [technical] [no source found in the test suite] Where do the tests live? → the HUD's decoder and view tests beside the existing ones; the hook tests in `shipgate/tests/test_hooks.py` style under the sandbox HOME; the stats tests beside `test_journal` stats tests — one place each to look

## Open questions

None. The last one (which hook records the maximum) the user answered: see the SessionEnd
line under Constraints & assumptions.
