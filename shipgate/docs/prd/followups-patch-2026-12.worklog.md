---
type: worklog
title: "Worklog: six follow-ups in one patch (shipgate 0.61.2, shipgate-hud 0.15.1)"
created: 2026-12-15
updated: 2026-12-15
tags:
  - worklog
  - shipgate
  - shipgate-hud
status: built
issue: "tracked in #37"
related:
  - "./briefed-pass-hold.md"
  - "./lead-stream.md"
  - "../adr/0056-a-lead-resumes-through-a-skill-that-only-the-user-starts.md"
---

# Worklog: six follow-ups in one patch

> Six text changes that place open follow-ups of finished builds. No PRD: item 4 amends FR-008
> of `briefed-pass-hold.md`. The user chose the scope and the lead rule; the lead ruled the
> other forks (journal seq 8095, 8096 and 8099 to 8101). No gate's rule changes.

## Design

1. **The review fan in a session that a lead started.** `review/references/workflow-path.md`,
   **Degradation**: such a session cannot get the user's opt-in for the `Workflow` tool
   itself, so it runs the `agents` path and records `workflow-fallback`, unless its brief
   says the user opted in (capture of #158, P5).
2. **A fix of shared code names every test module that reads it.** `model-tiers`, worker
   brief item 4. The capture of #58 named `signals.py graph … callers` or grep. The check:
   `callers` is a real action (`signals.py graph --help`), but on the capture's own case it
   misses the test. `signals.py graph --json callers binds_session` lists one file,
   `_journal/sessions.py`. `signals.py graph --json affected
   shipgate/scripts/_journal/sessions.py` lists 10 test modules, not `test_journal_retro.py`,
   the module that #58's F9 broke: it runs `journal.py retro` as a subprocess, and
   `_journal/retro.py` imports `event_session` from `sessions.py`. A grep of the symbol misses
   it too (`binds_session` → `test_journal_status.py`; `event_session` →
   `test_journal_approval.py`, `test_journal.py`); a grep of the command finds it. So the
   sentence says: grep the symbol and the command that runs it, because `callers` can miss a
   test that runs a script (the lead's ruling on question 2, seq 8138, which replaces F1 B).
   The skill is at its size budget (260 lines, 18,647 characters), so four sentences that the
   skill states elsewhere are cut, word for word (the user's answer F2): "Never delegate work
   you'd finish yourself in a handful of tool calls.", "The sink-to-Sonnet rule still applies
   either way.", "Require evidence rather than re-deriving the work." and "Push the typing
   down to cheaper tiers."
3. **The `review-disposition` keys and the cap.** `review/references/record.md`, after the
   form: a key is a location, a name goes in `labels`, `append` refuses a payload over 1024
   bytes counted with a space after each `,` and `:`, and it sets no limit on the count of
   keys. Checked: `is_location_key` and `LOCATION_KEYED_MAPS` (`_journal/shapes.py`),
   `check_payload_size` (`len(json.dumps(payload, sort_keys=True).encode()) > 1024`), no key
   count check. Measured: 33 keys, 1008 bytes as compact JSON, 1076 bytes as stored, refused.
4. **G1: the not-ready texts' false-positive route names a built-in ready verdict.** When a
   built-in run found the finding, a ready verdict of another kind leaves the
   `builtin-finding` hold (`security_review_hold`), and a round is lost. Text only: shipgate's
   `_NOT_READY_STEPS`, the HUD's `NotReady` clause and `NOT_READY_STEP`, FR-008 (a dated
   note), `review/references/security-review.md` and the two READMEs.
   `SECURITY_HOLD_LINE["not-ready"]` stays as it is (see Deviations). No ADR changes: ADR 0023
   C2 and C3 already say that only a ready built-in verdict ends a built-in finding.
   `_BUILTIN_RECORD` keeps its output byte for byte.
5. **The config template's tag example** names the PR's merge commit (capture of the docs
   pass 4, P1). The bullet stays a placeholder.
6. **A fresh lead session only when it is long.** The lead skill's third standing rule: at
   each idle point the lead records a `next-step`; it suggests a fresh lead session only when
   its context is past the `handoff` threshold or it was compacted. ADR 0056 gains amendment
   B, and FR-019 of `lead-stream.md` a dated note. The README and the glossary do not state
   the rule (the lead's ruling F10). A nudge that tells a lead when it passes the threshold is
   code, and it is not in this patch.

## What changed

- When a built-in `/security-review` run found a finding that is a false positive, the hold texts of shipgate and the HUD now say to close it in a built-in ready verdict, so the fix takes one round.
- A lead session suggests a fresh lead session only when its context is past the `handoff` threshold or it was compacted, not at every idle point.
- A worker brief for a fix of shared code names every test module that reads the code: grep the symbol and the command that runs it.
- The `review-disposition` record form says how `append` measures the 1 KB cap and that a long key set splits over two or more events.
- A session that a lead's brief started falls back to the `agents` review path and records `workflow-fallback`; the config template's Close-out example tags the PR's merge commit.

## Build plan

- [x] T1 — Item 4 in shipgate: the two pinned texts first (red), then `gates.py`
  (`_NOT_READY_STEPS`, `_BUILTIN_REVIEW`). One new row in the hold table: a built-in
  not-ready, then a plain ready, holds `builtin-finding`. It passes before the change: it pins
  the fact that the new text states, and it is no failing test.
  file(s): `shipgate/scripts/_journal/gates.py`, `shipgate/tests/test_journal_approval.py`,
  `shipgate/tests/test_journal_gates.py`, `shipgate/tests/test_journal_position.py`,
  `shipgate/tests/test_journal_handoff.py`
  — done when: the four modules pass.
- [x] T2 — Item 4 in the HUD: the two pinned texts first (red), then `publish.ts`.
  file(s): `shipgate-hud/hooks/publish.ts`, `shipgate-hud/tests/publish.test.ts`
  — done when: `claude plugin test shipgate-hud` passes.
- [x] T3 — Item 4 in the docs: FR-008's dated note, `security-review.md`, the two READMEs.
  file(s): `shipgate/docs/prd/briefed-pass-hold.md`,
  `shipgate/skills/review/references/security-review.md`, `shipgate/README.md`,
  `shipgate-hud/README.md`
  — done when: `test_prose.py` passes.
- [x] T4 — Item 6: the pinned anchors first (red), then the lead skill, ADR 0056 amendment B
  and FR-019's dated note.
  file(s): `shipgate/skills/lead/SKILL.md`, `shipgate/tests/test_prose.py`,
  `shipgate/docs/adr/0056-a-lead-resumes-through-a-skill-that-only-the-user-starts.md`,
  `shipgate/docs/prd/lead-stream.md`
  — done when: `test_prose.py` passes.
- [x] T5 — Items 1, 2, 3 and 5, with item 2's four cuts.
  file(s): `shipgate/skills/review/references/workflow-path.md`,
  `shipgate/skills/model-tiers/SKILL.md`, `shipgate/skills/review/references/record.md`,
  `shipgate/config-template.md`
  — done when: `test_prose.py`, `test_lean_config.py` and `test_config.py` pass.
- [x] T6 — The release: shipgate 0.61.2 and shipgate-hud 0.15.1 in each `plugin.json` and in
  `.claude-plugin/marketplace.json`, one `CHANGELOG.md` entry each. The HUD's range
  `shipgate >=0.32.0` stays.
  file(s): `shipgate/.claude-plugin/plugin.json`, `shipgate-hud/.claude-plugin/plugin.json`,
  `.claude-plugin/marketplace.json`, `shipgate/CHANGELOG.md`, `shipgate-hud/CHANGELOG.md`
  — done when: `test_release.py` passes and `claude plugin validate shipgate-hud` passes.
- [x] T7 — Review round 1 fixes: one `BUILTIN_REVIEW` constant in the HUD; item 2's sentence
  (question 2); amendment B's Consequences; the README rewrap; the worklog's term.
  file(s): `shipgate-hud/hooks/publish.ts`, `shipgate/skills/model-tiers/SKILL.md`,
  `shipgate/docs/adr/0056-a-lead-resumes-through-a-skill-that-only-the-user-starts.md`,
  `shipgate/README.md`, `shipgate/CHANGELOG.md`
  — done when: `claude plugin test shipgate-hud` and `test_prose.py` pass, the HUD pins
  unchanged.

## Deviations

- **4.2 dropped (the lead's ruling on question 1, seq 8107).** The design also changed
  `SECURITY_HOLD_LINE["not-ready"]`, the line that `position` and `handoff` print. `handoff`
  clips each open-gate line to `BRIEF_LINE_CHARS` (160): the line is `publish held
  (not-ready): waits for <value>. Never record a go or a waiver on the user's behalf.`, so the
  value has room for 67 characters, and it has 66. The longer value (126 characters) was cut
  with `…` before "no waiver" and before the never clause (`test_journal_handoff.py`, the
  `not-ready` case of `test_each_hold_prints_its_line`). The value and its two pins stay as on
  `main`. The full route stays in the texts of `authorize` and `mr-opened`, which a session
  reads when it tries to publish.
- **Red first, against the base code.** The `position` and `handoff` pins were seen red on a
  copy of the base commit with the new test files (1 failure each, `reason='not-ready'`), and
  the `authorize` pin there too (2 failures); the new table row passed there. The
  `mr-opened` pin was seen red in the worktree (4 failures) before the code changed.

## Review round 1

The agents path (a `workflow-fallback` deviation): one reviewer with all lenses, the shape
finder (`type_surface` true: `gates.py`, `publish.ts`), and the briefed security reviewer on
the working tree, which read 23 of 23 changed files and found nothing. Fixed in this round:

- F1 MEDIUM `hooks/publish.ts:1520` — the HUD spelled the built-in `security_review` text three times; one constant `BUILTIN_REVIEW` now builds `SECURITY_STEP`, `NOT_READY_STEP` and `FINDING_STEP`, with the same bytes.
- F2 MEDIUM `model-tiers/SKILL.md:160` — "Grep finds them" was false for the capture's own case: a grep of the symbol misses `test_journal_retro.py`. The sentence now says to grep the symbol and the command that runs it (question 2).
- F3 LOW `docs/adr/0056-a-lead-resumes-through-a-skill-that-only-the-user-starts.md:223` — amendment B gains a Consequences section: no shipgate line for a lead, and `handoff: off`.
- F4 LOW `prd/followups-patch-2026-12.worklog.md:73` — What changed used "a teammate session"; it now uses the skill's term.
- F5 LOW `shipgate/README.md:507` — a short line after the insertion; the paragraph is rewrapped.

The re-review of the fix diff was the orchestrator's own pass: the fix is one TS constant
whose output the full-text HUD pins hold byte for byte (`SECURITY_STEP`, `NOT_READY_STEP` and
`FINDING_STEP` in `publish.test.ts`), one sentence the lead ruled, and docs. Each fix was read
at its line; the suite parts, the HUD suite and the type check ran after it.

### Rejected findings

- `hooks/publish.ts:1475` (LOW 70): a constant for "when the built-in `/security-review` found it" adds more than it removes, and the full-text pins catch a drift of either text.
- `_journal/gates.py:367` (MEDIUM 45): the text does not ask for a new run on purpose: a false positive has no fix commit, so its ready verdict carries the run that found it, as `_FINDING_RUN` already closes a false positive "in that ready verdict"; the security pass rated the misreading 2 of 10.
- `references/record.md:90` (LOW 80): the short form is the lead's ruling F3; "as above" points back, and the paragraph serves a reader who lands at the form.
- `references/record.md:91` (LOW 70): `--force` stays out, as at `record.md:56`; "counted as JSON" covers the escaped non-ASCII text.
- `model-tiers/SKILL.md:161` (LOW 55): "the graph's `callers`" does not fit the size budget, and the code block that names `callers` sits in the same item (the lead's ruling on question 2).
- `lead/SKILL.md:26` (LOW 35): with `handoff: off` the rule still reads true (only a compaction applies), and amendment B's Consequences say it.
- `prd/followups-patch-2026-12.worklog.md:69` (LOW 85): the review skill wants each What-changed item on one line, as `config-db-journal-path.worklog.md` writes them.
- `references/workflow-path.md:116` (LOW 30): P5 stays as written (the lead's ruling F9), on the evidence of the #158 `workflow-fallback` deviation.
- `_journal/gates.py:?` (LOW 30): a briefed finding's false positive moves the hold to `security-review`, which owes the built-in run anyway; outside G1.
- `_journal/gates.py:360` (LOW 55), deferred: building the kind from `SecurityReviewKind` is a refactor of a text pattern that predates this change.
