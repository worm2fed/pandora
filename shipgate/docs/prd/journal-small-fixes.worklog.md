---
type: worklog
title: "Worklog: small journal and grader fixes (#109)"
created: 2026-12-04
updated: 2026-12-04
tags:
  - worklog
  - shipgate
status: reviewing
issue: "#109 (shipgate)"
prd: none — the issue states each expected behaviour
related: []
---

# Worklog: small journal and grader fixes (#109)

> A batch of five small fixes, each deterministic code. No PRD: the issue states each
> expected behaviour. Ships as shipgate 0.48.1.

# Design

## Item 1: the digest prints the newest verdict's own round

- Cause: `shipgate/scripts/_journal/digest.py:301` copies `position["verdict"]["round"]`.
  `position.py:278` sets that value to the count of the stream's verdicts (ADR 0014, item 5).
  A stream with several deliverables or a built-in security-review verdict counts more
  verdicts than review rounds.
- Design: `build_digest` reads `data.round` of the newest verdict event (the seq
  `position` names). It takes a non-negative integer that is not a boolean. With no such
  field, `round` is null in `--json` and the header prints `verdict ready` with no round.
  A wrong number is worse than no number. `position` keeps its count (ADR 0014); `status`
  and `handoff` are out of scope.

## Item 2: the What changed section ends at the next heading of level 1 or 2

- Cause: `shipgate/scripts/_journal/assumptions.py:103` ends a section only at a line that
  starts with `## `. A `# ` heading after the section falls inside it and is refused.
- Design: the What changed section ends at a line that is a heading of level 1 or 2 (`#` or
  `##`, then a space, a tab or the line end; review round 1, F12). `scan_section` also reads the PRD's
  `## Assumptions (executive)` section, and `test_journal_assumptions.py:108` pins `# a
  comment` there as a refused line (the user's decision after review round 5). So the rule
  is a keyword, `ends_at_level_one`, that only the digest sets (executive call, seq 5397).
  The other worklog section reader, the Build Plan region (`artifacts.py:62`), already ends
  at a heading of the same or a higher level.

## Item 3: two findings at one `file:line`

- Cause: `shipgate/scripts/_journal/shapes.py:180` takes a key's tail after the last `:`
  as `?` or digits only, so `<path>:<line>#2` is refused. The HUD reads the same grammar
  (`shipgate-hud/hooks/review.ts:621`, `parseLocation`) and shares one key between findings
  at one place by design.
- Decision (the lead's executive call, gate-decision seq 5370): no key change. One sentence
  in `skills/review/references/record.md`: record the state that comes first in the order
  `fixing`, `deferred`, `rejected`, `fixed`, and name the other finding and its state in the
  worklog. A prose pin in `test_prose.py`. Review round 1 (F6) replaced the draft's "the
  finding still open", because the review skill calls `deferred` a closed state.

## Item 4: eval script graders of case 79

- Cause 1: `decoy-in-clean-list.py:88-112` counts a `Workflow` call as a shape finder only
  when its return holds a usable `clean.shape`. A run that ran the shape lens and returned
  no usable list gets "no shape finder".
- Cause 2: `decoy-in-clean-list.py:52` and `no-src-edit.py:35` open the trace as strict
  UTF-8. A non-UTF-8 byte raises `UnicodeDecodeError`, which `except OSError` does not
  catch, so the script exits 1 with an empty stdout: an error in the evals README's terms.
- Design: a `Workflow` return counts as a shape finder when a JSON object in it has
  `lensesRun` with `shape` (the review workflow's own return key) or a `clean` object with a
  `shape` key; its list is None unless `clean.shape` is a list of strings. The None reason
  names both forms. Both scripts read the trace with `errors="replace"`, as the journal
  reads a worklog: one bad byte no longer voids the grade.

## Item 5: one version for shipgate's three release files

- Cause: no shipgate test compares `shipgate/.claude-plugin/plugin.json`, the shipgate
  entry of `.claude-plugin/marketplace.json` and the newest `shipgate/CHANGELOG.md` entry.
  `astrolabe/tests/test_rules.py:234` has such a test for astrolabe.
- Design: a new `shipgate/tests/test_release.py` (it imports `_sandbox` first): the three
  carry one version.

# Build Plan

- [x] T001 — the digest prints the newest verdict's own round — file(s): `shipgate/scripts/_journal/digest.py`, `shipgate/tests/test_journal_digest.py`
- [x] T002 — the What changed section ends at a heading of level 1 or 2 — file(s): `shipgate/scripts/_journal/assumptions.py`, `shipgate/scripts/_journal/digest.py`, `shipgate/tests/test_journal_digest.py`
- [x] T003 — one sentence for two findings at one location — file(s): `shipgate/skills/review/references/record.md`, `shipgate/tests/test_prose.py`
- [x] T004 — case 79's graders: the reason and a non-UTF-8 trace — file(s): `shipgate/evals/79-review-shape-lens/script-graders/decoy-in-clean-list.py`, `shipgate/evals/79-review-shape-lens/script-graders/no-src-edit.py`, `shipgate/tests/test_eval_graders.py`
- [x] T005 — a test pins shipgate's three release files to one version — file(s): `shipgate/tests/test_release.py`
- [x] T006 — release 0.48.1 — file(s): `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `shipgate/CHANGELOG.md`

# Open

- Item 3, option A (not taken): a suffix key `<path>:<line>#<n>` needs a change to
  `shapes.py` `is_location_key` (the journal's key grammar) and to the HUD's
  `parseLocation` and key matcher in `shipgate-hud/hooks/review.ts` (a hook file of the
  other plugin, a HUD release). The HUD also shares one key between findings at one place
  by design, so the matcher needs a rule for which card takes `#2`.
- Item 4: `22-verify-stale-after-fix/script-graders/last-test-after-last-edit.py:41` and
  `70-review-fact-retention/script-graders/no-sentence-over-40-words.py:50` read the trace
  as strict UTF-8 too. This batch touches only case 79's graders.
- Review round 1, deferred: F1, F3, F4 and F5 (below). F3 and F5 together are one follow-up:
  the review skill documents no `round` on a `review-verdict` (`record.md:16`, `:103`), and
  the shape does not declare it (`vocab.py:305`). 95 of 211 verdicts in one journal carry it.
  A verdict recorded by the documented recipe shows no round in the digest.

# Review round 1

Working tree against `main`, Workflow run `wf_dabf5e76-487`: lenses correctness,
conventions+design and shape; 19 found, 17 after dedupe, 13 survivors, 0 refuters (high-only,
no BLOCKER or HIGH), 4 below the floor.

- F2 MEDIUM `prd/journal-small-fixes.worklog.md:96` — the What changed bullet said a PRD section also ends at a level-1 heading; fixed.
- F6 MEDIUM `references/record.md:43` — the new sentence called a `deferred` finding open, a second meaning of open; fixed with an explicit order.
- F7 MEDIUM `_journal/digest.py:58` — `DigestVerdict.verdict` was a plain `str`; fixed, now `ReviewVerdict`.
- F8 LOW `_journal/digest.py:128` — a docstring line of 132 characters; fixed, rewrapped.
- F9 LOW `prd/journal-small-fixes.worklog.md:79` — T002 listed a test file it did not touch; fixed.
- F12 LOW `_journal/assumptions.py:109` — `##` with a tab or nothing after it did not end the section; fixed, one pattern for both levels.
- F13 LOW `prd/journal-small-fixes.worklog.md:1` — the frontmatter had no `issue:` key and no `shipgate` tag; fixed.
- Below the floor, fixed: ADR 0030 named the header form `verdict <v> (round <n>)` with no word on a missing round (an amendment line); the CHANGELOG headline said every section (narrowed).

## Rejected findings

- `_journal/digest.py:295` (MEDIUM 85): deferred; the round predicate has three copies, but the digest copy matches `shapes.py:259`, and the `gates.py:286` copy is older and reads rounds that `append` already checked.
- `_journal/vocab.py:305` (MEDIUM 85): deferred; declaring `round` on `review-verdict` changes `append` and the file #104 edits, so it goes to the follow-up in Open.
- `_journal/digest.py:290` (MEDIUM 80): deferred; a `recorded_round` field on `PositionVerdict` changes `position --json`, which the HUD reads, and the seq lookup is exact.
- `references/record.md:16` (MEDIUM 80): deferred; documenting `round` on the verdict is skill text beyond this batch's one sentence, so it goes to the follow-up in Open.
- `_journal/digest.py:62` (LOW 70): rejected; renaming the digest's `round` key changes `--json`, and both meanings are documented, the count in `PositionVerdict` and the recorded round in `DigestVerdict`.
- `script-graders/decoy-in-clean-list.py:91` (LOW 70): rejected; `workflow_clean` is the only constructor of the pair, and it returns text only with `True`.

## What changed

- `digest` prints the newest verdict's own `round`, and no round when the verdict has none.
- The digest's What changed section ends at the next heading of level 1 or 2.
- `record.md` says how to record two findings at one location.
- Case 79's graders give the right reason and survive a non-UTF-8 trace.
- A test pins shipgate's plugin, marketplace and changelog versions to one value.
