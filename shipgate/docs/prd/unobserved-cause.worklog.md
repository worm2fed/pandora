---
type: worklog
title: "Worklog: a verify-run stores why it was not observed"
created: 2026-12-04
updated: 2026-12-04
tags:
  - worklog
  - shipgate
  - verify
  - journal
status: review
issue: "#104 (shipgate), child of #37"
related:
  - "../adr/0033-a-verify-run-names-its-commands-and-the-journal-records-what-it-saw.md"
  - "../adr/0032-the-bash-hooks-log-each-observed-run-by-session.md"
  - "./observed-run-match.worklog.md"
---

# Worklog: a verify-run stores why it was not observed

> Issue #104. No PRD: the change is one function and one key, and the user set its scope
> (journal seq 5298). The amendment of #104 to ADR 0033 holds the decision. This file holds
> the cause analysis, the short design and the build plan.

---

# Cause analysis

**The report.** A session in a production project said that after a `/clear` every
`verify-run` it appended was stored `observed: false`, although its runs and exit codes were
real. The first reading: the Bash shell keeps the old `CLAUDE_CODE_SESSION_ID` after a
`/clear`, while the hooks log each run under the new id.

**The probe (2026-12-04).** Claude Code 2.1.336, Haiku, a nested interactive `claude` under
a Python pty, this branch's shipgate loaded with `--plugin-dir`, a throwaway journaled git
repository, and a project hook that logged each event's payload `session_id` and its own
`CLAUDE_CODE_SESSION_ID`. Each step ran one Bash call that printed the shell's id. 13 cases:

| Case | Shell id equals hook id and log name |
| --- | --- |
| startup | yes |
| `/clear` | yes, the new id |
| `/compact` | the id does not change |
| `/resume` | yes, the resumed id |
| a start with an id already in the environment | yes: Claude Code replaces it |
| `/clear` after that | yes |
| a subagent's Bash call | yes, the parent's id |
| `--resume --fork-session` | yes |
| `/branch` | yes |
| `/clear` after `/branch` | yes |
| the user's real `HOME` and shell profile | yes |
| `/clear` after that | yes |
| a SessionStart hook that writes the id into `CLAUDE_ENV_FILE` at startup only, then `/clear` | yes: the env file is kept per session |

**The cause.** The lead read the reporting project's journal and transcripts. Both sessions
had run logs under their own ids (701 and 601 rows), and their events carry the same ids.
The 16 rows were not observed because their `cmd` was other text than the Bash call that
ran. One call held a proving command piped to `tail`, a chained `echo` of the exit code and
a second command, and the row cited only the two core commands. Other rows shortened a
command with an ellipsis or put a placeholder in place of a path. Each append printed the
`unmatched` notice.

**This repository's journal.** 177 rows carry `observed`: 143 true, 34 false. The 34 come
from 16 sessions. 15 of the 16 also have observed rows, most of them after the last miss, so
those sessions had a log, and the misses are per command. The two sessions that started
with a `/clear` label their later rows, and their go requests, with the new id.

**Why it slipped through.** The append prints the cause once and stores only `observed` and
`contradicted`. Nothing in the journal tells a mis-cited command from a session with no log,
so the report read as a session-id fault.


---

# Design

## What changed

- A `verify-run` that is not observed now stores why in `unobserved`: `no-session`, `no-log` or `unmatched`.
- The journal owns the new key: a value the caller sends is dropped.
- `stats --json` counts the rows that are not observed by cause, in `verify_unobserved_by`.
- The notice for an unmatched command says what to cite: the whole Bash call as typed, best one that runs the command alone.

## Approach

Inline design: the user's decision leaves one approach (journal seq 5298).
`_record_observation` stores the cause that `observe` already computes, in a third
journal-owned key, `unobserved`, beside `observed` and `contradicted`. `stats --json` counts
the rows by cause. The `unmatched` notice says in plainer words what "exact" means. Nothing
else changes: the session the append reads, the labels, the match, the run log, the hooks
and the gates.

## Decisions on record

| Fork | Decision | Who | Journal |
| --- | --- | --- | --- |
| F1 how a row finds its log | no change to the match; store the cause in one owned key (`no-session`, `no-log`, `unmatched`); no freshness fact; no split notice | user, relayed by the lead | seq 5298 |
| F2 the label | unchanged: the shell's id (ADR 0005, ADR 0010) | user, relayed by the lead | seq 5298 |
| F3 tests | unit tests: each of the three causes stored; no key on an observed, contradicted or empty row; both keys on a mixed row; the caller's value dropped; the 1 KB cap; the key and its values pinned. No test of a stale log file; no live probe | user, relayed by the lead | seq 5298 |
| F4 scope | `stats` counts by cause; no shared function with #109 or #106 | user, relayed by the lead | seq 5298 |
| key name | `unobserved`, short and next to `observed` | executive | this worklog |
| stats shape | a map `verify_unobserved_by` in the JSON only; the table and the footer line do not change | executive | this worklog |

## Data flow

```text
journal.py append (verify-run)
  -> append_event: shape check, outcome, cap check (the caller's payload only)
  -> _record_observation: drop the caller's observed / contradicted / unobserved
       observe(commands, CLAUDE_CODE_SESSION_ID) -> Observation(commands, cause, root)
       observed     = Observation.observed
       contradicted = True when any command is contradicted
       unobserved   = Observation.unobserved   (new: cause or "unmatched", or None)
  -> insert, then the notices (not_observed_lines)
```

## The contract

- `Observation.unobserved` (new property in `scripts/_journal/runs.py`): None when no
  command is in the state `UNMATCHED`; else the observation's `cause` (`NO_SESSION`,
  `NO_LOG`) when it has one; else `UNMATCHED`. The three values are the constants that
  exist today: `"no-session"`, `"no-log"`, `"unmatched"`.
- `UNOBSERVED_KEY = "unobserved"` in `scripts/_journal/vocab.py`, beside `OBSERVED_KEY` and
  `CONTRADICTED_KEY`, and named in the `verify-run` shape comment.
- `_record_observation` (`scripts/_journal/append.py:275-293`) pops the key with the other
  two and sets it when the property is not None.
- `stats`: per stream, `verify_unobserved_by` maps each of the three causes to the count
  of rows stored `observed: false` with that value, seeded with 0 like the `go` map. The
  totals merge the maps with `_merge_counts` over the same seed. A row stored before this
  change, and a value outside the three, are not counted there (review round 1, F3).
- `NoMatchCause` and `UnobservedCause` are `Literal`s in `vocab.py`; `runs.py` types
  `NO_SESSION`, `NO_LOG`, `Observation.cause` and the property with them (review round 1,
  F1, F2 in part, F5).
- `NO_RUN` notice (`runs.py:225-228`), one line:
  `no foreground Bash call in this session's log has exactly this text; run the command
  alone in one call, with no pipe and no chained command, and cite that call as typed; a
  call past the Bash time limit moves to the background and is never seen`.

## Files

- `shipgate/scripts/_journal/runs.py`: the property and the notice text.
- `shipgate/scripts/_journal/vocab.py`: the key constant and the shape comment.
- `shipgate/scripts/_journal/append.py`: `_record_observation`.
- `shipgate/scripts/_journal/stats.py`: `verify_unobserved_by`.
- Tests: `shipgate/tests/test_journal_gates.py` (`TestVerifyRunObservation`),
  `shipgate/tests/test_journal_runs.py`, `shipgate/tests/test_journal_doctor.py` (the stats
  observation case).
- Docs: `shipgate/docs/adr/0033-…` (the amendment), `shipgate/README.md` (the `append` and
  `stats` rows, the verify paragraph), `shipgate/docs/glossary.md` (**observed run**),
  `shipgate/skills/verify/SKILL.md` (the owned keys and the notice bullet),
  `shipgate/CHANGELOG.md`, the version in `shipgate/.claude-plugin/plugin.json` and
  `.claude-plugin/marketplace.json` (0.48.2, set by the lead: 0.48.0 and 0.48.1 come first).

## Risk ranking

`signals.py hotspots` over the changed code files (source `graph`): `vocab.py` churn high,
fan-in top, fix low; `append.py` churn high, fan-in high, fix low; `stats.py` churn high,
fan-in low, fix low; `runs.py` churn mid, fan-in mid, fix low. `vocab.py` and `append.py`
are pinned before the change by the existing `TestVerifyRunObservation` cases (`observed`,
`contradicted`, the caller's marks dropped, the cap measured before the owned keys), and T001
runs them on the unchanged tree. The change to `vocab.py` adds one constant and touches no
other entry.

## Reference implementation

`_record_observation` and the `contradicted` key (`append.py:275-293`): the same owned-key
pattern, set after the cap check and dropped from the caller's payload, as `recorded_by`
(ADR 0010) before it. `stats` mirrors `deviation_kinds` (a map per stream, merged in the
totals with `_merge_counts`).

## CLAUDE.md / impact-map compliance

- Plugin: shipgate only. The hooks do not change, so the no-op path is untouched.
- Public repo: no private project name, path, session id or user in any file. The reporting
  project is "a production project"; counts only.
- Tests: three foreground suite runs with a temporary `HOME` and `CLAUDE_CONFIG_DIR`, no
  `-t .`; every test module keeps `import _sandbox`.
- Version: a behaviour change bumps `plugin.json` and `marketplace.json` together.

---

# Build Plan

Tasks in dependency order. Tests are written red first.

- [x] T001 — Baseline: run the observation and stats tests on the unchanged tree — file(s): none — done when: `TestVerifyRunObservation`, `test_journal_runs.py` and the stats observation tests pass, with their counts recorded here.
- [x] T010 — Red tests for the stored cause: in `TestVerifyRunObservation`, no session id stores `unobserved: "no-session"`; an id with no log stores `no-log`; a log with other runs stores `unmatched` and prints the new `NO_RUN` line; a matched row, a contradicted-only row and an empty list store no key; a row with one unmatched and one contradicted command stores both keys; a caller's `unobserved` is dropped on a matched row and replaced on an unmatched one; a 1,024-byte payload lands with the key and 1,025 bytes are refused; the three stored values equal the constants of `runs.py`. In `test_journal_runs.py`, `Observation.unobserved` for each case — file(s): `shipgate/tests/test_journal_gates.py`, `shipgate/tests/test_journal_runs.py` — done when: the new tests fail on the unchanged code for the missing key and the old notice text.
- [x] T011 — The key: `UNOBSERVED_KEY` and the shape comment in `vocab.py`; the `Observation.unobserved` property and the new `NO_RUN` text in `runs.py`; `_record_observation` pops and sets the key — file(s): `shipgate/scripts/_journal/vocab.py`, `shipgate/scripts/_journal/runs.py`, `shipgate/scripts/_journal/append.py` — done when: the T010 tests pass and the T001 tests still pass.
- [x] T012 — `stats` by cause: a red test in the stats observation case (rows with each value, a row with none, a row stored `observed: true` with a stray value that is not counted), then `verify_unobserved_by` per stream and merged in the totals; the text output does not change — file(s): `shipgate/tests/test_journal_doctor.py`, `shipgate/scripts/_journal/stats.py` — done when: the test fails before and passes after, and the two footer-line pins still pass.
- [x] T020 — Docs and version: the README rows and paragraph, the glossary entry, the verify skill's owned-key and notice bullets, the CHANGELOG entry for 0.48.2, the version in both manifests — file(s): `shipgate/README.md`, `shipgate/docs/glossary.md`, `shipgate/skills/verify/SKILL.md`, `shipgate/CHANGELOG.md`, `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` — done when: the prose and manifest tests pass, and a grep of the diff finds no private name.
- [x] T030 — Full suite: three foreground runs (`-p 'test_[a-i]*.py'`, `-p 'test_j*.py'`, `-p 'test_[k-z]*.py'`) with a temporary `HOME` and `CLAUDE_CONFIG_DIR`, one `verify-run` per run — file(s): none — done when: the three runs pass and their counts are recorded here.
- [x] T040 — Review: the review skill on the working tree, at most two rounds, a ready verdict as the last event; no commit, no push — file(s): this worklog — done when: a verdict is recorded.

## Traceability

| Decision | Tasks |
| --- | --- |
| F1 the stored cause | T010, T011 |
| F1 the plainer notice | T010, T011 |
| F2 labels unchanged | T001 (the existing label tests run unchanged in T030) |
| F3 the unit tests | T010, T012 |
| F4 stats by cause | T012 |
| Docs and version | T020 |

## Deviations & notes (filled during implementation)

- T001: the baseline run of `test_journal_[dgr]*.py` filtered to the observation, run-log and
  stats tests ran 65 tests, OK, on the unchanged tree.
- Executive (scale): the build runs inline, with no worker subagents. The change is one
  function and one key.
- T001: its own `verify-run` (seq 5318) was stored not observed. The Bash call held two test
  runs joined by `;`, and the row cited only the second. This is the cause of #104 in this
  session: each later run that a row cites is its own Bash call.
- T010: red on the unchanged code, 37 tests, 3 failures and 5 errors, each from the missing
  key, the missing `Observation.unobserved` or the old notice text. The test that an
  observed, contradicted or empty row stores no key passed already: it pins today's rows.
- T011: green, 71 tests (the 65 of T001 and 6 new).
- T012: red first, `KeyError: 'verify_unobserved_by'` (6 tests, 1 error). That run shared
  one Bash call with the test edit, so no row cites it. Green after the change: 31 stats
  tests. The table and the footer line do not change; the test pins both.
- T020: `test_prose.py` pins the verify skill's citing sentences word for word. Four
  sentences changed by decision (the owned keys, the notice causes, the whole-call rule, the
  stored cause), so the test pins the new text. 127 prose tests pass. The added lines hold
  no private name, path or session id (a grep of `git diff -U0` and this worklog).
- Version: the lead set 0.48.2 (2026-12-04). #105 merged as 0.48.0 and #109 builds as
  0.48.1. This change has no commit, so the lead fast-forwards the worktree to `main`
  before the final suite runs.
- T030, first pass on the old base (shipgate 0.47.2 plus this change): `test_[a-i]*.py`
  985 tests, OK, 1 skipped; `test_j*.py` 1197 tests, OK (one `ResourceWarning: unclosed
  database` printed). The third run waits, and all three run again on the new base.
- Base: the worktree was fast-forwarded to `main` at 02e0296 (shipgate 0.48.0) by the
  lead's procedure: back up, reverse-apply this change's own patch of the four files that
  `main` also changed, `merge --ff-only`, re-apply with `--3way`, resolve by hand, unstage.
  Three conflicts, all expected: both versions now read 0.48.2, and the CHANGELOG has this
  entry above `main`'s 0.48.0 entry. A line-by-line check against the backups found every
  own line in place and the other 11 files unchanged.
- T030, final, on `main` 02e0296 plus this change, three foreground runs with a temporary
  `HOME` and `CLAUDE_CONFIG_DIR`, each its own Bash call:

  | Run | Tests | Result |
  | --- | --- | --- |
  | `-p 'test_[a-i]*.py'` | 985 | OK, 1 skipped |
  | `-p 'test_j*.py'` | 1197 | OK (one `ResourceWarning: unclosed database` printed) |
  | `-p 'test_[k-z]*.py'` | 745 | OK, 1 skipped |

## Review round 1

The review workflow (run wf_78c14ec1-ac3): lenses correctness, conventions+design and shape;
15 findings, 7 above the floor of 60, 0 refuters (verify `high-only`, no BLOCKER or HIGH).
Verdict: not ready, for 3 MEDIUM findings. The fixes are small, so this session runs them.

- F1 MEDIUM `_journal/runs.py:182` — `Observation.unobserved` returns `Optional[str]`, but its values are a closed set; `vocab.py` declares closed values once as `Literal`s. Fix: `UnobservedCause` in `vocab.py`, and the property returns it.
- F2 MEDIUM `_journal/runs.py:164` — `Observation.cause` and `CommandRun.state` are plain strings, so a cause can sit next to a matched command. Fix in part: `cause` is typed `NoMatchCause`; the `state` `Literal` and a sum type are deferred.
- F3 MEDIUM `_journal/stats.py:159` — `verify_unobserved_by` counts any string and has no seeded keys, so zero and absent mean the same. Fix: seed the three causes with 0, as the `go` map is seeded, and count only those.
- F4 LOW `prd/unobserved-cause.worklog.md:9` — the front matter reads `status: designing`. Fix: `review`.
- F5 LOW `_journal/vocab.py:611` — the three values live in `runs.py` and are copied into a `vocab.py` comment. Fix: the comment names `UnobservedCause`, and `runs.py` types its constants with it.
- F6 LOW `tests/test_journal_gates.py:1400` — two blank lines inside the class. Fix: one.
- F7 LOW `_journal/stats.py:209` — `verify_unobserved_by` reads as a split of `verify_unobserved`, but a contradicted-only row, a row with an empty list and a row from before #104 store no cause. Fix: the README and the ADR say so.
- F8 LOW `shipgate/README.md:547` — "replaces a caller's value" is wrong for a key the row does not get: the value is dropped. Fix: "a value the caller sends never survives".
- F9 LOW `shipgate/README.md:546` — the README cites the issue inline; its prose cites ADRs. Fix: cite ADR 0033.
- F10 LOW `prd/unobserved-cause.worklog.md:?` — decision F3 names tests by their number in a report outside the repo. Fix: name them in words.
- F11 LOW `_journal/stats.py:189` — stats counts any string, a legacy row's included. Fixed with F3.

### Rejected findings

- `0033-a-verify-run-names-its-commands-and-the-journal-records-what-it-saw.md:176` (LOW 50): the December notes do not name `unobserved`; no gate reads it, as the amendment says, so the notes on gates need no line for it.
- `_journal/runs.py:241` (LOW 45): "exactly this text" is stricter than the match, which drops a leading `cd <dir> && `; the stricter advice always matches, and the verify skill names the `cd` rule.
- `_journal/runs.py:210` (LOW 35): `observe`'s catch-all returns no commands, so the row stores no cause; an unexpected error has no known cause, and storing none is the honest record.
- F2's rest, deferred: a `Literal` for `CommandRun.state` and a sum type for `Observation` change pre-existing declarations outside #104.

## Review round 2

The orchestrator ran the pass alone: the fix diff is type annotations, one seeded map and doc
wording, and a test pins each change. Each round 1 finding was checked on the code:

- F1 fixed: `Observation.unobserved` returns `Optional[UnobservedCause]` (`_journal/runs.py`); `test_the_owned_key_and_its_values` pins the constants to `get_args(UnobservedCause)`.
- F2 fixed in part: `Observation.cause` is `Optional[NoMatchCause]`; the rest is deferred (round 1, Rejected findings).
- F3 and F11 fixed: `verify_unobserved_by` is seeded with the three causes and counts only them, per stream and in the totals; the stats test adds a value outside the three and a list value, and checks the zeros.
- F4 to F10 fixed: the worklog status, the `vocab.py` comment, the blank line, the README and ADR text on what the map counts, the README wording and citation, and the F3 decision row.
- New findings: none. The match, the hooks and the text output of `stats` do not change.

Verify after the fixes, on `main` 02e0296 plus this change: the observation, run-log and
stats tests, 72 tests, OK; then the suite, `test_[a-i]*` 985 OK (1 skipped), `test_j*` 1197
OK, `test_[k-z]*` 745 OK (1 skipped). Verdict: ready.

Acceptance (issue #104 as retitled): the cause is stored as a journal-owned key (the
`TestVerifyRunObservation` and `TestObserve` tests); `stats --json` counts it per cause
(`TestStatsObserved`); the match does not change (the existing match tests pass
unchanged); no hook changes (`git diff HEAD -- shipgate/hooks` is empty).

The built-in `/security-review` runs on the commit, after the commit go and before the
push, as the release check (`review/references/security-review.md`, step 3).
