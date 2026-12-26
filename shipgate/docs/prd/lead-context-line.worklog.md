---
type: worklog
title: "Worklog: A context line for a lead session"
created: 2026-12-26
updated: 2026-12-26
tags:
  - worklog
  - shipgate
  - hooks
  - journal
status: reviewed
issue: "#167 (https://github.com/worm2fed/pandora/issues/167)"
prd: "./lead-context-line.md"
related:
  - "../adr/0022-the-context-nudge-rides-the-posttooluse-bash-hook.md"
  - "../adr/0056-a-lead-resumes-through-a-skill-that-only-the-user-starts.md"
  - "../adr/0051-a-session-records-its-maximum-context-at-its-end.md"
---

# Worklog: A context line for a lead session

> Design + build plan companion to `./lead-context-line.md`. The decision is ADR 0022, amendment B.

---

# Design

## Approach

The nudge's path gets a second trigger. The PostToolUse hook sees a lead's `next-step` append,
measures the context, and asks `journal.py nudge`. The journal decides, writes one
`handoff-advised` row and prints one line.

The trade-off: a lead pays about 80 ms on each `next-step` append, below the threshold too. Every
other session pays two more substring checks.

No explorer and no architect ran. The code paths were few enough to read, and a throwaway prototype
in a scratch copy of the base commit settled the trigger and the repeat rule with numbers. The
user ruled F1 to F3 and the lead ruled F4 to F8, so no fork is open. With the prototype and every
text below in place, 660 existing tests of the touched modules pass in that copy.

## Data flow

1. The lead's Bash call runs `append --type next-step`. Its output holds
   `appended next-step to <stream>: seq <n>, version <n>`, or the `--json` form.
2. `post_tool_use.py` finds one of four substrings and imports `_nudge.py`. Any other call stops
   here.
3. `_nudge.py` looks for a phase boundary append first, as today. When it finds none, it looks for a
   `next-step` append. It reads the last context size from the transcript.
4. It runs `journal.py nudge --stream=… --event=next-step --tokens=… --seq=… --session=… --start=…`.
5. `lead_advice` checks the threshold, the row, the session, the lead mark and the repeat rule.
6. `cmd_nudge` writes the row, then prints the line. The hook emits it in both fields.

## Components

**`hooks/post_tool_use.py`.** `NUDGE_WORDS` stays as it is, because a test reads it. Add:

```python
# What a lead's `next-step` append prints (ADR 0022, amendment B): the text summary, or a key of
# the `--json` output. Narrow on purpose: a text that only names the event imports nothing.
LEAD_WORDS = ("appended next-step to ", '"type": "next-step"')
ADVICE_WORDS = NUDGE_WORDS + LEAD_WORDS
```

`maybe_boundary` tests `ADVICE_WORDS`. The two places of the docstring that name the events and the
"two substring checks" change with it.

**`hooks/_nudge.py`.** `boundary_append(tool_response, events=BOUNDARY_EVENTS)` takes the events to
look for, and `APPEND_SUMMARY` is built from them. `LEAD_EVENT = "next-step"`. In `context_nudge`:

- a phase boundary append takes the path of today, with the same arguments, byte for byte;
- with no such append, the payload needs a `session_id` that is a non-empty `str` and no `agent_id`.
  Then a `next-step` append takes the same path, with `--session=<id>` added.

A call that shows both a boundary append and a `next-step` append takes the boundary path only. A
lead that also drives a build of its own can lose one line that way. Its next report brings it.

**`scripts/_journal/vocab.py`.** The new type stands beside `session-ended` in `EVENT_VOCABULARY`:

```python
    "handoff-advised": "a lead session got the context line (hook-written)",
```

Its shape in `EVENT_SHAPES`:

```python
    # ADR 0022, amendment B: the line a lead session got, on the meta stream.
    "handoff-advised": {
        "required": ["session", "stream", "tokens", "threshold"],
        "strings": ["session", "stream"],
        "integers": ["tokens", "threshold"],
    },
```

**`scripts/_journal/handoff.py`.** `NUDGE_EVENTS` stays, because a test holds it equal to the
hook's. Add `LEAD_NUDGE_EVENT = "next-step"`, `LEAD_ADVICE_STEP = 100_000`, and:

```python
class LeadAdvice(NamedTuple):
    """The line for a lead session and the `handoff-advised` payload that records it."""

    line: str
    row: HandoffAdvisedPayload  # vocab.py: session, stream, tokens, threshold


def lead_advice(conn, stream, tokens, seq, session, project_dir, start=None) -> Optional[LeadAdvice]
```

It returns None at the first check that fails. The settings come third, because a checkout's
`shipgate.md` can take seconds to parse, and a session that is no lead must not pay for it:

1. the stream's newest `next-step` is not the row `seq`, or `event_session` of it is not `session`;
2. the stream is no lead stream (`is_lead_stream`; only a forced append gets that far);
3. the threshold is None (`off`) or `tokens` is below it;
4. the last line's number is known and `tokens` is less than `LEAD_ADVICE_STEP` away from it, above
   or below.

The last line's number comes from the newest row of the session among `handoff-advised` and
`session-started` on the meta stream. When that row is a `session-started`, or when there is no
row, there is no number. `event_session` and `META_STREAM` come from modules that `handoff.py`
already imports, so the import rule of the package holds.

**`scripts/_journal/cli.py`.** `--event` also takes `next-step`, and `--session` is new. For
`next-step`, `cmd_nudge` calls `lead_advice`; with no `--session` it prints nothing. It opens the
journal with a lock wait of 1 second (`connect(busy_ms=…)`), appends the row to the meta stream with `actor="hook"`, and prints the
line whether the append worked or not. Only `sqlite3.Error` and the journal's own errors are
caught there. The exit code stays 0. The default help text of `nudge` names the new event.

## The texts, word for word

**1. The line** (`handoff.py`). `<a>` is `_tokens_label(tokens)` and `<b>` is
`_tokens_label(threshold)`. No number stands in the code:

```text
shipgate: this lead session's context is about <a> tokens, past the handoff threshold (<b>). Finish this step. At the next idle point, bring each open stream's `next-step` up to date and suggest a fresh lead session to the user: /clear, then /shipgate:lead.
```

It has 259 characters with `612k` and `500k`. The hook's cap is 400.

**2. `skills/lead/SKILL.md`**, the rule "A fresh lead session only when it is long", after "or it was
compacted.":

```markdown
A shipgate line after a `next-step` append says when the context is past the threshold.
```

The ruled sentence ended with "past it". In place, "it" could mean the compaction, so the last word
is now "the threshold". In step 1 of "Start or resume", "Find the live lead stream." becomes "Find
the open lead stream.": `streams --open` leaves out finished streams only (`open_streams`), so it
lists dormant ones too. The body then has 4,446 characters. The limit is 4,500.

**3. `hooks/pre_tool_use.py`, `TAIL`** (near line 211):

```text
ask the gate question with the header `Commit` or `Publish` and the gate word as the first option, or let the user type the gate word: the recorder hook records the go.
```

**4. `hooks/pre_tool_use.py`, the fallback hold** (near line 1789), with `{gate.capitalize()}` for
the word:

```text
Record a go-requested<request> and ask the gate question with the header `Publish` and `Publish` as the first option, or let the user type the gate word.
```

**5. `README.md`.** The nudge's paragraph says "four substring checks". A new paragraph follows it:

```markdown
**A lead session gets a line of its own (ADR 0022, amendment B).** A lead appends no phase
event, so its trigger is its own `next-step` append. Past the same `handoff` threshold, one line
asks the lead to suggest a fresh lead session to you. It comes once per session start (a start, a
resume, a compaction), and again for each 100k tokens more. `off` turns it off too. Each line
leaves one `handoff-advised` row on the meta stream `shipgate`:
`{"session", "stream", "tokens", "threshold"}`. A session that is no lead gets no line and no row.
```

The `handoff` row of the settings table gets ", and a fresh lead session after a lead's `next-step`"
after "a not-ready review verdict".

**6. `CHANGELOG.md`.** The form test accepts this entry. No **Upgrade** group: nobody must act.

```markdown
## <next shipgate version> — <date of the merge>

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
```

It also needs the definition of `[#167]` at the end of the file.

## Who reads the new row

Measured in two copies of one journal, one with the row and one without, read at the same path. Each
command ran with the code of 0.63.1 and with the prototype. The journal held a live lead, a live child with a commit go
in force, and a finished child.

| Reader | With the row |
|---|---|
| `status` (text, `--json`, `--all`, a finished stream), `streams --open` | the same |
| `position`, `handoff`, `digest`, for the lead, the live child and the finished child | the same |
| `authorize` at both gates, `check` for the lead and the child | the same |
| `closeout`, `sweep`, `stats`, `retro` | the same |
| plain `streams` | the meta stream counts one row more |
| `log`, `export` | list the row |
| `doctor` | one event more; 0.63.1 also names the type under `off_vocabulary` |
| `import` with 0.63.1 | takes the row, exit 0 |
| `append` of the type with 0.63.1 | refused with exit 4, as any unknown type |
| shipgate-hud | reads `status --json` and `position --json` only, so nothing changes |

**Why.** `is_work_stream` leaves out the meta stream, so no fold, binding, lifecycle or go reads the
row. The actor `hook` binds no session either. An older copy never appends the type: its hook does not
know the trigger.

## When something fails

Measured through the prototype's hook. Every case exits 0 with an empty stderr.

| Case | Line | Row | Time |
|---|---|---|---|
| a locked journal | yes | no; the next report writes it | 1.2 s |
| a read-only journal file | yes | no | 112 ms |
| a journal that cannot be opened: a read-only directory, a broken file, a missing file | no | no | 107 to 111 ms |
| `"db": null` | no | no file written | 30 ms |
| no journal | no | no file written | 23 ms |
| an unreadable transcript, `off`, a subagent's call, an older quoted append | no | no | not timed |
| a session that is no lead prints the lead's append line | no | no | 114 ms |

## Cost on the path of a session that is no lead

A = 0.63.1, B = prototype. Python 3.15, 10 cores, load 7.4. 30 rounds, the copies alternated, a
warm-up round dropped, two runs. The paired median of B minus A:

| Bash call | Run 1 | Run 2 | Files opened |
|---|---|---|---|
| a project with no journal | +0.20 ms | +0.14 ms | the same 4 |
| no lead, 2 KB of output | -0.98 ms | -0.11 ms | the same 9 |
| no lead, 200 KB of output | +0.68 ms | -0.59 ms | the same 9 |
| no lead, the output names `next-step` | -0.47 ms | +0.21 ms | the same 9 |
| a lead's `next-step`, below the threshold | +80.80 ms | +78.38 ms | 2 modules and the transcript more, 1 process |

A call that prints the line and writes the row takes 111 ms in all.

## Files at risk

The signals rank five changed files at the top (source `graph`): `README.md`, `pre_tool_use.py`,
`vocab.py`, `cli.py` and `handoff.py`. T001 pins what they do today. `TestNudge`,
`TestContextNudge` and the PreToolUse classes already pin most of it.

## Reference implementation

- The trigger and the measure: `hooks/_nudge.py`, the nudge itself.
- The hook-written meta row: `session-ended` (`vocab.py` shape, ADR 0051).
- The hook tests: `TestContextNudge` for the payloads and `LeadUmbrellaCase` for the nested layout
  (`tests/test_hooks.py`).

## CLAUDE.md / impact-map compliance

- Primary home: `shipgate/hooks`; the rule lives in `shipgate/scripts/_journal`.
- Schema: no migration. One new event type, no change to `status --json` and none to the HUD contract
  fixture.
- Hook contract: no new event, nothing new that can block. `core.json` does not change.
- `journal.py authorize` gets no new read.

## Security plan

Three hook files change: `post_tool_use.py`, `_nudge.py` and `pre_tool_use.py` (text only).

1. **The briefed pass**, on the working tree, before the commit. Claims to break:
   - No session that is no lead gets an output or a write.
   - The row and the arguments of the process hold no text of the transcript: only a number leaves
     the measure.
   - A stream name or a session id from the payload cannot become an option or a second line.
   - A planted `handoff-advised` or `session-started` row can only silence or repeat the line. It
     opens no gate, and on the meta stream it binds no session.
   - The new texts of `pre_tool_use.py` change no decision of the net or of the command gate.
   - A slow, locked or broken journal never blocks a call and never prints an error.
2. **The full built-in `/security-review`**, on the commit, before the push.
3. **A separate merge question.** The lead asks the user for it, apart from the publish question.
4. **The release check**, old copy against new copy:
   - every hook event in a project with no journal, with `"db": null`, and with no database file:
     same output, same file tree;
   - a session that is no lead: byte-identical output for an ordinary call, a failed call, an output
     that names `next-step`, a `design-committed` past the threshold, a `not-ready` and a `ready`
     verdict, a Write and an Edit;
   - the lead case: below, at and above the threshold, the repeat rule, a resume, a compaction, `off`,
     a locked journal;
   - the net's test corpus: the same decision for every command;
   - 0.63.1 reading a journal with the row;
   - the A/B of the no-lead path, twice.

## Risks

- **The models may act too early or not at all.** The line asks to finish the step first. No eval
  shows how the two session models react. SC-008 reads it in use.
- **The line can be missed.** An append whose output a helper hides brings none. The skill's rule
  after a compaction still holds.
- **The 100k step is a judgment.** It is one constant.

## The measure after the release

Counts only, read-only. Set `:since` to the release date and `:cap` to the threshold. The query was
checked on a made-up journal. The baseline on this repository's journal on 2026-12-26: 5 lead
sessions that wrote a `next-step` have an end record, and 1 of them passed 500k tokens (607k).

```sql
WITH mark AS (
  SELECT DISTINCT stream FROM events
  WHERE (type = 'flow-started' AND json_extract(data, '$.kind') = 'lead')
     OR (type = 'deviation' AND trim(json_extract(data, '$.kind')) = 'lead-stream')),
lead AS (
  SELECT DISTINCT substr(actor, instr(actor, '@') + 1) AS s FROM events
  WHERE type = 'next-step' AND actor LIKE '%@%' AND stream IN (SELECT stream FROM mark)),
peak AS (
  SELECT json_extract(data, '$.session') AS s, max(json_extract(data, '$.context_max')) AS top
  FROM events WHERE type = 'session-ended' AND ts >= :since GROUP BY 1),
line AS (
  SELECT json_extract(data, '$.session') AS s, count(*) AS n, min(seq),
         json_extract(data, '$.tokens') AS first
  FROM events WHERE type = 'handoff-advised' GROUP BY 1)
SELECT count(*) AS lead_sessions, sum(top >= :cap) AS past,
       sum(top >= :cap AND n IS NOT NULL) AS past_with_line,
       sum(top >= :cap AND n IS NULL) AS past_without_line, sum(n) AS lines,
       sum(top - first < 100000) AS ended_within_100k, max(top - first) AS largest_growth
FROM lead JOIN peak USING (s) LEFT JOIN line USING (s);
```

The line helps when `past_without_line` stays at 0 and `ended_within_100k` is at least half of
`past_with_line`.

---

# Build Plan

For a fresh build session. Tests first. Every new test starts red, except the pins of T001 and the
tests of T016. The parts of `test_hooks.py` are in one file, so one worker owns it.

## Setup / foundations

- [x] T001 — Pins, green before any change: an ordinary PostToolUse Bash call of a session that is no lead, on a journaled project, opens exactly the files of today and starts no process, for 2 KB of output and for an output that names `next-step` (`audit_driver`, both `audit_envs`); the two refusal texts keep their other words — file(s): `shipgate/tests/test_hooks.py` — done when: green on the base commit

## The row

- [x] T010 — Test first: the shape of `handoff-advised` (each missing key, a wrong type, a negative count), `vocab` lists it — file(s): `shipgate/tests/test_journal_shapes.py` — done when: red for the missing type
- [x] T011 — The vocabulary entry and the shape — file(s): `shipgate/scripts/_journal/vocab.py` — done when: T010 passes

## The decision

- [x] T012 — Test first, `nudge --event next-step`: 499,999 and 500,000; the sentences of the line word for word, with the numbers from the arguments; 612k, 640k, 711k, 712k; a `session-started` after the line (resume, compact); 505k after a compaction and a line at 612k; no `session-started` row; a new session id; `off`, a settings file and a bad value; an older seq; a row of another session; a row with no session; a forced `next-step` on a work stream; no `--session`; one row per line with exactly four keys, and none without a line — file(s): `shipgate/tests/test_journal_handoff.py` — done when: red
- [x] T013 — `LeadAdvice`, `lead_advice`, the constants, `--session` and the write in `cmd_nudge` — file(s): `shipgate/scripts/_journal/handoff.py`, `shipgate/scripts/_journal/cli.py` — done when: T012 passes, `TestNudge`, `TestLeadImportCost` and `TestShapesImportCost` pass unchanged

## The hook

- [x] T014 — Test first, `TestLeadContextLine` on `LeadUmbrellaCase`, through the real hook with a transcript fixture and `CLAUDE_CODE_SESSION_ID` set for the appends: below and at the threshold; the text form, `--json`, a batch; both output fields hold the same line; the repeat rule; a resume and a compaction row; `off` in the nested repository; an unreadable transcript (a FIFO, a directory, a missing file, a relative path); a subagent's call; an older quoted append; a session that is no lead prints the lead's append line and gets no output and no row; a locked journal gives the line in under 2 seconds and no row, and the next report writes it; a read-only file; a broken file; `"db": null`; no journal; a `design-committed` in the same output keeps the line of today, byte for byte — file(s): `shipgate/tests/test_hooks.py` — done when: red for each case that expects a line
- [x] T015 — `ADVICE_WORDS` and the lead path of `context_nudge` — file(s): `shipgate/hooks/post_tool_use.py`, `shipgate/hooks/_nudge.py` — done when: T014, T001 and `TestContextNudge` pass; the test that holds the event words equal also covers `next-step`

## The readers

- [x] T016 — Test: a journal with the row and the same journal without it, for each reader of the table above; the session stays bound to its lead stream, a finished stream stays finished, a commit go stays in force. The same with a type that no vocabulary names, which is what an older copy sees: every reader exits 0, `doctor` lists it, `import` takes it, `append` refuses it — file(s): `shipgate/tests/test_journal_lead.py` — done when: green, and red when the row is put on a work stream by hand

## The texts

- [x] T020 [P] — Test first, then the two texts of `pre_tool_use.py`: both name the gate word as the first option; the fallback hold names it for each gate — file(s): `shipgate/tests/test_hooks.py`, `shipgate/hooks/pre_tool_use.py` — done when: the new test passes and every PreToolUse class passes unchanged
- [x] T021 [P] — Test first, then the `lead` skill: the new sentence and "Find the open lead stream." join `LEAD_ANCHORS` — file(s): `shipgate/tests/test_prose.py`, `shipgate/skills/lead/SKILL.md` — done when: the anchors pass and the body has at most 4,500 characters
- [x] T022 [P] — The README paragraph, "four substring checks" and the settings row — file(s): `shipgate/README.md` — done when: `test_prose.py` and `test_settings.py` pass

## Release

- [x] T030 — The version and the changelog entry; the lead gives the number — file(s): `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `shipgate/CHANGELOG.md` — done when: `test_changelog.py` and `test_release.py` pass, and `claude plugin validate` passes for shipgate
- [x] T031 — Red evidence: extract the base commit with `git archive` into the scratchpad, copy the new test modules in, run them there — file(s): none — done when: each new test but the pins fails there for the missing feature
- [x] T032 — The A/B of the no-lead path, twice, against the base copy — file(s): none — done when: SC-003 holds, or the difference is explained
- [x] T033 — The full suite in its parts, in the main session, and the new tests on `/usr/bin/python3` — file(s): none — done when: every part passes after the last edit
- [x] T034 — The security plan above, steps 1 to 4, and the public-repo grep of the diff — file(s): none — done when: no open finding and no private name

The release is a minor version of shipgate. After the merge, `claude plugin tag --push` runs in
`shipgate/`, on the merge commit. shipgate-hud and astrolabe get no release.

## Traceability

- FR-001 → T012, T014, T015
- FR-002 → T012, T013, T014
- FR-003 → T012, T014
- FR-004 → T012, T013, T014
- FR-005 → T012, T013
- FR-006 → T014, T015
- FR-007 → T010, T011, T012, T013
- FR-008 → T016
- FR-009 → T013, T014
- FR-010 → T001, T014, T015
- FR-011 → T014
- FR-012 → T021
- FR-013 → T020
- FR-014 → T022, T030, and the two ADR amendments of the design
- SC-001 → T012, T014
- SC-002 → T012, T014
- SC-003 → T001, T032
- SC-004 → T016
- SC-005 → T014
- SC-006 → T020, T034
- SC-007 → T021
- SC-008 → no task: measured in use with the query above

## Deviations & notes (filled during implementation)

- 2026-12-26 — Design: the sentence for the `lead` skill ends with "past the threshold", not with
  "past it" as ruled. Impact: 11 characters more, 4,446 of 4,500.
- 2026-12-26 — T001: `audit_driver` in `test_hooks.py` lost its list when a hook ends with
  `sys.exit`, as `post_tool_use.py` does. It now writes the list in a `finally`. Impact: test code
  only; its other users pass unchanged.
- 2026-12-26 — T014: Apple's SQLite keeps the `-wal` and `-shm` files after the last close. With
  them, a journal in a read-only directory opens and takes the row, so the line is right there. The
  test removes both files first. Impact: the table row "a read-only directory" holds for a journal
  with no side files.
- 2026-12-26 — T015: the docstring of `session_start.py` said that nothing reads its rows as a
  window. The nudge now does, so the docstring says so. Impact: a comment in a fourth hook file.

- 2026-12-26 — Review round 1, ruled by the lead: a context that falls by 100k tokens or more counts
  as a new start. Reason: a line with the old number right after a compaction silenced the lead from
  500k to 712k. Impact: one comparison in `lead_advice`, FR-004 and ADR 0022 B4.

- 2026-12-26 — Review round 1, security pass: `lead_advice` read the settings first, so a session
  that is no lead could wait up to the hook's 10 seconds on a heading with 800 inner spaces. The
  settings now come after the row, the session and the lead mark. Impact: the order of the checks.
- 2026-12-26 — Review round 1: the lock wait of 1 second began only after `connect`, which waits 5
  seconds itself. `connect` now takes the wait (`store.py`, one more file). Impact: an exclusive lock
  ends the call after about 1 second.

- 2026-12-26 — T032, measured on the final tree against 0.63.1 with Python 3.15, 10 cores and a load
  of 6.0 and 6.2: 30 rounds, alternated, a warm-up round dropped, two runs. The paired medians of new
  minus old: no journal -0.19 and +0.46 ms, 2 KB of output -0.62 and -0.33 ms, 200 KB +0.67 and
  -0.83 ms, an output that names `next-step` -0.21 and +0.62 ms. The same files opened, no process.
  SC-003 holds.
- 2026-12-26 — T034: steps 1 and 4 of the security plan ran on the working tree. Step 2 (the built-in
  review on the commit) and step 3 (the merge question) come after the commit go. The release check
  runs again on the PR head.

## What changed

- A lead session gets one advice line, for you and for the model, when it appends a `next-step` and its context is past the `handoff` threshold.
- The line comes once per session start and again for each 100k tokens more. `handoff: off` turns it off.
- Each line leaves one `handoff-advised` row in the journal. A session that is no lead sees no change.
- The command hook's refusals name the gate word as the first option of the question.

## Review round 1

Three reviewers on the working tree: one for correctness, design and simplicity, one for shape, and
the briefed security pass with probes through the real hook against 0.63.1. No vulnerability. Not
ready: 4 MEDIUM and 6 LOW findings went to a fix.

- F1 MEDIUM `_journal/handoff.py:721` — A session that is no lead could wait up to the hook's 10 seconds, because the settings were read before the row, the session and the lead mark. Fixed.
- F2 MEDIUM `_journal/handoff.py:732` — A line with the old number after a compaction silenced the lead from 500k to 712k. Fixed: the lead ruled that a fall of 100k or more is a new start.
- F3 MEDIUM `_journal/handoff.py:697` — The row was an open dict, so a dropped key would lose the row with no error. Fixed: `HandoffAdvisedPayload`.
- F4 MEDIUM `_journal/handoff.py:711` — A second definition of a stored count took negative numbers. Fixed: `_count_or_none`.
- F5 LOW `_journal/cli.py:952` — The lock wait of 1 second began after `connect` had waited 5. Fixed: `connect` takes the wait.
- F6 LOW `hooks/post_tool_use.py:327` — A comment said that a call with neither boundary word imports nothing. Fixed.
- F7 LOW `tests/test_hooks.py:7755` — A relative transcript path was also a missing file, a docstring claimed too much, and two session values had no case for "no process". Fixed.
- F8 LOW `tests/test_journal_lead.py:729` — The control row was not the same row, and one changed reader was enough. Fixed: the same row, three named readers.
- F9 LOW `prd/lead-context-line.md:161` — Three limits were not named: text beside the `--json` output, an own actor label, a journal in DELETE mode. Fixed.
- F10 LOW `prd/lead-context-line.worklog.md:284` — "Binds no session" holds on the meta stream only, and a line reference had moved. Fixed.

### Rejected findings

- `_journal/cli.py:337` (MEDIUM 82): refuse `--event next-step` with no `--session`. Rejected: the design rules that such a call prints nothing and exits 0.
- `hooks/_nudge.py:166` (LOW 80): a quoted old boundary line takes the boundary path. Rejected: the design accepts it, and the next report brings the line.
- `shipgate/CHANGELOG.md:21` (LOW 80): the entry does not name the fallback hold. Rejected: that text shows only when `authorize` gives no message of its own.
- `_journal/handoff.py:676` (LOW 75): one helper for "the newest row of its type". Deferred: it edits the nudge of a work stream, which this change leaves as it is.
- `_journal/cli.py:945` (LOW 80): `_lead_line` takes the whole argument object. Deferred: the module's commands do the same.
- `hooks/_nudge.py:42` (LOW 78): `boundary_append` now also finds a `next-step`. Deferred: a rename touches the old path for no change in behaviour.
- `hooks/_nudge.py:29` (LOW 70): the pattern is a template now. Deferred: one reader fills it, and a test reads both forms.
- `hooks/_nudge.py:171` (LOW 60): the subagent check stands in two hooks. Deferred: `pre_tool_use.py` takes only text changes here.

## Review round 2

One reviewer on the fix diff, with all lenses and the security probes again. All ten findings are
fixed: five of the fixes were undone in a copy, and the tests went red. No vulnerability. Ready.

- F11 LOW `_journal/handoff.py:733` — A lead still waits on a `shipgate.md` heading with hundreds of inner spaces. Fixed in the text: the PRD names the limit. The regex is older than this change.
- F12 LOW `adr/0022-the-context-nudge-rides-the-posttooluse-bash-hook.md:206` — The text said that a planted row can only cost a line. Fixed: it can silence or repeat the line.
- F13 LOW `prd/lead-context-line.worklog.md:103` — The design showed the old type of the row. Fixed.
- F14 LOW `_journal/vocab.py:473` — The new type stood between a pair of types that belong together. Fixed: it stands above both.
- F15 LOW `prd/lead-context-line.md:169` — The wait of 1 second is the nudge's alone. Fixed: the text names the artifact claim.

## Rejected findings

Each review round holds its own list. Round 2 rejected none.
