# Changelog

What changed in the **shipgate** plugin, newest first. Each entry links its issue and, for a
decision, its ADR: the story of the change is there. The long form of the entries up to 0.63.0 is in
[the changelog as of 0.63.0][old].

## 0.64.2 — 2027-01-02

In `ask` mode, the `design` skill writes no file before you answer its question. [#187]

**Upgrade**
- With no question tool, as in a `claude -p` run or a scheduled run, `design` in `ask` mode ends
  with its question and leaves no worklog. For an unattended design, set `autonomy: executive`.

**Changed**
- An approach that you name in the request is not your answer, even when `design` agrees with it.
  You get the question first. The ADRs and the worklog follow your answer.

**Fixed**
- `design` could write the worklog and an ADR before its question. The handoff then named the
  build as the next step, for a design that you had not agreed.

## 0.64.1 — 2026-12-31

A `shipgate.md` with odd lines no longer slows a session start or stops it. [#182]

**Fixed**
- A `shipgate.md` line with hundreds of spaces, or many `<!--` with no close, made the session start
  take seconds or lose its status brief. The parser now needs time in proportion to the file size.
  A file or a `Fix pattern` of some hundred KB can still take seconds.
- A `Fix pattern` with a huge repeat count, very deep nesting or two flags that clash made the
  session start say that the journal cannot be read. It is now a bad value, as any other bad regex.
- After a phase boundary, the hook reads the `handoff` setting only when a line can follow.

## 0.64.0 — 2026-12-26

A lead session gets one advice line when its context passes the `handoff` threshold. [#167],
[ADR 0022]

**Added**
- After a lead appends a `next-step`, one line suggests a fresh lead session, to you and to the
  model. It comes once per session start, and again for each 100k tokens more. It never blocks.
- `handoff: off` turns this line off too. A session that is no lead sees no change.
- Each line leaves a `handoff-advised` row in the journal: the session, the stream, the tokens and
  the threshold. An older shipgate still reads the journal, and its `doctor` names the new type.

**Fixed**
- When shipgate refuses a journal write that would record your go, its text names the gate word as
  the first option of the question. With another name, your click cost one more question.
- The `lead` skill says "the open lead stream", because the command it runs lists dormant streams
  too.

## 0.63.1 — 2026-12-26

A session can run independent tests at the same time and still cite an honest result. [#173],
[ADR 0033]

**Added**
- The `verify` skill gives one form for independent commands that run at the same time in one Bash
  call. The call exits 1 when any of them failed. One proving command still runs alone.

**Changed**
- A session no longer cites a call that ends with a bare `wait`, or with one `wait` for several ids:
  it can exit 0 when a command failed. The journal does not check this.
- With `orchestration.explore: workflow`, a session that a lead's brief started runs the explorer
  agents and records a `workflow-fallback` deviation.

**Fixed**
- When a session appends a passing `verify-run` after a ready verdict, it returns the stream to
  review. Before, the status said implement, and capture recorded the review as skipped.
- The refusal of `mr-opened` and the publish steps name `Publish` as the first option of the
  question. With another name, your click cost one more question.

## 0.63.0 — 2026-12-25

The flow asks for a commit go once, not before each commit, and a go ends with its work. [#106],
[ADR 0023]

**Upgrade**
- To be asked before each commit, set `commit_go: commit`. An instruction that asks for it in words
  only no longer works: until you set it, the journal refuses the second request.
- A go now also ends when the stream is suspended, finished or started again, and when you answer a
  later question at its gate with anything but an exact go, also about something else.
- After a "no" to a commit question, the push asks again too. A "no" to a publish question leaves a
  commit go in force.
- `mr-opened` is refused when the only go has ended and no ready verdict stands.

**Added**
- The setting `commit_go`: `task` (the default, one go until the next `task-done`), `build` (one go
  for all commits of a build) or `commit` (a go for each commit). For this setting, a settings file
  above 1 MB counts as `task`.
- With `commit_go: build`, a go that you give in implement does not end at a `task-done`. It ends
  when the stream leaves implement, so at any review verdict, or at a `deviation` of kind `scope` or
  `plan-change`.

**Changed**
- While a commit go is in force, a new commit `go-requested` is refused with exit 4, with `--force`
  too, and the flow commits with no question. With `commit_go: commit` no request is refused. With
  `build`, a request in implement still lands over a `task` go.
- With `commit_go: commit`, the flow asks before each commit, also while a publish go is in force.
  With `task` or `build`, a publish go covers the commit, and no commit request is needed.

**Fixed**
- The first option of the commit question is always `Commit`. A session could name it `Go`, and your
  click then cost one more question.

## 0.62.0 — 2026-12-24

The two experimental `journal.py links` commands are gone. [#113], [#133], [ADR 0046]

**Upgrade**
- `journal.py links uncovered` and `journal.py links export` no longer exist. A call to `journal.py
  links` fails with exit 2, as any unknown command does.

**Removed**
- `design` no longer writes an `Uncovered ids:` line in the worklog. Nothing reads the line in an
  old worklog. An id that no task can build still gets a Traceability line with the reason.

## 0.61.2 — 2026-12-15

A lead suggests a fresh session only when its own session is long, and the text of a security hold
names the right way out. [#58], [ADR 0056]

**Changed**
- A lead suggests a fresh lead session only when its context is past the `handoff` threshold, or
  when it was compacted. Before, it did so at each idle point. There it now records a `next-step`.
- When your project runs the review as a Workflow, a session that a lead's brief started still takes
  the `agents` path and records `workflow-fallback`, unless its brief says that you opted in to the
  `Workflow` tool.

**Fixed**
- When the built-in `/security-review` reported a false positive, the text of the `not-ready` hold
  led to a verdict that did not end the hold. It now says to give the new ready verdict the built-in
  run's `security_review` of kind `builtin`. The `mr-opened` refusal says the same.

## 0.61.1 — 2026-12-14

`journal.py config db` prints the absolute path of your journal. [#164], [ADR 0028]

**Upgrade**
- A line of `journal.py config` is now `key (source) = value`: the source comes first and the value
  last. Change a script that reads the old order.

**Added**
- The `db` line ends in `-> ` and the journal's absolute path. With no journal it ends in `-> no
  journal`. For a path with a space, a quote or another special character, it ends in `-> path not
  shown, see --json`.
- In `config --json`, the `db` entry gains `journal`: the absolute path, or null.

**Changed**
- The `verify` skill says to read raw rows with `journal.py log --json` or `export`, never with
  `sqlite3`. With a wrong path, `sqlite3` creates an empty database and reports no error.

**Fixed**
- A `db` value with a NUL no longer stops `config` with a traceback.

## 0.61.0 — 2026-12-14

After a briefed security pass, a publish waits until the built-in `/security-review` is on record.
Only you can waive a skipped built-in run. [#58], [ADR 0023], [ADR 0056]

**Upgrade**
- On a stream that holds a verdict with `security_review.kind: briefed`, your publish go alone no
  longer lets a push pass. The stream also needs a ready built-in verdict, not forced, since the
  last `task-done`. A stream with no briefed pass is not held.
- To end the hold, let the session commit, run the built-in `/security-review` on the commit, and
  record its verdict with `security_review` of kind `builtin`.
- To skip the built-in run, use the `!` command that the hold prints, or the dialog of shipgate-hud
  0.15.0. The waiver lasts until the next `task-done` and is no go. The model may not record it.
- No waiver ends the hold of a `not-ready` verdict. A fix round or a newer ready verdict, not
  forced, ends it. When the built-in run gave the `not-ready`, only a ready built-in run, not
  forced, ends it, also after the fix round.
- `mr-opened` is refused under a hold, with `--force` too. Your own `!` push passes under any hold,
  but `mr-opened` stays refused until the hold ends.
- With shipgate-hud older than 0.15.0, a held stream shows as one that lacks review. Its "Approve
  publishing" ends no hold.

**Changed**
- In `status --json` and `position --json`, `publish` is `{kind: held, reason}` for a stream that
  only such a hold stops. The reason is `not-ready`, `builtin-finding` or `security-review`.

**Fixed**
- A lead that records your close-out answer on a child, or ends the child, stays bound to its lead
  stream. A `gate-decision` at `close-out` or `security-review`, a `flow-completed` and a
  `flow-abandoned` bind no session.

## 0.60.0 — 2026-12-13

A lead session can no longer commit, push or open a PR on its lead stream's branch, and it records
no go there. [#149], [ADR 0053]

**Upgrade**
- On the branch of a live lead stream, the command gate holds every commit, push and PR creation of
  the model, whatever go is on record. Run the command in the checkout of its work stream, or run it
  yourself with `!`. A finished lead stream holds nothing.
- In a session that drives a lead stream, a typed `commit`, `publish` or `push`, or a click on that
  word, records nothing when the session has no open go request. A go request on the lead stream
  itself is never answered.

**Added**
- After such a word, the session gets the names of the lead's child streams that wait for that go,
  at most 5, each with its `go-requested` command. With no such child, it gets the lead's handoff
  command.

**Changed**
- Each text that holds or refuses a publish now tells the session to run the digest and print it as
  a message right before the Publish question.

**Fixed**
- For a ticked box with no `task-done` and no passing `verify-run`, the Stop block no longer offers
  a forced `task-done`, which it then blocked too. It says to run the verify, then to append both
  rows in one batch, and it names the `gate-waived` waiver.

## 0.59.2 — 2026-12-13

The run log no longer loses a row when two Bash hooks create its file at the same moment. [#144],
[ADR 0032]

**Fixed**
- On macOS, parallel Bash calls could lose a row at the start of a session's run log, or after the
  log rotated at 256 KB. A `verify-run` that cites the lost command then read as not observed. The
  hook now tries once more to open the file.

## 0.59.1 — 2026-12-12

A session that a lead started asks its lead, also where a skill names the question dialog. [#150]

**Changed**
- In a session that a lead's brief started, the lead rule overrides every `AskUserQuestion` that a
  skill names, in both autonomy modes. The commit and publish gos stay with you, and the lead asks
  you for them.

## 0.59.0 — 2026-12-11

The journal records which models a session used, and `journal.py retro` splits its counts by model.
[#142], [ADR 0051]

**Added**
- The `session-ended` row gains `models`: each model of the main thread with its count of responses.
  It holds at most 4 entries. With more models, the smallest ones sum into `other`.
- Only a public Claude model id of the family `opus`, `sonnet`, `haiku` or `fable` is stored. Every
  other value becomes `other`, and so does a new model family until a release adds it.
- The row also gains `plugin`: the shipgate version, or `"unknown"`.
- `journal.py retro` prints a `by model` block when a window has an event with a known model.
  `--json` adds `by_model` to each window, and it is `{}` when there is none. A recount of an old
  window gains only this key; every other count keeps its value.

## 0.58.0 — 2026-12-11

A session that runs other sessions can have a lead stream, with its own handoff and its own skill.
Nothing changes until a stream carries the lead mark. [#138], [ADR 0053], [ADR 0054], [ADR 0055],
[ADR 0056]

**Upgrade**
- To convert an existing lead stream, append one deviation on it: `journal.py append --stream <lead>
  --type deviation --data '{"kind":"lead-stream","note":"<why>"}'`. No row takes the mark back.

**Added**
- The skill `/shipgate:lead` holds the rules of a lead session. Only you can start it.
- `flow-started` takes an optional `kind: lead`. `append` refuses the mark on a stream with build
  evidence, such as a `task-done`, a `verify-run` or a `review-verdict`.
- Two events, on a lead stream only: `brief-sent` (the session a lead briefed) and `next-step` (what
  a stream waits for). `gate-decision` takes an optional `stream`. A blank `stream`, or a blank
  `note` of `next-step`, is refused, with `--force` too.
- `handoff --stream <lead>` prints the lead handoff: what waits on you and on the lead, a line for
  each open child, the plan and the last 10 decisions. `handoff` also gains `--json`.
- The status brief, `position` and `streams --open` print a lead stream as a lead. `digest --stream
  <lead>` prints one line, because each child has its own digest.
- `status --json`, `position --json` and `streams --open --json` gain `kind`, `work` or `lead`.
  `status --json` also gains `lead_match` and `lead_counts`.

**Changed**
- On a lead stream, `append` refuses the build evidence rows, `phase-entered` and `go-requested`.
  `--force` acts here as on every gate.
- In `status --json`, the `phase`, `phase_entered_at`, `implied_phase` and `current` of a lead
  stream are null.

## 0.57.0 — 2026-12-11

The orchestrator skill `feature` is now named `flow`. [#137], [ADR 0052]

**Upgrade**
- A call to `shipgate:feature` fails. Call `shipgate:flow`. There is no alias. The update mode of
  `setup` still recognises a config from an older template that names `feature`.

## 0.56.0 — 2026-12-11

A session records its maximum context when it ends, and `journal.py stats` prints the median. [#85],
[ADR 0051], [HUD ADR 0012]

**Added**
- The new hook `hooks/session_end.py` runs when a session of a journaled project ends: at exit,
  `/clear`, an interactive `/resume`, logout and SIGTERM. It never blocks and never prints.
- The hook reads the session's transcript and appends one `session-ended` row to the journal, on the
  stream `shipgate`. The row holds the context numbers, the session id and the end reason, and no
  text of the transcript.
- The hook adds time to the end of a session, never past 1.5 s: 159 ms with a 30 MB transcript. In a
  project with no journal it takes 20 ms and writes no file.
- A long scan stops after 0.8 s, and the row then says `complete: false`. A killed or crashed
  session records nothing, and `stats` counts it as unmeasured.
- `journal.py stats` prints the median maximum context in its totals. `--json` gives it for each
  stream too, as `context_max_median`, with `context_measured`, `context_unmeasured` and
  `context_cut`.

**Fixed**
- A `handoff` value that is far too large, such as a count of 400 digits, now gives the default.
  Before, the context nudge said nothing.

## 0.55.1 — 2026-12-10

More of the flow's questions come to you in the `AskUserQuestion` dialog, not as prose at the end of
a turn. [#110]

**Changed**
- `workspace` asks for a new branch in `ask` mode only. In `executive` mode it states the branch and
  its base in one line, creates the branch and records a `gate-decision`.
- In both modes, `workspace` asks about a dirty tree, a branch of the umbrella, a worktree and a
  move of started work.
- `structured-debug` prints the fix plan, asks for your approval in both modes, and edits only after
  your yes. It asks the same way before a stabilizing move in an incident and before a root-cause
  comment on the tracker.
- In `ask` mode, `route-and-map` asks before explore, and `design` asks which approach to take. In
  `executive` mode, the flow goes on unless it must escalate.
- These also ask in the dialog: the start of an epic's next issue (in both modes), a close-out step
  that git refuses, the sweep's `--apply`, and the offers of `setup`.
- A session that a lead started asks its lead every question, in place of the dialog.
- On a project with no journal, `feature` suggests that you run `/shipgate:setup`. The flow goes on
  either way.

## 0.55.0 — 2026-12-08

`journal.py retro` counts what your journals hold, and the skill `/shipgate:retro` turns the counts
into proposals. [#35], [ADR 0048], [ADR 0049], [ADR 0050]

**Added**
- `journal.py retro` counts a window of whole UTC days and the window of the same length before it.
  The default is the 30 days that end today. Set it with `--since` and `--until`.
- Each `--journal PATH` adds one more journal to your project's own. Each journal prints as its own
  block, with no sum.
- The output holds counts, labels and dates only: no path, stream name, session id or row text. So
  you can paste it into a public issue. `--json` prints one line with stable keys.
- The command only reads. A file that it cannot read, or that is no shipgate journal, gives exit 1
  with the journal's label and a reason.
- The skill `/shipgate:retro` takes the same three options. Only you can start it. It edits no file,
  opens no issue, writes no journal row and asks no question.

**Changed**
- When a later release changes how a count is computed, a recount of an old window changes too.

**Fixed**
- `journal.py links` gives its "no journal" error, not a traceback, for a file whose rows it cannot
  read.

## 0.54.0 — 2026-12-07

A `deviation` must name its kind, and the flow asks for no new commit go while one is in force.
[#34], [#106], [ADR 0047]

**Upgrade**
- `journal.py append` refuses a `deviation` with no `kind` or a blank one, with `--force` too. Give
  one of the plugin's kinds, which the refusal lists, or any other short slug. In `append --batch`,
  the refused line stops the batch.
- The veto prompt of shipgate-hud still asks for a deviation with no kind. The session is refused
  once and sends it again, until a later HUD release names a kind.

**Added**
- `vocab --shape deviation` lists the plugin's kinds under `open_values`.

**Changed**
- While a commit go is in force, the flow commits the next group with no question, so you no longer
  see each later group before it lands. The next `task-done` ends the go.

## 0.53.0 — 2026-12-07

`design` checks its Build Plan for requirements that no task covers. [#133], [#113], [ADR 0046]

**Added**
- Before it records `design-committed`, `design` runs `journal.py links uncovered` on the stream's
  PRD. Each FR or SC id in the list gets a task, or a Traceability line with the reason. The check
  never blocks `design-committed`.
- The worklog gets one new line under Traceability, which starts with `Uncovered ids:` and gives the
  counts. When the check cannot run, the line is `Uncovered ids: not checked (<why>).`

## 0.52.2 — 2026-12-07

`verify` says how to run and cite a command, so that the journal can match it with a real run.
[#131]

**Changed**
- A session runs each proving command alone and unpiped, in its own Bash call, also where other
  instructions say to batch commands. A batched call holds no exit code for a command inside it.
- The session appends the `verify-run` in a later message, after the run has returned, and does not
  pipe the append. A run sent in the same message can start after the append, and is then never
  observed.

## 0.52.1 — 2026-12-07

A worker's proving command is run alone and cited as the worker typed it. [#29]

**Changed**
- A worker runs each command that proves its work alone, unpiped and in the foreground. It reports
  the command exactly as typed, with its exit code.
- The orchestrator cites the command as reported. When the report does not give it as typed, the
  orchestrator runs the command itself and cites its own run.

## 0.52.0 — 2026-12-07

`position`, `handoff` and `digest` agree on the round of a verdict. [#124], [#122], [ADR 0014],
[ADR 0030]

**Upgrade**
- In `digest --json`, `verdict.round` is now `verdict.review_round`. A script that reads the old key
  reads nothing.

**Added**
- In `position --json`, `verdict` gains `review_round`: the verdict's own round, or null. `round`
  stays the count of the stream's verdicts.

**Fixed**
- `position` and `handoff` print the verdict's own round, as `digest` does, and no round when the
  verdict has none. Before, one verdict could read round 1 in one place and round 2 in another.
- The refusal of a ready verdict no longer prints a closing row with a negative round from an old
  release.
- `signals.py hotspots --diff --json` no longer lists untracked `.pyc` files and `__pycache__/`
  directories. In a tree with no `.gitignore`, they turned the `type_surface` value to null after a
  test run.

## 0.51.0 — 2026-12-06

The journal checks the round of a review verdict. [#117], [ADR 0037]

**Upgrade**
- `journal.py append` refuses a `review-verdict` whose `round` is not a non-negative integer. A
  verdict with no `round` still passes.

## 0.50.0 — 2026-12-05

`review` sends at least one reviewer subagent at every size of diff. [#95]

**Changed**
- `review` no longer judges a small diff with no reviewer subagent. The shape finder is now a
  reviewer of its own, and it runs when `type_surface.value` is not `false`.
- The review of a one-line change now costs one reviewer when the diff has only docs, config, CI or
  migrations, and two otherwise. The flow sends a one-line fix to `verify`, not to review.

## 0.49.0 — 2026-12-05

Two experimental commands read the links between your PRDs, worklogs and ADRs. [#113], [ADR 0046]

**Added**
- `journal.py links uncovered [PRD …]` lists each FR and SC id that no task covers, with the reason
  class of each.
- `journal.py links export` prints the documents, ids, tasks, files, streams, decisions, verify runs
  and findings, with the links between them, as one JSON object per line.
- Both commands only read, and they keep no file and no index. No skill calls them.
- A query takes under 200 ms. The start of every `journal.py` call takes under 5 ms more.

## 0.48.2 — 2026-12-04

A `verify-run` that was not observed now stores the cause. [#104], [ADR 0033]

**Added**
- A row with a command that matches no run stores `unobserved`: `no-session`, `no-log` or
  `unmatched`. The journal drops a value that the caller sends. Old rows do not change, and no gate
  reads the key.
- `stats --json` counts these rows by cause in `verify_unobserved_by`.

**Changed**
- The notice for an unmatched command says what to cite: the whole Bash call as typed, best a call
  that runs the command alone, with no pipe and no chained command.

## 0.48.1 — 2026-12-04

`digest` prints the right round and reads the right section of the worklog. [#109], [ADR 0014]

**Changed**
- Two findings at one location share one key. `review` now records the state that comes first in the
  order `fixing`, `deferred`, `rejected`, `fixed`, and names the other finding in the worklog.

**Fixed**
- The header of `digest` prints the verdict's own `round`, not the count of the stream's verdicts.
  With no valid round it prints none, and `--json` has `round: null`.
- `digest` ends the "What changed" section at the next heading of level 1 or 2. Before, it read past
  a `# ` heading and refused the lines of the next section.

## 0.48.0 — 2026-12-04

In `executive` mode the start of a phase no longer asks you. [#105]

**Changed**
- In `executive` mode, a phase starts with no question, unless the executive contract escalates it.
  A case on the **Extra escalations** line of your config still asks. A fix round after a `/clear`
  is a phase start too.
- In `ask` mode, the question before a heavier phase comes through `AskUserQuestion`, never in
  prose.

## 0.47.2 — 2026-12-03

The close-out's read-only git commands no longer rewrite the index. Some skills still run a plain
`git status` or `git diff`, because the safe forms would ask you for permission. [#107]

**Fixed**
- The two `git status` calls that the close-out prints run with `--no-optional-locks`. Before, a
  process killed in the middle could leave a stale `.git/index.lock`, and every later index write in
  that repository failed.

## 0.47.1 — 2026-12-02

The close-out and the sweep look at the repository you work in. [#102]

**Fixed**
- In a nested repository that takes its settings from an umbrella, `journal.py closeout` and
  `journal.py sweep` now read the nested repository of your working directory. Before, they read the
  umbrella's refs, merges and worktrees.
- On GitLab, `glab mr view` now names the project of the recorded MR URL. For a URL with a user or a
  token before the host, the close-out uses `glab mr list` by branch.

## 0.47.0 — 2026-11-30

The review report drops the shape finder's list of sound declarations. [#87], [ADR 0037]

**Removed**
- The report no longer prints the declarations that the shape finder checked and found sound.

## 0.46.0 — 2026-11-30

The review and explore fans pass their Workflow script as a file, which saves tokens and time.
[#98], [ADR 0045]

**Upgrade**
- With `orchestration.review` or `orchestration.explore` set to `workflow`, each fan first runs one
  Bash `cp`. In the default permission mode it asks for your permission, and the prompt offers to
  always allow the plugin's `references` directory for the project. A denied prompt stops the turn.

**Changed**
- The `cp` writes one file to the session's scratchpad directory: `shipgate-review-workflow.js` or
  `shipgate-explore-workflow.js`.
- When there is no scratchpad directory, the `cp` fails or is denied, or the tool refuses the file,
  the skill passes the full script text as before. On a journaled project it then records a
  `deviation` with `kind: workflow-script-inline`.
- On Opus 5.5, a flow that runs both fans saves about 12,900-15,000 output tokens and 80 seconds.

## 0.45.0 — 2026-11-30

No shape finding skips the confidence floor now, and the shape finder rates one MEDIUM at most.
[#87], [ADR 0037]

**Changed**
- A shape finding now meets the same confidence floor as every other lens: 60 on the `workflow`
  path, and the usual keep rule on the `agents` path. On the `workflow` path, one under the floor
  comes back in `belowFloor`.
- The shape finder rates a finding MEDIUM, or LOW for a nit. The review raises one above MEDIUM only
  when its proposed type makes the bug of a correctness finding impossible to write.

## 0.44.0 — 2026-11-30

`review` keeps its standing rules after a compaction, and `design` escalates before it commits in
executive mode. [#32], [ADR 0041], [ADR 0042]

**Changed**
- `review` states its standing rules first and loads four sections only when it needs them. Its body
  drops from 48,124 to 25,811 characters.
- In `executive` mode, `design` first checks the escalation cases of the executive contract. Before,
  its text said to commit to the recommendation and not to ask.
- `design` and `implement` lose some text that no eval case showed to help: the recall sentences of
  `design`, and two clauses of the reuse step of `implement`.

## 0.43.0 — 2026-11-29

The review report shows more of what the shape finder returns. [#87]

**Added**
- The report prints, under the verdict, the declarations that the shape finder checked and found
  sound.

**Fixed**
- A shape finding keeps its proposed shape as a code block in the report. Before, most reports gave
  it in words.
- The shape finder no longer lists one declaration both as sound and as a finding.

## 0.42.0 — 2026-11-29

`route-and-map` and `knowledge-base` lose text that no eval case showed to help. [#32], [ADR 0042]

## 0.41.0 — 2026-11-29

`feature` keeps its standing rules after a compaction, and four skills load less text. [#32],
[ADR 0041]

**Changed**
- `feature` states its standing rules first, so they are in the 5,000 tokens that Claude Code
  attaches again after a compaction.
- `feature`, `setup`, `structured-debug` and `design` load some sections from `references/` only
  when a run needs them. The body of `feature` drops from 27,950 to 22,343 characters, and the body
  of `setup` from 23,121 to 15,633.

## 0.40.0 — 2026-11-28

The review has a fifth lens, `shape`, for the types that a change adds or edits. [#87], [ADR 0037],
[ADR 0038]

**Added**
- The `shape` lens reports each state that a type allows and the domain forbids. It also covers
  ownership, placement, duplicates and abstractions. A finding gives the declaration, the forbidden
  state, the new type as code, and the check that the new type closes that state.
- The lens runs on each diff, unless it has only docs, config, CI or migrations. So a file of no
  known family also starts it. On the `workflow` path it costs about 0.9 to 2.2 USD for a review,
  and no wall time.
- The lens also reads the types that the change only uses or passes on. It rates a finding on one of
  them MEDIUM at most, and you may decline it.
- The shape finder loads the style skills of your config. With none, it asks 9 language-neutral
  questions.

**Changed**
- A shape finding that quotes its type skips the confidence floor. It falls only on evidence that
  the type already forbids the state, or that the proposed type still allows it.
- A declined shape finding is recorded as `deferred`. The next round does not flag again what an
  earlier round rejected or deferred.
- "Wrong abstraction" moves from the simplicity + security lens to the shape lens.
- `design` loads your style skill before it decides a new type, a changed signature or a
  declarations task. In `implement`, the style rule now also covers the orchestrator's own edits, a
  review fix round included.
- The types round also runs for a slice that changes an exported signature, and its review runs the
  shape lens only.

## 0.39.0 — 2026-11-28

The skill descriptions take about half the room in each session, and `setup` runs only when you
invoke it. [#32], [ADR 0039], [ADR 0040]

**Upgrade**
- Run `/shipgate:setup` yourself to bootstrap a project or to change a setting. The model can no
  longer load `setup`: an ask in words, such as "switch the autonomy to executive", does not load
  it. `feature` asks you to run the command.

**Changed**
- The descriptions that the model reads in every session take 4,814 characters, down from 9,041.
- Each trigger phrase has one owner. "What to check before opening a PR" now belongs to `review`,
  not to `route-and-map`. `route-and-map` and `feature` no longer repeat the phrases of other
  skills.

## 0.38.1 — 2026-11-26

An honest `verify-run` now matches the run that the hooks saw, whatever config directory your shell
sets. [#81], [ADR 0032], [ADR 0033]

**Upgrade**
- The run log moves to `~/.claude/shipgate/runs`, whatever `CLAUDE_CONFIG_DIR` says. A log that
  0.37.0 wrote under another config directory is no longer read or pruned. You can delete that
  `runs` directory by hand: it holds hashes and exit codes only.

**Changed**
- With no absolute `HOME`, the hooks write no run log. The evidence store of UI tasks stays under
  the config directory.
- The not-observed notice names the cause: no session id in the shell, no log for this session, no
  foreground run of the command in the log, or another exit code.
- Rows stored `observed: false` before this release are not rewritten. No gate reads `observed`.

**Fixed**
- A leading `cd <dir> &&` in a command no longer stops the match.

## 0.38.0 — 2026-11-26

`signals.py hotspots` shows the UI flag in its first lines, so an agent that reads only the head of
the output sees it. [#28]

**Changed**
- When `ui.globs` is set, the table starts with one line, for example `ui: 5 files match ui.globs
  (a.tsx, b.tsx, c.css)`, with `--by-dir` too. With no `ui.globs`, the table does not change. In
  `--json`, `ui` is now the first key.

## 0.37.0 — 2026-11-26

The journal now stores whether it saw each command of a `verify-run` end with the exit code that the
row claims. No gate reads the result yet. [#27], [ADR 0032], [ADR 0033]

**Upgrade**
- A `verify-run` with no `commands` is refused. Each item needs `cmd` and `exit`. For a check that
  is no Bash command, send `"commands":[]` with `outcome`, and the check in `scope`.
- An `outcome` that disagrees with the exit codes is refused, with `--force` too. You may leave it
  out: the journal derives it.

**Added**
- In a journaled project, the Bash hooks log each foreground run to
  `$CLAUDE_CONFIG_DIR/shipgate/runs/<session>.jsonl` (else `~/.claude/shipgate/runs`). The log holds
  a call id, a hash of the command and the exit code, never the command text or the output.
- With `enforce.auto_capture: false`, `"db": null` or no settings file, the hooks write no log.
- A session's log takes about 512 KB at most. The journal deletes it 7 days after its last write,
  when a stream starts or ends in any project. `doctor` reports the directory and what the next
  prune deletes.
- The hook PostToolUseFailure now runs on Bash. A failing Bash call costs about 25 ms in a project
  with no settings file. On a passing call each hook costs at most 1.5 ms more.
- The journal sets `observed` on each `verify-run`, and `contradicted: true` when the newest run of
  a command ended with another exit code. It replaces a caller's value of these keys.
- `append` prints one `not observed: …` line per unmatched command and keeps its exit code. Such a
  row is stored, and it still counts for `task-done` and the ready verdict.
- `journal.py stats` counts `verify_observed`, `verify_unobserved`, `verify_contradicted` and
  `verify_unrecorded`. `--json` adds `verify_observed_share`, and the text adds the columns `obs`
  and `ctr`.

**Changed**
- To match, a command must be cited with its exact text and run in this session, in the foreground.
  A subagent's foreground runs count.
- These runs are never observed: a run in the background or past the Bash time limit, an interrupted
  or denied run, a run from before a `/clear`, and an exit reported with no code, such as `grep`
  with no match.

## 0.36.0 — 2026-11-25

A task that changes a screen is done only with screenshots, or with a reason why none could be
taken. You see them in the publish digest. [#26], [ADR 0031]

**Upgrade**
- To turn this on, set `ui.globs` to your project's UI files. The default `[]` keeps it off, and
  clarify then asks for no UI reference. `setup` offers the setting when the project has a web
  frontend.

**Added**
- Two more project settings: `ui.widths` (default `[390, 1280]`) lists the widths that need a
  screenshot. `ui.capture` is a command with `{url}`, `{width}` and `{out}`, which the journal
  prints and never runs. It may hold no quote, backtick or backslash.
- A `ui` value outside its set refuses `task-done` and `design-committed` with exit 2 and names the
  key.
- A Build Plan task is a UI task when a path in backticks after `file(s):` matches a glob. With
  globs set, `design-committed` refuses a task line that names neither such a path nor `file(s):
  none`.
- `task-done` of a UI task is refused until each width has a PNG registered after the stream's
  `design-committed`. To waive it, record a `deviation` with `kind: screens-waived`, `task_ids` and
  the reason in `note`. This waiver clears no Stop gate finding.
- `journal.py screens --stream S --task T --file F` registers PNG files that are 1, 2 or 3 times a
  set width. `--url U` prints one capture command per width, `--list` shows the state of each UI
  task, and `--prune` cleans up by hand.
- The files live outside every repository, in `$CLAUDE_CONFIG_DIR/shipgate/evidence` (else
  `~/.claude/shipgate/evidence`). `doctor` reports the size and what the next prune would delete.
- The journal deletes a stream's screenshots when the stream ends. It deletes every file older than
  30 days when a stream starts or ends in any project, and when screenshots are registered.
- The digest gets a Screens part for a stream with a UI task, so it has at most 13 lines. The
  handoff marks a UI next task `[UI]`.

## 0.35.0 — 2026-11-25

Before you approve a publish, you read one short table: what changed, what the orchestrator decided
alone, where the build left the design, and which files to read first. [#25], [ADR 0030]

**Added**
- `journal.py digest --stream S [--all] [--json]` prints the table, at most 10 lines of at most 160
  characters. A part over its slot shows its full count, and `--all` prints every item.
- When the digest cannot read a section, it prints the file, the line and the reason, and still
  exits 0. It does not read a worklog or a PRD whose path holds whitespace or a control character,
  and says so.

**Changed**
- The review prints the digest with a ready verdict, and again right before a later publish
  question. The `Publish` option carries no preview. A lead prints a teammate's digest before it
  asks you.
- The review writes a `## What changed` section in the worklog before a ready verdict: 1 to 5 list
  items of one line each. The digest accepts only this form. The MR/PR Summary starts from it.

## 0.34.1 — 2026-11-25

In `executive` mode, clarify asks you to confirm its riskiest answers in one dialog before design.
Includes 0.34.0, which has no tag. [#24], [ADR 0029]

**Upgrade**
- Every executive project gets the dialog. To keep the old flow, set `"clarify_confirm": "off"` in
  `.claude/shipgate.json`. The phase summary then lists the risky answers first.

**Added**
- The setting `clarify_confirm`, scope any: `risky` (the default) or `off`.
- The dialog has at most 4 questions, with "Keep" first. It asks about a domain rule, the data model
  or what a user sees, when no source states the answer. A fully specified issue gets no dialog.
- A teammate sends the questions to its lead. There, or when no question tool exists, each item
  states the answer taken, its source and at least one real alternative.
- Each answer in the PRD's "Assumptions (executive)" list carries a class (`domain`, `data`,
  `behaviour` or `technical`) and a source, or says that none was found.
- `journal.py assumptions <prd> [--risky [--cap N]] [--json]` parses that list, and `--risky` gives
  the questions to ask. It names the first malformed line and exits 2.
- Once per run, clarify searches the knowledge base, the issue with its comments and up to 3
  documents that the issue links. Each question quotes what it found.
- `signals.py hotspots --by-dir` adds `own_share`, your share of a directory's commits, and
  `unfamiliar`, a share below 0.10. In an unfamiliar area, clarify asks up to two blindspot
  questions: what nobody has decided yet.
- When the change touches UI and the request or the issue names no reference, clarify asks which
  reference to follow.

## 0.33.0 — 2026-11-24

Settings now live in the settings files, and `/shipgate:setup` moves yours there.
`.claude/shipgate.md` keeps behaviour in words only. [#60], [ADR 0028]

**Upgrade**
- Run `/shipgate:setup` to move your settings out of `shipgate.md`. It runs `lean_config.py
  --move-settings <project root>`, which shows the diff of every file and writes only with
  `--apply`. Each key keeps its value in this project. A line that does not parse stays and is
  named.
- Settings that `shipgate.md` still writes as bullets are read until 2027-01-23, and after it until
  the release that removes the read. The status brief says how many there are and when the grace
  ends.
- A setting that moves from your user config then applies in every other project too, also where
  that project's own section hid it before. The move names each such line.
- A value from a nested repo's config applies to every repo after the move, and a note says so.
- A bullet for a home or the ledger moves only when the settings file already gives the same value.
  For any other, `setup` shows the difference and asks. A home outside the repo, such as a wiki,
  stays words.
- In `journal.py doctor`, the `config` block and its drift check are gone. The new `settings` block
  lists each problem, each old line that is still read, each settings file inside a nested repo, and
  the grace date.

**Added**
- `journal.py status` ends with a `settings:` line: five settings with value and source. It also
  names each value outside its set, for which the default applies, and each settings file that
  cannot be read. `--json` gains `settings` and `legacy`. `journal.py stats` counts these lines in
  `brief_bytes`.
- When the project settings file is not a JSON object, every gate is off, as before. SessionStart
  now says so and tells you to run `journal.py doctor`.

**Changed**
- The project settings file is `.claude/shipgate.json`. Yours is
  `$CLAUDE_CONFIG_DIR/shipgate.settings.json` (else `~/.claude/shipgate.settings.json`).
- The settings are `autonomy`, `orchestration.review` and `.explore`, `writing_style`, `code_graph`,
  `code_signals`, `handoff`, `forge`, `version`, `db`, `ledger`, `artifact_homes` and `enforce`. For
  a bad value, `journal.py config` exits 2, and a skill shows its message and stops.
- A fresh `setup` writes a version-2 settings file and a config of words only. A project that
  declines the journal gets `"db": null` when it sets a project setting, and no settings file
  otherwise.

**Fixed**
- For a settings file that is not UTF-8, `doctor` gives a one-line error, not a traceback.

## 0.32.0 — 2026-11-23

A project can have settings and no journal: `"db": null` in `.claude/shipgate.json` declares it.
[#60], [ADR 0028]

**Upgrade**
- Update every machine of your team before a settings file says `"db": null`. shipgate 0.31.0 and
  older read it as the default database. With no journal file there, they report a failed read at
  every session start. Their `journal.py init` starts a journal that 0.32.0 ignores.
- shipgate-hud 0.12.0 needs this release.

**Added**
- With `"db": null`, every hook prints nothing and writes no file, and the Stop gate and the command
  gate do not apply. This also holds in a subdirectory and in a nested repo. No release of shipgate
  writes the value yet.
- There, a `journal.py` command that needs a journal exits 1. `vocab`, `session` and `config` still
  run, and an explicit `--db` still wins.
- Only `null` in a strict JSON file declares no journal. A missing `db` or one of another type keeps
  the default `.claude/shipgate.db`. A file that holds `NaN`, `Infinity` or `-Infinity` keeps its
  journal.

**Changed**
- The settings file is version 2, and such a file no longer prints a warning. A version above 2
  still prints one, and the known keys are still read.
- The `stray_keys` of `journal.py doctor` are now the keys that `settings.schema.json` does not
  name, so a setting such as `autonomy` is no longer stray. With no readable schema, `doctor` says
  that they are unknown.

**Fixed**
- An `artifact_homes` that is no object no longer stops a hook. SessionStart prints the brief with
  no watched paths, and the hooks capture no artifact.

## 0.31.0 — 2026-11-23

One reader resolves every setting, and `journal.py config` prints each value and its source. No
project needs to change: your config lines give the values they gave before. [#60], [ADR 0028]

**Upgrade**
- A value outside its set in a settings file stops `signals.py`, `journal.py config`, `handoff`,
  `closeout` and `sweep` with exit 2. The message names the allowed values. `status`, `nudge` and
  `append` use the default instead, never the value of a farther layer.
- A settings file that is no JSON object or not UTF-8 is skipped. `journal.py config`, `handoff`,
  `closeout` and `sweep` stop with exit 1 when a key they read could have come from it. `signals.py`
  names the file on stderr and goes on.

**Added**
- `journal.py config [KEY ...] [--json] [--start DIR]` needs no journal. It exits 2 for an unknown
  key. A project key in the user file, a newer version or a bad line in `shipgate.md` is only a
  warning on stderr.
- You can keep settings in the user settings file `$CLAUDE_CONFIG_DIR/shipgate.settings.json` (else
  `~/.claude/shipgate.settings.json`). A `project`-scope key there is ignored and reported. The
  hooks never read this file.
- The order per key, nearest first: the project settings file, a line in the project `shipgate.md`,
  the user settings file, a line in the user `shipgate.md`, the default. A later release moves the
  lines into the settings files and sets a date for the end of the read.
- `settings.schema.json` names each setting with its type or set, its default and its scope. When it
  is missing or broken, a command that reads a setting exits 1.

**Changed**
- A `Code graph` line in `shipgate.md` with a value outside `auto`, `off` and `root` no longer stops
  `signals.py`. It is ignored, stderr names it, and the next layer applies.
- `closeout` and `sweep` read the setting `forge`: `github` or `gitlab`.

## 0.30.3 — 2026-11-23

The status brief now clips three more fields, and the SessionStart hook no longer stores the
session. [#39], [#51], [ADR 0005]

**Upgrade**
- `journal.py session` is retired and does nothing. It still accepts `--set ID`, `--get` and
  `--json`, says that it is retired and exits 0.

**Changed**
- The SessionStart hook no longer runs `session --set`, so a session start runs the journal once
  less. The notice that appends "will carry no session label" is gone.

**Fixed**
- An untrusted checkout could put a line break or a text of any length into the session context,
  through a failed `status` call, the ledger path or the stream name. Each is now one clipped line.
  The error detail of the failed call is at most 160 characters.

## 0.30.2 — 2026-11-23

A sync of the code graph gets time to finish, a branch name with an issue id finds its worklog, and
a teammate records its lead. [#19], [#43], [#45], [ADR 0020]

**Upgrade**
- The Stop gate can block more. A branch such as `fix/1290-date-off-by-one` now owns
  `date-off-by-one.worklog.md` too, when the full name leaves no free worklog. Before, `position`
  showed none until an event named it, and the gate skipped its ticks.
- When a sync still times out, run `codegraph sync` once by hand. The reason is now
  `graph-sync-timeout`, not `graph-timeout`, and the run falls back to the regex scanner.

**Changed**
- `codegraph sync` may take 90 s, not 30 s. A query keeps 30 s, and a build 120 s.
  `SHIPGATE_CODEGRAPH_TIMEOUT` still sets one timeout for every call, the sync included.
- A session that a lead's brief started records the lead in `flow-started`'s `report_to`. After a
  `/clear`, `handoff` still prints that lead.

## 0.30.1 — 2026-11-23

The code of `journal.py` moved into the package `scripts/_journal/`, and a run starts about 34 ms
faster where Python caches bytecode. Its path, commands, options, exit codes and output are the
same. [#61], [ADR 0027]

**Upgrade**
- Where Python cannot write bytecode (a read-only install, or `PYTHONDONTWRITEBYTECODE=1`), a
  journal run takes about 5 ms more than before. Set `PYTHONPYCACHEPREFIX` to a writable directory
  to get the cache back. A default install gets the cache.

## 0.30.0 — 2026-11-23

The status brief is smaller, and two commands end finished work: `journal.py closeout` after a
merge, and `journal.py sweep` for dormant streams. [#31], [ADR 0024], [ADR 0025], [ADR 0026]

**Upgrade**
- Plain `status` prints in full only the stream this session drives and the one the checkout names.
  One line counts the others. To see them, run `journal.py streams --open` or `status --all`.
  `--all`, `--feature` and `--json` print what they printed before.

**Added**
- `journal.py streams --open | --dormant [--json]` lists streams with the phase, the last event, the
  idle days and the PR/MR URL.
- A line `ownership` in the brief says when another session wrote the stream within 30 minutes.
- After `mr-opened`, the brief and `handoff` print the close-out command. When you or a watcher
  report that the PR/MR merged, `feature` starts the close-out.
- `journal.py closeout --stream <s>` prints a script that collects evidence from `gh` or `glab` and
  from git into a fresh directory. The rerun with `--observed <dir>` plans the steps from it. Your
  word is never evidence. A later rerun resumes.
- These local steps run with no question: the capture, `flow-completed`, the update of the
  integration branch on a clean tree, the worktree removal and `git branch -d`. No step takes
  `--force`, `-f` or `-D`.
- One `Close-out` question covers your project's own steps, the deletion of a squash-merged branch,
  and the removal of a worktree with ignored, untracked or unobserved files. If you do not choose
  the removal, the worktree and its branch stay.
- `closeout` exits 4 with no step when the PR/MR did not merge. It also exits 4 when neither a
  branch, a PR/MR head nor a recorded PR/MR matches the stream, and names `journal.py sweep`.
- The optional config section `## Close-out` declares your own steps after a merge, as `- <Label>:
  <action>`. Each one waits for the close-out question.
- `journal.py sweep` proposes `flow-completed`, `flow-abandoned`, `unknown` or keep for each dormant
  stream. `sweep --observed <dir> --apply` records the ends after one confirmation. For `unknown`,
  you decide.

## 0.29.0 — 2026-11-22

The security review now sees your change. Before, the built-in `/security-review` ran before the
commit and read an empty diff. [#40]

**Upgrade**
- The newest verdict after the last `task-done` now decides the publish. A later `not-ready` holds
  it until a newer ready verdict. Before, the first ready verdict kept it open. Your publish go
  after the last `task-done` still authorizes.

**Added**
- `review-verdict` takes an optional `security_review`: `kind` (`builtin`, `briefed` or `none`),
  `files` and `ref`. `append` refuses `builtin` or `briefed` with no file read, and `builtin` with
  no `ref`, even with `--force`.

**Changed**
- For a change in a security-sensitive area, one reviewer reads the working tree before the commit,
  untracked files too. The built-in command then runs on the commit, before the push. That run is a
  second verdict and counts as a review round.
- A finding of the built-in run gives a `not-ready` verdict and a fix round. The fix is a new
  commit, and the command runs again on it before the push.
- `review` asks for the publish go only after the built-in run on the commit. No hook holds a push
  until that run is on record.

## 0.28.2 — 2026-11-22

Your own answer is the go for a commit or a publish, and the commit waits for it. Includes 0.28.0
and 0.28.1, which have no tag. [#22], [#52], [#55], [ADR 0023]

**Upgrade**
- In a project with a running flow, the model's next commit, push or MR/PR creation waits for your
  go, also after a `ready` verdict. For an unattended project, set `enforce.command_gate: false`.
- `--force` no longer passes the `mr-opened` rule, and a forced ready verdict no longer authorizes a
  publish.
- The model can no longer record your decision at the commit gate, run `journal.py import`, or set
  or clear `CLAUDE_CODE_SESSION_ID` on a journal write. To move a journal to another machine, run
  the import yourself with `!`.

**Added**
- You give a go with a click on `Commit` or `Publish`, or with a typed `commit`, `publish` or
  `push`. While a go request is open, `all`, `yes`, `y`, `ok`, `go` or `approve` count too. The new
  hook `hooks/reply.py` records it, and the model may not run that hook.
- A go lasts until the stream's next `task-done`. A publish go also covers the commit. A reply in
  other words gets one confirming question.
- A hook holds the model's `git commit` until the branch's stream has a commit go, and `git push`,
  `git subtree push`, `gh pr create` and `glab mr create` until it has a publish go. A dry run is
  held too. It does nothing in a project with no journal, or on a branch with no stream or a
  finished one.
- After a `cd` to another repository in the same line, a commit also needs the go of the stream you
  started from.
- Known limits: the gate does not hold a commit that another command makes (`git merge`, an alias, a
  script). It judges a push by the branch of its directory, not by the refspec. When git or the
  journal fails, the command passes.
- The hold prints the full command that records a go request, so a session with no skill loaded can
  follow it.
- `status --json` and `position --json` print the go of each gate under `go`.
- A go request leaves an empty marker file for the session in `<journal db>.requests/`.
- The new hook takes about 29 ms in a project with no journal, and 252 ms while a go request is
  open.

## 0.27.1 — 2026-11-21

An append from a shell with no session id now records no session. Before, it took the id of the
session that started last and bound that session to a stream it never worked on. [#46], [ADR 0005]

**Upgrade**
- shipgate-hud 0.11.1 passes its session id to the approval append. An approval from an older HUD
  now records no session, or a parent session's id when the HUD's session was started from that
  session's shell.
- Rows written before this release keep their labels, and no event repairs them. A session's binding
  moves back at its next own append.

**Changed**
- `append` reads the session from `CLAUDE_CODE_SESSION_ID` only. With none, the append is not
  refused, but the row binds no stream, and `status --session`, `check` and `stats` count it for no
  session.
- These shells have no such variable: a mod's `$.process.run` child, a Claude Code client older than
  2.1.132, and a shell outside Claude Code.

## 0.27.0 — 2026-11-20

A flow can move to a fresh session between phases: `journal.py handoff` prints the brief for it, and
`design` and `review` recommend `/clear`. [#23], [ADR 0021], [ADR 0022]

**Added**
- `journal.py handoff --stream S` prints what a fresh session needs: the request, the phase, the
  artifacts to read, the next task, the open gates and the rules that still bind. It is at most 60
  lines on a typical stream.
- The setting `- Handoff: <tokens | off>` in the new config section **Session** is the context size
  from which a hook recommends a fresh session: `500k` by default, `off` to turn it off. The user
  file can set it once for every project, and `setup` offers it there.
- `flow-started` and `deviation` take an optional `report_to`. The brief prints the newest one, else
  "the user".

**Changed**
- `design` prints the brief after `design-committed` and recommends `/clear`, then `/shipgate`.
  `review` does the same before a fix round when the session also ran design or implement, or when
  the hook's line appeared.
- `feature` runs `handoff` when a fresh session finds the stream in implement or later.
- The PostToolUse hook can now print a line. After `design-committed` or a `not-ready`
  `review-verdict`, it reads the context size from the session's transcript. Past the threshold,
  which the new `journal.py nudge` checks, it recommends a fresh session. It never blocks.
- Such a Bash call takes about 234 ms, two to four times per flow.

## 0.26.0 — 2026-11-20

The Stop hook can now block a session that ticked plan boxes and recorded no `task-done`. Before, it
never found the stream and never blocked. [#21], [ADR 0020]

**Upgrade**
- A session that writes a worklog is blocked at Stop while a ticked box has no `task-done`, also a
  box from an earlier session. A worklog with no stream, or with only a finished one, never blocks.
- To end the block, record the `task-done` rows, or one waiver: a `deviation` with `kind:
  gate-waived`, the `task_ids` and a reason in `note`. The block prints the command. Replace its
  placeholder note: `append` refuses it, with `--force` too.

**Added**
- `journal.py doctor` shows the last Stop check and the last block.
- `journal.py check --json` lists each worklog it did not judge under `skipped`, with the reason.

**Fixed**
- A passing `verify-run` that names the task clears the finding on a forced `task-done`, also when
  it comes later.
- A printed command works for a stream name that starts with `-`.

**Removed**
- The Stop check for a PRD with no `gate-decision`. It could never fire.

## 0.25.1 — 2026-11-19

The session gets the status brief again after `/clear` and after a compaction. [#20], [ADR 0005]

**Changed**
- In a shell with no `CLAUDE_CODE_SESSION_ID`, an append after a `/clear` now carries the new
  session id. With two sessions open on one project, a `/clear` or a compaction in one of them also
  moves the stored id to that one.

**Fixed**
- The SessionStart hook now also runs after `/clear` and after an automatic or manual compaction. It
  brings back the status brief and the artifact watch list. A project with no journal pays nothing
  for it.

## 0.25.0 — 2026-11-09

Your configs can be lean: a user file holds your personal sections for every project, the plugin
owns its own rules, and `setup` writes and maintains a lean file. [#15], [#16], [#17], [#18],
[ADR 0018], [ADR 0019]

**Upgrade**
- Config sections no longer merge line by line. The nearest file with a real value in a `##` section
  gives the whole section. For example, a repo section that sets only `Window` no longer takes `Fix
  pattern` from the umbrella's section.
- To make an existing config lean, run `setup` in its update mode. It shows each diff and applies it
  on a yes.
- The Autonomy section is now `Mode` and `Extra escalations` only. `feature` owns the executive
  contract, so a contract bullet in your config is redundant text.

**Added**
- The user file is `$CLAUDE_CONFIG_DIR/shipgate.md` (else `~/.claude/shipgate.md`). It is read after
  the repo's `.claude/shipgate.md` and the umbrella's. On a machine with none, `setup` offers once
  to write it.
- `Inherit: none` under a nested config's title takes nothing from the umbrella's config. The user
  file and the defaults still apply.
- `scripts/lean_config.py <path>` strips the text that the template and earlier setups wrote. It
  prints a diff and writes only with `--apply`. It never removes a bullet with a real value, and it
  lists a block with other text as `mixed`.
- With `--user <path>`, it reports the sections equal to your user file's, and `--drop-equal`
  removes them. `--only-equal` touches nothing else. `--umbrella` keeps a section that an umbrella
  config also holds.
- `journal.py doctor` gains a `config` block: each difference between the ledger and the homes in
  the config and in the sidecar. The exit code does not change. `setup` fixes the sidecar from it.
- In `signals.py`, `config` gains `files` and `inherit`, and `config.source` names a value from the
  user file `user shipgate.md`.

**Changed**
- Every worker brief now carries a built-in worker discipline: leave the git index alone, never
  `--no-verify`, no repo-wide formatter, stop and report when blocked. The config's Worker
  guardrails section keeps repo-specific rules only.
- `knowledge-base` now owns the promotion defaults of the ledger: a personal workflow preference
  goes to the built-in memory, and everything else is dropped. Promoted and dropped entries are
  removed. The config's `Ledger:` line lists project targets only.
- `implement` and `structured-debug` use a context7-style MCP for library docs by default when the
  session has one. The config's Library docs line overrides this.

## 0.24.0 — 2026-11-08

With the code graph, the blast radius now reaches a file behind two barrel re-exports. [#7],
[ADR 0017]

**Fixed**
- On the graph arm, `signals.py` now follows re-exports such as `export * from` in TypeScript and
  JavaScript files, and imports of a workspace package by its bare name. The regex arm is unchanged.

## 0.23.0 — 2026-11-07

Only you can approve a publish, and a `ready` verdict must close every finding in a fix. [#1],
[#14], [ADR 0014], [ADR 0015]

**Upgrade**
- A publish decision recorded before 0.23.0 no longer authorizes, and the gate asks again. Approve
  in the HUD's dialog, or run the append yourself with `!` and `"source": "shell"`. The model can no
  longer record your approval.
- Each key in `dispositions` and `labels` must be a location `<path>:<line|?>`. `append` refuses
  another key, with `--force` too. Put a name in `labels`. `import` does not check old rows again.
- `append` refuses a `ready` verdict while a finding is still `fixing` and the verdict does not
  close it. The message prints the row that closes it. `--force` overrides this only with
  `--force-reason`.
- The new Bash hook refuses an unquoted expansion in an append (`--stream $S`), unless a literal
  `--type` after it names another type than `gate-decision`. Quote it: `--db="$DB"`. It also refuses
  `journal.py $SUB`, and a shell that reads such an append from a stdin that the hook cannot read.

**Added**
- The new Bash hook `hooks/pre_tool_use.py` refuses a command that appends a `gate-decision` with a
  `source` marker, at any gate, or a publish decision that names the user. Other decisions pass.
- The hook also refuses an append it cannot read in full when that can be a `gate-decision`: a
  variable, a command substitution, a redirected file, a pipe from another command or `xargs`. An
  append passes when a literal `--type` after those words names another type.
- When the hook crashes, it refuses only a command that names `journal.py`, `append` and `publish`.
- The hook is no defence against deliberate circumvention, such as a direct SQLite write, `python3
  -c` or a copy of the script.
- `gate-decision` takes an optional `source`: `dialog` from the HUD's publish dialog, or `shell`
  from your own `!` command.

**Changed**
- A `gate-decision` authorizes a publish only with `gate: publish`, `decision: publish`, `raised_by:
  user`, an actor of role `user` and a `source` marker. `mr-opened`, `status --json` and `position
  --json` read this one rule.

## 0.22.0 — 2026-11-04

A finding can have a name beside its location, release files leave the ranking, and a sidecar from a
newer shipgate is named. [ADR 0013], [ADR 0014]

**Upgrade**
- `signals.py hotspots` leaves `**/CHANGELOG.md`, `**/.claude-plugin/plugin.json` and
  `.claude-plugin/marketplace.json` out of `ranking`. To keep them in, give the new `Ranking
  exclude:` bullet an empty backticked value. The table, `files`, `dirs` and `blast` keep every
  file.
- When the update mode of `setup` finds a sidecar from a newer shipgate, it stops and tells you to
  update shipgate. When it regenerates a sidecar, it drops the stray keys and names them.

**Added**
- The bullet `Ranking exclude:` in `## Code signals` replaces the built-in patterns with your globs.
  `config.ranking_exclude` prints the patterns in force.
- `review-disposition` takes an optional `labels`, a map from a finding key to a short name.
  `append` refuses a value that is not a JSON object, and a name that is empty, blank or not a
  string. The names count toward the 1 KB cap.
- When the sidecar's `version` is higher than 1, SessionStart and `journal.py` each print one line,
  and `journal.py` keeps working with the keys it knows.
- `doctor` reports the sidecar's `version` and its `stray_keys`.

**Changed**
- `review` uses the location `<path>:<line|?>` as the key of a finding, never an invented label. A
  free label matches no card and no worklog line.
- `review` states the worklog form that the HUD reads: a `Review round N` heading, a `Rejected
  findings` heading inside it, and one list item per finding with its location in backticks.

**Fixed**
- Two spellings of one path that differ only in case now give one card, not two. The card keeps the
  first finder's spelling. [#13]

## 0.21.0 — 2026-11-02

A finding's disposition is recorded when it is decided. Before, it was written once, at the end of a
round, and the HUD showed no state until then. [ADR 0014]

**Added**
- The event `review-disposition` takes `dispositions`, `round` and an optional `note`. The states
  are `fixing`, `fixed`, `rejected` and `deferred`, and `fixing` exists only on this event. It moves
  no phase.
- `append` refuses another state, a missing key, and a `round` that is not a non-negative integer.
- `position --json` gains `trace`, `dispositions`, `verdict.note` and `verdict.round`. No key is
  renamed or removed. The text form adds a `dispositions` line and a `trace` line.
- In `dispositions`, the latest event wins per finding. A later verdict that names only its own
  findings leaves the earlier closures in place, and a later `fixing` reopens a finding.

**Changed**
- `review` records a finding when it is killed or deferred, when its fix is dispatched, and when the
  re-review confirms the fix. The verdict's `dispositions` stays the final word for the round.

## 0.20.0 — 2026-11-02

When your config names style skills, the review now checks the code against them. The risk ranking
of the changed files now reaches the design and the review. [#10], [#11], [ADR 0011], [ADR 0012],
[ADR 0013]

**Upgrade**
- `append` refuses a `style` that is not a list of non-empty strings. It also refuses a `signals` or
  `ranking` block without a valid `source`: for `signals`, `graph`, `regex` or `none`.
- After a `route-and-map` entry without `signals`, `append` writes a `deviation` with `kind:
  signals-missing`. It prints one more line, and `--json` adds `deviation_seq`. `version` is the
  deviation's, so a batch or `--expect` chain moves by one more.

**Added**
- The canon lens: when the config names a style skill, the review runs one more `code-reviewer`,
  also in the re-review after fixes. That agent gets the `Skill` tool. A broken canon rule in
  changed code is at least MEDIUM.
- Each worker brief must have a **Style** line. A brief without it is a `deviation` with `kind:
  style-missing`.
- The review Workflow script takes the `canon` lens and the argument `styleSkills`. It throws on
  `canon` without `styleSkills`.
- `signals.py hotspots --json` prints `ranking`: the source and the top 5 files. A JSON call that
  wanted the code graph and did not get it carries `graph_note`: why, and how to build an index.
  `off` gets no note.
- `stats` shows `trace` and `deviation_kinds` for each stream, and counts streams per state.

**Changed**
- `design` and `review` rank the files by risk. `design-committed` and `review-verdict` record the
  `ranking`. To fit 1 KB, the verdict drops the `findings` counts first, then cuts `ranking.files`
  to 3.

## 0.19.0 — 2026-10-30

A session that recorded only your decisions now binds to its stream. The Build Plan accepts bold
task ids, and the review verdict records each criterion and finding. [#2], [#4], [#9], [ADR 0010]

**Upgrade**
- The rules of the Stop gate now cover a ticked bold task, such as `**T001**`, with no `task-done`.
  They also cover a `task-done` that the session recorded for the user: a forced one needs a passing
  `verify-run` before it.
- A `user@` or `watcher@` label no longer binds a session in `status --session`. `stats` no longer
  counts a `watcher@` label as a session.

**Added**
- `append` writes the session into each `user` row as `data.recorded_by`, and drops a value that the
  caller passed. With no session it writes no key. Rows from before 0.19.0 stay sessionless.
- The `review` skill writes `criteria` and `dispositions` into the verdict, for the HUD's Review
  tab. It leaves `criteria` out when the issue has no PRD.

**Fixed**
- `status --session`, `check --session` and `stats` count the session that recorded a user decision.
  The HUD needs no change, but it binds such a session only with shipgate 0.19.0 or later.
- The Stop gate accepts a user gate decision that the session recorded. Before, it blocked such a
  session for "no gate-decision this session".
- The Build Plan accepts `**T001**` and `**T001:**`, and a colon as well as a dash after the id.
  Before, the HUD's Plan tab showed "No Build Plan found". A `[P]` marker no longer stays in the
  title.

## 0.18.0 — 2026-10-20

The journal now knows which session wrote a file and which only saw the change. It also computes the
facts that the HUD draws. [ADR 0008], [ADR 0009], [HUD ADR 0004]

**Upgrade**
- The `decision` of a `gate-decision` must be a string.
- The FileChanged hook records the session that saw a write as `observed_by`, no longer as
  `session`. An old row with `session` and `source: disk` counts as observed.
- In an umbrella, the nested branches bind a stream only when they name exactly one live stream.
  Before, the most recently active match won.

**Added**
- A PostToolUse hook on Bash. It claims an artifact for the session when the command writes to it. A
  command that only reads the file, or runs in the background, claims nothing.
- `position --stream S [--json]` prints the phase marks, artifacts, Build Plan tasks, gate
  decisions, last verify and last verdict. An unknown stream exits 1.
- A `review-verdict` can carry `criteria` (`met`, `unmet`) and `dispositions` (`fixed`, `rejected`,
  `deferred`).

**Fixed**
- With parallel sessions, the Stop gate could block a session that only saw a PRD change, and let
  the writer go. `check` and `stats` now read authors only. A tie between sessions names no author.
- A home glob now loses only a leading `./`. Before, it lost any run of `.` and `/`.

*The versions below have no tag.*

## 0.17.0 — 2026-10-19

With the codegraph CLI on `PATH`, `signals.py` reads the code structure from its index. Without it,
each phase runs as before, plus one advisory line, once per project. [ADR 0004], [ADR 0007]

**Upgrade**
- With codegraph on `PATH`, the first call on a repository with no index builds one, up to 10,000
  tracked files. You configure nothing. The new flag `--graph auto|off|root`, or a `Code graph`
  bullet under `## Code tooling`, selects the mode; `auto` is the default.
- `signals.py` now writes to your disk, never into tracked files: `.codegraph/`, one `/.codegraph/`
  line in `.git/info/exclude`, and a lock and advisory markers under `.git/shipgate/`.

**Added**
- `signals.py graph` runs one codegraph query: `impact`, `callers`, `callees`, `affected`, `query`,
  `node` or `explore`. The shipgate flags go before the action. With no graph it prints `available:
  false` and a reason, and exits 0. A miss is `not_found: true`.
- `review` lists the tests that the diff reaches, and the verify gate runs them. `route-and-map`
  reports them too.
- `structured-debug`, `implement`, `design`, explorers and workers can query the graph. `workspace`
  copies the source checkout's index into a new worktree.

**Changed**
- shipgate syncs the index before a query, unless a codegraph MCP server already watches it.
- The regex scanner takes over when a codegraph call fails, when the index holds none of the files
  (`graph-empty`), or when the repository itself supplies the index (`graph-index-untrusted`), for
  example when git tracks it.
- Every codegraph call runs with telemetry off, and no hook calls codegraph. shipgate never installs
  it, never writes MCP configuration and never edits `CLAUDE.md`.

## 0.16.2 — 2026-10-14

A linked worktree now uses the main checkout's journal. [commit ba6e35b]

**Upgrade**
- When the main worktree holds a `.claude/shipgate.json` too, a linked worktree with a copy of it no
  longer uses its own journal: a relative `db` resolves against the main worktree. A symlink that
  you made to the main journal still works.
- A submodule and a bare repository keep their own journal. So does a worktree of a submodule or of
  a repository made with `--separate-git-dir`.

**Fixed**
- With no `db` key in the sidecar, the hooks and `journal.py` now use the same default journal, at
  the sidecar's directory.

## 0.16.1 — 2026-10-14

The hooks and `journal.py` now pick the same journal in a linked worktree and in a nested
repository. [commit c5cab8b]

**Upgrade**
- `journal.py` takes the nearest `.claude/shipgate.json` above it, also past a nested `.git`. If you
  ran `init` in such a worktree or repository, the skills no longer use that second journal. `--db`
  still wins.

**Fixed**
- `journal.py` no longer fails there with "journal database not found".
- `signals.py` takes its `## Code signals` config from the journal's project, also when that sidecar
  sits above a git umbrella's toplevel.

## 0.16.0 — 2026-10-13

Workers and reviewers never run below Opus. [commit d72bea1]

**Upgrade**
- In an Opus session, workers and reviewers now cost Opus tokens. The worker tier is one tier below
  the session, but never below Opus. Before, an Opus session sent product code to Sonnet.

**Changed**
- Sonnet does very mechanical work only: the brief fixes the exact edit. Work that touches a type, a
  data encoding, a business rule or money is never mechanical.
- The default model of the `code-reviewer` agent moves from `sonnet` to `opus`. The review Workflow
  script's `model` is the worker tier. Explorers have no such floor.

## 0.15.0 — 2026-10-12

Reports that you read now use short sentences and common words, and keep every fact. [ADR 0006]

**Added**
- The config section `## Writing style` with `Docs: plain | ste-80`, for the documents written into
  a repo or forge: PRD, ADR, worklog, ledger lines, MR/PR body and tracker comments. The default
  `plain` keeps their style. `setup` offers it.

**Changed**
- Review findings, verify results, debug hypotheses, and gate and phase summaries follow the new
  rule by default.
- `review` gives the reviewers the working-tree diff, and commits after the verdict.

## 0.14.7 — 2026-10-08

After a compaction or a resume, the status brief leads with the stream that this session drives.
[commit 2051fc0]

**Fixed**
- The brief could lead with the checkout's stream, or with another session's stream in an umbrella.
  Your session's stream now comes first, with the mark `· this session`. A session that has written
  nothing yet gets the branch order as before.

## 0.14.6 — 2026-10-08

An explorer can read a ref that is not checked out, and a file's history. [commit 1f54e8e]

**Changed**
- The `code-explorer` agent now has `Bash`. Its prompt limits it to read-only git: `git show`,
  `log`, `diff`, `grep`, `blame` and `ls-tree`. It never fetches, and reports a ref that does not
  resolve.

## 0.14.5 — 2026-10-08

Parallel sessions on one project keep their own events, and `status` knows the stream of each
session. [ADR 0003], [ADR 0005]

**Added**
- `status --session ID` marks the live stream that the session last wrote to (`session_match`) and
  shows it first, in full. Events that a hook wrote do not count, and a finished stream releases the
  session. shipgate-hud 0.2.4 makes this call.

**Fixed**
- `append` labels an event with `CLAUDE_CODE_SESSION_ID` from its shell. Before, the session that
  started last gave its id to the other session's events. `meta.current_session` is the fallback.

## 0.14.4 — 2026-10-07

The status brief finds a stream that is checked out in a git worktree. [commit 4789dd6]

**Changed**
- `workspace` puts a worktree at `.worktrees/<slug>` inside the target repo, where the hook and the
  HUD look.
- `workspace` moves started work into or out of a worktree only after your confirmation, and records
  a `deviation` with the new path. The `phase-entered workspace` note carries the worktree path in
  `refs`.

**Fixed**
- The SessionStart hook also looks into `.worktrees/`, beside the repos and inside each one. Before,
  the brief lost its order for a branch in a worktree.

## 0.14.3 — 2026-10-07

In an umbrella, the status brief puts the checked-out stream first. [commit 0046787]

**Added**
- `journal.py status` takes `--nested-branch=<name>`, more than once. It counts only when `--branch`
  names no stream. Among the matches, the most recently active stream wins.

**Fixed**
- The SessionStart hook reads the branch of each nested repo (`*/`, `source/*`, `packages/*`, at
  most 64 repos). Before, the brief listed every stream unsorted.

## 0.14.2 — 2026-10-07

An umbrella root can be a plain folder that is no git repo. [commit 643e7f5]

**Fixed**
- `signals.py` reads the umbrella's `## Code signals` when the root is a plain folder with
  `.claude/shipgate.json`. Before, its `Exclude` had no effect inside a nested repo.
- `setup` no longer stops in a plain folder that holds nested repos. It stops only when there are
  none.

## 0.14.1 — 2026-10-06

The skills, agents and docs now use one term for each concept, and `docs/glossary.md` lists the
terms. Four printed strings changed their wording only. Events, flags, config keys and file names
are the same. [commit e9abce6]

## 0.14.0 — 2026-10-06

The phase skills now hold more thinking lenses themselves. [commit cc121f5]

**Changed**
- `design` argues the strongest case for the runner-up before it recommends. It also asks what
  follows from the choice, and whether removing something solves the problem.
- `structured-debug` can propose a reversible stabilizing move in an incident, for your go-ahead,
  before it looks for the root cause.
- `implement` stops and plans again when the same approach failed twice.
- `feature` also scales its steps by the kind of problem: a complex one gets a spike before the PRD,
  a chaotic one is stabilized first.
- `clarify` questions constraints that are stated as fixed, `review` argues for a disputed finding
  before it holds or concedes, and `knowledge-base` reports an empty recall as empty.

**Removed**
- The README no longer recommends the `thinking-skills` plugin: its 39 skills push your skill
  listing past its budget. You can still map a phase to a lens skill in the config section
  **Thinking lenses**.

## 0.13.6 — 2026-10-01

In a journaled project, the phase skills now record their events also when the work has no stream
yet. [commit f347f97]

**Changed**
- `structured-debug`, `route-and-map`, `review`, `design` and `clarify` open a stream with
  `flow-started` when there is none. They name it for the branch that the work takes, even before
  that branch exists. The integration branch is never a stream. A standalone blast-radius question
  starts no flow.
- A known limit: the Stop hook does not catch a missing phase event. It checks only `task-done`,
  `verify-run` and clarify's `gate-decision`.

**Fixed**
- The `phase-entered` that `route-and-map` records is no longer refused on a stream that never
  entered `workspace`.

## 0.13.5 — 2026-10-01

The `review` skill now also runs when you say that you fixed the findings and ask if it is good to
push. [commit 6fb60e2]

**Changed**
- A re-review covers the fix diff only, whatever its size. It checks that each finding is fixed in
  the code, and looks for what the fixes broke. A new regression is Not ready.
- The skill does not run for a docstring or comment edit, or to explain what a diff does.

## 0.13.4 — 2026-09-29

The flow writes a learning into your ledger when it finds it, not at the end. [commit 4ee74b3]

**Changed**
- `structured-debug`, `implement` and `review` append one dated line to the ledger for a reusable
  trap. They use only a ledger that the project already has: the path in the config, or
  `docs/ledger.md`. They never create the file.

## 0.13.3 — 2026-09-28

The `verify` skill now runs on ordinary asks that end in a status, such as "confirm the tests still
pass". [commit 18219f2]

**Changed**
- `verify` runs however small the change is, and also when you paste a test run or CI result.
- It does not run to explain code, for a one-shot "run X and tell me the result", or for a claim
  already settled in the same state.

## 0.13.2 — 2026-09-26

The `structured-debug` skill now runs on two more kinds of bug report. [commit a6be679]

**Upgrade**
- "Just fix it" in a bug report no longer approves a fix. The skill proposes a fix plan and ends its
  turn. Say yes to the plan to get the fix.

**Changed**
- The skill runs on a report that ends in an instruction to fix. It also runs on a pasted stack
  trace with no repo access, and answers that with competing hypotheses.
- It does not run for a feature request or an "explain this code" ask.

## 0.13.1 — 2026-09-26

`structured-debug`, `route-and-map` and `review` now run on plain questions, not only after
`/shipgate`. [commit b70a0a4]

**Changed**
- Ask, for example, "which file most likely has the defect?" or "what could the change at HEAD
  affect?". The skill answers and stops: no branch, no fix plan, no reviewer fan.
- They do not run for a trivial one-line edit. `feature` leaves a standalone question to them.

## 0.13.0 — 2026-09-26

shipgate now computes risk signals from the git history and the import graph. [ADR 0004]

**Added**
- `scripts/signals.py` with `hotspots`, `blast` and `suspects`. It reads the git history of each
  file and, for TS/JS, Python and Go, the import graph. It stores nothing.
- The config section `## Code signals`: the window, the fix pattern and extra excludes.
- `review-workflow.js` takes an optional `fileRisk`. Risk breaks ties after severity and confidence,
  and helps to decide which findings get a refuter. It never changes a severity.

**Changed**
- `route-and-map` shows a **Risk signals** block, `review` briefs carry a risk table, and
  `structured-debug` starts from a ranked suspect list.
- With no git, a shallow clone, an empty history or a language it cannot read, you get one line and
  the phase as before. Fan-in is a lower bound in code with many aliases or dynamic imports.

## 0.12.1 — 2026-09-10

Claude Code no longer reports `hooks.json: unknown key "_comment" ignored` at each session start.
The hooks behave as before. [commit 488f44e]

## 0.12.0 — 2026-09-02

You can run the review and the exploration as Workflow scripts. The default stays as it was.
[commit a14dec0]

**Added**
- The config section `## Orchestration` with `review: agents | workflow` and `explore: agents |
  workflow`. The default is `agents`. On a host without the `Workflow` tool, the flow keeps `agents`
  and records a `deviation`.
- The review workflow checks BLOCKER and HIGH findings with refuters: `verify: none | high-only |
  all`, by default `high-only` with `maxRefuters: 6`. A finding falls only when every requested
  refuter disproves it with a `file:line`.

**Changed**
- The workflow costs as many tokens as the agents: you gain structure, not savings. Use `verify:
  all` only on high-stakes diffs.
- The scripts run their agents one tier below the session.

**Fixed**
- The files that `clarify`, `design`, `review` and `feature` refer to are found after a marketplace
  install.

## 0.11.0 — 2026-09-02

The journal costs less context, checks what it records, and holds an MR/PR that has no review.
[ADR 0002], [ADR 0003]

**Upgrade**
- `mr-opened` is refused unless a `ready` verdict, or your own `gate=publish` / `decision=publish`
  call, stands after the last `task-done`. "Start the next item" cannot publish.
- `append` refuses a payload over 1 KB. Keep the prose in the worklog and put `refs` in the event.
- `append` checks each payload against the shape of its type. It turns old aliases into one name:
  `chosen→decision`, `kind→gate`, `result→outcome`, `tasks→task_ids`, and the verdict `pass→ready`.
- `actor` is now `role[@label]` with a closed set of roles. The default label comes from the session
  id that the SessionStart hook records.

**Added**
- `append --batch` records several events in one call, once per phase boundary.
- `stats` shows who decided. `gate-decision.raised_by` says if you were asked or corrected
  something.
- `flow-completed` ends a stream. A `capture-done` left alone for 48 h also reads as finished.
- The config section `## Worker guardrails`. `model-tiers` pastes it word for word into every worker
  brief.

**Changed**
- The session brief drops finished streams (`--all` shows them) and gives one line to a stream
  dormant for over a week. It shows the checked-out branch's stream first (`status --branch`), with
  five gate decisions, and three for the others.
- There is one stream per issue, named for the branch.

## 0.10.0 — 2026-08-24

New checks for domain types and for ports, and firmer rules for reviews and workers. There are no
new event types. [commit 608d930]

**Added**
- The types round: for new domain shapes, `design` plans a task with declarations only. `implement`
  type-checks them, tests included, reviews them alone and freezes them. A later change escalates
  and lands as a `deviation`.
- The parity gate for a port or migration: `design` declares the allowed differences, and `review`
  adds one more pass that looks for all others.

**Changed**
- The loop from not-ready to fix stops after two rounds and then comes to you.
- The orchestrator may review a trivial diff itself, and records that as a `gate-decision`.

## 0.9.0 — 2026-08-24

Your config can now name the code tools and the thinking lenses that the flow uses. [commit 43ba7e3]

**Upgrade**
- shipgate no longer refers to the `thinking-skills` plugin by name. To have a lens skill invoked,
  map a phase to it in the new config section **Thinking lenses**. By default, the phase applies the
  idea inline.

**Added**
- The config section **Code tooling**: a library-docs tool or MCP for dependency APIs, and an LSP
  tool for symbol navigation. `implement`, `structured-debug` and the worker briefs use them.

## 0.8.0 — 2026-08-20

shipgate can set up a project for you, and it keeps the position of each branch in a journal.
[commit 3dd3b5f]

**Added**
- The `setup` skill interviews you, writes `.claude/shipgate.md` and `.claude/shipgate.json`, and
  creates the flow journal.
- The flow journal records the phase, tasks, verifies and gate decisions of each branch. The
  orchestrator finds its place there and no longer rescans the worklogs.

## 0.7.1 — 2026-08-19

Before `implement` writes integration code by hand, it also checks the dependency's own API and the
siblings in the same module. [commit 3190561]

## 0.7.0 — 2026-08-18

The flow can design the next issue while workers build this one, and can take routine decisions for
you. Includes 0.3.0, 0.4.0, 0.4.1, 0.5.0 and 0.6.0, which have no tag. [commit bfade61]

**Upgrade**
- Everything specific to a project now belongs in its config, `.claude/shipgate.md`.

**Added**
- An autonomy mode in the config, by default `ask`. In `executive`, the orchestrator makes and
  records routine gate decisions. It asks you only about one-way doors, scope changes,
  security-sensitive areas and true 50/50s.
- Design-ahead: while workers build one issue, the orchestrator specs the next one with you. It
  checks a queued design again against what merged. An epic now stops before merge and build, not
  before design.
- The ledger: one project-wide list for learnings during the flow. Capture moves each one to a
  target that the config declares, or drops it.
- `structured-debug` finds the commit that introduced a bug, proves it, and reports it in a comment
  on the tracker issue. The optional **Bug provenance** line in the config says where the comment
  goes; the default is the bug's issue.
- An optional **MR watcher**: a skill that your project declares watches open MRs/PRs, and its
  events resume the flow. `review` registers blockers and follow-ups with it.
- `model-tiers`, with tiers relative to the orchestrator's model, and `effort` as a second way to
  control cost. Mechanical work runs at `low`.

**Changed**
- Capture runs when the review passes, and never waits for the merge.
- Reviewers report every finding with a confidence and a severity. A separate pass then filters
  them.
- The flow uses one agent when one is enough. It reuses a worker for the same context, and retires a
  degraded one at about 400k tokens or 4-6 rounds.

[old]: https://github.com/worm2fed/pandora/blob/shipgate--v0.63.0/shipgate/CHANGELOG.md
[#1]: https://github.com/worm2fed/pandora/issues/1
[#2]: https://github.com/worm2fed/pandora/issues/2
[#4]: https://github.com/worm2fed/pandora/issues/4
[#7]: https://github.com/worm2fed/pandora/issues/7
[#9]: https://github.com/worm2fed/pandora/issues/9
[#10]: https://github.com/worm2fed/pandora/issues/10
[#11]: https://github.com/worm2fed/pandora/issues/11
[#13]: https://github.com/worm2fed/pandora/issues/13
[#14]: https://github.com/worm2fed/pandora/issues/14
[#15]: https://github.com/worm2fed/pandora/issues/15
[#16]: https://github.com/worm2fed/pandora/issues/16
[#17]: https://github.com/worm2fed/pandora/issues/17
[#18]: https://github.com/worm2fed/pandora/issues/18
[#19]: https://github.com/worm2fed/pandora/issues/19
[#20]: https://github.com/worm2fed/pandora/issues/20
[#21]: https://github.com/worm2fed/pandora/issues/21
[#22]: https://github.com/worm2fed/pandora/issues/22
[#23]: https://github.com/worm2fed/pandora/issues/23
[#24]: https://github.com/worm2fed/pandora/issues/24
[#25]: https://github.com/worm2fed/pandora/issues/25
[#26]: https://github.com/worm2fed/pandora/issues/26
[#27]: https://github.com/worm2fed/pandora/issues/27
[#28]: https://github.com/worm2fed/pandora/issues/28
[#29]: https://github.com/worm2fed/pandora/issues/29
[#31]: https://github.com/worm2fed/pandora/issues/31
[#32]: https://github.com/worm2fed/pandora/issues/32
[#34]: https://github.com/worm2fed/pandora/issues/34
[#35]: https://github.com/worm2fed/pandora/issues/35
[#39]: https://github.com/worm2fed/pandora/issues/39
[#40]: https://github.com/worm2fed/pandora/issues/40
[#43]: https://github.com/worm2fed/pandora/issues/43
[#45]: https://github.com/worm2fed/pandora/issues/45
[#46]: https://github.com/worm2fed/pandora/issues/46
[#51]: https://github.com/worm2fed/pandora/issues/51
[#52]: https://github.com/worm2fed/pandora/issues/52
[#55]: https://github.com/worm2fed/pandora/issues/55
[#58]: https://github.com/worm2fed/pandora/issues/58
[#60]: https://github.com/worm2fed/pandora/issues/60
[#61]: https://github.com/worm2fed/pandora/issues/61
[#81]: https://github.com/worm2fed/pandora/issues/81
[#85]: https://github.com/worm2fed/pandora/issues/85
[#87]: https://github.com/worm2fed/pandora/issues/87
[#95]: https://github.com/worm2fed/pandora/issues/95
[#98]: https://github.com/worm2fed/pandora/issues/98
[#102]: https://github.com/worm2fed/pandora/issues/102
[#104]: https://github.com/worm2fed/pandora/issues/104
[#105]: https://github.com/worm2fed/pandora/issues/105
[#106]: https://github.com/worm2fed/pandora/issues/106
[#107]: https://github.com/worm2fed/pandora/issues/107
[#109]: https://github.com/worm2fed/pandora/issues/109
[#110]: https://github.com/worm2fed/pandora/issues/110
[#113]: https://github.com/worm2fed/pandora/issues/113
[#117]: https://github.com/worm2fed/pandora/issues/117
[#122]: https://github.com/worm2fed/pandora/issues/122
[#124]: https://github.com/worm2fed/pandora/issues/124
[#131]: https://github.com/worm2fed/pandora/issues/131
[#133]: https://github.com/worm2fed/pandora/issues/133
[#137]: https://github.com/worm2fed/pandora/issues/137
[#138]: https://github.com/worm2fed/pandora/issues/138
[#142]: https://github.com/worm2fed/pandora/issues/142
[#144]: https://github.com/worm2fed/pandora/issues/144
[#149]: https://github.com/worm2fed/pandora/issues/149
[#150]: https://github.com/worm2fed/pandora/issues/150
[#164]: https://github.com/worm2fed/pandora/issues/164
[#167]: https://github.com/worm2fed/pandora/issues/167
[#173]: https://github.com/worm2fed/pandora/issues/173
[#182]: https://github.com/worm2fed/pandora/issues/182
[#187]: https://github.com/worm2fed/pandora/issues/187
[commit 0046787]: https://github.com/worm2fed/pandora/commit/0046787eccbe54ae3f010341e24cfda94d7f7647
[commit 18219f2]: https://github.com/worm2fed/pandora/commit/18219f241a74e64bcd8610662c7daebbbe60c40e
[commit 1f54e8e]: https://github.com/worm2fed/pandora/commit/1f54e8e81a4715b1504f872302183bc51632da2e
[commit 2051fc0]: https://github.com/worm2fed/pandora/commit/2051fc00e0bca1e193b39be46a1da18b0b966b0b
[commit 3190561]: https://github.com/worm2fed/pandora/commit/31905612b548edca331128e9cee4fe533690f3ed
[commit 3dd3b5f]: https://github.com/worm2fed/pandora/commit/3dd3b5f768b0a79256d272a3c258307389bd31f1
[commit 43ba7e3]: https://github.com/worm2fed/pandora/commit/43ba7e3b87165afad4a4c70a044e58d473bb16c6
[commit 4789dd6]: https://github.com/worm2fed/pandora/commit/4789dd6eb25b4ad3534736345594770df373abe4
[commit 488f44e]: https://github.com/worm2fed/pandora/commit/488f44e2d899570d788161e3136be86ffab30d66
[commit 4ee74b3]: https://github.com/worm2fed/pandora/commit/4ee74b3ddaa4c74f4856d0419247745152dc81a3
[commit 608d930]: https://github.com/worm2fed/pandora/commit/608d930478b3ee5e6effb1833d3883bbd16f211d
[commit 643e7f5]: https://github.com/worm2fed/pandora/commit/643e7f58be69eb716e9066f1940af863d5bc2d34
[commit 6fb60e2]: https://github.com/worm2fed/pandora/commit/6fb60e2d0b7ee103c3ea16e9c7329d9530595232
[commit a14dec0]: https://github.com/worm2fed/pandora/commit/a14dec0f8a6df11d974a565bbe37975f22935bd1
[commit a6be679]: https://github.com/worm2fed/pandora/commit/a6be67938220d1d093cbd5eb4cfa606d35831659
[commit b70a0a4]: https://github.com/worm2fed/pandora/commit/b70a0a477d59080941013e28c2714b704f0a329c
[commit ba6e35b]: https://github.com/worm2fed/pandora/commit/ba6e35bd6b98d90acd06d141b92e23627e414fc5
[commit bfade61]: https://github.com/worm2fed/pandora/commit/bfade6198307969b5709957473d7769a9ed64cf6
[commit c5cab8b]: https://github.com/worm2fed/pandora/commit/c5cab8bd413b647558a5c0758791f8ffd767f30e
[commit cc121f5]: https://github.com/worm2fed/pandora/commit/cc121f59192731513518490a3fa3027358d3f77d
[commit d72bea1]: https://github.com/worm2fed/pandora/commit/d72bea11e9d30eadfc5ebfc3b38daec546e412ac
[commit e9abce6]: https://github.com/worm2fed/pandora/commit/e9abce6142caf63a750ef93c7b2983b5dcb4f5f5
[commit f347f97]: https://github.com/worm2fed/pandora/commit/f347f974b3efdd402a28f19a5403149d75e52463
[ADR 0002]: docs/adr/0002-implied-phase-transitions.md
[ADR 0003]: docs/adr/0003-session-attribution-via-current-session.md
[ADR 0004]: docs/adr/0004-code-signals-on-demand-stdlib-script.md
[ADR 0005]: docs/adr/0005-session-label-from-the-shell-environment.md
[ADR 0006]: docs/adr/0006-output-style-rule-as-a-repeated-callout.md
[ADR 0007]: docs/adr/0007-codegraph-as-detected-structure-provider.md
[ADR 0008]: docs/adr/0008-artifact-authorship-resolved-at-read-time.md
[ADR 0009]: docs/adr/0009-the-journal-computes-the-hud-position.md
[ADR 0010]: docs/adr/0010-a-user-row-records-its-writing-session.md
[ADR 0011]: docs/adr/0011-a-map-without-signals-records-its-own-deviation.md
[ADR 0012]: docs/adr/0012-the-canon-reviewer-loads-the-style-skill-itself.md
[ADR 0013]: docs/adr/0013-signals-emits-the-ranking-the-journal-carries.md
[ADR 0014]: docs/adr/0014-a-finding-disposition-is-recorded-when-it-is-decided.md
[ADR 0015]: docs/adr/0015-the-user-approves-a-publish-outside-the-model-tools.md
[ADR 0017]: docs/adr/0017-re-export-edges-are-added-beside-the-graph.md
[ADR 0018]: docs/adr/0018-config-layers-resolve-per-section-nearest-first.md
[ADR 0019]: docs/adr/0019-the-boilerplate-recogniser-is-a-script-with-an-anchor-catalogue.md
[ADR 0020]: docs/adr/0020-the-stop-gate-binds-a-worklog-the-way-position-does.md
[ADR 0021]: docs/adr/0021-the-handoff-brief-is-computed-not-written.md
[ADR 0022]: docs/adr/0022-the-context-nudge-rides-the-posttooluse-bash-hook.md
[ADR 0023]: docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md
[ADR 0024]: docs/adr/0024-the-status-brief-prints-the-bound-streams-and-a-count.md
[ADR 0025]: docs/adr/0025-close-out-and-sweep-are-computed-from-observed-evidence.md
[ADR 0026]: docs/adr/0026-the-close-out-runs-local-steps-and-asks-once.md
[ADR 0027]: docs/adr/0027-journal-py-is-an-entry-point-over-a-package.md
[ADR 0028]: docs/adr/0028-settings-live-in-shipgate-json-and-layer-per-key.md
[ADR 0029]: docs/adr/0029-clarify-confirms-its-risky-assumptions-in-one-batch.md
[ADR 0030]: docs/adr/0030-the-publish-digest-is-computed-and-rides-the-publish-question.md
[ADR 0031]: docs/adr/0031-a-ui-task-is-done-with-screenshots-on-disk.md
[ADR 0032]: docs/adr/0032-the-bash-hooks-log-each-observed-run-by-session.md
[ADR 0033]: docs/adr/0033-a-verify-run-names-its-commands-and-the-journal-records-what-it-saw.md
[ADR 0037]: docs/adr/0037-a-shape-lens-reviews-the-type-surface-and-proposes-the-shape.md
[ADR 0038]: docs/adr/0038-the-shape-rules-stay-in-astrolabe-and-shipgate-owns-the-review-contract.md
[ADR 0039]: docs/adr/0039-a-skill-description-names-the-ask-and-each-trigger-has-one-owner.md
[ADR 0040]: docs/adr/0040-setup-runs-only-when-the-user-invokes-it.md
[ADR 0041]: docs/adr/0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md
[ADR 0042]: docs/adr/0042-skill-text-is-cut-on-a-measured-ablation-and-harmful-text-goes-first.md
[ADR 0045]: docs/adr/0045-the-workflow-scripts-are-passed-as-a-scratchpad-copy.md
[ADR 0046]: docs/adr/0046-the-artifact-graph-is-built-per-call-and-never-stored.md
[ADR 0047]: docs/adr/0047-a-deviation-names-its-kind.md
[ADR 0048]: docs/adr/0048-the-retro-counts-in-a-command-and-proposes-in-a-user-only-skill.md
[ADR 0049]: docs/adr/0049-a-retro-reads-other-journals-by-path-as-counts-only.md
[ADR 0050]: docs/adr/0050-a-retro-records-no-event-and-its-trend-is-a-recount.md
[ADR 0051]: docs/adr/0051-a-session-records-its-maximum-context-at-its-end.md
[ADR 0052]: docs/adr/0052-the-orchestrator-skill-is-named-flow.md
[ADR 0053]: docs/adr/0053-a-lead-stream-is-marked-when-it-opens-and-lifts-no-gate.md
[ADR 0054]: docs/adr/0054-a-lead-records-its-briefs-and-next-steps-as-events.md
[ADR 0055]: docs/adr/0055-a-lead-stream-renders-as-a-lead-computed-from-its-children.md
[ADR 0056]: docs/adr/0056-a-lead-resumes-through-a-skill-that-only-the-user-starts.md
[HUD ADR 0004]: https://github.com/worm2fed/pandora/blob/main/shipgate-hud/docs/adr/0004-a-session-binds-to-a-stream-only-on-evidence.md
[HUD ADR 0012]: https://github.com/worm2fed/pandora/blob/main/shipgate-hud/docs/adr/0012-the-context-line-reads-the-mod-runtime.md
