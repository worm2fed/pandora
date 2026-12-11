---
type: worklog
title: "Worklog: The usage windows in the HUD, and a quiet line under the prompt"
created: 2026-12-11
updated: 2026-12-11
tags:
  - worklog
  - shipgate-hud
status: review
prd: "./hud-usage-windows.md"
issue: "#141 (https://github.com/worm2fed/pandora/issues/141)"
related:
  - "../adr/0013-the-usage-windows-join-the-pane-header.md"
  - "../adr/0012-the-context-line-reads-the-mod-runtime.md"
  - "./hud-context.md"
---

# Worklog: The usage windows in the HUD, and a quiet line under the prompt

> Design + build plan companion to `./hud-usage-windows.md` (#141).

---

# Design

## Approach

The forks were decided before design: the user chose the place and the colour, the lead
ruled the forms (journal seq 6813 to 6816 and 6821; HUD ADR 0013). The change extends the context line
of #85 (HUD ADR 0012) in the same three files, with one more decoder, one pure form per
window, and two more in-memory atoms. One design, no fan: the precedent fixes the shape.

## Architecture

- `hooks/journal.ts`: `usageWindowsOf(raw)` beside `contextFiguresOf`, tolerant, keyed by
  kind (`ENGINE_KIND`, checked to name every kind).
- `hooks/views.tsx`: `usagePartOf`, `resetWithDay`, `paneHeaderOf` (pure), `USAGE_VIEW` and
  `USAGE_ORDER` (checked to hold every kind); `promptLineOf` (the alarm text, or none);
  `paneOf` draws `state.header`; `positionSegments` drops the veto count.
- `hooks/position.ts`: `hoursMinutes`, shared by `clock` and the reset times.
- `hooks/register.tsx`: the `usage` and `header` atoms; `noteReading` takes one reading
  (figures and windows); `syncLine` builds the context line once, sets the line only past
  the cap, and writes the header with the clock's time.
- `types/index.d.ts`: `UsageKind`, `UsageReading`, `UsageWindows`, `PaneHeader`; the `usage`
  and `header` state keys; `PaneState.header` in place of `context` and `cap`.

## Data flow

`$.session.usage()` (detection, `/hud`, each 60 s tick) or `session.measure` →
`readingOf` (`contextFiguresOf` + `usageWindowsOf`) → the `context` and `usage` atoms
(written on change) → `syncLine`: `contextLineOf(context, cap)` once; `promptLineOf(line)` →
`$.ui.status` when its text changes; `paneHeaderOf(line, usage, now)` → the `header` atom
when it changes → the pane.

## Version plan

shipgate-hud 0.13.0 → 0.14.0 in `shipgate-hud/.claude-plugin/plugin.json` and
`.claude-plugin/marketplace.json`. No shipgate file. The dependency range stays `>=0.32.0`.

## CLAUDE.md / impact-map compliance

- Public repo: no private names, paths, ids or terminal names in any file.
- Hooks under `shipgate-hud/hooks/` run in every project: `Off` stays a no-op (FR-012).
- Release notes only in the HUD's CHANGELOG; the README links to it.
- A hook change: the full security review, its own merge question, the tag
  `shipgate-hud--v0.14.0`.

---

## What changed

- The HUD pane's header shows each usage window after the context: `5h 62% (resets 01:10) · 7d 15%`.
- The header turns the warning colour past the context cap or when a usage window is full.
- The line under the prompt shows only when the context is at or past the cap; under the cap it is gone.
- The band above the prompt no longer shows the `N to veto` count; the pane keeps it.

# Build Plan

## Setup
- [x] T001 — Baseline on the untouched branch: `claude plugin test shipgate-hud`, `tsc` — file(s): none — done when: both pass and the counts are here

## The windows and the line
- [x] T010 — Declarations: `UsageKind`, `UsageWindow`, `PaneHeader`, the `usage` and `header` state keys with shape tags, `PaneState.header` — file(s): `shipgate-hud/types/index.d.ts` — done when: `tsc` reports only the call sites the next tasks change
- [x] T011 — Test first: `usageWindowsOf`: each kind; a missing and a bad `resetsAt`; an unknown kind; a bad share (a string, NaN, a negative); a non-object entry; a second entry of a kind; an empty list; an absent or non-list `rateLimits`; unknown keys — file(s): `shipgate-hud/tests/journal.test.ts` — done when: it fails, then passes after T012
- [x] T012 — Implement `usageWindowsOf` — file(s): `shipgate-hud/hooks/journal.ts` — done when: T011 passes
- [x] T013 — Test first: the forms: each label and the order; the share rounded down, `100%`, `104%`; no reset part; `7d` never shows a reset; the `5h` reset past midnight is `HH:MM`; the `spend` reset today, 1 and 6 days ahead, 7 days ahead; a passed reset; no window; windows with no context; the header's colour under the cap, past the cap, at a full window; `promptLineOf` under, at and past the cap, with no cap, before the first response; the pane draws the header — file(s): `shipgate-hud/tests/views.test.tsx` — done when: it fails, then passes after T014
- [x] T014 — Implement the forms and the pane header — file(s): `shipgate-hud/hooks/views.tsx` — done when: T013 passes
- [x] T015 — Test first: no `ui.status` under the cap; the line set at the cap, cleared once under it; the usage parts in the pane header after a usage read and after a measure event; a reset that passes shows `-` after one tick; `Off` keeps no window, sets nothing, runs nothing; a rejected read: no usage, no error; one figure write updates the line and the header; the existing context-line tests rewritten for the alarm-only line — file(s): `shipgate-hud/tests/register.test.ts`, `shipgate-hud/tests/world.ts` — done when: it fails, then passes after T016
- [x] T016 — Implement the atoms, the windows in `noteFigures` and `noteMeasure`, the alarm-only line and the header atom in `syncLine` — file(s): `shipgate-hud/hooks/register.tsx` — done when: T015 passes

## The band
- [x] T020 — Test first: the band's summary has no veto count; the pane's Flow tab header keeps `N open to veto` — file(s): `shipgate-hud/tests/views.test.tsx` — done when: it fails, then passes after T021
- [x] T021 — Remove the count from `positionSegments` — file(s): `shipgate-hud/hooks/views.tsx` — done when: T020 passes

## Docs, versions, review, release
- [x] T030 — Amend what #85 shipped: dated amendments in the PRD `hud-context` (FR-001, FR-002, FR-003, FR-004, FR-006, SC-001, SC-002) and HUD ADR 0012 (decisions 3, 4, 5) — file(s): `shipgate-hud/docs/prd/hud-context.md`, `shipgate-hud/docs/adr/0012-the-context-line-reads-the-mod-runtime.md` — done when: each names #141 and ADR 0013
- [x] T031 — Docs: the README (the pane header, the line under the prompt as an alarm, the band without the count) and the CHANGELOG 0.14.0 — file(s): `shipgate-hud/README.md`, `shipgate-hud/CHANGELOG.md` — done when: each behaviour is described once
- [x] T032 — Versions: 0.14.0 in the plugin manifest and the marketplace — file(s): `shipgate-hud/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` — done when: both agree
- [x] T033 — HUD checks: `tsc`, `claude plugin validate shipgate-hud`, `claude plugin test shipgate-hud` — file(s): none — done when: all pass
- [x] T034 — Live check under the eval-only config: does a real session's pane header show the usage parts, and which kinds; the line under the prompt under the cap — file(s): none — done when: the result and its cost are here (under 0.10 USD)

## Traceability

| FR | Tasks |
|---|---|
| FR-001 to FR-009 | T013, T014, T015, T016 |
| FR-010 | T013, T015, T016 |
| FR-011 to FR-013 | T011, T012, T015, T016 |
| FR-014 | T020, T021 |

## Deviations & notes (filled during implementation)

- 2026-12-11 — T001 baseline: `tsc` exit 0 (a scratch tsconfig that extends the plugin's and
  includes the main checkout's engine declarations, as the README says); `claude plugin test
  shipgate-hud` 1182 pass, 0 fail.
- 2026-12-11 — Red before green: the `usageWindowsOf` stub failed 9 tests; the view stubs
  failed every pane test (the pane read the old state); the old `register.tsx` failed 16
  context-line and usage tests; the band with its count failed 4 band tests. Green after
  T021: 1238 pass, 0 fail; `tsc` exit 0; `claude plugin validate shipgate-hud` passed (the
  standing `ICON_MISSING` directory warning only).
- 2026-12-11 — The user clarified two points after the design (seq 6821): the `7d` part shows
  the share only, and the veto count goes only from the band. The PRD, the ADR and T013 were
  changed before any code.
- 2026-12-11 — Design detail: the pane learns a new day or a passed reset with no new figure,
  so the line sync computes the header with the clock's time and keeps it in a `header`
  atom, written only on change. The pane state carries `header` in place of `context` and
  `cap`. The clock is read only when there is a window; a failed read keeps the last header
  (changed by review round 1, F2).
- 2026-12-11 — T034, live, Claude Code 2.1.345, one nested interactive session on Haiku under
  a pty, in a scratch journaled project with `"handoff": "10k"`, a scratch HOME with only the
  keychain links, an eval-only config directory on a subscription, and the two plugins of
  this branch by `--plugin-dir`:
  - The engine reported two windows, `five_hour` and `seven_day`, already before the first
    answer (a `session.measure` fired at start). No `spend_limit`.
  - Before the first answer the pane header read
    `context - · cap 10k · window 1M · 5h 67% (resets 04:30) · 7d 11%` in white
    (`38;2;255;255;255`), and the debug log holds no `$.ui.status` call: no line under the
    prompt.
  - After the first answer the debug log holds one `$.ui.status` call,
    `context 47k · past cap 10k · window 1M`, which the engine drew as
    `⚠ shipgate-hud: context 47k · past cap 10k · window 1M` in amber
    (`38;2;255;193;7`), with no usage part. The pane header read
    `context 47k · past cap 10k · window 1M · 5h 68% (resets 04:30) · 7d 11%` in the same
    amber.
  - `session.measure` settled in 3.3 to 10.5 ms.
  - Cost: the account is on a subscription, so `/cost` shows a usage view and no USD; one
    Haiku turn over 47k tokens, about 0.01 USD at the API rate. The 5-hour share moved from
    67% to 68% (account-wide).
  - This check ran before review round 1. Its F1 fix adds one `$.ui.status` clear at the
    first sync of a module load, so 0.14.0 now logs one clear call before the first answer;
    the tests pin it.
  - Not shown live: the line cleared when the context goes back under the cap, a full window,
    a `spend_limit` window, the day forms of a `spend` reset, and the band without the count
    (the scratch project has no bound stream). The tests cover each.

## Follow-ups (listed, not filed)

- The test world's `BAND` lacks the `isCollapsed` prop the 2.1.345 declarations add, so the
  tests fail `tsc` against those declarations (25 errors; pre-existing, deferred in review
  round 1). Passes the tracking issue's bar: yes, small; it goes with #144, which moves the
  HUD to newer declarations.
- A register test for a failed clock read: the test kit's mock clock cannot fail, and a
  module may hook `clock.now` only once. Below the bar: a three-line branch in `syncLine`.

- An upstream ask for a tone or a quiet option on `$.ui.status` (option E of fork 6): the
  engine's mark, name and yellow are why the line is an alarm only. Not this repo's bar: an
  engine request; the lead decides where it goes.
- The `StatusLine` render site (2.1.345) for a quiet row under the prompt (option A of fork
  6, #144 item 1): the user chose against it for now; it stays with #144.

## Review round 1

Two reviewers on the working tree against 78bbfc8: one with every lens and the built-in
security-review criteria (it read the 17 changed files), and the shape finder. No BLOCKER,
no HIGH, no security finding. Verdict: not ready (5 MEDIUM). All fixed in the same round.

- F1 MEDIUM `hooks/register.tsx:912` — a code reload reset `statusText` to none, so a line an earlier load or 0.13.0 pinned under the cap stayed; fixed: `statusText` starts unknown, and the first sync outside `Off` sets or clears the line.
- F2 LOW `hooks/register.tsx:1233` — a failed clock read drew the reset times against 1970; fixed: a failed read keeps the last header (the shape finder's S6 at the same place, the same fix).
- F3 LOW `hud-usage-windows.worklog.md:36` — the design named `resetLabelOf`, which does not exist; fixed in the Architecture section.
- F4 LOW `shipgate-hud/README.md:?` — the docs said no window before the first response, but the engine reports one before it; fixed to "until the engine has a reading" in the README, the CHANGELOG and FR-006.
- S1 MEDIUM `types/index.d.ts:652` — the window list admitted two windows of one kind in any order; fixed: `UsageWindows` is keyed by kind, and the view applies the order.
- S2 MEDIUM `hooks/journal.ts:1085` — the kind set was defined twice with no check that the order holds every kind; fixed: `ENGINE_KIND` and `USAGE_ORDER` are each checked by the compiler, and the order sits in the view.
- S3 MEDIUM `hooks/views.tsx:1339` — `hoursMinutes` repeated `clock()`; fixed: one `hoursMinutes` in `position.ts`, which `clock` calls.
- S4 MEDIUM `hooks/views.tsx:1361` — the reset-passed test was written twice; fixed: one `hasReset`.
- S5 LOW `hooks/views.tsx:1329` — two records described each kind; fixed: one `USAGE_VIEW`.
- S7 LOW `hooks/views.tsx:1377` — the header and the prompt line each rebuilt the context line; fixed: `syncLine` builds it once and passes it.
- S8 LOW `hooks/register.tsx:1193` — `noteFigures` also wrote the windows; fixed: `noteReading` takes one reading.

### Rejected findings

- `tests/world.ts:14` (LOW 60): the test `BAND` lacks `isCollapsed` for the 2.1.345 declarations; deferred, pre-existing, listed as a follow-up.
- `types/index.d.ts:597` (LOW 85): `PaneHeader` admits an empty text; deferred, the only producer never builds one.
- `types/index.d.ts:587` (LOW 50): epoch milliseconds are a plain number; deferred, it follows `ContextFigures`.
- `hooks/journal.ts:1112` (LOW 30): the first-of-a-kind rule runs after bad entries drop; rejected, the behaviour is meant, and FR-005 now says "the first that reads".
- `prd/hud-usage-windows.md:26` (LOW 20): the incident sentence; rejected, it names no project, path or tracker, and the public issue states it.
- `hooks/views.tsx:1282` (LOW 40): `ContextLine` and `PaneHeader` share a shape; rejected, the flags mean different things.


## Review round 2

One reviewer with every lens, the shape lens and the built-in security-review criteria, on
the whole change against 78bbfc8 (no commit between rounds; it read 18 files). Every round-1
finding is confirmed fixed at its place; F3 was finished in this round. No MEDIUM or higher,
no security finding. The LOW findings below were fixed by the orchestrator alone (a few lines
in three files and docs), checked by the suite: 1241 pass, 0 fail, and `tsc` exit 0.

- N1 LOW `prd/hud-usage-windows.md:?` — SC-002 said no `ui.status` call under the cap, but F1 adds one clear at the first sync of a module load; fixed: SC-002 says so, and the T034 entry notes that the live check predates F1.
- N2 LOW `hooks/journal.ts:1119` — the computed-key spread widened to an unchecked index; fixed: a typed write per kind.
- N3 LOW `hooks/register.tsx:1260` — a refused `header` or `usage` write could hold the line under the prompt; fixed: the line syncs first, the cosmetic writes are settled, and a register test pins it.
- N6 LOW `hud-usage-windows.worklog.md:?` — the Data flow and Deviations lines were stale after round 1; fixed.
- N7 LOW `types/index.d.ts:658` — wording drift in the `header` key, the CHANGELOG, ADR 0012's wrap and the manifest's "past the cap"; fixed in each file.

### Rejected findings

- `hooks/register.tsx:1258` (LOW 70): a failed clock read keeps the whole last header, its colour included; rejected, as designed (ADR 0013 decision 6), and it needs a failing engine clock.
- `hooks/register.tsx:1263` (LOW 60): in `Off` with an unknown line, a line pinned before a reload stays; rejected, FR-012 asks for no `$.ui.status` call in `Off`.
