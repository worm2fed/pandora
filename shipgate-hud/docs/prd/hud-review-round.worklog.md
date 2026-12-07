---
type: worklog
title: "Worklog: the Review tab prints the verdict's own round"
created: 2026-12-07
updated: 2026-12-07
tags:
  - worklog
  - shipgate-hud
status: reviewed
prd: ""
related:
  - "../adr/0008-the-review-tab-reads-folded-dispositions.md"
---

# Worklog: the Review tab prints the verdict's own round

> Issue #129, a follow-up of the batch 5 triage of #37. A scoped fix: no PRD and no ADR.

# Design

## Problem

`verdictRoundTitle` (`hooks/views.tsx`) prints `round ${verdict.round}`. `position --json`
fills `verdict.round` with the count of the stream's `review-verdict` events. Since shipgate
0.52.0, `verdict` also carries `review_round`: the verdict's own round, a non-negative
integer, or null when the verdict has none. `digest`, `position` and `handoff` print
`review_round`. So the HUD can show "round 2" where the digest shows "round 1".

## Decisions (the lead's rulings, recorded as executive gate decisions)

1. `decodeVerdict` decodes `review_round` as an optional key: absent, null, or a
   non-negative integer. Any other value is a shape error, as for the other strict keys.
   `round` stays required and unchanged.
2. The title prints from `review_round`:
   - an integer prints `round N` from it;
   - null prints the header with no round number, as `digest` does;
   - an absent key (a shipgate older than 0.52.0) prints the count, as before.
3. The shipgate range stays `>=0.32.0`: rule 2 keeps the header for an older shipgate.

The decoder can tell absent from null: `field` gives `undefined` only for an absent key,
and JSON has no `undefined`. The verdict holds the three states as a tagged union,
`ReviewRound` (`Own`, `None`, `Unprinted`), so the view cannot mix them up. The count of verdicts is
`Verdict.verdictCount` (review round 1, F1), so only the own round is called a round.

# Build Plan

- [x] T001 — types first: `ReviewRound` in `types/index.d.ts`, `Verdict.reviewRound`; the
  test fixture `withVerdict` takes it (default `Unprinted`).
- [x] T002 — tests first, red before: decoder cases (absent, null, an integer that differs
  from the count, bad values) in `tests/journal.test.ts`; title cases (integer, null,
  absent) in `tests/views.test.tsx`.
- [x] T003 — bodies: `decodeReviewRound` and the verdict's `reviewRound` in
  `hooks/journal.ts`; `verdictRoundTitle` in `hooks/views.tsx`.
- [x] T004 — release: 0.12.1 in `.claude-plugin/plugin.json` and the root
  `.claude-plugin/marketplace.json`; the CHANGELOG entry.

# Review round 1

Three lens finders (correctness, simplicity and security, shape) and one security
reviewer read the change. Four findings survived; all four are fixed in this round. The
security reviewer read all 11 changed files and found nothing at confidence 8 or above.

- F1 MEDIUM `shipgate-hud/types/index.d.ts:157` — the count of verdicts and the verdict's own round were both called `round`, the name clash behind #129; the count is now `Verdict.verdictCount`, and only `ReviewRound` holds a round.
- F2 MEDIUM `shipgate-hud/hooks/journal.ts:726` — a valid `review_round` past 2^53 failed the whole position decode; the decoder now takes any non-negative integer, with a test at 2^60.
- F3 MEDIUM `shipgate-hud/hooks/journal.ts:721` — `decodeReviewRound` took the record and the parent path; it is now a `Decoder<ReviewRound>` called through `fieldOf`, like every other key.
- F4 LOW `shipgate-hud/tests/views.test.tsx:1465` — the order check of the READ FIRST test matched only READ FIRST after the header lost its round number; it now matches both lines and checks their order.

## Rejected findings

None: no finding was killed. Five findings fell under the confidence floor and were not
acted on.

## What changed

- The Review tab's round header prints the verdict's own round, as `digest` does, not the count of verdicts.
- A verdict that recorded no round prints its header with no round number.
- With a shipgate older than 0.52.0, the header prints the count of verdicts, as before.
