---
type: worklog
title: "Worklog: A retro that counts the journals and proposes from the counts"
created: 2026-12-08
updated: 2026-12-08
tags:
  - worklog
  - shipgate
  - journal
status: review
prd: "./retro.md"
issue: "#35 (https://github.com/worm2fed/pandora/issues/35); tracked in #37"
related:
  - ../adr/0048-the-retro-counts-in-a-command-and-proposes-in-a-user-only-skill.md
  - ../adr/0049-a-retro-reads-other-journals-by-path-as-counts-only.md
  - ../adr/0050-a-retro-records-no-event-and-its-trend-is-a-recount.md
---

# Worklog: A retro that counts the journals and proposes from the counts

> Design and build plan companion to `./retro.md`.

---

# Measurement

Taken on 2026-12-08, before the design. This repository's journal, read-only (`mode=ro`).
0 USD. The three counts scripts of 2026-12-07 were read, not run; they are kept outside the
repository. A replay script with a `--since` and an `--until` bound (the union of the three
scripts, kept outside the repository) gave every count below.

## What the three scripts share

The batch 5 script has 213 lines, the gate review script 522, the go-count script 63: 798
lines in one day.

| Part | In two or three scripts | In the plugin today |
| --- | --- | --- |
| Read-only open, `mode=ro` then `immutable=1` | 2 of 3 (the third: `mode=ro` only) | `_links_open_ro` (`_journal/links.py:541`), `_open_ro` (`_codegraph.py:724`) |
| Load every event, parse `data`, split the actor role | 3 | `store.read_events`, `sessions._actor_role` |
| Streams as labels s1, s2, never a name or row text | 3 | none |
| A `--since` window | 2 | `stats --since` |
| An `--until` bound | 0 | none |
| The go rule | 2, the same text | `approval._go_gate` (`approval.py:14`) with the actor check of `_user_go_events` (`approval.py:37`) |
| Review cycles to a `ready` | 2, the same text | none: `stats` counts verdict rows |
| Forced events; deviations with no kind; the observed share | 2 each | `stats`: the kinds and the observed share |
| User decisions after implement | 1 | none |
| Gos per stream; PR streams by security verdict | 2; 1 | `stats`: gos by marker only |
| Release bands, bespoke checks, a threshold per issue | 1 each | none |

## `stats` against the scripts, since 0.37.0 (2026-11-26 to 2026-12-07)

| Count | `stats` | Value |
| --- | --- | --- |
| Deviation kinds | yes | 75; no kind 11 (15%); 24 distinct kinds; no `cause` in 75 of 75 |
| Forced events | no | 0 |
| Gates that fired | no (`doctor` prints the last Stop-gate block) | Stop-gate blocks 2, waived 1, review-cap 0, contradicted 1; the command gate's refusals write no row |
| Review cycles | `rnd` counts verdict rows | 113 verdict rows; 50 closed cycles, 36 at the first verdict, 6 past two, longest 6, a third not-ready 4 |
| Review precision | no | fixed 506, rejected 112, deferred 76: 82% |
| Observed share | yes | 278 of 321 (87%); 1 contradicted; 8 with no field |
| User decisions after implement | no | all gates 106 of 148 (72%); go gates out 67 of 108 (62%); go, spend and close-out out 33 of 74 (45%) |
| Gos | by marker only | commit 2, publish 39; 1 pair of commit gos, 1 with no `task-done` between |
| PR streams | no | 26; builtin before `mr-opened` 25 (96%); briefed 10; no key 1 |

## The replay checks the scripts

Window 2026-11-22 to 2026-12-07. The gate review's script ran during 2026-12-07; the replay
reads to the end of that day.

| Count | The gate review note | The replay |
| --- | --- | --- |
| Deviations; no kind | 134; 35 | 135; 35 |
| Closed cycles; at the first verdict; past two; longest; a third not-ready | 69; 45; 9; 6; 6 | 72; 48; 9; 6; 6 |
| PR streams; builtin; briefed; no key | 37; 34; 19; 3 | 40; 37; 20; 3 |
| Commit gos; publish gos | 2; 53 | 2; 56 |

## What the counts carried

**2026-11-15, the audit.** This journal up to 2026-11-15 holds 1,507 events in 38 work
streams: 0 Stop-gate blocks; 52 of 152 verify runs with an exit code; user decisions after
implement 32 of 70 (46%); 6 of 46 review cycles past two; deviations with no kind 32 of 35,
with no cause 35 of 35; 0 forced events; 0 idle streams. Journal counts carried 7 of the
audit's 17 findings (#21, #22, #24 in part, #27, #31, #33, #34). This journal alone shows 5:
#22's forced events and #31's idle streams were in production journals only. The other 10
findings needed the transcripts (8), the eval baseline (1) or the plugin's files (1).

**2026-12-07, 17 items.**

| Class | Items | Count |
| --- | --- | --- |
| A standing count prints the deciding number | #33, #34, #42, #106's text rule, #106's build trigger, the observed-gate trigger, #79 | 7 |
| A query written for one issue | #30, #36, #67 | 3 |
| A count, then a person shaped the decision | #29, #54, #58 | 3 |
| Not in a journal | #32 (skill sizes), #48 (hook time) | 2 |
| The person decided beyond the count | #35, the `links` commands | 2 |

5 of the 17 rested on production counts: #34, #42, #58, #106 and the observed gate.

---

# Design

## Approach

Designed inline, with no architect fan. The user's answers and the lead's rulings fixed the
form (ADR 0048), the data (ADR 0049), the output and the record (ADR 0050). One approach
remains: a counting module beside `stats.py`, a subcommand, and a short skill. The core
trade-off: the command prints only counts that need no threshold, so every judgment sits in
the skill and with the user.

## Architecture

- **`shipgate/scripts/_journal/store.py`** gains the read-only open, moved from `links.py`:
  `open_read_only(path)` (`mode=ro`, then `mode=ro&immutable=1` when the open or its first
  read raises `OperationalError`) and `read_events_read_only(path)` (every event in `seq`
  order through that open, closed before it returns; `InfraError` when the file is missing or
  unreadable). `links.py` keeps `links_read_events` as a call into it, so its tests pass
  unchanged.
- **`shipgate/scripts/_journal/retro.py`**, new, in the layer after `stats` and before
  `doctor` (`_journal/__init__.py`; the build moved it there, see Deviations & notes). Every top-level name carries `retro_`, `_retro_` or `RETRO_`, or is a class or type alias that starts with `Retro`, beside `build_retro` and `render_retro`. It holds:
  - `retro_windows(since, until, today)`: the two windows of whole UTC days (FR-001, FR-002,
    FR-017).
  - `retro_counts(events, window)`: one dict of counts for one window, from the events
    written before the window's end (FR-003 to FR-012). Pure: no I/O.
  - `build_retro(project, others, since, until, today)`: per journal, the counts of both
    windows; it numbers the labels J1, J2 itself and reads each journal once (Review
    round 1, F6).
  - `render_retro(report)`: the text form.
- **`shipgate/scripts/_journal/cli.py`** gains `retro`: `--since`, `--until`, `--journal`
  (repeatable), `--json`, and the shared `--db`. J1 is the journal the usual resolution names
  (`--db` or the config).
- **`shipgate/skills/retro/SKILL.md`**, new, user-only (below).
- No hook, no vocabulary type, no `append` change, no setting.

## Data flow

```
journal.py retro --since S --until U [--journal P2 ...] [--json]
  → resolve J1's path (as stats does); J2.. from --journal, in order
  → for each journal: read_events_read_only(path)          # one read, read-only
      → retro_counts(events, previous window)
      → retro_counts(events, window)
  → render_retro(report) or json.dumps(report)               # labels and counts only
```

Nothing is written anywhere. The previous window and the window come from one list of
events.

## The counts (one window)

"In the window": the row's `ts` is on or after the window's first day and before the day
after its last day. "Work stream": `fold.is_work_stream`. Every count reads work streams
only, except `gates.stop_blocks`: the Stop hook writes `gate-blocked` on the tool's own
stream, so that count reads every stream (see Deviations & notes).

| Key | Count | Rule |
| --- | --- | --- |
| `events`, `work_streams`, `sessions` | header | rows in the window; work streams with a row in the window; `stats._counted_sessions` over those rows |
| `forced.total`, `forced.mr_opened`, `forced.by_type` | FR-004 | rows with a true `forced`; the type is a vocabulary name, so it prints |
| `deviations.total`, `.no_kind`, `.by_kind`, `.other_kinds`, `.other_rows` | FR-005 | `by_kind` holds only the kinds of ADR 0047's set in `vocab.py`; every other kind adds to `other_kinds` (distinct) and `other_rows` |
| `verify.rows`, `.recorded`, `.observed`, `.contradicted`, `.unobserved_by`, `.no_field` | FR-006 | as `stats` (`_observed_key`, the `UnobservedCause` values) |
| `decisions.<set>.before`, `.after` for `all`, `no_go`, `no_go_spend_close_out` | FR-007 | `gate-decision` rows with `raised_by` `user` or the actor role `user`, on streams with a `phase-entered` implement or a `task-done` before the window's end; before or after the first such row |
| `review.verdict_rows`, `.cycles`, `.first_verdict`, `.past_two`, `.longest`, `.third_not_ready`, `.open_runs` | FR-008 | per stream, the non-builtin `review-verdict` rows of the window, cut after each `ready` |
| `review.findings.{fixed,rejected,deferred,fixing}`, `review.precision`, `review.feedback` | FR-008 | the last state of each finding key per stream, from `review-verdict` and `review-disposition` rows of the window |
| `gates.stop_blocks`, `.gate_waived`, `.review_cap`, `.go_requests.{commit,publish}`, `.witnessed`, `.contradicted` | FR-009 | row counts |
| `go.gos.{commit,publish}`, `.streams_by_commit_gos.{0,1,2,3+}`, `.commit_go_pairs`, `.pairs_no_task_done`, `.unrequested` | FR-010 | a go is `_go_gate` with the actor role `user`; "no request" means no `go-requested` of the same gate since the stream's previous go |
| `pr.streams`, `.builtin`, `.briefed`, `.briefed_no_builtin`, `.no_key` | FR-011 | work streams with an `mr-opened` in the window; the `security_review.kind` of the verdicts before the first one |
| `streams.terminal`, `.dormant`, `.live` | FR-012 | `fold_stream` over each work stream's rows before the window's end, with `now` the window's end |

A share prints with its numerator and denominator ("278 of 321, 87%"), and as `null` in JSON
when the denominator is 0.

## API / contract changes

A new subcommand, additive. No breaking change.

```
journal.py [--db PATH] retro [--since YYYY-MM-DD] [--until YYYY-MM-DD]
                             [--journal PATH ...] [--json]
exit 0: counts printed · 1: a journal cannot be read (label and reason, no path)
2: a bad date, or --since after --until
```

The JSON form, one line:

```json
{"window": {"since": "2026-11-08", "until": "2026-12-07", "days": 30},
 "previous": {"since": "2026-10-09", "until": "2026-11-07", "days": 30},
 "journals": [{"label": "J1", "now": {"events": 0, "forced": {}, "...": {}},
               "previous": {"events": 0, "...": {}}}]}
```

The text form, one block per journal; each count prints with the previous window's value in
brackets:

```
J1 · 2026-11-08 to 2026-12-07 · previous 2026-10-09 to 2026-11-07
  events <n> (<n>) · work streams <n> (<n>) · sessions <n> (<n>)
  forced <n> (<n>) · forced mr-opened <n> (<n>)
  deviations <n> (<n>) · no kind <n> (<n>) · scope <n> (<n>) · ... · other kinds <n> in <n> rows (<n> in <n>)
  verify runs <n> (<n>) · observed <n> of <n>, <p>% (<n> of <n>, <p>%)
  ...
  user decisions after implement, go, spend and close-out out: <n> of <n>, <p>% (...)
```

The output names no issue of this repository: it runs in every project. The README's retro
section maps measures 1 to 3 of #37's definition of done to their lines.

## The skill `retro`

`skills/retro/SKILL.md`, frontmatter `name`, `description` and `disable-model-invocation:
true`, each one plain line (the `frontmatter` rule of `test_prose.py`). Started as
`/shipgate:retro [--since D] [--until D] [--journal PATH ...]`. Standing rules first (ADR
0041):

1. It acts on nothing: no edit, no issue opened or closed, no stream closed, no append, no
   network. It ends with its report.
2. Counts only: it never names another journal's path, and it never opens a journal or a
   transcript with any other tool.
3. Every proposal passes the follow-up bar or says where it waits.

Then its steps: run `journal.py retro --json` with the user's arguments; show the text form;
map the counts by the fixed table; write the proposals; name what the counts cannot show.

The fixed mapping, in the skill:

| Count | Signal | Kind of proposal | The bar asks |
| --- | --- | --- | --- |
| A gate with 0 fires in both windows (Stop-gate blocks, review-cap) | a component that never fired | a component to remove, or a test that proves it can fire | Does its silence hide a dead check? |
| `forced` above 0 | a gate went round | a rule for a hook, or a fix | Did the forced row let a wrong result through? |
| A plugin kind, or `other`, at 3 or more rows | a repeated deviation | a line for `CLAUDE.md`, a rule for a hook, or a skill to write | Does it give a wrong result or block a real flow? |
| The observed share below the previous window | a verify habit | a sentence in `verify`, or nothing | Only when a gate reads `observed` |
| `contradicted` above 0 | a pass claim that the run log denies | a fix | Yes: a wrong result |
| Measure 3 above the previous window | unknowns surface late | a `clarify` change or the `clarify_confirm` setting | Did a late decision rework a task? |
| `third_not_ready` above 0, or precision below the previous window | a review loop or noise | a review rule | Did a round fix nothing? |
| `deferred` findings | the store of follow-ups | one bar verdict per finding the user names | As the bar |
| 2 or more streams with 3 or more commit gos | the user is asked too often | a setting | Does it block a real flow? |
| `unrequested` gos above 0 | a go with no request | a check of the go record | Does a hand check explain it? |
| `briefed_no_builtin` or `no_key` above 0 | a security pass not on record | a rule for a hook | Was a pass owed? |
| `dormant` above 0 (J1) | streams to close | `sweep`, run by the user | Not a follow-up |

The bar, in the skill's words: a follow-up is built only when it gives a wrong result or
blocks a real flow; everything else waits on a list or closes unbuilt. A proposal's home is
one of: a new issue, an existing issue, the wait list, closed unbuilt, `sweep`.

## Reference implementation

- `stats.py` (`build_stats`, `render_stats`, `cmd_stats`): counts grouped per stream, a JSON
  form with `sort_keys`, a text table. Its signals: 4 commits, 25% fix rate, 14 days old.
- `links_read_events` (`links.py:560`) for the read-only read, with its tests
  `TestLinksJournalWithNoSideFiles` and `TestLinksJournalFallback`.
- `TestLinksImportCost` (`shipgate/tests/test_journal_links.py:1638`) for the import-cost
  test.
- `setup`'s frontmatter and `TestSkillDescriptions` (`test_prose.py:1428`) for the user-only
  skill.

## Risk ranking

`signals.py hotspots` over the existing files the plan changes (source: graph):
`shipgate/README.md` (churn top, fix mid), `shipgate/tests/test_prose.py` (churn top, fix
high), `scripts/_journal/cli.py` (churn top, fix low), `scripts/_journal/__init__.py` (churn
top, fix low), `scripts/_journal/links.py` (churn mid, fan-in mid). The `links.py` move runs
its existing read-only tests before and after (T002). `test_prose.py` changes one assertion
(T011), and its other tests pin the rest.

## Pre-mortem

- **A private name leaks into a public comment.** Every free-text field (stream, actor,
  session, kind, gate text, `note`, `decision`, `question`, a path) is a marker in the
  no-leak fixture (T005). A deviation kind prints only from the plugin's set.
- **A write to another project's journal.** Only `open_read_only` opens a journal in
  `retro.py`; a test mocks `sqlite3.connect` and checks every URI (T006). Known limit, as for
  `links` (ADR 0046): on SQLite builds other than macOS's, a `mode=ro` read can leave an empty
  `-wal` and a `-shm` file beside the journal. The file's bytes do not change.
- **A count definition drifts from the scripts.** SC-002 pins the counts of a closed window
  of this repository's journal (T014).
- **`links.py` is removed on 2026-12-22.** The read-only open lives in `store.py` (T002), and
  the retro's own tests cover it (T001).

## Security

The config names "anything that reads or writes outside the plugin's own directory" as a
security-sensitive area. `--journal` reads a file outside the project. The review runs its
security lens on the read path and the no-leak rule. No hook changes, so no hook-contract
question.

## CLAUDE.md / impact-map compliance

- Primary home: `shipgate/scripts/_journal/` and `shipgate/skills/retro/`.
- Python 3.9; `import _sandbox` first in the new test module (ADR 0044); a nested layout is
  not needed, because the command takes paths, not the working directory.
- A behaviour change: shipgate 0.55.0 in `shipgate/.claude-plugin/plugin.json` and
  `.claude-plugin/marketplace.json`; the tag after the merge.

---

# Build Plan

Tasks are ordered by dependency. Tests come first. `[P]` = independent of its siblings.

## Setup / foundations

- [x] T001 — Tests for the read-only open in `store.py`: a WAL journal with no side files is read; the fallback to `immutable=1` when `mode=ro` fails; no URI with `mode=rw` or `mode=rwc`; both opens failing raise `InfraError`; a missing file raises `InfraError` — file(s): `shipgate/tests/test_journal_retro.py` — done when: the tests fail for the missing function
- [x] T002 — Move `_links_open_ro` and the body of `links_read_events` into `store.py` as `open_read_only` and `read_events_read_only`; `links_read_events` calls them — file(s): `shipgate/scripts/_journal/store.py`, `shipgate/scripts/_journal/links.py` — done when: T001 passes, and `TestLinksJournalWithNoSideFiles` and `TestLinksJournalFallback` pass before and after the move

## Feature

- [x] T003 [P] — Tests for the windows: the default 30 days that end today; `--since` and `--until` include both days; the previous window of the same length; a row's `ts` on each boundary; a bad date and `--since` after `--until` exit 2 — file(s): `shipgate/tests/test_journal_retro.py` — done when: the tests fail first
- [x] T004 [P] — Tests for each section on one fixture journal with rows at fixed `ts` (a helper that inserts a row with a given `ts`, as `insert_legacy_row` does): header, forced, deviations (a plugin kind, an other kind, no kind), verify, the three decision sets, review cycles and findings, gates, gos, PR streams, lifecycles; each count of both windows — file(s): `shipgate/tests/test_journal_retro.py` — done when: the tests fail first
- [x] T005 [P] — Tests for several journals and the no-leak rule: J1 and two `--journal` files print as J1, J2, J3 in order, each with its own counts and no sum; marker strings in paths, stream names, actor labels, session ids, deviation kinds, `note`, `question`, `decision` and gate text appear 0 times in the text and the JSON output — file(s): `shipgate/tests/test_journal_retro.py` — done when: the tests fail first
- [x] T006 [P] — Tests for read-only: each journal's bytes are unchanged after a run, and beside it at most an empty `-wal` and a `-shm` appear; with `sqlite3.connect` mocked, every URI holds `mode=ro` or `immutable=1`; an unreadable `--journal` exits 1 with its label and no path; the read-only tests also pass on `/usr/bin/python3` — file(s): `shipgate/tests/test_journal_retro.py` — done when: the tests fail first
- [x] T007 [P] — Test for the JSON contract: one line, the keys `window`, `previous`, `journals`, and per journal `label`, `now`, `previous` with the keys of the Design's counts table; a share with a 0 denominator is `null` — file(s): `shipgate/tests/test_journal_retro.py` — done when: the test fails first
- [x] T008 [P] — Import-cost test: the top-level imports of `retro.py` are on an allow list of modules an earlier layer imports, as `TestLinksImportCost` checks `links.py`; every top-level name of `retro.py` starts with `retro_` or `_retro_` — file(s): `shipgate/tests/test_journal_retro.py` — done when: the test fails first
- [x] T009 — Write `retro.py`: `retro_windows`, `retro_counts`, `build_retro`, `render_retro`, per the Design — file(s): `shipgate/scripts/_journal/retro.py` — done when: T003, T004, T005, T007 and T008 pass
- [x] T010 — Wire the `retro` subcommand: the parser (`--since`, `--until`, `--journal`, `--json`, `--db`), `cmd_retro`, the command table, and `retro` in `_journal/__init__.py`'s import list and `_LAYERS`, after `links` — file(s): `shipgate/scripts/_journal/cli.py`, `shipgate/scripts/_journal/__init__.py` — done when: T006 passes and `journal.py retro --help` lists the flags
- [x] T011 — Test for the user-only skill: `retro` carries `disable-model-invocation: true` and is not in the listing; the listing stays at most 5,000 characters; the check that names `setup` as the only user-only skill names both; the size test covers `retro` (500 lines, 18,000 characters) — file(s): `shipgate/tests/test_prose.py` — done when: the test fails first for the missing skill
- [x] T012 — Write `skills/retro/SKILL.md`: standing rules first, the steps, the fixed mapping, the bar, the homes, what the counts cannot show — file(s): `shipgate/skills/retro/SKILL.md` — done when: T011 passes

## Polish

- [x] T013 — README: the `retro` command, its definitions (a review cycle, the three gate sets, the precision, `stats`' `rnd` is verdict rows), the lines that measures 1 to 3 of #37's definition of done read, and the skill; CHANGELOG 0.55.0; version 0.55.0 in both manifests — file(s): `shipgate/README.md`, `shipgate/CHANGELOG.md`, `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` — done when: the README's skill list names `retro`, and the two versions match
- [x] T014 — Run `journal.py retro --since 2026-11-22 --until 2026-12-07` on this repository's journal and compare with SC-002; run the full shipgate suite, and the retro tests on `/usr/bin/python3` — file(s): none — done when: the SC-002 counts match and the suite passes

## Traceability

- FR-001 → T003, T009
- FR-002 → T003, T004, T009
- FR-003 → T004, T009
- FR-004 → T004, T009
- FR-005 → T004, T005, T009
- FR-006 → T004, T009
- FR-007 → T004, T009
- FR-008 → T004, T009
- FR-009 → T004, T009
- FR-010 → T004, T009
- FR-011 → T004, T009
- FR-012 → T004, T009
- FR-013 → T005, T009, T010
- FR-014 → T005, T009
- FR-015 → T001, T002, T006, T010
- FR-016 → T007, T009
- FR-017 → T003, T010
- FR-018 → T011, T012
- FR-019 → T012
- FR-020 → T012
- FR-021 → T012
- FR-022 → T012
- FR-023 → T012
- FR-024 → T011, T012
- FR-025 → T013
- SC-001 → T004, T005
- SC-002 → T014
- SC-003 → T005
- SC-004 → T006
- SC-005 → T008
- SC-006 → T011
- SC-007 → no task: measured by the lead at the gate review of 2026-12-22
- SC-008 → no task: measured on the skill's first two real uses

Uncovered ids: 2 listed, 0 new task, 0 linked to a planned task, 2 with a reason.

## Deviations & notes (filled during implementation)

- 2026-12-08 — note: before the build, a counts-only replay (kept outside the repository)
  fixed the rule behind "non-builtin `review-verdict` rows". A verdict whose
  `security_review.kind` is `builtin` is not a row of a cycle: the scripts of 2026-12-07
  left these rows out, and the command does too. With the skip, the window 2026-11-22 to 2026-12-07 gives
  the SC-002 cycle counts: 72, 48, 9, 6, 6. Without it, the same rows give 122 closed cycles
  and 98 at the first verdict. The PR-stream counts read every `review-verdict` row of the
  stream before its first `mr-opened` in the window: 40, 37, 20, 3. In that window no PR
  stream has 0 verdicts before its `mr-opened`, so "no key" and "no verdict" do not differ.
- 2026-12-08 — note: how the skill is judged. It is user-only (`disable-model-invocation:
  true`), so it has no trigger to probe and no eval case (0 USD). It is judged by real use:
  at the gate review of 2026-12-22 (SC-007) and at the retro of #37's definition of done
  (SC-008). Each use is checked for a count, a bar verdict, a reason and a home per
  proposal, and for 0 edited files, 0 issues opened or closed and 0 journal rows, with
  `git status` and the journal after the run.

- 2026-12-08 — design-change: `retro` sits in the layer after `stats`, not after `links`.
  `test_links_sits_after_digest_and_before_cli` (`shipgate/tests/test_journal_links.py:154`)
  pins `cli` right after `links`, and the brief keeps the `links` tests unchanged. `retro`
  imports only `vocab`, `store`, `sessions`, `approval`, `fold` and `stats`, so the layer
  after `stats` holds every module it needs, and `retro` does not depend on `links`.
- 2026-12-08 — design-change: `gates.stop_blocks` reads every stream. The Stop hook writes
  `gate-blocked` on the tool's own stream (`shipgate/hooks/stop.py:133`), so a work-stream
  count is always 0, and the skill would then propose to remove a gate that fires. Every
  other count stays on work streams. The README says so.
- 2026-12-08 — note: `read_events_read_only(path, types=None)` returns the events and the
  highest `seq`, so `links_read_events` is one call into it. Its error messages, moved word
  for word, still name the path; `retro` never prints them and gives a fixed reason
  instead (`no journal file`, `cannot be read read-only`, `not a shipgate journal`).
- 2026-12-08 — note: the skill carries the Writing for people callout, and
  `test_prose.py`'s `SURFACES` lists it (ADR 0006: a skill that prescribes a report for a
  person carries it). It adds 0 characters to the listing.

## What changed

- `journal.py retro` prints the counts of a window and of the window before it, for the project's journal and for other journals named with `--journal`, as counts only.
- The output names no path, stream, session, actor or row text, so it is safe to paste into a public issue, and a bad journal file exits 1 with its label and a fixed reason.
- Every journal opens read-only (`mode=ro`, then `immutable=1`), and the retro records no event.
- `/shipgate:retro`, a skill only the user starts, turns the counts into proposals with a follow-up bar verdict and a home each, and changes nothing.

## Review round 1

The review fan ran four lenses through the `Workflow` tool: 39
findings, 37 after dedupe, 24 above the floor, 0 BLOCKER or HIGH, so no refuter ran. A
briefed security reviewer read the 17 changed files on the working tree and found one
MEDIUM at confidence 8. Verdict: not ready. The fix round takes the findings below.

- F1 MEDIUM `_journal/retro.py:402` — a SQLite file with a crafted schema or wrongly typed columns crashes the command, and the traceback prints row text and the plugin's install path (security reviewer F1, confidence 8; the fan's `retro.py:440` is the same defect in the count step).
- F2 MEDIUM `shipgate/CHANGELOG.md:38` — the 0.55.0 entry has no blank line before the v0.54.0 title.
- F3 MEDIUM `CLAUDE.md:68` — the root rule still names `_links_open_ro` in `links.py`, which the change moved to `open_read_only` in `store.py`.
- F4 MEDIUM `_journal/retro.py:393` — `_retro_read` returns two optionals, so a failed read with no reason is a legal value.
- F5 MEDIUM `_journal/retro.py:54` — `RETRO_LIFECYCLES` repeats `fold.Lifecycle` by hand.
- F6 MEDIUM `_journal/retro.py:418` — `build_retro` takes a free label from its caller, so a path could reach the output as a label; it numbers the labels itself now.
- F7 MEDIUM `_journal/retro.py:217` — the finding states repeat `FindingState` by hand, so a new state raises `KeyError`.
- F8 MEDIUM `_journal/cli.py:956` — `--journal` does not expand `~`, but `--db` does.
- F9 MEDIUM `docs/glossary.md:103` — the new terms have no glossary rows: retro, review cycle, precision, follow-up bar, wait list.
- F10 LOW `_journal/retro.py:48` — the gate-set words live in a second dict, and the go gates repeat `GoGate`.
- F11 LOW `tests/test_prose.py:1555` — `test_retro_fits_the_limit_with_no_budget` repeats the size check every skill already gets.
- F12 LOW `_journal/retro.py:128` — `_retro_security_kind` returns `Any`, not `SecurityReviewKind`.
- F13 LOW `prd/retro.worklog.md:10` — the worklog's status still says `designing`.
- F14 LOW `skills/retro/SKILL.md:113` — the skill sends proposals to "the wait list" but no shipped text says what it is (promoted from below the floor).
- F15 LOW `_journal/cli.py:950` — a project with no readable journal cannot count other journals; the README now says that J1 must be readable.

### Rejected findings

- `_journal/links.py:541` (LOW 60): `links_read_events` as a one-line call into `store` is the logged choice of T002, which keeps the links tests unchanged; the `_codegraph._open_ro` twin is older than this change and stays out of scope.
- `skills/retro/SKILL.md:?` (LOW 60): an `allowed-tools` line pre-approves tools and does not restrict them, so it cannot enforce the "acts on nothing" rule (security reviewer N4).
- `_journal/store.py:201` (LOW 60): the empty `-wal` and the `-shm` file beside a journal after a `mode=ro` read is the known limit of ADR 0046 and SC-004; the file's bytes do not change (security reviewer N3).
- `_journal/retro.py:75` (MEDIUM 85): deferred. A window as a NamedTuple of dates is cleaner, but the dict is the JSON contract T007 pins; a follow-up waits on the list.
- `_journal/retro.py:347` (MEDIUM 80): deferred. TypedDicts for the report match no other `journal.py` report (`stats` is `Dict[str, Any]` too); the JSON test pins every key at run time.
- `_journal/retro.py:164` (MEDIUM 80): deferred. One verify tally shared with `stats` changes `stats.py`, which this change does not touch; `retro` already reuses `_observed_key`.
- `_journal/retro.py:403` (MEDIUM 65): deferred. A closed failure reason on `store`'s error changes the `InfraError` that `links` raises; after F1 every failure maps to a fixed reason anyway.
- `_journal/store.py:220` (LOW 60): deferred. A bare `str` passes as `types`; the hole is older than this change (the `links` signature had it).


## Review round 2

One reviewer carried every lens, shape included, over the whole working tree (no commit
between rounds). It confirmed F1 to F15 fixed, each on a line or a test: F1 by
`TestRetroCraftedJournal` (five crafted files and a symlink loop, on `python3` and on
`/usr/bin/python3`), and its own probes (JSON 200,000 levels deep, a NULL `seq`, a NULL
`stream`) exited 1 with a fixed reason and no leak. No BLOCKER or HIGH. The fixes broke
nothing it could find.

- F16 MEDIUM `prd/retro.worklog.md:321` — T014 was open: the fixed command had not run on this repository's journal against SC-002.
- F17 LOW `shipgate/CHANGELOG.md:27` — "no change to what `links` does" was not exact: the shared read now maps a `ValueError` or `TypeError` to `InfraError`.
- F18 LOW `prd/retro.worklog.md:125` — the Design section still showed the round-1 `build_retro` signature and the old name rule.
- F19 LOW `shipgate/README.md:303` — the README read as if only J1 stops the output; any journal that cannot be read stops every block.

### Rejected findings

- `_journal/retro.py:427` (LOW 90): deferred. A file whose `events` is a view over an endless recursive CTE makes the read hang; it leaks nothing, the user names the file, and a hang is the denial-of-service class the security criteria leave out. A check that `events` is a table in `read_events_read_only` waits on the list; it changes `links` too.
- `_journal/retro.py:466` (LOW 55): deferred. A bug in a count helper now prints `not a shipgate journal`, not a traceback. The reviewer found no row the append checks allow that makes a helper raise; a separate reason, `cannot be counted`, waits on the list.
- `_journal/retro.py:72` (LOW 70): deferred. The three reason constants unpack `get_args(RetroReason)` by position; the subprocess tests check each reason's text, so a reorder fails them.
