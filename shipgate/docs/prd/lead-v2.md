---
type: prd
title: "PRD: Lead v2 — the command gate and the recorder read the lead mark"
created: 2026-12-12
updated: 2026-12-12
tags:
  - prd
  - shipgate
  - hooks
  - journal
status: clarified
issue: "#149 (https://github.com/worm2fed/pandora/issues/149); follow-up of #138; tracked in #37"
worklog: "./lead-v2.worklog.md"
related:
  - ../adr/0053-a-lead-stream-is-marked-when-it-opens-and-lifts-no-gate.md
  - ../adr/0023-the-users-go-is-recorded-where-the-user-answers.md
  - ../adr/0054-a-lead-records-its-briefs-and-next-steps-as-events.md
  - ../adr/0056-a-lead-resumes-through-a-skill-that-only-the-user-starts.md
  - ./lead-stream.md
---

# PRD: Lead v2 — the command gate and the recorder read the lead mark

> On a lead stream's branch, the command gate holds every model commit, push and PR creation,
> and says what works instead. A gate word in a lead session records no go on the lead
> stream. Every publish hold names the digest step. The Stop block offers no forced
> `task-done`.

## Problem

shipgate 0.58.0 marks a lead stream (ADR 0053). By that ADR's point 3, no gate reads the
mark. Two follow-ups were left for a second version, and a prompt audit added two texts
(issue #149 and its comment). The measurement on this repo's journal (2026-12-12, read-only):

1. **A go on a lead stream never ends.** A go lasts until the stream's next `task-done`
   (ADR 0023 §1). A lead stream refuses `task-done` (ADR 0053 point 2). The live lead stream
   holds one publish go, seq 5445 (2026-12-04), and `status --json` prints commit and publish
   `authorized` by it. So on a checkout whose branch names that stream, the command gate
   passes every model commit, push and PR creation, with no new go.
2. **The hold names a step that fails.** With no go on a lead stream's branch, the hold prints
   a full `go-requested` command. The journal refuses it (exit 4): a lead stream takes no go
   request.
3. **A gate word lands on the lead stream.** With no open request of its own, a reply that is
   a gate word records a go on the stream the session drives (ADR 0023 §9). In a lead session
   that is the lead stream. Seq 5445 is such a row: a click on `Publish` under a `Publish`
   header, with no open request. It is 1 of 66 recorder go rows; the other 65 answered an
   open request. All 70 `go-requested` rows were written by a lead session on a child.
4. **The publish texts leave out the digest.** `review/references/record.md:151-153` says to
   print the digest right before the Publish question. Five texts that hold or refuse a
   publish give the go steps without it. A session that pushes before it loads `review` reads
   only those texts.
5. **The Stop block offers `--force`.** For a ticked box with no `task-done` and no passing
   `verify-run`, the detail line says "or append with --force and a reason". Rule C of the
   same check blocks a forced `task-done` with no passing `verify-run`. The block already
   prints the `gate-waived` waiver, the exit the flow skill names. 0 forced `task-done` rows
   of 851 are on record.

## Goals & non-goals

**Goals**
- Close the standing go of a lead stream at the command gate, and give the hold a text that
  names steps that work.
- Keep the user's go off a lead stream: a lead stream has no go of its own.
- Keep ADR 0053's property: the lead mark lifts no gate. A planted mark only holds more or
  records less.
- Put the digest step into every text that holds or refuses a publish.
- Take the `--force` offer out of the Stop block.

**Non-goals** (explicitly out of scope)
- shipgate-hud: no code, text or version change. Its hold names its own dialog and the
  user's `!`, not a Publish question.
- The fold, `status --json`, `position --json`, `go_answer` and `user_go`: no change. A 0.58.0
  test pins a lead stream's fold (`tests/test_journal_gates.py:1741-1759`), and the HUD reads
  it.
- ADR 0023 §15: a journal failure still lets the command run.
- A go recorded on a child from a gate word in a lead session (fork 2, option b).
- `--force` on `append`, rule C of the Stop gate, and the finding's suggested command.
- The lead rule in the flow skill (#150), the publish go's end (#58), the commit go's scope
  (#106). No new hook event and no new kind of block.

## Users & stories

- As the user, I want a model's commit or push on a lead stream's branch held, so that an old
  go on the lead stream does not open it for good.
- As a lead session, I want a held command to name a step that works, so that I do not run a
  command that the journal refuses.
- As the user, I want my gate word in a lead session to land on no stream unless a request of
  that session names it, so that my go never sits on the lead stream.
- As the user, I want the digest printed before every Publish question, also when the session
  read only a hold text.
- As a session at the Stop block, I want the block to name the verify run and the waiver, so
  that I do not record a forced `task-done` that blocks again.

## Functional requirements

- **FR-001** — When the branch of the command's directory names a live lead stream, the
  command gate holds a model's commit, push and PR/MR creation, at both gates, whatever go
  rows that stream holds.
- **FR-002** — That hold's text names the lead stream and says that a lead stream takes no go
  request and no recorded go. It names the steps that work: run the command in the checkout
  of the work stream it belongs to, where that stream's go request works; ask the user before
  the checkout moves; the user's own `!` command. It prints no `go-requested` command and no
  Publish question. It ends with "Never record the go on their behalf." A subagent's hold adds
  the subagent sentence, as every hold does.
- **FR-003** — `authorize --json` answers that hold with the reason `lead-stream` and a
  `request_command` of null.
- **FR-004** — A branch that names a finished lead stream passes as any finished stream does
  (`not-live`). A branch with no stream passes (`no-stream`). Both as in 0.59.0.
- **FR-005** — In a session whose driven stream (ADR 0023 §9) is a lead stream, a reply that
  matches no open request of that session and is a gate word records no row on any stream. A
  gate word is a typed `commit`, `publish` or `push`, or a click on the gate word under a
  gate header.
- **FR-006** — The recorder's context line for FR-005 says that the lead stream takes no go
  and that nothing was recorded. It names the lead's child streams that hold an open go
  request at that gate, from any session: at most 5, each with its request seq and a printed
  `go-requested` command for this session, then "and N more" past 5. For the `publish` gate it
  names the digest step. With no such child, it says so and prints the lead's handoff command.
- **FR-007** — These replies keep the rules of 0.59.0: a reply in a session with an open
  request of its own (ADR 0023 §4); a gate word in a session that drives a work stream (§9); a
  general word with no open request.
- **FR-008** — The lead mark never makes the command gate pass and never adds a go row. With
  a planted mark, a held command stays held, and a reply writes the same rows or fewer.
- **FR-009** — Every text that holds or refuses a publish names the digest step before the
  Publish question, in one shared clause: the command gate's hold (both branches), the
  command gate's fallback hold, the forgery net's tail, the `mr-opened` refusal and the
  retired read-go refusal. A journal text prints the stream's own digest command; a hook text
  names it generically.
- **FR-010** — The Stop block's detail line for a ticked box with no `task-done` and no
  passing `verify-run` says to run the verify, then append the `verify-run` and the
  `task-done` in one batch, and names the `gate-waived` waiver printed below. It offers no
  `--force`. The handoff's line for ticked boxes uses the same steps.
- **FR-011** — In a project with no journal, each hook writes nothing, prints nothing and
  exits 0, as in 0.59.0.
- **FR-012** — The README, the CHANGELOG and an amendment of ADR 0053 state the new rules.
  shipgate's version is 0.60.0, in `plugin.json` and in the marketplace entry.
- **FR-013** — The recorder writes no row for a go request on a lead stream: a forced one, or
  one from before the mark. A reply neither answers nor witnesses it, so no go row lands on a
  lead stream from the recorder.
- **FR-014** — A gate word records a go on the driven stream (ADR 0023 §9) only when the
  session holds no open request on any live stream, a lead stream included, as in 0.59.0.
  When every open request of the session sits on a lead stream (FR-013), a reply plans no
  row: a gate word prints the line of FR-006 for the lead stream of the newest such request
  at that gate (else the newest one), and any other reply prints nothing. So the rows a
  reply plans are always a subset of the rows 0.59.0 plans for it. (Found in the build: with
  FR-013 alone, a mark planted on the stream of the session's only request moved the go to
  the driven stream, a stream with no request. The lead ruled this rule, 2026-12-12.)

## Success criteria

- **SC-001** — On a journal whose live lead stream holds a user's publish go,
  `authorize --gate commit` and `authorize --gate publish` for its branch each answer
  `hold`, reason `lead-stream`, `request_command` null. The hook denies `git commit`,
  `git push` and `gh pr create` on that branch with a text that holds no `go-requested`.
- **SC-002** — For each fixture of the command-gate tests, adding a lead mark (either form,
  forced or not) never turns a `hold` into a `pass`.
- **SC-003** — In a lead session with no open request of its own, a typed `publish` and a
  `Publish` click each write 0 rows. With 1, 5 and 6 children that hold an open publish
  request, the context line names 1, 5 and 5 of them, the last with "and 1 more", each with
  its request seq and a `go-requested` command.
- **SC-004** — A planted mark plus a `brief-sent` that names a stream with an open request
  gives no go row on any stream from a gate word. A forced `go-requested` on a lead stream,
  then a typed `publish` in its session, gives 0 rows on the lead stream.
- **SC-010** — Session A drives work stream X and holds an open publish request on stream W.
  After a lead mark is planted on W, a typed `publish`, `push` or `commit` and a `Publish`
  click each plan 0 rows on any stream. (0.59.0 plans one go on W; the design without
  FR-014 plans one go on X.)
- **SC-005** — Every test of 0.58.0 and 0.59.0 stays green, the pins of the five texts and of
  the Stop detail included, or changes only with its text in this release.
- **SC-006** — Each of the five texts holds the shared clause's words; one test checks the
  hook's copy against the journal's.
- **SC-007** — The Stop detail and the handoff line contain "run the verify" and no
  `--force`; the Stop detail names `gate-waived`.
- **SC-008** — `journal.py authorize` and `journal.py reply` start in the same time as on
  0.59.0: an A/B of two plugin copies shows a difference of medians within the spread of the
  two runs, or at most 5 ms.
- **SC-009** — The three shipgate suite parts and the astrolabe suite pass, and
  `claude plugin validate shipgate` passes.

## Constraints & assumptions

- The lead mark lifts no gate (ADR 0053 point 3). This release lets two readers read it,
  `authorize` and the reply plan, and only to hold or to record nothing. [source: issue
  #149; the lead brief]
- Only the recorder hook and the user record a go (ADR 0023). [source: ADR 0023 §11, A3]
- Hooks under `hooks/` run on every user's machine; the no-op path is a correctness
  requirement. [source: the root `CLAUDE.md`]
- The hooks call `journal.py authorize` and `journal.py reply`, which already fold every
  stream with its `kind`. The hook scripts gain no read. [source: `hooks/pre_tool_use.py:1760-1765`,
  `hooks/reply.py:233-236`, `scripts/_journal/reply.py:60-70`]
- On `/usr/bin/python3` (3.9), 7 `pre_tool_use` tests of `test_hooks.py` fail on a clean
  `main` (#144). [source: the lead brief]

## Assumptions (executive)

- [behaviour] [source: fork 1 answer, seq 7348] What does the command gate do on a branch that names a live lead stream? → it holds commit and publish always, reason `lead-stream`, whatever go rows the stream holds — the standing go of seq 5445 closes, and the mark only adds a hold
- [behaviour] [source: fork 2 answer, seq 7349] What does a gate word with no open request of its own record in a lead session? → nothing; the line names up to 5 children with an open request and prints the request command for each — the mark only removes a recording
- [behaviour] [source: issue #149, item 2: "the go belongs to a child stream, never to the lead stream"] Does the recorder answer a go request that sits on a lead stream (forced, or from before the mark)? → no, it leaves such a request out: no go and no witness on a lead stream — `--force` skips the refusal of a go request there, so the plan must not trust that refusal
- [behaviour] [source: ADR 0023 §15; scripts/_journal/reply.py:358-366] Does a finished lead stream's branch hold? → no, it passes as `not-live`, as any finished stream — FR-001 adds a hold on live streams only
- [behaviour] [source: finding 3 above; scripts/_journal/reply.py:197-213] Does item 2 cover a click under a gate header too, not only a typed word? → yes — seq 5445 was a click, and §9 reads both the same way
- [behaviour] [source: scripts/_journal/reply.py:146, a gate word matches requests at its own gate] Which child requests does the line of FR-006 name for a typed `commit`? → open requests at the `commit` gate only, as a gate word matches today — one rule for both lists
- [behaviour] [source: scripts/_journal/lead.py:109-121] Which streams are the lead's children for FR-006, and in which order? → `lead_children`: the `brief-sent` streams, then the `report_to` fallback, in that reader's order — the same list as the lead handoff (ADR 0055)
- [behaviour] [no source found in the issue, ADR 0053 to 0056 and the forks] What does the line of FR-006 print with no child that holds an open request? → it says so and prints the lead's handoff command, which lists the children — a step that works, with no stream to guess; the lead kept it (seq 7391), so the digest still lists it for the user
- [behaviour] [source: issue #149 comment, "every text that holds or refuses a publish"] Does the witness branch of the command gate's hold get the digest clause, and the recorder's line after a witness? → the hold's witness branch yes; the recorder's line after a witness no — that line holds no command, and the digest came before the first question
- [behaviour] [source: issue #149 comment, item 4, smallest fix] What does the Stop detail say for an unverified ticked box? → "run the verify, then append the verify-run (outcome=pass) and the task-done in one batch; if the box is not warranted, record the gate-waived waiver printed below" — the steps that clear the block
- [data] [source: fork 1 answer, the forks file] What does `authorize --json` print for the new hold? → `verdict: hold`, `reason: lead-stream`, `request_command: null` — the README's reason list gains one value
- [technical] [source: fork 4 ruling, seq 7309] Where does the shared digest clause live? → one function in `scripts/_journal/plugin.py`; the hook keeps a generic copy, and a test pins both to the same words — the hook imports no journal module
- [technical] [source: ADR 0023 A7; `journal.py digest --help`] What digest command does a journal text print? → the absolute `journal.py --db <db> digest --stream=<stream>` that `_journal_command` builds — a session with no skill loaded never searches the disk
- [technical] [source: fork 3 ruling, seq 7308; scripts/_journal/__init__.py layer order] How do `authorize` and the reply plan read the mark? → `entry["kind"]` of the fold they hold, and `lead_children` from `.lead`, imported at top level since `status` imports it earlier — no query, process or hook read is added
- [technical] [source: the lead brief] How do the hook tests run on `/usr/bin/python3`? → a baseline run on a clean copy first, recorded as its own verify-run beside a deviation that names #144 — 7 known failures must not hide a new one

## Open questions

None.
