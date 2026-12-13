---
type: prd
title: "PRD: The publish gate reads no go from a lead stream"
created: 2026-12-13
updated: 2026-12-13
tags:
  - prd
  - shipgate-hud
status: clarified
issue: "#158 (https://github.com/worm2fed/pandora/issues/158)"
worklog: "./hud-publish-fallback.worklog.md"
related:
  - "../adr/0005-the-publish-gate-checks-the-published-branch.md"
  - "../adr/0010-the-publish-dialog-records-the-approval.md"
  - "../../../shipgate/docs/adr/0053-a-lead-stream-is-marked-when-it-opens-and-lifts-no-gate.md"
  - "../../../shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md"
---

# PRD: The publish gate reads no go from a lead stream

> A publish go that a lead stream holds opens no publish command in the HUD's gate. A
> publish that falls back to a bound lead stream holds, and so does a publish of a lead
> stream's own branch. The dialog never records an approval on a lead stream.

## Problem

A lead stream has no go of its own (shipgate ADR 0053). shipgate 0.60.0 holds every model
commit, push and PR creation on a lead stream's own branch (ADR 0053, amendment A1). The
fold still prints a lead stream's go: `status --json` and `position --json` print `publish`
as `authorized` when the lead stream holds a user's publish go. A lead stream refuses
`task-done`, so that go never ends.

The HUD's gate reads that `publish` in two places:
- **The fallback.** A publish command whose branch has no stream, or that names no one
  branch, falls back to the session's bound stream (HUD ADR 0005). In a lead session the
  bound stream is the lead stream. A fixture journal proves it on 0.14.1: with a user publish
  go on the lead stream, `git push` from `main`, a tag push, `git push --tags`,
  `git push origin --delete <branch>` and `gh pr create --fill` all pass with no dialog.
- **The target.** A publish of a lead stream's own branch passes in the HUD when the lead
  stream holds a go. shipgate's `authorize` holds that branch (`lead-stream`).

The dialog makes the go that never ends. On a bound lead stream with no go, the fallback
holds `Unreviewed` and offers "Approve publishing". The journal takes that approval on a
lead stream (exit 0), and the fold then prints `publish` as `authorized`. From then on,
every fallback publish of a session bound to that lead stream passes. The hold text also
tells the model to record a `review-verdict`, which a lead stream refuses.

## Goals & non-goals

**Goals**
- A lead stream's `publish` opens no publish command in the HUD's gate, as target or as the
  bound stream.
- The dialog never records an approval on a lead stream.
- The hold text names only steps that work on a lead stream.
- The lead mark lifts no gate in the HUD: it can only add holds.

**Non-goals**
- No change under `shipgate/`. The fold keeps printing a lead stream's go (a 0.58.0 test
  pins it).
- No pass path through a lead's child streams.
- No change for a stream that is no lead stream, and none in a project with no journal.
- No change to the band, the pane or the trace (no reader there draws `publish`).
- Not #58 (a hold for a briefed security pass), #106, the veto prompt or the context line.
- No live probe of the order of shipgate's PreToolUse hook and the HUD's `tool.check`.

## Users & stories

- As the user of a lead session, I want a push from `main` to ask me, even when an old go
  sits on the lead stream, so that no publish passes on a go that never ends.
- As the user, I want the dialog to offer no approval on a lead stream, so that one click
  cannot open every later publish for good.
- As the model in a lead session, I want the refusal to name steps that work, so that I
  do not try a `review-verdict` or a `go-requested` that the journal refuses.

## Functional requirements

**The verdict**

- **FR-001** — In a session bound to a lead stream, a publish command whose target branch
  has no stream, or that names no one branch, holds with a **lead hold**. The gate does not
  read the lead stream's publish authorization.
- **FR-002** — A publish command whose target branch names a lead stream holds with a lead
  hold, whatever that stream's publish authorization and lifecycle.
- **FR-003** — A line holds when any of its publish commands holds, as today. Its hold names
  every held command in textual order, lead holds included.

**The dialog**

- **FR-004** — The dialog never offers "Approve publishing" for a lead stream, and no answer
  records a row on a lead stream. A line whose holds are lead holds and `Unreadable` holds
  only offers `Refuse` and `Let it through once`. A line that also holds a work stream
  `Unreviewed` offers "Approve publishing", and it records on those work streams only.
- **FR-005** — "Let it through once" passes a line with lead holds and records nothing, as
  for any hold.

**The text**

- **FR-006** — The dialog's question and the model's refusal name the lead stream and say
  that a lead stream takes no go, so no review verdict and no approval opens a publish
  there. They name only steps that work: run the command in the checkout of the work stream
  it belongs to; check that the command names the branch meant; let it through once in the
  dialog; the user's own `!` command. They name
  no `review-verdict` step, no `go-requested` command and no go recorded on the user's
  behalf.
- **FR-007** — For a lead hold whose target branch names the lead stream, the text says that
  "Let it through once" passes this gate only, because another gate may still hold the
  command, and that the user's own `!` command runs it. It names no shipgate version and no
  directory, so it is true whichever of the two hooks runs first (amended in review round 2
  by the user's decision, lead stream seq 7788).

**The kind**

- **FR-008** — The HUD reads a stream's kind from journal.py: each stream entry of
  `status --json` and the top level of `position --json`. `lead` is a lead stream. `work`,
  or no key (a shipgate older than 0.58.0), is a work stream. Any other value is a read
  that failed: the pane shows the failure, and the gate holds as for any failed read.

**What does not change**

- **FR-009** — A stream that is no lead stream takes today's path: the same verdict, the
  same texts and the same dialog options as shipgate-hud 0.14.1.
- **FR-010** — In a project with no sidecar, or whose sidecar says `"db": null`, the gate
  reads nothing, runs no process, holds nothing and prints nothing, as today. The gate's
  other passes (no surface, no `journal.py`, an outdated `journal.py`) and its fail-closed
  path do not change.
- **FR-011** — The lead mark lifts no gate: for any line, marking a stream as a lead stream
  never turns a hold into a pass, and never adds "Approve publishing" to the options.
- **FR-012** — The dependency range stays `shipgate >=0.32.0`. The release is
  shipgate-hud 0.14.2. Its notes live in `CHANGELOG.md` only; the README's publish gate
  section describes the lead hold.

## Success criteria

- **SC-001** — With a fixture journal (a lead stream with a user publish go, a session bound
  to it, the checkout on `main`), each of `git push`, `git push origin <tag>`,
  `git push --tags`, `git push origin --delete <branch>` and `gh pr create --fill` opens
  exactly one dialog with exactly the options `Refuse` and `Let it through once`, and
  `Refuse` denies it. On 0.14.1 each passes with no dialog.
- **SC-002** — `git push origin <lead stream>` holds with a lead hold, with and without a go
  on the lead stream.
- **SC-003** — On a lead stream with no go, no answer to the dialog runs a `journal.py
  append`. A line with a lead hold and an `Unreviewed` work-stream hold, answered "Approve
  publishing", runs exactly one append, on the work stream.
- **SC-004** — Every lead hold's dialog question and refusal contain the lead stream's name,
  the words "lead stream" and the `!` command. None contains `review-verdict` or
  `go-requested`. For a target lead stream the text says that "Let it through once" passes
  this gate only, and no lead text holds a `shipgate 0.` version.
- **SC-005** — `kind: "lead"` decodes as a lead stream; an absent key and `"work"` decode as
  a work stream. Each other value tested (`"Lead"`, `""`, `null`, `1`, `[]`) is a shape error
  at its own path, and a push then holds as a failed read. Every entry of the generated
  contract fixture decodes to the kind it prints: the two entries of its lead scenario
  (`chore/golden-lead`) as lead, every other entry as work.
- **SC-006** — A table test over the gate's inputs flips each target and bound stream from
  work to lead. No flip turns a hold into a pass, and no flip adds "Approve publishing".
- **SC-007** — A test written before the change and passing before and after it pins the
  no-journal path: a publish command passes with no process run, no dialog and no text.
  Every test of 0.14.1 passes unchanged.
- **SC-008** — `claude plugin validate shipgate-hud`, `claude plugin test shipgate-hud` and
  `tsc -p shipgate-hud` pass; `shipgate/tests/test_release.py` and the astrolabe suite pass;
  `plugin.json` and the marketplace entry say 0.14.2; the CHANGELOG has the 0.14.2 entry.

## Constraints & assumptions

- The user chose to HOLD the fallback on a lead stream, relayed by the lead (fork 1; lead
  stream seq 7679; this stream seq 7682). The lead ruled forks 2 to 9 (lead stream seq 7681;
  this stream seq 7683 to 7690).
- shipgate's command gate passes a branch with no live stream (shipgate ADR 0023 §15;
  `authorize` prints `no-stream`, proven on the fixture). The HUD holds the same fallback
  publish in a lead session. The difference is the HUD's own design (HUD ADR 0005) and is
  named in the ADR, not removed [source: fork 1, seq 7682].
- shipgate prints `kind` since 0.58.0 (shipgate CHANGELOG 0.58.0, "Contract"). A shipgate
  from 0.32.0 to 0.57.x prints none and has no lead stream; its command gate holds no lead
  branch either [source: fork 3, seq 7684].
- The order of shipgate's PreToolUse hook and the HUD's `tool.check` is not known. No live
  probe is planned [source: fork 2, seq 7683].
- #58 may later change the hold text in `hooks/publish.ts`, so the change there stays
  narrow [source: the brief].
- The journal takes a user publish go on a lead stream from the user's own `!` command.
  That is shipgate's side and stays a follow-up [source: the lead's answers, fork 4].
- After the lead records a close-out answer on a finished child, the lead session reads as
  bound to no stream until its next row on its own stream, and a publish with no stream of
  its own passes there, before and after this change. The cause is shipgate's binding rule.
  The user decided that #58 fixes it; this change names it as a known limit only [source:
  the lead's message of 2026-12-13].
- The generated contract fixture holds a lead scenario since shipgate 0.58.0 (`STATUS_GOLDEN.lead`,
  `POSITION_GOLDEN.lead`). The HUD's register tests still build their lead world by hand from
  the example entries, which name the example artifacts [source: fork 9, seq 7690; premise
  corrected by the lead's ruling during the build, seq 7727].

## Assumptions (executive)

- [behaviour] [source: report 1 fork 2, ruled (a) at seq 7683] Does a publish of a finished lead stream's branch hold? → yes, the HUD reads no lifecycle for any stream; shipgate passes it as `not-live`, a difference the ADR names — a branch named for a finished lead stream is rare, and a hold is the safe side
- [behaviour] [source: report 1 fork 4, ruled (a) at seq 7685] Does a line with a lead hold and an `Unreviewed` work-stream hold offer "Approve publishing"? → yes, and it records on the work stream only — the work stream's approval works as today, and the lead hold adds none
- [technical] [source: report 1 fork 8, ruled (a) at seq 7689] Which read gives the bound stream's kind? → the top-level `kind` of `position --stream <s> --json`, the read the refresh makes today — no new process run
- [technical] [no source found in the HUD's tests and worklogs] Where do the new tests live? → beside the gate's tests in `tests/journal.test.ts`, `tests/publish.test.ts` and `tests/register.test.ts` — one place per layer

## Open questions

None.
