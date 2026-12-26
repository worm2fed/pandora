---
type: adr
title: "0033. A verify-run names its commands, and the journal records what it saw"
created: 2026-11-25
updated: 2026-12-26
tags:
  - adr
  - shipgate
  - journal
  - verify
status: accepted
date: 2026-11-25
issue: "#27 (shipgate), child of #37; amended by #81, #104 and #173"
related:
  - "../prd/observed-verify-run.md"
  - "../prd/observed-verify-run.worklog.md"
  - "../prd/observed-run-match.worklog.md"
  - "../prd/unobserved-cause.worklog.md"
  - "../prd/verify-parallel-form.md"
  - "./0032-the-bash-hooks-log-each-observed-run-by-session.md"
  - "./0031-a-ui-task-is-done-with-screenshots-on-disk.md"
  - "./0020-the-stop-gate-binds-a-worklog-the-way-position-does.md"
  - "./0010-a-user-row-records-its-writing-session.md"
---

# 0033. A verify-run names its commands, and the journal records what it saw

> A `verify-run` must carry `commands`, each item with `cmd` and `exit`. The journal
> derives `outcome` from the exit statuses and refuses an `outcome` that disagrees with
> them. At append it looks up each command in the session's run log (ADR 0032) and stores
> `observed: true` or `false`, and `contradicted: true` when a command's newest run ended
> with another exit status. No gate reads the new keys. The event shape changes, a one-way
> door: the user accepted this ADR on 2026-11-25, in a question dialog relayed by the lead.

## Context

Issue #27: 935 of 944 `verify-run` rows in seven journals pass, and every one of 1,320
`task-done` ids has a passing row. The row is a key to the gate, not evidence. Today the
shape requires only `outcome` and `task_ids` (`scripts/_journal/vocab.py:293-298`), and
`_passing_verify_runs` reads only `outcome` (`scripts/_journal/gates.py:57-62`).

The user decided the shape in the clarify dialog of 2026-11-25, relayed by the lead:

- Q2, alternative A: `commands` with `cmd` and `exit` is required. `outcome` is derived
  from the exit statuses, and an `outcome` that disagrees with its own payload is
  refused. A pass that the newest observed run contradicts is stored `observed: false`,
  marked so `stats` can count it, and measured for one month. A gate waits for the
  December review with #42. The reason: a refusal is a new gate, and it misfires after a
  failed run, a fix and a background re-run, because no hook sees a background run end.
- Q4: a row cites a run by the exact command text the model typed plus its exit status.

The code and the data set the rest:

- `list_objects` already validates a list of objects with required keys
  (`scripts/_journal/shapes.py:274-284`). `required` counts only `None` and `""` as
  missing, so an empty list passes. `integers` refuses a negative value and a boolean.
- The 1 KB cap measures the normalized payload of a work stream before the journal adds
  its own keys (`scripts/_journal/append.py:169-178`). `recorded_by` is the precedent for
  a key the journal owns: popped from the caller's payload after the cap check, then set
  (ADR 0010).
- This repository's journal: 263 cited command strings have a median of 46 characters
  and a maximum of 257. Payloads have a median of 273 bytes and a maximum of 807.
- `append` learns the session only from `CLAUDE_CODE_SESSION_ID`
  (`scripts/_journal/sessions.py:46-57`). A subagent's shell gets the parent's id.
- Some checks are no Bash command: a manual UI check, an MCP tool, a read of a file. The
  lead asked for a named way out for them.

## Decision

**The shape.**

```python
"verify-run": {
    "required": ["task_ids", "commands"],
    "enums": {"outcome": ["pass", "fail"]},
    "lists": ["task_ids", "commands"],
    "aliases": {"result": "outcome", "tasks": "task_ids"},
    "list_objects": {
        "commands": {"required": ["cmd", "exit"], "strings": ["cmd"], "integers": ["exit"]},
    },
}
```

An item may carry other keys (`tail`, `ran`), as items do today.

**The outcome.** After the shape check and before the cap check:

- With items in `commands`, the derived outcome is `pass` when every `exit` is 0, else
  `fail`. An absent `outcome` is set to it. A present `outcome` that differs is refused
  as a shape error (`GateViolation`, exit 4), and the message names the exit statuses.
- With an empty `commands` list, `outcome` is required. This is the way out for a check
  that is no Bash command: the row names the check in `scope` and is stored
  `observed: false`.
- `--force` waives neither rule. Like the shape check, they decide whether the row can be
  read at all.

**What the journal records.** After the cap check, as with `recorded_by`, the journal
pops any `observed` or `contradicted` the caller sent. It reads the run log of the session
in `CLAUDE_CODE_SESSION_ID` through `runs_root()` of `hooks/_common.py`: the file
`<session>.jsonl.1`, then `<session>.jsonl`, each opened without following a link, as a
regular file, and read to at most 1 MB in total. It skips a line that is not a JSON object
of the row forms in ADR 0032. It keeps the start rows as a map from `i` to `h`, and the
end rows in file order. For each command:

- The command's hash is `run_fingerprint(cmd)`. Its runs are the end rows whose `i` maps
  to that hash. The newest run is the last of them in file order.
- **matched**: the newest run's exit status equals `exit`.
- **contradicted**: the newest run's exit status differs from `exit`.
- **unmatched**: the command has no run in the log, or there is no session id, or no log.

The row stores `observed: true` when it has at least one command and every command is
matched, else `observed: false`. It stores `contradicted: true` when any command is
contradicted, and leaves the key out otherwise. A forced row is checked the same way.

**What the append prints.** One line per command that is not matched, after the
`appended` line, on stdout:

```text
not observed: `pytest -q` — no foreground run of this exact command in this session; run it in the foreground here and cite it as typed
not observed: `pytest -q` — its newest run in this session exited 1, not 0 (stored as contradicted)
```

The command is shown clipped to 60 characters. The notices change no exit code. (Amended
by #81: the line names why the command is not matched. See the amendment at the end.)

**What reads it.** No gate. `task-done` and the ready verdict keep reading `outcome`, so a
contradicted pass still satisfies them until the December review. `journal.py stats`
counts, per stream and in total: `verify_observed`, `verify_unobserved`,
`verify_contradicted` (a subset of the unobserved) and `verify_unrecorded` (rows with no
`observed` key: before this release, or from an older `journal.py`). It prints the
observed share over the rows that carry the key. The status brief, the position JSON, the
digest and the HUD do not change.

## Alternatives considered

- **Refuse a contradicted pass** (the recommendation sent to the user). It stops a stale
  pass at once. Rejected by the user (Q2): it is a new gate, it misfires after a failed
  run, a fix and a background re-run, and #37 holds gate changes until the December
  review. The mark keeps the data that review needs.
- **`commands` stays optional**, and a row without it is stored `observed: false`. No
  break for any caller. Rejected by the user (Q2): the model would leave the list out,
  and the issue asks for required fields.
- **A refusal for an empty `commands` list.** It forces a command on every row. Rejected:
  a manual UI check, an MCP tool or a read has no command, and a fake command would be
  worse than an honest empty list that `stats` counts as not observed.
- **Refuse a caller's `observed`** in place of replacing it. It tells the model at once.
  Rejected: the `recorded_by` precedent replaces the key silently, and a row from an
  older plugin's skill text must not fail for a key it was never told about.
- **A run id in the payload.** Rejected by the user (Q4): a `tool_use_id` never reaches
  the model as text.
- **A key per command (`commands[].observed`).** Finer detail. Rejected: the append
  notice names the commands at the moment it matters, and `stats` needs one key per row.

## Consequences

- A `verify-run` with no `commands` key is refused from this release. The verify skill's
  example already carries the list, and so does the Stop gate's suggested command
  (`scripts/_journal/check.py:219-224`). About 100 test call sites must add it.
- Rows in journals today stay valid. No reader treats a missing `observed` as false.
  Older plugin versions keep writing the old shape through their own `journal.py`, and
  `stats` counts those rows as not recorded.
- A row from an older `journal.py` can carry an `observed` value that its model typed. The
  new journal cannot tell it from a computed one. No skill tells a model to type it, and
  `stats` counts such a row like any other.
- `observed` proves that the session ran the exact command with the named exit status. It
  does not prove where the command ran, what its exit status means (`pytest | tail`), or
  that the run came after the last edit.
- A run before a new session id is tied to no appending session in the log, so its
  citation counts as not observed. (Correction, 2026-11-25, from the build's probe, T033:
  a Workflow agent's Bash hooks carry the parent's `session_id`, as a subagent's do, so its
  foreground run is in the parent session's log and a citation of it counts as observed.)
- The December review with #42 can decide a gate from `observed` and `contradicted`
  without a new event shape.

## Notes for the December gate review

Added 2026-11-26, at the Capture of #27. Read these before a gate reads `observed` or
`contradicted`.

- **A run past the Bash tool's time limit is never observed.** A foreground Bash run that
  passes the tool's limit (at most 10 minutes) moves to the background, and no hook sees
  its exit code. So the full suite of a large project may never count as observed: the
  suite of this repository takes about 15 minutes, and its runs in the build of #27 moved
  to the background. The verify skill and the README name the case and its remedy (a
  longer timeout, or a narrower run in the foreground); no rule enforces it. Before a gate
  refuses an unobserved pass, count how many unobserved rows cite such a long command.
- **A contradicted row is not always a stale pass.** The user chose to store a
  contradicted pass, not to refuse it, because a refusal misfires after a failed run, a
  fix and a re-run that no hook sees end (a background run, or one past the time limit):
  the newest observed run is then the old failure. Before a gate refuses a contradicted
  row, sample the contradicted rows of the month and sort them into a stale claim and such
  a re-run. A pipe hides a failure the other way (`pytest | tail -5` exits 0 on failing
  tests, so the row is observed and proves nothing); the verify skill now says so.

## Amendment (2026-11-26, #81): the notice names why

Under 0.37.0 one notice covered every unmatched command: "no foreground run of this exact
command in this session". The same words stood for three different facts, so the cause of
issue #81 (the journal read another directory than the hooks wrote) was not visible. The
lead accepted this change on 2026-11-26 (executive).

`observe` now records why the commands are not matched, and the append prints one line per
command that is not matched, with the cause:

```text
not observed: `pytest -q` — this shell has no valid CLAUDE_CODE_SESSION_ID, so no run can be tied to a session
not observed: `pytest -q` — no run log for this session under /home/user/.claude/shipgate/runs
not observed: `pytest -q` — no foreground run of this exact command in this session's log; a run past the Bash time limit moves to the background and is never seen; run it in the foreground here and cite it as typed
not observed: `pytest -q` — its newest run in this session exited 1, not 0 (stored as contradicted)
```

- The first line: the shell has no session id, or one that is no plain token.
- The second line: the session has no log file under the runs root of ADR 0032, as its
  amendment of #81 defines it. With no runs root (`HOME` is unset or not an absolute
  path), the line says so in place of the path.
- The third line: the log exists, and no run of the command's key ended in it. It names
  the case of a run past the Bash tool's time limit, which the notes for the December gate
  review describe.
- The fourth line does not change.

What is stored does not change: `observed`, `contradicted`, the gates and `stats` read the
same keys as before. Rows stored before this change are not rewritten.

## Amendment (2026-12-04, #104): the row stores why it was not observed

**Context.** Issue #104 reported 16 `verify-run` rows in a production project that were
stored `observed: false` after a `/clear`, although the runs were real. The first reading
was a stale session id: the Bash shell would keep the old `CLAUDE_CODE_SESSION_ID` after a
`/clear`, while the hooks log under the new one.

- A probe on 2026-12-04 (Claude Code 2.1.336, Haiku, a nested interactive session under a
  pty, 13 cases) did not show it. The cases were `/clear`, `/compact`, `/resume`, `/branch`,
  `--resume --fork-session`, a start with an id already in the environment, a subagent's
  Bash call, the user's real `HOME` and shell profile, and a SessionStart hook that writes
  the id into `CLAUDE_ENV_FILE` at startup only. In each case the shell's id, the hook
  payload's `session_id` and the run log's file name were the same.
- The reporting project's own journal and transcripts then gave the cause. Both sessions
  logged their runs under their own ids. The 16 rows cited other text than the Bash calls
  that ran: a pipe and a chained `echo` cut away, a command shortened with an ellipsis, a
  placeholder in place of a path. The append printed the `unmatched` notice each time.
- The journal kept no trace of that notice. Only the transcripts could tell a mis-cited
  command from a session that has no log. In this repository's journal, 34 of 177 rows that
  carry `observed` are false. 15 of the 16 sessions behind them also have observed rows, so
  those sessions had a log, and their misses are per command.

The user decided on 2026-12-04, relayed by the lead: store the cause, then close the issue.

**Decision.** The journal owns a third key on a `verify-run`, `unobserved`. Its value names
why the row is not observed:

- `no-session`: the shell has no `CLAUDE_CODE_SESSION_ID` that is a plain token.
- `no-log`: the session has no log file under the runs root, or there is no runs root.
- `unmatched`: the log was read, and it holds no foreground run of the command's key (or
  the command could not be hashed).

The value is the cause that `observe` already computes for the notice (the amendment of
#81). The rules:

- The key is set when at least one command is unmatched. With no session id or no log,
  every command is unmatched, and the value is that cause. With a log, the value is
  `unmatched`.
- The key is left out when every command is matched, when every command that is not
  matched is contradicted (`contradicted: true` already says why), and when `commands` is
  empty (the row names no command, and `scope` says what was checked).
- A row with one unmatched and one contradicted command stores both `unobserved:
  "unmatched"` and `contradicted: true`.
- Like `observed` and `contradicted`, the key is set after the cap check, and a value the
  caller sent is dropped on every `verify-run`, forced or not.
- `journal.py stats --json` counts the rows by value, per stream and in the totals, in
  `verify_unobserved_by`: a map with the three values as keys, each with 0 when no row
  stores it. A stored value outside the three is not counted. A row that is only
  contradicted, a row with an empty list and a row from before this change store no value,
  so the map's sum can be lower than `verify_unobserved`. The table and its footer line do
  not change.
- The three values are declared once, as the `Literal` `UnobservedCause` in
  `scripts/_journal/vocab.py`, with `NoMatchCause` for the first two.
- The notice for `unmatched` says in plainer words what the "exact command" is:

```text
not observed: `pytest -q` — no foreground Bash call in this session's log has exactly this text; run the command alone in one call, with no pipe and no chained command, and cite that call as typed; a call past the Bash time limit moves to the background and is never seen
```

**What does not change.** The session whose log the append reads (the shell's
`CLAUDE_CODE_SESSION_ID`), the labels and `recorded_by` (ADR 0005, ADR 0010), the match, the
run log (ADR 0032), the other three notice lines, and the gates: no gate reads `observed`,
`contradicted` or `unobserved`. Rows stored before this change are not rewritten, and
`stats` does not count them by cause.

**Alternatives considered.**

- **Find the session's log from the hook side**: the log that holds the start row of this
  append's own command, a file that maps `CLAUDE_PID` to the payload's session id, or the
  logs of both ids. Rejected: the split it would fix did not show in 13 cases, and the
  reported case had none. The shell carries no tool-use id, so each form needs a second
  writer in the hooks or a heuristic, which the amendment of #81 to ADR 0032 already
  rejected as guessing code.
- **A freshness fact**: whether the shell's own log got a row in the last seconds, to tell a
  split from a mis-cited command. Rejected by the user: the split is not shown, and the
  reported case is evidence against it.
- **A notice that names `/clear`.** Rejected for the same reason.
- **A cause per command** (`commands[].unobserved`). Rejected, as the base decision rejected
  `commands[].observed`: the notice names each command when it matters, and `stats` needs
  one key per row.
- **A value for a contradicted row or an empty list** (`contradicted`, `no-commands`).
  Rejected: `contradicted: true` and `commands: []` already state those facts, and one fact
  takes one key.

**Consequences.**

- The next report of "not observed" can be read from the journal alone: `stats --json`
  splits the false rows by cause, and each row names its own.
- The verify skill, the README and the glossary name the new key.
- Issue #104 closes with this change. The split question opens again only with evidence: a
  row that stores `no-log` for a session that ran its commands in the foreground, or
  `unmatched` for a Bash call cited exactly as typed. A split after a `/clear` would show as
  `unmatched`, because the old id's log exists.

## Amendment (2026-12-26, #173): the journal does not judge a parallel call

**Context.** A Bash call can start several commands with `&` and wait for them. The run log stores
one exit code for each call. A call that ends with a bare `wait`, or with one `wait` for several ids,
can exit 0 when one of its commands failed. The journal then stores `observed: true`. This is the
known defect of a compound cited call in another form: `pytest | tail` exits with the code of `tail`.

In this repository's journal, 6 of 1,409 cited commands start a background command. 4 come from one
real build. They have 4 different forms, and none is a wrong pass. The other 2 come from a probe, and
one of them is unsafe on purpose.

The user decided on 2026-12-26, relayed by the lead: text only.

**Decision.** The `verify` skill gives one exact form for commands that run at the same time, and it
names the two wrong forms. The journal does not look at the form of a cited call. `observed`,
`contradicted` and `unobserved` keep their meaning: `observed: true` says that this session ran this
text with this exit code. It does not say what the exit code means.

**The trigger that brings a check back to the user:** one `verify-run` row of a real flow that cites a
call in an unsafe form. The retro counts such rows with the query in
`../prd/verify-parallel-form.md`.

**Alternatives considered.**

- **A check at append.** A call with a background `&` is `observed` only in the exact form. It tells
  the session about a weak call at the moment of the claim, which no text can do. Rejected for now:
  - No gate reads `observed`, so the check changes one printed line and a count.
  - It would have marked the 4 real calls, and each of them was safe. A session that believes the
    line runs several minutes of tests again for nothing.
  - It would judge `&` and leave the pipe, so `observed` would mean two things.

  If the trigger fires, the check has two tests, and neither can give a false pass. The first test
  takes every `&` in the raw text that is not part of `&&`, `|&`, `>&`, `<&` or `&>`. It skips no
  quotes, because a skip can hide a real one. The second test matches the whole call against a closed
  list of characters. A call that it cannot judge gets `observed: false`. A background command inside
  a script stays invisible.
- **The same as a notice only.** Rejected: the line and the stored row would disagree.
- **A refusal at append.** Rejected: it is a new gate, and the user rejected a refusal in the base
  decision (Q2).
- **A helper script that runs its arguments in parallel.** No shell form could be wrong then.
  Rejected: the command gate reads the command line, and it would not see a commit or a push inside
  the helper's arguments. A permission rule for the helper would also allow every command.

**Consequences.**

- An unsafe call is still stored as an observed pass. The skill, the README and this amendment say so.
- No code of the observation changes, and no row is rewritten.
