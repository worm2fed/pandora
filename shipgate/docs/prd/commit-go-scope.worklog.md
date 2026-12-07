---
type: worklog
title: "Worklog: One commit go per build"
created: 2026-12-06
updated: 2026-12-07
tags:
  - worklog
  - shipgate
  - hooks
status: designed
issue: "#106 (https://github.com/worm2fed/pandora/issues/106); tracked in #37"
prd: "./commit-go-scope.md"
related:
  - ./approval-path.worklog.md
  - ../adr/0023-the-users-go-is-recorded-where-the-user-answers.md
---

# Worklog: One commit go per build

> Design + build plan companion to `./commit-go-scope.md`.

## What changed

- Nothing changes for a user yet: this is the design of #106, with no code and no release.
- It proposes a setting `commit_go: task | build`, so that one commit go can cover a build.
- Amendment B of ADR 0023 records the design with status `proposed`.
- The implementation is parked until the December gate review and runs together with #58.

## Parked

The implementation is parked until the December gate review (about 2026-12-22, #37:
"Parked until about 2026-12-22, reviewed together with a month of gate data: #42, #54, #58,
#67") and until #58's design. It runs together with #58, because both change when a go ends
in `approval.py`: one rewrite, one security review, one release check. The parking binds
the start of the implementation, not its content: T001 re-reads this design against the
review's outcome and #58's design, and records each change as a deviation before any other
task starts.

The design session (2026-12-06) wrote this worklog, the PRD and amendment B of ADR 0023
(status `proposed`). It built no code. The three design files went out as a docs PR (Refs
#106).

---

# Design

## Approach

The journal stamps the scope on the go's row when it appends the row. The go rule reads the
row. The hook does not change.

The core trade-off: one answer now covers commits whose code the user has not seen when
they answer. The user approves the plan's commit groups, named in the question, not the
code. The answer is opt-in, it ends when the stream leaves implement, and the push keeps its
own go, whose digest shows every commit.

Alternatives considered:

- **Read the setting when the gate answers** (`authorize`, `status`, `position`). Rejected:
  the fold would need the settings, so `status` and `position` would each read them
  (ADR 0009 keeps the fold a function of the events). And a change of the setting
  would widen every go already on record.
- **A scope field on `go-requested`.** Rejected: the model writes the request, so the model
  would decide the scope. The recorder does not compare the shown question with the
  request (ADR 0023 §5), so the user may not see what the field says.
- **A count of commits in the go** (fork 1 c). Rejected: the count would come from a row
  the model writes, and the command line names no task.

## Measurement

Read-only queries of this repo's journal (`mode=ro`) and of git, on 2026-12-06. The
journal holds 5,922 events from 2026-08-20 to 2026-12-06. The first marked go is from
2026-11-22, so for go data "all streams" and "the last 30 days" are one set. 39 streams
recorded a `task-done` in the last 30 days (67 in all).

| Measure | Value |
|---|---|
| Go requests | 50: 48 publish, 2 commit |
| Gos | 49: 47 publish, 2 commit, all marker `question`; 1 with no request (ADR 0023 §9) |
| Streams with a go | 32. Gos per stream: 1 in 26 streams, 2 in 3, 4 in 1, 6 in 1, 7 in 1 |
| Commit requests | 2, both on one stream, from a lead asking for a teammate's stream |
| `task-done` between consecutive gos of a stream | [0], [2], [3], [18, 8, 14], [14, 7, 8, 7, 6], [7, 6, 0, 6, 0, 0]; the streams with 4 to 7 gos are multi-PR streams |
| Gos asked while the previous go still held | 4 of 17 pairs |
| Commits per go (each merged PR's commits, committer time while a go was in force) | 72 commits under 49 gos. 1 commit: 28 gos; 2: 13; 3: 6; 0: 2 (amended later). Max 3 |
| Commits made while no go was in force | 0 |
| Answers other than the gate word | 2 of 50 (4%), both publish: 1 confirmed by a click 1 minute later, 1 changed the work |
| Commit go followed by a publish go with no `task-done` between | 2 of 2 (n = 2) |
| Answer latency, request to answer row (n = 50) | median 2.3 min, p75 38.9 min, max 877 min |

The production report adds one data point: 1 stream, 7 commits in 4 groups, 4 commit
dialogs in about 2 hours, 4 answers "commit", 0 changes to the plan. A counts-only query for
a production journal (streams printed as `s1`, `s2`, ...) went to the lead with report 1.

## Architecture

### The setting (FR-001, FR-012)

`settings.schema.json` gains a top-level `commit_go`:

```json
"commit_go": {
  "description": "How long the user's commit go lasts: until the stream's next task-done (task), or, for a go given during implement, until the stream leaves implement (build).",
  "enum": ["task", "build"],
  "default": "task",
  "x-scope": "any",
  "x-since": "<the release>"
}
```

`settings.py`'s `STATUS_KEYS` adds `commit_go`, so the brief's settings line shows it with
its source.

### The stamp (FR-003, FR-005, FR-007, FR-008)

`append_event` takes the resolved setting as a keyword, `commit_go="task"`. `cmd_append`
resolves it from `project_settings(resolution.project_dir)`, on the single and the batch
path. A value outside the set counts as `task`, with one stderr line; it never refuses the
append. The recorder runs the journal with the project root as its working directory
(`_common.py` `run_journal`), so the recorder's rows see the project's settings.

After the cap check, beside `recorded_by` (`append.py:179-185`):

1. On every `gate-decision` whose `gate`, trimmed and folded, is `commit` or `publish`,
   drop the key `scope`. The journal owns it. (`normalize_payload` has already folded the
   alias `kind` into `gate` at `append.py:175`.)
2. When the row is a go at the commit gate (`_go_gate(data) == "commit"`, actor role
   `user`, a user marker), the setting is `build`, and the stream's phase is `implement`,
   set `scope: "build"`. Read the phase inside the write transaction, beside the
   implied-phase read (`append.py:230-245`), not before it. Otherwise a `review-verdict`
   appended between the read and the write gives the go a scope with a seq after its own
   end row.

No other row gets the key. A row with no key is a task-scope go, so every row on record
keeps its meaning and no migration runs.

### When a go is in force (FR-002 to FR-006, FR-010, FR-014)

`approval.py` keeps one helper for when a go is in force. `_user_go_events` becomes a
per-row test:

- A row with no `scope`, or a publish go: it is in force while no `task-done` follows it
  (today's rule).
- A commit go with `scope: "build"`: it is in force while no end row follows it. An end row
  is a `phase-entered` whose `phase` is not `implement`, a `deviation` whose `kind`,
  trimmed and folded, is `scope`, or a `flow-suspended`, `flow-completed` or
  `flow-abandoned`. On a finished stream the command gate passes anyway (`not-live`, ADR
  0023 §15), so the two terminal ends matter only for a stream that is revived.

`user_go(events, "commit")` returns the earliest row in force, at the commit gate or the
publish gate. `user_go(events, "publish")` reads publish rows only, with today's rule.
`publish_authorization` does not change. The command gate (`authorize`) and
`fold_stream`'s `go` (so `status --json` and `position --json`) read `user_go`, so they
agree on a live stream (ADR 0009). shipgate-hud reads only `publish`. The stream is still
the one of the command's branch (§14).

`_waiting_witness` (`reply.py:307-320`) gains one bound: a witness counts only when it is
newer than the last `task-done` and newer than the newest go at its gate. Under `task` this
changes nothing, because a go newer than the witness is in force until the next
`task-done`. Under `build` it keeps an old witness from hiding the text of an ended
build-scope go: without it, `_hold_message` tests the witness first (`reply.py:333`) and
asks a confirming question for a request that the user already answered.

### The hold text (FR-009, FR-011)

`cmd_authorize` resolves `commit_go` the same way and passes it to `authorize`, for the text
only. `_hold_message` (`reply.py:329-355`) changes in two cases:

- No go is in force, the gate is `commit`, the setting is `build` and the stream is in implement:
  the text says that one go covers the build's commits until the stream leaves implement.
  It asks for a question that names the plan's commit groups, or the task ids of each
  commit when the plan names no groups.
- The newest commit go is a build-scope go that has ended: the text names it and the row
  that ended it ("the build-scope go of seq N ended at seq M: phase-entered review").

The other texts do not change. "since its last task-done" stays for a task-scope go.

### The flow text (FR-011, FR-013)

- `implement/SKILL.md`, **Committing**: with `commit_go: build`, ask the commit go once, at
  the build's first commit. The question names the plan's commit groups ("Commit C1 to C7
  as the plan lists them?"), or the task ids of each commit when the plan names no groups.
  Each group still commits after its tasks pass verify.
- `implement/SKILL.md`, **When to stop and reconsider**: when the plan's tasks or files
  change after a build-scope go, record a scope change (a `deviation` of kind `scope`). It
  ends the go, and the next commit asks again.
- `review/references/record.md`, **The user's go**: the sentence on when a go ends names
  both values.
- `docs/glossary.md` (**go**), `README.md` (the settings table and **The user's go**),
  `scripts/lean_config.py` (the setup text beside `enforce.command_gate`).

### Version and changelog

A minor version in `shipgate/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`.
The `CHANGELOG.md` entry names the hook-contract change, the opt-in and the default.

## Data flow

- The go: the user's answer → the recorder (`hooks/reply.py`) → `journal.py reply` plans the
  rows → `journal.py append --batch` → `cmd_append` resolves `commit_go` → `append_event`
  stamps `scope` → the row.
- The commit: `pre_tool_use.py` finds `git commit` → `journal.py authorize` → `user_go` reads
  the rows → pass, or hold with the text.
- The position: `status` and `position` → `fold_stream` → `go_answer` → `user_go`.
  shipgate-hud reads only `publish`.

## Data model / schema

A commit go row (`gate-decision`, gate `commit`, actor `user`, a user marker) may carry the
journal-owned key `scope` with the one value `build`. No new event type. No migration: a row
with no key is a task-scope go.

## API / contract changes

- The hook contract: under `build`, the command gate passes a commit for longer. The default
  keeps today's contract. This is the extra escalation of this repo's config.
- The status brief's settings line gains one key.
- `gate-decision` gains one owned key. A caller's value is dropped on the commit and publish
  gates.
- Not breaking: with the default, rows, texts and answers are those of today.

## Reference implementation

- The owned key: `recorded_by` in `append.py:179-185` (ADR 0010) and `observed` in
  `append.py:275-297` (ADR 0033): dropped from the caller's payload, set after the cap check.
- The setting: `clarify_confirm` in `settings.schema.json`, an `any`-scope enum with a
  default.
- When a go is in force: `_user_go_events` in `approval.py:37-56`.

## Threat model

ADR 0023 keeps ADR 0015's threat model: a net against a flow that forges the go through its
tools, no defence against deliberate circumvention.

| What a model could do | Today | With `build` |
|---|---|---|
| Commit a later task's code that the user never saw | Held after the next `task-done`; passes when the model commits before it records the `task-done` | Passes until the stream leaves implement. The user approved the plan's groups, named in the question |
| Commit files outside the plan | Not checked while a task-scope go is in force | Not checked while a build-scope go is in force, which is longer. The review sees the diff |
| Commit after a `not-ready` verdict | Passes when no `task-done` came after the go | Held: the verdict ends the build-scope go |
| Commit on another stream | Held (§14) | The same |
| Widen its own go | No: the model writes no go (§18, A3) | No: the journal stamps the scope from the project or user settings file. A model that can edit the project file can already set `enforce.command_gate: false` there |
| Plant a journal or a sidecar | A planted go row authorizes commits on its stream | The same row can cover more commits. The owner of a checkout controls its sidecar anyway |
| Keep the go alive by not recording | Skip `task-done` (the Stop gate catches ticked boxes) | Skip the review verdict: local commits pass, but the push needs the publish go, and its digest shows the commits |

## Risk ranking

`signals.py hotspots shipgate/scripts/_journal shipgate/hooks` (code graph, 2026-12-06):
`pre_tool_use.py` top (6 commits, 50% fix; this design does not change it), `vocab.py` top
(fan-in 26), `cli.py` top, `append.py` high, `reply.py` (the hook) top. `approval.py` and the
journal's `reply.py` are not in the top 20. `user_go` has four callers: `publish_authorization`
(`approval.py:154`), `go_answer` (`:114`), `commit_authorization` (`:110`) and `authorize`
(`reply.py:382`).

## CLAUDE.md / impact-map compliance

- Primary home: shipgate. shipgate-hud needs no change: it reads only `publish` from the
  journal, which does not change.
- Schema owner: n/a (no table change).
- Feature flag: the setting `commit_go`, default `task`.
- Security-sensitive area: the hook contract (`.claude/shipgate.md`, **Autonomy** and
  **Security-sensitive areas**). The full built-in `/security-review` is a task (T015).

---

# Build Plan

Tasks are ordered by dependency. `[P]` = independent of its siblings. Tests come first.
Every test module starts with `import _sandbox`. A test of the project root uses the nested
layout (an umbrella sidecar, a nested repository, the working directory in the nested one).

## Start
- [ ] T001 — The start gate: the December gate review is done and #58's design is on record. Re-read this design against both, and record each change as a `deviation` before any other task — file(s): none — done when: a `gate-decision` records the start, with the review's outcome and #58's state.

## Tests first
- [ ] T002 [P] — Tests for the setting: the schema holds `commit_go` (enum `task`, `build`; default `task`; `x-scope: any`); `journal.py config commit_go` prints `commit_go = task  (default)`; a bad value exits 2 in `config`; the brief's settings line shows `commit_go` with its source — file(s): `shipgate/tests/test_settings.py`, `shipgate/tests/test_journal.py` — done when: the new tests fail on today's tree.
- [ ] T003 [P] — Tests for the stamp: with `build` and the phase implement, a commit go row from each user marker (`question`, `prompt`, `shell`) gets `scope: build`; no key with `task`, with the phase design or review, on a publish go, or on a non-user row; a caller's `scope` on a commit or publish gate row never survives, plain or forced; a bad setting value stamps nothing and prints one stderr line; the batch path stamps the same — file(s): `shipgate/tests/test_journal_approval.py`, `shipgate/tests/test_journal.py` — done when: the new tests fail on today's tree.
- [ ] T004 [P] — Tests for when a go is in force: a build-scope go stays in force after a `task-done`; each end of FR-004 holds the next commit: a ready and a `not-ready` verdict through their implied `phase-entered`, `design-committed`, `design-queued`, `clarify-passed`, `capture-done`, a plain `phase-entered` of another phase, a `deviation` of kind ` Scope `, `flow-suspended`, and `flow-completed` and `flow-abandoned` each followed by a `phase-entered implement` that revives the stream; a `deviation` of another kind does not end it; a return to implement does not bring it back; a task-scope go ends at `task-done`; a publish go ends at `task-done` under `build`; on a live stream `go_answer` equals `authorize` for each case — file(s): `shipgate/tests/test_journal_approval.py` — done when: the new tests fail on today's tree and every existing go test passes.
- [ ] T005 [P] — Tests for the command gate end to end, through the hook with a temporary `HOME` and `CLAUDE_CONFIG_DIR` and the nested layout: a build-scope go, then a `task-done`, then `git commit` passes; after a review verdict it is held, and the text names the end row; a build-scope go on another stream does not pass it; no sidecar, `command_gate: false` and no stream pass with no journal run; a command that is not gated reads no file; the forgery-net cases pass unchanged — file(s): `shipgate/tests/test_hooks.py` — done when: the new cases fail on today's tree and the existing ones pass.
- [ ] T006 [P] — Tests for the hold text: with `build` in implement, the no-go text says one go covers the build and asks for a question that names the plan's commit groups or the task ids of each commit; with `task`, the text is today's; an ended build-scope go is named with its end row; a witness older than the newest go at its gate asks for no confirming question (witness, then build-scope go, then a review verdict, then `git commit`: the text names the end row, not `witness-waits`) — file(s): `shipgate/tests/test_journal_approval.py` — done when: the new tests fail on today's tree.
- [ ] T007 [P] — Prose pins: `record.md`, `implement/SKILL.md`, the glossary and the README say when a go ends under both values and name the setting; `implement/SKILL.md` defines the scope change (a `deviation` of kind `scope`); the implement skill's size budget moves by the counted words — file(s): `shipgate/tests/test_prose.py` — done when: the pins fail on today's text.

## Journal
- [ ] T008 — The setting and the brief line — file(s): `shipgate/settings.schema.json`, `shipgate/scripts/_journal/settings.py` — done when: T002 passes.
- [ ] T009 — The stamp — file(s): `shipgate/scripts/_journal/append.py`, `shipgate/scripts/_journal/cli.py`, `shipgate/scripts/_journal/vocab.py` — done when: T003 passes.
- [ ] T010 — When a go is in force — file(s): `shipgate/scripts/_journal/approval.py` — done when: T004 passes and the full suite stays green.
- [ ] T011 — The hold text and the witness bound — file(s): `shipgate/scripts/_journal/reply.py`, `shipgate/scripts/_journal/cli.py` — done when: T005 and T006 pass.

## Flow text
- [ ] T012 — The flow texts of the Architecture — file(s): `shipgate/skills/implement/SKILL.md`, `shipgate/skills/review/references/record.md`, `shipgate/docs/glossary.md`, `shipgate/README.md`, `shipgate/scripts/lean_config.py` — done when: T007 passes.

## Release
- [ ] T013 — Amendment B of ADR 0023 from `proposed` to `accepted` (with the changes T001 recorded), and the frontmatter status to `accepted (amended <date>, #106)`; the version in both files; the changelog entry; after the merge, `claude plugin tag --push` in `shipgate/` (root `CLAUDE.md`) — file(s): `shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md`, `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `shipgate/CHANGELOG.md` — done when: both versions match and the version tests pass.
- [ ] T014 — Freeze: the full shipgate suite, the astrolabe suite, and a grep of the diff for private names, machine paths and session ids — file(s): none — done when: each run passes with its counts cited and the grep finds 0 hits.
- [ ] T015 — The security review: the full built-in `/security-review` on the commit, as `review/references/security-review.md` says; each finding is a fix round — file(s): none — done when: a ready verdict names the review.
- [ ] T016 — The live check: one executive build in a scratch project with `commit_go: build` and a plan of four commit groups, never against the user's real config — file(s): none — done when: the counts of commit and publish dialogs (expected 1 and 1) and the hold after a `not-ready` verdict are written in Deviations & notes (SC-001).

## Traceability
- FR-001 → T002, T008
- FR-002 → T004, T010
- FR-003, FR-004, FR-005 → T003, T004, T009, T010
- FR-006 → T004, T010
- FR-007, FR-008 → T003, T005, T009
- FR-009 → T006, T011
- FR-010 → T004, T010
- FR-011 → T007, T012, T016
- FR-012 → T002, T008
- FR-013 → T004 (no mode branch in the rule)
- FR-014, FR-015 → T005
- SC-001 → T016
- SC-002 → T004, T014
- SC-003 → T004, T005
- SC-004 → T005, T014
- SC-005 → T004
- SC-006 → T015, the publish's separate merge question

No eval: the rule is deterministic in the journal and unit tests pin it. The only model
behaviour that changes is the question text, and T016 shows it. 0 USD.

## Deviations & notes (filled during implementation)

- 2026-12-06 — Design session only (teammate-106): measured, sent six forks to the lead,
  wrote the design after the answers. No build, no commit.
- 2026-12-07 — The user's publish go for the design files (a docs PR, Refs #106). One
  reviewer (conventions + design-alignment) on the docs diff, as the lead's brief asked. All
  20 findings fixed in the docs; none changed a decision of amendment B. The orchestrator ran
  the fix pass alone: the fix diff is wording in three docs files.

- 2026-12-07 — The text rule of FR-002 shipped in 0.54.0 (#34's PR, Refs #106), ahead of
  the build: while a commit go is in force, the flow asks no new one. In three production
  journals, 55 of 96 commit gos were asked while an earlier go was still in force. The cost:
  inside one `task-done` window, the user no longer sees each later commit group before it
  lands. No code of this design was built.

## Rejected findings

### Review round 1

No finding was rejected. Each finding below is fixed in the docs. F4 and F17 share the
location `commit-go-scope.worklog.md:254`; both are fixed.

- F1 HIGH `shipgate/docs/prd/commit-go-scope.md:91` — The `scope` deviation kind had no definition; B2, FR-004, FR-011 and T012 now define it as a change of the plan's tasks or files after the go.
- F2 MEDIUM `shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md:466` — shipgate-hud reads only `publish`; B4, FR-010 and the worklog no longer say it reads the commit go.
- F3 MEDIUM `shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md:420` — The status line now separates the four user answers from the two lead rulings.
- F4 MEDIUM `shipgate/docs/prd/commit-go-scope.worklog.md:254` — The terminal ends are tested on a revived stream, and `go_answer` equals `authorize` on a live stream only (T004, SC-003, SC-005).
- F5 MEDIUM `shipgate/docs/prd/commit-go-scope.worklog.md:146` — A witness older than the newest go at its gate no longer asks for a confirming question (B6, FR-009, T006, T011).
- F6 MEDIUM `shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md:474` — With no commit groups in the plan, the question names the task ids of each commit.
- F7 MEDIUM `shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md:422` — The undefined term "window" is gone; #58 is named as the change of when a publish go ends.
- F8 MEDIUM `shipgate/docs/prd/commit-go-scope.md:135` — One term per concept: the implementation is "parked", a valid go is "in force", "hold" is the command gate's deny, and the go is "build-scope" or "task-scope".
- F9 LOW `shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md:418` — The heading follows the repo form "## Amendment (date, #N)", and the status line says that "the amendment" in earlier text means the one of #52.
- F10 LOW `shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md:10` — The frontmatter form stays; T013 sets it to `accepted (amended <date>, #106)`.
- F11 LOW `shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md:452` — The terminal ends are stated as a reading of fork 2, in B2 and in an executive assumption.
- F12 LOW `shipgate/docs/prd/commit-go-scope.worklog.md:119` — The stamp reads the phase inside the write transaction.
- F13 LOW `shipgate/docs/prd/commit-go-scope.md:84` — FR-002, FR-007 and the Consequences say that a caller's `scope` is dropped under both values.
- F14 LOW `shipgate/docs/prd/commit-go-scope.worklog.md:121` — The stamp reads `gate` after `normalize_payload` has folded the alias `kind`.
- F15 LOW `shipgate/docs/prd/commit-go-scope.worklog.md:203` — The line ranges are 179-185, 275-297 and 329-355.
- F16 LOW `shipgate/docs/prd/commit-go-scope.worklog.md:252` — T002 cites the output `commit_go = task  (default)`.
- F17 LOW `shipgate/docs/prd/commit-go-scope.worklog.md:254` — T004 lists `design-queued` and `capture-done`, and B2 says "trimmed, any case".
- F18 LOW `shipgate/docs/prd/commit-go-scope.worklog.md:269` — T013 names the `claude plugin tag --push` step.
- F19 LOW `shipgate/docs/prd/commit-go-scope.md:88` — FR-004 and B2 list one end per bullet.
- F20 LOW `shipgate/docs/prd/commit-go-scope.worklog.md:219` — The threat model names the project or user settings file.
