---
type: adr
title: "0005. The publish gate checks the published branch's stream"
created: 2026-10-20
updated: 2026-12-13
tags:
  - adr
  - shipgate-hud
status: accepted (amendment A accepted 2026-12-13, shipgate-hud 0.14.2, #158)
date: 2026-10-20
issue: "none / ad-hoc; amended by #158 (https://github.com/worm2fed/pandora/issues/158)"
related:
  - "0004-a-session-binds-to-a-stream-only-on-evidence.md"
  - "../prd/session-stream-attribution.worklog.md"
  - "0010-the-publish-dialog-records-the-approval.md"
  - "../prd/hud-publish-fallback.md"
  - "../../../shipgate/docs/adr/0053-a-lead-stream-is-marked-when-it-opens-and-lifts-no-gate.md"
---

# 0005. The publish gate checks the published branch's stream

> The gate resolves which branch a publish command publishes and holds it against that
> branch's stream. It falls back to the session's bound stream only when it cannot resolve
> the target.
>
> **Amended 2026-12-13 (shipgate-hud 0.14.2, #158):** a lead stream's publish authorization
> opens nothing. A publish whose target is a lead stream, or that falls back to a bound lead
> stream, holds with a lead hold, and the dialog offers no approval on it.

## Context

The gate read the band's position, so `git -C source/svc-d push` was held against whatever
stream the band showed. Seven inputs from four places decided the verdict: module state,
two atoms, a boolean and a sentinel string. Several of their combinations passed a command
that should have been held.

## Decision

- `publish.ts` scans the command line into `publishes` (every publish command in the line,
  in order, each `{head, dir, ref}`), `clear` or `opaque`.
  - `dir` is one of three things: the shell's directory; a literal path from `git -C` or a
    leading `cd <dir>`; or `Unreadable`, for `cd -`, `cd $X` or `-C "$(…)"`.
  - `ref` is one of three things:
    - `Head`, the HEAD of `dir`;
    - `Branch`, one named branch, normalized by the scan from a refspec (`+src:dst` gives
      `src`, and `refs/heads/x` gives `x`), from `gh pr create --head` or from
      `glab mr create --source-branch`;
    - `Unresolved`: several refspecs, `--all`, `--branches`, `--mirror`, `--tags` or a
      deletion.
  - A literal string fed to `sh -c`, `bash -c` or `eval` is scanned recursively. Only text
    the scan cannot read is `opaque`, such as `… | bash` or `sh -c "$X"`.
- `register.tsx` resolves the target branch. A named branch is used as named. `Head` is
  resolved in `dir`, against the shell's directory. `Unresolved`, or `Head` in an
  unreadable directory, gives `TargetBinding.Unresolved`. It reads each target's stream and
  `publish` from one `status --branch` call per distinct branch.
- The line holds when any of its publish commands holds, and the hold names the first one
  that does. It passes only when every command passes.
- The gate builds one `GateInputs` value. A pure, total `gateVerdict` returns `Pass` or
  `Hold`.
  - A target that has no stream, or cannot be resolved, falls back to the session's bound
    stream.
  - A failed read is `Hold {Unreadable}`, never a pass.
- The surface is read from `$.session.surfaces()` at the gate, not from a boolean cached at
  session start.

## Alternatives considered

- **Hold only against the bound stream.** It is simple. But a bound session that pushes
  another repo is checked against the wrong stream. And an unbound umbrella session would
  publish with no check.
- **Hold every opaque command (`… | bash`, `sh -c "$X"`).** That would hold far more than
  publishes. Opaque commands stay a documented limit. The scan reports them, so the
  decision is visible and testable. A literal `sh -c '…'` is not opaque: the scan reads it.

## Consequences

- A publish line costs one `status` run per distinct branch it publishes, plus one
  `git rev-parse` per command that publishes the HEAD of its directory.
- A refspec with several branches, `--all`, `--mirror` or a deletion cannot be resolved and
  falls back to the bound stream.
- The gate's decision is a pure function, so a table-driven test can cover it fully.

## Amendment A (2026-12-13, #158): a lead stream's go opens no publish

Status: accepted. The user chose to hold the fallback on a lead stream (fork 1), and the
lead relayed the answer (lead stream seq 7679; stream `fix/158-hud-publish-fallback`, seq
7682). The lead ruled the rest (lead stream seq 7681; this stream, seq 7683 to 7690). The
PRD is `../prd/hud-publish-fallback.md`.

### Context

A lead stream has no go of its own (shipgate ADR 0053). shipgate 0.60.0 holds every model
commit, push and PR creation on a lead stream's own branch (shipgate ADR 0053, amendment
A1). The fold still prints a lead stream's go: `status --json` and `position --json` print
`publish` as `authorized` when the lead stream holds a user's publish go. A lead stream
refuses `task-done`, so that go never ends.

This gate read that `publish` in two places. A fixture journal proves both on 0.14.1: a lead
stream with a user publish go, a session bound to it, the checkout on `main`.
- **The fallback.** `git push` from `main`, `git push origin <tag>`, `git push --tags`,
  `git push origin --delete <branch>` and `gh pr create --fill` each passed with no dialog.
  The path: the binding gives the lead stream (`sessionMatch`), `boundOf` copies the
  position's `publish`, the target has no stream (`NoStream`) or no one branch
  (`Unresolved`), and `boundVerdict` passes it as `Authorized`.
- **The target.** `git push origin <lead stream>` passed with no dialog: `branchTarget` copied
  the lead stream's `publish`, and `streamVerdict` passed it. shipgate's `authorize` holds the
  same branch (`lead-stream`).

The dialog made the go that never ends. On a bound lead stream with no go, the fallback held
`Unreviewed` and offered "Approve publishing". The journal takes that approval on a lead
stream (exit 0), and the fold then prints `publish` as `authorized`. The hold also told the
model to record a `review-verdict`, which a lead stream refuses.

### Decision

A1. **The kind is read.** The HUD decodes each stream's kind from journal.py: `kind` in each
    stream entry of `status --json` and at the top of `position --json` (shipgate 0.58.0).
    `"lead"` is a lead stream. `"work"`, or no key, is a work stream: a shipgate from 0.32.0
    to 0.57.x prints no `kind` and has no lead stream. Any other value is a shape error at
    its own path, so the read fails and the gate holds as for any failed read. The
    dependency range stays `shipgate >=0.32.0`.
A2. **A lead stream carries no publish authorization.** `TargetBinding` and `BoundStream`
    each gain a `LeadStream` variant that has no `publish`. `register.tsx` builds it from the
    kind: `branchTarget` from the `status --branch` entry, `boundOf` from the refresh, which
    carries the bound stream's kind beside its position. No code path can read a lead
    stream's `publish`. `Position` and the `$.state` contract do not change.
A3. **The lead hold.** A target that is a lead stream holds with a lead hold, whatever its
    `publish` and its lifecycle. A target with no stream, or with no one branch, falls back
    to the bound stream as before; a bound lead stream holds with a lead hold. A lead hold
    names the held command and the lead stream, and whether the lead stream was the target
    or the bound stream.
A4. **The dialog offers no approval on a lead stream.** "Approve publishing" is offered only
    for `Unreviewed` holds, which name work streams. A line of lead holds and `Unreadable`
    holds offers `Refuse` and `Let it through once`. A line that also holds a work stream
    `Unreviewed` offers "Approve publishing", and it records on those work streams only.
    "Let it through once" passes the line and records nothing, as before. HUD ADR 0010 holds
    a dated pointer to this point.
A5. **The lead hold's text names only steps that work.** The dialog's question and the
    model's refusal say that a lead stream takes no go, so no review verdict and no approval
    opens a publish there (shipgate ADR 0053, amendment A). The ways forward are: run the
    command in the checkout of the work stream it belongs to, where that stream's go works;
    let it through once; the user's own `!` command. The text names no `review-verdict`
    step, no `go-requested` command and no go recorded on the user's behalf. When the target
    is the lead stream, the text adds that "Let it through once" passes this gate only,
    because another gate may still hold the command, and that the user's own `!` command
    runs it. It names no shipgate version and no directory (amended in review round 2 by the
    user's decision, lead stream seq 7788).
A6. **The mark lifts no gate.** For any line, marking a stream as a lead stream never turns
    a hold into a pass and never adds "Approve publishing". A line with no lead stream gets
    the verdict, the texts and the dialog options of 0.14.1.

### Where the two gates differ

- **A branch with no stream.** shipgate's command gate passes it (`no-stream`, shipgate ADR
  0023 §15). This gate checks the bound stream instead (the Decision above: a target with
  no stream falls back to it), so in a lead session it holds with a lead hold. That difference is this gate's design: a
  build session's push of `main` holds here before review too. The user chose to keep it
  (fork 1).
- **A finished lead stream.** shipgate passes it as `not-live`. This gate reads no
  lifecycle for any stream, so a publish of a finished lead stream's branch holds. Such a
  branch is rare.
- **The hook order.** shipgate's hook is a PreToolUse hook; this gate is a mod's
  `tool.check`. Their order is not proven. The two gates also check different branches:
  shipgate checks the branch of the command's directory, this gate the branch the command
  publishes. The text of A5 promises nothing about the other gate, so it is true in either
  order, on any shipgate and from any directory.

### Known limit: the close-out window

A lead session can read as bound to no stream for a while. The lead records the user's
close-out answer on a child as a user `gate-decision` with `recorded_by` of the lead
session, and the child's stream is finished. shipgate's `session_stream`
(`scripts/_journal/fold.py`) takes the session's newest row, and a finished stream binds no
session. So `status --json` prints `session_match: null` until the lead's next row on its
own stream. In that window the bound stream is `None`, and a publish with no stream of its
own passes as `NoStream`, before and after this amendment. A fixture journal proves it: a
close-out row on a finished child as the lead session's newest row gives `session_match:
null`, `branch_match: null` and `lead_match` naming the lead stream, and `git push` from
`main` passes with no dialog. The cause is shipgate's binding rule; this amendment does not
change the binding. The user decided that the fix goes into #58, which closes this limit.

### What a planted mark gains

A `flow-started` with `kind: lead`, or a `lead-stream` deviation, on any stream:
- **On a stream with no go:** its holds change from `Unreviewed` to a lead hold. The dialog
  loses "Approve publishing" for that stream only. "Let it through once" and the user's `!`
  stay. No command passes that held.
- **On a stream with a go:** commands that passed on its branch, and fallback publishes of
  a session bound to it, now hold.
- **The bound.** The mark adds holds only: on the marked stream's own branch, and on the
  fallback of sessions bound to it. It opens nothing. On a stream with build evidence the
  mark needs `--force`, and the row stays in the journal (shipgate ADR 0053 point 2).

### Alternatives considered

- **Treat a bound lead stream as no bound stream, so the fallback passes as `NoStream`.**
  The two gates would then agree on a branch with no stream. But a session bound to a lead
  stream with no go holds a push of `main` today, and it would pass: the mark would lift
  this gate. A planted mark on a work stream would pass every fallback publish of a session
  bound to it.
- **Look further: pass when a child of the lead holds a publish go.** A push of `main` or a
  tag has no tie to any one child. The child list costs one more journal run per check. A
  planted mark plus a planted `brief-sent` would pass every fallback publish.
- **Hold `Unreviewed` with the lead stream's name.** The text would name a review verdict
  that the journal refuses, and "Approve publishing" would record a go that never ends.
- **A `kind` flag beside `publish`, and `Position.kind` in `$.state`.** A flag leaves a lead
  stream's `publish` readable, and the view's shape tag would move for no drawn change.
- **A new ADR.** The gate's rule would then live in two ADRs.

### Consequences

- In a lead session, a publish from a branch with no stream asks the dialog with `Refuse` and
  `Let it through once`. `claude plugin tag --push` is no publish command for the scan, so it
  does not change.
- A push of a child's branch from the lead's checkout, and `gh pr create --head <child>`,
  are checked against the child's stream, as before.
- The journal still takes a user publish go on a lead stream from the user's own `!` command.
  This gate never reads it. A refusal of that row is shipgate's side.
- The generated contract fixture holds a lead scenario (shipgate 0.58.0), and the decoder
  test reads its lead entries as lead. The register tests build their lead world by hand
  from the example entries.
- The `Hold` union gains a variant. #58 may change the hold text later; this change keeps the
  texts of the other holds as they are.
