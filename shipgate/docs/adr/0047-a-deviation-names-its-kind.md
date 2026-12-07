---
type: adr
title: "0047. A deviation names its kind"
created: 2026-12-07
updated: 2026-12-07
tags:
  - adr
  - shipgate
status: accepted
date: 2026-12-07
issue: "#34 (shrunk); tracked in #37"
related: ["0011-a-map-without-signals-records-its-own-deviation.md", "0020-the-stop-gate-binds-a-worklog-the-way-position-does.md"]
---

# 0047. A deviation names its kind

> `journal.py append` refuses a `deviation` with no `kind`. It writes nothing, and the
> refusal names the kinds that the plugin itself uses. The set stays open.

## Context

`kind` groups deviations in `stats` and lets a retro read them by kind. It was an optional
string. Since 2026-11-22, deviations with no `kind` are 26% of this repository's deviations
and 17%, 67% and 0% in three production journals. None carries a `cause`. In one production
journal, the newest release did not change the habit. No hook and no journal code wrote a
kind-less deviation; skill text did, in about ten sentences that showed a deviation with no
kind.

The user decided on 2026-12-07: refuse it, write nothing, and name the common kinds, so that
the session sends the row again with a kind. No ADR defines the vocabulary of the event
shapes, so this is a short new ADR and not an amendment.

## Decision

1. `kind` is required on `deviation`. Its value is a string that is not empty after
   trimming. The journal stores it trimmed.
2. The set stays open. The shape's new key `open_values` names the kinds that the plugin
   itself writes or names in its texts: `scope`, `plan-change`, `design-change`,
   `record-correction`, `report-to`, `branch-moved`, `workflow-fallback`,
   `workflow-script-inline`, `style-missing`, `gate-waived`, `screens-waived`,
   `signals-missing`. An `open_values` key is required and holds a string that is not
   blank. The listed values are advice: `journal.py vocab --shape deviation` prints them,
   and the refusal names them. Any other short slug is accepted.
3. The refusal says that the event was not written, names the kinds and names every other
   required key that is missing, so a session recovers in one retry.
4. `--force` does not waive it. It is a payload check, like the shape, the location keys and
   the waiver reason: a forced row must still be readable by `stats` and the digest.
5. A stored row is never checked again. A row with no kind, written before this rule, stays
   readable by `status`, `digest`, `handoff`, `stats`, `position` and the HUD's decode.
6. In `append --batch`, a refused line stops the batch as before: the lines before it
   landed, and the error names the refused line.

## Alternatives considered

- **Write the row and print a warning line.** A warning does not reach the model reliably:
  32 of 84 unobserved production appends piped their output, so a notice never reached it.
- **Write the row as kind `unspecified`.** The share of rows with no real kind would stay the
  same under another name.
- **A closed enum of kinds.** One production journal holds 30 distinct other kinds. A closed
  set would refuse rows that carry a real kind and would need a release for each new one.
- **A required `cause` enum (#34's first proposal).** The user dropped it: 0 deviations carry
  a `cause`, and no count supports it.

## Consequences

- The share of new deviations with no kind goes to 0 by construction.
- A session whose text shows no kind is refused once and sends the row again. The shipgate-hud
  veto prompt is such a text; its follow-up names a kind.
- About 60 test appends that used a kind-less `deviation` as a generic event carry a kind.
- `stats` still prints a stored kind-less row under `-`.
