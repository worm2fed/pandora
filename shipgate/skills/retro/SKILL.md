---
name: retro
description: Turn the flow journal's counts into proposals. Runs `journal.py retro` over a window and the window before it, maps each count to a kind of proposal by a fixed table, and gives each proposal a follow-up bar verdict and a home. Counts only; it changes nothing. Run it as `/shipgate:retro [--since YYYY-MM-DD] [--until YYYY-MM-DD] [--journal PATH ...]`.
disable-model-invocation: true
---

# Retro

The retro reads the flow journal back. `journal.py retro` counts one window and the window
before it, for the project's journal and for each other journal the user names. This skill
turns those counts into proposals. Only the user starts it, as `/shipgate:retro`: the model
does not load it on its own (ADR 0048).

> **Writing for people.** A report a person reads follows the STE-80 principles: sentences of
> about 20 words with one idea each, common words, one term per concept, the same term every
> time, one action per step, active voice, no clause chains joined by dashes or parentheses.
> Shorter sentences, not fewer facts: every file:line, severity, confidence, failure scenario,
> command, exit code, count and verdict the report carried stays in it. Code, commands and
> error text go in fenced blocks, not in prose.

## Standing rules

**It acts on nothing.** The retro edits no file. It opens no issue and closes none. It
closes no stream, appends nothing to a journal and makes no network call. It never runs
`sweep`: the user does. It ends with its report. The report asks no question, opens no
dialog and offers no next act. The user acts on a proposal in a later message, and that
message starts its own work.

**Counts only.** `journal.py retro` is the only tool that reads a journal here. Never open a
journal or a transcript with any other tool: no `sqlite3`, no other `journal.py` command, no
Read of a database or a transcript file. Name each journal by its label (J1, J2 and so on),
never by its path, not even a path the user typed. Name no stream, no session and no text
from a row. The command prints none of them, and the report adds none. So the report is
safe to paste into a public issue.

**Every proposal passes the follow-up bar or says where it waits.** The follow-up bar: a
follow-up is built only when it gives a wrong result or blocks a real flow. Everything else
waits on the wait list or closes unbuilt. The wait list is the project's own place for the
follow-ups that do not pass the bar yet: a tracking issue, a label or a file that the
project names. The retro names the wait list as a home and adds nothing to it. A proposal
passes only when it names the wrong result or the blocked flow. When the counts alone cannot
answer the bar's question, the proposal does not pass yet: it waits, and its reason names
the check that would answer it. The bar keeps a retro from adding to the list of follow-ups
by default.

## Steps

### 1. Count

Run the command with the user's arguments, unchanged and in their order:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" retro --json [--since YYYY-MM-DD] [--until YYYY-MM-DD] [--journal PATH ...]
```

- With no dates, the window is the 30 whole UTC days that end today. The previous window
  has the same length and ends the day before the window starts.
- J1 is the project's journal. J2, J3 and so on are the `--journal` paths, in the order
  given.
- The output is one JSON line: `window`, `previous` and `journals`. Each journal holds its
  `label` and two blocks of counts, `now` and `previous`. A share is `null` when its
  denominator is 0.

The exit code decides the next step:

- **0**: the counts are printed. Go on.
- **1**: a journal cannot be read. Show the label and the reason the command prints, and
  stop.
- **2**: a date is not `YYYY-MM-DD`, or `--since` is after `--until`. Show the usage message,
  and stop.

With no `python3`, say so and stop. No other tool reads the journal instead.

### 2. Show the counts

Run the same command without `--json`, and show its output unchanged in a fenced block.
Each count prints with the previous window's value in brackets. Each journal is its own
block. Do not add a sum across journals.

### 3. Map the counts

Read each row of the table against the `now` block of each journal, and compare with its
`previous` block where the row says so. A share that is `null` in either window gives no
comparison. A row that fires gives one proposal. A row that fires in several journals gives
one proposal that names each label with its count. A row that does not fire gives no
proposal.

| Count | Signal | Kind of proposal | The bar asks |
| --- | --- | --- | --- |
| A gate with 0 fires in both windows: `gates.stop_blocks` or `gates.review_cap` | a component that never fired | a component to remove, or a test that proves it can fire | Does its silence hide a dead check? |
| `forced.total` above 0 | a gate went round | a rule for a hook, or a fix | Did the forced row let a wrong result through? |
| A plugin kind in `deviations.by_kind`, or `deviations.other_rows`, at 3 or more rows | a repeated deviation | a line for `CLAUDE.md`, a rule for a hook, or a skill to write | Does it give a wrong result or block a real flow? |
| The observed share, `verify.observed` of `verify.recorded`, below the previous window | a verify habit | a sentence in `verify`, or nothing | Only when a gate reads `observed` |
| `verify.contradicted` above 0 | a pass claim that the run log denies | a fix | Yes: a wrong result |
| The share of user decisions after implement, with the go, spend and close-out gates left out, above the previous window | unknowns surface late | a `clarify` change or the `clarify_confirm` setting | Did a late decision rework a task? |
| `review.third_not_ready` above 0, or `review.precision` below the previous window | a review loop or noise | a review rule | Did a round fix nothing? |
| `review.findings.deferred` above 0 | the store of follow-ups | one bar verdict per finding the user names | As the bar |
| 2 or more streams with 3 or more commit gos: `3+` in `go.streams_by_commit_gos` at 2 or more. Leave out a journal that sets `commit_go: commit`. | the user is asked too often | the setting `commit_go: build`: one go covers the commits of a build | Does it block a real flow? |
| `go.unrequested` above 0 | a go with no request | a check of the go record | Does a hand check explain it? |
| `pr.briefed_no_builtin` or `pr.no_key` above 0 | a security pass not on record | a rule for a hook | Was a pass owed? |
| `streams.dormant` above 0, in J1 | streams to close | `sweep`, run by the user | Not a follow-up |

The share of user decisions after implement reads `decisions.no_go_spend_close_out`: its
`after` count over `before` plus `after`.

### 4. Write the proposals

Each proposal names five things:

1. **The count**, with the journal's label, the value of the window and the value of the
   previous window.
2. **The kind**, from the table.
3. **The bar verdict**: it passes, or it does not pass.
4. **The reason**, in one sentence. It names the wrong result or the blocked flow, or it says
   why the counts show neither, or it names the check that would answer the bar's question.
5. **The home**: one of a new issue, an existing issue, the wait list, closed unbuilt, or
   `sweep`.

Choose the home by these rules:

- A proposal that passes goes to a new issue. It goes to an existing issue only when the user
  named that issue in this session. The retro makes no network call to look for one.
- A proposal that does not pass yet, because a check or more data could still make it pass,
  goes to the wait list. Its reason names what would make it pass.
- A proposal with nothing to wait for closes unbuilt.
- Streams to close go to `sweep`. The command names no stream, so the user runs `sweep` on the
  project's own journal, and `sweep` names the streams.
- For `review.findings.deferred`, the proposal gives the count only. The user names the
  findings to judge in a later message, and each named finding then gets its own bar verdict.

Show the proposals as one table, one row per proposal:

```
| # | Journal | Count (previous) | Kind | Bar | Reason | Home |
```

After the table, one line names the rows that did not fire, so the reader sees that each
row was checked.

### 5. Name what the counts cannot show

End the report with these lines:

- **Repeated asks and corrections.** The retro reads no transcript, so it cannot count them.
- **The maximum context of a flow session.** The retro does not count it. `journal.py stats`
  prints its median, and the user runs that command, not the retro.

When the user compares the counts with an older retro, a release can change how a count is
computed. A recount of an old window then changes too, and that release's CHANGELOG entry
says so.

The report ends here. It asks no question and offers no next act.
