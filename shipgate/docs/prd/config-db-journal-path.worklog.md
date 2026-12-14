---
type: worklog
title: "Worklog: `journal.py config db` names the journal's absolute path"
created: 2026-12-14
updated: 2026-12-14
tags:
  - worklog
  - shipgate
status: built
issue: "#164 (shipgate); tracked in #37"
related:
  - "../adr/0028-settings-live-in-shipgate-json-and-layer-per-key.md"
---

# Worklog: `journal.py config db` names the journal's absolute path

> A small fix: no PRD. The design is below in a few lines; the three forks were ruled by the
> lead session (journal seq 8002 to 8004).

## Defect

`journal.py config db` printed `db = .claude/shipgate.db  (project .claude/shipgate.json)`.
The last word is the settings file's path with a bracket. A session that took it as the
journal's path ran `sqlite3` on it, and `sqlite3` created an empty database. No form of the
command printed the journal's absolute path: `--json` gave `value` (relative to the
settings file's directory) and `path` (the settings file). From a nested repository under an
umbrella, or from a linked worktree, `value` resolves to a wrong place.

## Design

1. **Text form (fork 1a).** Every line of `config` prints the source first and the value
   last: `key (source) = value`. The `db` line adds ` -> <journal>`: the journal's absolute
   path when it is one plain word, else `path not shown, see --json` (review round 1), or
   `no journal` when none resolves (`"db": null`, no settings file). So the last word of a
   `db` line opens the journal, or holds no `/` and no `.`. One renderer (`cmd_config`); the status brief's `settings:` line and the
   handoff's `Autonomy mode` line keep their own renderers and do not change.
2. **`--json` key (fork 3a).** The `db` entry gains `journal`: the absolute path, or null.
   It resolves by the hooks' rule (`_hooks_common.sidecar_db_path`), the rule
   `resolve_db` uses for every write: the settings file's directory, `--start`, the main
   checkout in a linked worktree, `~` expanded. Every other key keeps its name and value.
3. **The sentence (fork 2a).** "Read raw rows with `journal.py log --json` or `export`,
   never with `sqlite3`" goes in `verify/SKILL.md` at its `config db` sentence, and in the
   README settings section.
4. ADR 0028 M1 gets one dated amendment line for the new text form.

## What changed

- `journal.py config db --json` gives the journal's absolute path as `journal`, the file every write uses, from any directory of the project.
- The `db` text line ends in that path, or in words with no `/` and no `.`, so its last word never names a wrong file.
- Every `config` line prints `key (source) = value`: the value comes last, and the source still names its file.
- The `verify` skill and the README say to read raw journal rows with `journal.py log --json` or `export`, never with `sqlite3`.

## Build plan

- [x] T1 — Red tests: the defect in the nested layout; the last-word rule for every `db`
  line (journal, `"db": null`, no settings file, nested, linked worktree, a path with a
  space); the `journal` key names the file that an append writes (plain, nested, linked
  worktree); the text tests move to the new form.
  Verify: `python3 -m unittest discover -s shipgate/tests -p test_settings.py`
- [x] T2 — `journal_path` in `project.py` (its rule `_journal_of`, shared by `resolve_db`
  and `sidecar_db_path`); `config_doc` and the
  text renderer in `settings.py`.
  Verify: `python3 -m unittest discover -s shipgate/tests -p test_settings.py`
- [x] T3 — Docs and release: README settings section, `verify/SKILL.md` sentence, ADR 0028
  M1 amendment, CHANGELOG 0.61.1, `plugin.json` and `marketplace.json` at 0.61.1.
  Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_[k-z]*.py'`
- [x] R1 — Review round 1 fixes (F1 to F7 below).
  Verify: `python3 -m unittest discover -s shipgate/tests -p test_settings.py`, the same on
  `/usr/bin/python3`, and `-p test_journal_doctor.py`

## Review round 1

One reviewer carried every lens: correctness, conventions and design, simplicity and a
briefed security pass (it read all 10 files), and shape. The `Workflow` path needs the
user's own opt-in, so the agents path ran (deviation `workflow-fallback`).

- F1 MEDIUM `_journal/project.py:157` — a `db` with a NUL made `Path.resolve` raise
  ValueError, and `config db` stopped with a traceback; fixed: the handler catches it.
- F2 MEDIUM `_journal/settings.py:133` — a path with a space, a quote or ` -> ` broke the
  last-word rule for a reader that splits on whitespace; fixed: such a path shows as
  `path not shown, see --json`.
- F3 MEDIUM `_journal/settings.py:53` — `config_doc`'s `journal` defaulted to None, a
  second way to say "no journal"; fixed: a required keyword.
- F4 LOW `_journal/project.py:165` — `sidecar_db_path` repeated `_journal_of`'s body;
  fixed: it calls `_journal_of`.
- F5 LOW `_journal/project.py:151` — the `journal_path` docstring left out the case with
  no settings file; fixed.
- F6 LOW `prd/config-db-journal-path.worklog.md:53` — T2 named the wrong shared function;
  fixed.
- F7 LOW `shipgate/README.md:109` — the README line and ADR 0028 line 239 were not wrapped;
  fixed.

### Rejected findings

- `_journal/settings.py:50` (LOW 70): `DB_KEY` names one literal that one module reads
  twice; no other module needs it.
- `_journal/settings.py:89` (LOW 80): `cmd_config`'s `resolution` is the dispatch's shape,
  `cli.py:1236` and `:1238` pass it to every command.
- `_journal/project.py:155` (LOW 65): deferred, older than this change: a settings file
  with NaN and `"db": null` keeps its journal, while the skills read `null` as no journal.
- `_journal/settings.py:40` (LOW 75): deferred, older than this change: the value part of
  a text line prints a control character as it is.
