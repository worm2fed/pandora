---
type: worklog
title: "Worklog: A proving command runs alone"
created: 2026-12-07
updated: 2026-12-07
tags:
  - worklog
  - shipgate
status: built
issue: "#131 (shipgate); tracked in #37"
related:
  - "../adr/0033-a-verify-run-names-its-commands-and-the-journal-records-what-it-saw.md"
  - "../adr/0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md"
  - "./worker-citation.worklog.md"
---

# Worklog: A proving command runs alone

> A scoped text change, shipgate 0.52.2. No PRD and no ADR of its own. The flow skipped
> explore, clarify and design: the scope is four sentences in one section of
> `skills/verify/SKILL.md` and a version bump, and the issue names each sentence.

## Scope

Four points in the citing rules of `verify` (**Record the evidence**):

1. **A proving command runs alone.** One Bash call per proving command, also where other
   instructions say to batch commands into one call. A batched call ends with the exit code
   of its last command, so the run log holds no exit code for a gate inside it.
2. **The citing sentence.** "Copy `cmd` character for character … the same flags, pipes and
   redirects" invited a citation of a whole compound call. The new sentence says that the
   cited text is the whole call that ran the proving command alone. The `pipefail` sentence
   merges into point 1 (review round 1): a proving command runs alone and unpiped, and the
   pipe sentence is the reason. The `set -o pipefail;` form is gone, so "alone" has one
   meaning, and it is the meaning of rule 8 of the worker discipline in `model-tiers`.
3. **The append follows the run.** Append after the run has returned, in a later message.
4. **The notice stays visible.** Do not pipe or redirect the append's output.

Evidence (a production project, since 2026-11-26): 84 of 118 `verify-run` rows are stored
not observed. 46 of them cite a gate that ran inside a batched call. 5 rows (7 in this
repository) append before the cited run started. 32 of the 84 appends piped or redirected
their own output, so the notice never reached the model.

Not in scope, held for the December gate review (#42): the code fix for a compound cited
call that matches with the exit code of its last stage, any gate that reads `observed`, a
strip of `cd <dir>; `.

## Other texts

The anchor phrases of the four rules appear only in `verify`. `implement`, `model-tiers`
(rule 8 of the worker discipline: "run it alone, unpiped and in the foreground"), `review`,
`structured-debug`, the README and the glossary point at `verify` or agree with it, so none
changes. The two append examples in `verify` cite `yarn test` alone, with its output in the
`tail` key, so they agree with the new sentences.

## How it is judged

No paid eval. The next real flows on Opus and on Fable judge it: the observed share of
`verify-run` rows per release, from the journals.

## Build Plan

- [x] T001 — Prose pins for the four sentences in `tests/test_prose.py`, red before the edit.
- [x] T002 — The four sentences in `skills/verify/SKILL.md`, within the size limit.
- [x] T003 — Version 0.52.2 in both manifests, and the CHANGELOG entry.

## What changed

- A proving command runs alone and unpiped, in its own Bash call, even where other instructions say to batch commands.
- The cited `cmd` is the whole Bash call that ran the proving command alone, and nothing from another call.
- The `verify-run` append goes in a later message, after the run has returned.
- The append's output stays unpiped, so the `not observed:` lines reach the session.

## Review round 1

Workflow review, 4 lenses (correctness, conventions and design, simplicity and security,
shape), `verify: high-only`. Counts: 23 found, 20 after dedupe, 5 candidates, 0 refuters,
5 survivors, 0 killed, 15 below the floor. Fixed in this round:

- F1 MEDIUM `skills/verify/SKILL.md:129` — "Run alone" and the `pipefail` bullet defined "alone" two ways; the bullets merge, a proving command runs alone and unpiped, and the `set -o pipefail;` form is gone.
- F2 MEDIUM `skills/model-tiers/SKILL.md:123` — Rule 8 says "alone, unpiped" and `verify` allowed a `pipefail` pipe; closed by F1, rule 8 keeps its words.
- F3 LOW `skills/verify/SKILL.md:157` — The not-observed bullet restated the run-alone rule in other words; it now says "Run the proving command again, alone and in the foreground".
- F4 LOW `skills/verify/SKILL.md:140` — "The command that proves the claim" was a second term for the proving command; the sentence is gone with F1.
- F5 LOW `skills/verify/SKILL.md:131` — "So no gate inside it can be observed" was wrong for a batched call cited whole, which is stored observed; the reason now says that the run log holds no exit code for a gate inside the call.
- F6 LOW `skills/verify/SKILL.md:134` — The `cd <dir> && ` sentence was an exception to "the whole call" that did not say so; it now starts "The one exception".
- F7 LOW `skills/verify/SKILL.md:159` — "A pipe or a redirect hides these lines" overstated it (`tee`); it now says "so that you see these lines".
- F8 LOW `CHANGELOG.md:8` — "Four sentences" did not match the diff; the entry now says four rules.
- F9 LOW `prd/verify-proving-run.worklog.md:9` — The status said building with every task ticked; it is now built.

### Rejected findings

- `skills/verify/SKILL.md:130` (MEDIUM 50): "Batch" for a Bash call that holds several commands clashes with `append --batch`; the word echoes the instructions the rule overrides, so the reader knows them, and `append --batch` is one call.
- `skills/verify/SKILL.md:144` (LOW 45): The append rule leaves out that the session cannot know the exit code before the run returns; the race is the cause the journals show, and one reason is enough.
- `skills/verify/SKILL.md:159` (LOW 55): The no-pipe rule of the append sits in the notice bullet, not beside the timing rule; the notice bullet is where the reader learns what the lines are.
- `tests/test_prose.py:1075` (LOW 35): The order asserts pin the bullet layout; the order is part of the rule (run, cite, then append).
- `scripts/_journal/runs.py:243` (LOW 50): The notice says "a pipe or a chained command left out", which differed from the `pipefail` form; F1 removes the form, so the texts agree.
