---
type: worklog
title: "Worklog: small fixes, batch 2 (#124, #122)"
created: 2026-12-06
updated: 2026-12-07
tags:
  - worklog
  - shipgate
status: reviewing
issue: "#124, #122 (shipgate)"
prd: none — the issues state each expected behaviour
related: []
---

# Worklog: small fixes, batch 2 (#124, #122)

> Four small fixes: deterministic code and docs, no skill text, no hook file. No PRD: the
> issues state each expected behaviour. Ships as shipgate 0.52.0: the user's answer after
> review round 2 added items 5 and 6, and item 5 renames a `digest --json` key.

# Design

## Item 1: `handoff` and `position` print the verdict's own round

- Cause: `shipgate/scripts/_journal/position.py:278` passes `len(verdicts)` to
  `_position_verdict` (`position.py:338`), so `verdict.round` counts the stream's
  `review-verdict` events (ADR 0014, item 5). `position.py:418` and `handoff.py:157` print
  that count as "round". `digest` prints the verdict's own `data.round` since 0.48.1
  (`digest.py:292`). So one verdict can show "round 1" in `digest` and "round 2" in
  `handoff`.
- The HUD reads `verdict.round`: `shipgate-hud/hooks/journal.ts:709` decodes it as a
  required integer of 1 or more, and `views.tsx:1116` prints it. A null or a 0 there fails
  the decode of the whole position.
- Design (the lead's ruling, option A, gate-decision seq 5925): `position --json` adds
  `verdict.review_round`, the verdict's own `data.round` (an integer of 0 or more, not a
  boolean) or null. `verdict.round` keeps the count, so no HUD key changes. `position` and
  `handoff` print `round <review_round>`, and no round when it is null, as `digest` does.
  ADR 0014 gets an amendment line. `test_hud_contract.py` pins the new key beside an
  unchanged `round`.
- `digest` drops its own lookup (`_verdict_round`, `digest.py:292`) and reads
  `review_round` from the position, so one predicate serves the three commands.
- The HUD golden file `shipgate-hud/tests/fixtures.journal.ts` is regenerated: its diff
  holds only three `review_round` lines (the lead's ruling, gate-decision seq 5931). The
  HUD's `decodeVerdict` (`journal.ts:715`) reads each key by name, so it ignores the new
  key. No hook file changes.
- Not taken: B, `round` becomes the verdict's own round (the HUD's `decodeRound` refuses
  null and 0, so an older HUD fails the whole position); C, the own round with the count as
  a fallback (one key, two meanings).

## Item 2: the run-evals row score leaves out the with-only graders

- Cause: `shipgate/evals/compare.py:103` `both_arm_score` skips every with-only grader
  (`is_with_only`, `compare.py:96`) and `compare.py:204` scores a `none` run with it. The
  harness score of the same run counts those graders. So a `none` row can read below the
  harness score: case 79 on Opus, 0.96 in the harness and 0.94 in its row at 0.51.0.
- Design: one sentence in the `compare.py` bullet of "Reading results" in
  `.claude/skills/run-evals/SKILL.md`: read a success criterion against the row.

## Item 3: two rules in the root `CLAUDE.md`

- Rule A, the journal package's top-level imports. `shipgate/scripts/_journal/links.py:24`
  says every `journal.py` call, the hooks' calls included, imports every module; its
  `TestLinksImportCost` (`shipgate/tests/test_journal_links.py:1627`) pins the allow-list.
- Rule B, the read-only open of a WAL database. Checked with a probe on 2026-12-06: with no
  `-wal` and `-shm` file, `mode=ro` fails on `/usr/bin/python3` (SQLite 3.54.0, "unable to
  open database file") and leaves both files behind on a Homebrew Python (SQLite 3.54.1);
  `mode=ro&immutable=1` reads on both and leaves nothing. `_codegraph.py:724` `_open_ro` and
  `links.py:540` `_links_open_ro` fall back to `immutable=1`.
- Design: two bullets in "Working here", a few lines each.

## Item 4 (#122): untracked `__pycache__` files in `type_surface`

- Cause: `shipgate/scripts/signals.py:1771` lists the untracked files with
  `git ls-files --others --exclude-standard`. With no `.gitignore` and no global ignore
  file, a test run leaves `__pycache__/*.pyc` untracked, and `surface_family`
  (`signals.py:1743`) gives `.pyc` the family `unknown`. One `unknown` file with no surface
  file turns `type_surface.value` null.
- Design: `type_surface` leaves out an untracked path under a `__pycache__/` directory at
  any depth or with a `.pyc` name. A changed tracked path stays: someone committed it.
- Considered: a wider built-in list (`node_modules/`, `.venv/`, `.DS_Store`): no report
  names them, and the smallest rule fixes the seen case. A global ignore list: git's own
  `core.excludesFile` is already honoured by `--exclude-standard`; the eval fixture had
  none. `git status --ignored`: reads the same ignore files, so it does not help a tree
  with none.

## Item 5: `digest --json` names the verdict's own round `review_round` (F3)

- Cause: `shipgate/scripts/_journal/digest.py:64` `DigestVerdict.round` holds the verdict's
  own round, while `position --json`'s `verdict.round` is the count. One key name, two
  meanings (review round 1, F3).
- Decision: the user's answer after round 2 (gate-decision seq 6017): rename it in this
  change. Readers of `digest --json`'s verdict keys in the repo: `digest.py`'s own
  `render_digest` and `shipgate/tests/test_journal_digest.py` (4 assertions). No skill, hook,
  agent, eval, script or shipgate-hud file reads `digest --json`; `record.md:30` and the
  README describe the text header only. The table does not change.
- Design: `DigestVerdict.review_round`; ADR 0030 gets an amendment line; the version
  becomes 0.52.0.

## Item 6: one count predicate in `gates.py` and `shapes.py` (F8)

- Cause: `shipgate/scripts/_journal/gates.py:286` took any int that is not a bool, so a
  stored negative round reached `max()` and the refusal printed a closing row with that
  round, a row `append` itself refuses. `shapes.py:259` held its own copy of the predicate.
- Found: the refusal at append already exists. The `integers` rule (`shapes.py:259`)
  refuses a negative `round` on `review-verdict` and `review-disposition` with
  `data.round must be a non-negative integer` since 0.51.0
  (`test_journal_shapes.py:258`, `:306`, `-1` among the cases). The project journal holds
  535 verdict and disposition rows: 114 verdicts and 301 dispositions with an int round,
  120 verdicts with none, 0 negative. No test fixture or eval holds a negative round.
- Design: both use `_count_or_none`. `gates.py` drops a round that is not a non-negative
  integer and falls back to 1; a read never fails on an old row.

# Build Plan

- [x] T001 — #122: untracked `__pycache__/` and `*.pyc` paths leave `type_surface` — file(s): `shipgate/scripts/signals.py`, `shipgate/tests/test_signals.py`
- [x] T002 — `position` and `handoff` print the verdict's own round — file(s): `shipgate/scripts/_journal/position.py`, `shipgate/scripts/_journal/handoff.py`, `shipgate/scripts/_journal/digest.py`, `shipgate/tests/test_journal_position.py`, `shipgate/tests/test_journal_handoff.py`, `shipgate/tests/test_hud_contract.py`, `shipgate-hud/tests/fixtures.journal.ts`, `shipgate/docs/adr/0014-a-finding-disposition-is-recorded-when-it-is-decided.md`, `shipgate/README.md`
- [x] T003 — run-evals: the row score leaves out the with-only graders — file(s): `.claude/skills/run-evals/SKILL.md`
- [x] T004 — two rules in the root CLAUDE.md — file(s): `CLAUDE.md`
- [x] T005 — release 0.51.1 — file(s): `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `shipgate/CHANGELOG.md`
- [x] T006 — `digest --json` names the verdict's own round `review_round` — file(s): `shipgate/scripts/_journal/digest.py`, `shipgate/tests/test_journal_digest.py`, `shipgate/docs/adr/0030-the-publish-digest-is-computed-and-rides-the-publish-question.md`
- [x] T007 — one count predicate in gates and shapes; an old negative round never names the closing row — file(s): `shipgate/scripts/_journal/gates.py`, `shipgate/scripts/_journal/shapes.py`, `shipgate/tests/test_journal_gates.py`
- [x] T008 — release 0.52.0 in place of 0.51.1 — file(s): `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `shipgate/CHANGELOG.md`, `shipgate/docs/adr/0014-a-finding-disposition-is-recorded-when-it-is-decided.md`

# Open

- HUD follow-up (a hook file of shipgate-hud): `shipgate-hud/hooks/views.tsx:1116` prints
  `round ${verdict.round}`, the count. It can print `review_round` now that `position
  --json` carries it; the decoder (`journal.ts:715`) needs the key too.
- F3 (deferred at round 1) and F8 (deferred at round 2) are items 5 and 6 (the user's
  answer, seq 6017).

# Review round 1

Working tree against `main`, Workflow run `wf_c1a4e97a-07f`: lenses correctness and shape,
model opus, verify high-only. 8 found, 8 after dedupe, 6 candidates above the floor of 60,
6 survivors, 0 refuters (no BLOCKER or HIGH), 2 below the floor.

- F1 MEDIUM `shipgate/scripts/_journal/position.py:360` — `_position_review_round` copied `_is_count` in `check.py:301`; fixed, one `_count_or_none` in `text.py` serves both.
- F2 MEDIUM `shipgate/scripts/_journal/handoff.py:157` — the round label was written in three places; fixed, one `_round_label` in `text.py`.
- F4 LOW `shipgate/scripts/_journal/digest.py:290` — three blank lines were left after the removed function; fixed.
- F6 LOW `shipgate/scripts/_journal/position.py:366` — `_position_round_part` took the whole verdict; fixed, removed for `_round_label`.
- Below the floor, fixed: `signals.py` `_python_cache` is now `_is_python_cache`, a name that says it returns a bool.

## Rejected findings

- `shipgate/scripts/_journal/digest.py:64` (MEDIUM 65): deferred; the digest's `round` key holds the verdict's own round since 0.48.1, and a rename changes the digest's JSON contract, so it goes to Open.
- `shipgate/scripts/_journal/position.py:117` (LOW 90): rejected; a `NewType` round still type-checks `RoundNumber(-1)`, and no check runs a type checker, so the proposed shape still admits the state.
- `shipgate/docs/adr/0014-a-finding-disposition-is-recorded-when-it-is-decided.md:43` (LOW 40, below the floor): rejected; the ADR and the changelog say "non-negative integer", and the code and its test pin that a boolean is not one.

# Review round 2

The fix diff, one `code-reviewer` (opus) with the correctness and shape lenses. F1, F2, F4
and F6 are confirmed fixed, each on the line that now does it right. No new finding at
MEDIUM or higher. Targeted runs: `test_journal_check` 75, `test_journal_position` 58,
`test_journal_handoff` 97, `test_journal_digest` 79 and `test_hud_contract` 11, all OK.

- F7 LOW `shipgate/tests/test_journal_digest.py:287` — no text-form test printed `round 0`; fixed, a digest test and a position text assertion pin it.
- F8 LOW `shipgate/scripts/_journal/gates.py:286` — a pre-existing copy of the round predicate accepts a negative round; deferred to Open, outside this diff.

# Review round 3

The fix diff of items 5 and 6 and the 0.52.0 release lines, one `code-reviewer` (opus)
with the correctness and shape lenses. No finding at MEDIUM or higher. Every reader of
`digest --json`'s verdict keys is updated; the `integers` rule refuses the same values with
the same message. Targeted runs: `test_journal_gates` 133, `test_journal_digest` 80 and
`test_journal_shapes` 73, all OK.

- F9 LOW `shipgate/CHANGELOG.md:23` — the entry said the closing row names round 1, but it names the highest valid round of the other open findings; fixed.
- F10 LOW `shipgate/scripts/_journal/shapes.py:261` — a comment described a check that moved into `_count_or_none`; fixed, reworded.
- F11 LOW `shipgate/docs/prd/small-fixes-2.worklog.md:?` — the Open line said F3 was deferred at round 2, T008 was unticked and `updated` was old; fixed.
- F12 LOW `shipgate/tests/test_journal_gates.py:411` — the gates test pinned only a negative round; fixed, it now covers a bool, a float, a string and 0.

## Rejected findings

- `shipgate/scripts/_journal/text.py:55` (LOW 45): rejected; renaming `_count_or_none` to `_non_negative_int_or_none` touches five modules for a name, and its docstring states the rule.

## What changed

- `position` and `handoff` print the verdict's own review round, as `digest` does, and no round when the verdict has none.
- `position --json` adds `verdict.review_round`, and `digest --json` renames its `verdict.round` to it; `position`'s `round` stays the count the HUD reads.
- `signals.py --diff` leaves untracked `__pycache__/` and `.pyc` files out of `type_surface`, so a test run no longer turns its value null.
- The run-evals skill says the compare row score leaves out the with-only graders.
- The root CLAUDE.md gains two rules: the journal package's top-level imports and the read-only open of a WAL database.
