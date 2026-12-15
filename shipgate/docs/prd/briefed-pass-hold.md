---
type: prd
title: "PRD: A briefed security pass holds the publish until the built-in review is on record"
created: 2026-12-13
updated: 2026-12-15
tags:
  - prd
  - shipgate
  - shipgate-hud
status: built
issue: "#58 (https://github.com/worm2fed/pandora/issues/58)"
worklog: "./briefed-pass-hold.worklog.md"
related:
  - "../adr/0023-the-users-go-is-recorded-where-the-user-answers.md"
  - "../adr/0056-a-lead-resumes-through-a-skill-that-only-the-user-starts.md"
  - "../adr/0053-a-lead-stream-is-marked-when-it-opens-and-lifts-no-gate.md"
  - "../adr/0047-a-deviation-names-its-kind.md"
  - "../adr/0009-the-journal-computes-the-hud-position.md"
  - "../../../shipgate-hud/docs/adr/0005-the-publish-gate-checks-the-published-branch.md"
  - "../../../shipgate-hud/docs/adr/0010-the-publish-dialog-records-the-approval.md"
---

# PRD: A briefed security pass holds the publish until the built-in review is on record

> When a stream records a briefed security pass, the command gate, the `mr-opened` check and
> shipgate-hud hold a push and an MR/PR creation until a ready built-in `/security-review`
> verdict is newer than the last `task-done`. The user can waive a skipped built-in run, never
> a `not-ready` verdict and never a built-in finding that no newer ready built-in verdict
> closes. A close-out record and a stream's closing row bind no session.

## Problem

**The skipped built-in review.** Since 0.29.0 (#40), `review` runs the security pass twice: a
briefed reviewer on the working tree before the commit, and the built-in `/security-review` on
the commit before the push. The second run is text only. Nothing checks that it ran:
- The command gate holds a model's push until the user's publish go is on record. It does not
  look for the built-in verdict.
- A publish go lasts until the next `task-done`. A go asked before the built-in run still
  covers the push after that run records `not-ready`.
- In three production journals since 2026-11-22, 2 of 18 PR streams recorded a briefed pass
  that said a security review was owed, and went out with no built-in verdict on record. In
  the 5 days since 2026-12-08, 3 of 4 production PR streams did.
- In this repo's journal, 1 of 70 `mr-opened` rows went out after a built-in `not-ready`
  verdict, under a publish go asked before that run.

**The out-of-date HUD text.** shipgate-hud's hold text says that publishing needs "a
`review-verdict` with `verdict: ready`". Since 0.29.0 the newest verdict since the last
`task-done` decides. Its veto prompt asks for a `deviation` with no `kind`, and `append`
refuses that since 0.54.0.

**The close-out binding.** A lead records the user's close-out answer on a child's stream. That
row binds the lead session to the child's stream (ADR 0010), and so does the lead's
`flow-completed` there when the close-out plan appends it. In this repo's journal, after each
of 37 close-out rows, the lead session was bound to its lead stream in 0 cases:
- In 29, `status --session` bound no stream until the lead's next row (median 38 s, at most
  about 3.6 h). The HUD showed no stream, and its publish fallback passed as `NoStream`.
- In 8, the child's own `flow-completed` came after the close-out row, so the lead was bound
  to the child's live stream. A typed `publish` with no open request then records a go on the
  child, and the HUD's fallback reads the child's `publish`.

## Goals & non-goals

**Goals**
- A stream that records a briefed pass cannot publish through a model's tool call until a
  ready built-in verdict newer than its last `task-done` is on record, or the user waives a
  skipped built-in run.
- A `not-ready` verdict newer than the last `task-done` holds until a fix round, or until a
  newer ready verdict closes the finding. No waiver lifts it.
- A built-in `not-ready` verdict voids every waiver until a newer ready built-in verdict is on
  record, also after the fix round's `task-done`.
- The model can never record the waiver.
- The command gate, the `mr-opened` check and shipgate-hud read one rule and agree (ADR 0009).
- The user waives a skipped built-in run with a click in shipgate-hud's dialog, or with their
  own `!` command.
- The HUD's texts state the true conditions, and its veto prompt names a `kind`.
- A lead session stays bound to its lead stream through a close-out.

**Non-goals**
- A hold for a stream that records no briefed pass (the user's stated limit, issue comment of
  2026-12-07). 9 of 59 PR streams in this repo's journal record no `security_review` key.
- A check of the built-in verdict's `ref` against the pushed commit.
- #106 (the build-scope commit go), a gate on `observed`, the `links` commands.
- A change to any hook script under `shipgate/hooks/`, to the recorder's word lists or to the
  forgery net.
- A waiver from the recorder (a question answer or a typed word).
- A change to the HUD's own binding (`lead_match` as a fallback).
- A refusal of a waiver row or a go row on a lead stream.

## Users & stories

- As the user, I want a push to wait for the built-in security review when the briefed pass
  ran, so that a skipped step cannot publish code nobody audited on its commit.
- As the user, I want to skip the built-in run with one click when I decide that it is not
  needed, so that I never have to type a journal command.
- As the user, I want a finding of the built-in run to hold the push until it is fixed or
  closed in a verdict, so that no click of mine publishes past it by mistake.
- As the model, I want the hold to name the exact next step, so that I run the review and
  record it, or ask the user, and never record the user's decision.
- As the user of a lead session, I want the HUD to keep showing my lead stream after a
  close-out, so that no publish passes on another stream's evidence.

## Functional requirements

**The rule**

- **FR-001** — A stream **records a briefed pass** when it holds a `review-verdict` whose
  `security_review.kind` is `briefed`, at any position, with any verdict value, forced or not.
  A stream that records no briefed pass is never held by FR-002 or FR-003.
- **FR-002** — A stream that records a briefed pass has a **not-ready hold** when the newest
  `review-verdict` after its last `task-done` (all of its rows when it has none), a forced
  `ready` left out, says `not-ready`. Only a newer ready verdict or a new `task-done` ends it.
  No waiver ends it.
- **FR-003** — A stream that records a briefed pass and has no not-ready hold has an **owed
  hold** when no `review-verdict` after its last `task-done` has `security_review.kind:
  builtin`, `verdict: ready` and no `forced` key and is also newer than the stream's newest
  built-in `not-ready` verdict, forced or not. So a built-in ready, then a built-in
  `not-ready`, then a briefed ready, with no `task-done` between, holds as a finding hold
  until a new ready built-in run. A fix round ends with a `task-done`, so each
  fix round after a built-in verdict owes a new built-in run. The owed hold is a
  **finding hold** when the stream holds a `review-verdict` with `security_review.kind:
  builtin` and `verdict: not-ready`, forced or not, at any position, and no ready built-in
  verdict with no `forced` key comes after it. Otherwise it is a **skipped-run hold**.
- **FR-004** — The user's **waiver** ends a skipped-run hold until the stream's next
  `task-done`. A waiver is a `gate-decision` after the last `task-done` with
  `gate: security-review`, `decision: waived` (trimmed, any case), `raised_by: user`, a
  `source` of `dialog`, `shell`, `question` or `prompt`, and the actor role `user`. Any other
  row is no waiver. A waiver is no go for any gate. It ends neither a not-ready hold nor a
  finding hold: an open built-in finding voids every waiver.
- **FR-005** — One journal helper computes FR-001 to FR-004 and names the hold: `not-ready`,
  `builtin-finding` (the finding hold), `security-review` (the skipped-run hold) or none. The
  command gate, the `mr-opened` check, `status --json` and `position --json` read it.

**The command gate**

- **FR-006** — At the publish gate (`git push`, `gh pr create`, `glab mr create`), when the
  branch names a live work stream that holds the user's publish go and has a hold of FR-005,
  the command gate holds with that hold's name as its reason. The commit gate does not change.
  A branch that names a live lead stream holds with `lead-stream` first, as in 0.60.0.
- **FR-007** — The `security-review` (skipped-run) hold text names, in this order: commit on its own when the
  line also pushes; run the built-in `/security-review` on the commit; record its verdict with
  `security_review` of kind `builtin`, its `ref` and its `files`; a finding is a `not-ready`
  verdict and a fix round. It then says that only the user waives a skipped run: with "Publish
  without the built-in review" in shipgate-hud's dialog, or with their own `!` command, which
  the text prints in full. It says that a waiver the user has just given in that dialog for
  this command lets the command run once more. It says never to record the waiver on the
  user's behalf.
- **FR-008** — The `not-ready` hold text says that the newest verdict since the last
  `task-done` is `not-ready`, and that no waiver lifts it. It names the two ways forward: a fix
  round (the fix, its `task-done`, the re-review and a new built-in run on the fix commit), or,
  for a false positive, a new ready verdict that closes the finding as rejected. The
  `builtin-finding` hold text says that a built-in run found something and no ready
  built-in verdict came after it, so the fix commit needs a new built-in run with a ready
  verdict, and that no waiver applies. Neither text prints a waiver command.
  Both say that the user's own `!` command still runs the command.
  *Amended 2026-12-15 (G1 of the #58 review, tracked in #37):* when the built-in run found the
  finding, the false-positive verdict is a built-in one, with that run's `security_review`. A
  ready verdict of another kind leaves the `builtin-finding` hold, and a round is lost. The
  `not-ready` texts of shipgate and the HUD (FR-017) say so.
- **FR-009** — When the stream holds no publish go and has a hold of FR-005, the hold keeps its
  0.60.0 reason (`no-go` or `witness-waits`) and its text, plus one sentence: for a
  skipped-run hold, the push also needs the built-in verdict on the commit or the user's
  waiver; for a finding hold, a ready built-in run on the fix commit; for a not-ready hold,
  the fix round.

**The `mr-opened` check**

- **FR-010** — `mr-opened` is refused while the stream has a hold of FR-005, also with
  `--force`. The refusal names the steps of FR-007 or FR-008 for that hold.

**The contract**

- **FR-011** — `publish` in `status --json` and `position --json` is
  `{kind: held, reason: "<hold>"}`, with the hold's name of FR-005, exactly when the 0.60.0
  rule authorizes (a ready verdict or the user's publish go) and the stream has that hold.
  Every other `held` stays `{kind: held}` with no `reason`. `go` does not change: it stays the
  user's go only.
- **FR-012** — `handoff`'s open-gates line and `position`'s text name the hold and its ways
  forward when `reason` is set.

**The binding**

- **FR-013** — These rows bind no session: a `gate-decision` whose `gate`, trimmed and in any
  case, is `close-out` or `security-review`; a `flow-completed`; a `flow-abandoned`. The rows
  ADR 0023 §13 names stay non-binding.

**shipgate-hud**

- **FR-014** — The HUD reads `reason` on a `held` publish: absent is today's hold;
  `security-review` is a **security-review hold**; `not-ready` is a **not-ready hold**;
  `builtin-finding` is a **finding hold**; any other value is a read that failed, and the gate
  holds as for any failed read.
- **FR-015** — A dialog offers at most one answer that records, and none on a line that holds
  a finding: a line with any not-ready hold or finding hold offers `Refuse` and `Let it
  through once` only. Otherwise "Approve publishing" is offered when a hold of the line is a
  stream that lacks review, as in 0.14.2. "Publish without the built-in review" is offered
  only when every hold of the line is a security-review hold. A line whose holds are lead
  holds or failed reads offers `Refuse` and `Let it through once` only. No answer writes on a
  lead stream.
- **FR-016** — "Publish without the built-in review" records one waiver per distinct stream
  that a security-review hold names, in textual order, then lets the line through this gate.
  Each row is a `gate-decision` by the actor `user` with `gate: security-review`,
  `decision: waived`, `raised_by: user`, `mode: ask`, `source: dialog` and a short `question`
  that names the held commands. The run sets `CLAUDE_CODE_SESSION_ID` as "Approve publishing"
  does (HUD ADR 0010). A failed record still lets the line through this gate.
- **FR-017** — The dialog question and the refusal of a security-review hold name the stream,
  the built-in step, the waiver option and the user's own `!` command. Those of a not-ready
  hold name the stream, the fix round and the false-positive verdict. Those of a finding hold
  name the stream and the new built-in run on the fix commit. Both of the last two say that no
  waiver applies and name the user's own `!` command. All three say that "Let it through once"
  passes this gate only and that another gate may still hold the command. No text promises
  the verdict of shipgate's command gate, which reads the branch of the command's directory,
  not the published branch.
- **FR-018** — The hold text for a stream that lacks review states the true condition: the
  newest `review-verdict` since the last `task-done` is `ready` (a forced one does not count),
  or the user's approval is on record after it.
- **FR-019** — The veto prompt asks for a `deviation` with `kind: veto`.
- **FR-020** — With a shipgate older than 0.61.0 the HUD behaves as shipgate-hud 0.14.2. The
  dependency range stays `shipgate >=0.32.0`.

**What does not change**

- **FR-021** — A stream that records no briefed pass gets the 0.60.0 answers and texts from
  `authorize`, `mr-opened`, `status`, `position`, `handoff` and the HUD, byte for byte.
- **FR-022** — No hook script under `shipgate/hooks/` changes. In a project with no journal,
  each hook writes nothing, prints nothing and exits 0. A journal failure in the command gate
  still passes the command (ADR 0023 §15). The HUD's no-journal path runs no process.
- **FR-023** — Only the recorder hook, the HUD's dialog and the user's own `!` command write a
  go or a waiver that counts. The lead mark lifts no gate.

**The docs and the release**

- **FR-024** — `review/references/security-review.md` states the hold: the command gate holds
  the push until a ready built-in verdict is newer than the last `task-done`; each fix round
  owes a new built-in run; only the user waives a skipped run, never a finding, and a built-in
  finding voids every waiver until a newer ready built-in verdict; a false positive is closed
  in a new ready verdict that rejects the finding.
  `review/references/record.md` ("The user's go") gains one sentence on the same hold.
- **FR-025** — One PR releases shipgate 0.61.0 and shipgate-hud 0.15.0, each with its
  `plugin.json`, its marketplace entry and its CHANGELOG entry. The PR says "Closes #58".

## Success criteria

- **SC-001** — A table test of the helper passes over at least these cases, each with its
  expected hold: no briefed verdict; a built-in ready after the last `task-done`; one before
  it; a built-in ready, then a `not-ready`; a `not-ready`, then a built-in ready that rejects
  the finding; a forced built-in ready; a briefed ready after a built-in ready with no
  `task-done` between; a forced briefed verdict; a waiver after the last `task-done`; one
  before it; a waiver after a newer `not-ready`; a briefed `not-ready`, then a `task-done` and
  no built-in run; a built-in `not-ready`, then a `task-done`, no built-in run and a waiver; a
  built-in `not-ready`, then a briefed ready with no `task-done` between; a built-in
  `not-ready`, then a forced built-in ready; a built-in `not-ready` in an earlier round, a
  ready built-in verdict after it, a `task-done` and a waiver; a waiver with no `source`, with
  another actor, with `decision: approved`, with the gate `publish`.
- **SC-002** — On a fixture journal, `authorize --gate publish` answers `hold` with the reason
  `security-review` for a stream with a publish go, a briefed ready verdict and no built-in
  verdict; `pass` after a built-in ready verdict; `hold` with `not-ready` after a later
  built-in `not-ready`, also after a waiver; `hold` with `builtin-finding` after the fix
  round's `task-done`, also after a waiver; `pass` after a new ready built-in verdict; `pass`
  after a waiver on a skipped-run hold.
  `authorize --gate commit` answers as in 0.60.0 in every case.
- **SC-003** — In the states of SC-002 that hold, `mr-opened` exits with the gate code, with
  and without `--force`, and appends nothing. It is accepted where `authorize` passes.
- **SC-004** — `status --json` and `position --json` print `reason` only in the cases of
  FR-011. Every entry of the generated contract fixture of 0.60.0 stays as it is; new entries
  carry each reason.
- **SC-005** — A model's append of a waiver row that carries `source` is denied by the
  PreToolUse hook in each form: `--data`, `--data=`, `--batch` with a heredoc whose JSONL line
  names the actor, and inside `bash -c`. The test passes on `python3` and on
  `/usr/bin/python3`.
- **SC-006** — On a fixture journal, after a lead session's close-out row on a finished child,
  and after its `flow-completed` there, `status --json --session` prints the lead stream as
  `session_match`. A waiver row and a `flow-abandoned` bind no session either.
- **SC-007** — A replay script over this repo's journal (kept outside the repo) counts 1 held
  `mr-opened` row of 70 under the rule, and 37 of 37 close-out rows that leave the lead bound
  to its lead stream under FR-013.
- **SC-008** — The HUD's tests show: the decode of `reason` (absent, `security-review`,
  `not-ready`, `builtin-finding`, and `"Security-Review"`, `""`, `null`, `1` as shape errors);
  the dialog's options for a security-review line, a not-ready line, a finding line, a line
  that also lacks review and a line with a lead hold; one append per held stream with exactly the payload of FR-016 and the
  session variable; no append for `Refuse` or `Let it through once`; no append on a lead
  stream; the texts of FR-017 and FR-018; the veto prompt's `kind: veto`.
- **SC-009** — Tests written before any edit pin the no-op paths: shipgate's hooks in a project
  with no journal, and the HUD's gate with no sidecar or `"db": null`. They pass before and
  after the change.
- **SC-010** — Every test of shipgate 0.60.0 passes with its expected value unchanged, on
  `python3` and on `/usr/bin/python3`. The worklog lists each exception with its reason; none
  is expected. Every test of shipgate-hud 0.14.2 passes; a changed line is additive only and
  listed.
- **SC-011** — The start-time A/B of two plugin copies (0.60.0 and the build) shows a
  difference below +5 ms for `status --json --session <s>` and for `authorize --gate publish`,
  in both runs.
- **SC-012** — The three shipgate suite parts, the astrolabe suite,
  `claude plugin validate shipgate`, `claude plugin validate shipgate-hud`,
  `claude plugin test shipgate-hud` and the HUD type check pass. Both `plugin.json` files and
  the marketplace say 0.61.0 and 0.15.0.

## Constraints & assumptions

- The rule, its counts and its stated limit are the user's decision of 2026-12-07 [source:
  issue #58, comment of 2026-12-07].
- The close-out binding is in this issue by the user's decision of 2026-12-13 [source: issue
  #58, comment of 2026-12-13].
- The user chose the waiver through the HUD's dialog and the `!` command (fork 2 D) and the
  binding rule a2 (fork 6) [source: lead stream seq 7781, 7782; this stream seq 7784, 7785].
  The lead ruled forks 1, 3, 4, 5, 7 to 12 as recommended [source: lead stream seq 7783; this
  stream seq 7786, 7787].
- A waiver row binds no session, at any marker [source: the lead's ruling, lead stream seq
  7801; this stream seq 7804].
- A dialog offers at most one answer that records: on a line that also lacks review, only
  "Approve publishing"; the waiver option shows when a later try holds for the security review
  alone [source: the lead's ruling, lead stream seq 7801; this stream seq 7805].
- The waiver covers a skipped built-in run only. A `not-ready` verdict newer than the last
  `task-done` holds until a fix round and a new built-in run, waiver or not; the HUD offers no
  waiver on that hold, and its text names the fix round. A false positive is closed in the
  verdict: the finding rejected, the verdict ready. The user's own `!` push still passes
  [source: the user's answer, lead stream seq 7800; this stream seq 7806].
- A built-in `not-ready` verdict with no newer ready built-in verdict voids every waiver, also
  after the fix round's `task-done`, until a new built-in run is ready. A stream with no such
  verdict since its last ready built-in verdict takes the waiver until its next `task-done`
  [source: the lead's ruling from the user's words of lead stream seq 7800, lead stream seq
  7831; this stream seq 7832].
- The forgery net refuses a model's `gate-decision` append that carries `source`, at any gate
  and with any actor [source: `shipgate/hooks/pre_tool_use.py`, `judge_event`]. So the waiver
  needs no hook change.
- `append` checks a forced `mr-opened` too [source: `shipgate/scripts/_journal/append.py`,
  the forced path calls `_validate_mr_opened`; ADR 0023 §17].
- The PreToolUse hook reads only `verdict`, `message` and `request_command` from `authorize`,
  so a new reason needs no hook change [source: `shipgate/hooks/pre_tool_use.py`,
  `command_gate`].
- A mod's `tool.check` hook runs after the PreToolUse hooks, and the verdict beneath it
  carries their decision. The HUD's hook asks its own question before it reads that verdict.
  This order is documented in the mod API of Claude Code 2.1.346, not probed live [source:
  the mod API types of Claude Code 2.1.346; `shipgate-hud/hooks/register.tsx`, the publish
  gate's `tool.check` hook].
- shipgate-hud 0.14.2 (#158) lands on `main` before the build. It adds the lead hold, a
  `kind` on each stream, `gateStreamOf`, and `unreviewedStreams` leaves out a stream that a
  lead hold names [source: the #158 worklog, its deviations and review round 1].
- A lead stream refuses `review-verdict` without `--force` (ADR 0053 point 2), and the HUD
  turns a lead stream into a lead hold before it reads `publish` (#158). So no
  security-review hold and no not-ready hold names a lead stream.

## Assumptions (executive)

- [behaviour] [source: the #158 worklog, review round 1, finding A2] Does a security-review, not-ready or finding hold's dialog offer "Let it through once"? → yes, and its text says that the answer passes this gate only — the HUD's gate is a net and every hold offers it; it runs the command where the project turned shipgate's command gate off
- [behaviour] [source: the mod API types of Claude Code 2.1.346] What happens to the command right after a waiver click? → the HUD lets the line through, and shipgate's command gate, which ran first, still denies this one call; the model runs it again and it passes — the HUD reads the engine's verdict only after it asks, and the hold text of FR-007 names the retry
- [technical] [source: the #158 PRD, FR-008] What does the HUD do with an unknown `reason`? → a shape error, and the gate holds as for a failed read — a future reason never passes an older HUD
- [technical] [no source found in the test suite] Where do the new shipgate tests live? → the helper in `TestPublishAuthorization` and `authorize` in `TestAuthorize` (`test_journal_approval.py`), `mr-opened` in `TestGateMrOpened` (`test_journal_gates.py`), the binding in `test_journal_status.py`, the forgery net in `test_hooks.py` — beside the tests of the code they test

## Open questions

None.
