---
type: adr
title: "0053. A lead stream is marked when it opens, and the mark lifts no gate"
created: 2026-12-09
updated: 2026-12-12
tags:
  - adr
  - shipgate
  - journal
  - hooks
status: accepted (amendment A accepted 2026-12-12, #149)
date: 2026-12-09
issue: "#138 (https://github.com/worm2fed/pandora/issues/138), amended by #149"
related:
  - ../prd/lead-stream.md
  - ../prd/lead-v2.md
  - ./0023-the-users-go-is-recorded-where-the-user-answers.md
  - ./0020-the-stop-gate-binds-a-worklog-the-way-position-does.md
  - ./0021-the-handoff-brief-is-computed-not-written.md
  - ./0047-a-deviation-names-its-kind.md
---

# 0053. A lead stream is marked when it opens, and the mark lifts no gate

> `flow-started` takes `kind: lead`. An existing stream converts with one `deviation` of
> `kind: lead-stream`. A lead's children are the streams its `brief-sent` rows name, with
> `report_to` as the fallback. The mark changes what the journal prints, never what a gate
> enforces.

Decided by the user on 2026-12-08 (stream `feat/138-lead-in-journal`, seq 6650), from the
options in the analysis of #138.

## Context

A lead session runs other sessions. The journal knows a lead only as a string: a stream's
`report_to` names it. The lead's own stream is an ordinary work stream. In this repo it has
stood in `explore` since 2026-11-15, across 217 rows, and every command prints a build's
position for it.

`report_to` cannot find a lead's stream. It names a terminal and a command, never a stream,
and it comes in 3 forms over 32 streams. A derivation from sessions ("a stream whose
sessions wrote `go-requested` on other streams") changes after the fact. It would also turn
a child that asks its own go into a lead.

The journal is local, and every session of the project can write it. A planted or mistaken
row is mostly a model's error. Still, the Stop gate, the command gate and the approval path
read the journal. So a new kind of stream must not open a way around them.

## Decision

1. **The mark.** `flow-started` takes an optional `kind`, whose one value is `lead`. A
   stream with no `kind` is a work stream, as before. A stream that already exists becomes a
   lead stream with one `deviation` of `kind: lead-stream` (its `note` says why). The mark is
   one-way: no row takes it back. The fold reads it from either row.
2. **The refusals.** Build evidence is a `clarify-passed`, `design-committed`,
   `design-queued`, `task-done`, `verify-run`, `review-verdict`, `review-disposition`,
   `mr-opened`, `capture-done`, `bug-reproduced` or `debug-root-cause` row. `append`
   refuses the mark, in either form, on a stream that holds build evidence. On a lead stream
   it refuses build evidence, `phase-entered` and `go-requested`. A lead stream has no phase,
   no task and no go of its own. A `phase-entered` row before the mark does not block it: a
   stream that only entered workspace, route-and-map or explore built nothing. `--force`
   acts here as on every gate.
3. **The mark lifts no gate.** The Stop gate, the command gate, the reply hook, the approval
   path and `authorize` read no mark. They act on a lead stream as on any stream.
4. **The one change in evidence.** On a lead stream, a `gate-decision`'s refs claim no
   artifact. A lead's decisions name its children's PRDs, worklogs and ADRs. Today one ref
   (seq 4785, a child's worklog) makes the lead stream own that worklog, with its 50 ticked
   boxes. The refs of every other event type keep their claim on every stream. A lead stream
   refuses those types (point 2), so it claims no artifact at all. A forced mark on a build
   stream drops only that stream's gate-decision claims. Its `design-committed`, `task-done`
   and `verify-run` refs still bind its worklog, so Stop-gate rule A still holds there.
5. **The children.** The children of a lead stream are the streams its `brief-sent` rows
   name (ADR 0054). The fallback adds each work stream with a `report_to` that opened at or
   after the lead stream's first row, when two things hold:
   - no other lead stream's `brief-sent` names that stream;
   - this lead stream is the only live lead stream in the journal.

   With two live leads, `report_to` cannot tell their children apart, so only `brief-sent`
   counts.

## Alternatives considered

- **A name form, such as `lead/<slug>`.** It needs no new key. But a branch named `lead/x`
  would become a lead stream. A stream cannot be renamed, because rows are keyed by stream
  name, so the existing lead stream would split into two records.
- **Derived from other streams.** It needs no row. But `report_to` names no stream. A
  derivation from sessions changes after the fact, and it fails for a lead that has not yet
  asked a go.
- **A mark that also turns the Stop gate off on a lead stream.** It would remove the latent
  false positive in one line. But a planted mark would then turn the gate off for a build
  stream. Point 4 removes the false positive from the evidence instead, and only for
  gate-decision refs.
- **A key `lead` on each child's `flow-started`.** The link would sit on the child. But every
  brief must carry it, and a child that forgets breaks the link. The lead is the one that
  needs the link, so the lead writes it (ADR 0054). The `report_to` fallback covers a child
  the lead never named.

## Consequences

- A lead stream is a fact of the record. `status`, `position`, `handoff`, `digest` and
  `streams` can print it as a lead (ADR 0055).
- The existing lead stream keeps its 217 rows. One deviation converts it.
- The refusals keep a lead stream honest. A lead that starts a build of its own opens a work
  stream for it.
- `fold_stream` gains a `kind` key, and so do `status --json` and `position --json`. The
  HUD's contract fixture is regenerated. No HUD code changes.
- Work for v2: the reply hook still records a gate word with no open go request on the
  session's stream, a lead stream included (seq 5445 in this repo). The HUD publish gate
  reads that row for a push from a branch with no stream.

## Amendment A (2026-12-12, #149): the command gate and the recorder read the mark, only to hold or to record nothing

Status: accepted. The user chose A1 and A2 on 2026-12-12, and the lead relayed the answers
(stream `feat/149-lead-v2`, seq 7348 and 7349). The lead ruled the rest, open to the user's
veto (seq 7308 to 7312). The PRD is `../prd/lead-v2.md`.

### Context

Point 3 let no gate read the mark. The journal of this repo shows what that costs
(2026-12-12, read-only):

- **A go on a lead stream never ends.** A go lasts until the stream's next `task-done` (ADR
  0023 §1), and a lead stream refuses `task-done` (point 2). The live lead stream holds one
  publish go, seq 5445. So on a checkout whose branch names it, the command gate passes every
  model commit, push and PR creation for good.
- **The hold names a step that fails.** With no go there, the hold prints a `go-requested`
  command, and the journal refuses it (exit 4).
- **A gate word lands on the lead stream.** With no open request of its own, a gate word
  records a go on the stream the session drives (ADR 0023 §9). For a lead session that is the
  lead stream. Seq 5445 is that row: 1 of 66 recorder go rows. The other 65 answered an open
  request, and all 70 go requests came from a lead session, on a child.
- **`--force` skips the refusal of point 2.** A forced `go-requested` on a lead stream is a
  request that the recorder answers with a go on the lead stream.

Both readers that need the mark already hold it. The command gate's `authorize` and the
recorder's reply plan are `journal.py` subcommands that fold every stream, and the fold's
`kind` is the mark.

### Decision

A1. **The command gate holds on a lead stream's branch.** When the branch names a live lead
    stream, `authorize` answers `hold` with the reason `lead-stream` and no
    `request_command`, before it reads a go. A go row on a lead stream opens no command,
    whatever its marker. The hold says that a lead stream takes no go request and no recorded
    go. It names the steps that work: run the command in the checkout of the work stream it
    belongs to, where that stream's go request works; ask the user before the checkout
    moves; the user's own `!` command. A finished lead stream passes as `not-live`, as any
    finished stream does (ADR 0023 §15).

A2. **The recorder records no go on a lead stream.** Two rules of the reply plan:
    - A go request on a lead stream, forced or from before the mark, is no open request for
      the plan. A reply neither answers nor witnesses it.
    - When the session has no open request and drives a lead stream, a gate word plans no
      row. The context line says that the lead stream takes no go. It names the lead's child
      streams that hold an open request at that gate, from any session: at most 5, each with
      its request seq and a printed `go-requested` command for this session, then "and N
      more". For `Publish` it names the digest step. With no such child, it prints the lead's
      handoff command, which lists the children.

    - A gate word records a go on the driven stream (§9) only when the session holds no
      open request on any live stream, a lead stream included, as in 0.59.0. When every
      open request of the session sits on a lead stream, a reply plans no row: a gate word
      prints the line above for the lead stream of the newest such request, and any other
      reply prints nothing. Without this rule, a mark planted on the stream of the
      session's only request would move the go to the driven stream, which holds no
      request (found in the build; the lead ruled it, 2026-12-12).

    A reply that matches an open request of the session's own on a work stream records the
    go there, as before (ADR 0023 §4). A gate word in a session that drives a work stream
    and holds no open request records on that stream, as before (§9). The rows a reply
    plans are always a subset of the rows 0.59.0 plans for it.

A3. **What may read the mark** (replaces point 3). The Stop gate and the approval path read
    no mark: `user_go`, `publish_authorization`, `go_answer`, the fold's `go` and `publish`,
    `mr-opened` and `status --json`. Two readers read it, `authorize` and the reply plan, and
    only to hold a command or to plan fewer rows. **The mark lifts no gate:** it never makes a
    command pass that holds without it, and it never adds a go row. A planted mark, forced or
    not, can hold the model's commands on one branch and drop one session's gate word. It
    opens nothing.

A4. **The readers add no cost.** Both read `kind` from the fold they already hold, and the
    child list from `lead_children` (point 5), over the same rows. The hook scripts do not
    read the mark, and they gain no read, import or process. A journal that fails still
    passes the command (ADR 0023 §15) and writes no reply row.

### Alternatives considered

- **Text only: keep the go rule, and name the typed gate word.** The hold would name a step
  that works. But the gate word would keep landing on the lead stream, against A2, and the go
  of seq 5445 would stay open for good.
- **End a go on a lead stream in the fold.** `go`, `publish` and `status --json` would agree
  with the command gate. But a 0.58.0 test pins a lead stream's fold, and shipgate-hud reads
  `publish` of a session's bound stream for a push from a branch with no stream. The HUD
  would then hold such a push with a text that names a review verdict, which a lead stream
  refuses.
- **A gate word goes on the one child with an open request.** It saves the user one click.
  But it is a new go path, on a stream whose request another session wrote, in the hook
  path, with 0 uses on record. A planted mark plus a `brief-sent` would steer it. One
  `go-requested` row of the session reaches the same streams, so the reach does not grow, but
  the path does.
- **A new ADR.** The property "the mark lifts no gate" would then have two homes.

### Consequences

- On a lead stream's branch a model commits, pushes and opens a PR through no go. The user
  runs such a command with `!`, or the work moves to its own stream's checkout.
- A lead records the go request on the child itself and asks, as all 70 requests on record
  did. A bare gate word with no request costs one more question.
- `authorize --json` gains the reason `lead-stream`. No other contract changes: no event
  type, no payload key, no fold key. shipgate-hud does not change.
- A planted mark on a work stream holds that stream's commands and drops its session's
  requests from the reply plan. The model then needs the user's `!` there. A mark on a
  stream with build evidence needs `--force` (point 2), and the row stays in the journal.
- The note "Work for v2" under Consequences is resolved by A2.
- Follow-ups, not built: shipgate-hud's hold names no digest before its dialog; shipgate-hud's
  fallback for a push from a branch with no stream reads a lead stream's `publish`.
