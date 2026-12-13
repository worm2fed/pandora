---
type: adr
title: "0013. The usage windows join the pane header, and the line under the prompt is an alarm"
created: 2026-12-11
updated: 2026-12-13
tags:
  - adr
  - shipgate-hud
status: accepted
date: 2026-12-11
issue: "#141 (https://github.com/worm2fed/pandora/issues/141)"
related:
  - "../prd/hud-usage-windows.md"
  - "../prd/hud-usage-windows.worklog.md"
  - "0012-the-context-line-reads-the-mod-runtime.md"
---

# 0013. The usage windows join the pane header, and the line under the prompt is an alarm

> The pane's header shows each usage window after the context part:
> `context 312k · cap 500k · 5h 62% (resets 01:10) · 7d 15%` (until 2026-12-13 the context
> part also showed the model's context window, `window 1M`; HUD ADR 0012, amendment of
> 2026-12-13, took it out). The line under
> the prompt shows only at or past the context cap. The user chose the place and the colour;
> the lead ruled the forms (2026-12-11, journal seq 6813 to 6816 and 6821).

## Context

HUD ADR 0012 put the context line under the prompt with `$.ui.status`, in every session of a
journaled project. The engine draws that line with a warning mark, the plugin's name and a
yellow colour. The call takes the text only, and the mod docs say the name stays on it, so a
mod cannot make it quiet. Under the cap the line read as an alarm.

#141 adds the account's usage windows. `$.session.usage()` and the `session.measure` event
carry `rateLimits`: one entry per window, with `kind`, `percentUsed` and an optional
`resetsAt`. The HUD already reads both for the context (ADR 0012).

The engine of 2.1.345 has a `StatusLine` render site, where a mod draws its own row in its
own colour. The user saw that option and chose the design below; the HUD keeps the engine
declarations it has.

## Decision

1. **The pane's header carries the figures at all times**: the context part of ADR 0012,
   then one part per usage window. The header wraps; nothing is fitted to a width.
2. **The line under the prompt is an alarm.** The HUD sets it with `$.ui.status` only when
   the context is at or past the cap, with the 0.13.0 text and no usage part. Under the
   cap, with no cap, or before the first response it clears the line. A full window sets
   no line.
3. **The header's colour**: normal, and the warning colour at or past the context cap or
   when a window's share is 100 or more.
4. **The forms** (pure, in `views.tsx`): `<label> <share>%`; `5h`, `7d`, `spend` in that
   order (`USAGE_ORDER`, checked by the compiler to hold every kind); the share rounded down;
   an unknown kind or a bad share left out, the first entry of a kind that reads kept; no
   window, no part. `5h` and `spend` add ` (resets <time>)`; `7d` shows the
   share only (the user's clarification, seq 6821). The reset time is local: the `5h` reset
   is always `01:10`; the `spend` reset is `01:10` today, `Thu 01:10` 1 to 6 days ahead,
   `Dec 18 01:10` from 7 days. A passed reset reads `5h -`.
5. **The decoder reads tolerantly** (`usageWindowsOf`, `journal.ts`), as `contextFiguresOf`
   does: an absent or non-list `rateLimits` is no window; unknown keys are ignored.
6. **The windows live in memory** in a `usage` atom beside `context`, keyed by kind, so a
   kind holds one reading. The line sync computes the header with the clock's time and keeps
   it in a `header` atom, written only when its text or colour changes, so the pane redraws
   on a visible change only; a failed clock read keeps the last header. The 60 s clock runs
   the sync, so a passed reset or a new day shows within one period. The first sync of a
   module load outside `Off` sets or clears the line under the prompt, so a line that an
   earlier load or version pinned does not stay (review round 1).
7. **The no-op path and failure** stay as ADR 0012 decisions 6 and 7: in `Off` no window is
   kept, no line is set and no process runs; a rejected read gives no figures and no error.

## Alternatives considered

- **A quiet row on the `StatusLine` render site**, dim under the cap and in the warning
  colour past it, with the usage parts. It keeps the numbers under the prompt at all times,
  but it needs newer engine declarations, and an older engine shows no line. The user chose
  the design above.
- **The usage parts under the prompt too**, fitted to 80 cells. With the line an alarm only,
  a window there would raise the alarm for a figure the user did not ask to be warned about
  under the prompt.
- **A line under the prompt at a full window.** The user's words: "only when cap exceeded".
- **A warning from 90%.** A level near the limit starts to act as a pace hint, which the
  scope rules out.

## Consequences

- **Positive:** under the cap nothing under the prompt looks like an alarm; the pane shows
  the context and the windows together.
- **Negative:** with the pane closed, the user does not see the windows. The pane opens at
  session start in a wide terminal, and with `/hud`.
- **Negative:** the windows are this session's readings, from its own last API response.
  Another session of the account moves them too, so an idle session can show a share that is
  behind until its next response.
- **Negative:** with `handoff` set to `off`, or a shipgate older than 0.56.0, there is never a
  line under the prompt.
- **Follow-up, not filed:** an upstream ask for a tone on `$.ui.status`.
