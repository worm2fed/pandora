---
type: worklog
title: "Worklog: The session row records the model and the plugin version, and retro splits its counts by model"
created: 2026-12-11
updated: 2026-12-11
tags:
  - worklog
  - shipgate
  - hooks
  - journal
status: review
prd: "./session-model.md"
issue: "#142 (https://github.com/worm2fed/pandora/issues/142); tracked in #37"
related:
  - ../adr/0051-a-session-records-its-maximum-context-at-its-end.md
  - ./retro.md
---

# Worklog: The session row records the model and the plugin version, and retro splits its counts by model

> Design and build plan for `./session-model.md` (#142). The decision record is the
> amendment of 2026-12-11 in ADR 0051.

---

# Design

## Approach

One viable approach: the forks were ruled before design (journal seq 7076 to 7079), so no
architect fan ran. The scan of ADR 0051 counts the models in the records it already parses.
The hook adds the plugin version. `retro` joins each event to its session's model, as
`stats` joins a session to its context measure. The trade-off: a closed list of model
families keeps every private id out of the journal, and a new family reads as `other` until
a release adds it.

## Architecture

| Part | File | Change |
| --- | --- | --- |
| The public-id rule | `shipgate/hooks/_common.py` | new `MODEL_FAMILIES`, `MODEL_ID_PATTERN`, `public_model_id(value)`; the regex compiles on first use, as `session_id_re()` does |
| The rule for the scripts | `shipgate/scripts/_journal/plugin.py` | `public_model_id = _hooks_common.public_model_id`, beside `journaled_root` |
| The scan | `shipgate/hooks/_context.py` | `ContextScan` gains `models`; `max_context` counts per reduced id, deduplicated by `message.id`, and folds to 4 entries |
| The hook | `shipgate/hooks/session_end.py` | reads the manifest version; adds `models` and `plugin` to the row |
| The shape | `shipgate/scripts/_journal/vocab.py` | `session-ended` gains `models` (`list_objects`) and `plugin` (`strings`, `max_chars`) |
| The split | `shipgate/scripts/_journal/retro.py` | the session-to-model map, the per-model counts, `by_model` in JSON, the `by model` text block |

No other module changes. `stats`, the handoff brief, the `retro` skill and shipgate-hud do
not change.

## Data flow

```
transcript (untrusted) --scan, 0.8 s--> per record: usage_tokens(record) not None
   -> public_model_id(message.model) -> count once per message.id
   -> sort, fold to 4 entries -> ContextScan.models
plugin.json beside the hook --<= 64 KB, version pattern--> plugin or "unknown"
session_end.py -> append session-ended {session, reason, context_*, complete, models?, plugin}
   -> meta stream `shipgate`

retro: every session-ended row (any time) -> per session: the row with the most responses
   -> entries re-checked by public_model_id -> top entry id, multi, cut
   window rows -> event_session(event) -> model or "unknown" -> per-model counts
```

The hook keeps raw ids in memory only, inside `max_context`. Only reduced ids and integers
leave `_context.py`.

## Data model / schema

`session-ended` (meta stream, actor `hook`), two new optional keys:

```json
{"session": "<id>", "reason": "other", "context_max": 612345, "context_last": 98765,
 "complete": true,
 "models": [{"id": "claude-opus-5-5", "responses": 212}, {"id": "other", "responses": 3}],
 "plugin": "0.59.0"}
```

- `models`: at most 4 entries, most responses first. Absent when the scan counted no
  response.
- `plugin`: always present on a 0.59.0 row; `"unknown"` on any failure.
- No migration. Rows before 0.59.0 stay valid and read as `unknown` in `retro`.

`retro --json`, per window of each journal, gains `by_model`:

```json
{"models": {"claude-opus-5-5": {
    "sessions": 12,
    "verify": {"rows": 30, "recorded": 28, "observed": 25, "observed_share": 0.89},
    "review": {"cycles": 4, "first_verdict": 3},
    "deviations": {"total": 7, "no_kind": 0, "by_kind": {"scope": 1, "...": 0}},
    "decisions": {"before": 3, "after": 1}},
  "unknown": {"...": "..."}},
 "multi_model_sessions": 2, "cut_sessions": 1}
```

`by_model` is `{}` when no event of the window has a model other than `unknown`.
`decisions` is the `no_go_spend_close_out` gate set (the set the `retro` skill reads).
`by_kind` lists every plugin kind (`DEVIATION_KINDS`) with 0 when none, as the existing
`deviations.by_kind` does.

The text block, after the existing lines of a journal, only when either window has a known
model. Groups in order: known ids by the window's sessions, most first, then by name; then
`other`; then `unknown`. Each count is followed by the previous window's in brackets:

```
  by model: sessions with more than one model 2 (0) · cut rows 1 (0)
    claude-opus-5-5 · sessions 12 (8) · verify runs 30 (20), observed 25 of 28, 89% (18 of 19, 95%) · review cycles 4 (3), at the first verdict 3 (2) · deviations 7 (5), no kind 0 of 7, 0% (0 of 5, 0%) · user decisions, go, spend and close-out gates out: before implement 3 (2), after 1 of 4, 25% (0 of 2, 0%)
    unknown · sessions ...
```

The text names a plugin deviation kind only in JSON; the text line keeps to the total and
the no-kind share, so the block stays one line per model.

## API / contract changes

- **The hook contract:** `session-ended` gains two optional keys. A hook change: the full
  built-in `/security-review` on the commit, a separate merge question, the release check.
- **`retro --json`:** one new key per window. Every existing key and the text output for a
  journal with no model row are unchanged (SC-009).
- **`ContextScan`:** a third field, `models`. Its only callers are `session_end.py` and the
  tests; `_nudge.py` uses `usage_tokens` only.

## Reference implementation

- The scan: `max_context` in `shipgate/hooks/_context.py` (ADR 0051 §4). The model count
  rides its existing parse; no second loop.
- The session map: `_session_measures` in `shipgate/scripts/_journal/stats.py:75-93`: the
  same rows, the same "whatever the window" rule, the same choice among a resumed session's
  rows. `retro` writes its own `_retro_session_models`, because a retro name must start with
  `retro_`, `_retro_` or `RETRO_` (`TestRetroImportCost`).
- The rule's lazy regex: `session_id_re()` in `shipgate/hooks/_common.py:58-64`.
- The per-model counts reuse `_retro_verify`, `_retro_deviations` and `_retro_decisions` on
  the rows of one model. The review cycles come from a new `_retro_closed_cycles(rows)`
  that `_retro_review` also uses, so the cycle rule has one home.

The signals (`signals.py hotspots --json`, source `graph`): `scripts/_journal/vocab.py`
fix low, churn top, fan-in top; `shipgate/README.md` fix mid, churn top; `_context.py`,
`session_end.py` and `retro.py` low on all three. So T007 pins the current `session-ended`
shape (an old row is accepted, a bad row is refused) before T008 changes `vocab.py`.

## Security notes (for the review)

`shipgate/hooks/` is a security-sensitive area. The hook runs in every project of every
user, reads a path from its payload and writes one row.

Inputs the hook reads and what it trusts:

| Input | Source | Trust | Bound |
| --- | --- | --- | --- |
| hook payload (stdin) | Claude Code | untrusted JSON | as ADR 0051 §3: the session id matches the hooks' id pattern, the reason is one of five words, the path must be absolute |
| transcript file | the payload's path | untrusted content | as ADR 0051 §3 and §4: non-blocking open, regular file only, 1 MB chunks, 16 MB carry cap, 0.8 s deadline, parse-time estimate per line |
| `message.model` | a transcript record | untrusted string | `public_model_id`: a `str` of at most 200 characters, whole-string match, else `other`; the raw id never leaves `_context.py` |
| `message.id` | a transcript record | untrusted | used only as a set key during the scan; a non-string id counts the record once; the set holds at most one entry per parsed record, so its size is bounded by the scan's deadline and chunks |
| `plugin.json` | the plugin's own tree | plugin-owned | read at most 64 KB; the version must match the version pattern and be at most 40 characters, else `"unknown"` |

What the hook keeps:

- The no-op path first: no stdin read, no transcript read, no manifest read, no process in
  a project with no journal (SC-006).
- No exit 2, no output, fail-open (`safe_main`).
- The row holds no text, path, tool input, message id or failed id (SC-005).
- The row size: at most 4 entries of at most 40 characters each, so the row stays well
  under 1 KB; the meta stream has no cap, but the hook keeps it small.

What `retro` keeps:

- It opens each journal read-only, as before. It re-applies `public_model_id` to the id it
  prints, the top entry of the chosen row, so a row written past the shape (an import, a
  hand edit) prints only `other` (SC-010). The other entries count only toward the row's
  responses and its "more than one model" mark. It prints no `plugin` value, no session id and no stream name.

Probes for the review: a 10 kB id, an id with `\n` or `\x00`, an ARN, a public id wrapped in
a private prefix or suffix, a non-string id, a non-string `message.id`, a manifest that is a
FIFO or a symlink to `/dev/zero` (the 64 KB read bound and a regular-file check), a 10 kB
version, a version with a newline.

## CLAUDE.md / impact-map compliance

- Public repo: fixtures use made-up ids (`model-x`, `acme-claude-opus-5-5`) and the ARN
  shape from the public Bedrock docs with the placeholder account `123456789012`. No private
  name, path, session id or terminal name.
- Python 3.9: no `match`, no runtime `X | Y`. The hook tests also run on `/usr/bin/python3`.
- `import _sandbox` first in every new test module.
- Hook tests use the nested layout of `test_session_end.py` (an umbrella with the settings
  file, a repository below it).
- `retro.py` top-level imports stay on `RETRO_TOP_IMPORTS`; its new names start with
  `_retro_` or `RETRO_`. `public_model_id` arrives by a relative import from `.plugin`, the
  same object in both modules.
- `_common.py` gains no top-level import: `re` loads inside the function.
- Version bump in the same change: `shipgate/.claude-plugin/plugin.json` and the shipgate
  entry of `.claude-plugin/marketplace.json`, both 0.59.0. Release notes only in the
  CHANGELOG. The tag `shipgate--v0.59.0` after the merge (`claude plugin tag --push` in
  `shipgate/`).

---

# Build Plan

Tasks are ordered by dependency. `[P]` = independent of its siblings. Tests come before the
code they pin; each test task's "done" is a run that fails for the missing behaviour.
Workers write product code (`model-tiers`); every worker brief carries the root `CLAUDE.md`
section "Public repo" verbatim.

## Foundations

- [x] T001 [P] — Tests for the public-id rule: the documented public forms reduce to their
  core id (`claude-opus-5-5`, `claude-fable-5-2`, `claude-haiku-4-5-20251001`,
  `us.anthropic.claude-haiku-4-5-20251001-v1:0`, `global.anthropic.claude-opus-5-5`,
  `anthropic.claude-sonnet-5`, `claude-haiku-4-5@20251001`); each hostile value gives
  `other` (an ARN with `123456789012`, a gateway alias, `claude-opus-5-5\n`,
  `claude-opus-5-5\x00`, a 10 kB string, `acme-claude-opus-5-5`, `claude-opus-5-5-acme`,
  `claude-opus-5-5.acme`, `us.us.anthropic.claude-opus-5-5`, `claude-gpt-5`, `""`, `5`,
  `None`, `["claude-opus-5-5"]`, `True`); `MODEL_FAMILIES` equals the four families; the
  plugin module's re-export gives the same result on every value — file(s):
  `shipgate/tests/test_session_model.py` — done when: the run fails because
  `public_model_id` does not exist.
  Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_session_model.py'`
- [x] T002 — The rule: `MODEL_FAMILIES`, `MODEL_ID_PATTERN`, `public_model_id(value)` in
  `_common.py`, lazy regex, a 200-character guard before the match; the re-export in
  `_journal/plugin.py` — file(s): `shipgate/hooks/_common.py`,
  `shipgate/scripts/_journal/plugin.py` — done when: T001 passes and the hook and journal
  suites stay green.
  Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_session_model.py' && python3 -m unittest discover -s shipgate/tests -p 'test_hooks.py' && python3 -m unittest discover -s shipgate/tests -p 'test_journal.py'`

## The hook

- [x] T003 — Tests for the scan's model count: two models with records that share a
  `message.id` count once; a record with no id counts once; sidechain, `<synthetic>` and
  zero-usage records count zero; most responses first; 6 public ids fold to 4 entries with
  `other` last holding the 3 smallest (SC-003); an `other` from the rule joins the folded
  `other`; a cut scan holds only the tail's counts; `NO_MEASURE.models == ()`; the
  `scan()` helper compares the three fields — file(s): `shipgate/tests/test_context.py` —
  done when: the run fails on the missing `models` field.
  Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_context.py'`
- [x] T004 — The scan: `ContextScan` gains `models`; `max_context` counts per reduced id
  inside its existing parse (the same records as `usage_tokens`), keeps a set of seen
  `message.id` values, sorts and folds; the module docstring names the reduced ids as the
  only strings that leave it — file(s): `shipgate/hooks/_context.py` — done when: T003
  passes and the ADR 0051 tests of `test_context.py` pass unchanged in what they assert.
  Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_context.py'`
- [x] T005 — Tests for the row: `models` from a two-model transcript (SC-001); `models`
  absent with no counted response; `plugin` equals the copy's manifest version, and is
  `"unknown"` with no manifest, bad JSON, no `version`, a 10 kB version, a version with a
  newline, a manifest over 64 KB (SC-004); the numbers-only test widened with a marker in a
  `message.id` and a private model name and an ARN (SC-005); `KEYS` and the spy
  `ContextScan` updated; the no-op tests unchanged (SC-006) — file(s):
  `shipgate/tests/test_session_end.py` — done when: the run fails on the missing keys.
  Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_session_end.py'`
- [x] T006 — The hook: the manifest read (after `resolve_project`, before the scan, at
  most 64 KB, a regular file only, the version pattern, `"unknown"` on any failure);
  `models` as a list of `{"id", "responses"}` when not empty; `plugin` always; the module
  docstring — file(s): `shipgate/hooks/session_end.py` — done when: T005 passes.
  Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_session_end.py'`

## The shape

- [x] T007 — Tests for the shape, the current behaviour pinned first: a 0.58.0 row is
  accepted unchanged; a row with `models` and `plugin` is accepted; refused: `models` not a
  list, an entry with no `id` or no `responses`, an `id` over 40 characters, a negative or
  boolean `responses`, a `plugin` over 40 characters or not a string — file(s):
  `shipgate/tests/test_journal_shapes.py` — done when: the new refusals fail and the pin
  passes.
  Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_journal_shapes.py'`
- [x] T008 — The shape: `session-ended` gains `list_objects.models` and `plugin` in
  `strings` with `max_chars` — file(s): `shipgate/scripts/_journal/vocab.py` — done when:
  T007 passes and `journal.py vocab --shape session-ended` prints both keys.
  Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_journal_shapes.py' && python3 shipgate/scripts/journal.py vocab --shape session-ended`

## The retro split

- [x] T009 — Tests for the split: the session map (a resumed session's row with the most
  responses wins, the newest on a tie; a row with no `models`, an empty list, or only bad
  entries is `unknown`; a stored private id prints as `other`; a bad `responses` value is
  skipped); a two-model fixture with `unknown` events, a session-less event, a resumed
  session, a multi-model session and a cut row, where every count of FR-013 and FR-014
  equals its built value (SC-008); a review cycle across two sessions counts under its
  first verdict's session; `by_model` is `{}` on every existing fixture and
  `EXPECTED_TEXT` is unchanged (SC-009); a fixture with private ids in its rows prints
  none of them in the text or JSON (SC-010); the text block's exact lines on the two-model
  fixture; the names and import tests still pass (SC-011) — file(s):
  `shipgate/tests/test_journal_retro.py` — done when: the new tests fail and the existing
  ones pass.
  Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_journal_retro.py'`
- [x] T010 — The split: `_retro_closed_cycles` (used by `_retro_review` too),
  `_retro_session_models`, `_retro_by_model`, `by_model` in `retro_counts`, the `by model`
  text block in `_retro_block`, the module docstring's list of printed names —
  file(s): `shipgate/scripts/_journal/retro.py` — done when: T009 passes.
  Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_journal_retro.py'`

## Measure and release

- [x] T011 — The A/B of the hook's time (SC-007): two plugin copies in the scratchpad
  (`git archive 7a7c5ec shipgate` and the build's tree); a nested fixture project with a
  journal and a hand-built 30 MB transcript of two models; 15 runs of each copy's
  `session_end.py`, median wall time, on the journaled path and on the no-op path (a
  directory with no sidecar); the numbers go into **Deviations & notes**; the harness stays
  in the scratchpad — file(s): `shipgate/docs/prd/session-model.worklog.md` — done when:
  the journaled path is under +5 ms and the no-op path shows no change beyond the spread
  of the 15 runs, or a deviation records the miss.
  Verify: `python3 <scratchpad>/ab_session_end.py --runs 15`
- [x] T012 [P] — The docs: the README's SessionEnd paragraph (the row's keys, the public-id
  rule, `plugin`) and its `retro` row (the `by model` block, `by_model` in JSON, the names
  it prints); the CHANGELOG entry v0.59.0 that says a recount of an old window gains only
  `by_model: {}` — file(s): `shipgate/README.md`, `shipgate/CHANGELOG.md` — done when:
  both name every new key and the README copies no CHANGELOG entry.
  Verify: `grep -n "models\|by_model\|public model id" shipgate/README.md shipgate/CHANGELOG.md`
- [x] T013 [P] — The version: 0.59.0 in `shipgate/.claude-plugin/plugin.json` and in the
  shipgate entry of `.claude-plugin/marketplace.json`; shipgate-hud unchanged — file(s):
  `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` — done when:
  both read 0.59.0 and `claude plugin validate shipgate` passes.
  Verify: `claude plugin validate shipgate`
- [x] T014 — The full check: the hook tests on `/usr/bin/python3` (3.9); the three suite
  parts by file pattern; the astrolabe suite; `claude plugin validate shipgate`; the
  private-name grep of the diff against the branch point — file(s): none — done when: every
  command exits 0 and the grep finds nothing.
  Verify:
  ```
  /usr/bin/python3 -m unittest discover -s shipgate/tests -p 'test_session_end.py'
  /usr/bin/python3 -m unittest discover -s shipgate/tests -p 'test_context.py'
  /usr/bin/python3 -m unittest discover -s shipgate/tests -p 'test_session_model.py'
  /usr/bin/python3 -m unittest discover -s shipgate/tests -p 'test_hooks.py'
  python3 -m unittest discover -s shipgate/tests -p 'test_[a-i]*.py'
  python3 -m unittest discover -s shipgate/tests -p 'test_j*.py'
  python3 -m unittest discover -s shipgate/tests -p 'test_[k-z]*.py'
  python3 -m unittest discover -s astrolabe/tests
  claude plugin validate shipgate
  PANDORA_PRIVATE_NAMES=... python3 -m unittest discover -s astrolabe/tests  # the private-name test; the names live in the shell only
  git diff 7a7c5ec --stat  # then grep this diff for each private name, its tracker id pattern and its paths
  ```

At publish (the review phase, not build tasks): the full built-in `/security-review` on
the commit, with the probes of **Security notes**; the lead's separate merge question (a
hook change); the PR body says "Closes #142"; after the merge, the tag `shipgate--v0.59.0`.

## Traceability

- FR-001 → T003, T004, T005, T006
- FR-002 → T003, T004
- FR-003 → T001, T002, T003, T004
- FR-004 → T001, T002
- FR-005 → T003, T004
- FR-006 → T003, T004, T005, T006
- FR-007 → T005, T006
- FR-008 → T004, T005, T006
- FR-009 → T007, T008
- FR-010 → T009, T010
- FR-011 → T009, T010
- FR-012 → T009, T010
- FR-013 → T009, T010
- FR-014 → T009, T010
- FR-015 → T009, T010
- FR-016 → T009, T010
- FR-017 → T009, T010
- FR-018 → T005, T006, T011
- FR-019 → T012, T013
- SC-001 → T005
- SC-002 → T001
- SC-003 → T003
- SC-004 → T005
- SC-005 → T005
- SC-006 → T005, T014
- SC-007 → T011
- SC-008 → T009
- SC-009 → T009
- SC-010 → T009
- SC-011 → T009, T014
- SC-012 → no task: measured after one real week of rows, at #37's retro

Uncovered ids: 1 listed, 0 new task, 0 linked to a planned task, 1 with a reason.

## What changed

- Each `session-ended` row now names the session's models, each with a count of responses, and the shipgate version the hook ran from.
- Only a public model id reaches the journal: an ARN, a gateway alias or a private name around a public id is stored as `other`.
- `journal.py retro` adds a `by model` block: per session model, the sessions, the verify runs, the review cycles, the deviations and the user decisions after implement.
- A journal with no model row prints the same `retro` text as before, and a project with no journal sees no change.

## Deviations & notes (filled during implementation)

- T002: more named constants than the design lists (`MAX_MODEL_ID_CHARS`, `OTHER_MODEL`;
  in `session_end.py` `MANIFEST_BYTES`, `MAX_VERSION_CHARS`, `VERSION_PATTERN`,
  `UNKNOWN_VERSION`; in `_context.py` `MAX_MODELS`). Major and minor are 1 or 2 digits, so
  an 8-digit date never reads as a minor (`claude-sonnet-4-20250514` gives
  `claude-sonnet-4`).
- T004: after the fold the list is sorted again, most responses first, so a folded `other`
  that is larger than a kept entry comes before it (FR-005). On a tie the kept entry comes
  first.
- T006: `plugin_version()` catches `OSError`, `ValueError` and `RecursionError`. Any other
  exception reaches `safe_main`: exit 0 and no row, as before.
- T006: a new in-process test pins that the no-op path opens no manifest; a scratch copy
  with the read moved before `likely_journaled()` fails it (6 failures).
- T010: `_retro_closed_cycles` returns the closed cycles and the open runs
  (`RetroCycles`), so the open-run rule also has one home. `_retro_review`'s output is
  unchanged on every existing fixture.
- T010: a model's `sessions` count groups the window's counted sessions by model. So the
  per-model counts add up to `sessions`, and an artifact author counts under its own
  session's model.
- T010 note: a user decision that the recorder writes (`source` `question` or `prompt`)
  binds no session (ADR 0023 §13), so it counts under `unknown`. In this repository's
  journal that is 39 of 405 user decisions in the retro's gate set (10%); the other 366
  have a session. The rule of decision 7 holds as written.
- T010 note: when the previous window has no known model, its brackets show 0 for every
  model, `unknown` included (FR-016: a model missing from a window counts 0).

- T011, the A/B of the hook's wall time (SC-007). Copy A is `git archive 7a7c5ec shipgate`;
  copy B is the build tree. Each copy has its own nested fixture project and journal. The
  transcript is hand-built: 31,459,006 bytes, 6,669 assistant records, two models. The runs
  alternate A and B, the first round is dropped, 15 runs each, median wall time. The
  harness stays in the scratchpad.

  | Build | Path | A median | B median | B - A | spread A / B |
  | --- | --- | --- | --- | --- | --- |
  | first | journaled | 160.9 ms | 165.0 ms | +4.0 ms | 19.3 / 21.6 ms |
  | first | no-op | 19.7 ms | 20.2 ms | +0.4 ms | 3.4 / 2.4 ms |
  | first | journaled | 160.1 ms | 165.4 ms | +5.3 ms | 12.2 / 11.1 ms |
  | first | no-op | 19.3 ms | 20.0 ms | +0.6 ms | 2.8 / 2.9 ms |
  | with the memo | journaled | 182.0 ms | 183.3 ms | +1.3 ms | 27.3 / 25.9 ms |
  | with the memo | no-op | 22.4 ms | 22.9 ms | +0.5 ms | 6.4 / 5.3 ms |
  | with the memo | journaled | 160.6 ms | 163.3 ms | +2.7 ms | 9.8 / 10.3 ms |
  | with the memo | no-op | 19.5 ms | 19.9 ms | +0.4 ms | 1.2 / 1.8 ms |
  | after the review fix round | journaled | 160.9 ms | 163.0 ms | +2.0 ms | 13.5 / 7.0 ms |
  | after the review fix round | no-op | 19.7 ms | 19.7 ms | -0.0 ms | 1.3 / 2.6 ms |

  The first build missed the bar on one run (+5.3 ms). In-process, `max_context` cost
  +2.92 ms over 6,669 records, mostly one regex match per record; the manifest read cost
  0.103 ms. The lead ruled a fix: inside `max_context`, a local memo maps a raw id to its
  reduced id, at most 16 entries (`MODEL_MEMO_ENTRIES`), after the 200-character guard.
  Past the cap an id is reduced with no store. With the memo both runs are under +5 ms,
  and the no-op path stays inside the spread. The second fix the lead held in reserve
  (the manifest read moved into `_context.py`) was not needed.
- The lead's ruling: a literal `[1m]` suffix is a public form and is cut
  (`claude-opus-5-5[1m]` gives `claude-opus-5-5`; any other bracket text gives `other`).
  The ADR's decision 2, FR-004, the README and the CHANGELOG name it.
- `/usr/bin/python3 -m unittest discover -s shipgate/tests -p 'test_hooks.py'` fails 7
  tests: 5 subtests of `TestCommandGateReadsNoFile`, 1 of `TestPreToolUseNoOpPath`, 1 of
  `TestPreToolUseWritesTheStartRow`. The same 7 fail on a `git archive 7a7c5ec shipgate`
  copy (321 tests, `FAILED (failures=7)`). The macOS system Python writes a stdlib `.pyc`
  under the temporary HOME, and the open-file probe sees it. This is #144.
  The final run also hit `TestRunLogWriter.test_two_processes_appending_500_rows_each_leave_1000_whole_lines`
  (`999 != 1000`). Alone on `/usr/bin/python3` it failed 5 of 8 runs on this tree and 5 of
  8 runs on the base copy. It is the flaky test that #144 item 3 names; this change does not
  touch `_runs.py`.

# Review round 1

The review ran through the `Workflow` tool with four lenses:
correctness, conventions + design, simplicity + security, and shape. It found 23 findings,
22 after dedupe, 12 above the floor of 60, and 10 below it. None was BLOCKER or HIGH, so no
refuter ran. The correctness lens and the briefed security review reported no finding. The
security review read all 18 changed files and checked the 11 probes: each one is handled in
the code and pinned by a test.

- F1 MEDIUM `hooks/session_end.py:52` — Two readers of the plugin's version, by two rules: the hook's bounded one and the journal's unbounded `plugin_version()`.
- F2 MEDIUM `_journal/vocab.py:407` — The 40-character bounds of `plugin` and `id` have two homes, and no test holds them equal.
- F3 MEDIUM `_journal/retro.py:91` — `RETRO_OTHER_MODEL` repeats the `other` word that `_common.OTHER_MODEL` owns.
- F4 MEDIUM `_journal/retro.py:93` — `RETRO_MODEL_GATE_SET` repeats a gate-set key as a free string and finds the set again with `next(...)`.
- F5 MEDIUM `_journal/retro.py:751` — `_retro_model_block` writes a second copy of a model's counts as the `empty` dict, with other keys.
- F6 LOW `_journal/retro.py:461` — The top-entry pick uses an index range where a plain `max` gives the same first-on-a-tie result.
- F7 LOW `prd/session-model.worklog.md:11` — The worklog front matter still said `status: designing`.
- Fix round: F1 moved the bounded reader and its constants into `hooks/_common.py` as `plugin_version()`; `session_end.py` calls it at the same place, and `_journal/plugin.py` re-exports it in place of its own unbounded reader, so the journal's meta value reads by the same rule. F2 added `TestTheShapeBounds`; F3 re-exports `OTHER_MODEL`; F4 binds `RETRO_NO_GO_SPEND_CLOSE_OUT`; F5 adds `_retro_model_counts`, which also builds the zero entry; F6 uses a plain `max`. The ADR's decision 4 and the CHANGELOG name the one reader.
- Two points below the floor are fixed in the docs: the README's `retro` row now says that the session map reads the end rows of the whole journal, and the Security notes now say that `retro` reduces the id it prints.

## Rejected findings

- `_journal/retro.py:493` (LOW 75): `_retro_closed_cycles` and `_counted_sessions` run twice per window; `retro` is a manual read-only command and the cost is negligible.
- `hooks/_context.py:149` (LOW 70): the memo repeats the length guard of `public_model_id`; the lead ruled the guard first, so a 10 kB id is never a dict key.
- `_journal/vocab.py:411` (LOW 65): the `models` shape accepts an empty list, duplicate ids and more than 4 entries; `retro` reads each one safely (an empty list is `unknown`), and the shape language has no list-size rule, which is out of this change's scope.

