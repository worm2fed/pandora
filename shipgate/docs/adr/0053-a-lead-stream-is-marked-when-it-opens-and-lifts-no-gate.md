---
type: adr
title: "0053. A lead stream is marked when it opens, and the mark lifts no gate"
created: 2026-12-09
updated: 2026-12-09
tags:
  - adr
  - shipgate
  - journal
status: accepted
date: 2026-12-09
issue: "#138 (https://github.com/worm2fed/pandora/issues/138)"
related:
  - ../prd/lead-stream.md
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
