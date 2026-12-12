# Worklog — astrolabe: one rule on `throw`, on absence and on `interface` against `type` (#151)

Scope: astrolabe text and its tests only. Three pairs of texts give opposite rules for the
same code; each pair ends with one rule that agrees with the core's non-negotiables.
Skipped phases: explore, clarify (no PRD) and design (no ADR) — a scoped text change.
Release: astrolabe 0.5.1.

## Build Plan

- [x] T001 Pins in `astrolabe/tests/test_rules.py` for each reconciled sentence, red before
  the edit. The pin on "precondition" in non-negotiable 3 stays green.
- [x] T002 `throw` in domain code: `domain-modeling.md` "Invariants in structure" says what
  non-negotiable 3 says — no `throw` for business errors; a small helper may throw on an
  unmet precondition that the caller guards.
- [x] T003 Absence: `domain-modeling.md` "One way to say \"no value\"" is scoped to the edge
  in the core's words (non-negotiable 2); `fp-functional.md` "Absence" agrees with it.
- [x] T004 `interface` against `type`: one list is the source and the other points at it;
  code examples that break the reconciled rule follow it.
- [x] T005 Release 0.5.1: `astrolabe/.claude-plugin/plugin.json`, the astrolabe entry of
  `.claude-plugin/marketplace.json` and the release note.

## Decisions

- Fork A (the user): non-negotiable 6 is the one list of what `type` declares and gains
  function signatures; `domain-modeling.md` points at it; "aliases" goes; the `Factor`
  example becomes an `interface`, the form of `Id`.
- Fork B (the user): a required `| null` field at the edge (a DB row schema, an external
  client, a DTO that a non-fp-ts consumer reads); `Option` in every type that fp-ts code
  passes between its own layers.
- Fork C: the release note goes at the top of the README "Status" section, astrolabe's one
  home for notes today. A CHANGELOG is a follow-up.

## Review round 1

Lenses: correctness and shape, through the review workflow; 16 findings, 7 above the
confidence floor, 0 refuters (none was BLOCKER or HIGH). Verdict: not ready.

- F1 MEDIUM `references/domain-modeling.md:304` — "the edge" had two lists with different members.
- F2 MEDIUM `references/fp-functional.md:227` — the conversion sentence named only the presentation layer.
- F3 MEDIUM `references/architecture-and-testing.md:138` — the PATCH input reads as the optional-plus-null dual that the edge rule forbids.
- F4 LOW `tests/test_rules.py:259` — two negative pins passed on a text that reverts the rule.
- F5 LOW `astrolabe/README.md:53` — the README said "passes inward" where the reference says "between its own layers".
- F6 LOW `references/domain-modeling.md:338` — the throw sentence said "domain code" where the core says "domain/application code".
- F7 LOW `references/domain-modeling.md:309` — "everything downstream compares with `=== null`" read as wider than the edge.
- F8 LOW `tests/test_rules.py:220` — the interface pin passed on a reference that kept its own list in other words.

### Rejected findings

- `references/fp-functional.md:225` (LOW 55): raw input at the edge may carry `undefined`; the no-value rule normalizes it to `null` at the boundary, so the texts agree.
- `references/fp-functional.md:222` (LOW 50): the heading names the outbound case, the body lists the whole edge, and the heading is a test anchor.
- `references/domain-modeling.md:472` (LOW 50): checklist item 5 is unchanged and agrees with the three reconciled rules.

## Review round 2

The orchestrator reviewed the fix diff alone: four text files and the pins, each read in
full. Every round 1 finding is fixed; no new finding. Verdict: ready.

- F1 fixed: `fp-functional.md` "Absence" is the one list of the edge; `domain-modeling.md` points at it.
- F2 fixed: conversion happens where a value crosses the edge (a mapper's `toSchema`, a client adapter, the unwrap layer).
- F3 fixed: `domain-modeling.md` says a PATCH input is not the dual and points at "Mappers & DTOs".
- F4 and F8 fixed: the pins split the Absence sentence at the edge list and forbid any `type` list in the Invariants section.
- F5, F6 and F7 fixed in the text.

## What changed

- `domain-modeling.md` lets a small helper throw on an unmet precondition, as non-negotiable 3 does.
- A required `| null` field is the form at the edge and in code with no fp-ts; fp-ts code uses `Option`, and `fp-functional.md` holds the one list of the edge.
- Non-negotiable 6 is the one list of what `type` declares, now with function signatures; the `Factor` example is an `interface`.
- New tests pin each reconciled sentence; astrolabe is 0.5.1.
