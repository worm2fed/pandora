---
type: prd
title: "PRD: A retro that counts the journals and proposes from the counts"
created: 2026-12-08
updated: 2026-12-08
tags:
  - prd
  - shipgate
  - journal
status: clarified
issue: "#35 (https://github.com/worm2fed/pandora/issues/35); tracked in #37"
worklog: "./retro.worklog.md"
related:
  - ../research/2026-12-07-batch5-triage.md
  - ../research/2026-12-07-gate-review-prep.md
  - ../research/2026-11-15-agent-harness-audit.md
  - ../adr/0048-the-retro-counts-in-a-command-and-proposes-in-a-user-only-skill.md
  - ../adr/0049-a-retro-reads-other-journals-by-path-as-counts-only.md
  - ../adr/0050-a-retro-records-no-event-and-its-trend-is-a-recount.md
  - ../adr/0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md
  - ../adr/0046-the-artifact-graph-is-built-per-call-and-never-stored.md
---

# PRD: A retro that counts the journals and proposes from the counts

> `journal.py retro` prints the counts of one window and the window before it, for the
> project's journal and for other journals named by path, as counts only. A user-only skill,
> `/shipgate:retro`, turns those counts into proposals and applies #37's follow-up bar to
> each. Neither one changes anything on its own.

## Problem

Nothing reads the journal back. On 2026-12-07 the lead decided 17 items of #37 (the batch 5
triage, the analysis of the observed share and the December gate review). To get the
numbers, the lead wrote three counts-only scripts by hand in one day: 798 lines. They ran on
this repository's journal and on three production journals.

The three scripts count the same things: forced events, deviation kinds, the observed share,
user decisions after implement, review cycles, repeated gos and PR streams by security
verdict. `journal.py stats` prints 2 of those 7 today: the deviation kinds and the observed
share. Its `rnd` column counts verdict rows, not rounds: 113 verdict rows since 0.37.0 are 50
review cycles.

The counts carry part of a decision, not all of it. A replay of 2026-12-07 on this
repository's journal (the worklog's **Measurement** section holds every count):

- A standing count printed the deciding number for 7 of the 17 items. A query written for one
  issue printed it for 3 more.
- A person shaped the rule or overruled the count in 5 items. 2 items needed a measure that is
  in no journal.
- 5 of the 17 decisions rested on production counts. One journal alone does not replace the
  scripts.

#37's definition of done asks for a retro over one month of journals with four measures. One
command can print three of them. The fourth, the median maximum context of a flow session, is
in no journal yet. The user chose in #85 that a shipgate hook records it in the journal.

## Goals & non-goals

**Goals**

- One read-only command prints every count that the 7 standing-count decisions of 2026-12-07
  used, for one window and the window before it, over several journals.
- The output of the command is safe to paste into a public issue: counts, labels and dates
  only.
- A skill that only the user starts turns the counts into proposals. Each proposal says
  whether it passes #37's follow-up bar, why, and where it goes.
- Three of the four measures of #37's definition of done come from one command call.

**Non-goals**

- No read of the transcripts. Repeated asks and corrections stay out of v1.
- No section for measure 4 (the maximum context of a flow session). The command gains that
  section when #85's hook record exists in the journal. This change does not build it.
- No new event type. No `retro-done` (ADR 0050).
- No schedule. The retro runs when the user starts it.
- No release bands, no per-stream lines, no checks written for one issue (the planted-journal
  shapes of #67, the restore words of #30, the compound-call lexer), no per-issue thresholds
  or triggers.
- No count of the worklogs' `Uncovered ids:` lines: that line is in files, not in the journal.
- No skill that the model loads on its own, and no eval case.

## Users & stories

- As the maintainer at a gate review, I want one command over four journals so that I do not
  write a counts script for each review.
- As the maintainer at #37's definition-of-done retro, I want the three journal measures with
  the month before beside them so that I see the change.
- As the maintainer, I want to paste the command's output into a public issue comment without
  a leak of a private project's names.
- As the maintainer, I want the counts turned into proposals that already apply the follow-up
  bar, so that a retro does not add to the list of follow-ups by default.

## Functional requirements

**The command `journal.py retro`**

- **FR-001** — `journal.py retro` prints counts over a window of whole UTC days. `--since DATE`
  and `--until DATE` take `YYYY-MM-DD` and include both days. With no `--until`, the window
  ends today. With no `--since`, it starts 29 days before `--until`, so it covers 30 days.
- **FR-002** — Beside each count it prints the same count over the previous window: the same
  number of days, ending the day before `--since`. Each count of a window reads only the
  journal's rows written before the end of that window.
- **FR-003** — The header of each journal: its label, the window's dates, the events in the
  window, the work streams with an event in the window, and the sessions that wrote them.
- **FR-004** — Forced events: the events in the window that carry `forced`, by type, with the
  forced `mr-opened` events as their own count (measure 1 of #37's definition of done).
- **FR-005** — Deviations on work streams: the total, the share with no kind, and the count
  per kind for the kinds the plugin itself names (ADR 0047). Every other kind is free text, so
  it counts only as one number of distinct kinds and one number of rows.
- **FR-006** — Verify runs: the rows, the observed rows of the rows that record the field and
  their share (measure 2), the contradicted rows, the not-observed rows by cause, and the rows
  with no `observed` field.
- **FR-007** — User decisions on the streams that reached implement: the decisions before and
  after implement started, in three gate sets: all gates; the go gates (commit, publish) left
  out; the go, spend and close-out gates left out. The README names the third set as the one
  that measure 3 of #37's definition of done reads; the output itself names no issue.
- **FR-008** — Review: the closed review cycles, the cycles that ended at the first verdict,
  the cycles past two verdicts, the longest cycle, the runs with a third not-ready verdict, the
  open runs. Then the findings by their last state (fixed, rejected, deferred, fixing), the
  precision (fixed over fixed and rejected) and the `review-feedback` rows.
- **FR-009** — Gates that fired: the Stop-gate blocks, the `gate-waived` deviations, the
  review-cap decisions, the go requests per gate, the witnessed replies and the contradicted
  verify runs.
- **FR-010** — Repeated gos: the gos per gate; the work streams by their count of commit gos
  (0, 1, 2, 3 or more); the pairs of consecutive commit gos, and of them the pairs with no
  `task-done` between; the gos with no request before them.
- **FR-011** — PR streams: the work streams with an `mr-opened` in the window; of them, those
  with a builtin security verdict before the first `mr-opened`, those with a briefed one, those
  with a briefed one and no builtin one, and those with no `security_review` key.
- **FR-012** — Streams at the end of the window: the work streams by lifecycle (terminal,
  dormant, live), as the status brief folds them.
- **FR-013** — `--journal PATH`, given once or more, adds another journal. The project's
  journal is J1. The others are J2, J3 and so on, in the order given. Each journal prints as
  its own block with the same sections. There is no sum across journals.
- **FR-014** — The output, as text and as JSON, holds counts, labels, dates, the command's own
  words and the names the plugin itself defines (the deviation kinds of FR-005, the gates, the
  causes of a not-observed run) only. It never holds a path, a stream name, a session id,
  an actor label or any text from a row. This holds for every journal, J1 included.
- **FR-015** — The command never writes to a journal. It opens each one with `mode=ro` and
  falls back to `immutable=1` when that open or its first read fails. A journal it cannot read
  makes it exit 1 with the journal's label and the reason, and no path.
- **FR-016** — `--json` prints one JSON object on one line: the windows, and per journal label
  the counts of both windows under stable keys.
- **FR-017** — A date that is not `YYYY-MM-DD`, or a `--since` after `--until`, makes the
  command exit 2 with a usage message.

**The skill `retro`**

- **FR-018** — A skill `retro` that only the user starts (`/shipgate:retro`). It carries
  `disable-model-invocation: true`, as `setup` does, so the model's skill listing does not
  include it.
- **FR-019** — The skill runs `journal.py retro --json` with the user's window and journals,
  and shows the counts with the previous window.
- **FR-020** — The skill turns counts into proposals by a fixed mapping from a count to a kind
  of proposal: a skill to write, a line for `CLAUDE.md`, a rule for a hook, a setting, a
  component to remove, streams to close.
- **FR-021** — Each proposal names: the count and its previous value; the kind; whether it
  passes #37's follow-up bar (it gives a wrong result or blocks a real flow); the reason in one
  sentence; and where it goes (a new issue, an existing issue, the wait list, closed unbuilt,
  or `sweep`).
- **FR-022** — The skill never edits a file, opens or closes an issue, closes a stream,
  appends to a journal or calls the network on its own. It ends with its report. The user
  acts on a proposal in a later message.
- **FR-023** — The skill names what the counts cannot show: repeated asks and corrections (no
  transcript is read), and measure 4 until the journal records it.
- **FR-024** — The skill's body puts its standing rules first, and it is at most 500 lines and
  18,000 characters (ADR 0041).
- **FR-025** — The plugin README documents the command, its definitions (a review cycle, the
  three gate sets, the precision) and the skill.

## Success criteria

- **SC-001** — On fixture journals, each count of FR-003 to FR-013 equals the value the fixture
  fixes, in the text and in the JSON output.
- **SC-002** — On this repository's journal, for the window 2026-11-22 to 2026-12-07, the
  command prints: 135 deviations, 35 with no kind; 72 closed review cycles, 48 at the first
  verdict, 9 past two verdicts, a longest cycle of 6, 6 with a third not-ready verdict; 40 PR
  streams, 37 with a builtin verdict, 20 with a briefed verdict, 3 with no key; 2 commit gos
  and 56 publish gos. These are the counts of the replay in the worklog. A closed window keeps
  its counts, because the journal is append-only.
- **SC-003** — With two fixture journals whose paths, stream names, session ids, actor labels
  and row texts hold unique marker strings, no marker appears in the text or the JSON output:
  0 hits.
- **SC-004** — After a run, each journal file's bytes are unchanged. Beside it, at most an
  empty `-wal` file and a `-shm` file appear. Every connection the command opens uses
  `mode=ro` or `immutable=1`, never `mode=rw` or `mode=rwc`. The test also passes on
  `/usr/bin/python3`.
- **SC-005** — The command's module imports at its top only modules that an earlier module of
  the journal package already imports.
- **SC-006** — The model's skill listing is unchanged: 11 descriptions, 4,814 characters. The
  `retro` skill is not in it. Its body is at most 500 lines and 18,000 characters.
- **SC-007** — At the gate review of 2026-12-22, every count that the 7 standing-count
  decisions of 2026-12-07 used comes from `journal.py retro` calls over the four journals, and
  no counts script is written for it. Measured by the lead at that review.
- **SC-008** — In its first two real uses (the gate review of 2026-12-22 and #37's
  definition-of-done retro), each proposal of the skill states its count, its bar verdict, its
  reason and its home. The run edits 0 files, opens or closes 0 issues and writes 0 journal
  rows (checked with `git status` and the journal after the run).

## Constraints & assumptions

- Python 3.9: no `match`, no runtime `X | Y`.
- Every `journal.py` call imports every module of `_journal/`, the hooks' calls included. So
  the new module imports at its top only what an earlier module imports, and it loads the rest
  on first use (root `CLAUDE.md`).
- `journal.py` copies the top-level names of every module into one namespace, and a later
  module wins (`_journal/__init__.py`, `names()`). The new module's names carry a `retro_`
  prefix, as `links.py` uses `links_`.
- No hook changes. This is a behaviour change of the plugin: a minor version, 0.55.0, in
  `shipgate/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`, and a tag.
- The repo is public: no private name, path or count other than counts and sizes, in any file
  of this change, its tests and fixtures included.
- `links.py` is experimental, and the gate review of 2026-12-22 may remove its commands. The
  read-only open that the retro needs must not depend on `links.py`.

## Assumptions (executive)

- [behaviour] [source: #37's definition of done, "a retro over one month of journals"] What window does the command take with no dates? → the 30 days that end today, in whole UTC days — one month, as the definition of done counts it
- [behaviour] [source: #35's comment of 2026-12-07, a table of counts posted to a public issue] Does J1, the project's own journal, print stream names? → no: counts only in every journal, J1 included — the output goes into public issue comments, and one rule for every journal is simpler to test
- [behaviour] [source: the gate review note's table "Production counts used", one column per journal] One block per journal, or a sum across journals? → one block per journal and no sum — the observed-gate trigger of 2026-12-22 reads each journal apart
- [behaviour] [source: the lead's message of 2026-12-08, "the skill never ... on its own"] Does the skill end with a question dialog? → no: it ends with its report, and the user acts in a later message — a dialog would ask for an act the skill may not take
- [behaviour] [source: `cli.py` `_add_db_flag`, where `--db` already names the project's journal] What flag adds another journal? → `--journal PATH`, given once per journal — `--db` keeps its meaning
- [domain] [source: `approval.py:14`, `_go_gate`; `approval.py:37`, `_user_go_events`] What is a go? → `_go_gate` on a row whose actor role is `user`, the rule the command gate reads — `stats` counts `_go_gate` rows without the role check, so its go counts can be higher
- [domain] [source: `prod-batch5-counts.py` and `gate-review-counts.py` of 2026-12-07; the triage note's Method] What is a review cycle? → the non-builtin `review-verdict` rows of one stream, up to and including a `ready`; a run with no `ready` yet is an open run
- [domain] [source: `fold.py:93`, `stream_lifecycle`; `vocab.py:534`, `DORMANT_DAYS = 7`] When is a stream idle? → the status brief's lifecycle at the window's end: terminal, dormant (7 days or more since its last event) or live
- [technical] [source: `links.py:541`, `_links_open_ro`; ADR 0046] Where does the read-only open live? → it moves into `store.py`, and `links.py` calls it there — the retro must not depend on an experimental module
- [technical] [source: `shipgate/evals/README.md`, the cost table; the lead's message of 2026-12-08] How is the skill proven? → by its first two real uses, with no eval case and no trigger probe — a user-only skill has no trigger to probe

## Open questions

None. The user decided forks 1 and 2 and the start of the build on 2026-12-08. The lead ruled
forks 3 to 5 and the definition of measure 3, open to the user's veto.
