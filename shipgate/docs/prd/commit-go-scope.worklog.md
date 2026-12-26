---
type: worklog
title: "Worklog: One commit go per build"
created: 2026-12-06
updated: 2026-12-24
tags:
  - worklog
  - shipgate
  - hooks
status: done
issue: "#106 (https://github.com/worm2fed/pandora/issues/106); tracked in #37"
prd: "./commit-go-scope.md"
related:
  - ./approval-path.worklog.md
  - ./briefed-pass-hold.worklog.md
  - ../adr/0023-the-users-go-is-recorded-where-the-user-answers.md
---

# Worklog: One commit go per build

> Design + build plan companion to `./commit-go-scope.md`.

## What changed

- The journal refuses a second commit go request while a commit go is in force, and says "commit now".
- The setting `commit_go`: `task` (the default), `build` (one go for the build) or `commit` (ask each time).
- A go ends when its stream is suspended, finished or restarted, and at a later reply that is no go.
- An open MR/PR ends no go. The model still records no go. No hook script changes.
- shipgate 0.63.0 and shipgate-hud 0.15.2 (a text patch). ADR 0023, amendment B, is accepted.

## State

The code, the tests and the texts are built, and the proving runs pass (T001 to T014, T017 to T023,
T026, T027). The records of T015 (the built-in `/security-review` on each commit) and T016 (the release
check, which the lead runs) are outside this file. The
design came in three rounds: the build-scope go (2026-12-06), the in-force refusal (round 2) and
the end of a go with its work (round 3, both 2026-12-24). One release covers the three parts, with
one full security review.

**To read the change.** Start here:

1. The PRD: FR-016 to FR-031 and **Known limits**.
2. ADR 0023, amendment B.
3. This worklog: **When a go ends**, **The in-force refusal**, **The hook does not change**, then
   **Deviations & notes** and the review rounds.
4. The code: `go_end` in `_journal/approval.py` is the one rule.

**An old go on this stream.** The stream still holds the publish go of the first round's docs
PR. Under the new rule it ended at the `flow-suspended` row. Every release up to 0.62.0
took it as in force until the stream's next `task-done`, which came at T001. The build asks for a
new go.

---

# Design

## Approach

Three parts, all in the journal. No hook script changes.

1. **The build-scope go.** The journal stamps the scope on the go's row when it appends the
   row. The go rule reads the row.
2. **The in-force refusal.** `append` refuses a commit go request while a commit go is in
   force. The flow's first step of an ask is that append, so the refusal comes before the
   dialog.
3. **A go ends with its work.** One function names the row that ends a go. The command gate, the
   position, `mr-opened` and the refusal read it.

The core trade-off of part 1: one answer covers commits whose code the user has not seen when
they answer. The user approves the plan's commit groups, named in the question, not the code.
The value is opt-in, the go ends when the stream leaves implement, and the push keeps its own
go. The digest before the first push shows every commit.

The core trade-off of part 2: the user no longer sees each later commit group before it lands,
and the refusal wins over an instruction in words. `commit_go: commit` is the way out.

The core trade-off of part 3: a new commit on an open PR still passes on the older go when no
`task-done` came between. In return a stream that spans several repositories answers one publish
question for all of them. A reply about something else can cost one more question.

Parts 2 and 3 are designed inline, with no architect fan. The answers to forks F1 to F8 and G1
to G5 leave one approach. Probes in scratch copies confirmed it (**Probes**).

Alternatives considered for part 1:

- **Read the setting when the gate answers** (`authorize`, `status`, `position`). Rejected:
  the fold would need the settings, so `status` and `position` would each read them
  (ADR 0009 keeps the fold a function of the events). And a change of the setting
  would widen every go already on record.
- **A scope field on `go-requested`.** Rejected: the model writes the request, so the model
  would decide the scope. The recorder does not compare the shown question with the
  request (ADR 0023 §5), so the user may not see what the field says.
- **A count of commits in the go** (fork 1 c). Rejected: the count would come from a row
  the model writes, and the command line names no task.

Alternatives considered for parts 2 and 3 are in ADR 0023, amendment B.

## Measurement

### Round 1, this repo's journal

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
dialogs in about 2 hours, 4 answers "commit", 0 changes to the plan.

### Round 2, 2026-12-24

| Measure | Value |
|---|---|
| Three production journals, 2026-12-08 to 2026-12-22 (the recount in #106) | 29 consecutive pairs of commit gos: 17 (59%) with no `task-done` between, 12 (41%) after one |
| The same share before the text rule of 0.54.0 | 55 of 96 (57%) |
| Production streams with 3 or more commit gos | 3, against a bar of 2 |
| This repo's journal, all time: requests | 82 publish, 2 commit |
| Commit requests under a commit go | 1 of 2 |
| Publish requests under a publish go | 2 of 82. Both came after an `mr-opened` and a new verdict |
| Settings read (`project_settings`), 30 calls in this repo | median 1.6 ms, max 2.8 ms |

Correction (2026-12-26): the second row is not "the same share" as the first. The first counts
pairs (17 of 29, 59%), and the second counts gos (55 of 96, 57%). 20 of the 96 are the first
go of their stream and are in no pair. On pairs the share before the text rule is 55 of 76
(72%), and chance can explain the fall to 59% (one-sided Fisher p 0.13). So the rows neither
show "no change" nor prove an effect. The trigger of the build is the row below them: 3
streams, against a bar of 2.

### Round 3, 2026-12-24

Read-only queries of this repo's journal and of git. The journal keeps no record of a push, so
the unit is a branch commit of a merged PR, by its committer time.

| Measure | Value |
|---|---|
| Streams with a go, all with a merged PR | 62, with 73 merged PRs and 111 branch commits |
| Commits made under a go, by the rule of 0.61.2 | 107 |
| Held by an end at `flow-suspended`, `flow-completed` or `flow-abandoned` | 0 of 107 |
| Held by an end at `mr-opened` | 2 of 107, both a merge of main into an open PR |
| Streams here that open two PRs in one go window | 0 of 65 with an `mr-opened` |
| Three production journals, PR streams since 2026-11-22 (the lead's count) | One project has several repositories: 11 of its 27 PR streams have MRs in 2 or more, and 10 open two in one go window. The other two journals: 0 |
| Publish gos with an `mr-opened` before the next `task-done` | 70 of 78 |
| Witnesses after a go, with no `task-done` between | 0 of 5 |
| Streams with a second `flow-started` | 0 |

### Probes

Each probe is a scratch copy of the plugin. No copy is part of this change.

- **Round 2**: a minimal refusal in `_validate_go_request`. The design's reviewer ran all 44
  test modules on a copy with `commit_go` in the schema and in the settings line. The refusal
  broke 3 tests, and each asks twice with no `task-done` between (T018 names them). The
  settings line broke the pins that T002 names.
- **Round 3**: the rule of FR-025 to FR-029, with a minimal refusal and unchanged hooks. 12 test
  modules ran on it: the go, gate, hook, fold, digest, close-out and contract tests. Only the
  same 3 tests failed.
- **Round 3, all row sequences** of 1 to 4 rows from 14 row kinds, each witness after its go
  request, with no build-scope go (24,430 sequences). In 0 of them does a commit, a push or an
  `mr-opened` pass that 0.62.0 holds. In 0 does the refusal name a go while the commit gate holds.
  In 0 is the push open and the commit closed. In 0 does an `mr-opened` row change the answer of a
  gate.
- **Round 3, through the unchanged hook**, with two nested repositories on one branch: the cases
  of SC-013, a `flow-suspended`, and the replies of FR-027 in two sessions answered as the PRD
  says.

## Architecture

### The setting (FR-001, FR-012, FR-016)

`settings.schema.json` gains a top-level `commit_go`:

```json
"commit_go": {
  "description": "How much one commit go of the user covers. commit: the flow asks before each commit. task: every commit until the stream's next task-done. build: for a go given during implement, every commit until the stream leaves implement or its scope changes.",
  "enum": ["commit", "task", "build"],
  "default": "task",
  "x-scope": "any",
  "x-since": "0.63.0"
}
```

`settings.py`'s `STATUS_KEYS` adds `commit_go`, so the brief's settings line shows it with
its source. `status --json` then holds `settings.commit_go`.

`vocab.py` holds the closed values once: `CommitGo = Literal["commit", "task", "build"]`,
the key `scope`, its one value `build`, and the deviation kinds that end a build-scope go, `scope`
and `plan-change`.

### Reading the setting (FR-001, FR-007)

`append_event` already takes `project_dir`, so its signature does not change. Before the write
transaction, beside `_record_observation`, one helper reads `commit_go`: `commit_go_setting` in
`project.py`. `append` calls it only for a `gate-decision` or a `go-requested` at the commit gate,
and `authorize` only for a commit hold in implement with no waiting witness. No other call reads a
settings file for this.

The helper never raises, and its read is bounded. The command gate passes a command when `authorize`
fails or takes more than 5 seconds, so an error or a slow read would turn a hold into a pass:

- It reads the two settings files only, the project's and the user's. It reads no `shipgate.md`: the
  setting has no line there, and the parse of a crafted heading takes longer than 5 seconds.
- The resolver gets the one key `commit_go` of each file, not every key.
- A settings file above 1 MB counts as `task` and is not read. An integer of more than 20 digits is
  read as a float, because Python 3.9 takes about 8 seconds for a million digits.

A value outside the set, a settings file that is not a JSON object or cannot be read, and a schema
that cannot be read each count as `task`, with one stderr line in ASCII. None of them refuses a go
row. A project settings file that is not JSON stops every `append` with exit 1 before this step, as
today (`project.py` `find_sidecar`).

The recorder runs the journal with the project root as its working directory
(`_common.py` `run_journal`), so the recorder's rows see the project's settings. A request
reads the settings file above its own working directory, also with `--db`.

### The stamp (FR-003, FR-005, FR-007, FR-008)

After the cap check, beside `recorded_by` (`append.py:179-185`):

1. On every `gate-decision` whose `gate`, trimmed and folded, is `commit` or `publish`,
   drop the key `scope`. The journal owns it. (`normalize_payload` has already folded the
   alias `kind` into `gate` at `append.py:175`.)
2. When the row is a go at the commit gate (`_go_gate(data) == "commit"`, actor role
   `user`, a user marker), the setting is `build`, and the stream's phase is `implement`,
   set `scope: "build"`. Read the phase inside the write transaction, not before it.
   Otherwise a `review-verdict` appended between the read and the write gives the go a scope
   with a seq after its own end row. The write runs at most twice (`append.py:188`), so each
   try drops the key and sets it again.

The phase is `fold_stream(events)["phase"]`, for the stamp and for the refusal. It is null on
a lead stream (`fold.py:268-273`). `folded_phase` is not: it ignores the lead mark.

No other row gets the key. A row with no key is a task-scope go, so every row on record
keeps its meaning and no migration runs.

A `verify-run` and a `task-done` move a stream back to implement. So under `build` a commit
go in a fix round is a build-scope go too, and the next verdict ends it.

### When a go ends (FR-002 to FR-006, FR-010, FR-014, FR-025 to FR-028)

`approval.py` holds one pure function. Every reader of a go uses it:

```
STREAM_ENDS = flow-suspended, flow-completed, flow-abandoned, flow-started

go_end(go, ordered):         # the first later row that ends GO, else None
  a row of STREAM_ENDS                                ends every go
  a hook-written reply-witnessed whose request is
  newer than GO:       at the commit gate             ends every go
                       at the publish gate            ends a publish go
  a build-scope go:   phase-entered of a phase other than implement,
                      a deviation whose kind, trimmed and folded, is scope or
                      plan-change
  any other go:       task-done
```

A build-scope go is a commit go with `scope: "build"`. A go is in force or ended as a whole. So
when a publish go opens the push, it also opens the commit.

- `user_go(events, gate)` returns the earliest go that satisfies `gate` and has no end. A row that
  ends a go ends every older go of its kind too, so `_first_in_force` finds it with a binary
  search over `go_end`. A walk over each go took more than 5 seconds on a stream with thousands
  of gos.
- An `mr-opened` is no end (FR-026).
- `publish_authorization` and `fold_stream`'s `go` read `user_go`, so `mr-opened`, `status
  --json`, `position --json` and the digest agree with the command gate on a live work stream
  (ADR 0009). On a lead stream `authorize` holds before it reads a go (ADR 0053, amendment
  A1). `security_review_hold` does not change.
- `_validate_mr_opened` (`gates.py:465-467`) reads three row types today: `task-done`,
  `review-verdict` and `gate-decision`. With them it would not see a `flow-suspended` or a
  witness, and it would accept an ended go. `approval.py` exports `GO_ROW_TYPES`, every type
  that the rules read, and `_validate_mr_opened` reads those.
- On a finished stream the command gate passes anyway (`not-live`, ADR 0023 §15). So the
  terminal ends matter for a stream that is revived.
- shipgate-hud reads only `publish`. Its shape does not change, only its value.

**Which witness counts.** A witness carries `request`, the seq of its go request. It ends a go only
when that request is newer than the go. A publish go closes no commit request (`closes_request`,
`approval.py:285-296`), so an older commit request can stay open, also in another session. A
later reply there writes a witness that is newer than the go, but its question is older. The user
declined nothing, and the go stays. The same test covers one reply that gives a publish go and a
commit witness: both requests are older than the go. So `plan_reply` does not change. A
`request` that is no integer ends nothing.

`_waiting_witness` (`reply.py`) gains three bounds. A witness counts only when it is newer
than the last `task-done` or `STREAM_ENDS` row, newer than every go that satisfies the gate
asked about, and not older than the row that ended the newest of those gos. For the commit gate
these are the commit gos and the publish gos. Without the first bound, a revived stream would get
a confirming question for a request of its earlier life. Without the other two, an old witness
hides the row that ended the go. The third bound is from the build (review round 4). A witness
that ended the go is itself that row, so it still waits.

### The in-force refusal (FR-017 to FR-020, FR-024)

`approval.py` gains two more pure functions. They read `go_end`, so the refusal and the command
gate cannot disagree:

```
commit_go_scope(setting, phase) = "build" if setting == "build" and phase == "implement"
                                  else "task"          (the stamp reads it too)

refusing_go(events, scope):       # scope: what a new go would get
  the newest commit go G with
    go_end(G, ordered) is None                             (it is in force)
    and not (scope == "build" and G has no scope "build")  (it covers as much)
  or None
```

`gates._validate_go_request` calls it for a request at the commit gate when the setting is not
`commit`. That check already runs on the plain and on the forced path (`append.py:204-216`),
so `--force` waives nothing. It runs after the checks for a live stream, inside the write
transaction. The refusal is a `GateViolation`: exit 4, no row, no marker file.

On a lead stream (the fold's `kind` is `lead`) the check is skipped. The gate holds there
whatever go the stream has, so "commit now" would be false. A plain request on a lead stream
is refused as today, and a forced one lands as today.

The text for a task-scope go:

```
gate violation: go-requested: stream 'feat/x' already holds the user's commit go, so nothing
was written. The go is seq 812 of 2026-12-24 10:12, for "Commit T003-T005?". It ends at the
stream's next task-done, or when the stream is suspended, finished or started again, or at a later
reply that is no exact go. Commit now, and ask the user nothing. If another session works on this stream, tell it that its commit passes. --force
does not waive this. A user who wants a go for each commit sets `commit_go: commit` in a
settings file. Never set it on their behalf.
```

For a build-scope go, the end is: "It ends when the stream leaves implement, at a deviation of
kind scope or plan-change, when the stream is suspended, finished or started again, or at a later
reply that is no exact go." The question comes from a
journal row, so it prints on one line, clipped, and is left out when it is not a string.

Who meets it:

| Asker | What happens |
|---|---|
| The session's own flow | It reads the refusal and commits. The command gate passes. |
| A lead, for a child's stream | The refusal names the child's stream. The lead tells the child to commit. |
| A session that a lead started | It asks its lead only when a go is due. The refusal, or the pass of the gate, says that none is. |
| The recorder's confirming question | The witness ended the older go, so the request lands and the question opens. |
| The command gate's printed request | It always lands: the gate prints it only when no go is in force. |
| shipgate-hud's dialog | No change. It asks at the publish gate only and writes no go request. |
| A worker | No change. It never asks. |

`ask` and `executive` mode meet the same rule.

### The hook does not change (FR-015, FR-029)

`command_gate` in `hooks/pre_tool_use.py` asks `authorize` once per directory, for the strongest
gate of the line: `publish` when the line also commits. That is right as long as an open push
means an open commit. `go_end` keeps it so, because a witness at the commit gate also ends an
older publish go. If it left the push open, `git commit && git push` would pass a commit that the
user has just declined.

No file under `shipgate/hooks/` changes, and neither does the recorder's plan. The hooks see the new
rule through `authorize` and `append` only.

### The hold text (FR-009, FR-011, FR-030)

`authorize` takes the project directory. It reads `commit_go` only when it holds a commit for
want of a go, so a pass costs nothing more. It reads it through `commit_go_setting`, which never
raises: every failure counts as `task`. This is a safety rule. An error makes `authorize` exit 1,
and the hook then passes the command (ADR 0023 §15), so a raised error would turn a hold into a
pass.

The text of a hold for want of a go (`_no_go_hold_message`) changes in two cases:

- No go is in force, the gate is `commit`, the setting is `build` and the stream is in implement:
  the text says that one go covers the build's commits until the stream leaves implement.
  It asks for a question that names the plan's commit groups, or the task ids of each
  commit when the plan names no groups.
- The newest go that satisfied the gate ended at a row other than a `task-done`. In place of
  "holds no go for the commit gate since its last task-done", the text names the go and the row:
  "the user's publish go (seq N) ended at seq M (flow-suspended)", "the user's build-scope commit
  go (seq N) ended at seq M (phase-entered review)", "the user's publish go (seq N) ended at seq M
  (a reply to the commit question that was no go)". The ways forward stay. Today's text stays in
  three cases: no go at all, a `task-done` after that row, and a witness that waits for its
  confirming question at the gate asked about.

The refusal of `mr-opened` (`MR_OPENED_REFUSAL`, `gates.py:333-344`) asks for a go "recorded after
the last task-done". A stream can hold such a go that has ended. So the refusal gains the same
clause and one sentence: the go must be in force. Its head keeps its words, because
`test_journal_gates.py:879-880` pins them.

One helper in `approval.py` gives the ended go and its end row, and the clause that names them.
`gates.py` and `reply.py` load after `approval.py` and import it.

The text of a waiting witness says "holds no go in force": the witness can itself have ended a
go (review round 1). The other texts do not change: the lead hold, the briefed-pass hold and the
digest clause at the publish gate.

### The flow text (FR-011, FR-013, FR-022, FR-023)

One path in all five texts. The flow records the go request first, on its own, and reads the
answer before it opens a question. When the request lands, it asks. When the journal refuses
because a commit go is in force, it commits and asks nothing. The check of `position --json`
goes: the request gives the same answer in the step the flow takes anyway.

An ask for several streams appends its requests one by one, not in one `--batch`. A stream whose
request is refused is left out of the question's options: its commit passes already.

The texts also say when a go ends: at the stream's next `task-done`; when the stream is
suspended, finished or started again; and when the user answers a later question at that gate
with anything but an exact go. An open MR/PR ends no go, so one go covers every repository of a
change.

| Text | Change |
|---|---|
| `skills/implement/SKILL.md`, **Committing** | The one path. With `commit_go: build`, the question at the build's first commit names the plan's commit groups ("Commit C1 to C7 as the plan lists them?"), or the task ids of each commit. When a go ends under `task` and under `build`. |
| `skills/review/references/record.md`, **The user's go** | The same path in the numbered steps. Step 1 says: send the request on its own. |
| `skills/flow/references/epic-mode.md` | "While a commit go is in force, ask no new one" becomes the one path, in one sentence. `mr-opened` is refused unless "the publish go is recorded" (`:39-40`): it says "is in force". |
| `README.md`, **The user's go** | The refusal, the three values, when a go ends, and the plain sentences of FR-023 and FR-031: a reply to a later question that is no exact go ends the older go, and after a "no" to a commit question the push asks again too. |
| `docs/glossary.md`, **go** and **witness** | When a go ends under each value, and a new entry **in-force refusal**. A witness authorizes nothing, and it can end an older go. |

More places change with them:

- `implement/SKILL.md`, **When to stop and reconsider**: when the plan's tasks or files
  change after a build-scope go, record a scope change (a `deviation` of kind `scope` or
  `plan-change`). It ends the go, and the next commit asks again. The paragraph that offers the
  kinds (`:185-190`) says the same in one clause.
- `README.md`: a row for `commit_go` in the settings table.
- `skills/retro/SKILL.md`: the row for 3 or more commit gos names `commit_go: build` as the
  setting.
- `CHANGELOG.md`: the entry says that a user who wants a go per commit sets
  `commit_go: commit`, and that until then the refusal wins over an instruction in words. It
  names the new holds: a suspended, finished or restarted stream, and any reply that is not an
  exact go, also one about something else.
- `skills/review/SKILL.md`, **Publishing follows the record, not the momentum**, two sentences.
  The first lists the user's publish go as an event "appended after its last `task-done`": it
  says "the user's publish go, still in force". The second says that the go "is on record after
  the last `task-done`": it says "is in force". The file is at its whole budget of 25,310
  characters. The second edit saves what the first one adds.
- `skills/review/references/security-review.md`, step 4: "covers the push until the next
  `task-done`" becomes "covers the push while it is in force".
- `README.md`, **Flow journal**: the sentence on what `mr-opened` needs says "in force".
- `shipgate-hud/hooks/publish.ts`, `MISSING` (`:1152-1155`): the approval must be in force, not
  only "recorded after the last `task-done`". The doc comment above it changes with it. Two tests
  of `publish.test.ts` pin the text in three literals (`:831`, `:1636`, `:1639`).
- `shipgate-hud/README.md`, two sentences: the approval "after the last `task-done`" (`:187`),
  and "lasts until the stream's next `task-done`" (`:220`).
- `shipgate-hud/docs/adr/0010-the-publish-dialog-records-the-approval.md` (`:70`): a dated note
  that an approval also ends at the rows of FR-025 and FR-027. FR-021 of the HUD's PRD (`hud.md`)
  stays as it is: it is the record of an old release, and the code has moved past it before.

`scripts/lean_config.py` needs no change: it lists sentences of old configs, and no config
ever held this setting. `/shipgate:setup` does not ask for it, as for `clarify_confirm`.

### Version and changelog

A minor version, 0.63.0, in `shipgate/.claude-plugin/plugin.json` and
`.claude-plugin/marketplace.json`. The lead gives it at build time.

shipgate-hud needs a patch release, 0.15.2, in the same PR. One text that it
shows the model becomes false (`MISSING` in `hooks/publish.ts`), and two sentences of its README.
No code path of it changes: its decoder reads `publish` and `settings.handoff.tokens`, their shapes
stay, and it writes no go request. Its test fixture `tests/fixtures.journal.ts` is generated again,
because `status --json` gains `settings.commit_go`. Its dependency range stays `>=0.32.0`.

## Data flow

- The request: `append --type go-requested` → `append_event` reads `commit_go` →
  `_validate_go_request` → `refusing_go` → `go_end` → a row and a dialog, or exit 4 and a
  commit.
- The go: the user's answer → the recorder (`hooks/reply.py`) → `journal.py reply` plans the
  rows → `journal.py append --batch` → `append_event` reads `commit_go` and stamps `scope` →
  the row.
- The commit and the push: `pre_tool_use.py` finds the gated commands → `journal.py authorize`
  for the strongest gate → `user_go` → `go_end` → pass, or hold with the text.
- The position: `status` and `position` → `fold_stream` → `go_answer` → `user_go`.
  shipgate-hud reads only `publish`.

## Data model / schema

A commit go row (`gate-decision`, gate `commit`, actor `user`, a user marker) may carry the
journal-owned key `scope` with the one value `build`. No new event type. No migration: a row
with no key is a task-scope go. A refused request leaves no row.

## API / contract changes

- The hook contract, for every user: the command gate holds a commit and a push after a
  `flow-suspended`, `flow-completed`, `flow-abandoned` or new `flow-started`, and after a
  witness. This is the extra escalation of this repo's config. No hook script changes.
- The hook contract, under `build` only: the command gate passes a commit for longer.
- `mr-opened` is refused when the only go has ended and no ready verdict stands.
- `append --type go-requested` at the commit gate has a new refusal, exit 4, under `task` and
  `build`. This changes the default. The release note says so.
- The status brief's settings line and `status --json`'s `settings` gain one key.
- `gate-decision` gains one owned key. A caller's value is dropped on the commit and publish
  gates.
- `publish` and `go` in `status --json` and `position --json` keep their shape. Their value can
  be `held` where it was `authorized`.

## Reference implementation

- The owned key: `recorded_by` in `append.py:179-185` (ADR 0010) and `observed` in
  `append.py:275-297` (ADR 0033): dropped from the caller's payload, set after the cap check.
- The setting: `clarify_confirm` in `settings.schema.json`, an `any`-scope enum with a
  default.
- When a go is in force: `_user_go_events` in `approval.py:40-57`.
- A pure rule with its own refusal text and an exhaustive test over row sets:
  `security_review_hold` in `approval.py:157-192` and its messages in `gates.py` (#58).

## Threat model

ADR 0023 keeps ADR 0015's threat model: a net against a flow that forges the go through its
tools, no defence against deliberate circumvention.

| What a model could do | Today | With this change |
|---|---|---|
| Commit a later task's code that the user never saw | Held after the next `task-done`; passes when the model commits before it records the `task-done` | `task`, `commit`: the same. `build`: passes until the stream leaves implement. The user approved the plan's groups, named in the question |
| Commit files outside the plan | Not checked while a go is in force | The same, and for longer under `build`. The review sees the diff |
| Commit or push on a go whose PR has merged | Passes until the next `task-done` | Held once the stream is suspended, finished or started again. Before that it passes, as today (a known limit) |
| Commit after the user declined a new request | Passes on the older go | Held, also in a line that pushes: the witness ended the older go as a whole |
| Leave out the row that ends a go | Skip `task-done` (the Stop gate catches ticked boxes) | It can also leave out `flow-suspended`. The answer is then today's, never wider |
| Commit after a `not-ready` verdict | Passes when no `task-done` came after the go | `build`: held, because the verdict ends the build-scope go. `task`: the same as today |
| Commit on another stream, or on a lead stream's branch | Held (§14; ADR 0053, amendment A1) | The same |
| Widen its own go | No: the model writes no go (§18, A3) | No: the journal stamps the scope from the project or user settings file. A model that can edit the project file can already set `enforce.command_gate: false` there |
| Turn the refusal off | n/a | It can write `commit_go: commit` in a settings file. That only brings dialogs back. The text says never to do it |
| Use the refusal as a go | n/a | No: the refusal writes no row. The command gate still decides, from the same rows |
| Plant a journal or a sidecar | A planted go row authorizes commits on its stream | The same row can cover more commits, and it refuses a request that the gate would not have needed. Its question text prints on one clipped line. The owner of a checkout controls its sidecar anyway |
| Keep the go alive by not recording | Skip `task-done` (the Stop gate catches ticked boxes) | `build`: skip the review verdict. Local commits pass, but the first push needs the publish go, and its digest shows the commits |

## Risk ranking

`signals.py hotspots` over the plan's files (code graph, 2026-12-24, 7afa431). The top five:
`README.md` (churn top, fix mid), `shipgate-hud/README.md` (churn top, fix high),
`review/SKILL.md` (churn top, fix mid), `docs/glossary.md` and `implement/SKILL.md` (churn top).
Also top: `hooks/pre_tool_use.py`, `shipgate-hud/hooks/publish.ts`, `record.md`, `vocab.py`,
`gates.py` and `cli.py`. `approval.py`, `append.py`, `reply.py` and `settings.py` rank high.
`user_go` has four callers: `publish_authorization` (through `_publish_base`, `approval.py:274`),
`go_answer` (`:154`), `commit_authorization` (`:150`) and `authorize` (`reply.py:488`). The
text pins of T007 and the unchanged go tests of T004 pin today's behaviour before each change.
`hooks/pre_tool_use.py` does not change. T005 and T023 run it as it is.

## CLAUDE.md / impact-map compliance

- Primary home: shipgate. shipgate-hud: one text, two README sentences and its test fixture.
- Schema owner: n/a (no table change).
- Feature flag: the setting `commit_go`, default `task`.
- Security-sensitive area: the hook contract (`.claude/shipgate.md`, **Autonomy** and
  **Security-sensitive areas**). The full built-in `/security-review` is a task (T015).
- Imports: `append.py` takes one more name from `project.py`, an earlier module. No module of
  `_journal/` loads earlier or in addition, `approval.py` adds no module of the standard library
  (`TestApprovalImportCost`), and no hook script changes. So no start-time A/B is due.
- Pinned text: `test_prose.py` pins sentences of FR-002, FR-011 and the PRD's note of
  2026-12-07. This design keeps them word for word.

---

# Build Plan

Tasks are ordered by dependency. `[P]` = independent of its siblings. Tests come first.
Every test module starts with `import _sandbox`. A test of the project root uses the nested
layout (an umbrella sidecar, a nested repository, the working directory in the nested one).
A test task holds two kinds of case: a case of new behaviour, which must fail on today's tree
first, and a pin of today's behaviour, which passes before and after. "Fails first" below means
the cases of new behaviour. The task's evidence names both counts.
The ids T001 to T016 keep their meaning from the first round. T017 to T021 are from the second
round, and T022 to T026 from the third. T024 (a change of
the hook) and T025 (the order of the recorder's rows) are gone.

## Start
- [x] T001 — The start gate: fetch origin and take main in. Compare main with 7afa431 for every file of this plan, re-read the design where one changed, and record each change as a `deviation`. Ask the lead for both versions — file(s): none — done when: a `gate-decision` records the start with the commit compared and the versions.

## Tests first
- [x] T002 [P] — Tests for the setting: the schema holds `commit_go` (enum `commit`, `task`, `build`; default `task`; `x-scope: any`), also in `TABLE_KEYS` and `SAMPLE_VALUES`; `journal.py config commit_go` prints `commit_go (default) = task`; a bad value exits 2 in `config`; the brief's settings line shows `commit_go` with its source (the two golden lines of `TestStatusSettingsLine` and its list of JSON keys gain it, and so does `test_no_journal_and_no_settings_file_prints_the_defaults`). The pins of the whole brief gain it too. In `test_journal_status.py`: `TestBriefPins` (`DEFAULT_LINE`, and `test_the_text_settings_line_does_not_change`, which pins the `STATUS_KEYS` tuple), `test_the_brief_ends_with_the_settings_line`, `test_no_streams_at_all`, and `SETTINGS_PIN` for `TestContractBriefPins`, `TestUnboundLeadBriefPins` and `TestBoundLeadBriefPin`. In `test_hooks.py`: `TestSessionStartWithALeadStream`. In each pin only ` · commit_go=task (default)` is new — file(s): `shipgate/tests/test_settings.py`, `shipgate/tests/test_journal_status.py`, `shipgate/tests/test_hooks.py` — done when: the new tests and the changed pins fail on today's tree.
- [x] T003 [P] — Tests for the stamp: with `build` and the phase implement, a commit go row from each user marker (`question`, `prompt`, `shell`) gets `scope: build`; no key with `commit` or `task`, with the phase design or review, on a publish go, on a non-user row, or on a lead stream; a caller's `scope` on a commit or publish gate row never survives, plain or forced; a bad setting value, a user settings file that is not JSON and an unreadable schema stamp nothing, print one stderr line and still write the go row; the batch path stamps the same; an append at no commit gate reads no settings for it — file(s): `shipgate/tests/test_journal_approval.py` — done when: the new tests fail on today's tree.
- [x] T004 [P] — Tests for when a go is in force: a build-scope go stays in force after a `task-done`; each end of FR-004 holds the next commit: a ready and a `not-ready` verdict through their implied `phase-entered`, `design-committed`, `design-queued`, `clarify-passed`, `capture-done`, a plain `phase-entered` of another phase, a `deviation` of kind ` Scope ` and one of kind `plan-change`, `flow-suspended`, and `flow-completed` and `flow-abandoned` each followed by a `phase-entered implement` that revives the stream; a `deviation` of another kind does not end it; a return to implement does not bring it back; a task-scope go ends at `task-done`; a publish go does not take a build scope; the briefed-pass hold does not change; on a live work stream `go_answer` equals `authorize` for each case. The rows go in raw, with `insert_legacy_row` or as `Event` values, because `append` drops a caller's `scope` — file(s): `shipgate/tests/test_journal_approval.py` — done when: the new tests fail on today's tree and every existing go test passes.
- [x] T022 [P] — Tests for the ends of FR-025 to FR-028, for a commit go, a build-scope go and a publish go, at each gate: after a `flow-suspended`, a `flow-completed`, a `flow-abandoned` and a second `flow-started`, a revived stream's first commit and first push are held (SC-014); an `mr-opened` ends no go, a second one neither; a witness at the commit gate ends a commit go, a build-scope go and a publish go, for the commit and the push; a witness at the publish gate ends a publish go and leaves a commit go; a `reply-witnessed` row whose actor is not the hook ends nothing; a new go after the end opens the gate again; `mr-opened` is refused, plain and forced, when the only go ended at a `flow-suspended`, the refusal names the go and that row, and it lands with a ready verdict; `status --json`, `position --json` and the digest show the same answer; a witness whose request is older than the go ends nothing: a commit request of session one, a publish go in session two, then a reply in session one, and the commit and the push still pass; one reply that gives a publish go and a commit witness leaves the go in force — file(s): `shipgate/tests/test_journal_approval.py`, `shipgate/tests/test_journal_gates.py` — done when: the new tests fail on today's tree and every existing go test passes.
- [x] T017 [P] — Tests for the in-force refusal: with `task`, a commit request after a commit go exits 4 and names the go's seq, time and question, its end, `commit_go: commit` and `--force`; no row, no marker file and no open request stay, and a later typed `yes` records nothing; `--force` gets the same refusal; after an `mr-opened` it gets the same refusal, and the gate passes the commit; the request lands after a `task-done`, a witness at the commit gate, a `flow-suspended`, a `flow-completed` and a `flow-abandoned` each followed by a `phase-entered` that revives the stream, and under a publish go; a commit go, then the lead mark, then a forced request: the request lands, and `authorize` holds with `lead-stream`; a publish request under a publish go lands; with `commit`, every such request lands; with `build`, a build-scope go refuses after a `task-done` and a task-scope go in implement does not; a go with a question that is no string, or that holds a line break, prints on one line; a refused line of a `--batch` stops it, the lines before it land and the error names the line; the setting from the project file, the user file and the nested layout, the project file first; a bad value counts as `task` with one stderr line — file(s): `shipgate/tests/test_journal_approval.py` — done when: the new tests fail on today's tree.
- [x] T018 — The exhaustive test and the three tests that ask twice. (1) Over every sequence of up to 4 rows from these row kinds: a commit go of each scope, a publish go, `task-done`, `phase-entered` review and implement, a `scope` deviation, a witness at each gate, `mr-opened`, `flow-suspended`, `flow-completed`, `flow-abandoned`, `flow-started`, a ready verdict. For each scope of a new go, `refusing_go` names a go only where `commit_authorization` authorizes (SC-009). With no build-scope go in the sequence, `user_go` at each gate and `publish_authorization` authorize only where the rule of 0.61.2 does, kept in the test as a reference (SC-012). When `user_go` opens the push, it opens the commit (FR-029). An `mr-opened` row changes no answer (FR-026). `publish_authorization` gives the same answer from the rows of `GO_ROW_TYPES` as from all rows. (2) `TestReplyPlan.test_the_exact_words_of_sc_002_each_give_one_go` gets a `task-done` row between its cases. (3) `TestStatsGoMarkers.test_every_marker_is_counted` gets a `task-done` row before its go request. (4) `TestReplyHook.test_the_typed_gate_words_record_a_go` gets a `task-done` row between its cases. No assertion of the three changes — file(s): `shipgate/tests/test_journal_approval.py`, `shipgate/tests/test_hooks.py` — done when: (1) fails on today's tree, and (2) to (4) pass on it.
- [x] T005 [P] — Tests for the command gate end to end, through the hook with a temporary `HOME` and `CLAUDE_CONFIG_DIR` and the nested layout: a build-scope go, then a `task-done`, then `git commit` passes; after a review verdict it is held, and the text names the end row; a build-scope go on another stream does not pass it; a lead stream's branch still holds with `lead-stream`; no sidecar, `command_gate: false` and no stream pass with no journal run; a command that is not gated reads no file; the forgery-net cases pass unchanged — file(s): `shipgate/tests/test_hooks.py` — done when: the new cases fail on today's tree and the existing ones pass.
- [x] T019 [P] — Tests for the refusal end to end: the recorder writes a go, the next request exits 4, and the hook passes `git commit` on the same stream; after a `task-done` the hook holds the commit, and the request it prints lands; a request from another session on the same stream gets the same refusal; no hook script starts a process it did not start before — file(s): `shipgate/tests/test_hooks.py` — done when: the new cases fail on today's tree.
- [x] T023 [P] — Tests through the unchanged hook, by `run_hook`, with two nested repositories on one branch below one settings file. (1) After a publish go and an `mr-opened`: `git commit -m x`, `git push`, `git commit -m x && git push` and `git merge origin/main && git push` pass in both repositories (SC-013). (2) A publish go, then a commit request that the user declined: the three lines are held in both. (3) After a `flow-suspended` the three are held, and the text names the go and the row. (4) The no-op path: no settings file, `"db": null`, `command_gate: false`, no branch, no stream, and a command with no gated word give no output — file(s): `shipgate/tests/test_hooks.py` — done when: (2) and (3) fail on today's tree, and (1) and (4) pass on it.
- [x] T006 [P] — Tests for the hold text: with `build` in implement, the no-go text says one go covers the build and asks for a question that names the plan's commit groups or the task ids of each commit; with `commit` and `task`, the text is today's; an ended build-scope go is named with its end row; a witness older than the newest go at its gate asks for no confirming question (witness, then build-scope go, then a review verdict, then `git commit`: the text names the end row, not `witness-waits`); the same with a witness at the publish gate; a go that ended at a `flow-suspended` or a `flow-started` is named with that row, and so is a publish go that ended at a commit witness, at the publish gate; no go, a later `task-done` and a witness that waits for its confirming question keep today's text; a witness of an earlier life of the stream asks for no confirming question; a pass reads no settings; an unreadable schema and a user settings file that is not JSON still give `hold` with exit 0 — file(s): `shipgate/tests/test_journal_approval.py` — done when: the new tests fail on today's tree.
- [x] T007 [P] — Prose pins. `TestCommitGoInForceText` pins the one path in the five texts (`implement/SKILL.md`, `record.md`, `epic-mode.md`, the README, the glossary) and no longer pins the `position --json` check: `test_implement_and_record_state_the_rule` and `test_the_other_texts_agree` change, `test_every_new_question_still_needs_a_request` and `test_the_prd_carries_the_text_rule` stay. New pins: the three values, when a go ends under `task` and `build`, "send the request on its own", the scope change (a `deviation` of kind `scope` or `plan-change`) in `implement/SKILL.md`, the sentence of FR-023 in the README and the changelog, when a go ends (FR-025 and FR-027), and that an open MR/PR ends none, in the five texts, and the two plain sentences of FR-031 in the README and the changelog; `review/SKILL.md` and `security-review.md` say "in force" — file(s): `shipgate/tests/test_prose.py` — done when: the changed and new pins fail on today's text.

## Journal
- [x] T008 — The setting, its closed values, the brief line, and the setting's row in the README's settings table, which a test compares with the schema. A test takes `x-since` only as a real version number, so the lead gives the version at T001 — file(s): `shipgate/settings.schema.json`, `shipgate/scripts/_journal/vocab.py`, `shipgate/scripts/_journal/settings.py`, `shipgate/README.md` — done when: T002 passes, with `test_journal_status.py` and `test_settings.py` in full.
- [x] T010 — When a go ends: `go_end`, `STREAM_ENDS`, `GO_ROW_TYPES`, `user_go` over them, `commit_go_scope`; the helper of the clause that names an ended go; `_validate_mr_opened` reads `GO_ROW_TYPES`, and its refusal adds that clause and keeps its head — file(s): `shipgate/scripts/_journal/approval.py`, `shipgate/scripts/_journal/gates.py` — done when: T004 and T022 pass, and every existing go test passes.
- [x] T009 — Reading the setting (`commit_go_setting`, which never raises), and the stamp — file(s): `shipgate/scripts/_journal/project.py`, `shipgate/scripts/_journal/append.py` — done when: T003 passes.
- [x] T020 — The in-force refusal: `refusing_go`, the check in `_validate_go_request` and its text — file(s): `shipgate/scripts/_journal/approval.py`, `shipgate/scripts/_journal/gates.py`, `shipgate/scripts/_journal/append.py` — done when: T017, T018 and T019 pass.
- [x] T011 — The hold text with T010's helper, and the witness bounds; `cli.py` passes the project directory to `authorize` — file(s): `shipgate/scripts/_journal/reply.py`, `shipgate/scripts/_journal/cli.py` — done when: T005, T006 and T023 pass.
- [x] T021 — Generate the HUD's contract fixture again, by the command in its header. Only `settings.commit_go` is new in the diff — file(s): `shipgate-hud/tests/fixtures.journal.ts` — done when: `test_hud_contract.py` passes and `claude plugin test` passes in `shipgate-hud/`.

## Flow text
- [x] T012 — The five texts and the other places of **The flow text**, the changelog entry included; T008 wrote the settings table's row. The entry names the changed default, `commit_go: commit` and the opt-in `build`. `implement/SKILL.md` stays within its limit of 18,000 characters (16,004 today), and `review/SKILL.md` within its budget with no character to spare; every glossary term and quoted phrase that a cut touches is searched first — file(s): `shipgate/skills/implement/SKILL.md`, `shipgate/skills/review/references/record.md`, `shipgate/skills/review/references/security-review.md`, `shipgate/skills/review/SKILL.md`, `shipgate/skills/flow/references/epic-mode.md`, `shipgate/skills/retro/SKILL.md`, `shipgate/docs/glossary.md`, `shipgate/README.md`, `shipgate/CHANGELOG.md` — done when: T007 passes.

- [x] T026 — shipgate-hud: `MISSING` says that the approval must be in force and names what ends it, with its three pinned literals in `publish.test.ts` changed first; the two README sentences; the note in HUD ADR 0010; the version and the changelog entry — file(s): `shipgate-hud/hooks/publish.ts`, `shipgate-hud/tests/publish.test.ts`, `shipgate-hud/README.md`, `shipgate-hud/docs/adr/0010-the-publish-dialog-records-the-approval.md`, `shipgate-hud/CHANGELOG.md`, `shipgate-hud/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` — done when: the changed pins fail first, then `claude plugin test` passes in `shipgate-hud/` and both versions match.

## Release
- [x] T013 — Amendment B of ADR 0023 from `proposed` to `accepted` (with the changes T001 recorded), and the frontmatter status with it; the version in both files and as the heading of the changelog entry — file(s): `shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md`, `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `shipgate/CHANGELOG.md` — done when: both versions match and the version tests pass.
- [x] T014 — Freeze: the proving runs below, a grep of the diff for private names, machine paths and session ids, and an empty diff under `shipgate/hooks/` — file(s): none — done when: each run passes with its counts cited, the grep finds 0 hits and the hooks have no diff.
- [x] T015 — The security review: the briefed pass on the working tree, with `go_end`, the refusal and the narrowing claim of SC-012 named in the brief, then the full built-in `/security-review` on the commit, as `review/references/security-review.md` says; each finding is a fix round — file(s): none — done when: a ready built-in verdict is on record (the briefed-pass hold of 0.61.0 checks it).
  - Done: built-in verdicts on 165ad9c and on d7d1c8c, 39 files each, no finding.
- [x] T016 — The release check in a scratch project, never against the user's real config. The cases are below — file(s): none — done when: each case and its result are written in Deviations & notes.
  - Done by the lead: 58 scripted checks and six live cases on 165ad9c, then a live check of T027. The counts are in PR 170; the result of each case is not in this file.
- [x] T027 — A fix from the live release check: each skill text that names the header of a go question names its first option, the gate word — file(s): `shipgate/skills/implement/SKILL.md`, `shipgate/skills/flow/references/epic-mode.md`, `shipgate/CHANGELOG.md`, `shipgate/tests/test_prose.py` — done when: a pin for each place fails first, then `test_prose.py` passes.

### The proving runs (T014)

Each one alone, in the foreground, in the main session, with a timeout of 600000 ms:

```bash
python3 -m unittest discover -s shipgate/tests -p 'test_[a-i]*.py'
python3 -m unittest discover -s shipgate/tests -p 'test_j*.py'
python3 -m unittest discover -s shipgate/tests -p 'test_[k-z]*.py'
python3 -m unittest discover -s astrolabe/tests
/usr/bin/python3 -m unittest discover -s shipgate/tests -p 'test_journal_approval.py'
/usr/bin/python3 -m unittest discover -s shipgate/tests -p 'test_settings.py'
/usr/bin/python3 -m unittest discover -s shipgate/tests -p 'test_hooks.py'
```

### The release check's cases (T016)

| # | Case | Expected |
|---|---|---|
| 1 | A project with no settings file, and one with `"db": null`: a prompt, a question, `git commit` | No hook prints or writes anything, and the commit runs |
| 2 | A session with no go: `git commit` | Held. The printed request lands, and the dialog opens |
| 3 | `task`: three commit groups inside one `task-done` window | 1 commit dialog; the second and third request exit 4; 3 commits land (SC-007) |
| 4 | `task`: a commit after the next `task-done` | Held, and asks again |
| 5 | `build`: a plan of four commit groups, each with its `task-done` | 1 commit dialog and 1 publish dialog; a commit after a `not-ready` verdict is held (SC-001) |
| 6 | `commit`: two commit groups inside one window | 2 commit dialogs, no refusal |
| 7 | After a refused request | The stream has the same rows, no open request and no marker file (SC-008) |
| 8 | Right after a refused request: `git commit` | The command gate passes it (FR-024) |
| 9 | A publish go, then a commit request | The request lands (FR-018) |
| 10 | A lead asks for a child's stream under a go in force | Exit 4; the text says to tell the other session |
| 11 | A change in two repositories on one branch, one publish go: commit, push and PR in the first, then in the second | 1 publish dialog; everything passes |
| 12 | After `mr-opened`, under a commit go in force: a commit go request | Exit 4; the commit passes |
| 13 | After `mr-opened`: `git merge` of main, then `git push` | Both pass |
| 14 | `flow-suspended`, then a revived stream: `git commit`, then `git push` | Each is held and asks; the text names the row that ended the go |
| 15 | A publish go in force, a new publish request, and the answer "not yet" | The next push is held; the confirming question gives the new go |
| 16 | shipgate-hud on a stream whose publish go ended at a `flow-suspended`: `git push` | With `enforce.command_gate: false`, to see the dialog alone: it opens, and its text says that the approval must be in force. With the command gate on, the call can be denied once after the click, as amendment C says; the second run passes |

Cases 3, 5, 6, 11, 15 and 16 need a live session with a user who answers. The lead runs them
with the user.

## After the release

After the merge, tag both releases: `claude plugin tag --push` in `shipgate/` and in
`shipgate-hud/`, once the PR's merge commit is on `main` (root `CLAUDE.md`).

SC-010 is a count, not a task. The lead reads `journal.py retro` for the first two full weeks
after the release reaches the production sessions. The base is 17 of 29 pairs (59%) with no
`task-done` between. The bar is at most 3 such pairs, or at most 10% above 30 pairs. A journal
that sets `commit_go: commit` is left out. The retro counts every pair with no `task-done`
between, also one that the rules allow: a build-scope go that a verdict ended, a wider go
(FR-019), a request after a witness or a `flow-suspended`. So check each
counted pair first, and leave the allowed ones out. Above the bar, the hook on a `Commit`
question is offered to the user.

## Traceability
- FR-001 → T002, T008
- FR-002 → T004, T010, T017
- FR-003, FR-004, FR-005 → T003, T004, T009, T010
- FR-006 → T004, T022, T010
- FR-007, FR-008 → T003, T005, T009
- FR-009 → T006, T011
- FR-010 → T004, T010
- FR-011 → T007, T012, T016
- FR-012 → T002, T008
- FR-013 → T004, T017 (no mode branch in either rule)
- FR-014, FR-015 → T005, T023
- FR-016 → T017, T020, T012
- FR-017, FR-018, FR-019, FR-020 → T017, T020
- FR-021 → T017 (a publish request under a publish go lands)
- FR-022, FR-023 → T007, T012, T013
- FR-024 → T018, T019
- FR-025 → T022, T010
- FR-026 → T022, T023, T010
- FR-027 → T022, T010
- FR-028 → T018, T022, T010
- FR-029 → T018, T023
- FR-030 → T006, T011
- FR-031 → T007, T012, T026
- SC-001 → T016
- SC-002 → T004, T014, T018
- SC-003 → T004, T005
- SC-004 → T005, T014
- SC-005 → T004
- SC-006 → T015, the publish's separate merge question
- SC-007 → T016
- SC-008 → T017, T016
- SC-009 → T018
- SC-010 → no task: a count after the release (**After the release**)
- SC-011 → T017
- SC-012 → T018
- SC-013 → T023, T016
- SC-014 → T022, T016
- SC-015 → T014 (no diff under `shipgate/hooks/`), T023

No eval: the rules are deterministic in the journal, and unit tests pin them. The model
behaviour that changes is the question text and the commit after a refusal, and T016 shows both.
0 USD.

## Deviations & notes (filled during implementation)

- 2026-12-06 — Design session only (a teammate session): measured, sent six forks to the lead,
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

- 2026-12-24 — The second design round (design only: no build, no commit). The gate review
  decided the build of both parts. The user answered F1 and F2, and the lead ruled F3 to F8.
  Changes to the design of 2026-12-06:
  - Added: the value `commit`, the in-force refusal, FR-016 to FR-024 and SC-007 to SC-011.
  - #58 shipped alone in 0.61.0. It added a hold on the publish and changed no go. So the
    sentences "runs together with #58" are gone, and FR-006 names the hold.
  - A lead stream takes no go, and the command gate holds there first (0.58.0, 0.60.0).
    FR-010 and FR-014 say so.
  - `append_event` gets no new parameter: it already has the project directory. It reads the
    setting only for a row at the commit gate.
  - `scripts/lean_config.py` left T012: it holds no text for a new setting.
  - `config` prints `key (source) = value` since 0.61.1, so T002 expects that form.
  - SC-002 has a dated correction: 3 tests ask twice with no `task-done` between.
  - Line numbers follow a6c9795.
- 2026-12-24 — One reviewer (design alignment, claims against the code) read the second round
  on the working tree: 1 HIGH, 5 MEDIUM, 6 LOW, no BLOCKER. All 12 findings are fixed in these
  files (**Review round 2**).
- 2026-12-24 — The third design round (design only: no build, no commit). The user folded "a
  publish go outlives its merged PR" into this build and answered G1 and G4. The lead ruled G2,
  G3 and G5. Changes to the design of round 2:
  - Added: FR-025 to FR-031, SC-012 to SC-015, ADR 0023 B12 to B16, T022, T023 and T026.
  - The gate and the refusal read one function. The second list of round 2 is gone, and FR-018
    and B8 with it.
  - `_validate_mr_opened` reads more row types. Without that, it would accept an ended go.
  - A witness ends a go only when its go request is newer than the go.
- 2026-12-24 — The user changed G1 from "the push only" to "everything, as today", after the
  lead's count of streams that span two repositories. `mr-opened` ends no go, for the gate and for
  the refusal. The planned change of `pre_tool_use.py` (T024) is gone. In its place a witness at
  the commit gate ends an older publish go as a whole.
- 2026-12-24 — A third fresh reviewer read the whole design after that change: 0 BLOCKER, 0 HIGH,
  4 MEDIUM, 3 LOW. All 7 findings are fixed in these files. The two that change a rule: a witness
  counts only when its go request is newer than the go, and `authorize` reads the setting through
  a helper that never raises.
- 2026-12-24 — A second fresh reviewer read the whole design after round 3, the fixes of review
  round 2 included: 0 BLOCKER, 0 HIGH, 5 MEDIUM, 9 LOW. All 14 findings are fixed in these files
  (**Review round 3**). shipgate-hud now gets a release. The same reviewer read the fixes: 11
  held in full, and 7 LOW points were left or new. They are fixed too (R1 to R7).

- 2026-12-24 — The build starts (T001). `origin/main` is 7afa431, the commit of the design, so no
  file of the plan moved. The lead gave the versions: shipgate 0.63.0 and shipgate-hud 0.15.2. The
  design was read again against the code: no conflict. One reading is fixed: the build sentence of
  FR-009 is part of the no-go text only. The witness text does not change (**The hold text**).

- 2026-12-24 — A deviation from **The flow text** (`design-change`, accepted by the lead). The one
  path has an exception: while the user's publish go is in force, a commit needs no go request,
  because the publish go covers it (ADR 0023 §1). The old check of `position --json` counted a
  publish go too. Without the exception, a flow with one publish go for the commit, the push and
  the PR would open a second dialog. No gate and no journal rule changes: FR-018 stays, and a
  request under a publish go still lands. The exception holds with `task` and `build` only: with
  `commit` the flow asks before each commit, also under a publish go (FR-016). Follow-up, with the
  bar: a computed refusal under a
  publish go, when the count after the release shows commit requests under one.
- 2026-12-24 — The lead approved the cut in `review/SKILL.md` (two sentences) and the cut of the
  `position --json` check in `implement/SKILL.md` and `record.md`.

- 2026-12-24 — T005 pins what today's hook does (`plan-change`, accepted by the lead). The task
  text was wrong in two places. A branch with no stream needs one `authorize` run, so the test pins
  exactly one. No settings file, `"db": null` and `command_gate: false` pin none. A command that is
  not gated loads the hook's own modules in a journaled project, so the test pins no project file,
  no settings file and no process. With no settings file it pins no file at all.
- 2026-12-24 — T002 to T013, T017 to T023 and T026 are built. The code is in
  `_journal/approval.py` (`go_end`, `refusing_go`, `ended_go_clause`), `_journal/gates.py`
  (`_validate_go_request`), `_journal/append.py` (`_stamp_go_scope`), `_journal/reply.py`
  (`authorize`, `_waiting_witness`) and `_journal/project.py` (`commit_go_setting`). Notes from
  the build:
  - T018 covers 88,740 sequences from 17 row kinds, not 15: each witness comes once with a newer
    request and once with an older one.
  - `authorize` reads the setting only for a commit hold with no waiting witness, in implement.
  - A warning line on a closed stderr made the exit code 120, and the hook then passes the command.
    `_print_warning` guards against it, and against a stderr that is None.
  - The `mr-opened` sentence "The go must be in force" prints only with the clause of an ended go.
  - With `build`, a go typed on a suspended stream before it resumes gets `scope: build`: the
    stream's phase is still implement, and the go is newer than the row that ended the old one.
  - A settings file with no read permission counts as `task`, with the warning line.

- 2026-12-24 — Fix round 1 of the build (**Review round 4**). The lead ruled six points that touch
  the design's texts:
  - The text of a waiting witness says "holds no go in force".
  - A witness counts for the hold text only when it is not older than the row that ended the newest
    go for that gate. The gate holds in both cases, and a test pins that.
  - The refusal's sentence on the end names every end.
  - The flow sees a publish go in force in `go.publish.kind` of `journal.py position --json`.
  - Under `build` the scope is fixed at the answer: a Known limit.
  - An import renumbers the rows, and one branch name can match two live streams: Known limits.
  The round also changed files outside the plan: `_config.py` (a public name for the reader of one
  settings file), `setup/SKILL.md` and `review/references/publish.md` ("in force").

- 2026-12-24 — T014. The shipgate suite: 3,629 tests, 2 skipped, in seven parts that take each test
  file once, at most three at the same time. On `/usr/bin/python3` (3.9): `test_h*`,
  `test_journal_approval.py`, `test_journal_assumptions.py`, `test_journal_gates.py`,
  `test_journal_status.py` and `test_[ps]*`, 1,685 tests, 1 skipped. astrolabe: 27, 1 skipped.
  shipgate-hud: 1,422, both `claude plugin validate` runs and the type check. The grep of the diff for
  private names and paths has 0 hits, and `shipgate/hooks/` has no diff.

- 2026-12-25 — T027 (`plan-change`, the user's decision). The live release check passed and found an
  old defect: a session that loaded only `implement` labelled the first option of the commit question
  `Go`. The recorder takes the gate word only, so the click became a witness and one more dialog
  opened. `implement/SKILL.md` named the header and not the first option. It now says both, and
  `epic-mode.md` says it for the confirming question. The other skill texts name no header: they
  point to `record.md`, which states the form. Text only.

## Follow-ups

Each one waits for its bar: it is built only when it gives a wrong result or blocks a real flow.

- A computed refusal of a commit go request under a publish go, when the count after the release
  shows such requests.
- `journal.py import` maps the request numbers of witnesses and gos to the new seqs, when an import
  gives a wrong hold or pass on record. The case of two live streams that one branch name matches
  waits with it.
- The markdown parser of `_config.py` takes seconds on a heading with hundreds of inner spaces. The
  command gate no longer reads it. `status` and `config` still do.
- `fold_stream` is quadratic in the count of distinct task ids: 20,000 ids take 1.5 seconds.
- A settings file or a journal row that no shipgate wrote can still make `authorize` fail or run
  long, as in 0.62.0, and the command then passes: a project settings file that is nested too deep
  or holds a number of a million digits (Python 3.9), a `source` that is a list, a payload nested
  too deep. Whoever writes them can also turn the command gate off.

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

### Review round 2

No finding was rejected. Each finding below is fixed in the docs.

- F1 HIGH `shipgate/docs/prd/commit-go-scope.worklog.md:408` — T002 and T008 now name the pins of the settings line in `test_journal_status.py` and `test_hooks.py`.
- F2 MEDIUM `shipgate/docs/prd/commit-go-scope.worklog.md:229` — On a lead stream the in-force refusal is skipped, so a forced request never reads "commit now" where the gate holds.
- F3 MEDIUM `shipgate/docs/prd/commit-go-scope.md:184` — A `flow-completed` and a `flow-abandoned` close a go for the refusal, so a revived stream asks again.
- F4 MEDIUM `shipgate/docs/prd/commit-go-scope.worklog.md:420` — T004 inserts its rows raw, so T010 does not wait for the stamp of T009.
- F5 MEDIUM `shipgate/docs/prd/commit-go-scope.worklog.md:427` — The changelog entry moved from T013 to T012, whose pins need it.
- F6 MEDIUM `shipgate/docs/prd/commit-go-scope.worklog.md:161` — The witness bound has one form: newer than every go that satisfies the gate asked about.
- F7 LOW `shipgate/docs/prd/commit-go-scope.worklog.md:128` — The stamp and the refusal read one phase, the fold's, which is null on a lead stream.
- F8 LOW `shipgate/docs/prd/commit-go-scope.md:240` — The pairs that the rules allow are left out of the bar by a hand check.
- F9 LOW `shipgate/docs/prd/commit-go-scope.worklog.md:114` — A project settings file that is not JSON still stops the append, and the text says so.
- F10 LOW `shipgate/docs/prd/commit-go-scope.md:279` — Three code references follow today's lines.
- F11 LOW `shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md:584` — A typed `commit` with no question under `build` is a listed limit.
- F12 LOW `shipgate/docs/prd/commit-go-scope.worklog.md:430` — The tag moved to **After the release**, and "both values" is "every value".

### Review round 3

No finding was rejected. Each finding below was fixed in the docs. The user then changed G1, and
the parts of the design that F1, F2, F8, F9, F11 and R3 name are gone.

- F1 MEDIUM `shipgate/docs/prd/commit-go-scope.md:212` — A stream that spans two repositories asks again after the first PR opens; FR-026, B13 and the known limits say so.
- F2 MEDIUM `shipgate/docs/prd/commit-go-scope.worklog.md:347` — A line with `cd` can hold for a commit in the first directory; it is a listed limit, and T023 pins it.
- F3 MEDIUM `shipgate/docs/prd/commit-go-scope.worklog.md:393` — `review/SKILL.md` and `security-review.md` join T012, the first with no character to spare.
- F4 MEDIUM `shipgate/docs/prd/commit-go-scope.md:220` — The refusal of `mr-opened` names an ended go and the row that ended it.
- F5 MEDIUM `shipgate/docs/prd/commit-go-scope.worklog.md:425` — The dialog text `MISSING` and two README sentences of shipgate-hud change, with a patch release.
- F6 LOW `shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md:500` — B4 says that the value of `publish` can change, not its shape.
- F7 LOW `shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md:756` — B6 names that it amends A5, and B16 that it amends C5.
- F8 LOW `shipgate/docs/prd/commit-go-scope.worklog.md:486` — The claim on a push after `mr-opened` is limited to `git commit`.
- F9 LOW `shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md:636` — The digest claim is limited to the first push.
- F10 LOW `shipgate/docs/prd/commit-go-scope.worklog.md:538` — The Build Plan separates cases that must fail first from pins that pass today.
- F11 LOW `shipgate/docs/prd/commit-go-scope.worklog.md:340` — The hook's fallback text uses the gate of the answer.
- F12 LOW `shipgate/docs/prd/commit-go-scope.worklog.md:383` — An ask for several streams appends one by one and leaves a refused stream out.
- F13 LOW `shipgate/docs/prd/commit-go-scope.md:227` — A later `task-done` keeps today's hold text.
- F14 LOW `shipgate/docs/prd/commit-go-scope.worklog.md:537` — T002 names `SAMPLE_VALUES`, and T008 needs the real version for `x-since`.

The re-read of these fixes, all LOW, each fixed:

- R1 `shipgate/docs/prd/commit-go-scope.worklog.md:427` — Both sentences of `review/SKILL.md` are named.
- R2 `shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md:511` — B6 has the exception for a later `task-done`.
- R3 `shipgate/docs/prd/commit-go-scope.worklog.md:566` — The two-repository case moved from T022 to T023, as a case that fails first.
- R4 `shipgate/docs/prd/commit-go-scope.worklog.md:385` — The helper of the clause lives in `approval.py`.
- R5 `shipgate/docs/prd/commit-go-scope.worklog.md:385` — The refusal of `mr-opened` keeps its pinned head.
- R6 `shipgate/docs/prd/commit-go-scope.worklog.md:435` — Three literals and HUD ADR 0010 are in T026.
- R7 `shipgate/docs/prd/commit-go-scope.worklog.md:630` — Case 17 names the command gate's own hold.

### Review round 4

The first round on the build, 2026-12-24: four reviewers on the working tree (correctness;
conventions and design; shape and simplicity; the briefed security pass over all 36 files). The
journal's verdict row counts it as round 1. The verdict was not ready: 0 BLOCKER, 1 HIGH, 10 MEDIUM,
30 LOW before the filter. The go rule held: 621,457 sequences beside 0.62.0, and none passes more.
Fixed:

- F1 HIGH `_journal/project.py:332` — The read of `commit_go` parsed every `shipgate.md`, so a crafted heading made `authorize` time out and the commit pass; it reads two JSON files with a bound.
- F2 MEDIUM `_journal/approval.py:5` — The module imported `bisect` at top level, against the import rule; the import is gone and a test pins it.
- F3 MEDIUM `skills/implement/SKILL.md:222` — No text said how the flow sees a publish go in force; both texts name the key in `position --json`.
- F4 MEDIUM `docs/prd/commit-go-scope.worklog.md:37` — The State section said that no code is built; it is rewritten.
- F5 MEDIUM `_journal/approval.py:93` — A go had no type, so `go_end` took any row; `Go` and `GoKind` hold it.
- F6 MEDIUM `_journal/reply.py:426` — One text function took three parameters that exclude each other; it is two functions.
- F7 MEDIUM `_journal/reply.py:481` — A caller could leave the setting out and get `task`; the parameter is required.
- F8 MEDIUM `_journal/vocab.py:485` — The type of `scope` promised `build` at every gate; it now says what a row can hold.
- F9 MEDIUM `_journal/approval.py:140` — The scope was spelled four times and the gate was an open string; `GoScope` and `GoGate` close both.
- F10 MEDIUM `_journal/append.py:326` — The stamp built a row that is in no journal to call a predicate; the predicate takes the payload and the actor.
- F11 LOW `_journal/approval.py:70` — The search for a go in force was quadratic, so thousands of gos on one stream opened every stream; it is a binary search.
- F12 LOW `_journal/approval.py:125` — A row with a BLOB actor before the last `task-done` made `authorize` fail and the command pass; the go rule reads such an actor as no role.
- F13 LOW `_journal/project.py:345` — The warning line could hold characters that the hook cannot decode; it is ASCII.
- F14 LOW `_journal/gates.py:620` — The question and the phase of a row printed control characters; the texts clean the first and name only known phases.
- F15 LOW `_journal/reply.py:437` — The text of a waiting witness could be false after a "no" ended a go; it says "in force".
- F16 LOW `_journal/reply.py:389` — An old publish witness hid the row that ended a build-scope go; the witness bound has the row in it.
- F17 LOW `_journal/gates.py:611` — The refusal left out two ends; it names every end.
- F18 LOW `_journal/reply.py:419` — The build sentence left out the scope change; it names it.
- F19 LOW `_journal/append.py:222` — No test pinned a forced request under `commit`; one does.
- F20 LOW `_journal/approval.py:22` — `STREAM_ENDS` repeated the terminal types; it takes them from their owner.
- F21 LOW `tests/test_settings.py:133` — The schema's values were compared with a third list; the test reads `CommitGo`.
- F22 LOW `docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md:93` — Decisions 1 and 3 and A5 did not point to amendment B; they do.
- F23 LOW `skills/setup/SKILL.md:174` — Three texts said "recorded" where "in force" is meant (also `review/references/publish.md:12` and `docs/glossary.md:61`); fixed.
- F24 LOW `docs/prd/commit-go-scope.md:88` — A goal and FR-018 left out the exception of FR-019; both name it.
- F25 LOW `docs/prd/commit-go-scope.md:176` — FR-015 said that an ungated command reads no file; it has a dated correction.
- F26 LOW `docs/prd/commit-go-scope.worklog.md:188` — Version placeholders and a teammate label stood in this file; both are gone.
- F27 LOW `shipgate/CHANGELOG.md:32` — The changelog and the glossary left out the request that lands under `build`; both say it.
- F28 LOW `skills/retro/SKILL.md:98` — The row on 3 or more commit gos also fired on a journal that sets `commit`; it leaves that journal out.
- F29 LOW `shipgate/README.md:69` — No text said that a project file wins over a user's stricter value; the README says it.
- F30 LOW `tests/test_journal_gates.py:900` — One payload was written three times; one helper writes it.

#### Known limits

- `_journal/approval.py:125` (MEDIUM 92): after an import, a witness keeps the old number of its request. The lead ruled a Known limit and a follow-up.
- `_journal/append.py:312` (LOW 60): under `build` the scope is fixed at the answer, not at the question. The lead ruled a Known limit.
- `_journal/gates.py:654` (LOW 80): one branch name can match two live streams. The lead ruled a Known limit.

#### Rejected findings

- `_journal/append.py:191` (LOW 90): a batch prints the warning once per commit row. A real batch holds one such row, and a memory per process adds state for it.
- `_journal/append.py:193` (LOW 70): `task` stands for "not read" at the publish gate. No branch reads the value there, and an optional value would let a commit request skip the refusal.
- `shipgate-hud/hooks/publish.ts:1157` (LOW 65): the dialog names the ends of 0.63.0 for an older shipgate too. It is only too strict there, no hold changes, and the HUD README names the version.
- `tests/test_journal_approval.py:2701` (LOW 75): the test of `GO_ROW_TYPES` repeats a law. It names the missing type, and it caught a mutant that the other module missed.
- `review/references/record.md:141` (LOW 60): the sentence "a pass of the command gate alone is no go" is gone. The lead approved that cut, and "commit only on the user's go" still binds.

### Review round 5

The re-review of fix round 1, 2026-12-24: one fresh reviewer with all lenses and the briefed security
pass, 41 files. F1 to F30 are fixed. 0 BLOCKER, 0 HIGH, 0 MEDIUM, 8 LOW. The go rule was compared with a
plain walk over 406,200 sequences: 0 differences. The settings read held a commit in all 74 file
forms of the user's file. Fixed:

- N1 LOW `tests/test_hooks.py:7038` — The docstring said that no settings file turns a hold into a pass; it names the project file, which 0.62.0 cannot read either, and a follow-up lists the forms.
- N2 LOW `_journal/store.py:225` — `retro` refused an imported journal that 0.62.0 read; the shared readers are 0.62.0's again.
- N3 LOW `_journal/store.py:163` — A payload that Python cannot parse read as empty in every command, so `export` lost it with no message; the shared readers are 0.62.0's again.
- N4 LOW `_journal/gates.py:633` — The refusal printed control characters from the time of a row; the time goes through the same filter as the question.
- N5 LOW `docs/prd/commit-go-scope.worklog.md:787` — Three design passages did not match the code; they are corrected.
- N6 LOW `shipgate/CHANGELOG.md:53` — The status brief can show another value than the gate uses for a file above 1 MB; the changelog says it.
- N7 LOW `tests/test_journal_approval.py:3413` — The test of the long number pinned nothing on Python 3.9; it pins the parsed type.
- N8 LOW `skills/flow/references/epic-mode.md:37` — The exception under a publish go named no check; it points to **The user's go**.

The orchestrator typed these fixes and read their diff alone: N2 and N3 take code away, and the rest
are one line each or text.

### Review round 6

The re-review of T027, 2026-12-25: the orchestrator alone, because the round changes three sentences of
text and one pin. Both sentences are in place, and the pin failed for each before the edit. No rule, no
end of a go and no exception changed: the word diff of the two skill texts holds only the new clauses.
No finding. One defect is fixed:

- F1 LOW `skills/implement/SKILL.md:228` — The text named the header of the commit question and not its first option, so a session could label it `Go`; it names the gate word.
