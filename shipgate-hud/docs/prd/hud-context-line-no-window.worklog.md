---
type: worklog
title: "Worklog: The context line drops the model's context window"
created: 2026-12-13
updated: 2026-12-13
tags:
  - worklog
  - shipgate-hud
status: review
related:
  - "../adr/0012-the-context-line-reads-the-mod-runtime.md"
  - "../adr/0013-the-usage-windows-join-the-pane-header.md"
  - "./hud-context.md"
  - "./hud-usage-windows.md"
---

# Worklog: The context line drops the model's context window

> A small change with no issue and no PRD. The user asked for it on 2026-12-13: the context
> line shows the context window of the session's model (`window 1M`), and that part is noise
> that wraps the rest of the line onto a second row. The design record is the amendment of
> 2026-12-13 in HUD ADR 0012.

---

# Design

## Approach

The context line loses its `window <n>` part in every form: the pane header, the form at or
past the cap, the form with no cap part, the form before the first response, and the line
under the prompt. The context, the cap, the usage windows (`5h`, `7d`, `spend`), the warning
colour rules and the sources of the figures do not change.

One function builds every form: `contextLineOf` in `shipgate-hud/hooks/views.tsx`. The pane
header (`paneHeaderOf`) and the line under the prompt (`promptLineOf`) both take its text.
So the code change is that one function.

## The model's window stays read, as a guard

`contextFiguresOf` in `shipgate-hud/hooks/journal.ts` reads `context.window` and gives no
figures when it is not a finite number above 0. That guard stays: a context reading with no
window is not a reading the HUD knows, and it gives no line, as before. `ContextFigures`
keeps its `window` key, so the `$.state` atom `shipgate-hud.context-v1` keeps its shape and
needs no new shape tag. The line no longer prints it.

## Naming

"Window" names two things in the HUD's texts. This change removes the context window of the
session's model. The usage windows (`5h`, `7d`, `spend`) stay. Every text of this change
says "the model's context window" for the first and "usage window" for the second.

## Hook change

The code sits under `shipgate-hud/hooks/`, which runs in every project of every user. The
no-op path (a project with no journal: no line, no header, no process, no error) is pinned
by a test before the edit (T001).

Security notes: the changed code reads the same engine figures as before
(`$.session.usage()` and the `session.measure` event) and prints less. It reads no new
field, no file, no environment value and no process output. It writes nothing new.

## Version plan

shipgate-hud 0.14.1: a display trim with no new behaviour, as 0.12.1 and 0.4.1 were. The
plugin manifest and the marketplace entry move together.

## What changed

- The context line no longer shows the model's context window: the pane header reads `context 312k · cap 500k · 5h 62% (resets 01:10) · 7d 15%`.
- The line under the prompt past the cap reads `context 612k · past cap 500k`.
- The context, the cap, the usage windows and the warning colour do not change, and a project with no journal still shows nothing.

# Build Plan

## Tests first
- [x] T001 — Pin the no-op path before the edit: a project with no sidecar and a project with `"db": null` draw no pane header and set no line under the prompt, run no process and raise no error — file(s): `shipgate-hud/tests/register.test.ts` — done when: it passes on the untouched code. Verify: `claude plugin test shipgate-hud`
- [x] T002 — Test first: every form of the line with no `window` part, the other parts beside it unchanged (views: `contextLineOf`, `paneHeaderOf`, `promptLineOf`, the pane; register: the header and the line under the prompt); a property that no form of the line holds the word `window`; a model's context window of 200k prints no part — file(s): `shipgate-hud/tests/views.test.tsx`, `shipgate-hud/tests/register.test.ts` — done when: it fails on the untouched code. Verify: `claude plugin test shipgate-hud`

## The line
- [x] T003 — `contextLineOf` drops the window part; the doc comments of `contextLineOf` and `ContextFigures` say the window is read as a guard and not shown — file(s): `shipgate-hud/hooks/views.tsx`, `shipgate-hud/types/index.d.ts` — done when: T002 passes and `tsc` passes. Verify: `claude plugin test shipgate-hud`, `tsc -p <scratch tsconfig>`

## Docs and release
- [x] T004 — Docs and version: the README's description of the line, the CHANGELOG 0.14.1, the dated amendment of HUD ADR 0012, the example of HUD ADR 0013, 0.14.1 in the plugin manifest and the marketplace — file(s): `shipgate-hud/README.md`, `shipgate-hud/CHANGELOG.md`, `shipgate-hud/docs/adr/0012-the-context-line-reads-the-mod-runtime.md`, `shipgate-hud/docs/adr/0013-the-usage-windows-join-the-pane-header.md`, `shipgate-hud/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` — done when: no description of a current form shows a window part. Verify: `claude plugin validate shipgate-hud`, `python3 -m unittest discover -s shipgate/tests -p 'test_release.py'`

## Deviations & notes (filled during implementation)

- Baseline on the untouched branch: `claude plugin test shipgate-hud` 1248 pass, 0 fail;
  `tsc` exit 0 against the engine 2.1.346 declarations.
- T001 passed on the untouched code: 1250 pass, 0 fail.
- T002 was red on the untouched code: 1199 pass, 52 fail. Every failure was a context-line
  form that still ended with the window part. The first red run wrote its output to a file
  and ended with `echo`, so the journal stored it as contradicted (exit 0); the same run,
  unpiped, exited 1 and is recorded with a record-correction.
- T003: one function changed, `contextLineOf` in `shipgate-hud/hooks/views.tsx`. Then 1251
  pass, 0 fail, and `tsc` exit 0. `contextFiguresOf` in `shipgate-hud/hooks/journal.ts` did
  not change: its guard on `context.window` stays, and its comment still holds.
- The change is one function and the test texts, below the size where a worker pays; the
  orchestrator typed it.
- The plugin's description in `plugin.json` and in the marketplace entry named "the context
  window" (or "the window") among the header's figures; both drop it.
- Not changed: the PRDs `hud-context.md` and `hud-usage-windows.md` and the worklogs of
  #85 and #141. They record what those releases shipped; this ADR amendment records the
  change.

## Follow-ups (listed, not filed)

- `capPartOf` returns `{part, isPast}`, which admits a past state with no cap part (review
  round 1, deferred). Below the bar: pre-existing, no producer builds that state, and no
  wrong result shows. It goes with the next change to the context line's code.
- `isSameFigures` in `hooks/register.tsx` still compares the model's context window, so a
  model switch with the same context rewrites the state atom and draws the same text. Below
  the bar: no wrong result and no extra visible work.

## Review round 1

A review workflow on the working tree against 00ff3fd, with three finders: correctness,
simplicity and security, and shape. 7 found, 6 after dedupe, 4 above the floor, 0 refuters
(no BLOCKER or HIGH), 4 survivors, 0 killed. No security finding: the change reads no new
field, file, environment value or process output, and writes nothing new. Three fixed in
the same round, one deferred.

- R1 LOW `hooks/views.tsx:1321` — `contextLineOf` took the whole `ContextFigures` but reads `tokens` only, so a later edit could print the model's context window again and still type-check; fixed: the parameter is `Pick<ContextFigures, 'tokens'>`, and the tests pass full figures through one helper.
- R2 LOW `shipgate-hud/README.md:33` — the edit left the two changed bullets ragged, one line at 107 characters; fixed: both bullets reflowed to the file's width with the same words in the same order.
- R3 LOW `adr/0012-the-context-line-reads-the-mod-runtime.md:24` — the ADR's summary still gave the old form with no dated note; fixed: a note names the amendment of 2026-12-13 and the new form.

### Rejected findings

- `hooks/views.tsx:1300` (LOW 70): `capPartOf` admits `{part: null, isPast: true}`; deferred, pre-existing and outside this change's scope, listed as a follow-up.
- `hooks/register.tsx:1181` (LOW 40, below the floor): `isSameFigures` still compares the model's context window; deferred, the text stays the same, listed as a follow-up.
- `tests/views.test.tsx:1833` (LOW 30, below the floor): the property's `!/window/` check is implied by its other checks; rejected, it states the user's rule in the test's own words.

After the fixes: `tsc` against the engine 2.1.346 declarations exit 0;
`claude plugin test shipgate-hud` 1251 pass, 0 fail; `claude plugin validate shipgate-hud`
passed; `test_release.py`, `test_hud_contract.py` and the astrolabe suite OK.
