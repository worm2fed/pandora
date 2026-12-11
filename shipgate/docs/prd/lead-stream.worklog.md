---
type: worklog
title: "Worklog: A lead session in the journal"
created: 2026-12-09
updated: 2026-12-11
tags:
  - worklog
  - shipgate
status: review
prd: "./lead-stream.md"
issue: "#138 (https://github.com/worm2fed/pandora/issues/138)"
related:
  - ../adr/0053-a-lead-stream-is-marked-when-it-opens-and-lifts-no-gate.md
  - ../adr/0054-a-lead-records-its-briefs-and-next-steps-as-events.md
  - ../adr/0055-a-lead-stream-renders-as-a-lead-computed-from-its-children.md
  - ../adr/0056-a-lead-resumes-through-a-skill-that-only-the-user-starts.md
---

# Worklog: A lead session in the journal

> Design + build plan companion to `./lead-stream.md`. Target: shipgate 0.58.0.

The design session for this stream did the analysis, the design and nothing else. It left no
code change and no commit (stream `feat/138-lead-in-journal`, `deviation` `kind: scope`, seq
6587). The build is a separate session on the same stream. It starts with no new question
(the user, seq 6652).

---

# Measurement

Taken on 2026-12-08 from this repo's journal, read-only (Python `sqlite3`, `mode=ro`), on
main at 769c866 (shipgate 0.54.0). Counts and sizes only.

**The lead's stream** (`chore/agent-harness-audit`):
- 217 rows, v1 to v217, from 2026-11-15 to 2026-12-08, written by 6 lead sessions.
- By type: 183 `gate-decision`, 31 `deviation`, 2 `phase-entered` (workspace, explore, both
  2026-11-15), 1 `flow-started`.
- Gate decisions by gate: explore 71, design 69, scope 19, spend 13, review 7, workspace 1,
  commit 1, implement 1, publish 1. By mode: 173 executive, 10 ask.
- The 183 gate decisions, classified:
  - 133 relays of the user's answers: actor `user`, `recorded_by` a lead session. 122 name
    an issue, and 64 also carry state.
  - 36 rulings of the lead's own: 26 fork rulings or approvals, and 10 acceptances of a
    child's design.
  - 6 starts of a session.
  - 7 state notes.
  - 1 relay recorded as `orchestrator`.
- Deviations by kind: `epic-handoff` 20, `epic-log` 7, `epic-batch-done` 1, `direct-push` 1,
  `spike-outcome` 1, `explorer-refused-scripts` 1.
- Payloads: largest 960 bytes, mean 554 bytes, 4 rows over 900 bytes.
- 33 rows since 2026-12-06 name brief or report files in a folder outside the repo, in their
  `refs`.
- One `gate-decision` ref (seq 4785, v109) names a child's worklog. That makes `position`
  and `handoff` show that worklog, with 0 of 50 tasks, for the lead stream
  (`artifacts.py:455-459`, `_event_bound_worklog`).
- One stray publish go (seq 5445): the user typed `publish` with no open go request, and the
  reply hook wrote it on the session's stream (`scripts/_journal/reply.py:217-227`).

**`report_to`**:
- 33 streams opened since 2026-11-26, and 33 carry a `report_to`, all on `flow-started`.
- 3 forms: 27 `lead <terminal>: <command>`, 4 `lead <terminal>; <command>`, 1 a JSON object
  in a string.
- No form names a stream.

**Rows lead sessions wrote on other streams**:
- All time: 226 rows on 42 streams. All 61 `go-requested` rows in the journal (59 publish, 2
  commit) are by lead sessions.
- Since 2026-11-26: 102 rows on 27 streams. That is 42 `go-requested`, 41 go rows from the
  hook (`source: question`) and 19 `close-out` decisions.
- 20 of those rows bind the lead's session to the child, all of them `close-out`
  decisions.
- Child copies of relays since 2026-11-26: 56 rows, actor `orchestrator`, `raised_by: user`.

**What a lead handoff can compute today**: a prototype over the 32 children printed one line
each (32 lines, 3,654 characters): phase, last event and age, verdict and round, open go,
PR, and state. Of the 32, 28 are done, 3 live and 1 suspended. At most 5 children were open
at one time.

**Binding at a lead session's start**: the real `session_stream` ran over the rows before
each lead `session-started`. It bound no stream for 6 of 6 (3 `startup`, 3 `clear`). Each
`clear` session id wrote its first row right after its own start (seq 3561 -> 3564, 4784 ->
4785, 5922 -> 5923).

---

# Design

## Approach

Designed inline, with no architect fan. The user decided forks 1 and 5 (seq 6650, 6651).
The lead ruled forks 2, 3, 4, 6, 7, 8 and the plan, open to the user's veto (seq 6653 to
6658). That left one viable approach. The core trade-off: a lead gets its own kind of stream
and its own render, but no gate reads the kind. The renders change; the enforcement does not.

## Architecture

| Part | Where | What it does |
|---|---|---|
| The contract | `scripts/_journal/vocab.py` | `flow-started.kind` (enum `lead`); `lead-stream` in `DEVIATION_KINDS`; the shapes of `brief-sent` and `next-step`; `gate-decision.stream`; the set of build-evidence types (ADR 0053, 0054) |
| The mark | `scripts/_journal/fold.py` | `stream_kind(events)` returns `lead` or `work`. `fold_stream` gains `kind`. For a lead stream it sets `phase`, `current` and `implied_phase` to None. |
| The refusals | `scripts/_journal/gates.py` | `validate_gate`: the mark on a stream with build evidence; build evidence, `phase-entered` and `go-requested` on a lead stream; `brief-sent` and `next-step` on a work stream |
| The evidence | `scripts/_journal/artifacts.py` | `_committed_refs` skips `gate-decision` refs when the events are a lead stream's. Every caller follows: `position`, `worklog_owners`, the Stop gate's `check`. |
| The shared rule | `scripts/_journal/approval.py`, `reply.py` | `_closes_request` moves from `reply.py:40-51` to `approval.closes_request`. `reply.py` imports it, and its behaviour does not change. |
| The children | new `scripts/_journal/lead.py`, after `artifacts`, before `shapes` | `lead_children(lead, folded)`, `child_summary(entry, events, lead_events)`, `lead_counts(...)` (ADR 0053 point 5, ADR 0055 point 7) |
| The brief | `scripts/_journal/status.py` | `build_status` adds `lead_match` (ADR 0056 point 3). `_is_bound` includes it. `_render_feature` sends a lead stream to `_render_lead` (ADR 0055 point 3). |
| The position | `scripts/_journal/position.py` | `kind` in the doc. For a lead stream, the text prints `kind: lead` and the decisions, and no phases, artifacts, tasks, verdict or publish line. The JSON keys keep their values. |
| The handoff | `scripts/_journal/handoff.py` | `build_lead_handoff` and `render_lead_handoff` (ADR 0055 point 1). `build_handoff` sends a lead stream there. |
| The digest | `scripts/_journal/digest.py` | the one line for a lead stream, exit 0 |
| The CLI | `scripts/_journal/cli.py` | `streams --open` prints `lead` in place of the phase; `handoff`, `position` and `digest` dispatch |
| The skill | new `skills/lead/SKILL.md` | the lead's rules, `disable-model-invocation: true` (ADR 0056 point 1) |

No hook script changes. `hooks/session_start.py` prints what `status` prints
(`session_start.py:309-322`).

## Data flow

1. **The user opens or converts a lead stream through the skill.**
   - Open: `append --stream <lead> --type flow-started --data '{"request": …, "kind": "lead"}'`.
   - Convert: `append --type deviation --data '{"kind": "lead-stream", "note": …}'`.

   `gates.validate_gate` reads the stream's events. It refuses the mark when the stream holds
   build evidence.
2. **The lead briefs a session.** It appends `brief-sent {stream, brief, role, note}` on the
   lead stream. Later it appends `next-step {stream?, waits_for, note, refs}`, and gate
   decisions with `stream`.
3. **A read** (`status`, `handoff`, `position`):
   - `store.read_events` gives each stream's rows, and `fold.fold_stream` gives each
     stream's entry with `kind`;
   - `lead.lead_children` picks the children: the names in `brief-sent`, then the
     `report_to` fallback when the lead stream is the only live one;
   - `lead.child_summary` reads each child's rows and the lead's rows that name it. It
     returns the phase, the last event and its age, the verdict and round, the open go
     request (`approval.closes_request`), the PR (`fold.pull_request`), the newest
     `next-step`, the brief path, and the waiting class.
4. **Binding** (`status.build_status`): `session_stream` as today, then `lead_match`. That is
   the live lead stream on which this session has its newest binding row (`event_session`),
   when it is not already the session match or the branch match.

No write path changes, except the refusals in `append`.

## Data model / schema

No schema change: the `events` table stays as it is. New payload keys and types:

| Type | Key | Rule |
|---|---|---|
| `flow-started` | `kind` | optional, enum `["lead"]` |
| `deviation` | `kind: lead-stream` | in the open set; `note` required as for every deviation |
| `brief-sent` (new) | `stream` (required, string), `brief` (string), `role` (enum `analysis`, `design`, `build`), `note` (string) | lead stream only |
| `next-step` (new) | `stream` (string), `waits_for` (enum `user`, `lead`, `session`, `merge`), `note` (required, string), `refs` (list) | lead stream only |
| `gate-decision` | `stream` | optional string |

The 1 KB payload cap holds for every type. Downstream obligations:
- the HUD contract fixture (`shipgate-hud/tests/fixtures.journal.ts`) is regenerated by
  `shipgate/tests/test_hud_contract.py`;
- `vocab` prints the two new types;
- the README's journal contract section and the glossary name them.

## API / contract changes

All additive. Nothing is removed or renamed.

- **`status --json`**:
  - `features[].kind` (`work` or `lead`);
  - top-level `lead_match` (a stream name or null);
  - `session_match` and `branch_match` keep their meaning.
- **`position --json`**: `kind`. For a lead stream, these keys keep their values as computed
  for any stream: `phase` and `current` are null; `publish` and `go` keep their values.
- **`handoff --json`**: for a lead stream, a document with `kind: lead` and the sections of
  ADR 0055. For a work stream, unchanged.
- **The status brief text**: for a project with no bound lead stream, byte-identical
  (FR-015, SC-002).
- **The journal contract**: two event types, two optional keys, one deviation kind. An older
  shipgate that reads this journal treats `brief-sent` and `next-step` as unknown types in
  its folds (ignored), and `kind: lead` as an unknown key.

The files to watch, from `signals.py hotspots` over the files the plan changes (code graph
source `graph`):

| File | fix | churn | fan_in |
|---|---|---|---|
| `shipgate/tests/test_hud_contract.py` | mid | top | low |
| `scripts/_journal/vocab.py` | mid | top | top |
| `scripts/_journal/digest.py` | mid | top | low |
| `scripts/_journal/position.py` | top | high | mid |
| `scripts/_journal/cli.py` | low | top | low |

A pinning test lands before each change to `vocab.py`, `digest.py`, `position.py` and
`cli.py` (T002, and T010 for `vocab.py`).

## Reference implementation

- **The handoff render**: `handoff.build_handoff` and `render_handoff`
  (`scripts/_journal/handoff.py:219-383`). The lead handoff mirrors their doc-then-render
  split, the `_clip` of each line, and `handoff_rules` for the config sections. It is the
  computed brief of ADR 0021, reviewed through #23 and later rounds.
- **The bound render in the brief**: `status._render_feature` (`status.py:174-236`), for the
  line form, the clip and the decision limit.
- **A deviation kind that changes a read**: `kind: report-to` (`vocab.py:257-294`;
  `fold._newest_string`). It is the precedent for `lead-stream`.
- **A user-only skill**: `skills/setup/SKILL.md` (ADR 0040) and, on main, `skills/retro`
  (ADR 0048), for the frontmatter and the prose pins in `test_prose.py`.
- **A module's import cost**: `TestLinksImportCost` in `tests/test_journal_links.py`, for
  `lead.py`.

## CLAUDE.md / impact-map compliance

- Primary home: `shipgate/`. No other plugin's code changes. The HUD's test fixture is
  regenerated; that is a test file, and shipgate-hud gets no version bump.
- Schema owner + downstream refresh obligations: the journal (`scripts/_journal/`). No table
  change. The HUD contract fixture is regenerated in the same change.
- Feature flag: none. The kind is opt-in per stream: a project with no lead stream sees no
  change.
- Root `CLAUDE.md`:
  - every new test module starts with `import _sandbox`;
  - a test of code that finds a directory from the working directory uses the nested
    layout;
  - a test that starts `python3` builds its `PATH` from `os.environ["PATH"]`;
  - `lead.py` imports at top level only what an earlier module imports;
  - scripts stay Python 3.9 compatible.
- Version bump: shipgate 0.58.0 in `shipgate/.claude-plugin/plugin.json` and
  `.claude-plugin/marketplace.json`, in the same change. The tag is `shipgate--v0.58.0` after
  the merge.
- Public repo: no private names. The examples use this repo's own stream names, `feature/x`
  and `#1234`.
- **The build takes `main` in first.** #137 renames the orchestrator skill to `flow` and lands
  before this build. The skill's pointer to `references/close-out.md` follows that rename.
  #85 (ADR 0051) and #137 (ADR 0052) may touch `status.py`, `position.py`, the HUD contract
  fixture and `test_prose.py`.

---

# Build Plan

Tasks are ordered by dependency. `[P]` = independent of its siblings (parallelizable).
Tests come first in each slice: each test task fails before its code task and passes after.

## Setup / foundations
- [x] T001 — Take `main` in first (#137's rename to `flow`, #85, #110, and 0.55.0 or later). Re-read the orchestrator skill's reference paths and `test_prose.py`'s pins after the merge — file(s): none — done when: the branch holds `main`, and `python3 -m unittest discover -s shipgate/tests` passes on it before any change.
- [x] T002 — Pin the current output before any change. Pin the status brief text of a scripted journal with no lead stream, in every scenario of the HUD contract journal. Also pin the text of `position`, `digest` and `streams --open` for a work stream — file(s): `shipgate/tests/test_journal_status.py`, `shipgate/tests/test_journal_position.py`, `shipgate/tests/test_journal_digest.py` — done when: the pins pass on the unchanged code (SC-002).

## The contract (ADR 0053, 0054)
- [x] T010 — Tests for the shapes: `flow-started.kind` takes `lead` only; `lead-stream` is in the deviation kinds; `brief-sent` requires `stream`; `next-step` requires `note`; the enums of `role` and `waits_for`; `gate-decision.stream` is a string; the 1 KB cap on both new types; `vocab` lists both — file(s): `shipgate/tests/test_journal_shapes.py`, `shipgate/tests/test_journal.py` — done when: they fail first, then pass after T011.
- [x] T011 — The shapes, the two types with their one-line descriptions, `LEAD_KIND`, `LEAD_STREAM_KIND` and `BUILD_EVIDENCE_TYPES` — file(s): `shipgate/scripts/_journal/vocab.py` — done when: T010 passes.
- [x] T012 — Tests for the refusals. Each refusal message names its rule:
  - the mark in either form on a stream with each build-evidence type;
  - the mark on a stream with only `phase-entered` rows is accepted;
  - each build-evidence type, `phase-entered` and `go-requested` on a lead stream;
  - `brief-sent` and `next-step` on a work stream;
  - `--force` passes and stamps the row as forced;

  file(s): `shipgate/tests/test_journal_gates.py` — done when: they fail first, then pass after T013.
- [x] T013 — `fold.stream_kind`, `kind` in `fold_stream` (phase None for a lead stream), the refusals in `gates.validate_gate` — file(s): `shipgate/scripts/_journal/fold.py`, `shipgate/scripts/_journal/gates.py` — done when: T012 and T002 pass.
- [x] T014 — Tests for the evidence:
  - on a lead stream, a `gate-decision` ref to a worklog binds no worklog in `position` and in `worklog_owners`;
  - on a stream with a forced mark and a `task-done` that names a worklog, the worklog stays bound;
  - `check` still finds the ticked boxes of that worklog for a session that wrote it;
  - on a work stream, a `gate-decision` ref still binds as today;

  file(s): `shipgate/tests/test_journal_check.py`, `shipgate/tests/test_journal_position.py` — done when: they fail first, then pass after T015 (SC-004).
- [x] T015 — `_committed_refs` skips `gate-decision` refs on a lead stream — file(s): `shipgate/scripts/_journal/artifacts.py` — done when: T014 passes, and every existing test of `test_journal_check.py` and `test_journal_position.py` passes.

## The children (ADR 0053 point 5, ADR 0055 point 7)
- [x] T020 — Move `_closes_request` to `approval.closes_request`, and have `reply.py` import it. No behaviour change — file(s): `shipgate/scripts/_journal/approval.py`, `shipgate/scripts/_journal/reply.py` — done when: every existing reply and approval test passes unchanged.
- [x] T021 — Tests for the children:
  - the children named by `brief-sent`, in order;
  - the fallback with one live lead stream, and no fallback with two;
  - a stream named by another lead's `brief-sent` is excluded;
  - the summary fields per child, and the open go request (closed by a go row or a witness);
  - the round as `position` counts it;
  - the newest `next-step`;
  - the waiting class (user, lead, none) by each rule of ADR 0055 point 1;

  file(s): `shipgate/tests/test_journal_lead.py` (new; first line `import _sandbox`) — done when: they fail first, then pass after T022.
- [x] T022 — `lead.py` with `lead_children`, `child_summary` and `lead_counts`, placed in the layers after `artifacts` — file(s): `shipgate/scripts/_journal/lead.py`, `shipgate/scripts/_journal/__init__.py` — done when: T021 passes, and `test_journal_layout.py` passes with the new layer.
- [x] T023 — The import cost of `lead.py`: a test as `TestLinksImportCost` checks that its top-level imports are ones an earlier module already makes. Also an A/B of `journal.py status` start time on two copies of the plugin, with the numbers in this worklog — file(s): `shipgate/tests/test_journal_lead.py` — done when: the test passes and the A/B shows no measurable cost, or the worklog names the cost.

## The renders (ADR 0055, 0056)
- [x] T030 — Tests for the brief:
  - a bound lead stream prints the lead render: the header with `· lead`, the counts line, the last event, the decisions, and the line with the handoff command and `/shipgate:lead`;
  - no phase, task or verify line;
  - `lead_match` for a lead that also drives a build stream (both bound);
  - `lead_match` for a lead whose newest row is on a live child (both bound);
  - `lead_match` for a lead whose newest row is on a completed child (lead alone);
  - `status --json` carries `kind` and `lead_match`;
  - T002's pins still pass;

  file(s): `shipgate/tests/test_journal_status.py` — done when: they fail first, then pass after T031 (FR-013 to FR-015).
- [x] T031 — `lead_match` in `build_status`, `_is_bound`, and `_render_lead` — file(s): `shipgate/scripts/_journal/status.py` — done when: T030 and T002 pass.
- [x] T032 — Tests for `position`. A lead stream's text prints `kind: lead` and none of the build lines. `--json` carries `kind` for every stream. On a lead stream, `publish` and `go` equal what the same rows give with no mark — file(s): `shipgate/tests/test_journal_position.py` — done when: they fail first, then pass after T033.
- [x] T033 — `kind` in `build_position` and the lead form of `_render_position` — file(s): `shipgate/scripts/_journal/position.py` — done when: T032 and T002 pass.
- [x] T034 — Tests for the lead handoff:
  - the sections in ADR 0055's order;
  - `role` names `/shipgate:lead`;
  - no phase, task, worklog, open-gate or build-rule line;
  - `--json` with `kind: lead`;
  - a work stream's handoff unchanged;
  - the bound on a fixture with 30 open children: at most 60 lines, under 8 KB, and no line over 160 characters;

  file(s): `shipgate/tests/test_journal_handoff.py` — done when: they fail first, then pass after T035 (FR-010 to FR-012, SC-003).
- [x] T035 — `build_lead_handoff`, `render_lead_handoff`, the dispatch in `build_handoff` and `cmd_handoff` — file(s): `shipgate/scripts/_journal/handoff.py`, `shipgate/scripts/_journal/cli.py` — done when: T034 passes.
- [x] T036 [P] — Tests: `digest --stream <lead>` prints the one line and exits 0; `streams --open` prints `lead` for a lead stream and is unchanged for a work stream — file(s): `shipgate/tests/test_journal_digest.py`, `shipgate/tests/test_journal.py` — done when: they fail first, then pass after T037.
- [x] T037 — The digest line and the `streams --open` marker — file(s): `shipgate/scripts/_journal/digest.py`, `shipgate/scripts/_journal/cli.py` — done when: T036 and T002 pass.
- [x] T038 — Regenerate the HUD contract fixture with `SHIPGATE_REGEN_GOLDEN=1`, and run the HUD's tests. Add a lead stream to the contract journal only if the HUD decodes it with no code change — file(s): `shipgate/tests/test_hud_contract.py`, `shipgate-hud/tests/fixtures.journal.ts` — done when: `test_hud_contract.py` passes and the HUD's own tests pass on the new fixture (SC-006).

## The hooks (no script change)
- [x] T040 — Hook tests under the sandbox `HOME` and `CLAUDE_CONFIG_DIR`, with the nested layout (an umbrella with `.claude/shipgate.json`, the working directory in a nested repository):
  - `session_start` gives a session with no bound lead stream the same `additionalContext` as the pin, in a journal that holds a live lead stream;
  - `session_start` gives a session bound to a lead stream the lead render;
  - `stop` does not block a lead session that wrote a child's worklog that the lead stream names only in a gate-decision ref;
  - `stop` still blocks for a forced mark on a build stream;
  - an unjournaled project is a no-op;

  file(s): `shipgate/tests/test_hooks.py` — done when: the tests pass, with every hook test passing (FR-020).

## The skill (ADR 0056)
- [x] T050 — Prose pins for `skills/lead/SKILL.md`:
  - `disable-model-invocation: true`;
  - a body of 3,000 to 4,500 characters;
  - one anchor phrase for each of: "never on its own", the handoff first, the four rules of a brief, the relay, the go and the merge, the fresh lead session at an idle point;
  - the pointers to `review/references/record.md` and the orchestrator skill's `references/close-out.md` resolve to files;
  - no terminal tool's name (a fixed list);
  - the private-name test covers the file;

  file(s): `shipgate/tests/test_prose.py` — done when: they fail first, then pass after T051 (SC-005).
- [x] T051 — Write the skill from ADR 0056 point 1. It names no terminal tool, and it writes "the command the brief gives to reach the lead" — file(s): `shipgate/skills/lead/SKILL.md` — done when: T050 passes.

## Docs and release
- [x] T060 — The docs and the version:
  - README: the journal contract (`kind: lead`, `brief-sent`, `next-step`, `gate-decision.stream`), the lead skill in the skills list, a short "A lead session" section that links the ADRs;
  - the glossary: lead, lead stream, child stream, `brief-sent`, `next-step`;
  - CHANGELOG 0.58.0;
  - `plugin.json` and `marketplace.json` at 0.58.0;

  file(s): `shipgate/README.md`, `shipgate/docs/glossary.md`, `shipgate/CHANGELOG.md`, `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` — done when: `test_release.py` and the version-agreement tests pass.
- [x] T061 — The conversion proof on a copy of this repo's journal, in the scratchpad and never in the repo:
  - append the `lead-stream` deviation to `chore/agent-harness-audit`;
  - run `handoff`, `position`, `status` with that stream bound, and `streams --open`;
  - write the counts in this worklog: rows kept, children listed, open children with phase, verdict and open go, and no worklog, task or build rule;

  file(s): `shipgate/docs/prd/lead-stream.worklog.md` — done when: SC-001 and FR-002 hold on the copy.

## Review
- [x] T070 — The full `/security-review` of the change, by the review skill's working-tree procedure. Its scope:
  - the status brief is hook output on every user's machine;
  - the evidence narrowing feeds the Stop gate;
  - the `closes_request` move feeds the reply hook;
  - the new refusals sit on `append`;
  - check that a planted mark lifts no gate (FR-004);

  file(s): none — done when: the review ends with no open finding (SC-007).
- [x] T071 — The final run: the full shipgate suite and the HUD's tests, each run alone and unpiped — file(s): none — done when: both pass, cited in a `verify-run` (SC-006).

## Traceability
- FR-001 → T010, T011, T012, T013
- FR-002 → T012, T013, T061
- FR-003 → T012, T013
- FR-004 → T014, T015, T040, T070
- FR-005 → T010, T011, T021, T022
- FR-006 → T010, T011, T021, T022
- FR-007 → T010, T012, T013
- FR-008 → T010, T011, T034
- FR-009 → T021, T022
- FR-010 → T034, T035
- FR-011 → T021, T034, T035
- FR-012 → T034, T035
- FR-013 → T030, T031
- FR-014 → T030, T031
- FR-015 → T002, T030, T040
- FR-016 → T032, T033, T038
- FR-017 → T036, T037
- FR-018 → T036, T037
- FR-019 → T050, T051
- FR-020 → T002, T040
- SC-001 → T061
- SC-002 → T002, T030, T040
- SC-003 → T034
- SC-004 → T012, T014, T040
- SC-005 → T050
- SC-006 → T038, T071
- SC-007 → T070
- SC-008 → no task: the next real lead session measures it after a `/clear`, with a gate decision on its lead stream

Uncovered ids: 1 listed, 0 new task, 0 linked to a planned task, 1 with a reason.

## Deviations & notes (filled during implementation)

- 2026-12-10 — T001: `main` taken in at 2c59025 (0.55.0), then at 0108f45 (0.55.1, skill
  text only). The full suite on 2c59025 ran 3,218 tests in 876 s, OK (2 skipped), exit 0.
  The run passed the Bash time limit and moved to the background, so the journal recorded
  it as not observed. Every later proving run is split in three parts by file pattern.
- 2026-12-10 — Build interpretations of the design, each the narrowest reading:
  - "live lead stream" (ADR 0053 point 5, ADR 0056 point 3) means a lead stream that is not
    finished, as `session_stream` reads "live". A lead stream that is idle for 7 days stays a
    lead: dormancy does not unbind a lead or end the `report_to` fallback.
  - `handoff` had no `--json` flag. The build adds it for both kinds: a work stream prints the
    doc `build_handoff` returns, with `kind: work`; a lead stream prints the lead doc. The text
    of a work stream's handoff does not change.
  - `position --json` for a lead stream marks every phase `todo`, so `phases` agrees with
    `current: null`. Every other key keeps its value.
  - The waiting classes of a child are exclusive, the user first. Rule (d) of ADR 0055 point 1
    reads the child's newest row that no hook wrote.
  - A stream that a `brief-sent` names and that has no rows yet is a child, `not opened`.
- 2026-12-10 — T051: the skill's start-or-resume steps end with one `gate-decision` at gate
  `resume` that names what the lead still had to read from its own notes. That row binds the
  session (ADR 0056 point 3), and it is the record SC-008 measures. The relay names the
  `AskUserQuestion` dialog, as 0.55.1 (#110) does for every question. The pointer to the
  close-out read `skills/feature/references/close-out.md` until the rename to `flow` landed;
  since the take-in of 0.57.0 it reads `skills/flow/references/close-out.md`.
- 2026-12-10 — T050: shipgate has no private-name test that scans every skill. The lead
  skill gets its own (`TestLeadSkill`), with astrolabe's forms and `PANDORA_PRIVATE_NAMES`.
- 2026-12-11 — `main` taken in at 78bbfc8 (0.56.0, #85) with no commit: a 3-way merge
  (`git merge-file`) of each file both sides changed, then `git reset` to `origin/main` with
  the working tree kept. One conflict: `vocab.py`, where both sides added a shape at the end
  of `EVENT_SHAPES`; both shapes stay. The HUD contract fixture was regenerated: its diff
  holds only added `"kind": "work"` lines (64). `test_j*.py` on the merged tree: 1,437
  tests OK.
- 2026-12-11 — T023, the import cost of `lead.py`: its top level imports `typing` and
  earlier layers only (`TestLeadImportCost`). A/B of `journal.py status` on one scratch
  journal (21 streams, 230 rows), copy A this change, copy B `git archive 78bbfc8 shipgate`,
  3 warm-up runs, then 20 alternating runs each, Python 3.15.3: median A 70.8 ms, median B
  70.6 ms, so +0.2 ms, inside the run-to-run spread (A 66.9 to 78.2, B 66.5 to 77.2).
  `-X importtime` gives `lead`'s own import a median of 434 µs on 3.15.3 and 372 µs on
  3.9.6; `fold` takes 298 µs.
- 2026-12-11 — T034, SC-003: the fixed part of the lead handoff with 30 open children and
  10 decisions takes 60 lines when no child is done and no config section is set: measured
  60 lines, 7,035 bytes, longest line 160. That is SC-003 as the PRD words it ("a fixture with
  30 open children"), and `test_30_open_children_fit_the_bound` pins it. Each done child
  (at most 5, then a count) and each config line adds a line: with 7 done children and the
  test config, 71 lines and 7,716 bytes. `test_done_children_and_decisions_are_capped` pins
  the caps and the 8 KB bound there, with no line count. The ADR's "about 60 lines" holds. The lead
  accepted this reading on 2026-12-11; the PRD's SC-003 carries it as a dated amendment.
- 2026-12-11 — T021: `ChildSummary` gains `waiting_reason` (`go-request`, `next-step`,
  `ready`, `design-committed`, `new-rows`), so a waiting line can say why. Open and done
  children sort by the seq of their last row, not its `ts`, because an imported row can
  carry any time. A child that `brief-sent` names and that has no rows prints after the open
  ones.
- 2026-12-11 — T031: the lead render and the lead handoff keep their indents. `_clip`
  collapses inner spaces, so each value is collapsed to one line when its line is built, and
  each line is then cut at 160 characters (`status._bounded_line`, `handoff._bounded`; the
  status module sits before the handoff module in the layers, so each holds its own copy).
  `lead_match` keeps the lead streams that are not finished first, then takes the session's
  newest binding row among them. A dormant stream that a lead match binds prints in full in
  `--all`, as every bound stream does; a dormant lead stream that is not bound prints `lead`
  in place of its phase there, as `streams --open` does. A bare fold with no `lead_counts` (`stats`) prints
  `children : —`. The brief's ranks: lead match 2, live 3, dormant 4, terminal 5; the order of
  the others does not change.
- 2026-12-11 — T038: a lead stream joins the HUD contract in a second scripted journal
  (scenario `lead`), so the seqs and times of the first journal stay as the HUD's tests and
  the T002 pins hold them. The HUD's decoders read named keys only: `kind`, `lead_match` and
  `lead_counts` pass, and a lead stream's values (`current: null`, every phase `todo`,
  `publish: held`) are shapes they already take. `claude plugin test shipgate-hud`: 1,185
  pass, 0 fail. `tsc` did not run: it needs the engine's declarations, which this worktree
  does not hold.
- 2026-12-11 — T040: the Stop test fails on a copy of the plugin without R1's
  `_committed_refs` change (the hook blocked the lead session on the child's ticked boxes),
  and passes with it. The forced-mark test passes on both copies: rule A holds.
- 2026-12-11 — T061, the conversion proof, on a copy of this repo's journal taken read-only
  that day (6,947 rows), never the real one. `chore/agent-harness-audit` held 232 rows:
  198 `gate-decision`, 31 `deviation`, 2 `phase-entered`, 1 `flow-started`, no build
  evidence. One `deviation` of `kind: lead-stream` was accepted (exit 0); the stream then
  held 233 rows, all 232 earlier ones kept (SC-001, FR-002).
  - `handoff`: before, 46 lines with a phase (`explore → next: clarify`), a child's worklog
    and 4 ADRs to open, and the build rules. After, the lead handoff: 53 lines, 4,518
    bytes, longest line 160. It names no worklog, task, open-first list, open gate, phase
    line or "Commit only when the user asks".
  - Children: 53 (all by the `report_to` fallback, as no `brief-sent` exists yet): 4 open,
    1 suspended, 48 done. Each open child prints its phase, last event, verdict and round,
    and its open go request: 1 waits on the user (a publish go request), 3 on the lead (2
    with a ready verdict and no go asked, 1 with a design committed after the lead's last
    row naming it).
  - `position`: 3 lines (`kind : lead`, 198 decisions). `status` for the session that wrote
    the mark: the lead render, 14 lines. `status` for another session: 2 lines, the count
    line and the settings line, as before. `streams --open` prints `lead`. `digest` prints
    its one line. A `phase-entered` on the converted stream is refused (exit 4).
- 2026-12-11 — `main` taken in again with no commit, by the same 3-way merge and `git reset`:
  742dcbf (two research notes, docs only) and 842c06a (0.57.0, #137: `skills/feature/` is now
  `skills/flow/`). Six files both sides changed each had one conflict, each resolved by keeping
  both sides: the versions stay 0.58.0; the CHANGELOG holds 0.58.0 above 0.57.0; the glossary
  keeps main's `orchestrator` row (`flow`) and this change's `lead` row; the README keeps
  main's `retro` entry and this change's `lead` entry, which now says the `flow` skill does
  not route to it; `test_prose.py` keeps the lead test beside main's renamed `flow` test. The
  lead skill's close-out pointer now names `skills/flow/references/close-out.md`.

## What changed

- A lead's stream can carry a lead mark (`kind: lead`, or one `lead-stream` deviation), and the mark lifts no gate.
- `handoff --stream <lead>` prints the lead's position from its child streams: who waits on the user, who waits on the lead.
- The status brief, `position`, `digest` and `streams --open` print a lead stream as a lead, never as a build.
- A lead records the sessions it briefs (`brief-sent`) and each next step (`next-step`) in the journal.
- After a `/clear`, the user types `/shipgate:lead` to resume a lead; a session that is no lead sees no change.

## Review round 1

Workflow review (run `wf_ec230374-74e`): 4 lenses (correctness, conventions+design,
simplicity+security, shape), 39 findings, 37 after dedupe, 24 above the floor of 60, 13 below
it, 0 refuters (verify `high-only`: no finding was HIGH or BLOCKER). A briefed security
reviewer read all 38 changed files and found no HIGH or MEDIUM finding; the 7 security claims
hold (the mark lifts no gate, the unbound brief is byte-identical, no line injection, the
`closes_request` move, the refusals and `--force`, no hook change, no path read from a row).

Findings sent to the fix round:
- F1 MEDIUM `_journal/handoff.py:327` — three helpers fold every work stream; `handoff._work_streams` repeats `status._every_work_stream` (also reported as `_journal/handoff.py:547`).
- F2 MEDIUM `_journal/gates.py:514` — the mark check builds a fake `Event`, and three modules repeat the mark query (also `_journal/digest.py:339`).
- F3 MEDIUM `_journal/lead.py:32` — `ChildVerdict.round` holds either the row's own round or a count of verdicts.
- F4 MEDIUM `_journal/vocab.py:404` — `brief-sent.stream` is stored untrimmed, so a padded name makes a ghost child; a blank `next-step` note prints an empty plan (`_journal/vocab.py:410`).
- F5 MEDIUM `_journal/status.py:52` — `_lead_match` copies the loop of `session_stream` instead of calling it.
- F6 MEDIUM `_journal/handoff.py:273` — the work handoff doc has no `kind`; the CLI adds it.
- F7 MEDIUM `_journal/handoff.py:101` — the wait-reason labels are keyed by `str` and miss `go-request`.
- F8 LOW `_journal/status.py:279` — the handoff command is built by hand twice, and a long stream name can cut it.
- F9 LOW `shipgate/README.md:?` — the command cell of the `handoff` row lacks `[--json]`.
- F10 LOW `prd/lead-stream.worklog.md:5` — the worklog and PRD frontmatter still say design.
- F11 LOW `_journal/lead.py:271` — `lead_summaries` and `lead_children` each build the same map.

### Rejected findings

- `_journal/lead.py:59` (MEDIUM 90): rejected; `child_summary`, the one constructor, sets `waiting` only for an `open` child and the fold fields only after the not-opened return, and the flat keys are the JSON contract.
- `_journal/position.py:242` (MEDIUM 75): rejected; a lead stream's name-bound worklog keeps its Stop-gate claim because the mark lifts no gate (ADR 0053 point 3), and `position --json` keeps its keys' meaning (FR-016); no worklog in this repo carries the lead stream's slug.
- `_journal/status.py:143` (LOW 70): rejected; measured on the 6,947-row journal copy with 53 children, `status` for an unbound session has a median of 143.2 ms with the mark and 138.5 ms without it, over 15 runs each.
- `_journal/lead.py:82` (LOW 70): rejected; `LeadCounts` defines `open` as the open children and the ones with no rows yet, and the handoff lists both under open children.
- `_journal/position.py:160` (LOW 65): rejected; FR-016 keeps every other `position --json` key's meaning on a lead stream.
- `.claude-plugin/plugin.json:3` (LOW 60): rejected; the lead set 0.58.0 because #137 publishes as 0.57.0 before this change.
- `_journal/vocab.py:446` (LOW 60): rejected; a child's copy of a relay may carry `stream`, no reader reads it on a work stream, and a refusal would add a gate to work streams.
- `_journal/reply.py:376` (MEDIUM 85): deferred; on a branch that names a lead stream, the command gate's hold message names a `go-requested` that `append` refuses. The command gate reads no mark (ADR 0053 point 3), the lead's checkout is on `main` where the gate finds no stream, and the user's typed go word still works. It waits for v2 with the reply-hook rule (ADR 0053 Consequences).

## Review round 2

The fix round (worker FIX1) changed `fold.py`, `gates.py`, `handoff.py`, `digest.py`,
`status.py`, `lead.py`, `vocab.py`, `shapes.py`, `plugin.py`, `cli.py` and their tests. One
reviewer with all four lenses re-read the fix diff against each finding, and walked FR-003,
FR-004, FR-007, FR-009 to FR-016 and SC-003. F1 to F11 are fixed, each on the code: F1 at
`handoff.py:348`, F2 at `fold.py:70-96`, F3 at `lead.py:33-44`, F4 at `shapes.py:124` (a
new `trimmed` rule kind; no hook or skill writes `data.stream` on a `gate-decision`), F5 at
`status.py:50`, F6 at `handoff.py:76`, F7 at `handoff.py:101`, F8 at `plugin.py:126`, F9 at
`README.md:291`, F10 in both frontmatters, F11 at `lead.py:122`. The golden pins of the brief
are unchanged. The reviewer found nothing that the fixes broke.

New findings:
- N1 LOW `shipgate/CHANGELOG.md:?` — the docs did not name the `trimmed` refusal, and the README said `--force` acts on it; fixed by the orchestrator in the README and the CHANGELOG.
- N2 LOW `_journal/status.py:222` — the line-cut helper existed twice (`status._bounded_line`, `handoff._bounded`); fixed by the orchestrator: one `text._bounded` beside `_clip`.
- N3 LOW `_journal/handoff.py:347` — `build_lead_handoff` folded the lead stream twice; fixed by the orchestrator: the lead's fold goes to `_every_work_stream` as a known stream.

The orchestrator's own pass on N1 to N3: the four modules they touch pass, each run alone
(`test_journal_status.py` 220 tests, `test_journal_handoff.py` 110, `test_journal_lead.py`
31, `test_prose.py` 173, each exit 0).

### Rejected findings

- `_journal/reply.py:60` (LOW 60): deferred; the fold of every work stream in the command gate's module predates this change, and that module stays untouched here.
- `_journal/handoff.py:597` (LOW 70): deferred; a lead stream name over about 135 characters loses the `· lead` marker of the header line to the cut. The role line still says "the lead of N sessions".
- `_journal/lead.py:55` (LOW 50): rejected; a `next-step` row from before 0.58.0 or from an import can hold no note, so `note` stays optional in the summary.
