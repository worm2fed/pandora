---
type: adr
title: "0051. A session records its maximum context at its end"
created: 2026-12-08
updated: 2026-12-11
tags:
  - adr
  - shipgate
  - hooks
status: accepted (amended 2026-12-11, shipgate 0.59.0, #142)
date: 2026-12-08
issue: "#85 (https://github.com/worm2fed/pandora/issues/85); amended by #142 (https://github.com/worm2fed/pandora/issues/142); tracked in #37"
related: ["0022-the-context-nudge-rides-the-posttooluse-bash-hook.md", "0008-artifact-authorship-resolved-at-read-time.md", "0032-the-bash-hooks-log-each-observed-run-by-session.md", "../../../shipgate-hud/docs/prd/hud-context.md", "../../../shipgate-hud/docs/adr/0012-the-context-line-reads-the-mod-runtime.md", "0048-the-retro-counts-in-a-command-and-proposes-in-a-user-only-skill.md", "../prd/session-model.md"]
---

# 0051. A session records its maximum context at its end

> A new SessionEnd hook reads the session's transcript from the end backwards, for at most
> 0.8 s, and appends one `session-ended` row to the meta stream `shipgate`: the session id,
> the end reason, the maximum context, the last context, and whether the whole transcript
> was read. Numbers only. `journal.py stats` prints the median maximum context of the flow
> sessions. The user chose a hook record (journal seq 6381) and this hook (seq 6423).
>
> **Amended 2026-12-11 (shipgate 0.59.0, #142):** the row also holds `models`, the public
> model ids of the main thread's responses with a count each, and `plugin`, the version of
> the plugin the hook runs from. A model id is stored only when it passes a public-id rule;
> every other value is stored as `other`. `journal.py retro` splits four counts by session
> model. Decision 5's "No model" is replaced; see the amendment below.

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

## Amendment (2026-12-11, #142): the row records the session's models and the plugin version

### Context

No journal event carries a model or a plugin version: 0 of 6,729 events in this
repository's journal (#142). So every production count mixes the session models in use, and
a skill change cannot be judged on each session model from real use. The only per-model
numbers are the evals, whose last re-baseline cost 211.64 USD (the research note
`../research/2026-12-10-what-every-agent-harness-is-missing.md`).

No hook payload carries the model (measured for #85). The hooks reference says SessionStart
input "can also receive a model field", and that it can be omitted after `/clear` and
conversation recovery. The transcript holds `message.model` on every assistant record, and
the scan of decision 4 already parses those records. It also shows a change of model inside
a session.

A model id is not always public. The Bedrock docs accept an application inference profile
ARN in `ANTHROPIC_MODEL`, with an account number and a profile name in it. A gateway can
return any alias. The docs do not say which id Claude Code writes into `message.model`. So
the hook must treat the id as any string, and the journal of a private project must not
gain a private string through a public plugin's default.

The user chose the shape of the field, the public-id rule and the retro split (forks 1, 3
and 5, journal seq 7076 to 7078). The lead ruled the rest (seq 7079). The PRD is
`../prd/session-model.md`.

### Decision

1. **The models.** The scan counts, per model, the main-thread responses it reads: the
   records `usage_tokens` counts (no sidechain record, no `<synthetic>` model, a usage
   total above 0). A response is one `message.id`; records that share an id count once,
   and a record with no id counts as one. The ids are kept in memory during the scan only.
2. **The public-id rule.** One function, `public_model_id(value)` in `hooks/_common.py`,
   with the families in one constant (`MODEL_FAMILIES = ("opus", "sonnet", "haiku",
   "fable")`). A value passes only when it is a `str` of at most 200 characters, and the
   whole string matches: an optional region prefix (`us.`, `eu.`, `apac.`, `global.`), an
   optional `anthropic.`, then `claude-<family>-<major>` with an optional `-<minor>`, then
   an optional date (`-YYYYMMDD` or `@YYYYMMDD`), an optional version tag (`-v<N>:<N>`) and
   an optional literal `[1m]` (the 1M-context form; the lead's ruling during the build).
   The function returns the core `claude-<family>-<major>[-<minor>]`. Any other value
   returns `other`. The match is anchored at both ends (`\A`, `\Z`), so a public id inside
   a longer private name gives `other`. The regex compiles on first use, as the session-id
   regex does. The scan reduces each id before it counts it, so a raw id never leaves
   `_context.py`.
3. **The row.** `session-ended` gains `models`: a list of `{"id", "responses"}`, most
   responses first, ties in the order of the first sight from the end. It holds at most 4
   entries: with more than 4 groups, the 3 largest stay and the rest sum into one `other`
   entry, which joins any `other` the rule gave. `models` is absent when the scan counted
   no response. A cut scan stores the counts of the tail it read; `complete` already says
   it was cut.
4. **The plugin version.** One function, `plugin_version()` in `hooks/_common.py`, reads
   `.claude-plugin/plugin.json` in the plugin root above its own file: opened non-blocking,
   a regular file only, at most 64 KB. It returns the `version` when the value is a string
   of at most 40 characters that matches the pattern below. Any failure gives `"unknown"`.
   The hook calls it after `resolve_project` and the session-id check, so the no-op path
   does not change. The journal's meta value `plugin_version` reads the version through
   the same function (`_journal/plugin.py` re-exports it), so the two cannot differ.

   ```
   \A[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}(?:[-+][0-9A-Za-z.-]{1,24})?\Z
   ```

5. **The shape.** `session-ended` takes `models` as `list_objects` (`id` a string of at most
   40 characters, `responses` a non-negative integer, both required) and `plugin` as a
   string of at most 40 characters. Both are optional: rows written before 0.59.0 stay
   valid.
6. **The retro map.** `retro` reads every `session-ended` row of the meta stream, whatever
   the window, as `stats` does (decision 8): the end row comes after the session's events,
   so a recount stays stable. A resumed session with several rows takes the row with the
   most counted responses, the newest on a tie. On read, each entry's `id` passes the
   public-id rule again (the same function, reached through `_journal/plugin.py`, which
   already loads `hooks/_common.py`); an entry with a bad `responses` value is skipped. The
   session's model is the entry with the most responses, the first on a tie. A session with
   no row, a row with no `models`, or a row with no valid entry is `unknown`.
7. **The retro split.** An event's model is its session's model (`event_session`); an event
   with no session is `unknown`. Per window and per model, `retro` counts the counted
   sessions; the verify runs, the recorded ones and the observed ones; the closed review
   cycles and those closed at the first verdict, each cycle under the session of its first
   verdict row; the deviations, those with no kind and those per plugin kind; the user
   decisions before and after implement in the set with the go, spend and close-out gates
   left out. Per window it also counts the counted sessions whose chosen row has more than
   one entry, and those whose chosen row is cut. A cut row keeps its top id: the tail of a
   session shows its model, and the cut count makes the loss visible.
8. **The retro output.** `--json` adds `by_model` to each window of each journal: an empty
   object when no event of the window has a model other than `unknown`. The text adds one
   `by model` block per journal, after the existing lines, only when either window has such
   an event. A journal with no model row prints the 0.58.0 text byte for byte. `retro`
   prints only ids that passed the rule on read, `other` and `unknown`, and no plugin value.
9. **Unchanged.** The no-op path, the 0.8 s scan deadline, the 1.5 s budget, the fail-open
   rule, `stats`, the handoff brief and shipgate-hud.

### Alternatives considered

- **One `model` id per row** (fork 1 B). The smallest row, but a change of model is lost.
- **A `mixed` group for a session with two models** (fork 1 C). An Opus session with a few
  fallback responses would leave its group.
- **Count sidechain responses too** (fork 2 B and C). A worker runs one tier below the
  session by `model-tiers`, so a mixed count would blur the session model.
- **The id verbatim** (fork 3 D). A private project's journal could gain an account number
  or a deployment name.
- **A generic family word** (fork 3 B). No release needed for a new family, but a private
  deployment named in the public shape would pass.
- **The family only** (fork 3 C). Safest, but it loses the version that #37 asks for.
- **The model from the SessionStart payload.** Optional, absent after `/clear`, and blind
  to a change of model. A `session-started` change is out of #142's scope.
- **The `append` child stamps the plugin version** (fork 4 B). The same file in practice,
  but `append` would gain a rule for one type.
- **The split behind a `--by-model` option** (fork 5 B). The user chose a block that shows
  when there is data.

### Consequences

- **Positive:** `retro` prints the four counts per session model from the journal alone, at
  no cost per read.
- **Positive:** a later count can tell releases apart by `plugin`.
- **Negative:** a new model family reads as `other` until a release adds it to
  `MODEL_FAMILIES`.
- **Negative:** a session killed before its end has no row and counts as `unknown`, as it
  counts as unmeasured in `stats`.
- **Negative:** the hook's journaled path does a little more work per parsed record and one
  small file read; the bar is under +5 ms (the worklog's measure).
- **Follow-up:** a proposal row in the `retro` skill that reads the split, once a few weeks
  of rows exist (the wait list).
