---
type: adr
title: "0012. The context line reads the mod runtime and draws the HUD's status line"
created: 2026-12-08
updated: 2026-12-13
tags:
  - adr
  - shipgate-hud
status: accepted
date: 2026-12-08
issue: "#85 (https://github.com/worm2fed/pandora/issues/85)"
related:
  - "../prd/hud-context.md"
  - "../prd/hud-context.worklog.md"
  - "../prd/hud-context-line-no-window.worklog.md"
  - "0001-sibling-plugin-fed-by-the-journal-cli.md"
  - "0013-the-usage-windows-join-the-pane-header.md"
  - "../../../shipgate/docs/adr/0022-the-context-nudge-rides-the-posttooluse-bash-hook.md"
  - "../../../shipgate/docs/adr/0051-a-session-records-its-maximum-context-at-its-end.md"
---

# 0012. The context line reads the mod runtime and draws the HUD's status line

> The HUD reads the session's context and window from the engine (`$.session.usage()` and
> a `session.measure` hook), reads the handoff cap from `journal.py status --json`, and pins
> one status line under the prompt in every session of a journaled project:
> `context 312k · cap 500k · window 1M`. The user chose the place and the forms; the lead
> chose the source, open to the user's veto (2026-12-08, journal seq 6380 and 6383). (Until
> 2026-12-13 the line showed the model's context window, `window 1M`; the amendment of
> 2026-12-13 below took it out: `context 312k · cap 500k`.)

## Context

On 2026-12-06 a long session reached 1% of its context window left with no warning (#85).
shipgate's handoff nudge measures the context only at two phase boundaries (shipgate ADR
0022). The HUD showed no context number.

A probe on 2026-12-08 (Claude Code 2.1.339, a nested `claude -p` on Haiku with scratch hooks
and a scratch mod, 0.002 USD) set the facts:

- **No hook payload carries the number.** SessionStart, UserPromptSubmit, PostToolUse,
  PostToolUseFailure and Stop carry no token count, no percentage and no window. The
  engine's type declarations agree for every hook input type.
- **The mod runtime carries it, free.** `$.session.usage()` returns the status line's
  figures: `context: {tokens, window, percent}`. The plain call costs nothing (read in 0 to
  4 ms in the probe). `tokens` is the input, cache-write and cache-read tokens of the last
  main-thread response: the formula of shipgate's nudge. It is absent until the first
  response of the live window (a fresh session, or one just compacted).
- **The engine pushes it.** A `session.measure` hook fires after each main-thread turn when a
  figure moved, with the same `context` and a `changed` list.
- **A mod can pin one status line** under the prompt with `$.ui.status(text)`. The HUD did
  not use it.
- **A hook-side store** (the PostToolUse measure saved per session) costs about 0.3 ms per
  Bash call, but it cannot know the window: the transcript holds the model id, not the
  window. It changes only on Bash calls.

The cap is the `handoff` setting (default `500k`, or `off`). journal.py resolves it through
the config layers (shipgate ADR 0028) and parses `500k`, `1m` and integers. `status --json`,
which the HUD already runs on every refresh, carried no `handoff` key.

## Decision

1. **The figures come from the engine.** At each detection the HUD reads `$.session.usage()`
   once. A `session.measure` hook updates the figures after each main-thread turn. The HUD's
   60 s clock reads `$.session.usage()` again, so a compaction shows within 60 s (amended
   2026-12-10, below). The HUD keeps `{tokens, window}` in a `$.state` atom, in memory only,
   so a redraw needs no call.
2. **The cap comes from shipgate.** `status --json` gains `settings.handoff`: the usual
   settings entry (`value`, `source`, `path`, and `problem` for a bad value) plus `tokens`,
   the cap in tokens, or `null` for `off`, computed as the nudge computes it (a bad value
   gives the default). The HUD decodes `settings.handoff.tokens` strictly: an integer above
   0 is the cap, `null` is `off`, an absent `settings.handoff` is an older shipgate (no cap
   part), and any other value is a shape error at `$.settings.handoff.tokens`. The HUD parses
   no setting text. The dependency floor stays `shipgate >=0.32.0`.
3. **The place is the HUD's status line** (`$.ui.status`), in every view but `Off`: bound
   or unbound, and also when journal.py is missing, outdated or failing (then with no cap
   part unless a status read gave one). The pane's header repeats the line, in the warning
   colour past the cap. The band does not change. (Amended 2026-12-11 by #141, below.)
4. **The forms** (pure, in `views.tsx`):
   - under the cap: `context 312k · cap 500k · window 1M`;
   - at or past the cap (context ≥ cap, as the nudge): `context 612k · past cap 500k · window 1M`;
   - `off` or an older shipgate: `context 312k · window 1M`;
   - no response yet in the live window: `context - · cap 500k · window 1M`;
   - numbers: thousands as `k` under a million, millions as `M` from a million, rounded
     first (`999,600` is `1M`, `1,200,000` is `1.2M`).
   (Amended 2026-12-11 by #141, below: each form shows in the pane's header; only the
   past-cap form shows under the prompt. Amended 2026-12-13, below: no form has the window
   part.)
5. **The HUD sets the line only when its text changes**, and clears it (`$.ui.status(undefined)`)
   when the view becomes `Off`. (Amended 2026-12-11 by #141, below: it also clears the line
   when the context goes back under the cap.)
6. **Privacy and the no-op path.** Numbers only. The HUD reads no transcript, and writes no
   file, store entry or journal row for the line. In a project with no sidecar, or with
   `"db": null`, the view is `Off`: no line, no figure kept, no process. The
   `session.measure` hook then reads the view and passes the event on.
7. **Failure is quiet.** A rejected `$.session.usage()`, or an engine without the API,
   gives no figures and so no line. The band, the pane and the publish gate do not change.

## Alternatives considered

- **A hook payload.** Not possible: no payload carries the number (the probe).
- **The hook saves its measure per session, and the HUD reads the file.** About 0.3 ms per
  Bash call, but no window, a number that changes only on Bash calls, a number lost when a
  tool result over 4 MB follows the last usage, and a hook-contract change with a new file
  per session to prune. It adds nothing the engine does not give the HUD for free.
- **A segment at the end of the band.** Coloured past the cap, but the band is empty with no
  bound stream, and the session of 2026-12-06 may have had none. The user chose the status
  line.
- **The HUD runs `journal.py config handoff --json` and parses `500k` itself.** One more
  process per binding, and a copy of journal.py's parser in the HUD, pinned by a contract
  fixture. `status --json` already runs on every refresh, so one more key costs nothing.

## Consequences

- **Positive:** the number is the engine's own, never older than one main-thread response,
  with the right window for the model. No new process, no file, no shipgate hook change for
  the display.
- **Negative:** the line exists only where the HUD is installed and loaded. shipgate's
  hooks never see it; the journal's record of the maximum comes from shipgate's own hook
  (shipgate ADR 0051).
- **Negative:** `status --json` resolves settings from the project root only. In an
  umbrella whose nested repo sets its own `handoff`, the line shows the root's cap, while
  the nudge, which resolves from the session's directory, uses the nested one.
- **Negative:** the window is the model's window, not the auto-compaction threshold, which
  can be smaller. Only `$.session.usage({ breakdown })` gives that, as an estimate.
- **Unknown until a live session:** whether an engine without `session.measure` refuses the
  module at load. The build checks it on the current engine and states the tested engine
  version in the README.
- **#79** (the observed share of verify runs) shares no part of this design: it reads
  journal rows and is decided at the 2026-12-22 gate review.

## Amendment (2026-12-10): the compaction

A live check on Claude Code 2.1.340 found that the engine fires no `session.measure` for a
compaction. After `/compact` the line kept the figure from before it until the next
response, where FR-004 asks for `context -`. Neither event hook can help there: the engine's
built-in security plugin passes `classic.SessionStart` and `session.compact` past every
user mod, so a mod's hook on them never runs. The user chose the HUD's existing 60 s clock
(2026-12-10, relayed by the lead):

- Each clock period reads `$.session.usage()` once, with the read that detection uses. After
  a compaction the engine reports no `tokens` until the next response, so the line shows
  `context -` within 60 s.
- In a normal session the figures do not change, so nothing is set.
- A failed read gives no line and no error. In `Off` the clock reads only the view.
- No new hooked event ships: a `session.compact` hook was built, then removed, because no
  live session could show it working.

## Amendment (2026-12-11): the line under the prompt is an alarm (#141)

The engine draws a `$.ui.status` line with a warning mark, the plugin's name and a yellow
colour, and a mod cannot change that drawing: the call takes the text only. Under the cap the
line read as an alarm. The user chose (2026-12-11, relayed by the lead; HUD ADR 0013):

- Decision 3: the pane's header carries the line at all times, and after it the usage
  windows of #141. The line under the prompt shows only at or past the cap. Under the cap,
  with no cap, or before the first response there is no line under the prompt. The header
  takes the warning colour at or past the cap, and also when a usage window is at 100% or
  more.
- Decision 4: the forms stay; all show in the pane's header, and only the past-cap form
  (`context 612k · past cap 500k · window 1M`) shows under the prompt, with no usage part.
- Decision 5: the HUD sets the line under the prompt only when its text changes, and clears
  it once when the context goes back under the cap, after a compaction, after a failed read,
  and when the view becomes `Off`. The first sync of a module load outside `Off` sets or
  clears it, so a line that 0.13.0 pinned under the cap goes after an update. The pane's
  header is kept in a `header` atom, written only when it changes.

Decisions 1, 2, 6 and 7 stand. HUD ADR 0013 records the usage windows and the options the
user saw.

## Amendment (2026-12-13): the line drops the model's context window

The context line showed the context window of the session's model as its last part
(`window 1M`). The user found that part noise, and it made the pane header wrap: with the
usage windows of HUD ADR 0013 after it, the rest of the header went to a second row. The
user asked to drop it and keep the rest (2026-12-13, relayed by the lead).

- Decision 4: no form has a window part. Under the cap: `context 312k · cap 500k`. At or
  past the cap: `context 612k · past cap 500k`. With `off` or an older shipgate: `context
  312k`. Before the first response: `context - · cap 500k`. The line under the prompt is the
  past-cap form. The number labels do not change.
- Decision 1: the HUD still reads `context.window`, as a guard only. A context reading with no
  window that is a finite number above 0 gives no figures, and so no line, as before. The
  `$.state` atom keeps `{tokens, window}`, so its shape tag does not change.
- The usage windows (`5h`, `7d`, `spend`), the cap, the warning colour rules and the sources
  of the figures do not change.
- The Consequences above say the figures come "with the right window for the model". That
  stays true of the reading; the line no longer shows the window.

Decisions 2, 3, 5, 6 and 7 stand.
