---
type: worklog
title: "Worklog: The session's context line, and its maximum in the journal"
created: 2026-12-08
updated: 2026-12-08
tags:
  - worklog
  - shipgate-hud
  - shipgate
status: review
prd: "./hud-context.md"
issue: "#85 (https://github.com/worm2fed/pandora/issues/85)"
related:
  - "../adr/0012-the-context-line-reads-the-mod-runtime.md"
  - "../../../shipgate/docs/adr/0051-a-session-records-its-maximum-context-at-its-end.md"
  - "../../../shipgate/docs/adr/0022-the-context-nudge-rides-the-posttooluse-bash-hook.md"
---

# Worklog: The session's context line, and its maximum in the journal

> Design + build plan companion to `./hud-context.md` (#85).

---

# Design

## Approach

The forks were decided before design (the user: the place, the forms, a hook record, the
SessionEnd hook; the lead: the engine as the source, the cap from `status --json`, the HUD
floor). One approach was left, so the design was written inline, with no architect fan.

Two parts:
- **Part 1, the display** (HUD ADR 0012): the HUD reads the context and the window from the
  engine, the cap from `status --json`, and pins one status line. shipgate changes only the
  JSON of `status` (no hook).
- **Part 2, the record** (shipgate ADR 0051): a new SessionEnd hook appends one
  `session-ended` row with the session's maximum context; `journal.py stats` prints the
  median maximum context of the flow sessions.

The HUD does not read the record. The two parts share only the per-record formula (the
engine's `tokens` and the hooks' `usage_tokens` count the same three input counts).

## Architecture

```mermaid
flowchart LR
  E[engine: session.usage, session.measure] --> R[HUD register.tsx: context atom]
  J[journal.py status --json: settings.handoff.tokens] --> C[HUD register.tsx: cap atom]
  R --> V[views.tsx: contextLineOf]
  C --> V
  V --> S[ui.status: the line under the prompt]
  V --> P[pane header line]
  X[Claude Code SessionEnd] --> H[hooks/session_end.py]
  H --> K[hooks/_context.py: max_context]
  H --> A[journal.py append session-ended to shipgate]
  A --> T[journal.py stats: context_max_median]
```

**Part 1, shipgate.** `shipgate/scripts/_journal/settings.py` `status_settings` adds the
entry `handoff` to the `settings` map: the usual `{value, source, path[, problem]}` from the
resolved settings, plus `tokens` from `parse_handoff_threshold` (`handoff.py:383`; `null` for
`off`, the default for a bad value). `STATUS_KEYS` does not change, so the text settings line
of the status brief does not grow. Mind the import direction: `handoff.py` already imports
from the settings layer; put the call where no import cycle forms (move
`parse_handoff_threshold` and `DEFAULT_HANDOFF_TOKENS` into `settings.py` and re-export them
from `handoff.py`, or import inside the function).

**Part 1, the HUD.**
- `types/index.d.ts`: `HandoffCap = { kind: 'Unknown' } | { kind: 'Off' } | { kind: 'Tokens';
  tokens: number }`; `ContextFigures = { tokens: number | null; window: number }`; two new
  `PluginState` keys, `context: Shaped<ContextFigures> | null` and `cap: Shaped<HandoffCap>`,
  each with its own shape tag; `StatusBrief` gains `cap: HandoffCap`.
- `hooks/journal.ts`: `decodeBrief` decodes `settings.handoff.tokens` into `HandoffCap`:
  an integer above 0 gives `Tokens`, `null` gives `Off`, an absent `settings` or
  `settings.handoff` gives `Unknown` (an older shipgate), any other value is a `BadShape` at
  `$.settings.handoff.tokens`. Other `settings` keys stay unread.
- `hooks/views.tsx`: pure `tokensLabel(n)` (`312k`, `1M`, `1.2M`; rounded first, so
  `999,600` is `1M`) and `contextLineOf(figures, cap)`, which returns `null` without figures,
  else `{ text, isPast }`. `isPast` is `tokens ≥ cap`. The pane gains one header line in every
  view but `Off`, in the warning colour when `isPast`.
- `hooks/register.tsx`:
  - at each detection that finds a project (not `Off`), read `$.session.usage()` once
    through `settle`, and store `{tokens, window}`;
  - `on('session.measure', …)`: when the view is not `Off`, store `e.context`'s figures;
    always `next(e)`; a `.catch` passes the event on;
  - on each decoded status brief, store its `cap`;
  - after any of the three changes, compute the line and call `$.ui.status(text)` only when
    the text differs from the last one set; when the view becomes `Off`, call
    `$.ui.status(undefined)` once and drop the figures.

**Part 2, shipgate.**
- `shipgate/hooks/_context.py` (new): `usage_tokens(record)` moved from
  `shipgate/hooks/_nudge.py:122` unchanged; `max_context(path, deadline)`, the backward chunk
  reader (shipgate ADR 0051 §4). It opens the path
  as `_nudge._read_tail` does (absolute path, `O_NONBLOCK`, regular file only). `_nudge.py`
  imports `usage_tokens` from it.
- `shipgate/hooks/session_end.py` (new): the shipgate ADR 0051 path: `likely_journaled()` → read stdin →
  `resolve_project` → validate session id, reason, transcript path → `max_context` with a
  deadline 0.8 s after start → `run_journal(project, ["append", …], timeout=<budget left>)`
  with actor `hook` → exit 0. Python 3.9 compatible.
- `shipgate/hooks/core.json`: a `SessionEnd` entry, no matcher, **no `timeout` key**.
- `shipgate/scripts/_journal/vocab.py`: an `EVENT_SHAPES` entry for `session-ended`.
- `shipgate/scripts/_journal/stats.py`: `build_stats` also reads the meta stream's `session-ended`
  rows; per stream and in the totals: `context_max_median`, `context_measured`,
  `context_unmeasured`, `context_cut`; one totals line in the text output.

## Data flow

- Display: engine → `session.measure` / `session.usage()` → `context` atom → `contextLineOf`
  → `$.ui.status` and the pane header. `status --json` → `decodeBrief` → `cap` atom → the
  same function. Nothing is written outside `$.state`.
- Record: SessionEnd payload → `session_end.py` → transcript (read only) → one
  `session-ended` row in the journal (meta stream `shipgate`) → `stats` folds it with the
  work streams' sessions at read time.

## Data model / schema

- Journal: no schema change. A new event shape for the existing type `session-ended`
  (`vocab.py:86`, hook-written, so far written by no hook): `session` (string, required),
  `reason` (`clear | resume | logout | prompt_input_exit | other`), `context_max` and
  `context_last` (integers ≥ 0, absent when no measure), `complete` (boolean, required).
- HUD `$.state`: two new keys with their own shape tags. The `view` shape tag does not change.

## API / contract changes

- `journal.py status --json`: a new `settings.handoff` entry with `tokens`. Additive: a
  reader that ignores unknown keys is unaffected. The HUD contract fixture
  (`shipgate-hud/tests/fixtures.journal.ts`, written by `shipgate/tests/test_hud_contract.py`)
  gains it.
- `journal.py stats --json`: four new keys per stream and in the totals. Additive.
- The hook contract: one new event, `SessionEnd`, in every journaled project. It never
  blocks and prints nothing; it adds time to exit, `/clear` and interactive `/resume`,
  bounded by the 1.5 s budget.

## Reference implementation

- The HUD: `register.tsx`'s detection and refresh path (`detectAndRefresh`,
  `refreshPosition`) and its `settle` wrapper for every `$` call that can reject; the new
  status line follows the band's pattern (pure text in `views.tsx`, side effects in
  `register.tsx`). `views.tsx` `signalsGapText` is the model for a one-line warning text.
- shipgate: `shipgate/hooks/session_start.py` is the reference for a session-event hook (no-op
  path, session id check, `append_event` to the meta stream); `shipgate/hooks/_nudge.py`
  (`_read_tail`, `context_tokens`) is the reference for reading the transcript. Both are
  proven: in the tree since 0.1 and 0.26.0, fix rates `low` and `mid`.

## Risk ranking (signals, source `graph`)

The plan changes these top-ranked files; each gets a pinning test before its change (T002):

| File | fix | churn | fan-in |
| --- | --- | --- | --- |
| `shipgate-hud/hooks/register.tsx` | high | top | low |
| `shipgate-hud/hooks/views.tsx` | mid | top | low |
| `shipgate-hud/types/index.d.ts` | mid | top | top |
| `shipgate/hooks/_common.py` | low | top | high |
| `shipgate-hud/hooks/journal.ts` | mid | top | top |

`_common.py` is ranked, but the plan does not change it: the new hook only imports from it.

## Version plan

**One PR, one shipgate release and one HUD release:** shipgate 0.56.0 (the status key, the
SessionEnd record, the stats keys) and shipgate-hud 0.13.0 (the context line). The HUD's
dependency stays `shipgate >=0.32.0`.

**The build takes `main` in first.** #110 ships as shipgate 0.54.1 and #35 as shipgate
0.55.0 before this change, and #35's design holds shipgate ADRs 0048 to 0050. So the build
session first merges the current `main` into this branch, checks that shipgate is at 0.55.0
or later and that ADRs 0048 to 0050 exist, and only then bumps shipgate to 0.56.0. If the
numbers moved again, it renumbers this design's shipgate ADR and the version before T001.

Why one, not two:
- Both parts change a `hooks/` area: the HUD's hooks module and shipgate's hooks. The
  config marks both security-sensitive, so each part alone needs the full security review
  and the separate merge question of a hook change. Two PRs would save no gate. They would
  double the review, the release, the tag and the close-out.
- The display needs only the status key, and that key ships in the same release.
- The Build Plan puts Part 1 first and makes it complete on its own. If the review of Part 2
  stalls, the build can cut the PR after Part 1, with a `deviation` of kind `plan-change`,
  and no rework.

## CLAUDE.md / impact-map compliance

- Two plugins: each change follows its own plugin's conventions and changelog.
- Version bump in the same change: `shipgate/.claude-plugin/plugin.json`,
  `shipgate-hud/.claude-plugin/plugin.json` and both entries of
  `.claude-plugin/marketplace.json`.
- Tag `shipgate--v0.56.0` with `claude plugin tag --push` in `shipgate/` once the commit is
  on `main` (close-out).
- shipgate tests: `python3 -m unittest discover -s shipgate/tests`; every new test module
  starts with `import _sandbox`; a hook test uses the nested layout (an umbrella with the
  sidecar, the working directory in a nested repo) and its own temporary directories, as
  `run_hook` in `test_hooks.py` does. Python 3.9 compatible.
- HUD checks: `tsc` against the main checkout's engine types (a fresh worktree lacks them),
  `claude plugin validate shipgate-hud`, `claude plugin test shipgate-hud`.
- Public repo: no private names, paths, ids or session ids in any file; grep the diff.

---

## What changed

- The HUD pins one line under the prompt in every session of a journaled project: `context 312k · cap 500k · window 1M`, `past cap` at or past the handoff cap, `context -` before the first response; the pane header repeats it, in the warning colour past the cap.
- The numbers come from Claude Code itself, after each main-thread turn and on a 60 s clock, which shows a compaction; the HUD reads no transcript, keeps them in memory, and shows no line in a project with no journal.
- `journal.py status --json` gives the handoff cap in tokens (`settings.handoff.tokens`), and a 400-digit `handoff` value no longer crashes `status`.
- A new SessionEnd hook records each session's maximum context as one numbers-only journal row, within 0.8 s of scan time (159 ms for a 30 MB transcript); a project with no journal pays one stat walk.
- `journal.py stats` prints the median maximum context of the flow sessions, and counts the sessions with no measure and the cut scans.

# Build Plan

Tasks are ordered by dependency. `[P]` = independent of its siblings. Tests come first: each
test task fails before its implementation task.

## Setup / foundations
- [x] T001 — Take `main` in (see Version plan), then baseline: run both suites, `tsc`, `claude plugin validate` and `claude plugin test` on the untouched branch; record the counts — file(s): none — done when: all pass and the counts are in this worklog
- [x] T002 — Pin the top-ranked files' current behaviour: a register test that a journaled and an `Off` project never call `ui.status` today (fails later by design, rewritten in T018); a journal test that `decodeStatus` ignores the `settings` map today; a nudge test that `context_tokens` gives today's number on a fixture transcript — file(s): `shipgate-hud/tests/register.test.ts`, `shipgate-hud/tests/journal.test.ts`, `shipgate/tests/test_hooks.py` — done when: the pins pass on the untouched code

## Part 1 — the display
- [x] T010 — Test first: `status --json` `settings.handoff` with `tokens` for the default (500000), `off` (null), `300k`, an integer, a bad value (500000, with `problem`), a user-file value; the text settings line unchanged — file(s): `shipgate/tests/test_journal_status.py` — done when: it fails, then passes after T011
- [x] T011 — Implement the `handoff` entry in `status_settings`, with no import cycle — file(s): `shipgate/scripts/_journal/settings.py`, `shipgate/scripts/_journal/handoff.py` — done when: T010 passes and the full shipgate suite passes
- [x] T012 — Regenerate the HUD contract fixture with a brief that carries `settings.handoff` and one that does not — file(s): `shipgate/tests/test_hud_contract.py`, `shipgate-hud/tests/fixtures.journal.ts` — done when: the contract test passes and the fixture holds both briefs
- [x] T013 — Declarations: `HandoffCap`, `ContextFigures`, the `context` and `cap` state keys with shape tags, `StatusBrief.cap`, and the signatures of `tokensLabel`, `contextLineOf` and the cap decoder with bodies that throw; invoke astrolabe first — file(s): `shipgate-hud/types/index.d.ts`, `shipgate-hud/hooks/journal.ts`, `shipgate-hud/hooks/views.tsx` — done when: `tsc` passes and the declarations are reviewed alone
- [x] T014 — Test first: the cap decoder: integer → `Tokens`, `null` → `Off`, absent `settings` or `settings.handoff` → `Unknown`, a string, 0, a negative, a fraction or a boolean → `BadShape` at `$.settings.handoff.tokens` — file(s): `shipgate-hud/tests/journal.test.ts` — done when: it fails, then passes after T015
- [x] T015 — Implement the cap decoder inside `decodeBrief` — file(s): `shipgate-hud/hooks/journal.ts` — done when: T014 passes
- [x] T016 — Test first: `tokensLabel` (`312k`, `1M` for 999,600, `1.2M`, `0k`… as decided in the test) and `contextLineOf` for under, at and past the cap, `Off`, `Unknown`, `tokens` null (`context -`); the pane header line in each view but `Off`, warning colour past the cap — file(s): `shipgate-hud/tests/views.test.tsx` — done when: it fails, then passes after T017
- [x] T017 — Implement `tokensLabel`, `contextLineOf` and the pane header line — file(s): `shipgate-hud/hooks/views.tsx` — done when: T016 passes
- [x] T018 — Test first: the world mocks `session.usage`, `session.measure` and records `ui.status`; a journaled project sets `context - · cap 500k · window 1M` after detection, the numbers after a measure event, `past cap` past it; an `Off` project calls no `ui.status` and runs no process; a measure event in `Off` only passes on; a rejected `session.usage` gives no line and an unchanged band; the line is cleared once when the view turns `Off`; an unchanged text is not set again — file(s): `shipgate-hud/tests/world.ts`, `shipgate-hud/tests/register.test.ts` — done when: it fails, then passes after T019
- [x] T019 — Implement the atoms, the usage read at detection, the `session.measure` hook, the cap from each decoded brief and the status line — file(s): `shipgate-hud/hooks/register.tsx` — done when: T018 passes
- [x] T020 — HUD checks: `tsc`, `claude plugin validate shipgate-hud`, `claude plugin test shipgate-hud` — file(s): none — done when: all pass

## Part 2 — the record
- [x] T030 [P] — Test first: `_context.py`: `usage_tokens` keeps the nudge's cases; `max_context` across a record cut by a 1 MB chunk edge, an earlier peak before a `compact_boundary`, sidechain and synthetic records skipped, a user record whose text holds `"usage"` and `"assistant"` ignored, a deadline of 0 gives `complete` false, a relative path, a FIFO and a missing file give no measure — file(s): `shipgate/tests/test_hooks.py` (or a new `test_context.py` that starts with `import _sandbox`) — done when: it fails, then passes after T031
- [x] T031 — Implement `hooks/_context.py`; `_nudge.py` imports `usage_tokens` from it — file(s): `shipgate/hooks/_context.py`, `shipgate/hooks/_nudge.py` — done when: T030 and every nudge test pass
- [x] T032 — Test first: the SessionEnd hook under a sandbox HOME, nested layout: no sidecar → no stdin read, no row, no process; `"db": null` → nothing; a journaled project → one `session-ended` row on `shipgate` with `context_max` (the pre-compaction peak), `context_last`, `complete` true and the reason; an unknown reason → `other`; a bad session id → no row; an unreadable transcript → a row with `complete` false and no context keys; a transcript whose text holds a marker string → no row holds it; no output and exit 0 in every case, also with no `journal.py` — file(s): `shipgate/tests/test_hooks.py` — done when: it fails, then passes after T033
- [x] T033 — Implement `hooks/session_end.py` and the `SessionEnd` entry in `core.json` (no matcher, no `timeout`); update the hook wiring test — file(s): `shipgate/hooks/session_end.py`, `shipgate/hooks/core.json`, `shipgate/tests/test_hooks.py` — done when: T032 and the wiring test pass
- [x] T034 [P] — Test first, then implement: the `session-ended` event shape: a valid row passes; a missing `session` or `complete`, a reason outside the five, a negative or string `context_max` are refused — file(s): `shipgate/tests/test_journal_shapes.py`, `shipgate/scripts/_journal/vocab.py` — done when: the test fails, then passes
- [x] T035 — Test first: stats with two flow sessions measured (one resumed, two rows, the larger counts), one flow session with no row, one cut row, one non-flow session with a row (not counted): per stream and totals `context_max_median`, `context_measured`, `context_unmeasured`, `context_cut`; measured plus unmeasured equals `sessions`; the text totals line — file(s): `shipgate/tests/test_journal.py` — done when: it fails, then passes after T036
- [x] T036 — Implement the stats keys and the text line — file(s): `shipgate/scripts/_journal/stats.py` — done when: T035 and the full shipgate suite pass
- [x] T037 — Measure SC-004 in a scratch journal with a 30 MB transcript: the hook's wall time, and the no-journal path's; write the numbers here — file(s): none — done when: the end adds at most 0.5 s, and the no-journal path at most the stat walk
- [x] T038 — Run the new hook tests on `/usr/bin/python3` (Python 3.9) too — file(s): none — done when: they pass

## Docs, versions, review, release
- [x] T040 — Docs: the HUD README (the status line, its forms, the engine version tested, what the HUD reads), the HUD CHANGELOG 0.13.0; the shipgate README (the SessionEnd hook, the stats keys), the shipgate CHANGELOG 0.56.0 — file(s): `shipgate-hud/README.md`, `shipgate-hud/CHANGELOG.md`, `shipgate/README.md`, `shipgate/CHANGELOG.md` — done when: each new behaviour is described once, in its plugin's own files
- [x] T041 — Versions: shipgate 0.56.0 and shipgate-hud 0.13.0 in `shipgate/.claude-plugin/plugin.json`, `shipgate-hud/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`; the HUD dependency stays `>=0.32.0` — file(s): `shipgate/.claude-plugin/plugin.json`, `shipgate-hud/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` — done when: the three files agree
- [x] T042 — The full security review of the HUD hooks module and the shipgate hook (the no-op path, the untrusted payload and path, no text leaves, the budget, no block): the pass before the commit as the review skill runs it, then `/security-review` on the commit — file(s): none — done when: no open blocker
- [x] T043 — The release check: both suites, `tsc`, validate, plugin test, the private-name grep of the diff, the version agreement — file(s): none — done when: all pass
- [x] T044 — Live checks that only a live session shows, in a scratch journaled project: the line after the first response; the context number against the nudge's transcript measure for the same response; `context -` after `/compact`; the window after `/model`; `past cap` and the warning colour with `handoff: 10k`; a `session-ended` row after `/exit` and after `/clear`, with the time `/exit` takes; whether an engine without `session.measure` loads the module — file(s): none — done when: each result is written here, with the engine version

## The compaction gap (found by T044; the user chose the 60 s clock, 2026-12-10)
- [x] T045 — Test first: the HUD observes `session.compact` (built, then removed on the user's word: the engine bypasses user-mod hooks on that event) — file(s): `shipgate-hud/tests/register.test.ts`, `shipgate-hud/tests/world.ts` — done when: it fails, then passes after T046
- [x] T046 — Test first, then implement: each 60 s clock period reads the usage once (the detection's read); a compaction with no measure event makes the line `context -` at the next tick; a tick with unchanged figures sets nothing; a rejected read gives no line and no error; `Off` reads nothing; the `session.compact` hook and its tests removed; HUD ADR 0012 amended; a live `/compact` re-check that waits for a tick — file(s): `shipgate-hud/hooks/register.tsx`, `shipgate-hud/tests/register.test.ts`, `shipgate-hud/tests/world.ts`, `shipgate-hud/docs/adr/0012-the-context-line-reads-the-mod-runtime.md` — done when: the tests fail, then pass; `tsc`, validate (no `session.compact` hook) and plugin test pass; a live `/compact` shows `context -` after a tick

## Traceability
- FR-001 → T016, T017, T018, T019, T044
- FR-002 → T016, T017, T018
- FR-003 → T014, T016, T018
- FR-004 → T016, T018, T044, T045, T046
- FR-005 → T018, T019, T044
- FR-006 → T016, T017
- FR-007 → T016, T017
- FR-008 → T010, T011, T012, T014, T015
- FR-009 → T018, T042
- FR-010 → T002, T018
- FR-011 → T018
- FR-012 → T032, T033
- FR-013 → T030, T031, T032
- FR-014 → T032, T034, T042
- FR-015 → T032, T037
- FR-016 → T032, T042
- FR-017 → T035, T036
- FR-018 → T035, T036
- SC-001 → T044
- SC-002 → T016, T044
- SC-003 → T018, T032
- SC-004 → T037
- SC-005 → T035
- SC-006 → T032
- SC-007 → T042, T043

Uncovered ids: 0 listed, 0 new task, 0 linked to a planned task, 0 with a reason.

## Deviations & notes (filled during implementation)
- 2026-12-08 — This design session built nothing, by the lead's brief (journal deviation, kind
  `scope`). The build starts in a fresh session with no new question (the user, seq 6382).

- 2026-12-08 — T001 baseline on `main` at 769c866 (`origin/main` had not moved; 0.54.1 and
  0.55.0 are not on `main` yet, so this branch starts from 0.54.0 and takes `main` in again
  before the final runs). Counts: shipgate `test_[a-i]*.py` 1036 tests OK (1 skipped),
  `test_j*.py` 1337 OK, `test_[k-z]*.py` 803 OK (1 skipped); astrolabe 21 OK (1 skipped);
  `claude plugin test shipgate-hud` 1083 pass, 0 fail; `claude plugin validate shipgate-hud`
  passed; `tsc` against the main checkout's engine types: no error.

- 2026-12-08 — Design refinement of the cap decoder (HUD ADR 0012 §2, T014): a
  `settings.handoff` entry with no `tokens` key also decodes as `Unknown`, not as a
  `BadShape`. Reason: shipgate before 0.56.0 already prints a `handoff` entry, without
  `tokens`, when the setting holds a bad value (`status_settings`'s second loop,
  `shipgate/scripts/_journal/settings.py:188`). A strict `BadShape` there would turn that
  older shipgate's brief into a HUD failure. A `tokens` key that is present still decodes
  strictly.
- 2026-12-08 — Dispatch: three Opus workers on disjoint files. S1: T010-T012, T034-T036
  (shipgate's journal scripts). S2: the nudge pin of T002, T030-T033, T037, T038 (the hook).
  H: the HUD pins of T002, T013, then T014-T020 after the declarations review.

- 2026-12-08 — T013 types round passed (the orchestrator reviewed the declarations alone).
  Two notes against the Design text: the state key is `context: Shaped<ContextFigures | null>`,
  not `Shaped<ContextFigures> | null`, because the atom's `null` default does not compile with
  the latter; the pane draws its header from `PaneState.context` and `PaneState.cap` through
  the same `contextLineOf` that register.tsx uses for `$.ui.status`. The cap decoder takes
  `Number.isInteger(t) && t > 0`, the rule of `decodeReviewRound`.
- 2026-12-08 — Found at the types round: `parse_handoff_threshold('1' * 400)` raises
  `OverflowError`. The nudge swallows it, but `status_settings` would not, so a 400-digit
  `handoff` value would crash `status` and the SessionStart brief. T011 makes the parser
  total (the default on overflow), test first.

- 2026-12-08 — Part 1, the HUD (T014-T020, worker H). Red before green per test task:
  T014 red 32 fail → T015 green 1123 pass; T016 red 39 fail → T017 green 1164 pass; T018 red
  11 fail → T019 green 1177 pass, 0 fail. Choices inside the design: only the refresh's
  status reads store the cap (the publish gate's read writes no state, as before); `/hud`
  reads the usage after its refresh too, so a view that comes back from `Off` gets its line
  before the next measure event; every new effect is wrapped in `settle`, so the line never
  fails a refresh or a detection; after `/clear` the status calls are [old, clear, new], so
  the old session's figures never show again (FR-005). `claude plugin validate` lists
  `session.measure` among the hooks, `$.session.usage` and `$.ui.status` among the calls, but
  not among the "gating hook with .catch" lines: it lists gating events only there, and
  `session.measure` is observed.

- 2026-12-08 — Part 1 shipgate side and the record's journal side (T010-T012, T034-T036,
  worker S1). Red before green: T010 6 errors (`KeyError: 'handoff'`, `'tokens'`); the
  overflow test `OverflowError`; T034 25 failures; T035 2 failures and 9 errors. Notes
  against the plan: the stats tests live in `shipgate/tests/test_journal_doctor.py`, beside
  `TestStats` and `TestStatsObserved` (not in `test_journal.py`); three tests there that
  pinned the observed line as the last text line now read it as the line before last;
  `test_settings.py`'s pin of the `status_settings` keys gains `handoff`. A tie of two rows
  with the same largest `context_max` counts the complete one, so the session is not cut.
  The golden status brief carries `settings.handoff`; `STATUS_GOLDEN_WITHOUT_HANDOFF` stands
  for an older shipgate. `parse_handoff_threshold` reads through a float as before, so
  `'9' * 20` gives `100000000000000000000`, not the exact count.

- 2026-12-08 — Part 2, the hook (T002 nudge pin, T030-T033, T037, T038, worker S2). Red
  before green: `test_context.py` `ModuleNotFoundError: No module named '_context'`;
  `test_session_end.py` 55 failures and 1 error (no hook file); `TestHookWiring` 2 failures
  and 1 error. 5 scan mutants and 7 hook mutants each fail at least one test. Notes against
  the plan: the scan reads with `os.pread` (a backward read needs no seek), and checks the
  deadline per chunk and before each JSON parse; `START` is set at module level and `main`
  runs under `if __name__ == "__main__"`, so the in-process budget test loads a fresh
  module with no test-only knob; with `"db": null` the sidecar exists, so the hook reads
  stdin (ADR 0051 §2) and the test proves no scan import, no process and no file; `SessionEnd`
  joins `every_hook_event` in `test_hooks.py`, so the existing no-journal and hostile
  settings tests run the new hook too. The hooks use `os.pread` and `O_NONBLOCK`, which
  Windows lacks: there the hook records nothing and exits 0, as the nudge does.
- 2026-12-08 — T037 (SC-004), measured on this machine, median of 15, Python 3.15.2, a
  31,475,157-byte transcript with 4622 usage records: the journaled end 158.8 ms; with an
  empty transcript 101.6 ms; the no-sidecar path 20.1 ms, against 19.1 ms for a bare
  `python3 -c pass`; `journal.py append` alone 68.3 ms. All 15 rows complete. On
  `/usr/bin/python3` 3.9.6 the worker measured 215.0 ms for the journaled end. SC-004 holds:
  the end adds under 0.5 s.
- 2026-12-08 — T038: `test_context.py` (24) and `test_session_end.py` (19) pass on
  `/usr/bin/python3` 3.9.6. `test_hooks.py` there fails 8 tests: 7 also fail on a clean
  `HEAD` copy (the `pre_tool_use` fast-path and relative-HOME tests), and 1 is the flaky
  `TestRunLogWriter` 1000-line test (also flaky on 3.15). None is in this change.

- 2026-12-08 — T042: the pass before the commit ran as the review skill runs it: one
  reviewer with the security-review criteria read 40 files of the working tree; no
  vulnerability at confidence 8 or more; the no-op, numbers-only, budget, argv and leak
  checks pass. The built-in `/security-review` runs on the commit at publish, before the
  push (the lead's plan; shipgate `review`, The security review).
- 2026-12-08 — T044, live, Claude Code 2.1.340, nested sessions on the cheapest model in a
  scratch journaled project, a scratch HOME and an eval-only config directory, the two
  plugins from this branch by `--plugin-dir`. Two `-p` runs and two interactive runs under a
  pty answered; the two `-p` runs cost 0.0071 USD in all; the interactive runs print no cost,
  about 0.01 USD each by the `-p` rate. Three earlier `-p` runs were void (not logged in,
  0 USD): two under a temporary config directory, which holds no login, and one under an
  emptied environment.
  - The HUD module loads with `session.measure` among its events; the event settles in 1 to
    27 ms. In an interactive session the HUD set `context - · cap 500k · window 1M` at start
    and `context 47k · cap 500k · window 1M` after the first answer (the debug log's
    `$.ui.status` lines; FR-001, FR-004, FR-005).
  - The SessionEnd hook wrote one row per session: `-p` end, reason `other`; the row's
    `context_max` and `context_last` equal the run's own input, cache-write and cache-read
    tokens (36,115; 26,334), and the interactive row 47,290 against the line's `47k`
    (SC-001). A session with no response wrote a row with no context keys.
  - The SessionEnd step settled in 104 to 110 ms in a live end (the hook inside it).
  - A hang-up (SIGHUP to the process, exit code 129) fires SessionEnd with reason `other`,
    and the row is written before the process is gone (110 ms). A closed pty with no
    signal sent by the probe: the same, exit code 129, 106 ms. So a teammate ended by a
    terminal kill is measured.
  - With `handoff: 10k` the line read `context 47k · past cap 10k · window 1M` (FR-002). A
    typed `/exit` wrote the row with reason `prompt_input_exit`.
  - GAP (FR-004): after `/compact` the HUD set no new line; it kept `context 47k · past cap
    10k` for 90 s, until `/exit`. The engine fires no `session.measure` for a compaction, and
    the HUD's `classic.SessionStart` hook is bypassed where a managed plugin runs first. The
    line catches up after the next response. Decision asked of the lead: hook
    `session.compact` (A) or document the gap (B).
  - Not shown, for the user's own session: the line after `/model` (the new window), the
    warning colour of the pane header, a session ended by `/clear`, and an older engine
    without `session.measure`.

- 2026-12-10 — T045-T046: the HUD observes `session.compact` (the user's option A). The
  hook awaits `next(e)`, and for the main conversation, a trigger other than `precompute`
  and a result that is no `{ skip }`, it runs the detection's usage read. Tests red first
  (3, then 1 for `precompute`), then 1184 pass. The live re-check on 2.1.340 still showed no
  `context -`: the engine's built-in security plugin passes `session.compact` past every
  user-tier mod ("bypassed by cc-plugin-sec-default (tier user)"), as it does
  `classic.SessionStart`. The hook fires where that plugin does not run. A decision on a
  fallback (the 60 s clock) or a documented limit is asked of the lead.

- 2026-12-11 — T046: the 60 s clock reads the usage once per period (worker H2); the
  `session.compact` hook and its tests are removed. Tests red first (3 of the 5 new ones),
  then 1182 pass. Live on 2.1.340: after `/compact` the line read `context - · cap 10k ·
  window 1M` at the next clock period, 25 s after the command. Validate lists no
  `session.compact` hook.
- 2026-12-11 — T043, after taking `main` 0108f45 in: shipgate 1068, 1400 and 835 tests OK;
  astrolabe 21 OK; `claude plugin test shipgate-hud` 1182 pass, 0 fail; both validates
  pass; `tsc` against the main checkout's declarations: no error; versions agree
  (`test_release.py` in the `[k-z]` part); the private-name grep of 4154 added lines: no
  hit. Against the engine 2.1.340 declarations, `tsc` reports 24 TS2345 in
  `register.test.ts` (AbovePrompt mount props lack `isCollapsed`): 22 on lines older than
  this change, 2 in its tests that copy the same form (a follow-up).

## Follow-ups (listed, not filed)
- A running maximum in the Stop hook (shipgate ADR 0051, option T), only if `stats` shows more than 1
  flow session in 10 with no row.
- The auto-compaction window in the line, from `$.session.usage({ breakdown })`: only if
  users ask.

## Review round 1

The review workflow (run `wf_739658ce-c31`, 4 lenses: correctness, conventions+design,
simplicity+security, shape) found 34, 29 after dedupe, 12 above the floor, 0 BLOCKER and 0
HIGH, so no refuter ran. The orchestrator checked each survivor against the code. The
briefed security reviewer read 40 files with the security-review criteria: no vulnerability
at confidence 8 or more; all five privacy and no-op checks pass. Verdict: not ready, for the
fixes below.

- F1 MEDIUM `hooks/session_end.py:34` — the hook's five end reasons repeat `vocab.SessionEndReason`, and no test ties them; the test file holds a third copy.
- F2 MEDIUM `shipgate-hud/README.md:249` — the README does not name the engine version the context line was tested on, which HUD ADR 0012 asks for.
- F3 MEDIUM `hooks/_context.py:21` — `ContextScan` lets `maximum` and `last` vary on their own, so a last measure with no maximum is representable.
- F4 MEDIUM `_journal/settings.py:220` — the cap in tokens is derived twice from the resolved `handoff` value, once here and once in `handoff_threshold`.
- F5 MEDIUM `hooks/_context.py:94` — the deadline bounds only when a parse starts: one 16 MB assistant line overshoots it by 0.17 to 0.25 s, measured.
- F6 LOW `hooks/register.tsx:2` — the header comment's second line is 156 characters long.
- F7 LOW `_journal/handoff.py:21` — `handoff.py` re-exports two names that no code reads through it.
- F8 LOW `adr/0022-the-context-nudge-rides-the-posttooluse-bash-hook.md:110` — the amendment names `handoff_threshold` where `status` uses the parser on the project root's setting.
- F9 LOW `hooks/session_end.py:72` — the hook builds the append argv by hand, where every other hook calls `append_event`.
- F10 LOW `_journal/stats.py:67` — `SessionMeasure` is a positional tuple whose bool means cut, the inverse of the row's `complete`.
- F11 LOW `tests/test_session_end.py:261` — a test session id looks like a real UUID; the security reviewer asks for an obviously synthetic one.

### Rejected findings

- `_journal/settings.py:219` (LOW 55): the same finding as F4, below the floor.
- `hooks/session_end.py:58` (LOW 55): `other` is Claude Code's own catch-all word, and ADR 0051 §3 maps an unknown reason to it on purpose.
- `types/index.d.ts:485` (LOW 50): `Unknown` means "no cap known" in both cases, and the line draws the same for both.
- `hooks/views.tsx:403` (LOW 45): `capPartOf` is a private helper whose only caller reads both fields together; its two branches never build `part: null` with `isPast: true`.
- `hooks/_context.py:46` (LOW 45): the third non-blocking open is the design (ADR 0051 §3 mirrors `_read_tail`); the nudge's tail read stays unchanged by the ADR 0022 amendment.
- `hooks/session_end.py:39` (LOW 40): a killed late append leaves no partial row, because SQLite rolls back a killed transaction; the case needs a scan past its deadline.
- `hooks/session_end.py:54` (LOW 40): Claude Code's session ids are UUIDs, which both id patterns accept.
- `hooks/register.tsx:1194` (LOW 35): a new project's first status read replaces the cap before the usage read draws the line.
- `hooks/register.tsx:1179` (LOW 30): a rejected usage read gives no line by design (FR-011, worklog note on T019).
- `hooks/_context.py:43` (LOW 30): a crafted transcript can only record a large integer; the HUD does not read the row, and `stats` prints its median.
- `hooks/session_end.py:18` (LOW 25): the 0.2 s margin under the 1.5 s budget covers the process start before `START` (measured 19 ms).
- `hooks/_context.py:59` (LOW 25): only an integer leaves any file the payload names; the security reviewer rated it 2 of 10.

## Review round 2

One reviewer with every lens and the shape lens read the fix diff of round 1. It confirmed
F1 to F11 on evidence, found no regression in the requirements the fixes serve, and found:

- N1 MEDIUM `shipgate/CHANGELOG.md:47` — the release note still said that `handoff.py` re-exports the moved names; fixed.
- N2 LOW `adr/0022-the-context-nudge-rides-the-posttooluse-bash-hook.md:103` — "the nudge does not change" missed that a 400-digit value now gives the default; fixed in the ADR and the changelog.
- N3 LOW `adr/0051-a-session-records-its-maximum-context-at-its-end.md:74` — decision 4 did not name the parse budget; fixed.
- N4 LOW `hooks/register.tsx:3` — the header comment was not reflowed; fixed, same words.
- N6 LOW `tests/test_journal_status.py:1421` — a test docstring named the review round; fixed.

### Rejected findings

- `hooks/_context.py:27` (LOW 90, deferred): `Measure` admits `last > maximum` in its type, but its only constructor is `_scan`, called only by `max_context`, whose loop sets `last` once and folds it into `maximum`; a runtime check in a hook would add a failure path for a state no input reaches.

## Review round 3

One reviewer with every lens, the security lens included, read the fix of the compaction gap
(the 60 s clock read, and the removal of the `session.compact` hook). No BLOCKER, no HIGH.
The live re-check showed `context -` 25 s after `/compact`, at the next clock period.

- R1 MEDIUM `shipgate-hud/docs/prd/hud-context.md:72` — FR-004 and FR-005 still said "right after a compaction" and "one response old"; amended with the 60 s bound.
- R5 LOW `shipgate-hud/README.md:20` — two paragraphs (README and CHANGELOG) ran past the wrap width; rewrapped, same words.

### Rejected findings

- `hooks/register.tsx:1187` (LOW 50, deferred): a clock read whose answer the engine computed before a turn's measure could land after it; the stale figure lasts at most until the next measure or clock period, and the engine's timing is not known.
- `tests/register.test.ts:3152` (LOW 70, deferred): the rejected-read test does not advance the clock a second time; `settle` wraps every clock period (`register.tsx:972`), so a failed read cannot stop the clock.
- `hooks/register.tsx:1765` (LOW 30): `/hud` in a `claude -p` run starts the clock, a path older than this change; with no surface nothing is drawn.
