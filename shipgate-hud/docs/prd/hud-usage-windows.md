---
type: prd
title: "PRD: The usage windows in the HUD, and a quiet line under the prompt"
created: 2026-12-11
updated: 2026-12-11
tags:
  - prd
  - shipgate-hud
status: clarified
issue: "#141 (https://github.com/worm2fed/pandora/issues/141)"
worklog: "./hud-usage-windows.worklog.md"
related:
  - "../adr/0013-the-usage-windows-join-the-pane-header.md"
  - "../adr/0012-the-context-line-reads-the-mod-runtime.md"
  - "./hud-context.md"
---

# PRD: The usage windows in the HUD, and a quiet line under the prompt

> The pane's header shows, after the context part, each usage window of the account: the
> share used and when it resets. The line under the prompt shows only at or past the
> context cap. The band above the prompt drops its veto count.

## Problem

A usage limit stopped a multi-session flow for two days in December 2026. Every session of
an account uses the same windows, and nothing in the HUD showed them filling.

shipgate-hud 0.13.0 (#85) pins the context line under the prompt with `$.ui.status` in every
session of a journaled project. The engine draws that line with a warning mark, the plugin's
name and a yellow colour, also far under the cap. A mod cannot change that drawing: the call
takes the text only. So the line reads as an alarm when nothing is wrong.

The band above the prompt ends with `N to veto`. In a long stream the count wrapped onto a
second row of its own, and the user does not need it there.

## Goals & non-goals

**Goals**
- The user sees each usage window's share and reset time in the HUD's pane.
- The line under the prompt is an alarm only: it shows when the context is at or past the
  handoff cap.
- The band takes no row for the veto count.

**Non-goals**
- No forecast and no pace: nothing says when a window will fill.
- No usage part under the prompt, and no line there for a full window.
- No `StatusLine` render site and no newer engine declarations (#144 item 1 stays out).
- No change to shipgate: no hook, no script, no journal row.
- No change to the veto list, the Veto button, the veto command or its prompt.

## Functional requirements

**The usage windows (the pane's header)**

- **FR-001** — The pane's header shows the usage parts after the context part:
  `context 312k · cap 500k · window 1M · 5h 62% (resets 01:10) · 7d 15%`.
  The header wraps; nothing is cut or dropped for its width.
- **FR-002** — One window's part is `<label> <share>%`. The `5h` and `spend` parts add
  ` (resets <time>)` when the window has a reset time; the `7d` part never shows one:
  `7d 15%`. The labels are `5h` (`five_hour`), `7d` (`seven_day`) and `spend`
  (`spend_limit`). The order is always `5h`, `7d`, `spend`.
- **FR-003** — The share is a whole number, rounded down: `99.6` shows `99%`, so `100%`
  shows only for a full window. A share past 100 keeps its number: `spend 104%`.
- **FR-004** — A window with no reset time, or one that does not parse, has no reset part:
  `5h 62%`.
- **FR-005** — A window of an unknown kind is left out. A window whose share is not a finite
  number 0 or more is left out. Of two windows of one kind, the first that reads is kept.
- **FR-006** — With no window (an empty list: off a subscription, or until the engine has a
  reading), the header has no usage part, never `0%`. With windows and no context figures,
  the header shows the usage parts alone.
- **FR-007** — The reset time is in the local time of the HUD's process. The `5h` reset is
  always `resets 01:10`, also past midnight. The `spend` reset is `resets 01:10` on the same
  day, `resets Thu 01:10` 1 to 6 days ahead, `resets Dec 18 01:10` 7 or more days ahead.
  Weekday and month names come from a fixed English table.
- **FR-008** — A window whose reset time has passed reads `5h -`, until a new reading comes.
- **FR-009** — The header is in the normal colour. It takes the warning colour when the
  context is at or past the cap, or when a window's share is 100 or more.

**The line under the prompt**

- **FR-010** — The line under the prompt shows only when the context is at or past the cap,
  with the 0.13.0 text and no usage part: `context 612k · past cap 500k · window 1M`. Under
  the cap, with no cap, or before the first response, there is no line. A full window sets
  no line.

**Sources, updates and the no-op path**

- **FR-011** — The windows come from the reads the context uses: `$.session.usage()` at
  detection and on the 60 s clock, and the `session.measure` event. A reset that passes and a
  new day show within one clock period.
- **FR-012** — Numbers only, kept in memory: no file, no store entry, no journal row. In a
  project with no sidecar, or with `"db": null`, the HUD keeps no window, sets no line and
  runs no process.
- **FR-013** — A rejected usage read gives no figures and no error. An unknown key in the
  answer, and a window entry that is not an object, change nothing else.

**The band**

- **FR-014** — The band above the prompt has no veto count. The pane keeps its count: the
  Flow tab's header (`N gate decisions, newest first · N open to veto`) and its Veto buttons.

## Success criteria

- **SC-001** — A view test draws every form of FR-001 to FR-009, with fixed local dates.
- **SC-002** — A register test shows: no line set under the cap (one clear at the first sync
  of a module load, then none); the line set once at the cap and cleared once under it; the usage parts in the pane header after a usage read
  and after a measure event; `Off` keeps nothing and calls nothing; a rejected read gives no
  header usage and no error.
- **SC-003** — A band test shows the summary with no veto count, and the Flow tab keeps it.
- **SC-004** — In a live session the pane header shows the usage parts that the engine
  reports, or none off a subscription; the cost and the kinds are in the worklog.
- **SC-005** — The full security review passes with no blocker, and the release check passes.

## Constraints & assumptions

- The user chose the place (2026-12-11, relayed by the lead): no line under the prompt under
  the cap; the engine's line past the cap; the figures in the side pane at all times; the
  usage windows in the pane header only. [source: the user, journal seq 6813]
- The user chose the header's colour: warning at or past the cap, and at a full window.
  [source: the user, seq 6814]
- The user asked to remove the band's veto count. [source: the user, seq 6815]
- The user clarified: the veto count goes only from the band; the `7d` part shows the share
  only; the `5h` part keeps its reset. [source: the user, seq 6821]
- The lead ruled forks 1 to 5 as recommended, with no fit rule and no usage part under the
  prompt. [source: the lead, seq 6816]
- `rateLimits` is a list of `{ kind, percentUsed, resetsAt? }`; `kind` is `five_hour`,
  `seven_day` or `spend_limit`; `percentUsed` is 0 to 100 with at most one decimal, past 100
  only on an exceeded spend limit; `resetsAt` is ISO 8601. The list is empty off a
  subscription and before the first reading. [source: the engine's type declarations,
  `SessionRateLimit`, `SessionUsage.rateLimits`, `SessionMeasureInput.rateLimits`]
- `$.ui.status(text)` takes the text only; the engine keeps the plugin's name on it.
  [source: the declarations, `status`; the mod docs]
- The windows are this session's readings, from its own last API response. Other sessions
  of the account move them too, so an idle session can show a share that is behind.
  [source: the declarations: "the rate-limit windows the last API response reported"]

## Assumptions (executive)

- [technical] [source: HUD ADR 0012, decision 5] How does the pane learn a new local day or
  a passed reset with no new figure? → the line sync computes the header with the clock's
  time and keeps it in a `header` atom, written only when its text or colour changes; the
  60 s clock runs the sync — so the pane redraws only on a visible change
- [data] [source: the declarations, `percentUsed`] Is a share of exactly 100 full? → yes,
  100 or more is full (FR-009) — the engine reports 100 at the limit

## Open questions

None.
