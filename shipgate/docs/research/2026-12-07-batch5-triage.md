---
title: batch 5 triage of the harness epic — build, merge, shrink or close, with the data
date: 2026-12-07
status: research note — prepared the user's decision on #37 of 2026-12-07; the answers are in Decisions (2026-12-07)
sources:
  - "#37 and its batch 5 children #29, #30, #32, #33, #34, #35, #36, with their comments"
  - "the open follow-ups of #37: #42, #48, #54, #58, #62, #67, #71, #74, #79, #85, #106, #107, #110"
  - shipgate/docs/research/2026-11-15-agent-harness-audit.md
  - shipgate/docs/research/2026-11-25-eval-suite-audit.md
  - shipgate/evals/README.md, shipgate/evals/sets.json, shipgate/evals/baseline.json
  - this repository's flow journal, read-only
  - shipgate/CHANGELOG.md (0.37.0 to 0.52.0), ADR 0023, ADR 0028, ADR 0031, ADR 0037, ADR 0041
  - the capture and report notes of each stream since 0.45.0 (kept outside the repo)
---

# Batch 5 triage of #37

## Result

| Issue | Recommendation | The deciding count |
| --- | --- | --- |
| #29 worker dispatch | SHRINK to the worker's run-citation rule and the `model-tiers` size decision; build now | 3 worker `verify-run` rows stored not observed from 2026-11-26 to 2026-12-04; ADR 0041 and `test_prose.py` hold `model-tiers` exempt "until #29" |
| #30 worker git hook | MERGE into the December gate review, shrunk to one rule for every caller | 0 worker git incidents on record; the 2 incidents on record were the orchestrator's, the last on 2026-10-19 |
| #32 skill diet | CLOSE as done; drop C6 and park case 47 | descriptions 5,068 characters in total (about 12,000 at the audit); 9 of 12 bodies within 18,000 characters, 3 held by the size test |
| #33 review loop | SHRINK: the round budget moves into #42; close the rest unbuilt | 0 of 22 review cycles since 0.45.0 passed two rounds; 0 `review-feedback` events since 0.37.0 |
| #34 journal ergonomics | CLOSE UNBUILT (the user holds the close for production counts) | 0 forced events in 6,063; 0 integration-branch streams; no sign of a half-written batch |
| #35 retro | CLOSE UNBUILT; the definition-of-done retro runs as an analysis session (the user holds the close for production counts) | 3 of the 4 retro measures are one query each today |
| #36 explore Workflow | CLOSE UNBUILT | 0 explore Workflow runs since 0.37.0; 2 non-code lenses since 2026-11-25, both worked around with an Agent |

Recommended order of what stays to build:

1. Now: #29, shrunk. One small text change, no hook, no paid eval.
2. At the December gate review (about 2026-12-22): #30, shrunk, beside #54, #58 and #48,
   which change the same hook file; #33's round budget inside #42.
3. Nothing else from batch 5.

The follow-up bar (Part 2) passes 1 of 28 rows: the HUD prints the verdict count as the
round. The 10 follow-up deliverables of 0.45.0 to 0.51.0 listed 17 new follow-up items,
1.7 each. With 0.52.0: 22 items from 11 deliverables, 2.0 each.

No batch 5 item stops follow-ups at their source (Part 3). The source is review: 11 of the
22 new items come from it, and its `deferred` findings (76 since 0.37.0) are the largest
store of candidates. The bar stops them: 13 of the 22 would not pass it.

## Decisions (2026-12-07)

The user answered the triage in one dialog. Each answer is a `gate-decision` on this note's
stream.

1. **Closes.** #32 closes as done and #36 closes unbuilt, now. #34 and #35 stay open. The
   note still recommends both closes, but their counts come from this repository's journal
   only. The user holds each close until a counts-only script has run on a production
   journal. The script prints no stream name, no path and no text from any row, and it
   names the threshold that would keep each issue open.
2. **Shrinks.** All three are accepted. #29, shrunk to the run-citation rule and the
   `model-tiers` size decision, is built now: one small text change, no hook, judged on the
   next real flows of both session models. It shipped the same day as 0.52.1 (PR #127),
   and `model-tiers` keeps its size exemption for good. #30, shrunk to the every-caller
   rule, and #33's round budget, inside #42, wait for the December gate review.
3. **Follow-ups.** The bar and the table of Part 2 are accepted, and the bar goes into the
   plan of #37. #62 and #107 close with their reasons: #62's F67 (a file created after the
   close-out's check is removed with the worktree) moves to the wait list, and #107
   reopens when Claude Code auto-allows a lock-free form. The HUD round row is built with a
   shipgate-hud release.
4. **This note** goes in as a docs change after one review. Case 47 moves to `parked` in
   the same change. The `ablation-32` set held only case 47, so the set goes too.

The count of open follow-up entries in #37 on 2026-12-07 is 14: 13 issues and the line with
no issue.

## Method

- **The journal.** This repository's journal, opened read-only (`mode=ro`): 6,063 events,
  2026-08-20 to 2026-12-07, 3 of them this session's. Unless a line says otherwise, a count
  covers the events since 0.37.0 (2026-11-26): 23 streams, 46 sessions. "Since 0.45.0"
  means the events since 2026-11-30, the day 0.45.0 shipped.
- **Commands.** `journal.py stats --since 2026-11-26`, and SQL over `events` with
  `json_extract`. A review cycle is the run of non-builtin `review-verdict` events up to and
  including a `ready`. A run with no `ready` yet is an open run, counted apart. The
  builtin `/security-review` verdict (`security_review.kind: builtin`) is left out of
  cycles.
- **Tree.** Every file and line reference points at main at commit ad2862c (shipgate
  0.52.0), the tree the counts were taken on.
- **Issues.** `gh issue view` and `gh issue list --state all` for every issue from #19 to
  #124. A follow-up's origin step comes from its own Source line or first paragraph.
- **Unfiled follow-ups.** The "Follow-ups" or "Open" sections of the capture and report
  notes of each stream since 0.45.0, kept outside the repo by the lead.
- **Sizes.** `wc` on each `SKILL.md`, and the `description:` front matter measured in
  characters with whitespace folded.
- **Not re-measured.** The audit of 2026-11-15 counted seven journals and 148 main-session
  transcripts, most of them from production projects. This session read neither the
  transcripts nor another project's journal. So the audit's transcript numbers (worker
  tokens, append failure rate, repeated asks) stand as they were, and each row below says
  which numbers are new.
- **Cost.** 0 USD: no eval run, no probe. Costs below come from the measured cost table in
  `shipgate/evals/README.md` (USD for one batch of 3 runs, agent and judge).

## Part 1: the batch 5 table

### #29 — worker dispatch follows the session tier, with a shipped worker agent

- **Problem.** On an Opus session the worker runs on the same tier, so dispatch saves no
  cost; no worker agent ships, and no dispatch has a turn budget. Evidence in the issue
  (audit, seven journals and 148 transcripts): 466 workers hold 74% of subagent tokens; 536
  of 686 dispatches pass `opus`. A comment from #81 adds that a worker's compound proving
  command cannot be cited, so its `verify-run` is stored not observed.
- **Data today.**
  - Worker dispatch in this journal since 2026-11-20: 7 streams named workers (#22, the
    three #60 streams, #26 with workers A to G, #27, #28), and since 0.45.0 only #113.
  - 6 streams decided at a gate to build inline and named the reason: the same tier, a
    brief that would cost more than the change, files that parallel workers would share,
    or a generated move (#40, #52, #31, #61, #19-43-45, #81).
  - `model-tiers` already says it (`skills/model-tiers/SKILL.md:65-67`, in the text since
    the 0.7.0 fork): "A session on Opus dispatches workers on Opus … Apply it when the task
    splits well, and skip it when it doesn't."
  - 3 `verify-run` rows that cite worker runs were stored not observed, from 2026-11-26 to
    2026-12-04. #81's analysis found one: a worker's compound command cited as plain ones.
    A #113 row carries `unobserved: unmatched`; the orchestrator ran the commands again to
    get them observed. A #28 row carries no cause: it predates 0.48.2.
  - The worker token share cannot be re-measured here (transcripts).
- **Covered by later work.** 0.38.1 (#81) logs each run per session; 0.48.2 (#104) stores
  why a run was not observed. Left: proposals 2 to 5 of the issue, and the citation rule.
- **Build cost.** The orchestrator's half of the citation rule is in the text since 0.37.0:
  `implement` (lines 40-42) and `model-tiers` (lines 93-95) say to cite a worker's commands
  character for character. The worker's half is missing: the worker brief of `model-tiers`
  (its rule 8, "Report with evidence") does not say to run each proving command alone,
  unpiped, in the foreground. The shrunk scope is that one sentence and a prose pin. ADR
  0041 holds `model-tiers` (18,446 characters, budget 18,000) exempt "until #29", and
  `tests/test_prose.py:1436` says the same: a close of #29 must amend both (keep the
  exemption for good, or cut 446 characters). No hook. No paid eval: `model-tiers` has no
  case. The full scope (`agents/worker.md`, `maxTurns`, a status at the end, an eval of the
  Opus floor on well-specified tasks) needs the user's design decisions and a new eval
  case.
- **Depends on it.** ADR 0041's amendment and the size test. Nothing in the gate review or
  the definition of done.
- **Recommendation: SHRINK, build now.** The citation rule has 3 measured occurrences since
  2026-11-26, at least 2 with a known cause, and the close needs the `model-tiers` size
  decision anyway. Close proposals 2 to 5 unbuilt: 1 stream since 0.45.0 dispatched
  workers.

### #30 — worker git discipline enforced by a hook

- **Problem.** The worker's git rules (`git add`, `reset`, `stash`, `restore --staged`,
  `checkout -- <path>`, `--no-verify`) are prose in each brief. Evidence in the issue: one
  `git checkout -- <path>` wiped about 300 uncommitted lines; a worker overwrote a shared
  helper script.
- **Data today.**
  - 0 events with a `worker` actor in the journal, ever.
  - 4 events mention a git verb of the list; 2 are incidents. 2026-09-29: a first commit
    swept 51 untracked files in through `git add -A`. 2026-10-19: the orchestrator reverted
    a file with `git checkout` and lost uncommitted worker edits. Both were the
    orchestrator's own commands, not a worker's.
  - 0 git incidents on record since 2026-10-19 (49 days) and 0 since 0.37.0.
  - The issue's subagent rule would have caught neither incident. Its second rule ("during
    implement, deny checkout, restore, stash and reset on a path with uncommitted changes,
    for every caller") would have caught the 2026-10-19 one.
- **Covered by later work.** None in shipgate. The command gate holds a `git commit` with no
  recorded go since 0.28 (#22), which bounds the `git add -A` class at the commit.
- **Build cost.** `hooks/pre_tool_use.py` (1,832 lines, runs on every Bash call in every
  project). A hook-contract change: the full `/security-review` and the release check. The
  "during implement" condition reads the journal's phase on the hot path, which is #48's
  cost question. Design decisions of the user: which verbs, which phases, what the refusal
  says. No paid eval.
- **Depends on it.** The gate review already holds three changes to the same file (#54's
  lexer, #58's push hold, #48's compile cost).
- **Recommendation: MERGE into the December gate review**, as the every-caller rule only.
  One security review covers the four changes to one file. Close the subagent part: no
  worker incident is on record.

### #32 — a diet for skill bodies and descriptions

- **Problem.** Skill bodies passed what a compaction keeps (5,000 tokens a skill), and the
  descriptions cost context in every session. Evidence in the issue: `review` had 587 lines;
  the descriptions totalled about 12,000 characters.
- **Data today.**
  - Descriptions: 5,068 characters over 12 skills, the longest 569 (`route-and-map`); the
    issue's target was about 600 each.
  - Bodies: every `SKILL.md` has at most 412 lines. 9 of 12 are within ADR 0041's 18,000
    characters. Three are over and exempt, each held at its budget by the size test:
    `review` 25,310, `feature` 22,327, `model-tiers` 18,446 (characters, not bytes).
  - Left on the issue: C6 (the re-review's two questions in `review`, about 600
    characters, planned to land with #33) and case 47. Case 47 scores 1.00 on Opus with no
    plugin (bare arm, 0.40.0), and Δ +0.05 on Fable (0.90 against 0.86, 0.38.1).
- **Covered by later work.** 0.39.0, 0.41.0, 0.42.0 and 0.44.0 (the four PRs of #32);
  0.45.0, 0.50.0 and 0.51.0 lowered `review` further (#87, #95, #117).
- **Build cost of the rest.** C6: about 600 characters of `review`, with case 47's ablation
  on both models: about 5 USD (Opus bare 0.57, Fable bare 1.04, Fable with 2.38; the Opus
  with arm is not measured, about 1 USD by case 48).
- **Depends on it.** C6 waits for #33. Case 47 is the only case in the `ablation-32` set.
  ADR 0041's `model-tiers` exemption points at #29, not at #32.
- **Recommendation: CLOSE as done.** Drop C6: 600 characters are 2% of an exempt body that
  the size test already holds. Move case 47 to `parked`: its bare arm leaves no lift to
  show on Opus.

### #33 — the review loop counts its rounds and learns from its misses

- **Problem.** The two-round cap is prose, human review feedback has no entry point, and a
  rejected finding leaves no reason. Evidence in the issue (seven journals): 6 of 98 review
  streams passed the cap; 16 of 54 ready streams later got human feedback; 21% of 965
  findings were rejected.
- **Data today.**
  - Review cycles since 0.37.0: 41, and 1 open run (#32's last verdict is not-ready). 27
    cycles end at their first recorded verdict. 6 passed two rounds, in 3 streams: #28 (4
    and 3 rounds), #28's serial run set (4), #87 (3, 6 and 4). Every one started between
    2026-11-26 and 2026-11-29.
  - Since 0.45.0: 22 cycles, 15 end at their first recorded verdict, 0 passed two rounds.
    In the streams of #98 to #124 the `round` field tops at 3, the builtin pass included.
    Some streams record only their final verdict, so not-ready rounds are under-counted.
  - Dispositions since 0.37.0: 619 keys; 449 `fixed`, 94 `rejected` (15%), 76 `deferred`
    (12%). 0 of the 94 rejections carry a queryable reason: each state is a bare string,
    and the reasons sit in the worklogs' Rejected findings sections.
  - `review-feedback` events: 0 since 0.37.0, 3 ever. This repository has no reviewer
    besides its owner, so the human-findings part has no data source here.
  - Repeated false positives across rounds: not measured (they need a read of every
    worklog's Rejected findings).
- **Covered by later work.** 0.40.0 (#87): a declined shape finding on a pre-existing
  declaration is recorded as `deferred` with its reason (`skills/review/SKILL.md:275`).
  ADR 0037 sets one constraint on #33's enum. 0.44.0 moved the review-feedback cycle into
  `skills/review/references/publish.md`, which is the intake. 0.48.1 (#109) fixed the
  shared disposition key. 0.52.0 (#124) prints the verdict's own round in `position` and
  `handoff`.
- **Build cost.** The round budget: a gate in `_journal/gates.py` (not a hook) or a Stop
  gate check. The rejection reason: the disposition shape in `vocab.py`, the HUD's contract
  test, `review`'s record text and the next brief. A review text change re-measures the
  review cases on both models: about 11 USD on Opus and 19.47 USD on Fable for cases 45,
  46, 70 and 79 (with arm), about 30 USD a round, two rounds likely.
- **Depends on it.** #32's C6 (closed above). #42 already lists "open `fixing` keys at
  session end" as a candidate, which is the round budget's state seen from the Stop gate.
- **Recommendation: SHRINK.** Move the round budget into #42, to decide with a month of
  gate data. Close the reason enum, the human-findings rows and the intake unbuilt: 0 cap
  overruns since 0.45.0, 0 human feedback events since 0.37.0, and the intake exists.

### #34 — journal ergonomics

- **Problem.** `journal.py` errors do not say what was written, a failed batch leaves its
  first lines, and a deviation has no cause a query can read. Evidence in the issue (seven
  journals, transcripts): 5.1% of appends failed; 292 of 350 deviations had no `kind`; 4
  forced `mr-opened`.
- **Data today.**
  - Forced events: 0 of 6,063, ever, of any type (the stamp is `data.forced`). The forced
    `mr-opened` path of the audit ended with #22 (0.28) and #25 (0.35.0).
  - Streams named for the integration branch: 0.
  - Half-written batches: no sign. 40 identical event pairs within 15 minutes: 36 implied
    `phase-entered`, 3 re-appended verdicts, 1 `capture-done`. None follows a failed batch.
  - Deviations since 0.37.0: 69; 11 with no `kind`; the other 58 use 23 distinct strings;
    0 carry a `cause`.
  - Disposition maps since 0.37.0: 218; 25 hold exactly 10 keys and 13 hold 9, and 14 hold
    more than 10. The 1 KB cap limits bytes, not keys, so the maps at 9 to 10 keys only
    suggest that the model splits by hand near the cap. A split costs an append, not a
    wrong record.
  - 13 vocabulary types were never written here; 8 are watcher types. `session-ended` is
    listed as "(hook-written)" and no hook writes it (`_journal/vocab.py:86` is its only
    mention).
  - The append failure rate cannot be re-measured here (transcripts).
- **Covered by later work.** `cli.py:57-58` says "nothing was written" for exit codes 3
  and 4, and `--batch`'s help says the lines before a failure stay written
  (`cli.py:118-119`). 0.48.1 (#109) fixed the shared disposition key. `store.py:103`
  stores the plugin version once per journal.
- **Build cost.** Journal-only except two items: "the publish check ignores the order of
  events inside one batch" changes the approval gate, and "`session-started` stamps
  `plugin_version`" changes the SessionStart hook. No paid eval.
- **Depends on it.** #35 (the `cause` enum feeds a retro).
- **Recommendation: CLOSE UNBUILT.** No item has a wrong result on record since 0.37.0.
  The `session-ended` label is a wrong text; it goes to the wait list of Part 2 with the
  next small fix that touches `vocab.py`. The user holds the close until the counts of a
  production journal confirm these (Decisions, item 1).

### #35 — a retro that turns repeats into skills, rules and cuts

- **Problem.** Nothing reads the journal and transcripts back, so a repeat stays a repeat.
  Evidence in the issue: five repeated asks with no skill (15 to 59 messages each); the
  Stop gate ran 3,171 times and never blocked.
- **Data today.**
  - 3 of the 5 repeated asks have a path now: the merge close-out (#31, 0.30.0, and #102),
    review intake (the review-feedback cycle), the compaction prompt (#23's handoff).
  - The four measures of #37's definition of done, today, from this journal:
    - forced `mr-opened` events: 0 (one query);
    - the share of observed verify runs: 0.86, 257 of 298 recorded (`stats`);
    - user decisions after implement starts: 61 of 98 on work streams (one query of about
      20 lines). 29 of the 61 are spend and close-out decisions, which come after
      implement by nature, so the measure needs a definition of the gates it counts;
    - the median maximum context of a flow session: not in the journal; it needs the
      transcripts or #85's hook measure.
  - Analysis sessions already run by hand: four research notes since 2026-11-15 and this
    one. The eval suite audit is the one that cut (78 cases to 42 harness cases, 19 probes
    and 2 fixture-only; 15 removed).
  - 6 lines in 5 files point at "the #35 retro": `ui-visual-evidence.md` (lines 76 and
    203, SC-011), its worklog (line 440), ADR 0031 (line 172), `eval-measurement.md`
    (line 80), `artifact-graph.worklog.md` (line 630).
- **Covered by later work.** `stats` prints the observed share, deviation kinds, decisions
  by mode and actor, and review rounds. 0.49.0 (#113) added `links uncovered`, the
  experimental read of untraced FR and SC ids.
- **Build cost.** A new skill: trigger probes on both models (0.35 to 0.83 USD a probe on
  Opus, 0.71 to 1.67 on Fable), `stats` extensions, and an opt-in transcript reader. The
  transcript part needs the user's decisions on what is read and kept.
- **Depends on it.** The definition-of-done retro of #37; SC-011 of #26; the pointers
  above.
- **Recommendation: CLOSE UNBUILT.** Run the definition-of-done retro as one analysis
  session, as this triage ran, with the queries of this note and a counts-only transcript
  script on the user's machine for the context measure. Re-point the 6 lines to "the
  definition-of-done retro of #37" with the next change that touches those files. The user
  holds the close until the counts of a production journal confirm these (Decisions,
  item 1).

### #36 — the explore Workflow takes non-code lenses and reports what it dropped

- **Problem.** Every lens runs on `code-explorer`, whose prompt limits Bash; truncation
  goes only to `log()`. Evidence in the issue: one run with five lenses, two explorers
  refused a scripted lens.
- **Data today.**
  - 47 explore phase entries ever, 12 since 0.37.0. 0 of the 12 ran the explore Workflow.
    The others read inline, ran measurement scripts, or used `structured-debug`.
  - 8 explore entries ever name the explore Workflow; the last is #26 on 2026-11-25.
  - 2 cases of the issue's problem since 2026-11-25, both worked around: #26 ran its
    transcript lens through an Agent beside the Workflow (`via: workflow+agent`), and #32
    recorded a `deviation` of kind `explore-path` because its data lens could not run on
    `code-explorer`, and ran an Agent fan with `general-purpose` instead.
  - 0 truncation reports on record.
- **Covered by later work.** 0.41.0 (#32) moved the explore arguments into
  `skills/feature/references/explore-workflow.md`. 0.46.0 (#98) passes the script as a
  scratchpad copy.
- **Build cost.** `explore-workflow.js` (an `agentType` per lens, `truncated`, `capped`),
  the reference file, `code-explorer`'s prompt, node tests. No hook. The Workflow path
  cannot be measured by an eval: the eval sandbox loads no Workflow tool.
- **Depends on it.** Nothing.
- **Recommendation: CLOSE UNBUILT.** 0 Workflow explore runs since 0.37.0, and both
  non-code lenses since 2026-11-25 took an Agent at no visible cost.

### The December gate review and the definition of done

- The gate review (about 2026-12-22) holds #42, #54, #58 and #67; #79 is decided there,
  and #106 is built after it with #58. This note adds #30 (shrunk), #33's round budget
  (into #42), #48 (the same file as #30, #54 and #58), and one count for #58 (Part 2).
- The definition of done of #37 needs every child closed or dropped with a reason, a
  baseline row per session model, and the retro. The baseline holds 41 Opus rows and 42
  Fable rows (versions 0.38.1 to 0.51.0). The closes above change no skill text that a
  case measures, so those rows stay valid. If the user wants fresh rows at the release that
  closes #37, the kept and guard sets cost about 114 USD on the with arm for both models,
  about 165 USD with the bare arm. These are the README's sum row (37.60 Opus, 78.39
  Fable, with arm) less case 47, which this note parks.

## Part 2: the follow-up list

**The bar.** A follow-up is built only when it gives a wrong result or blocks a real flow.
Everything else waits on one list or closes unbuilt.

**Count.** #37 lists 36 follow-up entries: 35 filed issues and one line with no issue. 14
are open on 2026-12-07 (13 issues and that line). The capture and report notes since 0.45.0
list 14 more items that are not filed.

| Follow-up | Passes the bar | Reason | Goes to |
| --- | --- | --- | --- |
| #42 Stop gate retarget | no | A planned decision with data, not a defect | wait: the gate review (as planned), with #33's round budget |
| #48 command gate compile | no | 6.6 ms of a 41.7 ms no-op path; case 3 within its budget | fold into the gate review's change to `pre_tool_use.py`; close if that change does not happen |
| #54 lexer gaps | no | Accepted limits of ADR 0023; no flow passed a hidden run | wait: the gate review (as planned) |
| #58 push hold | no | 19 of 19 PR streams since 0.37.0 recorded the builtin verdict before `mr-opened` | wait: the gate review, with #106 |
| #62 close-out and sweep items | no | 13 deferred review items; 19 streams completed since 0.37.0 and no capture reports a close-out loss | close; F67, the one data-loss path, goes to the wait list |
| #67 planted journal | no | Hardening below the bar of two security reviews | wait: the gate review (as planned) |
| #71 legacy config read | no, dated | A promise of ADR 0028 for 2027-01-23 | wait: the first release after 2027-01-23 |
| #74 confirm batch | no | The 6-of-6 rate is from evals; here 2 of 12 clarify passes since 0.34.1 record 0 risky lines, and 1 sent 3 lines to the lead | wait for production data; `clarify_confirm: off` is the way out |
| #79 HUD observed share | no | A display decision | wait: the gate review (as planned) |
| #85 HUD context line | no | A wish; no flow blocked | wait; the definition-of-done retro decides where the context measure comes from |
| #106 one commit go per build | no | 4 dialogs in 2 hours in a production project, no answer changed the plan: friction, not a block | wait: built after the gate review with #58 (as planned) |
| #107 stale index.lock | no, for the rest | The code half shipped in 0.47.2; a lock-free form in the 5 skill lines adds a permission prompt to every run | close; reopen when Claude Code auto-allows a lock-free form |
| #110 asks that name no tool | no | 8 places found by a survey; 0 observed prose asks there (the 2 observed were the phase start, fixed in 0.48.0) | wait; build a place when a flow shows a prose ask there |
| no issue: Workflow review path eval | no | Cannot be built: the eval sandbox loads no Workflow tool | close |
| #106 design: flaky run-log test | no, for now | 999 of 1,000 rows once in a 3,138-test run, 6 of 6 alone; a lost row would make an honest run unobserved | wait; build if it fails again |
| #106 design: counts script for the gate review | no | Input to an analysis, not a change | fold into the gate review |
| #106 design: `clarify-passed` does not parse the assumptions | no | `digest` reports a bad class later | close |
| #106 design: `handoff` cannot see a proposed amendment | no | T001 and `flow-suspended` hold the state | close |
| #106 design: stale anchor `#amendment-b` | no | One record pointer | fold into #106's build (one `deviation`) |
| #113: a second Traceability form | no | An idea of the spike, past its stop rule | close |
| #113: 1 MEDIUM and 23 LOW deferred findings | no | An experimental command | close; reopen if `links` leaves experimental |
| #117: Workflow `clean` list as free strings | no | Unobserved: no eval runs the Workflow path | wait |
| #117: `decoy-in-clean-list.py` hardening | no | No saved or new trace uses the misread forms | close; do it at the next grader change |
| #124: HUD prints the verdict count as the round | **yes** | Wrong result: the HUD and `digest` show different rounds for one verdict (`shipgate-hud/hooks/views.tsx:1116`) | build: the next shipgate-hud release |
| #124: ResourceWarning in `test_j*` runs | no | The run passes; the cause is unproven | wait |
| #124: the name `_count_or_none` | no | Rejected at round 3 | close |
| #124: the briefed security pass did not run | no, as an item | 9 of 19 PR streams since 0.37.0 record no briefed pass; 5 of them were releases | fold into the gate review with #58 |
| #124: the older journals' predicate | no | No action named | close |

The report of #124 also listed F3 and F8. Both shipped in 0.52.0: `digest --json` names
the field `review_round`, and `_journal/gates.py:286-287` reads the round through
`_count_or_none`.

**Totals.** 1 row passes and is built. 9 rows wait for or fold into the gate review. 7
rows wait on one list (#71 by date), with F67 from #62. 1 row folds into #106's build. 10
rows close.

### What each closed follow-up produced (0.45.0 to 0.52.0)

| Release | Closed follow-up | New follow-up items it listed | Count |
| --- | --- | --- | --- |
| 0.45.0, 0.47.0 | #87 (the shape lens, closed 2026-12-04) | #117 (the shape-text rule and two graders, one item); the script graders F31 and F32 (one item, into #109) | 2 |
| 0.46.0 | #98 | `digest` reads `## What changed` past a `# ` heading (into #109) | 1 |
| 0.47.1 | #102 | — | 0 |
| 0.47.2 | #107, the code half | `digest` prints the verdict count as the round (into #109); two findings share one disposition key (into #109); its own 5 skill lines stay open (not counted) | 2 |
| 0.48.0 | #105 | #110; the brief's "another session" mark (held, not filed) | 2 |
| 0.48.1 | #109 | the verdict's `round` is not documented or declared (into #117) | 1 |
| 0.48.2 | #104 | — | 0 |
| 0.49.0 | #113 | two `CLAUDE.md` rules (into #124); a second Traceability form; 1 MEDIUM and 23 LOW deferred findings | 3 |
| 0.50.0 | #95 | #122; a decoy note (into #117); case 48's scaled-fan bound (not filed) | 3 |
| 0.51.0 | #117 | `position` and `handoff` print a count as the round (into #124); the Workflow `clean` list; the grader hardening | 3 |
| **0.45.0 to 0.51.0** | **10 deliverables in 11 releases** | | **17, 1.7 each** |
| 0.52.0 | #124 with #122 | the HUD round; the ResourceWarning; the `_count_or_none` name; the skipped briefed pass; the older journals' predicate | 5 |
| **0.45.0 to 0.52.0** | **11 deliverables** | | **22, 2.0 each** |

10 of the 17 items of 0.45.0 to 0.51.0 were built in the same eight days, as #109, #117,
#122 and #124. Those builds (0.48.1, 0.51.0, 0.52.0) listed 9 new items: 1, 3 and 5.

## Part 3: why follow-ups multiply

**The rate.** Follow-ups filed and closed per week, from the 35 filed entries of #37:

| Week of | Filed | Closed |
| --- | --- | --- |
| 2026-11-16 | 13 | 1 |
| 2026-11-23 | 9 | 8 |
| 2026-11-30 | 13 | 11 |
| 2026-12-07 (one day) | 0 | 2 |

35 filed and 22 closed in three weeks, against 13 planned children closed in the same time.
The open count stays near 14 because closing and filing run at the same speed: 11 closed
and 13 filed in the week of 2026-11-30.

**The step that produced them.**

| Origin step | The 36 entries of #37 | Of them still open | The 22 items of 0.45.0 to 0.52.0 |
| --- | --- | --- | --- |
| Review, security review included | 6 | 5 | 11 |
| Eval or measurement | 5 | 2 (with the no-issue line) | 5 |
| Real use, here or in a production project | 11 | 2 | 3 (the flow's own tool output) |
| Capture or ledger | 3 | 0 | 2 |
| Build, verify or test run | 3 | 1 | 1 |
| Planned deferral by design | 4 | 3 | 0 |
| The maintainer's request or research | 4 | 1 | 0 |
| Release check | 0 | 0 | 0 |

Read across the rows:

1. **Real use finds the defects that close.** 9 of the 11 real-use follow-ups are closed.
   The two narrow ones, #102 and #104, listed 0 new items each.
2. **Review finds the items that stay open.** 5 of the 6 review-found entries are open, and
   review produced 11 of the 22 new items. The largest store of candidates is the
   `deferred` disposition: 76 since 0.37.0, at least 1 in each of the 11 streams of 0.45.0
   to 0.52.0, 42 in those streams with #87 left out. No step asks whether a deferred
   finding gives a wrong result before the capture lists it.
3. **Eval runs find grader and fixture defects.** 5 of the 22 items (#117's graders,
   #122, case 48's bound, the decoy note, #113's second Traceability form).
4. **One concept leaks across releases.** The verdict's round produced 4 items in 3
   releases: `digest` (0.48.1), the shape and the record text (0.51.0), `position` and
   `handoff` (0.52.0), and the HUD (open). The observed run produced 4: #81 (0.38.1), #104
   (0.48.2), #79 (open) and #29's comment. In both, a field shipped with one reader, and
   each other reader caught up in its own release. 5 of the 9 items of 0.45.0 to 0.52.0
   that pass the bar are the round and the `digest`.
5. **Release checks produce none now.** They found #52 and #55 in batch 2. Since 0.37.0
   no follow-up came from one.

**Which batch 5 item would stop them at the source.** None:

- #33 targets cycles past two rounds (0 since 0.45.0) and rejected findings (94 since
  0.37.0). The reservoir is the deferred findings (76).
- #35 proposes skills, rules and cuts, so as written it adds to the list. The analysis
  notes since 2026-11-15 opened more than they closed: the audit opened 17 issues, the
  research note of 2026-12-04 opened #113, which listed 3 more. The eval suite audit cut,
  because its brief asked it to.
- #34's proposals do not cover a field that its readers learn one release at a time.
- #29, #30, #32 and #36 do not touch the review, capture or eval steps.

What stops them is the bar of Part 2 applied at capture: under it, 13 of the 22 items of
0.45.0 to 0.52.0 would have waited or closed, and 9 would have been built.

## Not measured

- The audit's transcript numbers: worker tokens, the append failure rate, repeated asks.
  They need the transcripts, which this session did not read.
- Repeated false positives across review rounds: they need a read of every worklog's
  Rejected findings.
- Any production project's journal since 0.37.0: #74's and #106's real-use rates come from
  the issues, not from a fresh count.
- Whether the 9 PR streams with no briefed security pass owed one: the skill owes it
  before a release, and 5 of the 9 were releases; the other 4 may not have owed it.

## Sources

- Issues #29, #30, #32, #33, #34, #35, #36, #37, and every issue from #19 to #124, read with
  `gh` on 2026-12-07.
- `shipgate/docs/research/2026-11-15-agent-harness-audit.md` and
  `shipgate/docs/research/2026-11-25-eval-suite-audit.md`.
- `shipgate/evals/README.md` (sets, the cost table, probe costs), `shipgate/evals/sets.json`,
  `shipgate/evals/baseline.json` (case 47; rows per model).
- This repository's journal, read-only: `journal.py stats --since 2026-11-26`, and SQL over
  `events`.
- `shipgate/CHANGELOG.md` 0.37.0 to 0.52.0; ADR 0023 (the accepted lexer limits), ADR
  0028 (the legacy grace date), ADR 0031 (line 172), ADR 0037 (line 140), ADR 0041 (lines
  50 to 55); `shipgate/tests/test_prose.py:1436`.
- `shipgate/skills/*/SKILL.md` sizes; `skills/model-tiers/SKILL.md:65-67`;
  `skills/review/SKILL.md:216-224` and `:275`; `skills/review/references/security-review.md`;
  `scripts/_journal/cli.py:57-58` and `:118-119`, `vocab.py:86`, `store.py:103`,
  `gates.py:286-287`.
- The capture and report notes of the streams of #98 to #124 and #106's design (kept
  outside the repo), for the unfiled follow-ups.
