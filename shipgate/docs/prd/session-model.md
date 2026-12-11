---
type: prd
title: "PRD: The session row records the model and the plugin version, and retro splits its counts by model"
created: 2026-12-11
updated: 2026-12-11
tags:
  - prd
  - shipgate
  - hooks
  - journal
status: clarified
issue: "#142 (https://github.com/worm2fed/pandora/issues/142); tracked in #37"
worklog: "./session-model.worklog.md"
related:
  - ../adr/0051-a-session-records-its-maximum-context-at-its-end.md
  - ../adr/0048-the-retro-counts-in-a-command-and-proposes-in-a-user-only-skill.md
  - ./retro.md
  - ../research/2026-12-10-what-every-agent-harness-is-missing.md
---

# PRD: The session row records the model and the plugin version, and retro splits its counts by model

> The `session-ended` row of ADR 0051 gets the session's models, each with a count of
> responses, and the plugin version the hook runs from. `journal.py retro` splits four of its
> counts by model.

## Problem

No journal event carries a model or a plugin version today: 0 of 6,729 events in this
repository's journal (issue #142). So every production count mixes the session models in
use. The user runs flows on two session models, Opus and Fable, and judges each skill change
"on both session models". Real use cannot answer that question today. The only per-model
numbers are the evals, and their last re-baseline cost 211.64 USD (the research note
`../research/2026-12-10-what-every-agent-harness-is-missing.md`).

The job: after a change ships, read the production counts of each session model apart, from
the journal alone, at no cost per read.

## Goals & non-goals

**Goals**
- Each `session-ended` row names the models the session's main thread ran on, with a count
  of responses per model, and the plugin version the hook ran from.
- No private string reaches the journal through the model id: only a public model id or
  `other` is stored.
- `journal.py retro` prints, per journal, the observed share of verify runs, the review
  cycles at the first verdict, the deviations and the user decisions after implement, per
  session model.
- A project with no journal sees no change. A journal with no model row prints the same
  retro text as before.

**Non-goals** (explicitly out of scope)
- The settings in force on the session row (the wait list of #37).
- A `layer` key on deviations.
- Any shipgate-hud change.
- Any new hook event, and the SessionStart payload's optional `model` field.
- A model in `journal.py stats` or in the handoff brief.
- A change to the `retro` skill text (a proposal row that reads the split is a follow-up).
- A split of retro's counts by plugin version.
- Subagent (sidechain) models.

## Users & stories

- As the maintainer, I want `retro` to show the verify, review, deviation and decision
  counts per session model, so that I can see whether a change helps one model and hurts
  the other.
- As a user of shipgate in a private project, I want the journal to hold no deployment name
  or account number from my model setting, so that the journal stays safe to export.
- As the maintainer, I want the plugin version on each session row, so that a later count
  can tell releases apart.

## Functional requirements

- **FR-001** — In a journaled project, the `session-ended` row holds `models`: a list of
  `{"id": <model>, "responses": <count>}` entries for the main thread's assistant responses
  that the scan read. The list counts the same records the context measure counts: no
  sidechain record, no `<synthetic>` model.
- **FR-002** — A response is one `message.id`. Several transcript records with one
  `message.id` count once. A record with no `message.id` counts as one response.
- **FR-003** — Each `id` is reduced by the public-id rule (FR-004) before it is counted. Ids
  that reduce to the same public id count together.
- **FR-004** — The public-id rule. A value passes only when it is a string and, after the
  known prefixes and suffixes are cut, the whole remaining string is
  `claude-<family>-<major>` or `claude-<family>-<major>-<minor>`. The family is one of the
  families in one constant: `opus`, `sonnet`, `haiku`, `fable`. The known prefixes are a
  region prefix (`us.`, `eu.`, `apac.`, `global.`) and `anthropic.`. The known suffixes are a
  date (`-YYYYMMDD` or `@YYYYMMDD`), a version tag (`-v<N>:<N>`) and a literal `[1m]`. Every other value,
  a non-string value included, gives `other`. The rule never matches a substring.
- **FR-005** — The list is sorted by `responses`, most first. It holds at most 4 entries.
  When more than 4 groups exist, the 3 largest stay and the rest sum into one `other` entry.
  There is never more than one `other` entry.
- **FR-006** — `models` is absent when the scan read no counted response (as `context_max`
  is absent then). A cut scan (`complete: false`) stores the counts of the part it read.
- **FR-007** — The row holds `plugin`: the version string of the plugin's own manifest
  beside the running hook. The value is stored only when it matches a version pattern of at
  most 40 characters. A missing file, an unreadable file, bad JSON, a missing key or a value
  that does not match gives `"unknown"`.
- **FR-008** — No other part of the transcript is stored: no text, no path, no tool input,
  no message id, no id that failed the rule.
- **FR-009** — The `session-ended` shape accepts `models` (a list of objects, each with a
  string `id` of at most 40 characters and a non-negative integer `responses`) and `plugin`
  (a string of at most 40 characters). Both are optional, so rows written before the release
  stay valid.
- **FR-010** — `retro` gives each session one model: the id of the entry of its `models`
  with the most responses (the first on a tie), after the public-id rule again. A session with several `session-ended` rows (it
  was resumed) takes the row with the most counted responses. A session with no row, a row
  with no `models`, and a row with an empty list get `unknown`.
- **FR-011** — `retro` reads every `session-ended` row of the journal for this map, whatever
  the window.
- **FR-012** — An event's model is the model of its session (`event_session`). An event with
  no session gets `unknown`.
- **FR-013** — Per window and per model, `retro` counts: the counted sessions; the verify runs,
  the recorded ones and the observed ones (the observed share); the closed review cycles and
  those closed at the first verdict, each cycle under the session of its first verdict row;
  the deviations, the deviations with no kind, and the deviations per plugin kind; the user
  decisions before and after implement in the set with the go, spend and close-out gates
  left out.
- **FR-014** — Per window, `retro` counts the sessions whose chosen row has more than one
  `models` entry, and the sessions whose chosen row is cut (`complete: false`).
- **FR-015** — `retro --json` adds `by_model` to each window of each journal. It is an empty
  object when no event of that window has a known model (a model other than `unknown`).
- **FR-016** — The text output adds one `by model` block per journal, after the existing
  lines, only when the window or the previous window has an event with a known model. Each
  count is followed by the previous window's count in brackets, as in the existing lines.
  A journal with no event of a known model prints exactly the 0.58.0 text.
- **FR-017** — `retro` prints only names that passed the public-id rule on read, plus `other`
  and `unknown`. It prints no plugin value.
- **FR-018** — The no-op path does not change: in a project with no journal the hook reads no
  stdin, reads no transcript and no manifest, starts no process, writes nothing, prints
  nothing and exits 0. ADR 0051's 0.8 s scan deadline, 1.5 s budget and fail-open rule stay.
- **FR-019** — shipgate's version becomes 0.59.0 in `shipgate/.claude-plugin/plugin.json` and
  in the matching entry of `.claude-plugin/marketplace.json`. The CHANGELOG and the README
  say what changed.

## Success criteria

- **SC-001** — On a hand-built transcript with two models, the row's `models` equals the
  fixture's counts: records that share a `message.id` count once, sidechain and
  `<synthetic>` records count zero, and the order is most responses first.
- **SC-002** — Each of these ids is stored as `other`: an inference-profile ARN, a gateway
  alias, an id with a newline, an id with a control character, a 10 kB string, a number, a
  list, `null`, and a public id with an unknown prefix or suffix around it (for example
  `acme-claude-opus-5-5` and `claude-opus-5-5-acme`). Each documented public form reduces to
  its core id (for example `us.anthropic.claude-haiku-4-5-20251001-v1:0` to
  `claude-haiku-4-5`, `claude-haiku-4-5@20251001` to `claude-haiku-4-5`).
- **SC-003** — A transcript with 6 distinct public ids gives 4 entries, the last one
  `other` with the sum of the 3 smallest groups.
- **SC-004** — A row's `plugin` equals the version in the plugin copy's manifest. With the
  manifest missing, holding bad JSON, holding no version, or holding a 10 kB or multi-line
  version, `plugin` is `"unknown"`.
- **SC-005** — No row holds a marker string planted in the transcript's text, tool input,
  working directory, message id or a private model name (the existing SC-006 test of #85,
  widened).
- **SC-006** — The no-op tests of #85 pass unchanged: no stdin read, no scan import, no
  process, no file.
- **SC-007** — The A/B of two plugin copies (0.58.0 and the build) on a journaled fixture with
  a 30 MB hand-built transcript, median of 15 runs each, shows under +5 ms. The no-op path
  shows no change beyond the measuring noise.
- **SC-008** — On a fixture journal with two models, `unknown` sessions and a resumed session,
  every per-model count of FR-013 and FR-014 equals the value the fixture was built to give.
- **SC-009** — On every existing retro fixture, the text output and every pre-existing JSON
  key are unchanged; the JSON gains only `by_model`, an empty object.
- **SC-010** — A fixture journal whose rows hold private ids (written past the shape, as an
  import would) prints no such string in the text or JSON output: only `other`.
- **SC-011** — `retro.py` imports at its top only modules an earlier module of the package
  imports, and `session_end.py` gains no top-level import (the existing import tests).
- **SC-012** — After one real week on this repository, `retro` prints a `by model` block with
  at least two known models.

## Constraints & assumptions

- No hook payload carries the model; the transcript holds the model id of each response
  [source: issue #142; #85's measurement].
- The hooks docs say SessionStart input "can also receive a model field", omitted after
  `/clear` and conversation recovery [source: code.claude.com/docs/en/hooks]. It is out of
  scope: the transcript shows a change of model and is always there.
- Bedrock accepts an application inference profile ARN with an account number in
  `ANTHROPIC_MODEL` [source: code.claude.com/docs/en/amazon-bedrock]. The docs do not say which
  id Claude Code writes into `message.model`, so the rule must assume any string.
- A model id and a plugin version are public names [source: issue #142].
- `retro`'s output holds counts and plugin-defined names only, and is safe to paste into a
  public issue [source: `docs/prd/retro.md`, README `retro` row]. The public ids that pass
  FR-004 keep that promise.
- Hooks run on every user's machine in every project; the no-op path is a correctness
  requirement [source: root `CLAUDE.md`].
- The fork answers: the user chose fork 1 A, 3 A and 5 A; the lead ruled the rest (journal
  seq 7076 to 7079).

## Assumptions (executive)

- [behaviour] [source: lead point 1, 2026-12-11] What does retro do with a cut row? → it keeps the row's first id as the session's model and counts the cut sessions per window — the tail of a session shows its model well enough, and the count makes the loss visible
- [technical] [no source found in ADR 0051 and stats.py] Which row wins for a resumed session? → the row with the most counted responses, then the newest — its scan covered the most of the transcript
- [technical] [source: lead point 3, 2026-12-11] Does retro print the plugin value? → no, it prints none in this release — the issue asks for a split by model only
- [technical] [no source found in the transcript tests] What is a response when records share a message id? → one message id is one response, and a record with no id is one — Claude Code writes one record per content block
- [technical] [no source found in the vocab shapes] What bounds the stored strings? → 40 characters for an id and for the plugin version, 4 list entries — the longest public id is under 25 characters

## Open questions

None.
