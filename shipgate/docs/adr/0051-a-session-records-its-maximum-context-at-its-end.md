---
type: adr
title: "0051. A session records its maximum context at its end"
created: 2026-12-08
updated: 2026-12-08
tags:
  - adr
  - shipgate
  - hooks
status: accepted
date: 2026-12-08
issue: "#85 (https://github.com/worm2fed/pandora/issues/85); tracked in #37"
related: ["0022-the-context-nudge-rides-the-posttooluse-bash-hook.md", "0008-artifact-authorship-resolved-at-read-time.md", "0032-the-bash-hooks-log-each-observed-run-by-session.md", "../../../shipgate-hud/docs/prd/hud-context.md", "../../../shipgate-hud/docs/adr/0012-the-context-line-reads-the-mod-runtime.md"]
---

# 0051. A session records its maximum context at its end

> A new SessionEnd hook reads the session's transcript from the end backwards, for at most
> 0.8 s, and appends one `session-ended` row to the meta stream `shipgate`: the session id,
> the end reason, the maximum context, the last context, and whether the whole transcript
> was read. Numbers only. `journal.py stats` prints the median maximum context of the flow
> sessions. The user chose a hook record (journal seq 6381) and this hook (seq 6423).

## Context

The tracking issue #37 asks for the median maximum context of a flow session in its
definition of done. Nothing records a session's context: the handoff nudge (ADR 0022)
measures it once, at a phase boundary, and stores nothing. The HUD shows the live number
from the engine (HUD ADR 0012), and the engine gives that number to no hook.

The user chose that a shipgate hook writes the maximum into the journal, knowing it is a
hook-contract change with a full security review. The hook choice slows a session, so the
user chose it too, from two options: a SessionEnd hook with one scan (S), or a running
maximum in the Stop hook with a per-session file and a sweep (T).

The facts, from a probe on 2026-12-08 (Claude Code 2.1.339, nested `claude -p` runs on
Haiku with scratch hooks, about 0.004 USD) and the hooks reference
(code.claude.com/docs/en/hooks):

- **SessionEnd fires** on a normal end, at `/clear`, at interactive `/resume`, at logout,
  and on SIGTERM (0.04 s after the signal in the probe). Its reasons are `clear`, `resume`,
  `logout`, `prompt_input_exit` and `other`. It cannot fire on SIGKILL, a crash or a power
  loss. A SIGHUP before the end (a closed terminal) was not tested.
- **Claude Code waits for it.** A 20 s hook held a `-p` exit 20.3 s. "SessionEnd hooks share
  a 1.5-second budget; if your settings set a longer per-hook `timeout`, Claude Code raises
  the budget to match, up to 60 seconds."
- **A compaction keeps the old records.** After `/compact` the transcript still holds the
  earlier assistant records with their usage, and a `compact_boundary` record follows. A
  scan of the whole file sees the peak before an auto-compaction; a tail read at a turn end
  does not.
- **Costs on this machine:** the hook process starts in about 55 ms (ADR 0022). A full scan
  takes 4 ms per MB (116 ms for 30 MB with 4176 usage records); the engine's large records
  (`api-request-blob`, `attachment`) hold no `"usage"` and are skipped by the substring
  test. One `journal.py append` takes 73 ms (median of 15). So the end costs about 130 ms
  plus 4 ms per MB of transcript.

## Decision

1. **The hook.** `hooks/core.json` registers `SessionEnd` with no matcher and **no
   `timeout` key**, so the 1.5 s default budget stays. The script is
   `hooks/session_end.py`.
2. **The no-op path first.** `likely_journaled()` runs before stdin is read: a project with
   no sidecar costs one stat walk and exits 0. A project whose sidecar says `"db": null`
   gives no project at `resolve_project`, and exits 0. No transcript read, no process, no
   file.
3. **The payload is untrusted.** The session id must match the id pattern the hooks use
   (else no row). The reason must be one of the five words (else `other`). The transcript
   path must be absolute, and the file is opened non-blocking and read only when it is a
   regular file, as `_nudge._read_tail` does.
4. **The scan.** A new module `hooks/_context.py` holds the per-record measure, moved from
   `_nudge.py` (`usage_tokens`: input, cache-creation and cache-read tokens of a
   main-thread, non-synthetic assistant record), and `max_context(path, deadline)`. That
   function reads 1 MB chunks from the end of the file backwards, carries a cut line into
   the next chunk, tests each line for `"usage"` and `"assistant"` before it parses it, and
   stops at the deadline. A line is parsed only when its estimated parse time (its length at
   50 MB/s, about a third of the slowest rate measured) still fits before the deadline, so
   one large record cannot carry the scan past it. It returns the maximum, the last measure
   (the first one found from the end) and whether it reached the start of the file. The
   deadline is 0.8 s after the hook's start, so the append always fits the budget.
5. **The row.** One `append` of `session-ended` to the meta stream `shipgate`, actor
   `hook`, as `session-started` is written:
   `{"session": "<id>", "reason": "other", "context_max": 612345, "context_last": 98765,
   "complete": true}`. `context_max` and `context_last` are absent when no usage record was
   found (a session with no response, or a transcript that cannot be read). `complete` is
   false when the deadline cut the scan or the file could not be read. No model, no window,
   no text: the hook cannot know the window, and the measure for #37 is in tokens. The
   append's timeout is the time left in the 1.5 s budget, less a margin.
6. **The shape.** `session-ended` gets an event shape in `vocab.py`: `session` and
   `complete` required, `reason` one of the five words, `context_max` and `context_last`
   integers of 0 or more, `complete` a boolean.
7. **No stream choice at write time.** The row goes to the meta stream, never to a work
   stream, so the hook needs no binding rule. A session that drove several streams counts
   in each; a session that drove none is no flow session.
8. **stats.** `journal.py stats` reads the `session-ended` rows of the meta stream with
   the work streams. Per stream and in the totals it prints `context_max_median` (the
   median over the stream's counted sessions that have a measure; `null` when none),
   `context_measured`, `context_unmeasured` and `context_cut`. The sessions are
   `_counted_sessions`'s, so measured plus unmeasured equals `sessions`. A session with
   several rows (it was resumed) counts once, with its largest `context_max`; it is cut
   when that row is cut. The totals' median is #37's measure.
9. **Never blocks.** No exit 2, no output. Any failure writes nothing and exits 0.
10. **No pruning.** The rows are journal events, about 150 bytes per session end, as
    `session-started` rows are.

## Alternatives considered

- **T: a running maximum in the Stop hook.** The Stop hook already runs at every
  main-thread turn end in a journaled project. A tail read and a small file write add about
  0.3 ms per turn, and a killed session keeps its maximum up to its last turn. But it needs
  a file per session, a sweep at the next SessionStart, a pruning rule and changes in three
  hooks, and it misses the peak before an auto-compaction inside a turn unless a PreCompact
  hook is added. The user chose S; T is the follow-up only if more than 1 flow session in
  10 has no row.
- **A running maximum in the PostToolUse Bash measure (ADR 0022).** It sees only turns with
  a Bash call, so it misses the last turns and every peak of a turn with no Bash call.
- **A full scan without a deadline, with a raised `timeout`.** Always complete, but a very
  long transcript would hold exit and `/clear` past 1.5 s, up to 60 s.
- **`journal.py stats` reads the transcripts at query time.** No hook change, but nothing
  goes into the journal (the user's choice), and Claude Code deletes transcripts after
  about 30 days.
- **The HUD writes the row at `session.end`.** It knows the window, but only sessions with
  the HUD loaded would count, and the HUD's write surface would grow.

## Consequences

- **Positive:** `stats` prints the median maximum context of the flow sessions, the measure
  #37's definition of done names, from the journal alone.
- **Positive:** the maximum includes the peaks before compactions.
- **Negative:** exit, `/clear` and interactive `/resume` in a journaled project take about
  130 ms plus 4 ms per MB of transcript longer, never past 1.5 s. A project with no journal
  pays one stat walk, as for every other hook.
- **Negative:** a killed or crashed session records nothing. `stats` counts these sessions
  as unmeasured, so the loss is visible. A cut scan records a lower bound and says so.
- **Negative:** the hook contract grows by one event. The full security review applies.
- **Follow-up:** T, only if `context_unmeasured` is more than 1 in 10 of the flow sessions.
