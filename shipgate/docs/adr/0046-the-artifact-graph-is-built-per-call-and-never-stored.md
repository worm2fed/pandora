---
type: adr
title: "0046. The artifact graph is built per call and never stored"
created: 2026-12-04
updated: 2026-12-24
tags:
  - adr
  - shipgate
status: accepted (decisions 1, 2, 3, 4 and 7 amended 2026-12-05: `bind` and `findings` removed by the stop rule; decision 7 amended 2026-12-07: `design` calls `uncovered`; amended 2026-12-24, shipgate 0.62.0: both commands removed, nothing of the decision is in the code)
date: 2026-12-04
issue: "#113 (shipgate), #133; tracked in #37"
related:
  - "../prd/artifact-graph.md"
  - "../prd/artifact-graph.worklog.md"
  - "../prd/remove-links-commands.worklog.md"
  - "../research/2026-12-04-relatedb-knowledge-layer.md"
  - "./0001-sqlite-flow-journal.md"
  - "./0004-code-signals-on-demand-stdlib-script.md"
  - "./0027-journal-py-is-an-entry-point-over-a-package.md"
---

# 0046. The artifact graph is built per call and never stored

> `journal.py links` reads the documents and the journal for each call, loads the links
> into an SQLite database in memory, answers one named query or prints the export, and
> keeps nothing. No index file, no graph engine, no new dependency. Decided by the lead in
> executive mode on 2026-12-04 from the measurements of the design session; the user can
> veto. The command is a spike with a stop rule, so a later change may remove it.

## Context

The documents hold links that no script reads across files (PRD
[artifact-graph](../prd/artifact-graph.md)). A reader of those links needs a place to
join them. Three facts drive the choice of that place.

- **Size.** This repository has 125 documents in its artifact homes: 56 ADRs, 27 PRDs and
  42 worklogs. They give about 1,600 nodes and 5,600 links. With the journal's events the
  count is about 3,500 nodes and 8,400 links.
- **Cost, measured on 2026-12-04 with scratch code.** A full read of the documents and
  the load into memory took 122 ms on Python 3.15 and 150 ms on Python 3.9, in process.
  The load into SQLite was 15 to 28 ms of that. Each query took under 1 ms. A
  `journal.py` process adds about 60 ms of start. Without the file mentions the read took
  87 ms and 105 ms.
- **Drift.** The research note ranks a second store that drifts as the first risk: a
  session that trusts a stale answer is worse off than one with no answer. Four sessions
  wrote to this repository's journal while the design session ran.

ADR 0004 already met this fork for the code signals. It rejected a persistent index:
"state to keep fresh, a write outside the plugin, and the dependency profile the plugin
exists to avoid", with "revisit only if SC-001 fails on real repos". ADR 0001 rules out a
server and any dependency outside the standard library.

## Decision

1. **Per call, in memory, nothing stored.** Each `journal.py links` call reads the
   documents, builds the nodes and the links, loads them into `sqlite3.connect(":memory:")`
   and drops them when the process ends. The command writes no file and no journal event.
   It opens the journal database read-only.
2. **A call builds only what its action needs.** `uncovered` reads PRDs and worklogs.
   `bind` adds the ADRs, their file mentions and the list of tracked files. `findings`
   reads the journal's dispositions and the worklogs they name. `export` builds
   everything. This is how each named query stays under 200 ms as a whole process. The
   export is exempt from that bar and prints its own time.
3. **SQLite, not plain dictionaries.** The three queries are joins that dictionaries can
   do, and SQLite costs 15 to 28 ms of each call. SQLite stays all the same: each query is
   one short statement that a reader can check, the amend chain is a recursive query, and
   the issue asks for it. If the cost bar fails, this point is the first to revisit.
4. **It lives in the journal package.** The module is `scripts/_journal/links.py`, after
   `digest` and before `cli` in the layer order of ADR 0027. The package already resolves
   the project, the settings and the artifact homes, and it holds the Build Plan grammar.
   The module does its costly setup on first use, not at import, because every
   `journal.py` call imports every module of the package, the hooks' calls included.
5. **No graph engine, and a neutral export.** `links export` prints plain JSON lines to
   standard output. A user can load them into a graph tool. The plugin names such tools
   as examples and depends on none.
6. **No guess.** A token that the extractor cannot scope gives no link and one unresolved
   record. Each link names how the document wrote it down.
7. **The surface is experimental.** The help text and the README say so. The stop rule of
   the PRD may remove `bind` and `findings`, or the whole command. No skill, agent or hook
   calls it.

This decision applies ADR 0004's rejection of a persistent index to a third reader. It
amends neither ADR 0004 nor ADR 0001. It follows ADR 0004's last consequence: prose is
parsed, and never on the session-start path.

## Alternatives considered

- **A stored index, as a file under `.claude/` or a table in the journal database.** A
  query would then cost a few milliseconds. It would also be state to keep fresh after
  every edit and every append, and a write that this command does not need. At 122 to
  150 ms for a full read, a rebuild costs less than the doubt. Rejected, as in ADR 0004.
- **A graph engine behind a setting, as the code graph is.** The research note measured
  one: the same rows, a 32 to 39 MB binary, telemetry to switch off, one writing process
  for each store, and no parser for these documents. `_codegraph.py` shows what an
  optional adapter costs: 834 lines. Rejected for now; the PRD's stop rule forbids a start
  on it inside this spike.
- **Plain dictionaries, no SQLite.** It saves 15 to 28 ms and one schema. Each query
  becomes a hand-written loop. Kept as the fallback of decision 3.
- **An action of `signals.py`.** That script reads git and code, and its `graph` action
  already means the code graph. None of the document grammar lives there. Rejected.
- **A new script.** About 40 ms less start. It would copy the resolution of the project,
  the settings and the homes. Rejected.
- **Links extracted by a model.** The documents already carry ids. A model would add
  cost, a call that sends private text out, and output that differs from run to run.
  Rejected.

## Consequences

- An answer is as fresh as the files and the journal at the moment of the call. There is
  no stale state and nothing to repair.
- Every call pays the full read. The cost grows with the size of the document homes. A
  project with ten times these documents will not meet 200 ms. The bar is a measure of
  this spike on this repository, not a promise for every project.
- The package gains one module that every `journal.py` call imports. The build measures
  the start time of `journal.py` before and after, and a test keeps the module's names
  from shadowing an earlier module's names.
- The export of a private project holds that project's names. It goes to standard output
  only, so the user decides where it lands.
- If the spike keeps nothing, this ADR stays as the record of why, with the numbers in
  the worklog. If the spike goes on, wiring a skill to the command is a new decision.

## Amendment (2026-12-05, #113): the stop rule removed `bind` and `findings`

The spike measured its four measures on the built command. Precision, cost and records
held; stage 0 of the use measure found the query naming what a fixed grep misses in 1 of
6 facts, under its bar of 2. By the PRD's stop rule, and on the user's decision, `bind`
and `findings` left the command. `uncovered` and `export` stay, experimental.

- Decision 2 now has two actions. `uncovered` reads PRDs and worklogs. `export` builds
  every family, the journal's findings, decisions and verify runs included, because it is
  the neutral export. The optional `focus` of the build, which only `bind` and `findings`
  used, left with them.
- Decision 3: the recursive query of the amend chain left with `bind`. `uncovered` is the
  one SQL statement left, and the export prints from the graph in memory with no SQLite.
  SQLite stays for `uncovered`: its five classes are one statement that a reader can
  check against the worklog's class rule. Plain dictionaries remain the fallback if the
  cost bar ever fails.
- Decision 1: `uncovered` reads no git and no journal; only the export reads them.
- Decision 7: the stop rule has run. The surface stays experimental, and still no skill,
  agent or hook calls it.
- Two facts of the build belong to decision 1. A read of a WAL journal with `mode=ro`
  leaves empty `-wal` and `-shm` files beside it when none exist; the database file's
  bytes stay the same. Where SQLite cannot open the journal that way (the build that
  macOS ships with its Python), the read opens again with `mode=ro&immutable=1`, as
  `_codegraph.py` does. Neither open can write; an `immutable=1` read takes no lock, so a
  write during it can only make the read fail.
- Decision 4: the module's imports that no earlier layer makes load on first use. An A/B
  on two copies of the plugin measured +3.2, -0.5 and +0.4 ms on the start of every
  `journal.py` call.

## Amendment (2026-12-07, #133): `design` calls `uncovered`

Decision 7 changes for one caller; this is the new decision that the last consequence asks
for. Since shipgate 0.53.0, `design` Step 4 runs
`links uncovered` on the stream's own PRD before `design-committed`, and the worklog gets
one `Uncovered ids:` line. No other skill, agent or hook calls the command, and both actions
stay experimental. The rule for the December gate review, decided in #133: `uncovered` stays
if it named at least one real gap in a real flow that the design had missed; else it is
removed. `export` stays if the user used an export; else it is removed.

## Amendment (2026-12-24, #37): both commands are removed

The gate review of #37 ran the rule above, and the user confirmed the result. Shipgate 0.62.0
removes `uncovered`, `export` and the module `_journal/links.py`.

- `uncovered` named no real gap. 29 `Uncovered ids:` lines in real worklogs, 21 in two
  production projects and 8 in this repository, list 53 ids. 0 became a new task, 20 were
  linked to a task that was already planned, and 33 got a reason. One of the 8 lines here says
  `not checked`, because its stream had no PRD.
- `export` was not used.

No decision above binds any code now. The text stays as the record of why the graph was
built per call and what it measured. `design` keeps its rule that each id maps to a task, or
gets a Traceability line with the reason; no command checks it. The read-only open of a
journal, which began in this module, stays in `store.py` (ADR 0049). The stage 0 script of the
use measure ran `uncovered` live, so it left with the command; its result is in the worklog
`artifact-graph.worklog.md`. The test that kept the module's names from shadowing an earlier
module's names checked only this module, and it left too. An old worklog keeps its
`Uncovered ids:` line. A new command that reads these links is a new decision.
