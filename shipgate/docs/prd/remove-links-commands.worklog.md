---
type: worklog
title: "Worklog: remove the experimental links commands (shipgate 0.62.0)"
created: 2026-12-24
updated: 2026-12-24
tags:
  - worklog
  - shipgate
status: built
issue: "#113, #133; tracked in #37"
related:
  - "./artifact-graph.md"
  - "./artifact-graph.worklog.md"
  - "./design-links-uncovered.worklog.md"
  - "../adr/0046-the-artifact-graph-is-built-per-call-and-never-stored.md"
---

# Worklog: remove the experimental links commands

> `journal.py links uncovered` and `links export` leave the plugin, and `design` no longer
> writes an `Uncovered ids:` line. No PRD: the gate review of #37 decided the removal on
> 2026-12-24, by the rule that #133 set. The lead ruled the six forks (journal, this stream).

## Design

**Why.** The rule: `uncovered` stays if it named a real gap that a design had missed, and
`export` stays if the user used an export. 29 `Uncovered ids:` lines in real worklogs (21 in two
production projects, 8 in this repository) list 53 ids. 0 became a new task, 20 were linked to
a task that was already planned, and 33 got a reason. No export was used.

**What goes.**
- `scripts/_journal/links.py`, its wiring in `cli.py` and `__init__.py`, and
  `tests/test_journal_links.py`. `journal.py links` then fails as any unknown command does:
  argparse's "invalid choice", exit 2.
- The `links uncovered` step of `skills/design/SKILL.md`, and the `Uncovered ids:` line there
  and in `worklog-template.md`.
- `evals/links_stage0.py`, `evals/links-stage0.json`, `tests/test_links_stage0.py` and the
  "Artifact graph, stage 0" section of `evals/README.md`. The script ran the command live, and
  it measured nothing else. Its result, 1 of 6 facts, stays in `artifact-graph.worklog.md`,
  ADR 0046 and the PRD.
- The README's `links` row and the glossary's **artifact graph** row. No other living text
  uses the term.

**What stays.**
- The coverage rule of `design` Step 4, with its sentence on an id that no task can build, and
  the template's `SC-002 → no task` line. 0.53.0 added both, but neither needs the command,
  and without them an id that only an eval measures has no form.
- `store.py`. Only `links` used the `types` filter and the highest `seq` that
  `read_events_read_only` returns. The read of the highest `seq` also refuses a crafted
  journal with a text `seq`, which a test of the retro pins.
- `TestCommandSurface`, which checks the help of every command. It moves to `test_journal.py`.
- The import-cost rule of the root `CLAUDE.md`. Its named pin moves from `links.py` to
  `shapes.py`, which loads `difflib` on first use.
- History: old worklogs with their `Uncovered ids:` lines, `retro.md`, ADR 0049, the research
  notes and the old changelog entries. None tells a reader to run the command today.

**Risk.** `signals.py hotspots` (graph) labels `cli.py` and `__init__.py` as top on churn and
`links.py` as high; none has a high fix label. `test_journal_layout.py` and
`TestCommandSurface` pin the two files that stay.

## What changed

- `journal.py links uncovered` and `links export` are gone. Both were experimental.
- `design` no longer runs the check and no longer writes an `Uncovered ids:` line. Its rule that every requirement maps to a task, or gets a reason, stays.

## Build plan

- [x] T1 — The pins first. `TestCommandSurface` moves to `test_journal.py`.
  `TestShapesImportCost` in `test_journal_shapes.py`, shown red on a copy with `difflib` at the
  top. `TestDesignRunsLinksUncovered` becomes a test that the step and the line are gone and
  the coverage rule stays, red before T3.
  file(s): `shipgate/tests/test_journal.py`, `shipgate/tests/test_journal_shapes.py`,
  `shipgate/tests/test_prose.py`
  — done when: the new prose pin fails on the old text, and the two others pass.
- [x] T2 — Delete the module, its wiring, its tests and stage 0.
  file(s): `shipgate/scripts/_journal/links.py`, `shipgate/scripts/_journal/cli.py`,
  `shipgate/scripts/_journal/__init__.py`, `shipgate/tests/test_journal_links.py`,
  `shipgate/evals/links_stage0.py`, `shipgate/evals/links-stage0.json`,
  `shipgate/tests/test_links_stage0.py`, `shipgate/evals/README.md`
  — done when: `journal.py links` exits 2, and the layout, journal and shapes modules pass.
- [x] T3 — The design skill and its template.
  file(s): `shipgate/skills/design/SKILL.md`,
  `shipgate/skills/design/references/worklog-template.md`
  — done when: `test_prose.py` passes.
- [x] T4 — The docs: README, glossary, ADR 0046, the PRD, the root `CLAUDE.md`.
  file(s): `shipgate/README.md`, `shipgate/docs/glossary.md`,
  `shipgate/docs/adr/0046-the-artifact-graph-is-built-per-call-and-never-stored.md`,
  `shipgate/docs/prd/artifact-graph.md`, `CLAUDE.md`
  — done when: a grep finds no living text that names the command, and `test_prose.py` passes.
- [x] T5 — The release: 0.62.0.
  file(s): `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`,
  `shipgate/CHANGELOG.md`
  — done when: both versions agree and `claude plugin validate` passes.
- [x] T6 — The final runs: the three parts of the suite, the touched modules on
  `/usr/bin/python3`, astrolabe's suite, the HUD's validate and test, and the start-time A/B.
  file(s): none
  — done when: every run passes on the final tree.

- [x] T7 — Review round 1: the four fixes, then every run again on the final tree.
  file(s): `shipgate/tests/test_prose.py`,
  `shipgate/docs/adr/0046-the-artifact-graph-is-built-per-call-and-never-stored.md`,
  `shipgate/docs/prd/artifact-graph.md`
  — done when: every run passes.

## Deviations & notes

- 2026-12-24 — The review ran on the `agents` path (`workflow-fallback`): a session that a
  lead's brief started cannot get the user's opt-in for the `Workflow` tool.
- 2026-12-24 — Start time of `journal.py config db`: about 1 ms faster. Two plugin copies,
  alternated, 5 warm-up pairs dropped, 100 pairs a run, paired medians on a quiet machine: -1.3
  and -1.6 ms on Python 3.15, -1.0 and -1.1 ms on `/usr/bin/python3`, on a start of about
  65 ms. Earlier runs under heavy load gave -7.2 to +2.4 ms and are not used.
- 2026-12-24 — The `[a-i]` part ran past 600 s on a loaded machine, so the final run took it as
  two slices, `test_[a-g]*.py` and `test_[h-i]*.py`: 762 and 352 tests, 1114 together.

## Review round 1

Three reviewers on the working tree: one with all lenses, one on shape, one security pass
(17 of 17 files, no finding). No BLOCKER and no HIGH. One MEDIUM and 11 LOW after merging one
duplicate.

- F1 LOW `docs/adr/0046-the-artifact-graph-is-built-per-call-and-never-stored.md:116` — the ADR names a test of shadowed names that left with the module; fixed in the amendment.
- F2 LOW `docs/adr/0046-the-artifact-graph-is-built-per-call-and-never-stored.md:166` — one of the 29 counted lines says `not checked`; fixed in the amendment.
- F3 LOW `tests/test_prose.py:1981` — a test name says "no text" and reads two files; fixed, renamed.
- F4 LOW `docs/prd/artifact-graph.md:12` — the PRD's `related:` does not name this worklog; fixed.

The orchestrator checked the four fixes alone: they rename one test and add two sentences and
one link.

### Rejected findings

- `_journal/cli.py:1229` (MEDIUM 88, deferred): the list of commands that need no journal sits beside `COMMANDS`, and three handlers declare a `Resolution` but get `None`. It predates the change, which only removes one name from both places.
- `tests/test_journal_shapes.py:19` (LOW 75, deferred): the import-cost helper lives in the tests of `lead.py`, not in `test_journal_layout.py`. Two reviewers named it. The lead ruled the pin through that helper; a move is a cleanup.
- `tests/test_journal_retro.py:1391` (LOW 80, deferred): the retro's import-cost test keeps its own allow list. It predates the change.
- `_journal/__init__.py:6` (LOW 80, rejected): the layer list is written twice. `test_journal_layout.py` pins that both are equal.
- `_journal/project.py:35` (LOW 85, deferred): `Resolution.source` is a closed set typed as `str`. It predates the change.
- `_journal/sessions.py:81` (LOW 90, deferred): `_is_seq` has no caller. It had none before the change.
- `CLAUDE.md:84` (LOW 60, rejected): the bullet names one pin, not the helper. The lead ruled the wording: the new test and `shapes.py`.
- `CLAUDE.md:35` (LOW 55, deferred): the j-part's 515 s was measured with the deleted module. Today's runs shared a loaded machine, so they give no better figure.
