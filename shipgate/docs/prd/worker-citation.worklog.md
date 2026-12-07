---
type: worklog
title: "Worklog: The worker's run-citation rule"
created: 2026-12-07
updated: 2026-12-07
tags:
  - worklog
  - shipgate
status: built
issue: "#29 (shipgate), shrunk to two rules; tracked in #37"
related:
  - "../adr/0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md"
  - "./skill-diet.md"
  - "../adr/0033-a-verify-run-names-its-commands-and-the-journal-records-what-it-saw.md"
---

# Worklog: The worker's run-citation rule

> A scoped text change, shipgate 0.52.1. No PRD and no ADR of its own. The flow skipped
> route-and-map, explore, clarify and design: the scope is two sentences in two skills, an
> ADR amendment and a version bump, and the issue's triage named every file.

## Scope

The user shrank #29 to two rules. Proposals 2 to 5 of the issue are dropped: no shipped
worker agent, no `maxTurns`, no status at the end of a report, no eval of the Opus floor.

1. **The worker's run-citation rule.** A worker runs each proving command alone, unpiped,
   in the foreground, and reports it as typed. It goes in rule 8 of the built-in worker
   discipline in `skills/model-tiers/SKILL.md`, because that block is the text every worker
   brief pastes word for word.
2. **The citing rule.** The orchestrator cites a worker's proving command exactly as the
   worker reported it, or runs the command again itself. It goes in the citing paragraph of
   `skills/implement/SKILL.md`, as two sentences: the citation, and the one exception to "do
   not run a command again only to cite it". The orchestrator rule of `model-tiers` gets a
   pointer to that exception (review round 1).
3. **The size decision of `model-tiers`.** The skill keeps its exemption from the 18,000
   character limit for good (the lead's ruling, open to the user's veto). ADR 0041 §2, the
   skill-diet PRD's SC-003 and the size test say so, with the reason. The size test pins the
   budget in both documents, so the PRD gets the same amendment.

Evidence: 3 `verify-run` rows that cite worker runs were stored not observed, from
2026-11-26 to 2026-12-04. One cause was a worker's compound command cited as plain ones.

## The live check (T001)

Both skills say that a worker's foreground runs are in the session's run log. The check:
one worker subagent ran one fast test alone and reported the command as typed. The
orchestrator cited that text in a `verify-run`.

```
python3 -m unittest discover -s shipgate/tests -p test_sandbox.py
```

The worker reported exit 0 (`Ran 20 tests`, `OK`). The journal stored the row with
`observed: true`. The claim holds: the two sentences keep their words.

## How it is judged

No paid eval: `model-tiers` has no eval case. The lead reads the next real flows on Opus
and on Fable for a worker's cited run that is stored observed.

## Build Plan

- [x] T001 — The live check: a worker's run cited in a `verify-run` is stored observed.
- [x] T002 — Prose pins for the two new sentences and the size text, red before the edit.
- [x] T003 — The two sentences in `model-tiers` and `implement`.
- [x] T004 — ADR 0041 amendment and the size test: `model-tiers` exempt for good.
- [x] T005 — Version 0.52.1 in both manifests, and the CHANGELOG entry.

## What changed

- A worker runs each command that proves its work alone, unpiped and in the foreground, and reports it as typed.
- The orchestrator cites a worker's command exactly as reported, and runs it again only when the report does not give it as typed.
- `model-tiers` keeps its exemption from the 18,000-character skill limit for good, at 260 lines and 18,647 characters.

## Review round 1

Workflow review, 3 lenses (correctness, conventions and design, shape), `verify: high-only`.
Counts: 16 found, 13 after dedupe, 9 candidates, 0 refuters, 9 survivors, 0 killed, 4 below
the floor. Fixed in this round:

- F1 MEDIUM `skills/model-tiers/SKILL.md:93` — The orchestrator rule said "you do not run them again" with no exception; it now points to the exception in `implement`.
- F2 MEDIUM `skills/implement/SKILL.md:42` — "Run it again" read as allowed and forbidden in one paragraph; the re-run is now "the one exception" after "Do not run a command again only to cite it".
- F3 MEDIUM `skills/implement/SKILL.md:41` — The same contradiction, reported by two lenses; one fix with F2.
- F4 LOW `skills/model-tiers/SKILL.md:122` — In rule 8, "proves your work alone" let "alone" attach to "your work"; the sentence now starts "For each command that proves your work, run it alone".
- F5 LOW `prd/skill-diet.md:110` — FR-006 still said "until #29"; it now points to the SC-003 amendment.
- F6 LOW `prd/worker-citation.worklog.md:9` — The status said building with every task ticked; it is now built.

### Rejected findings

- `tests/test_prose.py:1504` (LOW 80): The budget pin uses `assertIn`, so an older budget in an earlier amendment also passes; amendments append in this repo's ADRs, and the 2026-11-29 amendment left the older numbers in place the same way.
- `skills/model-tiers/SKILL.md:186` (LOW 75): Brief item 6 restates rule 8's report rule; item 6 names rule 8 as its source, predates this change, and a cut of it is outside the two-rule scope.
- `tests/test_prose.py:1447` (LOW 60): The comment above `SIZE_BUDGETS` repeats the reason of ADR 0041; the lead's brief asks for the reason in the test's text.
- `adr/0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md:51` (LOW 50): The body still says "until #29"; the ADR's amendments append below the body, as the 2026-11-29 one did.
- `adr/0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md:57` (LOW 40): The amendment names no release; the earlier amendment names none either, and the CHANGELOG ties it to 0.52.1.
- `skills/model-tiers/SKILL.md:123` (LOW 30): Another PreToolUse hook could rewrite the command before the run log sees it; speculative, and no such hook ships.
