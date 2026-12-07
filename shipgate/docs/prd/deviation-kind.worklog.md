---
type: worklog
title: "Worklog: A deviation names its kind, and no new commit go while one is in force"
created: 2026-12-07
updated: 2026-12-07
tags:
  - worklog
  - shipgate
status: built
issue: "#34 (shrunk) and #106 (the text rule); tracked in #37"
related:
  - "../adr/0047-a-deviation-names-its-kind.md"
  - "../adr/0011-a-map-without-signals-records-its-own-deviation.md"
  - "../adr/0023-the-users-go-is-recorded-where-the-user-answers.md"
  - "./commit-go-scope.md"
---

# Worklog: A deviation names its kind, and no new commit go while one is in force

> Two small changes that the user decided at the early gate review of #37 on 2026-12-07,
> shipgate 0.54.0. No PRD. The flow skipped clarify: each issue's comments and the gate
> review hold the decision. Explore ran as one inline caller search (below), with no
> explorer fan. The design is this worklog and ADR 0047.

## Part A: a deviation needs a `kind` (#34, shrunk)

`journal.py append` refuses a `deviation` with no `kind`. It writes nothing. The refusal
names the kinds that the plugin itself uses and says that any other short slug is accepted.
The session sends the row again with a kind.

Evidence (counts only): deviations with no `kind` are 26% in this repository's journal and
17%, 67% and 0% in three production journals since 2026-11-22. None carries a `cause`.

### The rule

- `kind` is required on `deviation`. Its value is a string that is not empty after
  trimming. The journal stores it trimmed.
- The set stays open. `journal.py vocab --shape deviation` prints the plugin's own kinds
  under `open_values`, and any other short slug is accepted. One production journal holds
  30 distinct other kinds.
- `--force` does not waive the rule. It is a payload check, like the shape, the location
  keys and the waiver reason: a forced row must still be readable by `stats` and the digest.
- A stored row with no kind stays readable. No read path checks the shape again: `status`,
  `digest`, `handoff`, `stats`, `position` and the HUD's decode read it as before.
- In `append --batch`, a refused line stops the batch as today. The lines before it landed,
  and the error names the refused line.

The plugin's own kinds: `scope`, `plan-change`, `design-change`, `record-correction`,
`report-to`, `branch-moved`, `workflow-fallback`, `workflow-script-inline`, `style-missing`,
`gate-waived`, `screens-waived`, `signals-missing`.

### Callers: every place that writes or tells a session to write a `deviation`

Line numbers are those at the branch point, before this change.

Journal code and hooks (each passes a kind already; no change):

- `scripts/_journal/append.py:130` — `_auto_deviation` writes `signals-missing` (ADR 0011).
- `scripts/_journal/check.py:236` — the Stop gate's waiver command carries `gate-waived`.
- `scripts/_journal/gates.py:135` — the screens waiver command carries `screens-waived`.
- `scripts/_journal/handoff.py:286` — names "a screens-waived deviation" in words; the
  command is the one of `gates.py:135`.
- `hooks/stop.py:79` — prints `check.py`'s `gate-waived` command. No shipgate hook appends a
  deviation: the hooks append `artifact-written`, `gate-blocked` and `session-started` only.
- The close-out and the sweep (`closeout.py`) append no deviation.
- `scripts/lean_config.py:277-278` — old config-template lines that `setup` recognises; no
  writer.

Skill and reference text with no kind in its example (fixed in this change):

- `skills/feature/SKILL.md:104` — the `report_to` deviation: `kind: report-to`.
- `skills/feature/SKILL.md:265` — the resolution of a missing event: `kind: record-correction`.
- `skills/implement/SKILL.md:153` — a reviewed signature changes: `kind: design-change`.
- `skills/implement/SKILL.md:187` — a divergence: `{note, kind}`, with the plugin's kinds.
- `skills/workspace/SKILL.md:124` — a moved branch: `kind: branch-moved`.
- `skills/design/SKILL.md:204` — the user vetoes the design: `kind: design-change`.
- `skills/clarify/SKILL.md:192` — a change after `design-committed`: `kind: scope`.
- `skills/review/references/workflow-path.md:114`, `skills/review/references/record.md:119`
  and `skills/feature/references/explore-workflow.md:40` — the fallback from the `Workflow`
  tool: `kind: workflow-fallback`.

Already with a kind: `model-tiers/SKILL.md:213` (`style-missing`), `implement/SKILL.md:174`
(`style-missing`), `feature/SKILL.md:141` (`gate-waived`), `route-and-map/SKILL.md:182`
(`signals-missing`), `verify/SKILL.md:67` (`screens-waived`), `workflow-path.md:20` and
`explore-workflow.md:18` (`workflow-script-inline`).

shipgate-hud: `hooks/register.tsx:1158-1170` (`vetoText`) tells the session to "record a
deviation event" with no kind. The HUD appends nothing itself. The session's first append
is refused, and the refusal lets it recover in one retry. The lead ruled (open to the
user's veto): no HUD edit here; the follow-up is listed in #37 for the HUD release with
#58. The HUD's decode reads only `signals-missing` deviations (`trace.signals_missing`).

Eval fixtures: none appends a `deviation` event. The fixtures and graders of cases 45, 46,
48, 58 and 70 name a worklog deviation in prose only.

Tests: about 60 appends in the shipgate suite use a kind-less `deviation` as a generic
event. Each gets a kind. The legacy-row helpers (`insert_legacy_row`) stay kind-less on
purpose.

## Part B: ask no new commit go while one is in force (#106, the text rule)

A commit go lasts until the stream's next `task-done` (`approval.py`, `_user_go_events`).
The command gate already passes every commit in that window. In production, 55 of 96
commit gos were asked while an earlier go was still in force: the skill text said to
record a `go-requested` and ask before a commit, with no word on a go in force.

The change: while a commit go is in force, the flow commits the next group with no new go
request and no question. It knows that one is in force when `journal.py position --json`
(or `status --json`) shows `go.commit.kind` as `authorized` on the stream. A pass of the
command gate alone is no go: the gate also passes where it does not run (review round 1). The next `task-done` ends the go, so the next group after it asks again. The
publish go does not change. "Every new question needs a new go request" stays true: the
rule removes the question, it does not let a question run without a request.

The cost, as the user heard it: inside one `task-done` window, the user no longer sees each
later commit group before it lands.

The build-scope go of #106 is not built here: no `commit_go` setting, no `scope` key, no
change to `approval.py`. ADR 0023 amendment B stays `proposed`.

## How it is judged

No paid eval. No case of the `kept` and `guards` sets appends a `deviation` or names a
commit go. Real flows judge both parts on both session models: the share of deviations
with no kind goes to 0 by construction, and the count of consecutive commit-go pairs with 0
`task-done` between them should drop.

## Build Plan

- [x] T001 — Tests first, red before: the refusal (missing, blank, not a string), the
  `--force` case, the batch line, the trimmed store, the `vocab --shape` output, a legacy
  kind-less row read by `status`, `digest`, `handoff`, `stats` and `position`.
- [x] T002 — The rule in `vocab.py` and `shapes.py`; a kind on every test append that needs
  one.
- [x] T003 — Prose pins for both parts in `tests/test_prose.py`, red before the edit.
- [x] T004 — Skill and reference texts of part A; the README and the glossary; ADR 0047.
- [x] T005 — Part B: `implement/SKILL.md` **Committing**, `review/references/record.md`
  **The user's go**, `feature/references/epic-mode.md`, the README, the glossary; the
  commit-go-scope PRD (FR-002, FR-011, a dated note); a one-line note on ADR 0023
  amendment B.
- [x] T006 — Version 0.54.0 in both manifests, and the CHANGELOG entry.
- [x] T007 — Review round 1, code: the kind constants defined once, `open_values` implies a
  required key, one refusal names every missing key, "This event was not written".
- [x] T008 — Review round 1, text: a pass of the command gate alone is no go; the
  `open_values` wording; ADR 0023 `updated:`; the exception sentence in `record.md`; the
  rewrapped lines; the worklog's line note.

## Deviations & notes (filled during implementation)

- 2026-12-07 — The text rule of #106 ships ahead of the build-scope go, with the counts of
  part B. The build-scope go waits for the December gate review.
- 2026-12-07 — The lead added one docstring fix: `scripts/_journal/links.py` said "Nothing in
  the plugin calls it", false since 0.53.0. It now says that `design` calls `uncovered` and
  that nothing else in the plugin calls the command. No code changes.
- 2026-12-07 — ADR: no ADR defines the event shapes, so part A gets a short new ADR (0047),
  not an amendment line. ADR 0023 amendment B stays `proposed`; it gains a one-line note
  under its Context, because "asks once per group" no longer holds inside one `task-done`
  window.
- 2026-12-07 — Sizes: `feature` stays at its budget (22,342 of 22,343 characters) after two
  cuts in its recording rules: "For exactly this reason, the journal refuses" became "So the
  journal refuses", and "costs one Bash call rather than three" became "costs one Bash
  call". `design` grows by 7 characters to 17,986 of 18,000, with no cut.

## What changed

- `journal.py append` refuses a `deviation` with no `kind`, writes nothing, and names the plugin's kinds; any other short slug is accepted.
- `vocab --shape deviation` lists the plugin's kinds under `open_values`; `--force` does not waive the rule; old rows stay readable.
- Every skill sentence that shows a deviation shows its kind.
- While a commit go is in force, the flow commits the next group with no new go request and no question; the next `task-done` ends the go.
- The `links.py` docstring says that `design` calls `uncovered` since 0.53.0.

## Review round 1

Workflow review, 3 lenses (correctness, conventions and design, shape), `verify: high-only`,
plus one briefed security reviewer, which read 36 of 36 files and found nothing. Counts: 18
found, 17 after dedupe, 11 candidates, 2 refuters, 11 survivors, 0 killed, 6 below the
floor. Fixed in this round:

- F1 HIGH `skills/implement/SKILL.md:218` — "Or when the command gate passes the commit" counted a gate pass as a go, but the gate also passes where it does not run; the test is now `go.commit.kind` as `authorized` on the stream, and a gate pass alone is no go.
- F2 MEDIUM `scripts/_journal/vocab.py:240` — `DEVIATION_KINDS` repeated three kinds that had named constants; the constants moved above `EVENT_SHAPES`, `STYLE_MISSING_KIND` is new, and `digest.py` uses it.
- F3 MEDIUM `scripts/_journal/vocab.py:125` — The comment, the ADR and the worklog said `open_values` validates nothing; they now say that the key is required and its listed values are advice.
- F4 MEDIUM `scripts/_journal/shapes.py:98` — `open_values` did nothing for a key not listed in `required`; every `open_values` key is now checked, and a test pins that each one is required and a string.
- F5 LOW `scripts/_journal/shapes.py:78` — A deviation with neither note nor kind took two retries; the refusal now names every other missing required key.
- F6 LOW `docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md:5` — The front matter's `updated:` was stale; it is now 2026-12-07.
- F7 LOW `scripts/_journal/vocab.py:235` — `open_values` took a mutable list; it is now a tuple.
- F8 LOW `skills/implement/SKILL.md:191` — Edited lines ran past the wrap width; implement, workspace and epic-mode are rewrapped.
- F9 MEDIUM `scripts/_journal/shapes.py:112` — "Nothing was written" was wrong inside a batch, where earlier lines landed; it now says "This event was not written".
- F10 LOW `skills/review/references/record.md:134` — The new rule did not say that it is the exception; it now does.
- F11 LOW `docs/prd/deviation-kind.worklog.md:53` — The caller list's line numbers are those of the branch point; the worklog now says so.
- F12 LOW `docs/prd/deviation-kind.worklog.md:9` — The status said building; it is now built.

### Rejected findings

- `scripts/_journal/shapes.py:100` (MEDIUM 75): A slug format and a length cap for `kind`; the user's rule is a string that is not blank after trimming, and a format check could refuse real kinds of the 30 unseen ones in a production journal.
- `scripts/_journal/shapes.py:103` (LOW 60): A length cap and no inner whitespace for `kind`; the same ruling as the slug format, kept as a follow-up if `stats` shows prose kinds.
- `skills/review/references/security-review.md:26` (MEDIUM 55): "On a new commit go" for the fix after the built-in run; the fix round records a `task-done`, which ends the earlier go, so a new go is right.
- `scripts/_journal/shapes.py:85` (LOW 55): `check_open_values` takes `Dict[str, Any]` and not `EventShape`; it matches `_validate_shape`, which every shape check uses.
