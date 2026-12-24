---
type: prd
title: "PRD: The artifact graph, a time-boxed spike"
created: 2026-12-04
updated: 2026-12-24
tags:
  - prd
  - shipgate
status: clarified
issue: "#113 (shipgate); tracked in #37"
worklog: "./artifact-graph.worklog.md"
related:
  - "./remove-links-commands.worklog.md"
  - "../research/2026-12-04-relatedb-knowledge-layer.md"
  - "../adr/0001-sqlite-flow-journal.md"
  - "../adr/0004-code-signals-on-demand-stdlib-script.md"
  - "../adr/0027-journal-py-is-an-entry-point-over-a-package.md"
  - "../adr/0046-the-artifact-graph-is-built-per-call-and-never-stored.md"
---

# PRD: The artifact graph, a time-boxed spike

> One read-only command reads the links that the PRDs, the ADRs, the worklogs and the
> journal already hold. It answers three named questions and prints a neutral export. The
> spike measures whether that pays, and it has a stop rule.

## Problem

shipgate's documents hold links: a PRD defines FR and SC ids, a worklog plans tasks, a
`## Traceability` section maps ids to tasks, a task line names its files, an ADR cites and
amends other ADRs, and a review records a disposition for each finding. No script reads
these links across files. A session greps.

Three questions have no answer in one step today:

- **Which FR and SC ids has no task?** `design` and `implement` tell the model to check
  this by reading. Nobody checks it by script. On this repository 163 of 691 ids have no
  task, and two of them are a confirmed gap in the records.
- **Which decisions and requirements bind a file?** A grep of the ADR home finds the ADRs
  that name a file. It does not find the requirements that reach the file through a task,
  and it does not follow an amendment.
- **What did earlier reviews decide about a file?** `review` gives its reviewers the
  findings that this stream rejected or deferred. The journal holds 181 rejected and 133
  deferred findings from all streams, and no step reads them again.

The research note of 2026-12-04 found that the value is in an extractor of these links,
not in a graph engine. Its own parser was scratch quality: 82 of its 865 task-to-requirement
edges were wrong and it missed 177. So the idea is not proven. This spike tests it with
named measures, in two working days, and it stops when the measures fail.

## Goals & non-goals

**Goals**

- One read-only command that extracts the links with scoped ids and makes no guess.
- Three named queries: the ids with no task, the decisions and requirements that bind a
  set of files, and the earlier findings on a set of files.
- A neutral export of the nodes and the edges, one JSON object per line.
- A measured answer to four questions: is the extractor precise, is it fast enough, does
  it find a real gap, and can it name what a grep cannot.

**Non-goals** (explicitly out of scope)

- No skill, agent, hook or template text changes. Nothing in the plugin calls the command.
- No stored index, no graph engine, no new dependency, no network call.
- No co-change signal, no recall across projects, no read of another worktree.
- No answer to "which SC has no test": the tests do not name their PRD.
- No change to a document so that it parses. The documents stay as they are.
- No paid eval run without the user's go.
- The query "documents that build on one ADR" is dropped. One hop equals one grep, and
  three hops return 51 of 125 documents.

## Users & stories

- As a session in `design`, I want the ids with no task, so that a requirement does not
  leave the build plan unseen.
- As a session in `design`, I want the ADRs and the requirements that bind the files I
  will change, so that the design does not break an earlier decision.
- As a session in `review`, I want the findings that earlier streams rejected or deferred
  on the changed files, so that reviewers do not raise a settled point again and a
  deferred one is seen.
- As the maintainer, I want the nodes and the edges as plain lines, so that I can load
  them into a graph tool of my choice and explore with questions nobody planned.
- As the maintainer, I want numbers and a stop rule, so that the idea is kept or dropped
  on evidence.

## Functional requirements

### The extractor

- **FR-001** — `journal.py links` reads the documents of every artifact home that the
  project's settings name. It reads the journal's events only when an action needs them.
  It reads the list of files that git tracks. It writes nothing: no file, no index, no
  journal event.
- **FR-002** — Every node has a scoped id. A document's id is its path from the project
  directory. A requirement's id is `<path of the defining document>#FR-001`. A task's id
  is `<path of the worklog>#T05`. A file's id is its path. A stream's id is
  `stream:<name>` and an event's id is `event:<seq>`.
- **FR-003** — A PRD defines an id with a bullet in the template's form. A worklog defines
  ids only when it names no PRD and no PRD has its name. A bold id in a note of a worklog
  that has a PRD defines nothing.
- **FR-004** — A worklog implements the PRD that its `prd:` front matter names. Without
  such a path it implements the PRD of the same name, when one exists.
- **FR-005** — A task is a line of the Build Plan in the grammar that the Stop gate and
  the HUD read, with a bare or a bold id. A task line that wraps is read whole: the
  `file(s):` part and the ids on its continuation lines count.
- **FR-006** — The `## Traceability` section gives the task-to-requirement links. The
  extractor reads a line with several mappings, a range of ids, a range of tasks, a
  wrapped line and a table row. An id that the section names with no task is recorded as
  named, not as covered.
- **FR-007** — An FR or SC id on a task line, outside its `file(s):` part, also links the
  task to that id.
- **FR-008** — An ADR number in prose resolves in the ADR home of the document that holds
  it. A plugin name before it selects that plugin's ADR home. A path to an ADR file is
  exact. The words "amends", "amended by", "supersedes" and "superseded by" before an ADR
  number, and the same notes in an ADR's `status:` line, give an amend or a supersede
  link. "Supersedes nothing" gives no link.
- **FR-009** — A token in backticks is a file when git tracks a file at that path, from
  the project directory or from the plugin directory of the document. A bare file name is
  a file only when exactly one tracked file has that name. A `:line` suffix is ignored.
  The link records the section of the mention and, in a worklog, its part: design, plan
  or review.
- **FR-010** — The extractor makes no guess. A token it cannot scope gives no link. It
  gives one unresolved record with the document, the line, the token and the reason. A
  document that does not follow a form never makes the command fail.
- **FR-011** — Every link names how the document wrote it down: a definition, a plan line,
  the Traceability section, a task line, front matter, prose or an event.

### The three queries

- **FR-012** — `links uncovered` lists every FR and SC id that no task covers, for all
  PRDs or for the ones named. Each id has one class: the PRD has no worklog; no worklog
  of the PRD has a Traceability section; a worklog of the PRD lacks the section and no
  other worklog names the id; the section names the id with no task; or the section does
  not name the id. The output gives the count for each class.
- **FR-013** — `links bind <file>...` lists, for each file, the ADRs that name it, the
  ADRs that amend or supersede those through the whole chain, and the requirements that
  reach the file through a task, each with its PRD and its tasks.
- **FR-014** — `links bind` ranks the ADRs of a file. An ADR that names the file more
  often comes first, and a mention in the Decision section counts before a mention in
  another section. Each row shows the count and the line of the first mention.
- **FR-015** — `links findings <file>...` lists the findings on those files that any
  stream ended as `rejected` or `deferred`. Each row has the stream, the `path:line`, the
  status and the sentence from the stream's worklog when the worklog holds the line. The
  journal's last disposition is the status of record.
- **FR-016** — Each query prints text for a person by default and JSON with `--json`. The
  JSON has a version number. `uncovered` and `bind` work with no journal. `findings`
  needs the journal: without one it says so and exits non-zero.

### The export

- **FR-017** — `links export --format jsonl` prints one JSON object per line: one stamp,
  then every node, every link and every unresolved record. `jsonl` is the only format and
  the default.
- **FR-018** — The stamp holds the format version, the `HEAD` commit, the journal's
  highest event number and the counts. The lines are in a fixed order, so two runs on an
  unchanged tree and journal print the same bytes.
- **FR-019** — The export holds no syntax of any graph tool. The README names tools that
  can load it as examples only. The plugin depends on none of them.

### The measurement and the record

- **FR-020** — A script under the eval directory runs stage 0 of the Use measure at no
  cost and with no model call. For each of 6 cases it compares three sets: the hits of a
  fixed grep recipe, the answer of the named query, and an expected item that a person
  labelled. It prints, for each case, which set holds the expected item.
- **FR-021** — The README lists the command with the other journal commands. The glossary
  defines "artifact graph". The changelog has the entry, and the plugin's version goes up
  in both manifest files.
- **FR-022** — The worklog ends with the result of the stop rule: which of its three
  outcomes holds, with the number behind each measure.

## Success criteria

- **SC-001** — Precision: at least 95 of 100 edges are correct by hand check. The sample
  is seeded and comes from the built extractor on this repository, not from the scratch
  code.
- **SC-002** — Every fault that the scratch extractor showed has a test that fails
  without its fix: a line with several mappings, each range form, a wrapped Traceability
  line, a table row, a bold task id, a wrapped task line, a worklog whose PRD has another
  name, a result note that looks like a definition, "supersedes nothing", an ADR number
  that two plugins share, and a file name that two tracked files share.
- **SC-003** — Cost: each named query takes under 200 ms as a whole process on this
  repository, as the median of 5 runs on the Python that runs the tests. The export is
  exempt and prints its own time.
- **SC-004** — No write: a test shows that each action leaves the project directory, the
  journal database and the configuration directory unchanged, and that the journal is
  opened read-only.
- **SC-005** — No new dependency: the module imports the standard library and the
  plugin's own package only, it runs on Python 3.9, and shipgate's whole test suite
  passes.
- **SC-006** — Records: on this repository `links uncovered` lists SC-018 and SC-019 of
  the approval-path PRD, which the user confirmed as a real gap on 2026-12-04. It lists
  no id that a Traceability line maps to a task.
- **SC-007** — Use, stage 0: the script of FR-020 reports all 6 cases. The stage passes
  when the query's answer holds the expected item and the grep recipe's hits do not, in
  at least 2 of 6 cases.
- **SC-008** — Use, paid `[spend, not approved]`: with two arms on the same fixture, the
  arm that has the query names an expected ADR or requirement that the grep arm misses,
  in at least 2 of 6 cases. It runs only after stage 0 passes and the user says go.
- **SC-009** — Export: every line parses as JSON, every id is unique, both ends of every
  link are nodes of the same output, and a second run prints the same bytes.
- **SC-010** — Missing parts are quiet: on a project with no documents, no journal or no
  git repository, `uncovered`, `bind` and `export` exit 0 with an empty or a partial
  result that names what is missing.
- **SC-011** — No changed file holds a private name, a private tracker id or a private
  path.

## Status after the spike (2026-12-05)

The stop rule's outcome is "keep only the export and `uncovered`": SC-001, SC-003 and
SC-006 hold, and SC-007 failed with 1 of 6 facts (bar: 2). The user confirmed it through
the lead on 2026-12-05. `bind` and `findings` were built, measured and removed. The
worklog holds every number.

| Id | Status |
| --- | --- |
| FR-001 to FR-011 | met: the extractor, every rule tested |
| FR-012 | met: `links uncovered` |
| FR-013, FR-014 | dropped by the stop rule: `links bind` was built and removed |
| FR-015 | dropped by the stop rule: `links findings` was built and removed; the export keeps the finding nodes |
| FR-016 | met for `uncovered`; the part on `findings` is dropped |
| FR-017 to FR-019 | met: `links export` |
| FR-020 | met: the stage 0 script; the `bind` and `findings` cases keep their answers of 2026-12-05 as a record |
| FR-021 | met: the README, the glossary, the changelog, version 0.49.0 |
| FR-022 | met: the worklog's outcome line |
| SC-001 | met: 100 of 100 links correct |
| SC-002 | met: one failing-first test per scratch fault |
| SC-003 | met: 143.2, 162.2 and 145.3 ms before the removal; `uncovered` stays under 200 ms |
| SC-004 | met: the no-write tests; a read of a WAL journal may leave empty `-wal` and `-shm` files beside it |
| SC-005 | met: the standard library only, Python 3.9, the whole suite |
| SC-006 | met: SC-018 and SC-019 of the approval-path PRD are listed |
| SC-007 | failed: 1 of 6 facts |
| SC-008 | not run: it starts only after stage 0 passes |
| SC-009, SC-010, SC-011 | met |

## Status after the gate review (2026-12-24)

Shipgate 0.62.0 removes `uncovered`, `export` and the stage 0 script, so nothing of this PRD
is in the code. The statuses above describe the spike as it ended on 2026-12-05. The gate
review of #37 counted 29 `Uncovered ids:` lines with 53 ids: 0 became a new task, 20 were
linked to a planned task and 33 got a reason. No export was used. The amendment of 2026-12-24
in [ADR 0046](../adr/0046-the-artifact-graph-is-built-per-call-and-never-stored.md) records
the decision.

## Constraints & assumptions

- The time box is two working days in all. The design session used part of the first day.
  [source: issue #113]
- The stop rule has three outcomes. [source: the lead's answer to fork 5, 2026-12-04]
  - **Go on** to a new issue for skill wiring only when SC-001, SC-003, SC-006 and SC-008
    all hold.
  - **Keep only the export and `uncovered`** when SC-001, SC-003 and SC-006 hold but
    SC-007 fails or SC-008 ends under 2 of 6. Then `bind` and `findings` leave the
    command.
  - **Keep nothing** when SC-001 fails, or a named query stays over 200 ms after it
    builds only the links it needs, or no listed id is a confirmed gap. Then the branch
    closes with no merge, and the research note gets one paragraph with the numbers.
  - In every outcome, no work starts on an adapter for a graph engine.
- The journal stays the position of record, git the history of record and the markdown
  files the home of content. The graph is derived and read-only. [source: issue #113]
- Python 3 standard library only, Python 3.9 compatible. [source: the repository's
  `CLAUDE.md`; `shipgate/README.md`, the dependency section]
- No stored index. [source: ADR 0004, alternatives; the lead's answer to fork 4]
- No template changes in the spike. The ideas for templates go into the worklog as a
  follow-up list. [source: the lead's answer to fork 2]
- Stage 0 is in the build. Stages 1 and 2 of the eval are tasks marked
  `[spend, not approved]`. [source: the lead's answer to fork 3]
- The version is 0.49.0 unless another minor version merges first. Then it is the next
  free minor. [source: the lead's answer to fork 4]
- The three queries are `uncovered`, `bind` with the amend chain and a rank, and
  `findings`. [source: the user's answer to fork 1, relayed by the lead]
- SC-018 and SC-019 of the approval-path PRD are a real gap in the records: built and
  tested, mapped by no task and no Traceability line. [source: the user's answer, relayed
  by the lead]
- Measured on 2026-12-04 with scratch code, as counts: 125 documents; 460 FR, 231 SC and
  612 tasks; a scratch extractor with the fixes gave 99 correct, 0 wrong and 1 unclear of
  100 edges; a build of all links took 122 ms on Python 3.15 and 150 ms on Python 3.9 in
  process; `journal.py` adds about 60 ms of start. So the 200 ms bar holds only when a
  query builds the links it needs and no more.
- On a private project the export holds private names. The command prints to standard
  output only, so where the lines go is the user's choice.

## Assumptions (executive)

- [behaviour] [source: design report 1, section 4, accepted in the lead's answer to fork 4] What is the command called? → `journal.py links`, with the actions `uncovered`, `bind`, `findings` and `export` — `export` and `graph` at the top level already mean other things
- [behaviour] [source: issue #113, "The spike", point 2] How does a user ask for the export? → `links export --format jsonl`, where `jsonl` is the default — the issue names the flag
- [behaviour] [source: design report 1, section 3, with the user's answer to fork 1] What does `bind` rank by? → the count of mentions of the file in the ADR, with a mention in the Decision section first — the report named these two signals and the user asked for a rank
- [behaviour] [source: design report 1, fork 2, accepted in the lead's answer to fork 2] What does the command do with a document that does not follow a form? → no link, one unresolved record, exit 0 — a guess would make a wrong link look exact
- [technical] [source: ADR 0001, the authority rule] Which record gives a finding's status? → the journal's last disposition; the worklog gives only the sentence — the journal wins for state and the artifact for content
- [technical] [source: ADR 0004, decision 7] Is the JSON output versioned? → yes, `"version": 1` — the same rule as the signals script
- [technical] [source: design report 1, section 4, accepted in the lead's answer to fork 4] How is the 200 ms bar measured? → the whole process of one named query on this repository; the export is exempt — a session pays for the process, not for the function
- [technical] [source: the repository's `CLAUDE.md`, the sandbox rule] Where do the tests live? → one new module beside the other journal tests, starting with the sandbox import — ADR 0044 requires it
