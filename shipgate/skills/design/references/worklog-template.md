---
type: worklog
title: "Worklog: <Feature name>"
created:
updated:
tags:
  - worklog
status: designing
prd: "./<feature-kebab>.md"
related: []
---

<!-- Length: match the document to its substance — cover what's needed, delete empty
     sections, no filler, no boilerplate summaries. -->

# Worklog: <Feature name>

> Design + build plan companion to `./<feature-kebab>.md`.

---

# Design

## Approach

Chosen approach (which architect philosophy won, in one line) and the core trade-off.

## Architecture

Components, responsibilities, and how they fit together. Diagram if it clarifies.

## Data flow

Entry → ... → store → response. Note write→read path and any shared state.

## Data model / schema

New or changed entities, tables, migrations. Note any downstream data obligations.

## API / contract changes

Endpoints, payloads, events, websocket messages. Note breaking changes + the parallel-change/
deprecation plan for any public/external surface.

## Reference implementation

The vetted implementation new code mirrors for its internal anatomy: `path/to/file` — and
why it's the reference (not simply the nearest sibling).

## Pre-authorized deltas (ports/migrations only)

Intentional divergences from the source-of-truth artifact, declared up front. The review
phase's parity gate consumes this list — anything not here counts as an unauthorized
behavioral difference. Delete this section when the work isn't a port or migration.

- <delta> — why it's intended

## CLAUDE.md / impact-map compliance

- Primary home service: <...> (n/a for single-service repos)
- Schema owner + downstream refresh obligations: <... or n/a>
- Feature flag + registry/enum(s): <... or n/a>

---

# Build Plan

Tasks are ordered by dependency. `[P]` = independent of its siblings (parallelizable).
Tests are tasks, not a separate phase. Tick boxes as you go; log deviations inline.
A task line is a `-` or `*` bullet, a box, then the id: `T` and digits, bare (`T001`) or
bold (`**T001**` or `**T001:**`). The title follows, after an optional dash or colon:
`- [ ] T001 — title`, `- [ ] **T001** title`, `- [ ] **T001**: title`. A line in any other
form is not a task, so the HUD's Plan tab and the Stop gate both skip it.
With `ui.globs` set, a task line names its files in backticks after `file(s):`, or says
`file(s): none`, because the journal marks a UI task from those paths.

## Setup / foundations
- [ ] T001 — <task> — file(s): `...` — done when: <...>

## Feature
- [ ] T010 [P] — <task> — file(s): `...` — done when: <...>
- [ ] T011 — <test for T010> — file(s): `...` — done when: test fails first, then passes

## Polish
- [ ] T020 — <task>

## Traceability
- FR-001 → T010, T011
- SC-001 → T011, manual walkthrough
- SC-002 → no task: measured by the eval

Uncovered ids: 1 listed, 0 new task, 0 linked to a planned task, 1 with a reason.

## Deviations & notes (filled during implementation)
- <date> — diverged from design at T0NN because <...>; impact: <...>

## Rejected findings

Filled during review: findings the orchestrator killed on evidence, and why — so a
later round doesn't re-litigate them.

- <finding, with `file:line`> — killed because <...>

The HUD parses this worklog grammar. Each round sits under a `Review round N` heading (any
level, round 1 included), and its killed findings under a `Rejected findings` heading inside it.
Each finding is one list item: its backticked `<path>:<line|?>`, then one sentence that says
what it is: ``- F1 MEDIUM `src/a.ts:12` — <one sentence>.``, or for a rejected one
``- `src/a.ts:30` (LOW 40): <one sentence>.`` The HUD's verdict-only round shows that sentence
under the finding's key.
