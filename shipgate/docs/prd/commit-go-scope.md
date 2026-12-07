---
type: prd
title: "PRD: One commit go per build"
created: 2026-12-06
updated: 2026-12-07
tags:
  - prd
  - shipgate
  - hooks
status: clarified
issue: "#106 (https://github.com/worm2fed/pandora/issues/106); tracked in #37"
worklog: "./commit-go-scope.worklog.md"
related:
  - ./approval-path.md
  - ../adr/0023-the-users-go-is-recorded-where-the-user-answers.md
  - ../adr/0009-the-journal-computes-the-hud-position.md
  - ../adr/0010-a-user-row-records-its-writing-session.md
---

# PRD: One commit go per build

> A setting `commit_go: task | build`, default `task`. With `build`, one commit go that the
> user gives during implement covers every commit of the build, until the stream leaves
> implement. The publish go does not change. The model still records no go.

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

## Goals & non-goals

**Goals**
- A user who opts in answers one commit question per build, and the question names the
  plan's commit groups.
- A user who does not opt in sees no change.
- The publish go, the forgery net and the rule that only the user records a go stay as
  they are.

**Non-goals**
- A publish go that stays in force longer. The push is the outward step, and #58 wants a
  publish go to end sooner.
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
- As a maintainer, I want the scope of each go recorded on the go's row, so that a retro can
  see what one answer covered.

## Functional requirements

- **FR-001** — A setting `commit_go` takes `task` or `build`. The default is `task`. The
  project file and the user file can set it. `journal.py config` reports a value outside
  the set as it reports any bad setting.
- **FR-002** — With `task`, a commit go lasts as today: until the stream's next `task-done`.
  While it is in force, the flow asks no new commit go (the text rule, shipped in 0.54.0).
  No row gains a key, and the answers do not change.
- **FR-003** — With `build`, a commit go that the user gives while the stream is in
  implement is a build-scope go. It covers every commit on that stream until an end of
  FR-004. A `task-done` does not end it.
- **FR-004** — The first later row of the stream that is one of these ends a build-scope go:
  - a `phase-entered` of a phase other than implement. An implied row counts, so any
    `review-verdict`, `design-committed`, `design-queued`, `clarify-passed` and
    `capture-done` ends it.
  - a scope change: a `deviation` of kind `scope` (trimmed, any case).
  - a `flow-suspended`, `flow-completed` or `flow-abandoned`.

  A return to implement does not bring the go back.
- **FR-005** — A commit go that the user gives outside implement is a task-scope go,
  whatever the setting.
- **FR-006** — The publish go does not change under either value. It ends at the next
  `task-done`, and it satisfies the commit gate only until then.
- **FR-007** — The scope is fixed when the go is recorded, and the go's row records it. A
  later change of the setting or of the phase does not change an existing go. The journal
  owns the key: a caller's `scope` at the commit or publish gate is dropped under both
  values.
- **FR-008** — The model records no go, as before. No new event and no new field that the
  model writes give a go its scope. The forgery net does not change.
- **FR-009** — When the command gate holds a commit in implement under `build`, its text
  says that one go covers the build's commits, and it asks for a question that names the
  plan's commit groups. When a build-scope go has ended, the text names the row that ended
  it. A witness older than the newest go at the gate asks for no confirming question.
- **FR-010** — On a live stream, `status --json` and `position --json` give the same commit
  answer as the command gate. shipgate-hud reads only `publish` and needs no change.
- **FR-011** — With `build`, the flow asks the commit go once, at the build's first commit:
  the build-scope form of the text rule of FR-002.
  The question names the plan's commit groups ("Commit C1 to C7 as the plan lists them?"),
  or the task ids of each commit when the plan names no groups. The flow records a scope
  change when the plan's tasks or files change after the go. The flow texts state when a
  go ends under both values.
- **FR-012** — The status brief's settings line shows `commit_go` and its source.
- **FR-013** — The rule is the same in `ask` and `executive` mode.
- **FR-014** — A go on one stream never authorizes a commit on another stream, as today
  (ADR 0023 §14).
- **FR-015** — Where the command gate does nothing today, it still does nothing: no
  sidecar, no live stream, `enforce.command_gate: false`, a journal that fails (ADR 0023
  §15). A command that is not gated reads no file.

## Success criteria

- **SC-001** — In a live executive build with `commit_go: build` and a plan of four commit
  groups, the user sees one commit dialog and one publish dialog. After a `not-ready`
  verdict, the next commit is held.
- **SC-002** — With the default, every go test of today passes unchanged, and a go row
  gets no new key.
- **SC-003** — A test holds the next commit at each end that FR-004 names, and a test
  passes it after a `task-done`. For the two terminal ends, the stream is revived first:
  the command gate passes a finished stream anyway (ADR 0023 §15).
- **SC-004** — The forgery-net suite passes unchanged.
- **SC-005** — For each live test stream, `status --json`'s `go.commit` matches
  `authorize`.
- **SC-006** — The full built-in `/security-review` on the commit leaves no finding open,
  and the publish of the release asks the separate merge question.

## Constraints & assumptions

- The implementation is parked until the December gate review (about 2026-12-22). It runs
  together with #58, which changes when a publish go ends, in the same helper. The parking
  binds the start of the implementation, not its content.
- This is a change to the hook contract: the extra escalation of this repo's config, and
  the full security review (fork 5).
- The scripts stay Python 3.9 compatible. Tests follow the root `CLAUDE.md` (the sandbox
  first, the nested layout for the project root).
- The threat model of ADR 0015 and ADR 0023 stands: a net against a flow that forges the go
  through its tools, no defence against deliberate circumvention.

## Rulings

The user answered four forks in one dialog on 2026-12-06. The lead relayed the answers and
made two rulings, which the user can veto. The journal records each as a `gate-decision`.

1. **Fork 1, the scope** — the user: a setting `commit_go: task | build`, default `task`.
   With `build`, one go covers the build, and the question names the plan's groups.
2. **Fork 2, the end** — the user: the stream leaves implement, or a deviation of kind
   `scope`. A go given outside implement stays task-scope. No end at a new session, no time
   limit, no file-path check.
3. **Fork 3, the publish go** — the lead: unchanged.
4. **Fork 4, the modes** — the user: the same rule in both modes. The setting is the opt-in.
5. **Fork 5, the proof** — the lead: tests first, the full built-in `/security-review` with
   the separate merge question, one live build in a scratch project, no eval, 0 USD.
6. **Fork 6, the timing** — the user: design now; the implementation waits for the
   December gate review and runs together with #58.

## Assumptions (executive)

- [data] [source: ADR 0009; `approval.py:37-56`] Where is the scope decided? → The
  journal stamps it on the go's row when the row is appended, and the go rule reads the
  row. — The fold then stays a function of the events, so `status` and `position` agree
  with the gate with no settings read, and a later change of the setting widens no go.
- [data] [source: `append.py:179-185` (`recorded_by`)] Who writes the key? → The journal,
  as an owned key: it drops a caller's value on every row at the commit and publish gates. —
  The precedent of ADR 0010.
- [behaviour] [source: `settings.schema.json` `clarify_confirm`] The setting's form? → A
  top-level enum with `x-scope: any`. A bad value counts as `task` for the stamp and never
  refuses a go row. — A refused go row would lose the user's answer, and `task` is the
  narrower value.
- [behaviour] [source: `settings.py:113`] Does the flow learn the setting from the brief? →
  Yes: the settings line adds `commit_go`. — The flow then needs no extra call before it
  asks.
- [technical] [source: `pre_tool_use.py:1726-1781`] Does the hook change? → No. The command
  gate asks `journal.py authorize`, and the rule and the hold text live in the journal. —
  The lexer and the forgery net stay as they are.
- [behaviour] [source: fork 2, gate-decision seq 5954] Does a suspended or finished stream
  end a build-scope go? → Yes: it has left implement too. — A reading of fork 2; it is no
  end at a new session.
- [behaviour] [source: the 8 `scope` deviations of this repo's journal, which mean other
  things] When does the flow record a scope change? → When the plan's tasks or files change
  after the go. — The flow text defines the kind, so the end is neither dead nor accidental.
- [behaviour] [source: `worklog-template.md`, which defines no commit groups] What does the
  question name when the plan names no commit groups? → The task ids of each commit. — The
  user's ruling names the plan's groups, and a plan does not always have them.
- [technical] [source: `reply.py:307-320` `_waiting_witness`] Can an old witness hide the
  text of an ended build-scope go? → No: a witness counts only when it is newer than the
  newest go at its gate. — Under `task` this changes nothing, because such a go is in force
  until the next `task-done`.

## Notes

- 2026-12-07 — The text rule of FR-002 shipped in 0.54.0, ahead of the build. In three
  production journals, 55 of 96 commit gos (57%) were asked while an earlier go was still in
  force, with no `task-done` between; the text rule removes those asks, with no change to the
  contract. The build-scope go would remove at most 21 more (22%). It waits for the December
  gate review, which decides on two weeks of counts after the text rule.

## Open questions

None.
