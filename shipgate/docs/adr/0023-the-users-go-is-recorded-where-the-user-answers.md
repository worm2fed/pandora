---
type: adr
title: "0023. The user's go is recorded where the user answers, and a commit waits for it"
created: 2026-11-20
updated: 2026-12-24
tags:
  - adr
  - shipgate
  - hooks
status: accepted (amendment B proposed 2026-12-06, revised and accepted 2026-12-24, #106; amendment C accepted 2026-12-13, #58)
date: 2026-11-20
issue: "#22, amended by #52, #106 and #58 (children of #37)"
related:
  - "0015-the-user-approves-a-publish-outside-the-model-tools.md"
  - "0010-a-user-row-records-its-writing-session.md"
  - "0009-the-journal-computes-the-hud-position.md"
  - "../prd/approval-path.md"
  - "../prd/approval-path.worklog.md"
  - "../prd/commit-go-scope.md"
  - "../prd/briefed-pass-hold.md"
  - "0056-a-lead-resumes-through-a-skill-that-only-the-user-starts.md"
  - "../../../shipgate-hud/docs/adr/0010-the-publish-dialog-records-the-approval.md"
---

# 0023. The user's go is recorded where the user answers, and a commit waits for it

> A recorder hook writes the user's go from a question answer and from a typed reply. When
> the reply is free language, the hook writes a witness, and the flow asks one confirming
> question with the gate header. The hook records the click (the amendment of #52 at the
> end). A command gate holds a model's commit, push and MR/PR creation until the stream
> holds a go. No forced event opens a publish. This ADR extends ADR 0015. It replaces items
> 1, 4 and 8 of that ADR where they name two markers and the publish gate only.

Status note: the user ruled on the open points on 2026-11-20, and the lead relayed the
rulings. The user chose three of them: "No, always my go", "Word list, else model reads"
and "On by default". The others are the orchestrator's recommendations. The lead presented
them as defaults, and the user did not object. The PRD lists all ten under "Rulings".
During the build the user ruled on two more points: one publish go covers the commit, the
push and the MR/PR creation ("One go covers all"), and the hook refuses a model's
`journal.py import` ("Hook refuses a model's import", decision 20).

## Context

ADR 0015 let two paths record the user's publish approval: the HUD dialog (`source:
dialog`) and the user's `!` command (`source: shell`). Real use went another way (#22):

- Seven journals hold 3 dialog approvals and 0 shell approvals.
- The flow asked 152 commit or publish questions through `AskUserQuestion`.
- The PreToolUse hook refused 21 appends that tried to record such an answer.
- 13 `mr-opened` events are forced, mostly with the reason "the user approved in
  AskUserQuestion".
- A commit has no gate. 6 of 40 user interrupts hit a commit, an amend or a push.

The approval is real, but it happens where no recorder listens. So the model forces the
event, and a forced path that is the normal path checks nothing.

Three facts about the harness decide what a recorder can do. They come from the hooks
reference and from one interactive probe (Claude Code 2.1.329, auto mode, 37 hook records):

- **PostToolUse fires on `AskUserQuestion`.** `tool_response.answers` maps each question
  text to the selected label. A multi-select joins the labels with `, `. A free-text answer
  arrives as the typed text in the same place.
- **UserPromptSubmit receives `prompt` and no origin field.** It also fires for a subagent
  report, a message from another session and a scheduled task. A subagent report arrives
  inside an `agent-message` tag. A bash-mode line does not fire it. A text that another
  program pastes into the terminal is a prompt, and only a wrapper tag in the text shows it.
- **A subagent's tool call carries `agent_id` and `agent_type`.** A main-thread call carries
  neither.

Two more facts come from the same probe. A PreToolUse `ask` decision shows the permission
dialog in auto mode. The hook process carries the session id in its environment.

A probe on a scratch journal of 0.26.0 shows a second way around the publish rule. A
forced `review-verdict` with `verdict: ready` exits 0. A plain `mr-opened` after it exits
0, and `status --json` prints `publish` as authorized by that verdict.

Real use adds three constraints:

- The user approves by a question answer, by a typed reply, and by the HUD dialog. A typed
  reply is often free language: "it can go", "commit and start the next batch".
- In a lead and teammate setup, the user answers in the lead's session. The teammate's
  session never sees the answer. Both sessions write one journal.
- The user answers several steps with one reply.

The threat model of ADR 0015 stands. The goal is a net against a flow that forges the go
through its tools. It is no defence against deliberate circumvention.

## Decision

1. **The go.** A go is the user's approval of one gate on one stream. The gates are
   `commit` and `publish`. A go is a `gate-decision` with `gate: <gate>`, `decision:
   <gate>`, `raised_by: user` and a `source` marker. A publish go also satisfies the commit
   gate. A go lasts until the stream's next `task-done`. (Amended 2026-12-24, #106: B2, B12 and
   B14 say when a go ends.)
2. **Five markers** (four since the amendment, which retires `read`). `source` is one of
   `dialog`, `shell`, `question`, `prompt` and `read`. `question` marks an exact go from a
   question answer. `prompt` marks an exact go from a typed reply. `read` marks a go that
   the model recorded after it read a witnessed reply. The first four rows have the actor
   `user`. A `read` row has the actor of the session that read the reply. The meaning of
   `dialog` and `shell` does not change.
3. **The go request.** A new event, `go-requested`, records that a session put one gate of
   one stream to the user. It keeps the question text. The model writes it with a normal
   `append`, because a request authorizes nothing. Any session can write it for any live
   stream (narrowed 2026-12-24, #106: B7). A request is open until a marked user decision at that gate or a witness of the
   request lands on the stream.
4. **A reply answers every open request of its own session.** A reply is a question answer
   or a typed prompt. For each open request the reply is an exact go or it is not. The
   recorder writes an exact go for each request the reply matches. It writes a witness for
   every other open request of the session. So no request waits for a later `yes`.
5. **The exact go of a question answer.** A question is a gate question when its header is
   `commit` or `publish`, in any case. An answer that equals the gate word is a go for the
   open requests at that gate. In a multi-select, each selected label that names a live
   stream is a go for that stream. No other answer is an exact go.
6. **The exact go of a typed reply.** Only a whole-prompt match against a built-in word
   list is an exact go. The match ignores case, outer space and one closing period or
   exclamation mark. A gate word (`commit`, `publish`, `push`) is a go for the open
   requests at that gate. A general word (`all`, `yes`, `y`, `ok`, `go`, `approve`) is a go
   for every open request of the session. Neither the hook nor the journal reads free
   language.
7. **The witness.** A new event, `reply-witnessed`, records that the user replied to one
   open request with a reply that is no exact go. It names the request, the gate, the
   session and the way the reply came. It holds no text. Only the recorder writes it. The
   recorder tells the model which witnesses the reply left.
8. **The read go** (the amendment replaces it with the confirming question). The model
   reads the witnessed reply. When the reply approves the gate, the model appends a go with
   `source: read`, `witness: <seq>` and `words`, the user's approving words in at most 200
   characters. It asks no confirming question. The journal refuses the append unless all of
   these hold: the witness is on the same stream; its actor is the hook; its gate is the
   gate of the go; it is later than the stream's last `task-done`; no other go names it;
   the appending session is the witness's session. `--force` never waives this check. The
   go rule checks the witness again when it reads the stream. So a go without a real reply
   of the user after the request stays impossible through a normal tool path.
9. **A gate word with no open request** is a go for the stream the session drives: the
   live stream that the session last wrote to. Any other reply with no open request records
   nothing, and nothing witnesses it.
10. **What is no reply.** A prompt that starts with a tag is no reply: a subagent report, a
    message from another session, a relayed text in a wrapper. It records nothing, and it
    closes nothing.
11. **Who writes the record.** One hook script, the recorder, runs on UserPromptSubmit and
    on PostToolUse with the matcher `AskUserQuestion`. It passes the reply to the journal
    subcommand `reply` on stdin. `reply` only plans: it prints the rows and writes nothing.
    The recorder then writes the rows with the existing `append`. So the journal owns the
    word list and the matching, and the model gets no new command that writes a go or a
    witness. A typed text longer than 32 characters never leaves the hook. No row of the
    recorder holds the text of a prompt.
12. **A marker file keeps the prompt path cheap.** When the journal appends a
    `go-requested`, it creates an empty file for the appending session beside the journal
    database. The recorder runs the journal for a prompt only when that file exists, or
    when the prompt has at most 32 characters. It removes the file when the session has no
    open request left. The file is a hint and never a rule: a stale file costs one journal
    run, and a lost file costs one more go request.
13. **These rows do not bind a session.** A `go-requested` row, a witness and a
    `gate-decision` with the marker `question`, `prompt` or `read` do not count when the
    journal decides which stream a session drives. So a lead that records a go for five
    streams keeps its own position, and its Stop gate does not change. This narrows ADR
    0010 for these rows only.
    *Amended 2026-12-13 (#58, ADR 0056 amendment A):* a `gate-decision` at the gate
    `close-out` or `security-review`, a `flow-completed` and a `flow-abandoned` bind no
    session either.
14. **The command gate.** The PreToolUse hook on Bash holds four commands of the model:
    `git commit` needs a go for the commit gate, and `git push`, `gh pr create` and
    `glab mr create` need a go for the publish gate. The hook resolves the branch of the
    directory the command acts on, and the journal subcommand `authorize` answers for that
    branch's live stream. With no go the hook returns `deny`. The reason names the stream,
    the gate and the ways forward. A subagent's call meets the same rule, and its reason
    tells it to hand the question back.
15. **Where the command gate does nothing.** A project with no sidecar. A branch with no
    live stream. A project whose sidecar sets `enforce.command_gate` to false: the gate is
    on by default. A command that is none of the four: the hook then reads no file. A hook
    crash, a timeout or a journal that cannot be read passes the command.
16. **The command gate asks for the user.** A ready verdict opens no commit, no push and
    no MR/PR creation. `mr-opened`, `status --json` and the HUD keep the rule of ADR 0015:
    a ready verdict or the user's publish go. `status --json` and `position --json` add
    `go`, the user-only answer for each gate.
17. **No forced event opens a publish.** `--force` does not waive the `mr-opened` rule,
    and the refusal no longer offers it. A forced ready verdict does not authorize a
    publish: the publish rule skips a `review-verdict` that carries `forced`. An MR/PR that
    the user opened by hand on an unreviewed stream takes a go, as any publish does.
18. **The forgery net grows with the gates** (the amendment removes the exception). The
    PreToolUse hook refuses a model's append of a user decision at the commit gate, as it
    does at the publish gate. It refuses a model's append of a `reply-witnessed` event. It
    still refuses a `source` marker at any gate, with one exception: a `gate-decision` with
    `source: read` and an actor that is not `user` passes the hook, and the journal checks
    its witness.
19. **`stats` counts the go records by marker.** So the share of read go records is
    visible, and a retro can audit them against their witnesses. (Since the amendment a
    read row is no go, so `stats` does not count it.)
20. **A model's `journal.py import` is refused.** `import` writes the rows of a file with
    no shape, gate, read-go or actor check, so a model could write the user's go with its
    Write tool and one import (the security review of the build, finding 1). The
    PreToolUse hook refuses any `journal.py import` a model runs, whatever the file. The
    refusal says that the user runs the import with `!` when moving a journal between
    machines. The user ruled for this on 2026-11-20: "Hook refuses a model's import".
    A crash of the forgery net on a line that names `journal.py` and `import` refuses it,
    as a crash on a publish append does (ADR 0015).
21. **A model's command that runs the recorder script is refused** (the amendment keeps
    "a line that names the script" as it is; A6). The recorder,
    `hooks/reply.py`, is a script. A model could run it from its own Bash call with a
    forged payload (`{"prompt": "publish"}`), and its child journal runs would write the
    user's go, since PreToolUse never sees them (the built-in security review of the
    build commit, MEDIUM). The PreToolUse hook refuses a command that runs it: as the
    program, as a Python's script word, or through a script word it cannot read on a line
    that names the script. A crash of the forgery net on a line that names the script
    refuses it too. A runner module that runs the path after it (`python3 -m cProfile`,
    `profile`, `trace`, `pdb`) counts, and so do the wrappers `arch` and `xcrun` (the
    security review of the amended commit). It stays a net, as ADR 0015 accepts. Accepted
    limits: a copy of the
    script, a script of the model's own that drives the journal, and a nested `claude`
    session that resumes the parent session and fires its real hooks (not probed). The
    user ruled for this on 2026-11-21: "Hook refuses running the script". This qualifies
    decision 11: the model gets no new command that writes a go or a witness, because the
    hook refuses the one script that does.

## Alternatives considered

- **A fixed word list only, and a confirming question for any other reply.** This was the
  first design. It keeps the model out of the decision. But the user approves in free
  language, and a second question for "it can go" is the friction this issue removes. The
  user ruled for the read go. (The amendment returns to this design.)
- **The model reads every reply, and no word list exists.** The common short replies would
  then also rest on the model's reading. The word list keeps them deterministic, and a test
  pins it.
- **A read go with no witness.** The model would then record the go on its own word, which
  is the forged path of #22 under a new name. The witness ties each read go to one real
  reply after one recorded request.
- **A check of the turn's prompt id in the PreToolUse hook.** The hook could let a read go
  through only in the turn that the witnessed reply started. This bounds a late reading.
  But it puts a journal query and a rule into the hook. The last `task-done`, the single
  use and the session bound the read go without it.
- **The native permission dialog instead of a refusal.** A PreToolUse `ask` shows the
  dialog in auto mode, and the model cannot answer it. But it asks the user a second time
  after a typed `commit`. It appears in a teammate's pane, where the user does not look.
  And it leaves no record for `mr-opened`.
- **Question answers only, with no UserPromptSubmit hook.** This adds no hook event. But a
  typed reply is a main way the user approves, and it would then meet a refusal.
- **No go request: the reply names its streams.** A question can carry the stream in its
  text. A typed `all` cannot. And a lead's session drives another stream than the one the
  user approves. The request is the one record that gives a short reply its meaning.
- **A `reply` subcommand that writes the rows itself.** It saves one process per recorded
  reply. But the model could then call it with a forged prompt, and the lexer of ADR 0015
  would need a new rule to refuse that call.
- **One journal run for every prompt, with no marker file.** It needs no second place for
  state. But it costs a process on every prompt of a journaled project, and most prompts
  answer no request.
- **Drop the verdict branch of the publish rule.** `mr-opened` and the HUD would then ask
  for the user's go only. This is one rule for every publish. But it changes what the HUD
  holds, and a PR that the user opened by hand on a reviewed stream would need a second
  approval. The command gate already asks for the go before a model's push.
- **Keep force with a reason.** The reason was free text, and 13 forced events used it as
  the normal path.
- **Read the transcript at the commit.** The PreToolUse hook could look for the user's last
  message there. The transcript format is no contract, and the file is large.
- **Move the shell lexer into its own module first.** The command gate and the forgery net
  share the lexer, so one module each would be cleaner. But the move changes about 1,100
  lines in the hook with the highest fix rate, in the same release as two new rules.

## Consequences

- The plugin gains one hook event, UserPromptSubmit, and one PostToolUse matcher. Both run
  in every project. Off a journaled project each does a few `stat` calls and exits.
- On a journaled project a prompt costs a journal run only when the session has an open
  request or the prompt is short. The build measures both cases against a budget.
- A project with a running flow meets the command gate at upgrade. Its next commit needs a
  go.
- An unattended run has no user, so it gets no go. Such a project turns the command gate
  off in its sidecar.
- The model decides what a free-language reply means. The journal holds the witness, the
  quoted words and the marker, so a wrong reading is visible after the fact. It is not
  prevented. (The amendment removes this: the user's click decides.)
- A caller that forced `mr-opened` or forced a ready verdict to publish now meets a
  refusal. The CHANGELOG says so.
- The flow text changes: the skills record a go request, ask with the gate header, and
  record a read go from a witness. A session that asks for another session's stream records
  the request itself. The change is judged on both session models in use.
- shipgate-hud needs no change to work. Its refusal text still names the dialog and `!`
  only, so a follow-up updates it.
- Known limits, accepted:
  - A commit that another command makes is not held: `git merge`, `git rebase`,
    `git cherry-pick`, `git revert`, an alias, a script. Opaque text such as `sh -c "$X"`
    passes, as in the HUD's scan.
  - The command gate's fast path reads the raw command text, so a spelling with split
    quotes (`git c''ommit`, `gh pr cr""eate`) passes unread: the same class as the raw-text
    fast path of ADR 0015's forgery net.
  - A push is judged against the branch of its directory, not against its refspec.
  - A program that pastes a bare word into a session's terminal forges a reply. A relay
    inside a wrapper tag does not.
  - A free-language reply that comes before the go request leaves no witness. The flow
    then records the request and asks again.
  - A session that asks two things in one message can read a `yes` as the go. The go
    request and its question text stay in the journal for an audit.
  - The shape of a scheduled task's prompt is not probed. A scheduled prompt that is a bare
    gate word records a go.
  - A ready verdict still authorizes `mr-opened` and the HUD's gate. The verdict rests on
    `verify-run`, which is a claim until #27.

## Amendment (2026-11-21, #52): a confirming question replaces the read go

Status: accepted. The user ruled on #52, and the lead relayed the ruling. The release is
0.28.1. 0.28.0 is on `main` and gets no tag.

### Context

The two-turn check of SC-010 ran after the merge of 0.28.0 and before any tag, on both
session models. Both runs recorded the go request, asked with the header `Commit` and got
the recorder's witness of "it can go". Both runs then failed the read go and the commit.
Claude Code's auto permission mode refused the model's `append` of the read go: its
classifier read the call as the model recording its own approval. The hook payloads show
`permission_mode: auto`. The plugin's own hooks did not refuse the append, and neither
model tried to get around the block.

So the read go cannot work where the user runs the flow. A go that the model writes is the
pattern that auto mode stops, under any marker.

The same release check found a false refusal of decision 21. A Bash call wrote a text file
through a heredoc whose text named the recorder's path. The same call ran `python3` on
another script through a quoted variable path. The hook refused the call as a run of the
recorder, because "the line names the script" read the raw line, heredoc text included.
Only a session that writes text naming the recorder script meets this refusal, which in
practice means shipgate's own development.

### Decision

A1. **An exact go stays a go at once.** Decisions 5 and 6 do not change.

A2. **After any other reply the flow asks one confirming question.** The recorder still
    writes a witness for each open request that the reply does not match. The witness
    still closes that request (decision 4). The recorder's context line tells the model to
    record a new go request, then ask one confirming question with the gate header and the
    gate word as the first option. The line carries the command of the go request. The
    click on the gate word is a question answer, so the recorder records it as an exact go
    with the marker `question` (decision 5). When the answer to the confirming question is
    no go either, the user did not confirm. The flow then records nothing and asks no more.

A3. **The `read` marker is retired.** The journal refuses a `gate-decision` whose `source`
    folds to `read`, with or without `--force`. The PreToolUse hook refuses every `source`
    marker in a model's append, so decision 18 loses its exception. The model writes no go
    row in any form. This replaces decision 8 and the `read` part of decision 2.

A4. **A read row from 0.28.0 is inert.** It stays in the journal, and the journal opens. It
    is no go for any gate, so it authorizes no commit and no publish. `stats` does not
    count it as a go. It still binds no session (decision 13), so a lead's position does
    not change at the upgrade. No migration runs. A go lasts only until the next
    `task-done`, so the worst case is one held commit and one confirming question.

A5. **The hold of the command gate names the confirming question.** A witness of the
    stream at the gate, newer than the last `task-done`, means that the user's reply was no
    exact go. The hold then asks for a new go request and one confirming question. The
    `authorize` reason stays `witness-waits`. (Amended 2026-12-24, #106: B6 says which
    witness counts.)

A6. **A note that names the recorder still counts, and the exemption is rejected.**
    The false refusal of decision 21 stays: the line names the script wherever its raw text
    holds the name, as in 0.28.0. The refusal text adds one sentence: a command that only
    writes text naming the script should write the file with the Write tool. An exemption
    for such a note was built and reviewed in four rounds, and each round found a bypass
    that 0.28.0 refuses. Round 1 forged a `prompt` go end to end through
    `echo "${R:=…/hooks/reply.py}"; python3 "$R"`, and found `read R < <(echo …)` too.
    Round 2 let a note reach a variable through a coprocess, a captured function body, a
    builtin's unquoted heredoc and a misread `$[1<<2]`. Round 3, the built-in security
    review of the commit, found a pipe that ends the line, a `case` pattern inside `$(`
    and a zsh `foreach … end | read`. Round 4 found that the fix for the line-ending pipe
    let a forged `--batch` append through `| 2>/dev/null`. The benefit is small: only a
    session that writes text naming the recorder script meets the refusal. So the hook's
    run detection for the recorder is the rule of 0.28.0, with none of the lexer additions
    the exemption needed. A skip of a command's own program word in the wrapped-line
    scan, meant to stop a second false refusal (an escaped `\|` in a search pattern behind
    an unknown runner), was dropped too. It trusted the wrapper scan to find the program,
    and that scan misreads an option cluster such as `env -vS '<line>'`, whose value
    `env` runs as a command line: the review forged a go through it. Both false refusals
    stay, and #54 holds them.

A7. **A printed go request runs as printed (#55, 0.28.2).** Each refusal and context line
    that tells the model to record a go request prints one full command: `python3`, the
    absolute quoted path of the `journal.py` that wrote the text, `--db`, the append with
    `--stream=` and `--type go-requested`, and a payload with the gate filled in. A
    session with no skill loaded then never searches the disk, where a plugin cache can
    hold an older copy of the script. The forgery net is the exception: it reads no branch
    and runs no journal, so its text points at the command gate's printed request and
    names its own plugin's journal script. A lookup in that refusal path was rejected,
    because it adds a process to the hook path for a text.

### Alternatives considered

- **Keep the read go, and ask the user to allow it in auto mode.** Every user of auto mode
  would meet the refusal first. An allow rule for the model's own approval is the bypass
  that the classifier stops.
- **The witness keeps its request open, so the click answers the first request.** Then
  every later reply of the session writes another witness until a go lands, and a later
  `yes` to another question is a go. Decision 4 closes requests for this reason.
- **The recorder records the new go request itself.** The model then needs no extra
  append. But the hook would write a row whose question only the flow knows.
- **A go request key that names the witness it confirms.** The journal could then tell a
  confirming question from a first one and print "the user did not confirm". It adds a key
  to the contract for a case that the flow knows from its own turn.
- **Honour an old read row.** It keeps the removed code path alive for rows that only an
  untagged release wrote.
- **Drop the unread-word rule of decision 21.** It closes the false refusal, and it opens
  `R=hooks/reply.py; python3 "$R"` again.
- **Exempt a note from "the line names the script".** Tried in four review rounds of #52
  and rejected (A6): each round found a bypass that 0.28.0 refuses.

### Consequences

- A free-language approval costs the user one click. An exact word costs nothing more.
- The model records no go in any form. Only the recorder, the HUD dialog and the user's
  `!` command write a go.
- The context line names no witness seq. The `<seq:N>` placeholder of the recorder is gone.
- `gate-decision` loses the keys `witness` and `words`. A row that holds them still reads.
- Known limits, accepted:
  - A command that names the recorder's path in data (a heredoc note, an `echo`, a search
    pattern) and also runs Python through an unread script path is refused (A6). Such a
    command writes its file with the Write tool instead.
  - A text-only command that can also run a program (a git alias with `!`, `rg --pre`) is
    read as text, as before. So are `source <(…)`, `bash <(…)` and a name split by quotes
    (`rep''ly.py`). The lexer also does not read a `$( )` inside an unquoted heredoc body,
    a heredoc opened inside `$(` on its operator line, or `$[1<<2]`; a run of the
    recorder hidden there passes. Each passes on 0.28.0 too; a follow-up can close them.
  - A runner that the wrapper table does not know, whose literal argument lexes to a path
    that ends in the script's name, is still read as the recorder. The hook cannot tell it
    from `ssh host 'hooks/reply.py'`.
  - A Python program on stdin (`python3 - <<'EOF'`) is still lexed as a shell script for
    events. A shell example in its text that runs the recorder through a variable is still
    refused.

## Amendment (2026-12-06, revised 2026-12-24, #106): a commit go can cover the build, no new one is asked while one is in force, and a go ends with its work

Status: accepted (shipgate 0.63.0). This is amendment B, with the items B1 to B16. Earlier text that says "the
amendment" means the amendment of #52 (A1 to A7). The user answered four forks of #106 on
2026-12-06 (the scope, the end, the modes, the timing), and the lead relayed them. The lead
ruled on two more (the publish go, the proof), open to the user's veto. The December gate
review decided the build on 2026-12-24 and added the second part, B7 to B11. The user
answered two forks of that part (the refusal, the value `commit`), and the lead ruled six.
The same day the user added the third part, B12 to B16: a publish go outlives its merged PR.
The user answered two of its forks (what a go opens after the MR/PR is open, and a reply that
is no go), and the lead ruled three.
#58 shipped before this amendment, as amendment C: it adds a hold on the publish and changes
no go. The PRD is `../prd/commit-go-scope.md`; the worklog holds the measurement.

### Context

Decision 1 ends a go at the stream's next `task-done`. A build that commits its groups as it
goes asks once per group. In a production project in executive mode, one build opened four
commit dialogs in about two hours. The user answered "commit" four times, and no answer
changed the plan.

Note (2026-12-07): since 0.54.0 the flow texts ask no new commit go while one is in force, so
a build asks once per `task-done` window, not once per commit group (PRD FR-002).

Note (2026-12-24): the flow texts did not do that. In three production journals from
2026-12-08 to 2026-12-22, 17 of 29 consecutive pairs of commit gos (59%) have no `task-done`
between them. Before the text rule the share was 57% (55 of 96). The first step of every ask
is the append of a `go-requested`, and that append reads no go. So the ask always succeeds,
whatever the text says.

Correction (2026-12-26) to the note above: its two shares use different units. The 57% is 55 of
96 commit gos, and the 59% is 17 of 29 pairs. On pairs the share was 72% (55 of 76) before the
text rule and 59% after it, and chance can explain the fall (one-sided Fisher p 0.13). The data
neither shows "no change" nor proves an effect. The decision stands on its own trigger: 3
streams with 3 or more commit gos, against a bar of 2.

Note (2026-12-24, the third part): decision 1 also ends a go too late. A publish go covers one
publish, but only a `task-done` ends it, so it can outlive its merged PR. It opens commits
too. The stream of #106 held such a go for 17 days. In this repo, 107 past branch commits were
made under a go. An end at a suspended or finished stream would have held 0 of them. An end at
`mr-opened` would have held 2, both a merge of main into an open PR. In a production project
with several repositories, 10 of 27 PR streams open two repositories in one go window, and an
end at `mr-opened` would ask each of them again.

The rule was one of the defaults of #22 (PRD `approval-path.md`, ruling 8): the user did not
object, but did not choose it. Neither this ADR nor ADR 0015 states its reason. Three
reasons follow from the text: the go matches the work that the user saw; it bounds stale
rows (A4); and a publish go asked before a later finding must not let the push pass
(`review/references/security-review.md`, step 4; amendment C now holds that push).

This repo's journal shows the other pattern. 48 of 50 go requests are at the publish gate:
the flow commits at the end, under one go. 2 of 50 answers were not the gate word, and 1 of
50 changed the plan, at the publish gate.

### Decision

B1. **A setting chooses how much one commit go covers.** `commit_go` takes `commit`, `task`
    (the default) or `build`. The project file and the user file can set it. The rule is the
    same in `ask` and `executive` mode. B10 defines `commit`.

B2. **A build-scope go stays in force until the stream leaves implement.** With `build`, a
    commit go that the user gives while the stream is in implement covers every commit on
    that stream. A `task-done` does not end it. The first later row of these ends it:
    - a `phase-entered` of a phase other than implement. An implied row counts, so any
      `review-verdict` ends it, `not-ready` included.
    - a scope change: a `deviation` of kind `scope` or `plan-change` (trimmed, any case). The
      flow records one when the plan's tasks or files change after the go.
    - an end of B12 or B14, except the `task-done`. A suspended or finished stream has
      left implement too.

    A return to implement does not bring the go back. This qualifies decision 1 for the
    commit gate only.

B3. **Every other go ends at the next `task-done`, as in decision 1.** A commit go given
    outside implement is a task-scope go. The setting never changes a publish go. B12 and B14
    add earlier ends for every go. A lead stream takes no go (ADR 0053,
    amendment A), so B2 never applies there.

B4. **The journal records the scope on the go's row.** When `append` writes a go at the
    commit gate, with `build` resolved for the project and the stream in implement, it sets
    `scope: build` on the row. The journal owns the key: it drops a caller's `scope` on
    every row at the commit and publish gates, as it drops `recorded_by` (ADR 0010). A bad
    value of the setting counts as `task` and never refuses a go row. The read is bounded and never
    fails: it opens the two settings files only, and a file above 1 MB counts as `task`. A slow or
    failed read in `authorize` would let the command pass (decision 15). The go rule reads the
    row, not the setting. So `status --json` and `position --json` agree with the command
    gate (ADR 0009), and a later change of the setting widens no go on record.
    shipgate-hud reads only `publish`. Its shape does not change. B12 and B14 can change its
    value to `held`.

B5. **The model still writes no go.** No new event and no field that the model writes
    gives a go its scope. Decisions 14, 15 and 18 and the forgery net do not change. The
    rule and the hold text live in the journal. The PreToolUse hook asks `authorize` as
    before (B16).

B6. **The hold says which go ended.** With `build`, in implement, the command gate's hold
    says that one go covers the build's commits. It asks for a question that names the
    plan's commit groups ("Commit C1 to C7 as the plan lists them?"), or the task ids of
    each commit when the plan names no groups. When the newest go for the gate ended at a
    row other than a `task-done`, the hold names the go and the row. Three cases keep the
    text: no go at all, a `task-done` after that row, and a reply that waits for its
    confirming question. A witness asks for a confirming question only when it is newer than
    every go that satisfies the gate and than the last row of B12, and not older than the row
    that ended the newest of those gos. Its text says "holds no go in force", because the
    witness can itself have ended a go. This amends A5.

B7. **The journal refuses a commit go request while a commit go is in force** (the in-force
    refusal). `append` writes no row and no marker file, and exits 4. The text names the go
    (its seq, its time, its question) and says when it ends. It says to commit now and to
    ask the user nothing, and to pass that on when another session works on the stream.
    `--force` does not waive it, and the text says so. This narrows decision 3: a session
    can no longer write a request for any live stream at any time.

B8. **Which go counts for the refusal.** A commit go that opens the commit gate, by the one
    rule of B15. A publish go does not count, although it can open the commit gate: the user
    answered another question. With `build`, in implement, a task-scope go does not count
    either: the new go would cover more. On a lead stream no go
    counts, because the gate holds there whatever go the stream has. `append` refuses the
    request there already (ADR 0053), and a forced one lands, as today.

B9. **The refusal is narrower than the gate, never wider.** Wherever the journal refuses a
    request, `authorize` passes the commit. Wherever `authorize` holds a commit for want of
    a go, the journal takes the request that the hold prints.

B10. **`commit` turns the refusal off.** With `commit_go: commit`, the journal takes every
     request, and the flow asks before each commit. The go itself lasts as with `task`,
     because the command gate cannot count commits. Until the setting says `commit`, the
     refusal wins over an instruction in words that asks for a go per commit. The refusal
     names the value and says that only the user sets it.

B11. **The publish gate has no such refusal.** The publish question carries the digest, which
     is what the user approves. In this repo's journal, 2 of 82 publish requests came under a
     publish go, and both were new publishes. And amendment C can hold a push while the go
     is in force, so "publish now" could be false.

B12. **A go ends with its work.** Beside the `task-done`, these rows end every go of the
     stream, for the commit and for the push: a `flow-suspended`, a `flow-completed`, a
     `flow-abandoned` and a new `flow-started`. So a stream that is revived, or created again
     under the same branch name, asks at its first commit and its first push. The hook asks
     neither the forge nor git: the close-out records an observed merge as `flow-completed`.

B13. **An `mr-opened` ends no go.** One go covers every repository that a stream spans, so the
     commit and the push in the next repository pass after the first MR/PR opens. The refusal
     of B7 reads the same rule: a commit go request after an `mr-opened`, under a commit go in
     force, is refused, and the gate passes the commit.

B14. **A reply that is no go ends an older go, when its question came after that go.** The
     witness names its go request, and the rule compares the seq of that request with the seq of
     the go. Such a witness at the commit gate ends the go, a publish go included, for the commit
     and for the push. So after a "no" to a commit question the push asks again too. At the
     publish gate it ends a publish go and leaves a commit go. The
     confirming question of A2 then gives the new go. A reply to a question from before the go
     ends nothing, because the approval is then the newer word: a publish go closes no commit
     request (decision 4), so such a request can still be open, also in another session.

B15. **One rule.** One pure function names the row that ends a go. `authorize`, `status --json`,
     `position --json`, the digest, `mr-opened` and the refusal of B7 read it. `mr-opened` reads
     every row type that the rule needs. This narrows decision 1 for both gates, and it widens
     nothing: only B2, under `commit_go: build`, lets a commit pass that 0.62.0 holds.

B16. **No hook script changes.** A go is in force or ended as a whole, so a publish go that
     opens the push also opens the commit. The hook's one question per directory, for the
     strongest gate, stays right for a line that commits and pushes (C5). This is why a witness
     at the commit gate ends an older publish go for the push too: else
     `git commit && git push` would pass a commit that the user has just declined.

### Alternatives considered

- **Build scope for every user.** It changes what an installed plugin does on every user's
  machine, with no opt-in.
- **A named set of commits in the go.** The command line names no task, and at PreToolUse
  the index is not the commit when the same line runs `git add`. A count of commits would
  come from a row that the model writes, and the recorder does not compare the shown
  question with the request (decision 5).
- **A scope field on `go-requested`.** The model writes the request, so the model would
  choose the scope.
- **Read the setting when the gate answers.** The fold would need the settings, and a
  change of the setting would widen every go on record.
- **No contract change: commit every group after the build's last `task-done`.** Today's
  rule already lets one go cover them. But groups that share a file then merge into one
  commit, because a split needs interactive staging. It stays a habit the flow can use.
- **End a build-scope go at a new session, at a time limit, or at a file outside the
  worklog's task paths.** A go binds no session (decision 13), and a handoff mid-build is
  normal. The end of implement bounds the go, and the push keeps its own go. The command
  gate cannot see a commit's files before the commit.
- **A notice in place of the refusal (B7).** The append would exit 0 and say that a go is in
  force. The step then looks successful, and the flow's next step is the question. With the
  row written, the open request also waits for a reply, and a later `yes` to another
  question becomes a go.
- **A PreToolUse hook that refuses a question with the header `Commit`.** It also stops a
  question with no request, and a question sent in the same message as the refused append.
  But it adds a hook to every question in every project. It is offered to the user when the
  count after release stays above the bar (PRD SC-010).
- **Two lists, one for the gate and a shorter one for the refusal (B15).** The second round
  had them, because the gate's list was too wide for an answer that says "commit now, ask
  nothing". With the ends of B12 and B14 the gate can use the same list, and one rule cannot
  disagree with itself.
- **An `mr-opened` ends a go for new commits, or for everything (B13).** New work on an open PR
  would then need a new go. But a stream that spans several repositories would answer one more
  question per later repository: 10 of 27 PR streams of a production project. The issue exists to
  remove such questions. It would also change the hook, because `git commit && git push` asks
  about the push only.
- **An `mr-opened` ends a go for its own repository only.** The row names no repository in a
  checked form, and the gate knows the branch only. It stays a follow-up for a case on record.
- **Read the merge from the forge or from git (B12).** It puts a network call or a git call
  into the hook, and git does not show a squash merge.
- **Leave an older go in force after a reply that is no go (B14).** The gate would open a
  commit or a push that the user has just declined.
- **End a ready verdict on the same rows.** It would change what `mr-opened` and shipgate-hud
  accept. The command gate reads no verdict, so the first push asks anyway.
- **Every witness ends the older gos, whatever its question (B14).** An open commit request of
  one session would then end the publish go that the user gave later in another session. The
  user declined nothing there.
- **A witness at the commit gate leaves the push of an older publish go open (B14).** The hook
  would then have to ask about both gates for a line that commits and pushes. No case is on
  record, so one more publish question in that case costs less than a change of the hook.
- **`--force` with a reason as the way to a go per commit (B7, B10).** The model would lift
  the refusal alone. Decision 17 removed the same path from `mr-opened`, because 13 forced
  events had made it the normal one.
- **A sentence that exempts a user's own rule, with no setting.** It is text again, and a
  model can read it as a reason to ask.

### Consequences

- With the default, no row gains a key. A caller's `scope` at the commit or publish gate is
  dropped under every value.
- With every value, the command gate holds more than today: after a row of B12, and after a
  witness. The hook contract changes for every user, and the release note says so.
- A reply to a later question ends the older go when it is not an exact go, also a reply about
  something else. After a "no" to a commit question the push asks again too. The README and the
  changelog entry say both.
- No file under `hooks/` changes, so the no-op path of every hook stays as it is. The change
  of the hook contract still gets the full security review.
- With `task` and `build`, the flow records no commit go request while the user's publish go is
  in force, because the publish go covers the commit (decision 1). A request made there still
  lands (B8). With `commit` the flow asks before each commit, also under a publish go.
- With `task` and `build`, a second commit go request under a go in force is refused. The
  user no longer sees each later commit group before it lands. The digest before the first
  push still shows every commit.
- A user whose own instructions ask for a go per commit sets `commit_go: commit`. Until then
  the plugin's refusal wins. The README and the changelog entry say so.
- With `build`, one answer covers commits whose code the user has not seen when they
  answer. The user approves the plan's groups. The push keeps its own go, and the digest
  before the first push shows every commit.
- A `not-ready` verdict ends a build-scope go. It ends no other go.
- The status brief's settings line shows `commit_go`.
- Known limits, accepted:
  - A refused request leaves no row, so the journal cannot count the refusals. The pairs of
    commit gos with no `task-done` between them are the measure.
  - Under `build`, a typed `commit` with no open request also gives a build-scope go
    (decision 9), and no question named the commit groups. The user opted in to `build`.
  - A `capture-done` ends no task-scope go and no publish go. A commit of the captured
    documents is part of the same work.
  - A ready verdict stays valid until the next `task-done`, also on a revived stream.
    `publish`, `mr-opened` and shipgate-hud read it; the command gate does not.
  - A stream that finishes by age, with no closing row, ends no go. A new `flow-started` does.
  - Under `build`, the scope is fixed at the user's answer, not at the question. A question from
    design that is answered in implement gives a build-scope go. So does a setting that changes
    to `build` before the answer. The push stays held.
  - `journal.py import` renumbers the rows, and a witness keeps the old number of its request.
    So B14 can miss a reply that was no go, or end a go that is in force. Only the user runs an
    import.
  - When one branch name matches two live streams, the refusal of B7 can name another stream
    than the gate asks about. The gate then holds and prints the right request.
  - A new commit on an open PR with no `task-done` before it still passes on the older go, and
    so does its push. A PR can also merge while its stream stays open. B12 closes the case of a
    suspended, finished or re-created stream.
  - The model can still open a question with no request. In its own stream the click then
    records a go with no request (decision 9). `journal.py retro` counts such a go.
  - A question sent in the same message as the refused append can still open: the docs of
    Claude Code do not say. The flow texts send the request on its own.
  - `append --batch` stops at a refused line, as at any refused line. The lines before it are
    on record, and the error names the line.
  - The setting comes from the settings file above the directory the command runs in, as every
    setting does. A request run outside the project reads the user's file or the default.
  - A commit of files outside the plan passes while a build-scope go is in force, as it
    passes today while a task-scope go is in force. The review sees the diff.
  - A `deviation` of kind `scope` or `plan-change` that the flow writes for another reason also
    ends a build-scope go. It can only end a go early.
  - A flow that never records a review verdict keeps a build-scope go in force through its
    local commits. The push still needs the publish go.
  - A planted journal's go row with `scope: build` covers more commits than a planted row
    covers today. The owner of a checkout controls its own sidecar anyway.

## Amendment (2026-12-13, #58): a briefed security pass holds the publish until the built-in review is on record

Status: accepted. This is amendment C, with the items C1 to C10. The user decided the rule
on 2026-12-07 (issue #58, comment of that day), the waiver path (fork 2, lead stream seq
7781) and the waiver's limit (lead stream seq 7800). The lead ruled the other forks (lead
stream seq 7783 and 7801), and read the user's words of seq 7800 for the fix round (lead
stream seq 7831). This stream's rows are seq 7784 to 7787, 7804 to 7806 and 7832. The PRD is
`../prd/briefed-pass-hold.md`; the worklog holds the replay and the build plan. The binding
part of #58 is ADR 0056, amendment A.

### Context

Since 0.29.0 (#40) `review` runs the security pass twice: a briefed reviewer on the working
tree before the commit, and the built-in `/security-review` on the commit before the push.
Nothing checks that the second run happened:

- The command gate reads the user's publish go only (decision 14). A go asked before the
  built-in run still covers the push after that run finds something.
- In three production journals since 2026-11-22, 2 of 18 PR streams recorded a briefed pass
  and published with no built-in verdict on record. In the 5 days since 2026-12-08, 3 of 4
  production PR streams did.
- In this repo's journal, 1 of 70 `mr-opened` rows went out after a built-in `not-ready`
  verdict, under a publish go asked before that run. 0 of 14 since 2026-12-08 would be held.
- A rule that held every push until a built-in verdict, or until an explicit `kind: none`,
  would have held 14 of 18 production PR streams. 12 of them recorded no `security_review`
  key at all, and a journal cannot say whether they owed one. The user rejected that rule.

The two orders of the gates both stay valid. This repo asks the publish go before the
built-in run (47 of 47 streams with a built-in verdict). A production project asks it after
the run, as `review/references/security-review.md` step 4 says.

### Decision

C1. **A briefed pass.** A stream records a briefed pass when it holds a `review-verdict`
    whose `security_review.kind` is `briefed`, at any position, with any verdict value,
    forced or not. A stream that records no briefed pass is never held by this amendment.

C2. **Two holds.** On a stream that records a briefed pass, read the rows after its last
    `task-done` (all of its rows when it has none):
    - **The not-ready hold.** The newest `review-verdict` there, a forced `ready` left out,
      says `not-ready`. A newer ready verdict or a new `task-done` ends it.
    - **The owed hold.** There is no not-ready hold, and no `review-verdict` there has
      `security_review.kind: builtin`, `verdict: ready` and no `forced` key and is also
      newer than the stream's newest built-in `not-ready` verdict, forced or not (the user's
      decision of round 3, lead stream seq 7956). A ready built-in verdict that is newer
      than both ends it. It has two names:
      - **The finding hold** (`builtin-finding`): the stream holds a built-in `not-ready`
        verdict, forced or not, at any position, and no ready built-in verdict with no
        `forced` key comes after it. Only a ready built-in run ends it.
      - **The skipped-run hold** (`security-review`): every other owed hold. The user's
        waiver (C3) also ends it.

    A fix round ends with a `task-done`, so each fix round after a built-in verdict owes a
    new built-in run on its commit. A forced ready built-in verdict ends no hold (§17).

C3. **The user's waiver.** A waiver is a `gate-decision` after the last `task-done` with
    `gate: security-review`, `decision: waived` (trimmed, any case), `raised_by: user`, a
    `source` marker (`dialog`, `shell`, `question` or `prompt`) and the actor role `user`.
    It ends the skipped-run hold until the stream's next `task-done`. It ends neither the
    not-ready hold nor the finding hold: the waiver covers a skipped built-in run, never a
    finding, and a built-in finding voids every waiver until a newer ready built-in verdict,
    also after the fix round's `task-done`. A false positive is closed in a new ready
    verdict that rejects the finding. A waiver is no go for any gate. Today two paths write
    it: the user's own `!` command (`source: shell`) and shipgate-hud's dialog (`source:
    dialog`, HUD ADR 0005 amendment B). The recorder writes none.

C4. **One helper.** One pure function of a stream's rows, in `_journal/approval.py`, names
    the hold: `not-ready`, `builtin-finding`, `security-review` or none. Three names, not
    two: the finding hold and the skipped-run hold need different ways forward, and
    shipgate-hud offers the waiver on the skipped-run hold only. When two holds apply, the
    helper names one, in this order: `not-ready`, then `builtin-finding`, then
    `security-review`. Right after a built-in `not-ready` verdict, before the fix round's
    `task-done`, the stream holds `not-ready`; after that `task-done` it holds
    `builtin-finding`. The finding hold and the skipped-run hold never apply together.
    `authorize`'s publish branch and `publish_authorization` read it, so the command gate,
    `mr-opened`, `status`, `position` and shipgate-hud agree (ADR 0009).

C5. **The command gate.** At the publish gate, after the lead hold of ADR 0053 A1:
    - with the user's publish go and a hold, `authorize` answers `hold` with the hold's name
      as its reason and no `request_command`;
    - with no go, the answer keeps its reason (`no-go` or `witness-waits`) and its text, and
      the text gains one sentence that names the hold's way forward.

    The commit gate does not change. A line that commits and pushes asks the publish gate
    (decision 14), so the text tells the model to commit on its own first. The PreToolUse
    hook does not change: it reads `verdict`, `message` and `request_command` from
    `authorize`.

C6. **The texts.** The skipped-run hold names: commit on its own when the line also pushes;
    run the built-in `/security-review` on the commit; record its verdict with
    `security_review` of kind `builtin`, its `ref` and its `files`; a finding is a
    `not-ready` verdict and a fix round. Then it says that only the user waives a skipped
    run: with "Publish without the built-in review" in shipgate-hud's dialog, or with their
    own `!` command, which it prints in full. A waiver the user has just given in that
    dialog for this command lets the command run once more. The not-ready hold names the fix
    round (the fix, its `task-done`, the re-review and a new built-in run), the
    false-positive verdict, and says that no waiver applies. The finding hold says that a
    built-in run found something and no ready built-in verdict came after it, that the fix
    commit needs a new built-in run with a ready verdict, and that no waiver applies.
    Neither of these two prints a waiver command. Both say never to record a go or a waiver
    on the user's behalf, and that the user's own `!` command still runs the command.

C7. **`mr-opened`.** `mr-opened` is refused while the stream has a hold, with or without
    `--force` (§17). The refusal names the hold's way forward. A stored row is never checked
    again, so the forced rows of older releases stay as they are.

C8. **The contract.** `publish` in `status --json` and `position --json` is
    `{kind: held, reason: "<hold>"}` exactly when the rule of §16 authorizes (a ready
    verdict or the user's publish go) and the stream has a hold. Every other `held` keeps no
    `reason`. `go` does not change: it stays the user's go only. shipgate-hud reads `reason`
    (HUD ADR 0005 amendment B); its dependency range stays `shipgate >=0.32.0`.

C9. **The model writes no waiver.** The forgery net refuses a model's `gate-decision` append
    that carries `source`, at any gate and with any actor (§18, A3). A waiver row with no
    marker, another marker or another actor ends no hold. So no normal tool path of the
    model ends an owed hold except a ready built-in verdict, and no tool path of the model
    ends the not-ready hold except a ready verdict or a `task-done`, which leaves an owed
    hold. A waiver row binds no
    session (ADR 0056 amendment A).

C10. **The skill texts.** `review/references/security-review.md` states the hold, the fix
     round's new built-in run, the user-only waiver of a skipped run, the finding that voids
     it and the false-positive verdict.
     `review/references/record.md` ("The user's go") gains one sentence on the hold.

### Alternatives considered

- **No waiver: only the user's own `!` push.** The push passes, but `mr-opened` stays
  refused, so the stream cannot record its PR.
- **A `kind: none` verdict ends the hold.** The model writes verdicts, so the model would
  lift the hold alone.
- **A waiver that also ends the not-ready hold.** The user rejected it: a click would then
  publish past a finding.
- **A waiver that ends the owed hold on the fix commit after a built-in finding.** The lead
  rejected it from the user's words ("until a fix round and a new built-in run"): a click
  would then publish a fix that no built-in run has read.
- **Two hold names and a `waivable` flag.** One more key that must agree with the name.
- **A briefed pass counted only after the last `task-done`.** A fix round whose re-review
  skips the briefed pass would drop the hold.
- **Hold on a built-in `not-ready` of a stream with no briefed pass.** It is outside the
  user's stated limit.
- **`--force` with a reason waives the hold on `mr-opened`.** The model would lift it alone.
- **A text-only HUD change.** The dialog would offer "Approve publishing", whose go ends no
  hold, and ask again after each approval.
- **A separate top-level key beside `publish`.** Two keys that must agree.
- **A waiver from the recorder** (a question header `Security`). An order-free click path,
  but a new word list for the recorder. The user chose the HUD's dialog and the `!` command.
- **A check of the verdict's `ref` against the pushed commit.** Out of scope: the last
  `task-done` bounds the verdict.

### Consequences

- In this repo's order, the push holds once more after the publish go, until the built-in
  verdict is on record. In the production order nothing new holds when the flow ran the
  built-in review.
- A built-in finding now holds a push that the user's go covered before.
- A line that commits and pushes holds until the commit runs alone and the built-in review
  runs on it.
- The command gate runs before the HUD's `tool.check`, as the mod API of Claude Code 2.1.346
  documents it (not probed live). So after a waiver click the command gate's earlier answer
  denies that one call. The model runs the command again, and the text says so.
- `authorize` gains three reasons, `security-review`, `builtin-finding` and `not-ready`. The
  PreToolUse hook reads none of them by name.
- Known limits, accepted:
  - A ready built-in verdict is a claim the model writes, as a ready verdict is today (the
    limit of decision 16). The rule catches a skipped step, not a forged record.
  - A tree that takes `main` in after the built-in verdict, with no `task-done`, still
    counts as reviewed.
  - A forced briefed verdict counts as a briefed pass. It can only add a hold.
  - A waiver row on a lead stream is taken and ends nothing: a lead stream records no
    briefed pass without `--force`, and the lead hold comes first.
  - The user's own `!` push and PR pass under any hold, as they pass every hold. `mr-opened`
    then stays refused until the hold ends. After a built-in finding this means until a
    ready built-in run.
  - A model's own script that drives the journal can still write a waiver, as it can write
    a go (decision 21's accepted limits).
  - shipgate-hud older than 0.15.0 reads the hold as a stream that lacks review: it offers
    "Approve publishing", whose go ends no hold. The command gate still holds.
