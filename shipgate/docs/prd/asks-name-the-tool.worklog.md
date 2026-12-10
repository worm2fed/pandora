---
type: worklog
title: "Worklog: The other asks in skill text name the tool"
created: 2026-12-08
updated: 2026-12-08
tags:
  - worklog
  - shipgate
status: reviewed
issue: "#110 (shipgate); tracked in #37"
related:
  - "./phase-start-ask.worklog.md"
  - "../adr/0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md"
---

# Worklog: The other asks in skill text name the tool

> Design + build plan for #110. No PRD: a scoped skill-text change ("brief Clarify, worklog
> optional", as #105). No ADR: the executive contract keeps its list. This change names the
> tool where a skill already asks, and says by mode where the contract already decides.

# Cause

#105 (0.48.0) fixed the phase-start question in `feature`. The same survey found more places
where skill text tells the model to ask, confirm or offer, and names no tool. The model then
asks in prose at the end of a turn: easy to miss, no structured answer, nothing in the
journal. Where the skill says "confirm" with no mode clause, the skill and the executive
contract (`feature/SKILL.md`, **The executive contract**) also disagree.

A session that a lead's brief started reports to that lead, but only `clarify` sent its
questions there. Every other ask went to the user (#105's deferred F2).

# Design

## The classification

Grep of every `shipgate/skills/**/*.md` and `shipgate/agents/*.md` for ask, confirm, offer,
"let the user", "wait for", go-ahead, approval, say-so, acknowledgement, "stop and" and
"on a yes". Each hit is a real question (the work stops or goes on differently without the
answer), an offer or a note (the work goes on either way), or a go that another rule owns.

| # | Place | Class | Rule after this change |
|---|---|---|---|
| Q1 | `workspace` step 5 (and the top rule, the type in step 4, the description); `commands/shipgate.md` step 2 | real | By mode: `ask` → `AskUserQuestion`; `executive` → state the branch and base in one line, create it, record a `gate-decision` in the append of **Record the start** (the user's ruling) |
| Q2 | `workspace` step 1, a dirty tree | real | `AskUserQuestion`, both modes (the user's ruling) |
| Q3 | `workspace`, a branch of the umbrella | real | `AskUserQuestion`, both modes (the user's ruling) |
| Q4 | `workspace` steps 6 and 7, a worktree, a move of started work | real | `AskUserQuestion`, both modes (the user's ruling) |
| Q5 | `design` Step 2, the approach | real | `ask` → `AskUserQuestion`; `executive` unchanged; its escalation also by `AskUserQuestion` |
| Q6 | `structured-debug`, the fix plan | real | The plan as a message, then `AskUserQuestion`; the edit only after the yes; both modes (the user's ruling) |
| Q7 | `structured-debug`, an OODA stabilizing move | real | `AskUserQuestion`, both modes |
| Q8 | `structured-debug`, the root-cause comment on the tracker | real | `AskUserQuestion`, both modes |
| Q9 | `epic-mode.md`, the go-ahead before a merge or the next issue | real | The next-issue go-ahead: `AskUserQuestion`, both modes. The merge part stays with the gates (the lead's ruling); the commit and publish gos keep their own dialog |
| Q10 | `close-out.md`, a step git refuses | real | `AskUserQuestion`, both modes |
| Q11 | `close-out.md`, the sweep's `--apply` | real | `AskUserQuestion`, both modes |
| Q12 | `route-and-map` step 4, the map | real | By mode, as 0.48.0: `ask` → `AskUserQuestion`; `executive` → go on unless the executive contract escalates it |
| Q13 | 9 copies of "continue un-journaled only with the user's acknowledgement" | real | **Not in this change** (a follow-up) |
| Q14-Q16 | `setup`: the user files, the settings file in git, another journal location | real | `AskUserQuestion` (setup runs only on the user's call, ADR 0040) |
| Q17-Q19 | `setup/references/update-mode.md`: every ask and offer | real | One sentence at the top of the file |
| N1 | `feature`, "ask the user to run `/shipgate:setup`" | note | Reworded: "suggest that the user run" |
| N2-N5 | `review`'s fresh-session offer, `structured-debug`'s scope line, `verify`'s evidence line, `publish.md`'s hand-off | note | Unchanged |

Owned gos, not touched: the commit and publish gates (`review/references/record.md`,
`implement`, `epic-mode.md`, `security-review.md`, `publish.md`), the close-out's `[ask]`
steps, clarify's questions and confirm batch, setup's interview, the phase start.

## The lead-started session

One sentence in `feature`'s always-on disciplines, in the bullet that holds the lead rule:
"It asks that lead every question too, in place of `AskUserQuestion`." The words "in place of
`AskUserQuestion`" mark it as the exception to the per-place sentences, some of which say
"in both autonomy modes". The command to reach the lead is the one in `report_to`, which the
next sentence of the bullet names. The commit and publish gates keep their own lead rule
(`record.md`).

## No general rule, no fallback

A fix per place: #105 rejected one general sentence for its scope, its conflict with the lead
rule and `feature`'s size budget. No clause for a host with no question tool: the model asks
in its reply then, as it does today.

## The size budget (characters by Python `len()`, ADR 0041)

- `feature`: 22,342 of 22,343 before; 22,242 and 359 lines after. Cuts: "The journal exists
  precisely so that nobody has to." in **Detect state, then route** (the sentence before it
  already says not to reconstruct the position from worklog checkboxes), and, in review round
  1, the framing sentence "Think of yourself as the tech lead who keeps the work moving
  through the right gates, not the engineer heads-down in one file." (the sentences before it
  say the same: route, don't do the deep work). The second cut paid for "in place of
  `AskUserQuestion`". The lead accepted it after the verdict (open to the user's
  veto).
- `design`: 17,986 of 18,000 before; 17,954 after. Cut: "When the code graph is absent, compare as before, plus that
  one advisory line." (the callers check is a "may", and the advisory sentence before it has
  no condition).
- `workspace`, `structured-debug`, `setup`, `route-and-map`: room under 18,000; no cut.
  `review`: unchanged.

## How the change is judged

No paid run. The eval sandbox has no `AskUserQuestion` tool, so a case that reaches one of
these asks still sees the model ask in its reply. The review report lists each case whose
grader reads the ask.

# Build Plan

## Feature

- [x] **T1** Prose pins, test first (red on `main`'s text): a test class for #110 in
  `shipgate/tests/test_prose.py`, one test per file; the `setup` pointer pin moves to
  "suggest that the user run".
- [x] **T2** The text changes: `workspace`, `commands/shipgate.md`, `design`,
  `structured-debug`, `route-and-map`, `setup`, `update-mode.md`, `epic-mode.md`,
  `close-out.md`, `feature` (the lead sentence, N1, the cut), each within its size budget.
- [x] **T3** Release 0.55.1 (planned as 0.54.1): `shipgate/.claude-plugin/plugin.json`, the shipgate entry in
  `.claude-plugin/marketplace.json`, a `shipgate/CHANGELOG.md` entry.

## Notes

- 2026-12-08: the T3 `verify-run` (the version check) went in as not observed: the cited
  command chained two commands with a pipe. The final suite runs stand in for it.
- 2026-12-08: no worker. The change is exact sentence replacements in ten text files, below
  the size at which `model-tiers` dispatches.
- 2026-12-08: the release is 0.55.1, not 0.54.1. #35 took 0.55.0 and merged first; this
  branch took `main` in at that merge, and the version files and the CHANGELOG entry moved.
- 2026-12-08, `epic-mode.md`: the publish go covers a push and the MR/PR, not the merge
  (`review/references/record.md`, **The user's go**). So the merge go-ahead keeps its words
  and names no tool, as the lead ruled.

## Review round 1

A `Workflow` run (its id is in the journal's `review-verdict`), lenses correctness, conventions+design, shape (Opus).
Counts: 21 found, 17 after dedupe, 11 candidates, 0 refuters, 11 survivors, 0 killed. No
survivor was HIGH or BLOCKER, so `verify: high-only` sent none to refuters; the orchestrator
checked each against the text.

- F1 MEDIUM `skills/workspace/SKILL.md:14` — "confirm" meant both a question to the user and an executive decision, and the description said "confirms before switching". Fixed: the top rule says "follow step 5", step 5 is "Propose, then ask or decide by mode", step 4 says "Step 5 proposes it with the branch", the description says "proposes it before switching", and the command says "Ask or decide the branch by mode".
- F2 MEDIUM `skills/feature/SKILL.md:103` — the lead sentence did not say it overrides the per-place "in both autonomy modes" sentences. Fixed: "It asks that lead every question too, in place of `AskUserQuestion`."
- F3 MEDIUM `skills/route-and-map/SKILL.md:119` — the executive branch dropped the escalation clause of the 0.48.0 rule. Fixed: "go on unless the executive contract escalates it".
- F4 MEDIUM `skills/workspace/SKILL.md:91` (promoted from below the floor, 55) — an executive `gate-decision` in step 5 could reach the journal before `flow-started`. Fixed: it goes in the append of **Record the start**.
- F5 MEDIUM `skills/feature/SKILL.md:67` — the executive contract's closed list does not name the per-place "in both autonomy modes" asks. Deferred: each sentence says its mode where the model reads it, and a contract bullet costs about 250 characters of `feature`'s budget; a follow-up.
- F6 LOW `tests/test_prose.py:2025` — `phrases` took `present` and `gone` as two positional tuples. Fixed: `gone` is keyword-only, both typed `tuple[str, ...]`.
- F7 LOW `docs/prd/asks-name-the-tool.worklog.md:81` — the worklog's sizes, the Q9 row and the lead sentence differed from the build. Fixed in this file.
- F8 LOW `tests/test_prose.py:1715` — `phrases` repeats the present-and-gone check of `TestMeasuredCuts`. Deferred: a shared helper changes an unrelated test class.

### Rejected findings

- `shipgate/CHANGELOG.md:46` (LOW 60): "three of the nine skills" was said to be wrong. The nine places are in nine skills: `feature`, `route-and-map`, `design`, `workspace`, `clarify`, `implement`, `review`, `knowledge-base` and `structured-debug` (its `references/record.md`).
- `skills/structured-debug/SKILL.md:17` (MEDIUM 45): with no `AskUserQuestion` tool the plan has no explicit stop. "Edit only after the yes" and "The edit happens only after the yes, never before it" hold the stop; the user ruled this wording.
- `skills/feature/references/epic-mode.md:29` (LOW 45): "the go-ahead to start the next issue" could cover design-ahead. The same bullet says the stop gates merge-and-build, not design.
- `skills/route-and-map/SKILL.md:52` (LOW 40): two sentences assume a user confirms the map. They say the append does not wait for a confirmation; that stays true in both modes.
- `docs/prd/asks-name-the-tool.worklog.md` (LOW 40): the design differs from the build in two places. The same as F7, fixed.
- `skills/route-and-map/SKILL.md:118` (LOW 35): in `ask` mode, the map dialog and the phase-start dialog may come in a row. Speculative; the phase start asks only before a heavier phase.

## What changed

- A question that shipgate's skills put to the user now comes as an `AskUserQuestion` dialog, not as prose at the end of a turn.
- In `executive` mode, a new branch and the impact map no longer ask: the session states the choice and records it.
- A dirty tree, a worktree, a fix plan, an outward post and the next epic issue still ask in both autonomy modes.
- A session that a lead started asks its lead, not the user.
