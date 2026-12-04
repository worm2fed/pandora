---
title: RelateDB as a knowledge layer for shipgate — a spike
date: 2026-12-04
status: research note — informs a PRD/ADR, decides nothing by itself
sources:
  - https://relatedb.ai/
  - https://relatedb.ai/llms.txt
  - https://relatedb.ai/docs/llms.txt
  - https://github.com/relatedb/relate
  - https://neo4j.com/press-releases/announcing-relate-by-neo4j/
  - ./2026-10-19-codegraph-vs-signals.md
  - ./2026-09-25-tearags-vs-shipgate.md
  - ../adr/0001-sqlite-flow-journal.md
  - ../adr/0004-code-signals-on-demand-stdlib-script.md
  - ../adr/0007-codegraph-as-detected-structure-provider.md
---

# RelateDB as a knowledge layer for shipgate

## Recommendation

1. **Do not adopt RelateDB in shipgate now**, as a required layer or as an optional
   adapter. It replaces nothing that shipgate has today.
2. **The knowledge-layer idea is sound, and its value is in the extractor, not in the
   engine.** shipgate's artifacts already hold the links (FR and SC ids, task ids, ADR
   citations, event references). No script reads them. At shipgate's size (about 1,400
   nodes and 3,400 edges for this repository's docs) SQLite gives the same answers as
   RelateDB in under 1 ms, with no new dependency.
3. **Run a time-boxed spike on the artifact graph in SQLite** (2 working days, this
   repository only). It has named success measures and a stop rule (see **Options**).
4. **Keep RelateDB as the user's own exploration tool.** A neutral export of nodes and
   edges loads into RelateDB in 0.45 s. The user then gets Cypher, an MCP server and a
   graph browser, and the plugin depends on nothing.
5. **The journal stays the position of record.** RelateDB allows one writing process per
   store. This repository had 4 live streams written by other sessions when the spike
   started.

All facts below were read or measured on 2026-12-04. "Verified" means this spike checked
the fact in a primary record or by a run. "Vendor" means only the vendor says it.

## Why this note

The 2026-09-25 note split code intelligence into three axes: historical, structural and
semantic. The 2026-10-19 note put the optional `codegraph` CLI behind `signals.py` for the
structural axis. Neither note looked at a fourth thing: the graph of what shipgate itself
produces (PRDs, ADRs, worklogs, events).

RelateDB is a new embedded graph database. The questions were:

- Can it hold git history and give the blast radius?
- Can it hold the graph of shipgate's documents?
- Does it replace codegraph?
- What are the pros and cons, and what can or should it replace?

## What RelateDB is

The product name is **Relate by Neo4j**. The CLI is `relate`. The site is relatedb.ai.

| Property | Value | Status |
| --- | --- | --- |
| Owner | Neo4j, Inc. The licence appendix reads "Copyright 2026 Neo4j, Inc.". The macOS binary is signed "Developer ID Application: Neo Technology, Inc." and notarized. Neo4j calls it a Labs project | verified: [LICENSE](https://raw.githubusercontent.com/relatedb/relate/main/LICENSE), `codesign` and `spctl` on the v1.5.0 binary, [press release](https://neo4j.com/press-releases/announcing-relate-by-neo4j/), [Labs page](https://neo4j.com/labs/genai-ecosystem/relate/) |
| Data model | Property graph: nodes with labels, typed relationships, properties on both. One graph for each store | verified by a run |
| Query language | Cypher (openCypher, Cypher 25, GQL alignment). Variable-length paths, full-text `SEARCH`, vector `SEARCH`, geospatial | verified for paths and full-text; vendor for the rest ([llms.txt](https://relatedb.ai/llms.txt)) |
| Engine | Rust. The whole graph is in memory. No buffer pool, no spill to disk | vendor ([limitations](https://relatedb.ai/docs/reference/limitations.md)) |
| Storage | A WAL with fsync, plus one snapshot codec: Parquet, JSON or a folder of markdown notes. A store is a directory, one `.rl` file, or `:memory:` | verified for `.rl`; vendor for the rest |
| Where it runs | Local only. In process (library) or as a CLI. `relate serve` binds to loopback. No cloud service, no account, no pricing page (`/pricing` returns 404) | verified |
| Licence, price | Apache-2.0. Free | verified ([repo metadata](https://api.github.com/repos/relatedb/relate)) |
| Platforms | macOS amd64 and arm64, Linux amd64 and arm64 (glibc 2.35 or later), Windows x64 | vendor; the spike ran macOS arm64 only |
| Install weight | CLI binary: 31.9 MB (macOS arm64), 35.4 to 39.0 MB (Linux), 37.3 MB (Windows). Python wheel `relate-db`: 9.8 to 11.0 MB, native, tag `cp39-abi3` | verified ([v1.5.0 assets](https://api.github.com/repos/relatedb/relate/releases)) |
| How data gets in | Cypher writes, `LOAD CSV`, `relate import` (CSV, Parquet), `--fetch-params` (a JSON file or URL), `relate pull` from Neo4j, and extensions | verified for `--fetch-params` and extensions |
| Ingest of git history | The first-party extension `git-to-graph` 0.14.0. It runs one `git log` | verified by a run |
| Ingest of markdown | No parser of links or ids. `fs-to-graph` loads each file as one `:File` node with its text and a full-text index. The markdown codec needs its own layout: one note for each node, links in frontmatter | verified for `fs-to-graph`; vendor for the codec ([guide](https://relatedb.ai/docs/guides/storage/obsidian-vault.md)) |
| Ingest of code | None. No parser, no symbols, no import edges | verified ([fs-to-graph guide](https://relatedb.ai/docs/guides/extensions/fs-to-graph.md), run) |
| Embeddings | It stores and searches vectors. It makes none. The host must bring an embedding model | verified ([agent memory guide](https://relatedb.ai/docs/get-started/agent-memory.md)) |
| Agent access | CLI with JSON output; an MCP server (`relate serve --mcp stdio`) with 3 tools: `get_schema`, `read_cypher`, `write_cypher`; HTTP and Bolt; a skill bundle (`relate skill install`) | verified for CLI and MCP |
| Concurrency | One writing process for each store. A second opener gets exit code 5. A `.rl` file refuses even a read-only opener while a writer holds it | verified by a run |

### Maturity

| Fact | Value | Source |
| --- | --- | --- |
| Public age | Repository created 2026-11-04. Press release 2026-11-11. Earlier name: `cypherlite` | [repo metadata](https://api.github.com/repos/relatedb/relate), [changelog](https://relatedb.ai/docs/changelog.json) |
| Releases | 12 engine releases in 28 days, 0.1.0 (2026-11-09) to 1.5.0 (2026-12-01) | [changelog](https://relatedb.ai/docs/changelog.json) |
| Breaking changes | Every release from 0.16.1 to 1.5.0 lists at least one. The project page says releases after 1.0 "have not held to" semantic versioning | [changelog](https://relatedb.ai/docs/changelog.json), [project page](https://relatedb.ai/docs/reference/project.md) |
| Store format | Migrates forward on open. "There is no downgrade: an older binary rejects a store a newer one has opened." | [project page](https://relatedb.ai/docs/reference/project.md) |
| Contributors | 10. Two hold 1,059 of 1,127 commits (94 %). Four profiles state Neo4j as the employer | [contributors](https://api.github.com/repos/relatedb/relate/contributors) |
| Outside contributions | Issues only. Pull requests are off for accounts without write access | [project page](https://relatedb.ai/docs/reference/project.md) |
| Activity | 733 stars, 64 forks, 20 open and 48 closed issues, 1,208 pull requests | GitHub API |
| Shipped bugs, then fixed | A `DELETE` that removed every node of a label past 10,000 targets (fixed in 1.3.0). `MERGE` that dropped repeated `SET` clauses (fixed in 1.5.0) | [changelog](https://relatedb.ai/docs/changelog.json) |
| Support | No release cadence and no support period are published. Neo4j Labs projects carry no SLA | [project page](https://relatedb.ai/docs/reference/project.md) |
| Independent coverage | Thin. Three Hacker News stories with 5, 4 and 1 points. One trade article that restates the vendor. No third-party benchmark found | [HN search](https://hn.algolia.com/api/v1/search?query=relate%20neo4j&tags=story) |

The owner changes the usual "young vendor" risk. Neo4j is an established graph database
company, so the product is not likely to vanish for lack of money. The risks that stay are
a Labs status with no support promise, a storage layout that changed in four releases of
the first month (0.1.1, 0.1.3, 1.2.0, 1.5.0), and a product plan the vendor has not
stated. The CLI has `relate push` and `relate pull` to Neo4j and
Aura, so a paid path is one command away.

### What leaves the machine

The brief for this spike assumed a cloud dependency. There is none. These are the network
calls, all from the vendor's own page ([privacy and telemetry](https://relatedb.ai/docs/reference/privacy-and-telemetry.md)).
The spike did not check them on the wire.

- **Telemetry is on by default in the CLI binary.** It posts to `api.mixpanel.com`. An
  event carries the command word, a success flag, the output mode, the operating system,
  the version, a random install id and an `invoker` field (`agent`, `ci` or `human`). The
  vendor says query text, store paths and parameter values are never sent. The first
  command on a new install sends an event before any notice appears.
- `DO_NOT_TRACK=1`, `RELATE_TELEMETRY=0` or `relate telemetry off` turns it off. The spike
  ran with both variables set, and `relate telemetry status` printed
  `disabled (DO_NOT_TRACK)`.
- The Python, Node.js, Java, Go and Rust clients and the WASM build send nothing.
- `relate upgrade`, `relate extension install`, `--load <url>`, `--fetch-params <url>`,
  `pull` and `push` reach the network only when a person runs them.
- The CLI writes outside the project: `~/.config/relate/` (state, config, telemetry spool,
  extensions). The installer writes `~/.local/bin/relate`. `relate skill install` writes
  into the skills directory of every detected agent, and `relate upgrade` refreshes those
  copies without a prompt.

## Git history and blast radius

The vendor uses "blast radius" for two things, and neither is shipgate's.

- The cookbook recipe [dependency blast radius](https://relatedb.ai/cookbook/dependency-blast-radius/index.md)
  walks **package** dependencies from deps.dev and OSV advisories. It reads no source code
  and no git history.
- The `git-to-graph` extension gives **co-change**: the files that changed in the same
  commits.

shipgate's blast radius is the set of files that import a changed file, directly or
through other files (`shipgate/scripts/signals.py:1413-1441`, a reverse BFS with no depth
cap). RelateDB cannot compute that, because it has no code parser.

| | `git-to-graph` 0.14.0 | `signals.py` |
| --- | --- | --- |
| Source | one `git log` of `HEAD` | one `git log --no-merges -M --name-status` of `HEAD` (`signals.py:722-725`) |
| Nodes and edges | `:Person`, `:Commit`, `:File`; `AUTHORED`, `TOUCHED`, `CO_CHANGED {count}` | none kept; rows are computed for each call |
| Commit count for each file | yes, by query | yes (`signals.py:1455-1493`) |
| Fix rate | by a query on the commit subject | yes, with a configurable pattern and a floor of 3 commits (`signals.py:146-149`, `:181`) |
| Age, staleness, authors, top-author share | by query | yes |
| Risk labels relative to the repository | no | yes, quartiles (`signals.py:806-843`) |
| Time window | fixed at import; a new window needs a new store | a flag, 12 months by default (`signals.py:144`) |
| Renames | not followed. A renamed file becomes two `:File` nodes (measured) | followed with `-M` and an alias map (`signals.py:785-790`) |
| Lines added and removed | no | no |
| Merge commits, branches, tags | no | no |
| Co-change of file pairs | **yes** | **no**; no co-change code exists in shipgate |
| Import-graph blast radius | no | yes, by regex for TS/JS, Python and Go, or from the code graph |
| Tests a diff reaches | no | yes, with the code graph (`shipgate/scripts/_codegraph.py:809-834`) |
| Author identity in the output | names and emails in the store | never in the output |
| Freshness | stale until the next import | always current |
| Limits | refuses a `git log` over 128 MiB or over 5,000,000 pairs | bounded by SC-001: under 15 s for 20,000 commits (`shipgate/docs/prd/code-signals.md:136-138`) |

Against a plain `git log` walk, the graph adds one thing: the pairs are stored, so a query
costs 20 ms instead of a new walk. It adds no information that the walk does not hold.

### The vendor's evidence

A Neo4j developer blog post ([2026-11-18](https://neo4j.com/blog/developer/your-coding-agent-can-read-the-code-give-it-the-history-with-relate-by-neo4j/))
reports 12 agent sessions on FastAPI (8,102 commits, a 4.6 s import, a 30 MB store). The
agents with the graph named three sibling modules that co-change with the edited file. The
agents without it did not. The comparison has one large gap: **the "code only" arm had the
`.git` directory removed.** It compares a graph with no history at all. It does not compare
a graph with an agent that can run `git log`. The post states its other limits itself: one
repository, two tasks, one model, and co-change is correlation.

## Hands-on trial

The local mode needs no account, so the spike ran it on this repository only.

What ran:

1. Downloaded `relate-darwin-arm64` v1.5.0 and `SHA256SUMS` from the GitHub release into a
   scratch directory. The SHA-256 matched. `spctl` accepted the binary as notarized.
2. Every run had `HOME` and `XDG_CONFIG_HOME` set to a scratch directory, with
   `RELATE_TELEMETRY=0` and `DO_NOT_TRACK=1`.
3. `relate extension install git-to-graph` and `relate extension install fs-to-graph`
   (two network downloads from the signed channel: 2.1 MB and 0.7 MB).
4. `relate run git-to-graph . -d code.rl` and `relate run fs-to-graph shipgate/docs -d code.rl`.
5. A scratch Python script parsed `shipgate/docs` into nodes and edges. It loaded them
   into SQLite and into a second RelateDB store. A second script ran five questions on
   both.
6. `relate serve --mcp stdio --read-only` took four JSON-RPC calls from a script.
7. A lock test: one process held a `.rl` store as writer while a second tried to open it.

Nothing was uploaded. No account or key was made. The binary, the stores and the scratch
home were removed at the end. `signals.py` built a `.codegraph/` index in the worktree as a
side effect of one comparison run; it was removed too.

### Git history

| Measure | Value |
| --- | --- |
| Commits in this repository | 227, of which 174 are not merges |
| Import | 174 commits, 1,112 files, 3,038 `TOUCHED`, 12,709 `CO_CHANGED` in 0.75 s |
| Store size | 2.8 MB |
| CLI cold start (`RETURN 1`) | 10 ms |
| Co-change query for one file | 20 ms wall |
| Commit counts for `shipgate/scripts/*` | equal to `signals.py hotspots`, file for file (25, 14, 9, 6, 6, 6) |
| `signals.py hotspots shipgate/scripts` | 0.80 s warm; 4.49 s on the first call, which built the code graph index |

Findings:

- **Co-change is the one new signal, and 12 lines of standard-library Python give the same
  result.** A scratch script ran `git log --no-merges --name-only`, counted the pairs with
  `itertools.combinations` and skipped commits over 50 files. It returned the same 12,709
  pairs and the same top six partners of `signals.py`, in 114 ms.
- **Raw co-change is noisy.** The top three partners of `signals.py` are the two version
  files and the changelog (11 commits each). The first useful partner is its test file
  (9 of 14 commits). A real feature needs a filter.
- **The path join is fragile.** `git-to-graph .` wrote `./shipgate/...`. `fs-to-graph
  shipgate/docs` wrote `shipgate/docs/...`. The two imports did not join. The vendor's
  guide says both must use the same directory argument.
- **Renames split history.** `evals/09-blast-radius-diff/prompt.md` and its new name
  `probe.md` are two nodes with 1 commit each. `git log --follow` gives 2 for the file.

### Artifact graph

The scratch parser read the 108 markdown files under `shipgate/docs`. It found:

| Nodes | Count | Edges | Count |
| --- | --- | --- | --- |
| ADR | 45 | `COVERS` (task → FR or SC, from `## Traceability`) | 865 |
| PRD | 23 | `MENTIONS` (document → file path in backticks) | 673 |
| worklog | 34 | `DEFINES` (PRD → FR or SC) | 570 |
| research note, other | 6 | `TOUCHES` (task → file) | 516 |
| FR | 408 | `PLANS` (worklog → task) | 500 |
| SC | 194 | `CITES` (document → ADR) | 250 |
| task | 500 | `IMPLEMENTS` (worklog → PRD) | 21 |
| file | 178 | `AMENDS` (ADR → ADR) | 6 |
| **total** | **1,388** | **total** | **3,401** |

Load time: 0.03 s into SQLite (2.5 MB with an FTS5 copy of the text), 0.45 s into RelateDB
(1.3 MB).

| Question | Rows | SQLite, in process | RelateDB engine | RelateDB CLI wall | SQL chars | Cypher chars |
| --- | --- | --- | --- | --- | --- | --- |
| Q1 Which ADRs name the files this diff touches? | 3 | 0.19 ms | 0.80 ms | 16 ms | 139 | 109 |
| Q2 Which FR and SC ids does no task cover? | 237 of 602 | 0.52 ms | 2.07 ms | 17 ms | 134 | 107 |
| Q3 Which documents build on ADR 0004 within 3 hops? | 18 | 0.26 ms | 0.86 ms | 16 ms | 247 | 117 |
| Q4 Which requirements govern one file? | 8 | 0.25 ms | 0.69 ms | 16 ms | 284 | 157 |
| Q5 Text search, then one hop to the cited ADRs | 1 | 0.74 ms | 14.77 ms | 31 ms | 294 | 231 |

Findings:

- **Both stores gave the same rows for all five questions.** Q3 is a recursive CTE in
  SQLite and a variable-length path in Cypher.
- **Cypher is 21 to 53 % shorter.** That matters when a model writes the query. It does
  not matter for a named query that a script holds.
- **SQLite is faster in process.** A new Python process costs about as much as the
  RelateDB CLI start, so the wall times are close.
- **The parser is the work.** It is 130 lines, and it is the same for both stores. It
  also showed the weak points of today's conventions:
  - FR and SC ids are scoped to their PRD. `FR-001` exists in every PRD, so a graph key
    must be `<prd>#FR-001`.
  - The tests cite FR and SC ids 294 times, with no PRD name beside them. "Which SC has no
    test" has no answer until a test names its PRD.
  - Only 24 of 34 worklogs have a `## Traceability` section. The 237 uncovered ids are
    mostly a gap in the records, not 237 defects.
- **The MCP cost is small.** `tools/list` returned 1,508 bytes, `get_schema` 653 bytes,
  and one `read_cypher` answer with 2 rows 2,324 bytes. The skill bundle is larger:
  `SKILL.md` is 18 KB and the git query catalog 17 KB.
- **`get_schema` listed 6 of the 8 relationship types** on this one-label graph. A model
  that trusts it would not know that `COVERS` and `TOUCHES` exist.
- **The lock is strict.** While one process served a `.rl` store as writer, a read-only
  opener and a writing opener both failed with exit code 5 and `"retryable": false`.

## What shipgate has today

| Area | Today | Where |
| --- | --- | --- |
| Git-history signals | One `git log` pass for each call. Nothing is cached. Commit count, fix rate, age, staleness, authors, top-author share, quartile labels | `shipgate/scripts/signals.py:717-798`, `:1455-1493`, `:806-843` |
| Blast radius | Reverse BFS over the import graph. Regex adapters for TS/JS, Python and Go | `signals.py:1413-1441`, `:1225-1263` |
| Code graph | The optional `codegraph` CLI. Modes `auto`, `off`, `root`. Version 1.6.0 or later. The index is read with SQLite `mode=ro`. Telemetry is forced off. Any failure falls back to the regex scanner | `shipgate/scripts/_codegraph.py:32-33`, `:66`, `:640-687`, `:724-740`; ADR 0007 |
| No index, by decision | A persistent index was rejected: "state to keep fresh, a write outside the plugin, and the dependency profile the plugin exists to avoid" | `shipgate/docs/adr/0004-code-signals-on-demand-stdlib-script.md:87-89`; `shipgate/docs/prd/code-signals.md:56-63` |
| Journal | One SQLite table, `events (seq, stream, version, type, data, ts, actor)`, with `UNIQUE (stream, version)` and one index. WAL mode. Writes use `BEGIN IMMEDIATE`. JSON1 is used; FTS5 and recursive CTEs are not | `shipgate/scripts/_journal/store.py:40-47`, `:83-99`; `append.py:189` |
| Journal queries | 25 subcommands. `status`, `position`, `handoff`, `digest`, `stats`, `closeout`, `streams`, `check` and the rest read rows by stream and fold them in Python | `shipgate/scripts/_journal/cli.py:95-445`; `shipgate/README.md:285-302` |
| Links inside events | `refs`, `task_ids`, `task_id`, `path`, `worklog`, `adrs`, `url`, `request` (the seq of another event), SC ids as keys of `review-verdict.criteria`. No FR id. No foreign key. Payload cap 1,024 bytes | `shipgate/scripts/_journal/vocab.py:230-334`, `:510` |
| Links inside documents | FR and SC ids in PRDs, `T###` tasks in worklogs, a hand-written `## Traceability` section, `related:` frontmatter in all 45 ADRs. **No script reads any of them across files.** The only mechanical link is task → `task-done` → `verify-run` in the Stop gate | `shipgate/skills/design/references/worklog-template.md:87-89`; `shipgate/scripts/_journal/check.py:88-112` |
| Authority | "Journal = operational state; artifacts = content." Events carry paths, never document bodies | `shipgate/docs/adr/0001-sqlite-flow-journal.md:36-41` |
| Knowledge base | Prose only. The project config declares the stores (purpose, transport, who may write). Recall is the model reading files or calling the store's MCP. No index, no recall across streams or projects | `shipgate/skills/knowledge-base/SKILL.md:34-37`, `:70-77` |
| HUD | A TypeScript mod. It runs `journal.py status --json` and `position --json`. "It never opens the journal database." | `shipgate-hud/README.md:277` |
| Retro | `stats` counts for each stream in one database. Nothing reads two journals. No retro command exists | `shipgate/scripts/_journal/stats.py:241` |
| Dependency contract | "shipgate has **no hard dependencies**"; the scripts "are Python 3 standard library only"; "any server dependency is disqualifying for a plugin users install from a marketplace" | `shipgate/README.md:729-736`; ADR 0001 `:54-55` |

Size of this repository's own journal, as counts: 5,336 events, 71 streams, 2.4 MB, 15
weeks. 446 events carry `refs`, 573 carry `task_ids`, 646 carry `task_id`, 1,470 carry
`path`.

## Use-case table

| Use | Today | What RelateDB would add | Cost | Verdict |
| --- | --- | --- | --- | --- |
| (a) Git history and blast radius | `signals.py`: current for each call, renames followed, labels relative to the repository, import-graph blast | Stored co-change pairs; ad-hoc Cypher over commits; 20 ms queries | A 32 to 39 MB binary plus an extension; a store that is stale after each commit; author emails in a file; no renames; telemetry to switch off | **No.** Co-change is the only gain, and it is 12 lines in the same `git log` pass. Judge co-change as its own small feature, with a noise filter and an eval |
| (b) Code graph | `codegraph` CLI when present (symbols, calls, tests reached), regex fallback | Nothing. It has no code parser | An extractor would have to be written; that is the whole job | **Neither replace nor sit beside.** It does not overlap `codegraph` or the fallback |
| (c) Artifact graph | Links by convention; grep; the Stop gate checks one link | A place to load the links and Cypher to walk them; an MCP server; a graph view for a person | The extractor (the same for any store); a second store that can drift; the binary | **The idea, yes. The engine, no.** Build the extractor and three named queries on SQLite. Export the graph so the user can load it into RelateDB by hand |
| (d) Knowledge base, recall across streams and projects | Stores declared in config; the model reads | A memory model (episodes, facts, two time axes) with vector and full-text search in one query | An embedding model that the host must bring; a store outside the repository that mixes private projects; LLM extraction for free text | **Not in the plugin.** The config can already name any MCP store. A user who wants RelateDB as a store declares it there. The plugin changes nothing |
| (e) HUD | `journal.py` JSON, folded for one stream | Nothing the fold does not give | A second read path for the mod; drift | **No** |
| (f) Retro over a month of journals (#35), eval evidence | `stats` for one database | Path questions over event chains | The binary; a load step for each journal | **No.** Counts, rates and durations are `GROUP BY` questions. SQLite `ATTACH` reads several journals in one query |

### Questions the artifact graph could answer

"Today" says how a session gets the answer now.

| # | Question | Today | Needs |
| --- | --- | --- | --- |
| 1 | Which ADRs constrain the files this diff touches, and which later ADRs amend them? | `grep -l <path> docs/adr` gives the first hop; the amend chain is by hand | docs only |
| 2 | Which FR or SC has no task that covers it? | nobody checks | docs only |
| 3 | Which SC has no test? | no answer: the tests do not name the PRD | a convention change first |
| 4 | Which documents build on ADR 0004, within three hops? | grep, three times | docs only |
| 5 | Which requirements govern this file? | read every worklog that names the file | docs only |
| 6 | Which decisions did the user make on this module in the last month? | `journal.py log`, then read each stream's worklog | journal + docs |
| 7 | Which review findings came back on the same file in more than one stream? | no answer in one step | journal |
| 8 | Which open stream plans to change a file that another open stream also changes? | no answer in one step | journal + docs |
| 9 | Which verify run proves this task, and did the files change after it? | the Stop gate checks the first half only | journal + git |
| 10 | Which captured lessons name this module? | grep the ledger and the docs | journal + docs |

Questions 1, 2, 4 and 5 ran in the trial. Each is one SQL statement of 134 to 284
characters. None needs a graph engine.

## Alternatives

| Tool | Model and language | Runs as | Licence | Install | Maturity (2026-12-04) | Fit for shipgate |
| --- | --- | --- | --- | --- | --- | --- |
| **SQLite** (edges table, recursive CTE, FTS5) | tables; SQL. [`WITH RECURSIVE`](https://www.sqlite.org/lang_with.html) walks a graph, and `UNION` stops on cycles | in process | public domain | none: Python `sqlite3` | mature | **Best.** It is already the journal's engine. JSON1 is already required. FTS5 was present in both Python builds on the test machine; on Linux it depends on the distribution, so a feature must probe for it |
| [simple-graph](https://github.com/dpapathanasiou/simple-graph) | a nodes table and an edges table with JSON bodies, on SQLite | pattern, not an engine | MIT | none | 1,528 stars, last push 2025-02-15 | A schema to copy, not a dependency |
| [sqlite-vec](https://github.com/asg017/sqlite-vec) | vectors in SQLite | loadable extension | Apache-2.0 | pip; needs `enable_load_extension`, which some Python builds lack | alpha releases | No: not standard library |
| **RelateDB** | property graph; Cypher | in process or CLI | Apache-2.0 | 32 to 39 MB binary, or a 10 MB native wheel | 1 month public; Neo4j, Inc. | See this note |
| [Kuzu](https://github.com/kuzudb/kuzu) | property graph; Cypher; columnar, on disk | in process | MIT | pip | **archived 2025-10-10** ([report](https://www.theregister.com/2025/10/14/kuzudb_abandoned/)); final release 0.11.3; the company was [acquired by Apple](https://uwaterloo.ca/computer-science/news/waterloo-based-graph-database-start-up-kuzu-acquired-apple) | No: dead |
| [LadybugDB](https://github.com/LadybugDB/ladybug) | the live Kuzu fork; Cypher; on disk; FTS and vector index | in process | MIT | pip, 6 to 11 MB | 1,990 stars; v0.23.1 on 2026-11-29 | The closest rival of RelateDB. On disk, so not bound by RAM. The same dependency problem |
| RyuGraph, Bighorn | other Kuzu forks | | | | last push 2026-01-20; archived | No |
| [DuckDB + DuckPGQ](https://duckdb.org/community_extensions/extensions/duckpgq.html) | tables; SQL/PGQ | in process | MIT | pip wheel plus a community extension | a research project of CWI; 517 stars; its page says "some features may still be under development" | No: a second engine for a query style SQLite already covers at this size |
| [Neo4j](https://neo4j.com/licensing/) Community | property graph; Cypher | a JVM server, or the Aura cloud | GPLv3; Aura Professional [from $0.09 per GB-hour](https://neo4j.com/pricing/) | a server | mature | No: ADR 0001 rules out any server |
| [FalkorDBLite](https://docs.falkordb.com/operations/falkordblite/falkordblite-py) | Cypher on a Redis module | a redis subprocess; Python 3.12 or later | SSPL (the server) | pip | young | No |
| CozoDB, Memgraph, SurrealDB, TerminusDB, Grafeo | various | CozoDB dormant since 2024-12; Memgraph and TerminusDB are servers; SurrealDB engine is BSL; Grafeo is 10 months old | | | | No |
| [MCP memory server](https://github.com/modelcontextprotocol/servers/tree/main/src/memory) | entities, relations, observations in one JSONL file | an MCP server on Node.js | MIT | Node.js | reference server | No for shipgate. It shows that a flat file is enough for small memory graphs |
| [Graphiti](https://github.com/getzep/graphiti), [Cognee](https://github.com/topoteretes/cognee), [LightRAG](https://github.com/HKUDS/LightRAG), [GraphRAG](https://github.com/microsoft/graphrag), Mem0 | a graph that an LLM extracts from free text | Python libraries on a graph backend (Graphiti lists RelateDB as one) | Apache-2.0 or MIT | pip; an LLM and an embedding model on ingest | 33k to 70k stars | **Wrong kind.** shipgate's data already has ids. LLM extraction adds cost, an API call with private text, and output that differs from run to run |
| code-maat, CodeScene | change coupling and hotspots from `git log` | a JVM tool; a product | GPLv3; commercial | | mature | Prior art for co-change. They show it is a log analysis, not a database problem |

No independent benchmark compares a graph database with SQL recursive CTEs for agent
recall. The published evidence points both ways. Vendor papers report gains for graph
memory ([Zep](https://arxiv.org/abs/2501.13956)). A [Letta test](https://www.letta.com/blog/benchmarking-ai-agent-memory)
reports a plain file agent with grep at 74.0 % on LoCoMo, above a graph memory's 68.5 %.
shipgate's own eval on 2026-10-19 found that a correct code graph changed the signals a
lot and the agent's final answer not at all.

### Where a graph database is the wrong tool

- **Counts, rates and durations.** "How many fix rounds did a stream need", "how long from
  design to verdict", "which gate blocks most". These are `GROUP BY` and window functions
  over one table. The retro (f) is mostly this.
- **The position of one stream.** It is a fold over ordered events. Order is native to a
  table and awkward in a graph.
- **One-hop lookups.** "Which ADRs name this file" is an index lookup or a grep.
- **Small graphs.** At 3,400 edges a recursive CTE returns in 0.26 ms. A graph engine
  starts to pay at long, branching paths over 10^5 edges or more. This repository would
  need about 30 times its present docs to get there.
- **Data with one writer rule that the engine cannot meet.** Hooks and several sessions
  append to the journal at the same moment.

A graph engine is the right tool when a person or a model explores with questions nobody
planned, when paths are long and their shape varies, and when a picture of the graph
helps. That is exploration by the user, not a phase step.

## RelateDB for shipgate: pros and cons

Pros:

- It is local and free, with no account and no cloud. Private code stays on the machine.
- It starts in 10 ms and answered every trial query in under 15 ms.
- Cypher is short, and models write it well. The MCP server is read-only by a flag.
- The agent-facing design is careful: typed errors with a `retryable` flag, a row cap
  under an agent harness, signed releases, a pinned-key check in the installer.
- The vendor's own cookbook has shipgate's use case: a context graph over 519 ADRs
  ([recipe](https://relatedb.ai/cookbook/codebase-context-graph/index.md)).
- The `cp39-abi3` wheel runs on Python 3.9, and the client libraries send no telemetry.

Cons:

- It is not standard library. Every path into the plugin is a binary or a native wheel.
- It has no parser for code, for markdown links or for shipgate's ids. The plugin would
  still write every extractor.
- One writing process for each store.
- A store format that moves forward only, in a product that broke something in every
  release of its first month.
- Its git importer is weaker than `signals.py` on renames, windows and freshness.

### Risks, ranked

1. **A second store that drifts.** A graph of git history is stale after the next commit.
   A graph of documents is stale after the next edit. A session that trusts a stale answer
   is worse off than one with no answer. ADR 0004 rejected a persistent index for this
   reason. Any derived store needs a stamp (the `HEAD` sha and the journal's highest
   `seq`) and a rebuild that costs less than the doubt. At 0.03 s for a rebuild, SQLite in
   memory needs no store at all.
2. **A dependency in a public plugin.** The README promises no hard dependencies. An
   optional adapter is allowed, and `_codegraph.py` shows what one costs: 834 lines for
   detection, trust checks, version probes, timeouts, a lock and a fallback. That cost
   needs a measured gain first.
3. **Install weight and side effects on every user's machine.** 32 to 39 MB. Telemetry on
   by default. Files under `~/.config/relate`. A skill written into every agent's
   directory by `relate skill install`, and refreshed by `relate upgrade`. An adapter must
   set `RELATE_TELEMETRY=0` on every call, as `_codegraph.py:66` does for codegraph.
4. **A one-month-old product with Labs status.** Twelve releases in 28 days, forward-only
   stores, no support period. A user on a newer `relate` could make a store that an older
   one refuses. The owner makes abandonment for lack of money unlikely. It does not make a
   stable format likely this year.
5. **Token cost against the status brief.** The brief and `handoff` give a session its
   position with no query written by the model. A graph over MCP costs the tool list, the
   schema, the query text and the rows for each question, and the schema call missed 2 of
   8 relationship types in the trial. Named queries inside `journal.py` cost only their
   output.
6. **Private data leaving the machine.** Low. Nothing is sent by design except the
   telemetry events. The ways out are explicit commands: `push`, `--fetch-params <url>`,
   `--load <url>`, `agent-feedback`. A store with author emails or with events from
   several private projects is still a new file to protect.
7. **Memory.** Not a risk at this size. A store of 1,400 nodes is 1.3 MB.

## Options

| Option | For | Against | Verdict |
| --- | --- | --- | --- |
| A. Adopt as a required layer | one query language for everything | breaks `README.md:729-736` and ADR 0001; every user installs a binary; hooks would need it | no |
| B. Optional adapter behind a setting, as `code_graph` is `auto` | follows the ADR 0007 pattern; no cost for users without it | no measured gain yet; RelateDB brings no data of its own, so the adapter is only a second place for data the plugin already extracted | not now; decide after C |
| **C. Time-boxed spike on the artifact graph, on SQLite** | tests the idea itself with no dependency; the result also feeds B | two days of work with an uncertain gain | **recommended** |
| D. No | zero cost | leaves the links in the documents unread | the fallback if C hits its stop rule |

### Option C in detail

**What it replaces.** Nothing. It adds a derived, read-only view. It may later replace the
repeated grep that `route-and-map`, `design` and `review` do for "which decisions bind
this file".

**What it must never replace.**

- **The journal as the position of record.** The journal takes appends from hooks and
  from several sessions at once, and it guards them with `UNIQUE (stream, version)` and
  `BEGIN IMMEDIATE`. RelateDB refuses a second writer outright, and a `.rl` file refuses
  even a reader. The journal's readers (the HUD, the Stop gate, `handoff`) need Python and
  SQLite only. Its events are the audit trail of who decided what, and that must not
  depend on a store format with no downgrade.
- **git as the history of record**, and **the markdown files as the home of content**
  (ADR 0001: artifacts win for content, the journal wins for position).
- **`signals.py` and the code graph.** RelateDB overlaps neither.

**First small deliverable.** One read-only subcommand, with no stored index:

1. A standard-library extractor over the artifact homes and the journal's events. It
   emits nodes and edges with scoped ids (`<prd>#FR-001`, `<worklog>#T05`).
2. `--format jsonl` prints them. This is the neutral export. `relate`, Neo4j or LadybugDB
   can load it; the trial loaded the same shape into RelateDB in 0.45 s.
3. Three named queries on an in-memory SQLite database built for each call: the ADRs and
   requirements that bind a set of files (questions 1 and 5), the FR and SC ids with no
   task (question 2), and the documents that build on one ADR (question 4).

**Success measures.**

- Extractor precision: at least 95 of 100 sampled edges are correct by hand check.
- Cost: under 200 ms for each call on this repository; no write outside the process; no
  new dependency.
- Use: on a small eval (two arms, grep against the named query), the query arm names a
  binding ADR or requirement that the grep arm misses in at least 2 of 6 cases. The plan
  names for each case what a fail would change, with its measured cost.
- Records: the uncovered-id list finds at least one real gap that a person confirms.

**Stop rule.** Stop at two working days. If the eval shows no case where the query arm
finds what grep misses, keep only the export and the uncovered-id check, or nothing.
Do not start option B.

**What would change the recommendation.**

- Toward B (a RelateDB adapter): the user loads the export into RelateDB for a week of
  real work, and ad-hoc Cypher answers questions that the named queries do not. Or a
  question class appears with long paths over 10^5 edges or more, where the CTE gets slow
  or unreadable. Or RelateDB keeps one store format for six months.
- Toward a semantic layer: recall across projects becomes a goal. Then vector search,
  full-text search and graph hops in one local engine are worth a new note, with the
  embedding model and the cross-project privacy rule as the hard parts.
- Toward D: the extractor's precision stays under the bar because the documents are too
  irregular. Then the fix is in the templates, not in a store.
- For co-change: the vendor's blog result is repeated with the `.git` directory left in.
  Then co-change earns a place in `signals.py`.

## What this spike could not verify

- **Telemetry on the wire.** The claims about what is sent are the vendor's. The spike
  ran with telemetry off and did not capture traffic.
- **Linux and Windows.** Only macOS arm64 ran.
- **Scale.** The largest store had 16,032 relationships. The numbers for 8,102 commits and
  for 78 million nodes are the vendor's.
- **The markdown codec** on shipgate's documents. It was not run: the first writable open
  rewrites every note, and shipgate's files do not have its layout.
- **Concurrent readers on a directory store**, and `--read-only=live`. Only the `.rl` lock
  was tested.
- **The performance and conformance claims**: sub-millisecond reads, "100 % openCypher",
  "more than 97 % GQL". The vendor has retired its earlier TCK count.
- **Token cost in a real session.** The byte counts above are from four scripted MCP calls.
- **FTS5 on Linux distribution Pythons and on older Windows builds.**
- **Facts that a subagent read and this spike did not re-check**: the employer on three
  of four contributor profiles, the LadybugDB release date and package sizes, the licences
  of Memgraph and SurrealDB, the age of Grafeo, and what Graphiti, Cognee, LightRAG and
  GraphRAG need on ingest. The GitHub API rate limit stopped the re-check.

What only a hands-on trial over time would show:

- Whether a session asks graph questions at all when the answer is one call away.
- Whether the answers change a design or a review, measured against grep.
- How often a derived graph is stale at the moment a session reads it.
- How many store-format changes a user meets in three months of `relate upgrade`.
