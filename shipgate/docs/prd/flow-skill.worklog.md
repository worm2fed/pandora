---
type: worklog
title: "Worklog: The orchestrator skill is named flow, and the explorer fan is a reference"
created: 2026-12-08
updated: 2026-12-08
tags:
  - worklog
  - shipgate
status: built
issue: "#137; tracked in #37"
related:
  - "../adr/0052-the-orchestrator-skill-is-named-flow.md"
  - "../adr/0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md"
  - "../adr/0042-skill-text-is-cut-on-a-measured-ablation-and-harmful-text-goes-first.md"
  - "./skill-diet.md"
---

# Worklog: The orchestrator skill is named flow, and the explorer fan is a reference

> The user decided from the #137 analysis on 2026-12-08, shipgate 0.57.0. No PRD: the
> analysis and the user's decision hold the requirements. The flow skipped clarify and
> explore. The design is this worklog and ADR 0052.

## What the user decided

1. Rename the orchestrator skill from `feature` to `flow`: the `name:` field, the directory
   and every live reference. History keeps the old name. One new ADR records the rename.
2. Move the explorer fan block (the analysis's sections S24 to S28 and the "Scale it"
   sentence of S29) to a new `references/explore-fan.md`, with one pointer sentence in its
   place. The move keeps every word.
3. Not here: where a lead's rules live, an `explore` skill, any reword of the skill's rules,
   a change to the description's trigger phrases.

## Part A: the rename

Two commit groups, the rename first. The rename is mechanical: a `git mv` of the directory,
then each live reference by hand. Each `"feature"` hit is checked by hand, because three
other uses of the word are not the skill: the journal's slug key (`_journal/fold.py`), the
status brief's `features` entry (shipgate-hud) and the word "feature" as a kind of work.

Live references (the count before and after is in **Deviations & notes**):

- the skill: `name:`, the title, its three `${CLAUDE_PLUGIN_ROOT}/skills/feature/references/`
  paths, the `Read by` line of its three references, and the script path in
  `explore-workflow.md`;
- other skills: `clarify`, `design` (2), `knowledge-base` (2), `model-tiers`, `setup`,
  `review/references/publish.md`;
- `commands/shipgate.md` (3);
- `config-template.md:106` and `:240`;
- `scripts/lean_config.py`: the catalogue gains the new template sentences, and the old ones
  stay, so a config from an older template is still recognised (ADR 0052 §3);
- tests: `test_prose.py`, `test_eval_fixtures.py`, `test_workflow_scripts.py`. The fixtures
  `template-filled.md` and `template-filled-0.24.md` and the old configs in
  `test_lean_config.py` keep `feature`: they stand for older templates, not the current one;
- evals: `86-feature-resume/probe.json` (`"skill"`), `evals/README.md`, the grader
  `55-design-exec-one-way-door/graders/escalates-api-change.md`;
- `README.md`, `docs/glossary.md`, `NOTICE`.

ADR 0041 §2 and the skill-diet PRD's SC-003 name each exempt skill with its budget, and a
test reads them. Each gains one dated line with `flow` and its new budget; the old lines stay.

What breaks: a call to `shipgate:feature` fails. Claude Code documents no alias for a plugin
skill. The CHANGELOG entry and the README say so in one sentence each. No stub skill.

## Part B: the move

The block runs from "For a feature, do it the feature-dev way:" to "A cross-cutting feature
warrants the full 2-3." (main's `SKILL.md` lines 178 to 221). It moves whole to
`skills/flow/references/explore-fan.md`. The Workflow pointer of S29 stays in `SKILL.md`.

The pointer is the only new text:

> For a feature's explorer fan, read
> `${CLAUDE_PLUGIN_ROOT}/skills/flow/references/explore-fan.md` before you dispatch.

The new file has no title and no `Read by` line, unlike the other references: either would be
new text, and the rule allows only the pointer.

The proof: the words of the new `SKILL.md`, plus the words of `explore-fan.md`, minus the
words of the pointer, equal the words of main's `SKILL.md` (`wc -w`). The rename swaps one
word for one word, so it does not change the count.

## How it is judged

- The prose tests: the rename's paths and names, `SIZE_BUDGETS` at the new lower size, the
  standing-rules anchors inside `ANCHOR_WINDOW`, and the moved file in `MOVED_SECTIONS`.
- All 23 trigger probes on both session models, on the frozen tree after the build's own
  ready state, against their baseline rows. Ceiling 36.00 USD (the user's approval of
  2026-12-08). A probe that falls is reported to the lead and not tuned here.

## Build Plan

- [x] T001 — Rename tests first, red before: `test_prose.py` paths and names, `TRIGGER_OWNERS`,
  `test_eval_fixtures.py`, `test_workflow_scripts.py`, a pin that the skill is `flow` and
  that no live file names `skills/feature/`.
- [x] T002 — The rename: `git mv` of the directory, `name:`, every live reference, the config
  template and the `lean_config.py` catalogue, the eval probe, README, the evals README,
  the grader, glossary, NOTICE.
- [x] T003 — ADR 0052, the dated lines in ADR 0041 and SC-003, version 0.57.0 in both
  manifests, the CHANGELOG entry.
- [x] T004 — The move, test first: `MOVED_SECTIONS` gets `explore-fan.md`, red before; the
  block moves to `references/explore-fan.md`; one pointer; `SIZE_BUDGETS` at the new size;
  the word-count proof in this worklog.
- [x] T005 — Take in main at 0108f45 (0.55.1, #110): its edits on the renamed paths, its new
  prose pins renamed, the word-count proof and the sizes against the new main.
- [x] T006 — Review round 1 fixes: F1 to F11 (prose pins, the eval-fixture check, the
  cross-references in `explore-workflow.md`, ADR 0052 and worklog wording).

## Deviations & notes (filled during implementation)

- 2026-12-08 — Main moved to 2c59025 (0.55.0, the retro) during the rename. Main's three new
  ADRs took 0048 to 0050, and 0051 belongs to another stream, so this ADR is 0052. Main's
  0.55.0 text named `feature` in two new places: the README's `retro` line and its prose pin
  in `test_prose.py`. Both now say `flow`. The 0.55.0 CHANGELOG entry keeps the old name.
- 2026-12-08 — References to the old name, counted by one regex over the tracked files
  (`skills/feature`, `` `feature` ``, `**feature**`, `"skill": "feature"`,
  `shipgate:feature`, `name: feature`, the title, "the feature skill"). At origin/main
  2c59025: the skill 9 in 4 files, other skills 8 in 6, commands 3 in 1, scripts 3 in 1,
  tests 35 in 3, test fixtures 5 in 2, evals 3 in 3, README, glossary, template and NOTICE
  13 in 4, shipgate-hud 1 in 1, history 211 in 50. After the rename: 0 hits that mean the
  skill in a live file. The hits left on purpose:
  - `scripts/lean_config.py` (3): the catalogue of old template sentences. `setup`'s update
    mode must still recognise a config written from an older template. The two new
    sentences joined the catalogue beside them.
  - `tests/fixtures/configs/template-filled.md` (3) and `template-filled-0.24.md` (2):
    snapshots of the 0.25 and 0.24 templates.
  - `tests/test_lean_config.py` (2): old `Executive contract` bullets as inputs.
  - `tests/test_prose.py` (8): the new pin's regex, its comments, and the pins of the two
    sentences that name `shipgate:feature`.
  - `README.md` (1): the one sentence on what breaks.
  - `shipgate-hud/hooks/register.tsx:506` (1): the status brief's `feature` entry, not the
    skill. The journal's slug key in `_journal/fold.py` is not matched by the regex.
  - History: 231 in 52 files, with this change's ADR, worklog and CHANGELOG entry.
- 2026-12-08 — The eval directory `evals/86-feature-resume` keeps its name: the baseline rows
  key on it. Its `probe.json` names `flow`.
- 2026-12-08 — ADR 0041 §2 and the skill-diet PRD's SC-003 gained one dated line each: the
  size test reads each exempt skill's budget from them.
- 2026-12-08 — The move. The block runs from "For a feature, do it the feature-dev way:" to
  "warrants the full 2-3." It holds 394 words and 2,633 characters, not the analysis's 420
  and 2,865: the analysis's figure is S24 to S29 whole (674 + 196 + 460 + 795 + 393 + 347),
  and S29's Workflow pointer stays in `SKILL.md`. The word-count proof against main's
  `SKILL.md` at 0108f45, after #110 (`wc -w`): `SKILL.md` 3,122 + `explore-fan.md` 394 − the
  pointer 10 = 3,506 = main's 3,506. A stronger
  check also holds: the new `SKILL.md` with the pointer replaced by the block equals main's
  `SKILL.md` with the rename's swaps, character for character. The pointer is the only new
  text: "For a feature's explorer fan, read
  `${CLAUDE_PLUGIN_ROOT}/skills/flow/references/explore-fan.md` before you dispatch." (10
  words, 118 characters).
- 2026-12-08 — `explore-fan.md` has no title and no `Read by` line, unlike the other
  references: both would be new text. Cross-references left as they were:
  `explore-workflow.md` says "run the explorer fan of `SKILL.md`"; `SKILL.md` still reaches
  the fan through the pointer, and a reference names no other reference file (a prose test).
  The bullet "the parallel explorer fan** (below)" still holds: the pointer is below it.
- 2026-12-08 — Sizes, against main at 0108f45. `flow/SKILL.md`: 317 lines and 19,712 characters,
  from 359 and 22,242. `SIZE_BUDGETS` holds it at (317, 19712); it stays above the 18,000-character limit, so it
  keeps a budget. The always-on disciplines end at character 10,940, and every
  `FLOW_STANDING_RULES` anchor sits between characters 2,813 and 9,846, inside the
  16,000-character `ANCHOR_WINDOW`. The whole body fits the compaction window by the ADR 0041
  estimate: 19,712 characters is about 4,928 tokens of 5,000 (characters divided by 4), a
  margin of 288 characters. A real token count can differ from the estimate.

- 2026-12-10 — Main moved to 0108f45 (0.55.1, #110), which edited the old skill directory, its
  `close-out.md` and `epic-mode.md`, `commands/shipgate.md`, `design`, `route-and-map`,
  `setup` with `update-mode.md`, `structured-debug`, `workspace` and `test_prose.py`. Its
  diff came in on the renamed paths. Each of the twelve skill and command files #110 changed
  matches main's text exactly, after the rename's swaps (and, for `SKILL.md`, with the pointer
  replaced by the fan block). The sentences #110 cut stay cut: "Think of yourself as the tech
  lead ...", "The journal exists precisely so that nobody has to." and design's "When the code
  graph is absent, compare as before ...". #110's new prose pins named `skills/feature/` (3)
  and "`feature`'s executive contract" (2); they now name `flow`. The reference count after
  the merge: 0 hits that mean the skill in a live file.
- 2026-12-11 — Main moved to 78bbfc8 (shipgate 0.56.0, shipgate-hud 0.13.0, #85) after the
  review's fixes. It changed no skill, command, template or test that names the orchestrator,
  so the word-count proof and the sizes stand. Its README and CHANGELOG entries name no old
  skill name. The reference count after the merge: 0 hits that mean the skill in a live file.

- 2026-12-11 — The trigger probes, all 23 on both session models, on the frozen tree after
  review round 1 (main at 78bbfc8), 3 runs each with `--max-turns 4`: 23 of 23 pass on Opus
  (9.95 USD) and 23 of 23 on Fable (20.92 USD). Every probe holds its baseline row; 83 to 86
  have no row, and each passes 3 of 3. Probe 86 fires `flow` on a resume on both models. The
  probes ran in two pauses: two batches were void on the eval account's usage limits (cost
  0.28 USD), and one Opus pass of probe 06 ran again because #110 changed `workspace`'s
  description after it (0.42 USD). In all, 31.56 of the approved 36.00 USD.

## What changed

- The orchestrator skill is `flow`: its `name:`, its directory `skills/flow/` and every live reference. A call to `shipgate:feature` fails; the README and the CHANGELOG say so.
- `setup`'s catalogue of template sentences keeps the old sentences and gains the two new ones.
- ADR 0052 records the rename; ADR 0041 §2 and SC-003 carry `flow`'s budget.
- The explorer fan block moved word for word to `skills/flow/references/explore-fan.md`, with one pointer; `flow` is 317 lines and 19,712 characters.

## Review round 1

Workflow review over the diff against main at 0108f45, 3 lenses (correctness, conventions and
design, shape), `verify: high-only`, plus one briefed security reviewer, which read 31 of 31
files and found nothing. Counts: 21 found, 19 after dedupe, 13 candidates, 0 refuters (no
BLOCKER or HIGH), 13 survivors, 0 killed, 6 below the floor. Fixed in this round:

- F1 MEDIUM `skills/flow/references/explore-workflow.md:37` — It sent the reader to `SKILL.md` for Step 2 of the explorer fan and the fetch-first rule, which moved; both cross-references now name `explore-fan.md`, and a prose pin holds them.
- F2 MEDIUM `docs/adr/0052-the-orchestrator-skill-is-named-flow.md:41` — §1, the worklog's Part A and T001 and T002 said the fixtures and `test_lean_config.py` were renamed; they now say these keep `feature` on purpose.
- F3 MEDIUM `tests/test_prose.py:1618` — The old-name exemptions had two homes; `OLD_NAME_KEPT` now maps each file to the hits it keeps, `None` for all.
- F4 MEDIUM `evals/probe.py:83` — A probe could name a skill that does not exist; `test_eval_fixtures.py` now checks that each probe's skill has a `SKILL.md` (a test, not a change to `probe.py`).
- F5 LOW `tests/test_prose.py:1636` — The README exception let any number of `shipgate:feature` hits pass; the README now keeps exactly one.
- F6 LOW `tests/test_prose.py:1647` — The probe pin repeated the `PROBES` table of `test_eval_fixtures.py`; it is gone.
- F7 LOW `tests/test_prose.py:1613` — `OLD_NAME` missed `name: feature`, the title and "the feature skill"; it matches them now.
- F8 LOW `tests/test_prose.py:1614` — `LIVE_SURFACES` left out the eval scripts, fixtures, the two-turn driver and the script graders; they are scanned now. Tests stay unscanned on purpose (the comment says why); that part of the below-floor finding at line 1614 is rejected.
- F9 LOW `tests/test_prose.py:1500` — A comment line ran to 173 characters; it is rewrapped.
- F10 LOW `docs/adr/0052-the-orchestrator-skill-is-named-flow.md:28` — The context gave the analysis's 2,865 characters as the block's size and "the last 2,541 characters" as past the window; it now gives both figures and says the sections from character 19,801 on.
- F11 LOW `docs/adr/0052-the-orchestrator-skill-is-named-flow.md:48` — §2 said "one dated line each" for a three-line amendment; it says "one dated amendment each". (The finding at line 39 is F2's.)

### Rejected findings

- `scripts/lean_config.py:388` (LOW 65): One pattern for the two catalogue pairs; the module catalogues each template generation's sentence literally, as the `coordinator` and `orchestrator` pair of lines 385 and 386 already does.
- `skills/flow/SKILL.md:170` (LOW 40): The bug path's single explorer loses the brief rules that moved; the user decided the block's bounds, and the follow-up list carries it.
- `skills/flow/SKILL.md:175` (LOW 30): "(below)" now points at the pointer; the pointer sits right below it, and no reword is in scope.
- `tests/test_prose.py:1621` (LOW 85): Deferred: one constant for the skill's path in the tests; the paths predate this change, and a refactor of `test_prose.py` is out of scope.
- `tests/test_prose.py:1859` (LOW 75): Deferred: `WORKFLOW_COPIES` names the skill twice; the shape predates this change.
