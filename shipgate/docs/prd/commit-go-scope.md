---
type: prd
title: "PRD: One commit go per build"
created: 2026-12-06
updated: 2026-12-24
tags:
  - prd
  - shipgate
  - hooks
status: clarified
issue: "#106 (https://github.com/worm2fed/pandora/issues/106); tracked in #37"
worklog: "./commit-go-scope.worklog.md"
related:
  - ./approval-path.md
  - ./briefed-pass-hold.md
  - ../adr/0023-the-users-go-is-recorded-where-the-user-answers.md
  - ../adr/0009-the-journal-computes-the-hud-position.md
  - ../adr/0010-a-user-row-records-its-writing-session.md
---

# PRD: One commit go per build

> A setting `commit_go: commit | task | build`, default `task`. With `build`, one commit go
> that the user gives during implement covers every commit of the build, until the stream
> leaves implement. While a commit go is in force, the journal refuses a new commit go
> request and says "commit now", so no second dialog opens. With `commit`, the journal takes
> every request. A go also ends with its work: when the stream is suspended, finished or
> started again, and when the user's reply is no go. The model still records no go.

## Problem

A commit go lasts until the stream's next `task-done` (ADR 0023 §1). A build that commits
its groups as it goes therefore asks the user once per group.

In a production project (`autonomy: executive`), one stream's build planned seven commits
in four groups. It opened four commit dialogs in about two hours. The user answered
"commit" four times, and no answer changed the plan. The user's words: a stream "asks me a
lot".

The measurement on this repo's journal (2026-12-06, read-only; the worklog's
**Measurement** section holds every count):

- 50 go requests: 48 publish, 2 commit. This repo's flows ask one Publish go at the end of
  the build, and that go covers the commit, the push and the PR. The per-group pattern does
  not occur here, so the production report is the only data point for its cost.
- 2 of 50 answers were not the gate word. 1 of 50 changed the plan, at the publish gate. 0
  of 2 commit answers changed anything.
- The median wait for an answer is 2.3 minutes. The 75th percentile is 38.9 minutes and the
  longest is 14.6 hours. Each ask can stop a build while the user is away.

Today's rule already lets one go cover every commit until the next `task-done`, with no
limit on the count. The four dialogs come from the timing: each group committed right after
its own `task-done` batch, and that `task-done` ended the previous go.

**The second cause: a go asked while one is in force.** The recount of 2026-12-24 covers
three production journals from 2026-12-08 to 2026-12-22. It has 29 consecutive pairs of
commit gos:

- 17 pairs (59%) have no `task-done` between them. The first go was still in force, and the
  command gate would have passed the commit with no new go.
- 12 pairs (41%) follow a `task-done` that ended the first go. The build-scope go removes
  these.

The text rule of 0.54.0 was written for the first case. The share was 57% before it (55 of
96) and 59% after it. So a rule in text does not change it, and the journal must give the
answer. The flow's first step of an ask is `append --type go-requested`, and that append
reads no go today.

Correction (2026-12-26): the two shares above use different units. The 57% is 55 of 96 commit
gos; the 59% is 17 of 29 pairs. 20 of the 96 gos are the first go of their stream and are in no
pair, so on pairs the share was 72% (55 of 76) before the text rule and 59% (17 of 29) after it.
Chance can explain that fall (one-sided Fisher p 0.13). So the data does not show that the rule
changed nothing, and it does not prove an effect. The decision to build stands on its own
trigger: 3 streams with 3 or more commit gos, against a bar of 2. The base of SC-010 (17 of 29
pairs) is right.

**The third cause: a go outlives its work.** Today only a `task-done` ends a go. A publish go
can therefore stay in force after its PR has merged, and it opens commits too. The command
gate then passes a later commit and push that nobody approved. The stream of this issue is a
live case: its publish go of 2026-12-07 covered a docs PR that has merged. The counts from
this repo's journal and git (the worklog's **Measurement**, round 3):

- 107 past branch commits were made under a go. An end at `flow-suspended`, `flow-completed`
  or `flow-abandoned` would have held 0 of them.
- An end at `mr-opened` would have held 2. Both were a merge of main into an open PR.
- In three production journals, one project has several repositories. 11 of its 27 PR streams
  have MRs in 2 or more repositories, and 10 of them open two repositories in one go window. An
  end at `mr-opened` would ask those streams again for each later repository. The other two
  journals have no such stream.

## Goals & non-goals

**Goals**
- A user who opts in to `build` answers one commit question per build, and the question
  names the plan's commit groups.
- With every value but `commit`, no commit question opens while a commit go that covers as
  much is in force (FR-019).
- A user who wants a go for each commit can say so with a setting.
- A go opens nothing after its work is parked, finished or declined.
- The forgery net and the rule that only the user records a go stay as they are.

**Non-goals**
- A publish go that stays in force longer. The push is the outward step, and since 0.61.0
  (#58) a push can also wait for the built-in security review.
- An answer to a publish request (FR-021 gives the reasons).
- A hook that refuses a question with the header `Commit`. It is the next step to offer to
  the user when SC-010 fails.
- An end that the hook reads from the forge or from git, such as the merge itself. The hook
  makes no network call, and git does not show a squash merge. The close-out records an
  observed merge as `flow-completed`.
- An end for a ready verdict (**Known limits**).
- A command gate that enforces a go per commit. The gate cannot count the commits of a go.
- A check of the committed files against the worklog's task paths. The command gate sees
  the command line before a `git add` on the same line runs, so it cannot know the commit's
  files.
- A time limit, or an end at a new session.
- A change of the default. Whether `build` ever becomes the default for executive mode
  needs counts from production journals.

## Users & stories

- As a user in executive mode, I want to approve a build's planned commits once, so that a
  build does not stop at each commit group to wait for me.
- As a user who reviews each group, I want today's rule to stay the default, so that
  nothing commits more than I approved.
- As a user who gave a commit go, I want the flow to use it until it ends, so that I do not
  answer the same question again.
- As a user who approves each commit, I want one setting for it, so that no rule of the
  plugin overrides mine.
- As a maintainer, I want the scope of each go recorded on the go's row, so that a retro can
  see what one answer covered.

## Functional requirements

- **FR-001** — A setting `commit_go` takes `commit`, `task` or `build`. The default is
  `task`. FR-016 defines `commit`. The project file and the user file can set it.
  `journal.py config` reports a value outside the set as it reports any bad setting.
- **FR-002** — With `task`, a commit go lasts as today: until the stream's next `task-done`.
  While it is in force, the flow asks no new commit go (the text rule, shipped in 0.54.0).
  No row gains a key. FR-025 and FR-027 add earlier ends, under every value. The in-force
  refusal (FR-017) now enforces the text rule.
- **FR-003** — With `build`, a commit go that the user gives while the stream is in
  implement is a build-scope go. It covers every commit on that stream until an end of
  FR-004. A `task-done` does not end it.
- **FR-004** — The first later row of the stream that is one of these ends a build-scope go:
  - a `phase-entered` of a phase other than implement. An implied row counts, so any
    `review-verdict`, `design-committed`, `design-queued`, `clarify-passed` and
    `capture-done` ends it.
  - a scope change: a `deviation` of kind `scope` or `plan-change` (trimmed, any case).
  - an end of FR-025 or FR-027, except the `task-done`.

  A return to implement does not bring the go back.
- **FR-005** — A commit go that the user gives outside implement is a task-scope go,
  whatever the setting.
- **FR-006** — No value of the setting changes the publish go. It ends as FR-025 and FR-027
  say, and it satisfies the commit gate only until then. A push can also wait for the
  built-in security review (the briefed-pass hold of 0.61.0). This PRD does not change that
  hold.
- **FR-007** — The scope is fixed when the go is recorded, and the go's row records it. A
  later change of the setting or of the phase does not change an existing go. The journal
  owns the key: a caller's `scope` at the commit or publish gate is dropped under every
  value.
- **FR-008** — The model records no go, as before. No new event and no new field that the
  model writes give a go its scope. The forgery net does not change.
- **FR-009** — When the command gate holds a commit in implement under `build`, its text
  says that one go covers the build's commits, and it asks for a question that names the
  plan's commit groups. FR-030 says how the text names a go that has ended. A witness asks
  for a confirming question only when it is newer than every go that satisfies the gate, and
  not older than the row that ended the newest of them. The second bound is from the build. It
  changes the text only: the gate holds in both cases.
- **FR-010** — On a live stream, `status --json` and `position --json` give the same commit
  answer as the command gate. A lead stream is the exception: the gate holds there before it
  reads a go (ADR 0053, amendment A1). shipgate-hud reads only `publish`, whose shape does not
  change.
- **FR-011** — With `build`, the flow asks the commit go once, at the build's first commit:
  the build-scope form of the text rule of FR-002.
  The question names the plan's commit groups ("Commit C1 to C7 as the plan lists them?"),
  or the task ids of each commit when the plan names no groups. The flow records a scope
  change when the plan's tasks or files change after the go. The flow texts state when a
  go ends under `task` and under `build`.
- **FR-012** — The status brief's settings line shows `commit_go` and its source.
- **FR-013** — The rule is the same in `ask` and `executive` mode.
- **FR-014** — A go on one stream never authorizes a commit on another stream, as today
  (ADR 0023 §14). A lead stream takes no go, so no build-scope go opens a command there.
- **FR-015** — Where the command gate does nothing today, it still does nothing: no
  sidecar, no live stream, `enforce.command_gate: false`, a journal that fails (ADR 0023
  §15). A command that is not gated reads no file. No hook script changes (FR-029).
  *Corrected 2026-12-24:* in a journaled project a command that is not gated loads the hook's own
  modules, as in 0.62.0. It reads no project file and no settings file, and starts no process. A
  branch with no stream needs one `authorize` run.
- **FR-016** — With `commit`, the flow asks the user before each commit. The journal takes
  every commit go request, also while a go is in force. The go itself lasts as with `task`:
  the command gate cannot count commits, so it does not enforce the value.
- **FR-017** — With `task` or `build`, the journal refuses a commit go request while a commit
  go is in force (the **in-force refusal**). It writes no row, leaves no open request and no
  marker file, and exits 4. The text:
  - names the go: its seq, its time and its question;
  - says when the go ends;
  - says to commit now and to ask the user nothing;
  - tells a session that asks for another session's stream to pass that on;
  - names `commit_go: commit` for a user who wants a go for each commit, and says that only
    the user sets it.
- **FR-018** — The in-force refusal reads the rule of the command gate (FR-028). A commit go
  that opens the commit gate refuses a request. A publish go never does, although it can open
  the commit gate. On a lead stream no go does. FR-019 is an exception. In every other case the
  journal takes the request, as today.
- **FR-019** — With `build`, the journal takes a request whose go would cover more than the
  go in force. So in implement a task-scope go refuses no request.
- **FR-020** — `--force` does not waive the in-force refusal, and the text says so.
- **FR-021** — The publish gate has no in-force refusal, for three reasons:
  - The two publish requests of this repo's journal that came under a publish go (2 of 82)
    each followed an `mr-opened` and a new verdict. They were new publishes, so a refusal
    would have been wrong both times.
  - The publish question carries the digest, and the digest is what the user approves.
  - A push can be held while the go is in force (0.61.0), so "publish now" could be false.
- **FR-022** — The flow has one path. It records the go request first, on its own, and reads
  the answer before it opens a question. When the request lands, it asks. When the in-force
  refusal answers, it commits and asks nothing. The texts no longer tell the flow to check
  `position --json` first. *Added 2026-12-24, in the build:* with `task` and
  `build`, while the user's publish go is in force, a commit needs no go request, because the
  publish go covers it (ADR 0023 §1). A publish go is in force when `go.publish.kind` is
  `authorized` in `journal.py position --json`, which reads the rule of FR-028. With `commit`
  the flow asks all the same (FR-016).
- **FR-023** — The README and the changelog entry say plainly: until `commit_go: commit` is
  set, the in-force refusal wins over an instruction in words that asks for a go per commit.
- **FR-024** — The in-force refusal never refuses a request that the user needs. Wherever it
  refuses, the command gate passes the commit. Wherever the command gate holds a commit for
  want of a go, the journal takes the request that the hold prints.
- **FR-025** — These rows end every go of the stream, for the commit and for the push: a
  `task-done` (not for a build-scope go), a `flow-suspended`, a `flow-completed`, a
  `flow-abandoned`, and a new `flow-started`. So a stream that is revived or created again
  asks at its first commit and at its first push.
- **FR-026** — An `mr-opened` ends no go. One go covers every repository that a stream spans:
  after the first MR/PR opens, a commit and a push in the next repository still pass. A commit
  go request after an `mr-opened`, while a commit go is in force, gets the in-force refusal, and
  the command gate passes the commit.
- **FR-027** — A reply that is no go ends an older go, when the question came after that go. The
  witness names its go request, and that request is newer than the go. Such a witness at the
  commit gate ends the go, a publish go included, for the commit and for the push. At the publish
  gate it ends a publish go and leaves a commit go. So a go is in force or ended as a whole. A
  reply to a question from before the go ends nothing: the user's approval is then the newer
  word. The user's next exact go opens the gate again. In plain words: after a "no" to a commit
  question, the push asks again too.
- **FR-028** — One rule says when a go ends. The command gate, `status`, `position`, the
  digest, `mr-opened` and the in-force refusal all read it. So `mr-opened` is refused when the
  only go has ended and no ready verdict stands. Its refusal names the ended go and the row
  that ended it, as FR-030 says for the hold.
- **FR-029** — No hook script changes. A publish go that opens the push also opens the commit.
  So the hook's one question per directory, for the strongest gate, stays right for a line that
  commits and pushes.
- **FR-030** — When the newest go for a gate ended at a row other than a `task-done`, the hold
  names the go and that row. Three cases keep today's text: no go at all, a `task-done` after
  the row that ended the go, and a reply that waits for its confirming question. *Corrected
  2026-12-24:* the text of a waiting reply says "holds no go in force", because that reply can
  itself have ended a go.
- **FR-031** — The skills, the README, the glossary, and shipgate-hud's dialog text and README
  say when a go ends. The README and the changelog entry say plainly that a reply to a later
  question ends the older go when it is not an exact go, also a reply about something else. They
  also say that after a "no" to a commit question the push asks again too.

## Success criteria

- **SC-001** — In a live executive build with `commit_go: build` and a plan of four commit
  groups, the user sees one commit dialog and one publish dialog. After a `not-ready`
  verdict, the next commit is held.
- **SC-002** — With the default, every go test of today passes unchanged, and a go row
  gets no new key. *Corrected 2026-12-24:* the in-force refusal changes the default, so 3
  tests that ask twice with no `task-done` between them each gain one `task-done` row. Their
  assertions do not change. Every other go test passes unchanged. The earlier ends of FR-025
  and FR-027 break no other test (a probe, see the worklog).
- **SC-003** — A test holds the next commit at each end that FR-004 names, and a test
  passes it after a `task-done`. For the two terminal ends, the stream is revived first:
  the command gate passes a finished stream anyway (ADR 0023 §15).
- **SC-004** — The forgery-net suite passes unchanged.
- **SC-005** — For each live test stream, `status --json`'s `go.commit` matches
  `authorize`.
- **SC-006** — The full built-in `/security-review` on the commit leaves no finding open,
  and the publish of the release asks the separate merge question.
- **SC-007** — In a live build with the default and three commit groups inside one
  `task-done` window, the user sees one commit dialog.
- **SC-008** — After an in-force refusal, the stream has the same rows as before, no open
  request and no marker file. The user's next "yes" records no go for it.
- **SC-009** — A test over every row sequence of a fixed length finds no case where the
  journal refuses a request and the command gate holds the commit.
- **SC-010** — The measure after release: `journal.py retro` prints the commit go pairs and
  the pairs with no `task-done` between them. The base is 17 of 29 (59%). Count the first two
  full weeks after the release reaches the production sessions, and leave out a journal that
  sets `commit_go: commit`. The bar is at most 3 such pairs, or at most 10% when there are
  more than 30 pairs. Check each counted pair by hand first: a pair that FR-018 or FR-019
  allows does not count against the bar. Above the bar, the hook on a `Commit` question is
  offered to the user.
- **SC-011** — With `commit`, the journal takes a commit go request in every state in which
  it takes one today.
- **SC-012** — The new ends only narrow what passes. A test over every row sequence of a
  fixed length, with no build-scope go, finds no case where a commit, a push or an
  `mr-opened` passes that 0.61.2 would hold. The release widens the gate in one place only: a
  build-scope go at the commit gate, under `commit_go: build`.
- **SC-013** — After an `mr-opened` under a publish go, a commit, a push, and a line that does
  both pass, also in a second repository of the same stream. After a commit request that the
  user declined, all three are held, with an older publish go too.
- **SC-014** — After each of `flow-suspended`, `flow-completed`, `flow-abandoned` and a new
  `flow-started`, a revived stream's first commit and first push are held.
- **SC-015** — The release changes no file under `shipgate/hooks/`. So the no-op path of every
  hook is that of 0.62.0.

## Constraints & assumptions

- The implementation was parked until the December gate review. The review decided the build
  on 2026-12-24: both the build-scope go and the in-force refusal, in one release. #58 shipped
  on its own in 0.61.0. It changed no go: it added a hold on the publish.
- This is a change to the hook contract: the extra escalation of this repo's config, and
  the full security review (fork 5).
- The scripts stay Python 3.9 compatible. Tests follow the root `CLAUDE.md` (the sandbox
  first, the nested layout for the project root).
- The threat model of ADR 0015 and ADR 0023 stands: a net against a flow that forges the go
  through its tools, no defence against deliberate circumvention.

**Known limits**, accepted:

- A ready verdict stays valid until the stream's next `task-done`, also on a revived stream.
  `publish` in `status --json`, `mr-opened` and shipgate-hud read it. The command gate does
  not, so the first push still asks.
- A reply about something else also ends an older go, when it answers a go request that came
  after that go. The flow then asks one more question.
- A new commit on an open PR with no `task-done` before it still passes on the older go, as
  today, and so does its push. A PR can also merge while its stream stays open. FR-025 closes the
  case that started this part: a suspended, finished or re-created stream.
- A stream that finishes by age, with no closing row, ends no go. A new `flow-started` does.
- Under `build`, the scope is fixed when the user answers, not when the flow asks (FR-003,
  FR-007). A question asked in design and answered after the stream entered implement gives a
  build-scope go. So does a setting that changes to `build` between the question and the answer.
  The push stays held in both cases.
- `journal.py import` gives the rows new seqs, and a witness keeps the old number of its go
  request. So after an import FR-027 can miss a reply that was no go, and the older go still
  passes, as in 0.62.0. Or it ends a go that is in force, and the flow asks once more. Only the
  user runs an import.
- When one branch name matches two live streams, the in-force refusal can name one stream and
  the command gate can ask about the other. The gate then holds and prints the right request.

## Rulings

The user answered four forks in one dialog on 2026-12-06. The lead relayed the answers and
made two rulings, which the user can veto. The journal records each as a `gate-decision`.

1. **Fork 1, the scope** — the user: a setting `commit_go: task | build`, default `task`.
   With `build`, one go covers the build, and the question names the plan's groups.
2. **Fork 2, the end** — the user: the stream leaves implement, or a deviation of kind
   `scope`. (The lead, 2026-12-24: also of kind `plan-change`.) A go given outside implement stays
   task-scope. No end at a new session, no time limit, no file-path check.
3. **Fork 3, the publish go** — the lead: unchanged.
4. **Fork 4, the modes** — the user: the same rule in both modes. The setting is the opt-in.
5. **Fork 5, the proof** — the lead: tests first, the full built-in `/security-review` with
   the separate merge question, one live build in a scratch project, no eval, 0 USD.
6. **Fork 6, the timing** — the user: design now; the implementation waits for the
   December gate review and runs together with #58.

The second round, 2026-12-24. The user answered F1 and F2, and the lead ruled the rest:

7. **F1, the answer to a request under a go in force** — the user: a refusal with exit 4. No
   hook on the `Commit` question now.
8. **F2, a user who wants a go for each commit** — the user: a third value, `commit`.
9. **F3, which go counts** — the lead: only a commit go whose work is open (FR-018).
   Extended the same day: a `flow-completed` and a `flow-abandoned` close a go too.
10. **F4, a narrower go under `build`** — the lead: the journal takes the request (FR-019).
11. **F5, `--force`** — the lead: it does not waive the refusal (FR-020).
12. **F6, the publish gate** — the lead: it stays out (FR-021).
13. **F7, the measure** — the lead: the pair count of `journal.py retro` (SC-010).
14. **F8, the text rule** — the lead: one path, the request first (FR-022). One release covers
    both parts.

The third round, 2026-12-24. The user folded "a publish go outlives its merged PR" into this
build, answered G1 and G4, and the lead ruled the rest:

15. **G1, what a go opens after the MR/PR is open** — the user: everything, as today (FR-026).
    The user first took "the push only". The count of streams that span two repositories changed
    the answer the same day.
16. **G2, which rows end every go** — the lead: FR-025. No forge call and no git call in the
    hook.
17. **G3, the commit go** — the lead: it follows the same list, and the gate and the refusal
    read one function (FR-028). `mr-opened` is not on the list, for the refusal either. This
    changes ruling 9.
18. **G4, a reply that is no go** — the user: it ends the older gos for that gate. The lead's
    ruling refines it: only a reply to a question that came after the go counts, and a "no" to a
    commit question also ends an older publish go for the push (FR-027).
19. **G5, a ready verdict on a revived stream** — the lead: unchanged, a known limit.

## Assumptions (executive)

- [data] [source: ADR 0009; `approval.py:40-57`] Where is the scope decided? → The
  journal stamps it on the go's row when the row is appended, and the go rule reads the
  row. — The fold then stays a function of the events, so `status` and `position` agree
  with the gate with no settings read, and a later change of the setting widens no go.
- [data] [source: `append.py:179-185` (`recorded_by`)] Who writes the key? → The journal,
  as an owned key: it drops a caller's value on every row at the commit and publish gates. —
  The precedent of ADR 0010.
- [behaviour] [source: `settings.schema.json` `clarify_confirm`] The setting's form? → A
  top-level enum with `x-scope: any`. A bad value counts as `task` everywhere, with one
  warning line, and never refuses a go row. — A refused go row would lose the user's answer,
  and `task` is narrower than `build`.
- [behaviour] [source: `settings.py:151` `STATUS_KEYS`] Does the flow learn the setting from
  the brief? → Yes: the settings line adds `commit_go`. — The flow then needs no extra call
  before it asks.
- [technical] [source: `pre_tool_use.py:1733-1790` `command_gate`] Does the hook change? → No.
  The command gate asks `journal.py authorize`, and the rule and the hold text live in the
  journal. — A go is in force or ended as a whole, so one question per directory is enough.
- [behaviour] [source: fork 2, gate-decision seq 5954] Does a suspended or finished stream
  end a build-scope go? → Yes: it has left implement too. — A reading of fork 2; it is no
  end at a new session.
- [behaviour] [source: the 8 `scope` deviations of this repo's journal, which mean other
  things] When does the flow record a scope change? → When the plan's tasks or files change
  after the go. — The flow text defines the kind, so the end is neither dead nor accidental.
- [behaviour] [source: `worklog-template.md`, which defines no commit groups] What does the
  question name when the plan names no commit groups? → The task ids of each commit. — The
  user's ruling names the plan's groups, and a plan does not always have them.
- [technical] [source: `reply.py:385-398` `_waiting_witness`] Can an old witness hide the
  text of an ended go? → No: a witness counts only when it is newer than every go that
  satisfies the gate, newer than the last row that ends every go, and not older than the row
  that ended the newest of those gos (FR-009). — The hold then names the
  row that ended the go, and a revived stream gets the first question, not a confirming one.
- [behaviour] [source: `project.py:107-118` `resolve_db`] Whose setting answers a request
  that a lead's session makes for another stream? → The settings file above the directory the
  command runs in, then the user's file, as for every setting. — A lead and its sessions work
  in one project, so they read one value.
- [technical] [source: `gates.py:597-610` `_validate_go_request`] Where does the refusal
  live? → In the check that a forced request also passes. — `--force` then waives nothing,
  and the refusal needs no hook change.
- [data] [source: `reply.py:315-326` `plan_reply`; the `reply-witnessed` shape] How does the rule
  know which question a reply answered? → By the witness's `request`, the seq of its go request.
  — The key is required on every witness, and the recorder's plan does not change.
- [behaviour] [source: Claude Code hooks reference, `PostToolUseFailure`] Does the model read
  the refusal? → Yes: a failed Bash call gives the model the exit code and the output. The
  docs do not say whether a question in the same message still opens, so the flow sends the
  request on its own (FR-022).

## Notes

- 2026-12-07 — The text rule of FR-002 shipped in 0.54.0, ahead of the build. In three
  production journals, 55 of 96 commit gos (57%) were asked while an earlier go was still in
  force, with no `task-done` between; the text rule removes those asks, with no change to the
  contract. The build-scope go would remove at most 21 more (22%). It waits for the December
  gate review, which decides on two weeks of counts after the text rule.
- 2026-12-24 — The gate review decided the build of both parts. The recount: 3 production
  streams asked 3 or more commit gos, against a bar of 2.
- 2026-12-24 — The stream of this issue is itself an example of an old go. Its publish go of
  2026-12-07 covered the docs PR of the first design round. That PR has merged, no `task-done`
  followed, and in 0.61.2 the go still satisfies the commit gate 17 days later. This is why
  FR-025 exists.

## Open questions

None.
