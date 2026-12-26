---
type: adr
title: "0022. The context nudge rides the PostToolUse Bash hook"
created: 2026-11-20
updated: 2026-12-26
tags:
  - adr
  - shipgate
  - hooks
status: accepted (amendment B accepted 2026-12-26, #167)
date: 2026-11-20
issue: "#23; amended by #85 and #167"
related:
  - "0021-the-handoff-brief-is-computed-not-written.md"
  - "../prd/phase-handoff.md"
  - "../prd/phase-handoff.worklog.md"
  - "0051-a-session-records-its-maximum-context-at-its-end.md"
  - "0054-a-lead-records-its-briefs-and-next-steps-as-events.md"
  - "0056-a-lead-resumes-through-a-skill-that-only-the-user-starts.md"
  - "../prd/lead-context-line.md"
  - "../../../shipgate-hud/docs/adr/0012-the-context-line-reads-the-mod-runtime.md"
---

# 0022. The context nudge rides the PostToolUse Bash hook

> After a Bash call that appended `design-committed`, or a `review-verdict` that is
> `not-ready`, the PostToolUse hook reads the session's last context size from the
> transcript. Past the configured threshold (default 500k) it prints one line for the user
> and the model that recommends the handoff. It never blocks.

## Context

FR-014 asks for a measured nudge at a phase boundary. A skill cannot see its own context
size. The hook payload carries `transcript_path`, and each main-thread assistant record in
the transcript carries `message.usage`. Context tokens are `input_tokens +
cache_read_input_tokens + cache_creation_input_tokens` of the last such record.

Phase boundaries reach the harness as Bash calls that run `journal.py append`. The append
prints `appended <type> to <stream>: …`, or a JSON line with `"type"` and `"stream"` under
`--json`. A refused append prints to stderr only.

The hooks run in every project on every user's machine, and PostToolUse fires on every
Bash call. The config marks hooks and reads outside the plugin directory as
security-sensitive, and a change to the hook contract is the user's decision.

## Decision

The user decided the three choices most likely to change (2026-11-20, relayed by the lead;
journal `gate-decision` rows with `raised_by: user`). The rest is as proposed.

- **What fires:** the PostToolUse hook already registered for `Bash`. No new event and no
  change to `hooks/core.json`.
- **When (user):** after an append of `design-committed`, and after an append of a
  `review-verdict` that is `not-ready`. A `ready` verdict does not fire it. The hook finds
  the append's own output in the call's stdout: the `--json` object or array, or the text
  summary, each with the row's `seq`. `journal.py nudge` checks that this seq is the
  stream's newest event of that type and reads the verdict. So a refused `--json` append
  (an `error` object with no `seq`) and a quoted old append line print nothing. When one
  call appended several, the newest `design-committed` wins over a verdict.
  Every other Bash call returns after two substring checks and never imports the nudge's
  code (`hooks/_nudge.py`).
- **What it reads:** the last 256 KB of `transcript_path`, and the last 4 MB only when a
  large record sits after the last usage. The path must be absolute; the file is opened
  non-blocking and read only when it is a regular file. It skips sidechain and synthetic
  records and takes the last assistant `usage`. Only that number leaves the hook.
- **Threshold (user):** the config key `Handoff: <tokens | off>` in a new `## Session`
  section, default 500k. `journal.py` reads it through the config layers (ADR 0018: the
  repo's files from the session's directory up, then the umbrella's, then the user file),
  so the user file can set it once for every project. The hook passes the session's `cwd`
  as `--start`, because `journal.py` itself runs at the project root. An unreadable value
  falls back to the default.
- **What it prints (user):** one line, as a `systemMessage` the user sees and as
  `additionalContext` for the model, for example `shipgate: this session's context is about
  612k tokens, past the handoff threshold (500k). A fresh session is cheaper from here:
  print the brief with journal.py handoff --stream=feat/x, then run /clear and /shipgate.`
  The stream is shell-quoted in the command.
- **Cost (measured):** a non-boundary Bash call adds two substring checks on stdout (1.6 µs
  on 2 KB, 89 µs on 200 KB); the hook process is unchanged against 0.26.0 (median 54.6 ms
  against 56.9 ms, interleaved). A boundary call takes about 234 ms in all, with one
  `journal.py` process, two to four times per flow.
- **Never blocks:** no exit 2, no `decision` key. Any failure prints nothing.

## Alternatives considered

- **No hook: the skills always recommend the handoff.** Cheapest and no hook change. It
  loses the measurement, so a short session gets the same advice as a 700k one.
- **The Stop hook.** It already runs every turn, but it can add text to the session only by
  blocking, which is the wrong tool for advice.
- **A UserPromptSubmit hook.** It sees every prompt, but it adds a new hook event and runs
  on every prompt, not at a boundary.
- **The hook reads the threshold itself.** Saves the 80 ms process, but puts a config read
  and a rule in a hook. The hooks hold no policy (`hooks/_common.py`).

## Consequences

- **Positive:** the advice comes only when it pays, and the number is measured, not
  guessed.
- **Negative:** a phase event appended in a way that prints neither form (a helper that
  swallows stdout) gets no nudge. The skill text still recommends the handoff.
- **Follow-ups:** shipgate-hud shows the same number against the same threshold (#23, HUD
  part).

## Amendment (2026-12-08, #85): the HUD's number, and the measure shared with the end record

The nudge itself does not change: when it fires, what it reads, what it prints and what it
costs stay as decided above. One edge changes: a `handoff` value too large for a float (a
400-digit count) now gives the default threshold, as the other bad values do. Before, the
parser raised `OverflowError`, and the nudge said nothing.

- **The follow-up is closed by HUD ADR 0012.** shipgate-hud shows the session's context in
  its own status line. It reads the number from the engine (`$.session.usage()` and a
  `session.measure` hook), not from this hook. The engine's `tokens` is input, cache-write
  and cache-read tokens of the last main-thread response: the measure this ADR takes from
  the transcript. The HUD reads the threshold from `journal.py status --json`, whose
  `settings.handoff` now carries `tokens`. One function computes it for both readers
  (`handoff_tokens` in `_journal/settings.py`). `status` reads the setting of the project
  root, while this hook reads the one of the session's directory, so in an umbrella whose
  nested repo sets its own `handoff` the two can differ (HUD ADR 0012 names that case).
- **The per-record measure moves to `hooks/_context.py`.** ADR 0051 adds a SessionEnd hook
  that scans the transcript for the session's maximum context with the same per-record rule
  (`usage_tokens`: a main-thread, non-synthetic assistant record; the three input counts).
  So the rule lives in one module, and `_nudge.py` imports it. The nudge's tests pin that
  its behaviour is unchanged.
- **A fact found on the way.** A compaction keeps the earlier records in the transcript
  (a probe on 2026-12-08, Claude Code 2.1.339). Right after a compaction, this hook's tail
  read still finds the last usage before it, until the next response: the nudge can then
  report the context before the compaction. That error is on the side of advice, and no
  boundary event is likely in that one response.

## Amendment B (2026-12-26, #167): a lead session gets a line after its `next-step`

Status: accepted. The user chose the trigger, the repeat rule and the row on 2026-12-26, and the
lead relayed the answers (stream `feat/167-lead-context-line`, seq 8771 to 8773). The lead ruled
the text and the rest (seq 8774 to 8778). The PRD is `../prd/lead-context-line.md`.

### Context

A lead stream refuses `design-committed` and `review-verdict` (ADR 0053), so the nudge never speaks
to a lead. ADR 0056 amendment B then made the threshold part of the lead's rule, and no line told
the lead when it was past it. In this repository's journal, 2 of 6 lead sessions with an end record
ended past 500k tokens (607k and 946k).

### Decision

B1. **What fires.** The same PostToolUse hook on `Bash`, after an append of `next-step`. Only a lead
    stream takes that event (ADR 0054), and the `lead` skill asks for one at each report. So the
    append shows the lead, and it comes at a good moment. No new hook event, and no change to
    `hooks/core.json`.

B2. **Who gets it.** `journal.py nudge --event next-step --session <id>` decides. The row must be
    the newest `next-step` of its stream, on a lead stream, and `event_session` of the row must be
    the hook's session. A subagent's call gets nothing.

B3. **What it measures.** The measure, the `handoff` setting and its `off` switch, as decided above.

B4. **How often.** Once per session start, and again when the context is 100k tokens or more above
    the last line's number. The state is two rows of the session on the meta stream: its newest
    `handoff-advised` and its newest `session-started`. A line counts as said only when it is the
    newer of the two. So a resume and a compaction open the line again, and a `/clear` gives a new
    session id. A session with no `session-started` row keeps the 100k rule only. A context
    that is 100k tokens or more below the last line's number counts as a new start too: only a
    compaction makes it fall so far. Without this, one line with the old number right after a
    compaction kept the lead silent until 100k above that number (review of #167).

B5. **The row.** `handoff-advised` holds `session`, `stream`, `tokens` and `threshold`, on the meta
    stream `shipgate`, with the actor `hook`. `journal.py nudge` writes it in the same process that
    prints the line, for a lead only. It is the first write of that command. It waits 1 second for a
    lock. When the write fails, the line still prints: a line too many costs less than a line lost.

B6. **What it prints.** One line, as `systemMessage` and as `additionalContext`. Both numbers come
    from the measure and the setting:

    ```text
    shipgate: this lead session's context is about 612k tokens, past the handoff threshold (500k). Finish this step. At the next idle point, bring each open stream's `next-step` up to date and suggest a fresh lead session to the user: /clear, then /shipgate:lead.
    ```

B7. **What it costs** (measured with a prototype against 0.63.1). An ordinary Bash call makes four
    substring checks on its output in place of two: 2.4 µs against 1.1 µs on 2 KB. The hook process
    shows no change: over two runs, the paired medians lie between -0.98 and +0.68 ms, with the same
    files opened. A lead's `next-step` append takes about 80 ms more. A session that is no lead, but
    prints a lead's append line, pays the same 80 ms and gets nothing.

The nudge of a work stream does not change.

### Alternatives considered

- **Any Bash call of a lead session.** The hook must first learn that the session is a lead. A
  journal process costs 74 ms on every Bash call of every journaled session. A marker file costs
  1 µs, but it is a second record of the binding, which can go stale. The line would also come in the
  middle of work.
- **The `handoff` command.** A lead runs it at its start, when the context is small.
- **The Stop hook.** The moment is right. By a summary of Claude Code's hooks page, a Stop hook can
  now add context without a block, but the model then runs one more turn. Past the threshold, that
  turn is the cost the line warns about.
- **A line at every `next-step` past the threshold.** It needs no state. The 607k session would have
  read about 6 lines, which is the noise that ADR 0056 amendment B removed.
- **A marker file for the state.** No new event type, but hidden state that needs pruning and gives
  no measure after the release.

### Consequences

- The rule of ADR 0056 amendment B works before a compaction too.
- `handoff-advised` changes what `log`, `export`, plain `streams` and `doctor` count, and nothing
  else. A shipgate older than this release reads such a journal as before. Its `doctor` names the
  type as one it does not know.
- A model can append a `handoff-advised` row itself. It can silence or repeat the line, and it opens
  no gate.
- The row is the measure of the line: the worklog holds a counts-only query over it.
