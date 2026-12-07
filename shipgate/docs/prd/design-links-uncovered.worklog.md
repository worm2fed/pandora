---
type: worklog
title: "Worklog: design checks its Build Plan with links uncovered"
created: 2026-12-07
updated: 2026-12-07
tags:
  - worklog
  - shipgate
status: reviewed
prd: ""
related:
  - "../adr/0046-the-artifact-graph-is-built-per-call-and-never-stored.md"
  - "./artifact-graph.md"
---

# Worklog: design checks its Build Plan with links uncovered

> Issue #133, a follow-up of #113. Tracked in #37. A scoped change to skill text: no PRD
> and no new ADR. Phases skipped: explore and clarify (the issue states the change and its
> no-op path). Design is inline: one sentence has one viable form.

# Design

## Problem

The spike of #113 left `journal.py links uncovered` with no caller. Zero calls is no test.
The December gate review keeps the command only if it named at least one real gap in a real
flow that the design had missed. So the `design` skill must run it, and each run must leave
a trace that a grep can count.

## Measurement before the change (0 USD, read-only)

Each PRD whose stream reached `design-committed` since 2026-11-30, one PRD per call,
`python3 shipgate/scripts/journal.py links uncovered <prd>` on the tree at 5d12041. Eight of
the fifteen streams in that window had no PRD (scoped fixes). Each call exited 0.

| PRD | ids | uncovered | class | judgment from the worklog |
| --- | --- | --- | --- | --- |
| `test-sandbox.md` | 11 | 0 | | |
| `commit-go-scope.md` | 21 | 0 | | |
| `artifact-graph.md` | 33 | 0 | | |
| `shape-review.md` | 25 | 0 | | |
| `workflow-script-copy.md` | 12 | 2 | SC-002 `named-no-task`, SC-003 `named-no-task` | both INTENDED: the Traceability says "SC-002 → after the release" (a 0 USD transcript measure of the first real flows) and "SC-003 → the review phase" |
| `shape-leftovers.md` | 21 | 1 | FR-011 `named-no-task` | INTENDED: "FR-011 → the docs commit (no task; Deviations & notes)", by the lead's brief |
| `review-dispatch.md` | 15 | 0 | | |

Totals: 7 PRDs, 138 ids, 3 listed. Real gaps 0, covered in words 0, intended 3. The wait
rule of the lead's brief did not hold: 0 of 7 PRDs shows a real gap, but 0 of 3 listed ids is
covered in words, and no call failed.

Two facts limit the table. The worklogs are read as they are now, after the build, not as
they were at `design-committed`. And each of the 3 listed ids already had its reason line, so
the class `named-no-task` is how the command shows an answered id. The check therefore lists
an intended id on every run; the reason line answers it.

## Decisions (executive)

1. **One coverage rule.** `design` Step 4 already says that every FR and SC id maps to at
   least one task. Real worklogs also write a reason in place of a task ("SC-002 → after the
   release"). The issue asks for "a task, or one line with the reason". So the existing
   sentence gains the reason form, and the check points at it ("by the rule above") instead
   of stating a second rule. `implement` ("Confirm that every FR-### / SC-### has been
   satisfied") and `review` (the acceptance criteria) state no coverage rule for the plan,
   so they do not change.
2. **Where.** In Step 4, after the coverage rule and before **Rank the plan's files by
   risk**: the worklog exists then. A run before the worklog is written gives `no-worklog`
   for every id.
3. **The countable line.** One line under the worklog's **Traceability** heading, with the
   anchor `Uncovered ids:`:
   `Uncovered ids: <n> listed, <n> new task, <n> linked to a planned task, <n> with a reason.`
   The last three add up to the first (review round 1).
   The three outcomes are the three judgments of the gate review: a new task is a gap the
   design missed, a link to a planned task is an id covered in words, a reason is an
   intended id. The skip form is `Uncovered ids: not checked (<why>).` The line is not a
   bullet, so the extractor's Traceability rule (R6) reads no id from it. At the gate
   review, `grep -h "^Uncovered ids:" <worklog home>/*.worklog.md` counts the runs.
4. **The no-op path.** No `python3`, no PRD or a non-zero exit (1: the settings file cannot
   be read) writes the skip form (widened from exit 1 in review round 1). The check never blocks `design-committed`.
5. **Scope.** No change to `links.py` or any script, no hook file. Release 0.53.0.

## Risk ranking

`signals.py hotspots` (source `graph`): `shipgate/README.md`, `shipgate/tests/test_prose.py`,
`skills/design/SKILL.md` and `design/references/worklog-template.md` are `top` churn;
`test_prose.py` is `high` fix. The existing prose and size tests pin their current text;
T001 adds the pins for the new text before the edit.

## Reference implementation

`design` Step 2 already cites a script in the same form
(`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/signals.py" hotspots ...`), and
`clarify` cites `journal.py assumptions`.

## What changed

- `design` runs `journal.py links uncovered <prd> --json` on the stream's own PRD once the worklog is written, before `design-committed`.
- Each FR or SC id the check lists gets a task, or a Traceability line with the reason; the coverage rule above it now names that reason form.
- The worklog gets one countable line under Traceability, `Uncovered ids: ...`, or `Uncovered ids: not checked (<why>).` when the check cannot run; it never blocks `design-committed`.
- The README's `links` row and ADR 0046 say that `design` calls `uncovered` since 0.53.0, and record the rule of the December gate review.

# Build Plan

- [x] T001 — prose pins, red before the edit — file(s): `shipgate/tests/test_prose.py` —
  done when: the new class fails on the tree at 5d12041
- [x] T002 — the check in `design` Step 4 and the line in the worklog template — file(s):
  `shipgate/skills/design/SKILL.md`, `shipgate/skills/design/references/worklog-template.md`
  — done when: T001's pins pass and `design` stays within 18,000 characters
- [x] T003 — README `links` row, ADR 0046 amendment, CHANGELOG, versions 0.53.0 — file(s):
  `shipgate/README.md`, `shipgate/docs/adr/0046-the-artifact-graph-is-built-per-call-and-never-stored.md`,
  `shipgate/CHANGELOG.md`, `shipgate/.claude-plugin/plugin.json`,
  `.claude-plugin/marketplace.json` — done when: T001's pins pass and the suites pass
- [x] T004 — smoke test: run the check on the PRD of #113, read the new text as a fresh
  reader would — file(s): none — done when: the result is in Deviations & notes

## Traceability

- #133 "the design step runs `links uncovered` on the stream's own PRD" → T001, T002
- #133 "a countable trace, pinned" → T001, T002
- #133 "the no-op path" → T001, T002
- #133 "README, ADR, CHANGELOG, versions" → T003
- #133 "judged on the next real flows" → no task: the December gate review counts the lines

Uncovered ids: not checked (no PRD).

## Deviations & notes (filled during implementation)

- 2026-12-07 — T001: the 5 new pins of `TestDesignRunsLinksUncovered` failed on the tree at
  5d12041 (5 of 5), before the edit.
- 2026-12-07 — T002: `design/SKILL.md` grew from 16,926 to 17,874 characters and from 259
  to 275 lines. The limit is 18,000 characters and 500 lines (ADR 0041); no words were cut.
- 2026-12-07 — T004, the smoke test: `links uncovered shipgate/docs/prd/artifact-graph.md`
  exited 0 with 0 of 33 ids. A fresh read of the new text found one gap: an id that already
  has its reason line is still named on every run, as all 3 ids of the measurement were.
  One sentence and its pin were added: "An id that has its reason line stays named: count
  it as with a reason." The pin fails on the text without that sentence.
- 2026-12-07 — T004: a PRD path that does not exist prints
  `links uncovered: no PRD document at <path>` on standard error and exits 0 with
  "0 of 0 ids". The skill's "no PRD" case is the reader's own check before the run, so the
  text does not change; the command's output is out of scope (#133).
- 2026-12-07 — `scripts/_journal/links.py` line 5 still says "Nothing in the plugin calls
  it." The scope of #133 excludes any change to `links.py`; listed as a follow-up.
- 2026-12-07 — review round 1 changed the text of T002; the notes above quote the text
  before the round. The count line says "listed", not "named", and the reason sentence is
  "An id with a reason line stays listed: count it as with a reason."

## Review round 1

Workflow run with three lenses (correctness, conventions+design, shape), `verify: high-only`:
16 found, 14 after dedupe, 9 candidates, 0 refuters (no HIGH), 9 survivors, 0 killed, 5
below the floor.

- F1 MEDIUM `shipgate/skills/design/SKILL.md:189` — the cited command had no `--json`, and
  its text output lists no id of the classes `named-no-task`, `no-worklog` and
  `no-traceability` (checked in `links_render_uncovered`). Fixed: the command takes
  `--json` and the text reads the `ids` list. F3 (`:188`, the same gap) merges here.
- F2 MEDIUM `shipgate/skills/design/SKILL.md:196` — the count line stored a total with no
  rule that the parts add up to it, and "named" echoed the class `named-no-task`. Fixed:
  "listed", and "The last three add up to the first." F6 merges here.
- F4 MEDIUM `shipgate/skills/design/SKILL.md:192` — the class `no-worklog` got the same
  action as the others, which leads to duplicate tasks. Fixed: "For class `no-worklog`, set
  the worklog's `prd:` to the PRD and run it again."
- F5 MEDIUM `shipgate/skills/design/SKILL.md:197` — the skip form covered exit 1 only. Fixed:
  any non-zero exit. F9 merges here. The closed set of reasons is rejected below.
- The size limit: the fixes took `design/SKILL.md` to 18,075 characters. Cuts: the second
  copy of "`ranking` is the hotspots JSON's `ranking`, copied as it is." in **Record the
  commit** (Step 4 keeps "Copy `ranking` unchanged into `design-committed`"), and shorter
  wording of two new sentences. Now 17,979 characters, 278 lines.
- ADR 0046's amendment now says it is the new decision that the ADR's last consequence asks
  for (below the floor, taken).

### Rejected findings

- `shipgate/skills/design/SKILL.md:194` (MEDIUM 60): split "with a reason" into a reason
  added after the run and one already there. Killed: the gate review counts "new task" as
  the real gaps; a reason added after the run still marks an intended id.
- `shipgate/skills/design/SKILL.md:183` (LOW 65): fix the reason form in the coverage rule.
  Killed: real worklogs write free reasons ("SC-002 → after the release"), and the command
  classes every such line the same; the template shows one form.
- `shipgate/skills/design/SKILL.md:197` (MEDIUM 70, the closed-set part of F5): a closed set
  of skip reasons. Killed: the gate review counts runs and ids, not skip reasons.
- `shipgate/skills/review/SKILL.md:306` (LOW 40, below the floor): an SC with "no task:
  measured by the eval" against review Step 4. Killed: Step 4 asks for evidence per
  criterion, and an eval result is evidence; nothing in Step 4 changes.
- `shipgate/docs/prd/design-links-uncovered.worklog.md:8` (LOW 40, below the floor): status
  `designing`. Taken: the status is `reviewed`.
- `shipgate/skills/design/SKILL.md:185` (LOW 30, below the floor): the ranking paragraph
  after the check still edits the plan. Killed: the ranking adds tests for risky files; it
  removes no task, so the count line stays true.

