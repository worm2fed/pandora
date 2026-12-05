---
type: worklog
title: "Worklog: The artifact graph, a time-boxed spike"
created: 2026-12-04
updated: 2026-12-05
tags:
  - worklog
  - shipgate
status: review
issue: "#113 (shipgate); tracked in #37"
prd: "./artifact-graph.md"
related:
  - "../adr/0046-the-artifact-graph-is-built-per-call-and-never-stored.md"
  - "../research/2026-12-04-relatedb-knowledge-layer.md"
  - "../adr/0004-code-signals-on-demand-stdlib-script.md"
  - "../adr/0027-journal-py-is-an-entry-point-over-a-package.md"
  - "../adr/0044-every-test-module-imports-the-sandbox-first.md"
---

# Worklog: The artifact graph, a time-boxed spike

> Design + build plan companion to `./artifact-graph.md`. The design session measured with
> scratch code and built nothing. A fresh session builds from this file.

---

# Design

## Approach

One viable approach, designed inline with no architect fan: the measurements and the
answers to five forks closed every choice (journal seq 5497 to 5503). One new module in the
journal package reads the documents and the journal for each call, loads the links into
SQLite in memory, and answers one named query or prints the export (ADR 0046). The core
trade-off: every call pays the full read, and in return no state can go stale.

The work is a spike. Its last task states which of the PRD's three stop-rule outcomes
holds. Two outcomes remove code that this plan builds.

## What the design session measured

All numbers are from main at `7ac11f1` on 2026-12-04, before this change's own documents.
They are the values to compare the build against.

| Measure | Value |
| --- | --- |
| Documents in the artifact homes | 125: 56 ADRs (45 shipgate, 11 shipgate-hud), 27 PRDs (23, 4), 42 worklogs (35, 7) |
| Ids | 460 FR, 231 SC, 612 tasks, 195 tracked files that a document names |
| Worklogs with `## Traceability` | 29 of 42 (shipgate 25 of 35) |
| The research session's parser, sample of 100 edges | 96 correct, 4 wrong |
| The same parser, all 865 task-to-requirement edges | 82 wrong, 177 missed |
| The scratch extractor with the fixes, sample of 100 of 5,620 edges | 99 correct, 0 wrong, 1 unclear |
| Full read and load, in process | 122 ms on Python 3.15, 150 ms on Python 3.9 |
| The same without file mentions | 87 ms, 105 ms |
| The same with the journal (5,459 events) | 161 ms, 194 ms |
| Load into SQLite, part of the above | 15 to 28 ms |
| Start of a `journal.py` process (`config db`) | 60 to 70 ms |
| Each query | under 1 ms; the findings read and join 5 to 11 ms |
| `uncovered` | 163 of 691 ids: 126 no worklog has Traceability, 23 no worklog, 12 named with no task, 2 partial |
| `bind` for the signals script | 12 ADRs; ADR 0007 amends ADR 0004; 34 requirements in 6 PRDs |
| `findings` for the signals script | 13 from 5 streams: 10 rejected, 3 deferred |
| Findings with a last disposition in the journal | 1,202: 888 fixed, 181 rejected, 133 deferred (on 61 paths, in 30 streams) |

The one unclear edge: a PRD names `.claude/shipgate.json` as the settings file of any
project, and the path also exists in this repository.

## Architecture

**One new module, `shipgate/scripts/_journal/links.py`**, after `digest` and before `cli`
in `_LAYERS` (ADR 0027). It has four parts.

1. **Read.** Find the documents through `artifact_homes()` (`project.py`), one glob per
   kind, a worklog first as `classify_artifact` does. Parse the front matter with a small
   line reader: `key: value` and `- item` lists. No YAML library.
2. **Extract.** One function per link family. Each takes the documents it needs and adds
   nodes, links and unresolved records to one in-memory structure. The families are in the
   table below.
3. **Load and query.** `sqlite3.connect(":memory:")`, two tables, one statement per named
   query.
4. **Render.** Text for a person, JSON with `--json`, JSON lines for the export.

**Stages.** An action names the families it needs, and the module builds no others
(ADR 0046, decision 2).

| Action | Reads | Families |
| --- | --- | --- |
| `uncovered` | PRDs, worklogs | definitions, implements, plan, traceability, task-line ids |
| `bind` | the above, ADRs, `git ls-files` | the above, `file(s):` paths, ADR file mentions, amend and supersede |
| `findings` | the journal, `git ls-files`, the worklogs the journal names | dispositions, stream to worklog |
| `export` | everything | every family, with cites, `related:`, all file mentions and the journal's events |

**Setup on first use.** Every `journal.py` call imports every module of the package, and
the hooks call `journal.py`. So `links.py` compiles its patterns inside a function that the
first `links` call runs, not at import. T001 and T040 measure the start time before and
after.

**Names.** `journal.py` copies every top-level name of every module into its own
namespace, and a later module wins. Every top-level name of `links.py` starts with `links_`
or `_links_`, or is a class whose name starts with `Link`. T003 adds the test.

**The dispatch.** `main()` in `cli.py` resolves the database before most commands, and a
project that declares no journal raises there. `links` joins the commands that get no
resolution (`vocab`, `session`, `config`, `assumptions`). It finds the sidecar and the
project directory itself, and it asks for the database only when the action needs the
journal.

**The journal is opened read-only**, with a `file:` URI and `mode=ro`, not with
`store.connect`, which sets the journal mode. The read is one `SELECT` filtered by event
type.

### Nodes

| Kind | Id | From |
| --- | --- | --- |
| `prd`, `worklog`, `adr`, or the name of an extra home | the path from the project directory | a file of an artifact home |
| `fr`, `sc` | `<defining document>#FR-001` | a definition bullet |
| `task` | `<worklog>#T005` | a Build Plan line |
| `file` | the path from the project directory | a path that git tracks |
| `stream` | `stream:<name>` | the journal |
| `finding` | `event:<seq>#<path:line>` | the last disposition of a key in a stream |
| `decision`, `verify-run` | `event:<seq>` | `gate-decision`, `verify-run` (export only) |

### Links

| Type | From → to | `via` | Source |
| --- | --- | --- | --- |
| `DEFINES` | prd or worklog → fr, sc | `definition` | `- **FR-001** — ...` |
| `IMPLEMENTS` | worklog → prd | `frontmatter`, `filename` | `prd:`; else the same name |
| `PLANS` | worklog → task | `plan` | a Build Plan line |
| `COVERS` | task → fr, sc | `traceability`, `task-line` | `## Traceability`; an id on the task line |
| `TRACES` | worklog → fr, sc | `traceability` | the section names the id, with or without a task |
| `TOUCHES` | task → file | `plan` | the `file(s):` part |
| `MENTIONS` | document → file | `prose` | a tracked path in backticks; carries `n`, `in_decision`, `section`, `part`, `line` |
| `CITES` | document → adr | `prose`, `path`, `frontmatter` | "ADR 0007"; a path to an ADR file; a `status:` note |
| `AMENDS`, `SUPERSEDES` | adr → adr | `prose`, `frontmatter` | the phrases of rule R11 |
| `RELATED` | document → document or file | `frontmatter` | `related:` |
| `OWNS` | stream → worklog, prd | `event` | `design-committed.worklog`, `task-done.worklog`, `clarify-passed.prd` |
| `DECIDED` | stream → adr | `event` | `design-committed.adrs` |
| `ON` | finding → file | `event` | the disposition key |
| `IN` | finding, decision, verify-run → stream | `event` | the event's stream |
| `PROVES` | verify-run → task | `event` | `verify-run.task_ids` with the stream's worklog |

When two sources give the same link, `traceability` wins over `task-line`, and `path` and
`frontmatter` win over `prose`.

### The in-memory tables

```sql
CREATE TABLE node (id TEXT PRIMARY KEY, kind TEXT NOT NULL, label TEXT, doc TEXT,
                   line INTEGER, flag INTEGER, data TEXT);
CREATE TABLE edge (src TEXT NOT NULL, type TEXT NOT NULL, dst TEXT NOT NULL, via TEXT,
                   doc TEXT, line INTEGER, n INTEGER, data TEXT,
                   PRIMARY KEY (src, type, dst)) WITHOUT ROWID;
CREATE INDEX edge_dst ON edge (dst, type);
```

`flag` is 1 for a worklog with a Traceability section. `data` is a JSON object for what
only the output needs (a requirement's text, a task's box, a mention's section and part).

## The extraction rules

Each rule names the fault of the scratch work that it closes. SC-002 asks for a test for
each fault; T012 and T014 hold them.

| Rule | Text | Fault it closes |
| --- | --- | --- |
| R1 | A requirement's scope is the document that defines it. A worklog reaches ids through its own definitions first, then through its PRD | an id keyed by the worklog's file name pointed at a PRD that does not exist (15 of 42 worklogs have another name than their PRD) |
| R2 | A worklog defines ids only when its `prd:` names no file and no PRD has its name | a result note `- **SC-004**: case 14 ...` read as a definition |
| R3 | A definition is a `-` or `*` bullet, a bold id, an optional `.` or `:` inside or after the bold, then the text | `- **FR-007.** text` was missed |
| R4 | A task line is the product grammar of `vocab.py` (`_PLAN_TASK_RE`): bare or bold id | 20 tasks with a bold id were missed |
| R5 | A task's text is its line plus the indented lines after it that are not bullets | a wrapped task lost its `file(s):` part |
| R6 | A Traceability item is a bullet with its indented lines, or one table row. In a table row the first cell is the left side | a wrapped line and 3 tables gave nothing |
| R7 | In an item, ids collect until an arrow (`→` or `->`), tasks collect after it, and the next id starts a new mapping | a line with several mappings gave every later task to the first id: 82 wrong links |
| R8 | A range expands: `FR-009 to FR-014`, `FR-001..FR-008`, `FR-009 … FR-014`, `FR-009 ... FR-014`, with an en or em dash, and the same for tasks (`T010 to T014`, `T003–T010`). A task range keeps only the ids the plan holds | a range gave only its two ends |
| R9 | An id in a Traceability item gives `TRACES` even with no task after the arrow | "→ review" and "withdrawn" looked like a gap |
| R10 | "ADR NNNN" resolves in the ADR home nearest to the document. A word before "ADR" that is a plugin directory name, or its last hyphen part, selects that plugin's home ("shipgate ADR 0014", "HUD ADR 0011"). No such ADR there: unresolved | two plugins number from 0001; a fixture's ADR number was linked to a real ADR |
| R11 | In an ADR, "amended by" in the 24 characters before the number gives `AMENDS` to this ADR; "amends" or "supersedes" in the same sentence before it gives the link from this ADR; "superseded ... by" gives `SUPERSEDES` to it. A `;` or a `.` ends the reach. The `status:` line gives the same links, also for a bare number ("amended by 0007") | "Supersedes nothing; extends ADR 0001" gave a supersede link |
| R12 | A backticked token is a file when git tracks it at that path or under the document's plugin directory. A token with no `/` is a file only when exactly one tracked file has that name. A `:line` or `:line-line` suffix goes first | `signals.py` gave no link, so `bind` found 2 of 13 ADRs; a name that two files share must give none |
| R13 | A mention records its section heading. In a worklog its part is `design` before the Build Plan heading, `plan` after it, and `review` under a heading that names a review, a finding, a deviation or "What changed" | a finding line counted as a constraint |
| R14 | A token that fails a rule gives an unresolved record: document, line, token, reason. Never a link, never an exit code | a guess looked exact |
| R15 | A disposition key is `path:line`, and the path is often a suffix (`_journal/digest.py:128`). It resolves to the one tracked file that ends with it; else unresolved | keys do not start at the project directory |

Known limits that stay, each visible in the output:

- A path that exists in this repository and also means "the file of any project" gives a
  link (the unclear edge of the sample).
- A prose "ADR NNNN" that means another plugin's ADR, with no plugin word before it, links
  to the document's own home when that number exists there.
- A parenthesis that narrows one task (`T060 (FR-006)`) is not read; the task covers every
  id of its mapping.

## The queries

**`uncovered [<prd path>...]`.** One statement: the requirement nodes with no incoming
`COVERS`, joined to their defining document and to a count of that document's worklogs and
of those with `flag = 1`. The class comes from four values, in this order:

| Class | Rule |
| --- | --- |
| `no-worklog` | no worklog implements the defining document, and it is not a worklog |
| `named-no-task` | a `TRACES` link reaches the id |
| `no-traceability` | no worklog of the document has the section |
| `partial-traceability` | some worklog of the document lacks the section |
| `absent` | every worklog has the section and none names the id |

JSON: `{"version": 1, "total", "uncovered", "classes": {<class>: n}, "ids": [{"id", "prd",
"class", "line", "text"}], "unresolved": n}`. The text form prints the counts, then the
`absent` and `partial-traceability` ids in full, then one line per PRD for the other
classes.

**`bind <file>...`.** Three statements per call.

1. The ADRs with a `MENTIONS` link to a file, ordered by `in_decision` descending, `n`
   descending, then the ADR number descending.
2. A recursive query over `AMENDS` and `SUPERSEDES` from those ADRs: every later ADR that
   changes one of them, with the ADR it changes.
3. The requirements: `TOUCHES` from a task to the file, `COVERS` from that task, with the
   defining PRD and the task ids.

A path that git does not track goes into `unknown`, and the call still exits 0. JSON:
`{"version": 1, "files": [{"file", "adrs": [{"adr", "mentions", "in_decision", "line"}],
"later": [{"adr", "type", "target"}], "requirements": [{"id", "prd", "tasks", "text"}]}],
"unknown": [...]}`.

**`findings <file>...`.** Read the `review-disposition` and `review-verdict` events in
`seq` order. The last value per stream and key is the status. Keep `rejected` and
`deferred` (a status that starts with the word). Resolve the key's path by R15. The
sentence is the first list item of the stream's worklog that holds the key's last path
part and line in backticks; without a worklog or a match it is null. JSON:
`{"version": 1, "files": [{"file", "findings": [{"stream", "key", "status", "seq",
"worklog", "line", "text"}]}], "unknown": [...]}`. A worklog's finding line with no
disposition in the journal is not listed: the journal wins for state (ADR 0001).

**Exit codes.** 0 for an answer, also an empty or a partial one. 1 when `findings` has no
readable journal. 2 for a usage error. `uncovered`, `bind` and `export` never need the
journal; `export` without one prints the document part and says so in its stamp.

## The export

`links export [--format jsonl]` prints, in this order: one `meta` line, the nodes sorted by
id, the links sorted by source, type and target, the unresolved records sorted by document
and line. Keys are sorted. The elapsed time goes to standard error, so standard output is
the same for two runs on the same tree and journal.

```
{"record":"meta","version":1,"head":"<sha or null>","journal_seq":5459,"nodes":3493,"edges":8402,"unresolved":4}
{"record":"node","id":"docs/prd/export.md#FR-007","kind":"fr","label":"FR-007","line":104,"text":"..."}
{"record":"edge","src":"docs/prd/export.worklog.md#T004","type":"COVERS","dst":"docs/prd/export.md#FR-007","via":"traceability","line":257}
{"record":"unresolved","doc":"docs/prd/export.worklog.md","line":61,"token":"ADR 0014","reason":"no ADR 0014 in this document's ADR home"}
```

A decision node carries its gate and who raised it, not the question text. A requirement
and a task carry at most 200 characters of text.

## Stage 0 of the Use measure

`shipgate/evals/links_stage0.py` reads `shipgate/evals/links-stage0.json` and runs on the
working tree. No model call, no network.

- A case holds: the query (`bind`, `uncovered` or `findings`), its arguments, a fixed grep
  recipe (a fixed string and the globs it searches), one expected item (an ADR path, a
  requirement id, or a finding key with its status), and where the label comes from.
- The grep side holds the item when one hit line of the recipe is in the expected ADR's
  file, or names the expected id, or names the key together with its status word. One hop
  only.
- The query side holds the item when the query's JSON names it.
- The script prints one row per case: grep hits, answer size, grep holds, query holds. It
  prints the count of cases where only the query holds, and the commit.
- 6 cases, 2 per query, from this repository's own history. The pool for `bind`: the 76
  finding lines in the worklogs that cite an ADR or a requirement id, which are the cases
  where a review caught a broken decision late. The lead checks the 6 labels before the
  run, so the labels do not serve the result.
- The preview of the design session: for the ADR hop the two sides are equal (12 ADRs
  against 13 by a grep of the file name). The requirement join, the classes of `uncovered`
  and the status of a finding are in the query's answer only.

## Data flow

The command line → `links_main(args)` → the sidecar and the project directory → the stage
list of the action → read → extract → load → query → render → standard output. Nothing is
written. The journal is read once and closed before the render.

## API / contract changes

- New: `journal.py links {uncovered,bind,findings,export}`, each with `--json` where it
  applies, `--db` as the other commands, and the word "experimental" in its help text.
- No existing command changes its output. `--help` gains one line.
- No hook, skill, agent or template changes. No event type is added.
- The version goes to 0.49.0, or to the next free minor if another one merges first.
  Publishing is the user's decision at the publish question (the config's extra
  escalation).

## Reference implementation

`shipgate/scripts/_journal/digest.py` with `cmd_digest` in `cli.py` and
`shipgate/tests/test_journal_digest.py`. It is the newest read-only command that reads
documents and the journal, returns one JSON document with a text render, reports a section
it cannot read with its file, line and reason, and went through review. The Build Plan
grammar comes from `vocab.py` (`_PLAN_TASK_RE`, `_BUILD_PLAN_RE`) and `artifacts.py`
(`parse_build_plan`, `plan_paths`); `links.py` uses those patterns and adds the wrapped
lines of R5 on its own side, with no change to them.

The scratch extractor of the design session is a second source, for the rules only. It is
not product code: one function, no types, patterns compiled at import, and one known gap
(the review part of R13 by heading name). The lead's brief names where it is.

## Files the build touches

| File | Change | Risk |
| --- | --- | --- |
| `shipgate/scripts/_journal/links.py` | new | |
| `shipgate/scripts/_journal/__init__.py` | `links` in the import and in `_LAYERS` | churn top |
| `shipgate/scripts/_journal/cli.py` | one parser block, one `COMMANDS` entry, `links` in the no-resolution tuple of `main()` | churn top |
| `shipgate/tests/test_journal_links.py` | new; starts with `import _sandbox` | |
| `shipgate/evals/links_stage0.py`, `shipgate/evals/links-stage0.json` | new | |
| `shipgate/tests/test_links_stage0.py` | new; starts with `import _sandbox` | |
| `shipgate/README.md` | the command in the journal command list, marked experimental; the export's example tools | churn top, fix high |
| `shipgate/docs/glossary.md` | the term "artifact graph" | churn top |
| `shipgate/evals/README.md` | one paragraph on stage 0 | |
| `shipgate/CHANGELOG.md`, `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` | 0.49.0 or the next free minor | |
| this worklog, the PRD, ADR 0046 | results, deviations | |

The risk labels are from `signals.py hotspots --graph off` on 2026-12-04 (structure source
`regex`). T002 pins today's behaviour of the `cli.py` surface before the change; the
existing layout test pins `__init__.py`; the prose tests pin the README and the glossary.

Other streams work in `shipgate/scripts/_journal/` now (#104, #109). The shared files are
`cli.py` and `__init__.py`: one block and one name each, so a rebase conflict is small.

## Pre-mortem

"The command shipped and caused harm. Why?"

1. **A wrong link looked exact, and a session trusted a wrong "no task".** Mitigation: the
   no-guess rule R14, `via` on every link, the classes of `uncovered`, the seeded sample of
   SC-001, and a test per fault.
2. **Every `journal.py` call got slower, the hooks' calls included.** Mitigation: setup on
   first use; T040 compares the start time with T001 and fails the task over 5 ms.
3. **A name in `links.py` shadowed a name of an earlier module.** Mitigation: the prefix
   rule and its test in T003.
4. **A private project's names left the machine in an export.** Mitigation: standard
   output only; the README says what the export holds.

Reversibility: the command is new, read-only and marked experimental, and nothing calls
it. Removing it is one module, one parser block and the docs. The only one-way step is the
release, which the user approves.

## CLAUDE.md / impact-map compliance

- Primary home: the `shipgate` plugin only. `shipgate-hud` and `astrolabe` do not change.
- Python 3 standard library, Python 3.9 syntax: no `match`, no runtime `X | Y`.
- Every new test module starts with `import _sandbox` (ADR 0044). A test gives a process
  its own temporary directories, as `run_journal` in `test_journal.py` does.
- No hook changes. The module is on no hook's path except through the import cost above.
- It reads outside the plugin's directory what today's scripts read: the project's
  artifact homes, the journal database, and the project's git index. This is a
  security-sensitive area of the config, so the review runs the security pass.
- Fixtures use generic names only (`docs/prd/export.md`, `feature/x`, `#1234`).
- The version bump is in the same change, in both manifest files.

## Template ideas (a follow-up list, not in this change)

The lead decided on 2026-12-04 that no template changes in the spike. If the spike goes on,
these go into one follow-up issue, each with the number it fixes:

- Every worklog that has ids carries `## Traceability`: 13 of 42 lack it, and 129 ids
  cannot be judged.
- One mapping per Traceability line: 10 of 29 sections have a line with several.
- A cite of another plugin's ADR names the plugin: 4 cites are unresolved.
- A test names its PRD beside an FR or SC id: 293 cites in `shipgate/tests`, about 33 with
  a name beside them. No query of this spike needs it.
- A worklog maps its ids in the section the extractor reads: `clarify-unknowns.worklog.md`
  maps them in `## Coverage` with a colon form ("FR-015: T010, T011"), so stage 0's case 2
  missed a requirement that the document does map. Either the template names one section
  and one form, or the extractor learns the second form.
- The product parser `plan_paths` reads only the first line of a task. The scratch
  extractor went from 698 to 927 task-to-file links when it read wrapped task lines and
  bare file names.

---

# Build Plan

Tasks are ordered by dependency. `[P]` = independent of its siblings. Tests are tasks and
come first. Fixtures are small document trees in a temporary directory. A worker gets its
own copy of any scratch helper.

## Setup / foundations

- [x] T001 — Baseline: run `python3 -m unittest discover -s shipgate/tests` and note the count; time `journal.py config db` as the median of 9 runs and note it — file(s): none — done when: both numbers are under Deviations & notes
- [x] T002 — Pin today's command surface: the top `--help` lists every command of `COMMANDS`, and each command's `--help` exits 0 — file(s): `shipgate/tests/test_journal_links.py` — done when: the test passes on the unchanged `cli.py`
- [x] T003 — Declarations: the node, link and unresolved shapes as `TypedDict`s, the stage names, and every function signature with a body that raises `NotImplementedError`; `links` joins the import and `_LAYERS`; a test that every top-level name of `links.py` follows the prefix rule and that none exists in an earlier module — file(s): `shipgate/scripts/_journal/links.py`, `shipgate/scripts/_journal/__init__.py`, `shipgate/tests/test_journal_links.py` — done when: the layout test and the whole suite pass, and the declarations are reviewed alone

## The extractor

- [x] T010 — Tests first: the documents of each home, a worklog classed before a PRD, an extra home, the front matter reader, the scoped ids, R1, R2, R3, `IMPLEMENTS` by `prd:` and by name (FR-001 to FR-004) — file(s): `shipgate/tests/test_journal_links.py` — done when: the tests fail on the declarations
- [x] T011 — Implement the read, the definitions and `IMPLEMENTS` — file(s): `shipgate/scripts/_journal/links.py` — done when: T010 passes
- [x] T012 — Tests first: R4 to R9, one test per fault of SC-002 that they close (several mappings, each range form, a wrapped Traceability line, a table row, a bold task id, a wrapped task line, a worklog whose PRD has another name, a result note), and an id on a task line (FR-005, FR-006, FR-007) — file(s): `shipgate/tests/test_journal_links.py` — done when: the tests fail first
- [x] T013 — Implement the plan, the Traceability section and the task-line ids — file(s): `shipgate/scripts/_journal/links.py` — done when: T012 passes
- [x] T014 — Tests first: R10 to R14 with the faults they close ("supersedes nothing", an ADR number that two plugins share, a file name that two tracked files share), a `status:` note with a bare number, a path cite, `related:`, the `:line` suffix, the section and the part of a mention, an unresolved record for each failing rule, and `via` on every link (FR-008 to FR-011) — file(s): `shipgate/tests/test_journal_links.py` — done when: the tests fail first
- [x] T015 — Implement the cites, the amend and supersede links, the file mentions with `git ls-files`, and the unresolved records — file(s): `shipgate/scripts/_journal/links.py` — done when: T014 passes
- [x] T016 — Tests first: the journal stage reads through a read-only connection, the last disposition per stream and key, R15, the stream's worklog from `design-committed` and from `task-done`, the sentence from the worklog, and a missing database (FR-001, FR-015) — file(s): `shipgate/tests/test_journal_links.py` — done when: the tests fail first
- [x] T017 — Implement the journal stage — file(s): `shipgate/scripts/_journal/links.py` — done when: T016 passes

## The queries and the command

- [x] T020 — Tests first for `uncovered`: each of the five classes on a fixture, a PRD with two worklogs, the counts, a PRD filter (FR-012) — file(s): `shipgate/tests/test_journal_links.py` — done when: the tests fail first
- [x] T021 — Implement the load, the `uncovered` statement and its two renders — file(s): `shipgate/scripts/_journal/links.py` — done when: T020 passes
- [x] T022 — Tests first for `bind`: the rank order, a mention in the Decision section, the amend chain over two steps, the requirements through a task, an untracked path in `unknown` (FR-013, FR-014) — file(s): `shipgate/tests/test_journal_links.py` — done when: the tests fail first
- [x] T023 — Implement `bind` — file(s): `shipgate/scripts/_journal/links.py` — done when: T022 passes
- [x] T024 — Tests first for `findings`: a rejected and a deferred finding from two streams, a later `fixed` that removes one, a key by suffix, a stream with no worklog (FR-015) — file(s): `shipgate/tests/test_journal_links.py` — done when: the tests fail first
- [x] T025 — Implement `findings` — file(s): `shipgate/scripts/_journal/links.py` — done when: T024 passes
- [x] T026 — Tests first for the command: the parser and its help with the word "experimental", text and `--json` with `"version": 1` for each query, exit 0, 1 and 2 as designed, a project with no documents, with a sidecar that declares no journal, with no database file and with no git repository, and no write: the project tree, the database bytes and the sandbox's configuration directory are the same after each action (FR-016, SC-004, SC-010) — file(s): `shipgate/tests/test_journal_links.py` — done when: the tests fail first
- [x] T027 — Register the command: the parser block, the `COMMANDS` entry and `links` in the no-resolution tuple of `main()` — file(s): `shipgate/scripts/_journal/cli.py`, `shipgate/scripts/_journal/links.py` — done when: T026 and T002 pass

## The export

- [x] T030 — Tests first: the `meta` line, the order, every line parses, unique ids, both ends of every link are nodes, the same bytes on a second run, the document part alone without a journal, and no question text on a decision node (FR-017, FR-018, SC-009) — file(s): `shipgate/tests/test_journal_links.py` — done when: the tests fail first
- [x] T031 — Implement `export`, with the cites, `related:`, every mention and the journal's event nodes — file(s): `shipgate/scripts/_journal/links.py` — done when: T030 passes

## The measures

- [x] T040 — Cost: time `links uncovered`, `links bind shipgate/scripts/signals.py` and `links findings shipgate/scripts/signals.py` as whole processes, the median of 5 runs, on the Python that runs the tests and on Python 3.9 when the machine has one; time `links export`; time `journal.py config db` again and compare with T001 (SC-003) — file(s): none — done when: each named query is under 200 ms, the start time rose by under 5 ms, and the numbers are under Deviations & notes; over the bar: profile, then build fewer links for that action, then revisit decision 3 of ADR 0046
- [x] T041 — Precision: a seeded sample of 100 links from `links export` on this repository, checked by hand against the line each one names; the result as counts by link type and the wrong ones by cause (SC-001) — file(s): none — done when: at least 95 are correct, or the stop rule's "keep nothing" is recorded
- [x] T042 — Records: `links uncovered` on this repository lists SC-018 and SC-019 of the approval-path PRD; read every `named-no-task` row and every id of a PRD with a Traceability section against the section (SC-006) — file(s): none — done when: both ids are listed and no listed id has a task in its section
- [x] T043 — Tests first, then the stage 0 script on a fixture with one case per query (FR-020) — file(s): `shipgate/tests/test_links_stage0.py`, `shipgate/evals/links_stage0.py` — done when: the tests pass after failing first
- [x] T044 — The 6 cases with their labels and the source of each label; send the labels to the lead and wait for the check; run stage 0 and record its table and the commit (FR-020, SC-007) — file(s): `shipgate/evals/links-stage0.json` — done when: the lead confirmed the labels and the result is under Deviations & notes

## Docs and release

- [x] T050 [P] — The README's journal command list with `links` marked experimental, what the export holds and the example tools that can load it; the glossary's "artifact graph"; one paragraph on stage 0 in the evals README (FR-019, FR-021) — file(s): `shipgate/README.md`, `shipgate/docs/glossary.md`, `shipgate/evals/README.md` — done when: the prose tests pass and the README copies no changelog entry
- [x] T051 — The version and the changelog entry: 0.49.0, or the next free minor on main at that moment (FR-021) — file(s): `shipgate/CHANGELOG.md`, `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` — done when: both manifest files hold the same version
- [x] T052 — Close the spike: the whole suite, a run of the new test module on Python 3.9 (SC-005), a check that main holds no other ADR 0046 (renumber this one if it does), a grep of the diff for private names (SC-011), and the stop-rule result with the number behind each measure in this worklog (FR-022) — file(s): `shipgate/docs/prd/artifact-graph.worklog.md` — done when: the result names one of the PRD's three outcomes

## Spend tasks (not build tasks)

- [ ] T060 — `[spend, not approved]` Stage 1 of the eval: two arms on one fixture, Opus only, one run per arm and case, 6 cases; about 5 to 8 USD by the evals README's cost table. Only after SC-007 passes and the user says go (SC-008) — file(s): none
- [ ] T061 — `[spend, not approved]` Stage 2: three runs on both session models for the cases where stage 1 shows a difference; at most 57 to 66 USD for all 6 cases, about 81 to 94 % of one 5-hour window. Only on a second go (SC-008) — file(s): none

Per case, what a fall changes:

| Case | Step | A fall changes |
| --- | --- | --- |
| 1 `bind` | design | the amend chain leaves `bind` |
| 2 `bind` | review | `bind` returns ADRs only, or goes |
| 3 `uncovered` | design | `uncovered` stays a records check with no skill wiring |
| 4 `uncovered` | review | the same |
| 5 `findings` | review | no wiring into the do-not-flag list |
| 6 `findings` | design | `deferred` leaves the output |

## Traceability

- FR-001 → T010, T011, T016, T017, T026
- FR-002 → T010, T011
- FR-003 → T010, T011
- FR-004 → T010, T011
- FR-005 → T012, T013
- FR-006 → T012, T013
- FR-007 → T012, T013
- FR-008 → T014, T015
- FR-009 → T014, T015
- FR-010 → T014, T015
- FR-011 → T014, T015
- FR-012 → T020, T021
- FR-013 → T022, T023
- FR-014 → T022, T023
- FR-015 → T016, T017, T024, T025
- FR-016 → T026, T027
- FR-017 → T030, T031
- FR-018 → T030, T031
- FR-019 → T050
- FR-020 → T043, T044
- FR-021 → T050, T051
- FR-022 → T052
- SC-001 → T041
- SC-002 → T012, T014
- SC-003 → T040
- SC-004 → T016, T026
- SC-005 → T003, T052
- SC-006 → T042
- SC-007 → T044
- SC-008 → T060, T061
- SC-009 → T030
- SC-010 → T026
- SC-011 → T052

## Deviations & notes (filled during implementation)

- 2026-12-04 — The design session ran no architect fan and no explorer fan. The spike is in
  a complex domain, so it explored by measurement with scratch code; the research note's
  four explorer findings stood in for the fan.
- 2026-12-04 — The note's third query ("documents that build on one ADR") is dropped by the
  user's answer to fork 1. One hop equals one grep; three hops return 51 of 125 documents.
- 2026-12-04 — The Records measure already has its confirmed gap: the user confirmed
  SC-018 and SC-019 of the approval-path PRD. T042 checks that the built command lists
  them.
- 2026-12-04 — Build start (T001). The base is main at `e63afe8`, shipgate 0.48.2. Every
  anchor of this plan exists by its words, ADR 0046 is free on main, and the version is
  0.49.0. The baseline suite: 2,937 tests pass in three runs (990, 1,200 and 747; 2
  skipped). The start of `journal.py config db`, the median of 9 runs as a whole process:
  81.3 ms on Python 3.15.2 and 80.3 ms on Python 3.9.6.
- 2026-12-04 — Deviation (T003): a `mode=ro` open of a WAL journal leaves an empty `-wal`
  file and a `-shm` file beside the database when none existed (checked on Python 3.15.2
  and 3.9.6). The database file's bytes stay the same, and the next journal write removes
  both files. `_codegraph.py` opens its index the same way. The command keeps `mode=ro`;
  the no-write test of T026 compares the database file's bytes and allows only these two
  names to appear beside it.
- 2026-12-04 — Deviation (T003): the parser of `links` lives in `links_add_parser` in
  `links.py`, so the parser block in `cli.py` is one call. Constants use the prefix
  `LINKS_` beside `links_`, `_links_` and `Link`. The orchestrator typed the declarations
  itself as the design freeze; workers type every body.
- 2026-12-04 — T003 shape review (one reviewer, shape lens, declarations alone): 1 HIGH,
  7 MEDIUM, 8 LOW. Fixed: the export stamp has a type (`LinkExportMeta`), `links_head`
  reads HEAD, `links_read_events` also returns the journal's highest seq, and
  `links_build` returns a `LinkBuild`; link types, node kinds, parts and missing parts
  are constants; a document of an extra home has the kind `doc`, so a home named `task`
  cannot pass for a task; `mentions` covers every document that is no ADR, so no link
  comes from two families; MENTIONS carries `n` and `n_decision`, counted once per
  document and file; an unresolved record from a journal event has the document
  `event:<seq>` and no line; the journal rows are `store.Event` and the last disposition
  comes from `fold._position_dispositions`; the read takes a kinds filter. Kept as is,
  at spike size: plain `str` fields beside the constants, no `Literal` aliases, and the
  two-value result of `LinkFiles.resolve`. Every report carries a `missing` list beyond
  the JSON of "The queries" (SC-010 needs it). The entry point is `links_command`, not
  `links_main`.
- 2026-12-04 — T044 labels, the lead's executive decision (journal seq 5579 and the next
  gate-decision). The first set was not confirmed: cases 3 and 4 were one fact found by
  the design session's own `uncovered` run, and cases 5 and 6 took their labels from the
  journal that `findings` reads. The confirmed set, each label from a record that no query
  wrote: (1) `bind shipgate/scripts/signals.py` → ADR 0017, from the review finding at
  `shipgate-0.24.0.worklog.md:276`; (2) the same file → `clarify-unknowns.md#FR-015`, from
  `clarify-unknowns.worklog.md:805`; (3) `uncovered approval-path.md` → SC-018, the
  user's confirmation; (4) `uncovered clarify-unknowns.md` → SC-010, from the Coverage
  note at `clarify-unknowns.worklog.md:652`; (5) `findings shipgate/scripts/journal.py`
  → `journal.py:1282` rejected, from `session-stream-attribution.worklog.md:454`; (6)
  `findings shipgate/hooks/_common.py` → `hooks/_common.py:126` deferred, from
  `observed-run-match.worklog.md:235`. Cases 5 and 6 follow a fixed rule: the oldest
  rejected line on the file with the most worklogs that hold such lines, and the oldest
  deferred line on the next file, from two worklogs older than two days. Two cases that
  rest on one fact count once.
- 2026-12-04 — T010 to T017 (one Opus worker, test first in four pairs). Red runs: 14, 23,
  21 and 9 failing tests, each for the right reason; green: 65 tests on Python 3.15.2 and
  on 3.9.6. On this repository the document families give 1,706 nodes, 5,940 links and
  433 unresolved records; with the journal (highest seq 5,595) 3,492 nodes and 9,209
  links, among them 316 findings (183 rejected, 133 deferred). A build in process, median
  of 5: `uncovered` 58.9 ms, `bind` 97.9 ms, `findings` 81.0 ms, every family 205.5 ms
  on 3.15.2; 73.0, 120.1, 99.1 and 258.1 ms on 3.9.6. Rules the build added, each with a
  test: a bare name that no tracked file has gives no record (a word like `0.14.0` is no
  path); records are kept once per document and token; a negation word between "amends"
  or "supersedes" and the number gives no link (ADR 0046 "amends neither ADR 0004 nor
  ADR 0001"); a `prd:` path that names no PRD gives a record, then the name rule applies;
  the finding sentence matches a whole path part (`/runs.py:210`, not `myruns.py:210`); a
  tie for the nearest ADR home chooses none; a heading inside a fenced code block is no
  heading. Decided on the worker's questions: with no git repository the extractors give
  no per-token record, because `missing` already says it (the next worker makes this
  change); `bind` reads no extra home; a name that many files share keeps its record; a
  suffix path in prose (`_journal/closeout.py:334`) stays unresolved, because R12 has no
  suffix rule (a known limit; about 44 records).
- 2026-12-04 — T020 to T031, first pass (one Opus worker, test first in five pairs; red
  runs 5, 6, 3, 25 and 6 failing). Three problems came back, and a fix round is open.
  (1) Apple's SQLite, which `/usr/bin/python3` uses, cannot open a WAL journal with
  `mode=ro` when no `-wal` and no `-shm` file exist. Decided: the read falls back to
  `immutable=1`, as `_open_ro` in `_codegraph.py` does; it is still never read-write, and
  a write during an `immutable=1` read can only make the read fail. The no-write test
  ignores the `-shm` file's bytes (a reader of a WAL database writes there) and wants a
  new `-wal` file empty. (2) The start of every `journal.py` call rose by 8 to 15 ms (an
  A/B on two copies of the plugin, `config db`, medians of 15 runs: 80.0 to 93.7 ms with
  `links`, 71.9 to 83.6 ms without), because `links.py` imports `subprocess`, `bisect`
  and `unicodedata` at module level. Decided: those imports move to first use, and a test
  pins the module's top-level imports. (3) Whole-process medians of 5 on Python 3.15.2:
  `uncovered` 173.9 ms, `bind` 227.4 ms, `findings` 202.9 ms. Decided, by T040's rule:
  profile, then build fewer links; `links_build` may take an optional `focus` (the files
  a query asks about), and a test proves each focused answer equals the unfocused one.
  Also decided: `bind` keeps full task ids in its JSON; JSON1 is accepted, because the
  journal's schema already needs it; an `uncovered` argument that names no PRD prints one
  line to standard error and exits 0. Main moved to `39c9b6b` (#119, the test sandbox and
  docs only; no version change and no shared file).
- 2026-12-04 — T043 (one Opus worker, test first): `shipgate/evals/links_stage0.py` and 19
  tests; the red run failed 18 for the right reason (the script was missing). The case
  file's checks exit 2: a version other than 1, a missing field `label_source`, an
  expected kind that does not fit the query (`bind` takes an ADR or a requirement,
  `uncovered` a requirement, `findings` a finding). In "N of M facts", M counts the
  distinct facts of the case file. Globs use `Path.glob`, so `*` does not cross `/`. A
  query that fails gives an error row, the other rows still print, and the script exits 1.
- 2026-12-05 — T020 to T031, fix round closed (the same worker). (1) The read opens with
  `mode=ro`; when that open or its first read fails, it opens again with
  `mode=ro&immutable=1` (`_links_open_ro`), so no open can be read-write; a test forces the
  fallback and checks every URI. (2) `subprocess`, `bisect` and `unicodedata` load on
  first use, and a test pins the top-level imports of `links.py` to an allow-list. A/B of
  `config db` on two copies of the plugin, medians of 15 runs, three times: +2.8, +2.0 and
  +1.1 ms on Python 3.15.2; +2.7, +1.8 and -0.1 ms on 3.9.6 (bar: 5 ms). (3) `bind` and
  `findings` pass `focus` (the files asked about) to `links_build`; a focused `bind` reads
  requirements only from the worklogs with a task that touches a focus file and from
  their PRDs; the finding sentence comes from one index per worklog; `links_load` reuses
  one JSON encoder. Tests prove the focused answers equal the unfocused ones, and on this
  repository 45 files under `shipgate/scripts` and `shipgate/hooks` gave 0 differences.
  (4) An `uncovered` argument that names no PRD prints one line to standard error. The
  no-write tests run the command with `PYTHONDONTWRITEBYTECODE=1`: the Python that macOS
  ships writes bytecode caches of the standard library under the home directory on the
  first import of a module, and with imports on first use a `links` call can be that
  first import. That write is the interpreter's, not the command's.
- 2026-12-05 — T040, Cost (SC-003), on this repository, whole processes, the median of 5
  runs: `links uncovered` 143.2 ms, `links bind shipgate/scripts/signals.py` 162.2 ms,
  `links findings shipgate/scripts/signals.py` 145.3 ms on Python 3.15.2 (the Python that
  runs the tests); 158.7, 172.4 and 133.2 ms on Python 3.9.6. Each is under 200 ms. The
  export, exempt, prints 243 ms (3.15.2) and 288 ms (3.9.6). The start of every
  `journal.py` call, `config db` on two copies of the plugin with and without `links`,
  medians of 15 runs interleaved three times: 65.7 against 62.5, 66.3 against 66.8, and
  64.6 against 64.2 ms, so +3.2, -0.5 and +0.4 ms (bar: under 5 ms). Against T001's
  baseline (81.3 ms), the machine's own start time moved more than `links` adds, so the
  A/B is the measure, not the T001 number.
- 2026-12-05 — T041, Precision (SC-001): a sample of 100 links from `links export` on
  this repository, `random.Random(113).sample` over the export's links (3,498 nodes, 9,233
  links, 454 unresolved records, journal seq 5,621), checked by hand: 100 correct, 0
  wrong, 0 unclear. By type: COVERS 14, IN 14, MENTIONS 14, PROVES 13, TOUCHES 10,
  RELATED 8, TRACES 7, ON 6, CITES 5 (2 by path, 3 in prose), DEFINES 4, PLANS 4,
  IMPLEMENTS 1. A document link was read against the line it names, a wrapped item read
  whole; the 33 journal links were checked against their event rows (IN: the event's
  stream; PROVES: a task id of the verify-run, in the stream's worklog; ON: a key of the
  dispositions that resolves to the file). One note, not an error: a RELATED link names
  the first line that holds the path in the front matter (a `worklog:` key), not the
  `related:` item two lines below. After the fix round all 100 links are in the export
  with the same `via` and line.
- 2026-12-05 — T042, Records (SC-006): `links uncovered` lists 154 of 724 ids: no-worklog
  23, named-no-task 12, no-traceability 117, partial-traceability 2, absent 0.
  SC-018 and SC-019 of `approval-path.md` are the 2 partial-traceability ids:
  `approval-path.worklog.md` has the section and does not name them, and
  `confirming-question.worklog.md` implements the same PRD with no section. Each of the
  12 named-no-task rows, read against its section, names the id with no task ("→
  review", "→ after the release", "withdrawn", "→ the #35 retro"). No listed id has a
  task in its section. The design session's scratch count was 163, with 126
  no-traceability; R1 and R2 give 9 fewer.
- 2026-12-05 — T044, Use stage 0 (SC-007), `python3 shipgate/evals/links_stage0.py` on
  the working tree over `e63afe8`, the 6 labels the lead confirmed:

  | # | Query | Grep hits | Answer size | Grep holds | Query holds | Fact |
  | --- | --- | --- | --- | --- | --- | --- |
  | 1 | bind | 298 | 48 | yes | yes | adr-0017-on-signals |
  | 2 | bind | 298 | 48 | yes | no | fr015-on-signals |
  | 3 | uncovered | 30 | 3 | no | yes | approval-path-gap |
  | 4 | uncovered | 9 | 30 | yes | yes | clarify-unknowns-sc010 |
  | 5 | findings | 749 | 39 | yes | no | json1-rejected |
  | 6 | findings | 60 | 4 | yes | yes | space-path-deferred |

  Only the query holds the item in 1 of 6 cases, 1 of 6 facts: stage 0 fails (bar: 2).
  Stage 0 shows what each side can see with one fixed recipe; it does not show that a
  model would use the query. Why each case went as it did: (1) ADR 0017 names
  `signals.py`, so the grep holds it too. (2) The query misses FR-015: the worklog of
  `clarify-unknowns.md` maps its ids in a `## Coverage` section with a colon form
  ("FR-015: T010, T011"), not in `## Traceability` with arrows, so R6 and R7 do not read
  it; the grep holds through the label's own finding line. (3) Only the query holds: the
  class `partial-traceability` names SC-018, and no line of the worklog names it. (4) Both
  hold: the label's own record ("SC-010 has no task") is in the grep's glob. (5) The query
  misses: the journal holds no disposition for `journal.py:1282` (its stream recorded
  none). The grep's only holding line is this worklog's own T044 note, which names the
  key and "rejected"; without that line the grep misses too, so the count does not
  change. (6) Both hold: the label line names the key and "deferred", and the journal
  holds the key as deferred (stream `fix/81-observed-run-match`).
- 2026-12-05 — The stop rule, read on the numbers (FR-022, to be confirmed by the user
  through the lead): SC-001 holds (100 of 100), SC-003 holds (143.2, 162.2 and 145.3 ms),
  SC-006 holds (SC-018 and SC-019 listed), and SC-007 fails (1 of 6 facts). That is the
  outcome "keep only the export and `uncovered`": `bind` and `findings` would leave the
  command. Nothing is removed until the user decides. SC-008 does not run: it needs stage
  0 to pass.
- 2026-12-05 — The user's decision, relayed by the lead (journal seq 5650): the outcome
  "keep only the export and `uncovered`". A worker removed `bind`, `findings`, their
  renders, report shapes, parser actions, SQL, tests and the `focus` parameter, test
  first (red: 6 and 15 failing; green: 99 and 22 tests on Python 3.15.2 and 3.9.6);
  `links.py` went from 1,962 to 1,698 lines. The export keeps every family: the old and
  the new code print the same bytes on the same tree (13,218 lines). Stage 0 keeps its six
  cases: the four `bind` and `findings` cases carry a `recorded` answer of 2026-12-05,
  the script takes their query side from it and runs no query, and the grep side runs
  live; a `bind` or `findings` case with no recorded answer exits 2. The re-run gives the
  same table. `links uncovered` now takes 142.3 ms (3.15.2) and 162.7 ms (3.9.6). The
  PRD has a status table per FR and SC, and ADR 0046 an amendment.

- 2026-12-05 — T052: the whole suite in three runs, 3,058 tests (990, 1,299 and 769; 2
  skipped), all OK; the two new test modules on Python 3.9.6 (99 and 22 tests, OK); main
  (`39c9b6b`) holds no ADR 0046 and is still at 0.48.2, so the number and the version
  0.49.0 stand; a grep of the diff and the new files for private names and machine paths
  finds none. The outcome line is the section "Result of the stop rule" above.


## Result of the stop rule (FR-022)

**Outcome: keep only the export and `uncovered`.** The numbers behind each measure:

| Measure | Result | Bar | Holds |
| --- | --- | --- | --- |
| SC-001 precision | 100 of 100 links correct by hand (seed 113) | at least 95 | yes |
| SC-003 cost, whole process, median of 5, Python 3.15.2 | `uncovered` 143.2 ms, `bind` 162.2 ms, `findings` 145.3 ms (3.9.6: 158.7, 172.4, 133.2 ms); start of every call +3.2, -0.5, +0.4 ms | under 200 ms; under 5 ms | yes |
| SC-006 records | SC-018 and SC-019 of the approval-path PRD listed | both listed | yes |
| SC-007 use, stage 0 | 1 of 6 facts where only the query holds the item | at least 2 | no |
| SC-008 use, paid | not run: it starts only after stage 0 passes | — | — |

Stage 0 shows what each side can see with one fixed recipe; it does not show that a model
would use the query. `uncovered` and `export` ship as shipgate 0.49.0, experimental. No
skill, agent or hook calls them. No work starts on a graph engine adapter. Follow-ups, each
a new issue if wanted: the template ideas above, with the second Traceability form first.

## Review round 1

The workflow fan (run `wf_113c8b8d-5c9`; lenses correctness, conventions and design,
simplicity and security, shape; no canon lens: the config names no style skill) found 55,
48 after the dedupe, 33 above the floor; no BLOCKER or HIGH, so no refuter ran. A briefed
security pass read all 16 changed files and found nothing at confidence 8 or above; its one
Low is S4 below. Fixed in the round:

- S1 MEDIUM `_journal/links.py:403` — an inline front-matter list `related: ["a", "b"]` was read as one string, so the RELATED links of ADRs 0001 to 0013 were lost.
- S2 MEDIUM `_journal/links.py:307` — `LinkBuild.files` had no reader after `bind` and `findings` left.
- S3 MEDIUM `_journal/links.py:1669` — an unreadable settings file exits 1, and the help and the README said only 0 and 2.
- S4 MEDIUM `_journal/links.py:433` — a home glob with `..`, or a symlink that points out of the project, read a file outside the project.
- S5 MEDIUM `_journal/links.py:232` — R15 had two definitions: the tested `by_suffix` and the private `_suffix_hits` that production called.
- S7 MEDIUM `_journal/links.py:113` — a finding's status was matched with `startswith`, though the fold returns exact vocabulary states.
- S8 MEDIUM `_journal/links.py:84` — the constants of link types, node kinds, parts and missing parts were read by no code and no test (S12, LOW, the same point).
- S9 MEDIUM `shipgate/README.md:297` — the README, the changelog and the module docstring said each call loads SQLite and reads git; `uncovered` reads no git, and the export uses no SQLite.
- S10 MEDIUM `adr/0046-the-artifact-graph-is-built-per-call-and-never-stored.md:63` — the amendment left decision 3 on SQLite as it was, though its recursive query left with `bind`.
- S13 LOW `prd/artifact-graph.worklog.md:706` — the dated T052 note sat under "What changed".
- S19 LOW `evals/README.md:467` — one line of the stage 0 result was not wrapped.

### Rejected findings

- `_journal/links.py:923` (LOW 85): the walk back from each `.md` in path cites is quadratic only on a crafted line; the measured cost is inside the bar, and DoS is out of scope.
- `_journal/links.py:346` (LOW 80): the heading pattern's backtracking on a long heading line is the same class; no document here comes near it.
- `_journal/links.py:1357` (LOW 70): the per-family selection still carries the 200 ms bar of `uncovered`, so it did not outlive its use.
- `_journal/links.py:1626` (LOW 60): `--db` after `uncovered` is the same flag every journal command accepts and ignores when it reads no journal, as `vocab` does.
- `_journal/links.py:496` (LOW 60): the journal package cannot import `_codegraph.py`, so the read-only open is a copy by design; its fallback keeps `mode=ro` on purpose (ADR 0046 amendment).
- `_journal/links.py:173` (MEDIUM 82, deferred): the source of an unresolved record or a link is a node id, a document path or `event:<seq>`; a split into two record shapes changes the export's version 1 contract, so it waits for the spike to go on.
- `_journal/links.py:673` (LOW 88, deferred): a task is an anonymous tuple; a named shape waits for the spike to go on.
- `_journal/links.py:137` (LOW 85, deferred): `LinkDocument.front` is typed `Dict[str, Any]`, wider than its str and list values.
- `_journal/links.py:744` (LOW 85, deferred): two helpers take `match: Any` where a regex match is meant.
- `_journal/links.py:703` (LOW 82, deferred): the id formats of tasks, streams and events are built inline at many sites.
- `_journal/links.py:149` (LOW 80, deferred): `flag` and `n` mean something only for one node kind and one link type.
- `_journal/links.py:293` (LOW 80, deferred): `LinkExportMeta.record` is typed `str` for the one value `"meta"`.
- `_journal/links.py:1132` (LOW 75, deferred): a definition bullet inside a fenced code block becomes an id; no document here has one.
- `_journal/links.py:1444` (LOW 75, deferred): the class names of `uncovered` are spelled again in its SQL and render.
- `_journal/links.py:207` (LOW 75, deferred): the leading `./` strip and the document's top directory are computed in several places.
- `_journal/links.py:858` (LOW 70, deferred): a negation before the verb ("neither amends ADR 0002") still gives a link; a known limit beside the worklog's others.
- `_journal/links.py:936` (LOW 65, deferred): a URL that ends in an ADR file name gives an unresolved record, while RELATED skips URLs.
- `_journal/links.py:1477` (LOW 65, deferred): `_links_scope` keeps reuse logic for a connection that runs one query.
- `_journal/links.py:337` (LOW 65, deferred): the pattern table is a string-keyed dict, so a key typo fails at run time.
- `_journal/links.py:75` (LOW 70, deferred): the action names are written in the family map and again in the parser.

## Review round 2

One reviewer carried every lens and the shape lens over the round 1 fixes (no commit
between rounds, so it read the current files). It confirmed S1, S2, S3, S4, S5, S7, S8,
S9, S10, S13 and S19 fixed, each with its line or test, and probed S4 on Python 3.15.2 and
3.9.6 (`..` in any part, an absolute pattern, symlinked files and directories that point
out, a symlink loop: nothing outside the project is read). The tests: 112 and 22 on both
Pythons; two exports are the same bytes. New findings, all LOW; the one in a document is
fixed, the seven in code and tests are deferred to the follow-up list, because the round
cap leaves no review for a third code change:

- R2-1 LOW `adr/0046-the-artifact-graph-is-built-per-call-and-never-stored.md:9` — the status line named decisions 2 and 7, and the amendment changes 1, 2, 3, 4 and 7; fixed.

### Rejected findings

- `_journal/links.py:411` (LOW 80, deferred): an inline list in `title:` or `status:` becomes a list, so the label or the R11 status clause is dropped; YAML reads it the same way, and no document here has one.
- `_journal/links.py:428` (LOW 75, deferred): an apostrophe or an escaped quote inside an unquoted flow item joins two items into one unresolved record.
- `_journal/links.py:106` (LOW 45, deferred): no test pins every `via` of the build to `LINKS_VIA_RANK`; an unknown one would raise on a second source of the same link.
- `tests/test_journal_links.py:275` (LOW 85, deferred): the absolute pattern, the symlink loop and a raising `resolve()` of the S4 fix have no test; the reviewer's probe showed each one works.
- `_journal/links.py:486` (LOW 25, deferred): the containment check and the read are two steps, so a writer of the project tree could swap a symlink between them.
- `_journal/links.py:128` (LOW 70, deferred): `LINKS_EXIT_CODES` is help text that writes the exit digits again beside the vocabulary's constants.
- `_journal/links.py:244` (LOW 60, deferred): the caller of `suffix_hits` repeats the `known` guard that an empty `paths` already gives.

## What changed

- `journal.py links uncovered` lists each FR and SC id that no task covers, with a class;
  on this repository 154 of 724, among them the confirmed gap SC-018 and SC-019.
- `journal.py links export` prints the artifact graph as JSON lines: documents, ids,
  tasks, files, streams, decisions, verify runs and findings, with an unresolved record
  for each token it cannot scope; the same bytes on two runs.
- Both are experimental and read-only: the journal opens with `mode=ro` (and
  `immutable=1` where Apple's SQLite needs it); nothing in the plugin calls them.
- `bind` and `findings` were built, measured and removed by the stop rule: stage 0 found
  1 of 6 facts, under its bar of 2.
- `evals/links_stage0.py` keeps the record of that measure; shipgate 0.49.0.
