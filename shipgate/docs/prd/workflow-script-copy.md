---
type: prd
title: "PRD: The Workflow scripts are passed as a scratchpad copy"
created: 2026-11-30
updated: 2026-11-30
tags:
  - prd
  - shipgate
status: clarified
issue: "#98 (shipgate); reopens ADR 0043; tracked in #37"
worklog: "./workflow-script-copy.worklog.md"
related:
  - "../adr/0045-the-workflow-scripts-are-passed-as-a-scratchpad-copy.md"
  - "../adr/0043-the-workflow-scripts-are-passed-by-path.md"
---

# PRD: The Workflow scripts are passed as a scratchpad copy

> The review and explore fans pass their Workflow script as a copy in the session's
> scratchpad, so the script text never enters the context.

## Problem

When the `orchestration.review` or `orchestration.explore` setting is `workflow`, the skill
reads the bundled script and writes its full text as the Workflow tool's `script` argument.
On Opus 5.5 that costs about 12,900-15,000 output tokens and 80 seconds per flow that runs
both fans, and the script text stays in the context twice for the rest of the session
(worklog, Evidence). The tool refuses the plugin's own path (ADR 0043, still true on Claude
Code 2.1.332), but it accepts a copy in the session's scratchpad.

## Goals & non-goals

**Goals**
- Each fan's Workflow call passes a scratchpad copy of its script, and no script text enters
  the context.
- The copy always matches the plugin the session loaded.
- Any failure of the copy falls back to today's inline text, and the journal records it.

**Non-goals**
- No change to either script's behaviour, and no change to either `SKILL.md`.
- No `workflows/` directory, no copy in the working tree, no `allowed-tools`.
- No change to the fall back to the `agents` fan when `Workflow` is unavailable or the user
  refuses the call.
- No eval run.

## Users & stories

- As a shipgate user with a `workflow` orchestration setting, I want the review and explore
  fans to start without the model writing the script out, so that a flow costs fewer tokens
  and starts sooner.

## Functional requirements

- **FR-001** — The review workflow path copies `review-workflow.js` from the plugin's
  `references/` directory into the session's scratchpad as `shipgate-review-workflow.js`,
  with one Bash `cp`, before its first Workflow call. It does not read the script.
- **FR-002** — The explore workflow path does the same for `explore-workflow.js`, as
  `shipgate-explore-workflow.js`.
- **FR-003** — Each path calls Workflow with the copy as `scriptPath`. A re-run in the same
  session passes the path the tool result names.
- **FR-004** — The scratchpad is the directory that the session's environment names. The
  skill text names no other destination. It says that `CLAUDE_PLUGIN_ROOT` is not set in Bash,
  so the source is written as an absolute path.
- **FR-005** — When the environment names no scratchpad, the `cp` fails or is denied, or the
  tool refuses the path, the skill reads the script and passes its full text as `script`. On a
  journaled project it records a `deviation` with `kind: workflow-script-inline` and the reason.
- **FR-006** — When `Workflow` is unavailable or the user refuses the call, the `agents` fan
  runs with its `deviation`, as today. The explore text says "the user refuses the call", so a
  refused path is not read as this case.
- **FR-007** — The copy writes one file per fan in the scratchpad and nothing else.
- **FR-008** — Prose tests pin FR-001 to FR-006. A script test pins that both scripts throw on
  empty `args` before any agent starts.

## Success criteria

- **SC-001** — `python3 -m unittest discover -s shipgate/tests` passes, and each new prose pin
  fails against the text before the change.
- **SC-002** — In the first real flow on Opus 5.5 after the release, the transcript shows one
  `cp` and one `scriptPath` call per fan and no read of either script. The review call's output
  tokens fall in the measured path range (median 3,183). The same holds for Fable in its first
  flow after 2026-12-03 23:00 Europe/Lisbon. Measured at 0 USD.
- **SC-003** — The build's review runs the security pass with ADR 0045's six checks and finds
  no write outside the scratchpad. `/security-review` runs on the commit.
- **SC-004** — The permission behaviour of the `cp` in the default permission mode is observed
  once, in the build or the first real flow, and recorded in the worklog. The PR body names
  the change to what an installed plugin does on a user's machine.

## Constraints & assumptions

- The tool's acceptance of a scratchpad path is checked (2.1.332), not documented.
- Not checked: which surfaces (desktop, web, the Agent SDK, `claude -p`) name a scratchpad.
  FR-005 covers a surface that does not.
- The build starts after #87 D4 merges. D4 edits one sentence of `workflow-path.md` (the
  confidence-floor sentence of the return paragraph), not the sentences this change edits.
- The user decided the copy's place and fallback (seq 4987), the security pass (seq 4988) and
  the tests without an eval (seq 4989).

## Assumptions (executive)

- [technical] [source: lead relay, stream seq 4990] Scope and order? → One change for both
  references, after #87 D4 merges, as 0.46.0 — the lead's decision, open to the user's veto.
- [technical] [source: lead relay, stream seq 4991] New ADR or amendment? → A new ADR 0045; ADR
  0043 stays rejected with one pointer line — the lead's decision, open to the user's veto.

## Open questions

None.
