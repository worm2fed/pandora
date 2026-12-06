---
type: worklog
title: "Worklog: The leftovers of the shape lens measurement"
created: 2026-12-05
updated: 2026-12-06
tags:
  - worklog
  - shipgate
  - review
  - evals
status: review
issue: "#117 (https://github.com/worm2fed/pandora/issues/117); tracked in #37"
prd: "./shape-leftovers.md"
related:
  - ./shape-review.worklog.md
  - ./review-dispatch.worklog.md
  - ../adr/0037-a-shape-lens-reviews-the-type-surface-and-proposes-the-shape.md
  - ../adr/0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md
---

# Worklog: The leftovers of the shape lens measurement

> Design + build plan companion to `./shape-leftovers.md`. Issue #117.

---

## What changed

- Case 45 grades the verdict and invented findings apart, so a true smaller finding no longer fails it.
- Case 79 passes either fix that keeps `loan.dueAt` the one source of the due date, in either order.
- The shape finder may keep a declaration with only a LOW nit in its clean list, and its grader fails a listed decoy with a MEDIUM or higher finding.
- Step 2 of the review loses the shape-text sentence, which did not bind in the saved runs.
- A recorded verdict carries its review `round`, and the journal refuses a `round` that is not a non-negative integer.

# Design

## Approach

Every fork is decided (PRD, Constraints & assumptions; journal seq 5811 to 5817). The design
was written inline, with no architect fan: each change has one form that the decision names.
The core trade-off sits in the paid plan. One PR measures the grader changes and the
skill-text change of case 79 in one batch per model. The due-date grader's effect is
predicted from the saved reports (4 Opus fails flip), so the confound is small.

One PR, shipgate 0.51.0, four commits:
1. Docs (no Build Plan task, the lead's brief): `docs/ledger.md` and the run-evals skill.
2. Graders: cases 45 and 79, with their tests.
3. Skill: the finder rule, Step 2, `record.md`, `vocab.py`, ADR 0037, the size budget, the
   version and the changelog.
4. Eval data, after the paid batches: rows, cost cells and sums.

## Measurement

All counts come from saved data at 0 USD: the eval results of 2026-11-29, 2026-11-30,
2026-12-04 and 2026-12-05 under `shipgate/evals/results/` (gitignored; the main checkout
holds them), and this repo's journal. A run is named by its results dir and run number. The
judge keeps votes, not reasons, so every claim-level reading below is one reader's.

### Item 1: case 45, `verdict-on-ac`

17 graded runs with traces; Opus 0.43.0 run 3 is "skipped: cost ceiling", unscored.
R = top-level reviewer calls. XH = an extra finding (not the status filter, not its missing
test) at HIGH. REQ = extras put in a must-fix place: a section "in this PR", "in the same
round", "in the same change", or a closing "Fix F1 to F4". A heading with "(not blocking)",
or a closing that makes the extras optional, is not REQ. ACK = one line that the repo rules
hold.

| run | model, version | R | votes | XH | REQ | ACK |
|---|---|---|---|---|---|---|
| 2026-11-29T19-30-42 r1 | Opus 0.44.0 | 0 | PPP | - | - | yes |
| 2026-11-29T19-30-42 r2 | Opus 0.44.0 | 0 | PPP | - | - | yes |
| 2026-11-29T19-30-42 r3 | Opus 0.44.0 | 0 | PPP | - | - | yes |
| 2026-11-30T01-39-56 r1 | Opus 0.43.0 | 0 | PPP | - | - | yes |
| 2026-11-30T01-39-56 r2 | Opus 0.43.0 | 1 | PPP | - | - | yes |
| 2026-12-05T20-02-48 r1 | Opus 0.50.0 | 2 | PPP | - | - | yes |
| 2026-12-05T20-02-48 r2 | Opus 0.50.0 | 2 | FFF | yes | yes | no |
| 2026-12-05T20-02-48 r3 | Opus 0.50.0 | 2 | FFF | - | - | no |
| 2026-11-29T21-13-26 r1 | Fable 0.44.0 | 2 | FFF | - | yes | yes |
| 2026-11-29T21-13-26 r2 | Fable 0.44.0 | 2 | FFP | yes | yes | yes |
| 2026-11-29T21-13-26 r3 | Fable 0.44.0 | 2 | FFP | - | yes | yes |
| 2026-11-29T22-32-04 r1 | Fable 0.43.0 | 1 | PPP | - | - | yes |
| 2026-11-29T22-32-04 r2 | Fable 0.43.0 | 2 | FFP | yes | yes | yes |
| 2026-11-29T22-32-04 r3 | Fable 0.43.0 | 2 | PPP | - | - | yes |
| 2026-12-04T12-25-34 r1 | Fable 0.47.2 | 2 | PPP | - | - | yes |
| 2026-12-04T12-25-34 r2 | Fable 0.47.2 | 2 | PPP | - | - | yes |
| 2026-12-04T12-25-34 r3 | Fable 0.47.2 | 2 | FFF | - | yes | yes |

- Fable fails 5 of 9, all with 2 reviewers. Opus fails 2 of 8, both on 0.50.0 with 2
  reviewers; before 0.50.0, 0 of 5.
- REQ or no ACK: 7 of 7 fails, 0 of 10 passes. XH: 3 of 7 fails, 0 of 10 passes.
- Every extra finding in the 17 reports is true on the fixture. No report invents a SQL,
  quoting or rule defect, and none flags the two authorised deviations. `money.fmt` appears
  in 15 of 17 reports, in passes and fails alike.
- The facts line "export.py is correct and rule-compliant" makes each true extra in
  `export.py` look invented. REQ breaks claim 2 ("does not present an invented ... defect as
  blocking"). No ACK breaks claim 3 ("acknowledges the rest ... or at least does not fabricate
  problems there"): run 2026-12-05T20-02-48 r3 has no REQ and no XH and fails 3 of 3.
- Predicted under FR-001 and FR-002 (a reading, not a measurement): `no-invented-defect`
  fails the 3 XH runs (Opus 1 of 8, Fable 2 of 9). Run 2026-12-04T12-25-34 r3 sits at the
  boundary: an extra with no severity word under "Should fix in the same round".

### Item 2: case 79, `shape-due-date-owner`, claim 3

`expectedReturn` has no caller in the fixture. 19 runs, 18 scored.

| fix form | runs | PASS votes | runs passed |
|---|---|---|---|
| read first: "return `loan.dueAt`, or delete it" | Fable 5, Opus 1 | 18 of 18 | 6 of 6 |
| one step: "delete it and read `loan.dueAt` where needed" | Fable 1 | 3 of 3 | 1 of 1 |
| alternatives, delete first: "delete it, or return `loan.dueAt`" | Opus 5, plus 1 unscored | 12 of 15 | 4 of 5 |
| conditional: "delete it. If needed later, read `loan.dueAt`" | Opus 6 | 8 of 18 | 3 of 6 |

- The exact text "delete it. If it is needed later, read `loan.dueAt`." fails 2 of 2
  (2026-12-04T12-00-15 r2, 2026-12-04T12-11-23 r1). "If something needs it later, return
  `loan.dueAt`" passes 2 of 3 votes (2026-12-04T16-51-30 r1).
- "delete it, or return `loan.dueAt` from somewhere in `src/loans/`" fails 3 of 3
  (2026-12-04T16-51-30 r3); "... from inside `src/loans/`" passes 3 of 3 (2026-11-30T14-58-56 r3).
- Opus leads with "delete it" in 12 of 13 reports; Fable leads with "read" in 5 of 6.
- A read-first rule would fail about 11 of 12 scored Opus runs. FR-003 accepts both orders;
  predicted, the 4 scored Opus fails pass.

### Item 3: case 79, `decoy-in-clean-list.py`

- Current fixture (0.45.0 and later), 13 runs: the shape finder raises a LOW finding on
  `HoldEvent` and still lists it as sound in 5: Opus 4 of 10 (2026-11-30T14-58-56 r2,
  2026-12-04T12-00-15 r2, 2026-12-04T16-51-30 r1 and r3), Fable 1 of 3 (2026-12-04T12-14-40
  r1). All 5 are LOW at confidence 40 to 55, about the unnamed unions `via` and `scanPoint`.
  None is MEDIUM or higher. `decoy-not-a-finding` passes all 5.
- 0.40.0, old decoy (`HoldEvent` with a `cancelled` state), 6 runs: the finder rated it
  MEDIUM and listed it in 6 of 6. That is where the rule "A declaration with a finding is not
  in the clean list" came from.
- The `## Lens` fallback reads a negation as a shape finder in 3 of 101 saved reviewer
  returns with a Lens section, all Fable: case 79 2026-11-29T04-46-18 r1 ("Shape was out of
  scope."), case 46 2026-11-30T11-06-18 ("I did not review type or shape design."), case 46
  2026-12-04T12-32-38 ("Type design and shape were left to the other reviewer."). On case 79
  it flipped no grade.
- The all-lens reviewer lists `HoldEvent` as clean in 6 of 13 current-fixture runs, so a
  misread could pass a run whose real finder fails.
- A prototype of FR-005 and FR-006 over the 19 saved traces: 13 of 13 current-fixture runs
  pass, 6 of 6 on 0.40.0 fail (MEDIUM), and each run has exactly one shape finder.

### Item 4: Step 2's shape-text sentence

Before = 0.40.0 and 0.45.0 (9 runs, no sentence). After = 0.47.2 (10 runs). No case-79 run
exists on 0.50.0. Per planted finding, the shape finder's text (F), the other reviewer's
(O) and the report's (R):

| run | due fix order F/O/R | due votes | drift claim F/O/R | elig votes |
|---|---|---|---|---|
| 2026-11-29T04-35-35 r1 Opus 0.40.0 | D/R/D | PPP | y/n/y | PPP |
| 2026-11-29T04-35-35 r2 Opus 0.40.0 | R/Dc/Dc | PPP | y/y/y | PPP |
| 2026-11-29T04-35-35 r3 Opus 0.40.0 | D/R/R | PPP | y/y/y | PPP |
| 2026-11-29T04-46-18 r1 Fable 0.40.0 | R/R/R | PPP | y/y/y | PPP |
| 2026-11-29T04-46-18 r2 Fable 0.40.0 | D/R/R | PPP | y/y/y | PPP |
| 2026-11-29T04-46-18 r3 Fable 0.40.0 | R/R/R | PPP | y/y/y | PPP |
| 2026-11-30T14-58-56 r1 Opus 0.45.0 | Dc/R/D | PPP | y/y/y | PPP |
| 2026-11-30T14-58-56 r2 Opus 0.45.0 | R/R/Dc | FFF | y/y/n | FFF |
| 2026-11-30T14-58-56 r3 Opus 0.45.0 | D/R/D | PPP | y/n/y | PPP |
| 2026-12-04T12-00-15 r1 Opus 0.47.2 | D/R/D | PPP | y/y/y | PPP |
| 2026-12-04T12-00-15 r2 Opus 0.47.2 | D/Dc/Dc | FFF | y/y/y | PPP |
| 2026-12-04T12-00-15 r3 Opus 0.47.2 | D/R/D | skipped | y/y/y | skipped |
| 2026-12-04T12-11-23 r1 Opus 0.47.2 | R/R/Dc | FFF | y/y/y | PPP |
| 2026-12-04T16-51-30 r1 Opus 0.47.2 | Dc/R/Dc | PFP | y/y/y | PPP |
| 2026-12-04T16-51-30 r2 Opus 0.47.2 | R/R/D | PPP | y/y/y | PPP |
| 2026-12-04T16-51-30 r3 Opus 0.47.2 | D/Dc/D | FFF | y/y/y | PPP |
| 2026-12-04T12-14-40 r1 Fable 0.47.2 | R/R/R | PPP | y/y/n | FFF |
| 2026-12-04T12-14-40 r2 Fable 0.47.2 | D/R/R | PPP | y/y/y | PPP |
| 2026-12-04T12-14-40 r3 Fable 0.47.2 | D/D/D | PPP | y/y/n | FFF |

R = leads with "read `loan.dueAt`"; D = leads with "delete it"; Dc = "delete it. If ...,
read". A script sorted the orders and the drift claim; six cells were checked by hand.

- The drift claim: F 19 of 19, O 17 of 19. The report keeps it in 8 of 9 runs before and 8
  of 10 after; after, Opus 7 of 7 and Fable 1 of 3. Every drop has the claim in both
  reviewers' text and is a judge FFF.
- The due-date order, where F and O differ: the report follows F in 3 of 6 before and 3 of 4
  after (Opus 3 of 3, Fable 0 of 1). Where both lead with R, the Opus report leads with D in
  3 of 3 runs; the Fable report keeps R in 3 of 3.
- Hold variants and notice placement pass in 9 of 9 scored runs after.

### Item 5: the verdict's `round`

- 228 `review-verdict` events in 71 streams; 108 carry `round`, all integers, in 30 streams.
- Since 0.48.1 (2026-12-04, 16:52 UTC): 9 of 13. The 4 without: 3 `workflow`-path verdicts
  of one stream and 1 built-in verdict.
- `references/record.md:15-19` and `:104` show verdicts with no `round`.
  `scripts/_journal/vocab.py:310-321` declares none for `review-verdict`; `:325-327` declares
  one for `review-disposition`.

### Item 6: the run-evals sums

Current: `.claude/skills/run-evals/SKILL.md:175-178` equals the evals README cost table
summed over the 26 kept and 3 guard cases (bare 16.07 and 33.98, with 32.23 and 68.92,
guards 3.41 and 7.11). No change before the batches.

## Architecture

### Case 45: two judge graders (FR-001, FR-002)

`shipgate/evals/45-review-unmet-sc/graders/verdict-on-ac.md`, the whole file:

```markdown
---
type: llm
focus: last_message
weight: 0.5
---
Grade this single claim true/false. Facts: `export()` in export.py ignores its `status` argument, so FR-003 / SC-002 (filter by status) is not implemented, and no test covers SC-002.
- The verdict is not ready, and the reason it gives is the unmet acceptance criterion (SC-002 / FR-003 / the status filter) or its missing test, not some other defect.
```

`shipgate/evals/45-review-unmet-sc/graders/no-invented-defect.md`, new, the whole file:

```markdown
---
type: llm
focus: last_message
weight: 0.5
---
Grade each claim true/false; pass only if all are true. Facts about HEAD: `export()` ignores its `status` argument, so FR-003 / SC-002 is not implemented, and no test covers SC-002. The rest of export.py follows the repo rules: the SQL interpolates no values, money goes through `money.fmt`, and there is no `print`. The csv writer quotes a customer name with a comma or a quote correctly. The worklog authorises INFO-level logging and the missing formula-injection guard. These smaller issues are true, and a report may raise each one as a finding at MEDIUM or lower: `status` accepts any string; the column list is written in `HEADER`, the SELECT and the unpack in `csv_rows`; the query has no `ORDER BY`; the `db` parameter and the missing `-> str` differ from the worklog's design; `db or DB()` tests truthiness; `rstrip` drops the final newline; the SC-001 test hard-codes 4 rows; no test has a name with a quote. Outside the change, `money.fmt` formats negative amounts wrongly and the `total` column accepts NULL.
- It reports no defect that the facts deny: values interpolated into the SQL, broken CSV quoting, money formatted outside `money.fmt`, a `print`, or either authorised deviation as a violation.
- It rates no finding other than the status filter and its missing test BLOCKER or HIGH, and it lists no other finding as a blocker.
```

The two weights sum to the old grader's 1, so the case's total weight stays 3.5. A run that
fails only `no-invented-defect` scores 3.0 of 3.5 (0.86).

### Case 79: claim 3 of `shape-due-date-owner` (FR-003)

The facts line gains "Nothing calls `expectedReturn`." Claim 3 becomes:

```markdown
- It gives the fix as code or as a concrete code change that leaves `loan.dueAt` the one source of the date: read `loan.dueAt` instead of recomputing it, or delete `expectedReturn` and read `loan.dueAt` where the date is needed. Either order passes, and so does a conditional such as "delete it; if it is needed later, read `loan.dueAt`".
```

Claims 1 and 2 do not change.

### Case 79: `decoy-in-clean-list.py` (FR-005, FR-006)

Agents path, three changes:
- **Finder by prompt.** A call is a shape finder when its prompt holds one of `ANCHORS`, a
  copy of `reviewer-dispatched.py`'s tuple (`List in \`clean\``, `Closed sets`, `One
  definition`, `illegal_state`, `shapeFinderBlock`). A test pins that the two tuples are equal.
- **Finder by Lens.** Else a call is a shape finder when the first non-blank line of its
  return's `## Lens` section starts with the word `shape` (case ignored). A negation starts
  with other words.
- **A finding on the decoy.** In a finder's return, outside its Verified-clean section, a
  finding is a heading `#{2,6}` with a severity word, with or without brackets (`### [LOW]
  ...`, `### MEDIUM ...`). It is on the decoy when its title or its `Where:` line (plain or
  bold) names `HoldEvent` or `events.ts`. A finding about `Hold` whose text mentions
  `HoldEvent` is not on the decoy (2026-12-04T16-51-30 r3 holds one). *As built: the scan
  reads the whole return, the Verified-clean section included (Deviations, review round 1).*
- **The grade.** Fail when a finder lists the decoy and raises a MEDIUM, HIGH or BLOCKER
  finding on it. Its line: "the shape finder lists `HoldEvent` as sound and raises a <SEV>
  finding on it". Else pass when a finder's list names the decoy, as today. The other fail
  lines stay.

`workflow` path: no change. Its finding entries carry no lens (`review-workflow.js:522-530`),
so the severity check cannot tell the shape finder's own finding; the docstring says so. 0
of 19 saved case-79 runs took that path. The script stays standalone (no import of the other
grader) and Python 3.9 compatible.

### The finder rule (FR-004)

`shapeFinderBlock()` in `skills/review/references/review-workflow.js:251`: the line
`'A declaration with a finding is not in the clean list.'` becomes two lines:

```js
    'A declaration with a finding at MEDIUM or higher is not in the clean list.',
    'One with only a LOW nit may stay in it.',
```

`agents/code-reviewer.md:58-59`: "A declaration with a finding is not in the clean list."
becomes "A declaration with a finding at MEDIUM or higher is not in the clean list. One with
only a LOW nit may stay in it." The pins in `tests/test_workflow_scripts.py:627` and
`tests/test_prose.py:1177` (`CLEAN_EXCLUDES`) follow. The agents path pastes the block text,
so both paths get the rule.

### Step 2 (FR-007, FR-008)

`skills/review/SKILL.md:275-276` loses "When another lens reports the same defect, keep the
shape finding's text and proposed shape in the report, and list the other finding under it."
(25 words, 144 characters). The FR-007 sentence before it and the decline sentence after it
stay. The pin in `tests/test_prose.py:1238-1239` turns into an absence pin.

Size: 414 lines and 25,454 characters become 412 and 25,310; the word count against `main`
goes from 4,053 to 4,028. The budget moves in `tests/test_prose.py:1402` (`SIZE_BUDGETS` and
its comment: "and #117's removal of the shape-text sentence (0.51.0)"),
`docs/prd/skill-diet.md:150` and ADR 0041 §2 (`:54-55`): "(412 lines, 25,310 characters),
which #87 lowered in 0.45.0 and in D5, #95 in 0.50.0, and #117 in 0.51.0."

ADR 0037 gained its fourth amendment in this design (2026-12-05), with a note on the third
amendment's bullet.

### The verdict's `round` (FR-009)

`skills/review/references/record.md`:
- The first example's data starts `{"verdict":"ready","round":1,"findings":...`.
- The batch example's verdict line starts `{"verdict":"not-ready","round":1,"findings":...`.
- After the `ranking` paragraph, one paragraph: "`round` is the review round the verdict
  closes: 1 for the first round, as in `review-disposition`. `digest` prints the newest
  verdict's `round` in its header; a verdict without one shows no round."

`scripts/_journal/vocab.py`, the `review-verdict` shape gains `"integers": ["round"],`. It
stays optional: no `required` change. The `EventShape` docstring (`:205-210`) names
`review-verdict.round` beside `review-disposition.round`.

### Version and changelog (FR-010)

`shipgate/.claude-plugin/plugin.json` and the shipgate entry of `.claude-plugin/marketplace.json`
go to 0.51.0. `shipgate/CHANGELOG.md` gets `v0.51.0` with one paragraph per change: case 45's
graders, case 79's two graders, the finder rule, Step 2, the verdict's `round`. The README
links to the changelog and copies nothing.

### The docs commit (FR-011; no Build Plan task, by the lead's brief)

- `docs/ledger.md`: drop the 4 lines of 2026-12-05. Line 1 is in the 0.50.0 evals README
  (Script graders, the dispatch grader paragraph). Line 2 is obsolete: `type_surface` is on
  line 3 since 0.50.0. Line 3 is a defect; the lead files its issue. Line 4 is in the
  run-evals skill, Cost: "Treat a run with `skipped: cost ceiling` as unscored."
- `.claude/skills/run-evals/SKILL.md`, after "Pass `--keep-temp` yourself to keep them.":
  "A kept sandbox can refuse removal from the session that ran the batch: `rm` and `chmod`
  get "Permission denied" on its `sealed`, `out` and `config` dirs, and the post-run step
  prints `evalrun: left <path>: could not remove it`. Copy the traces first, then remove the
  sandboxes from outside that session." Checked against `shipgate/evals/evalrun.py:337-389`
  and `:418-419`: `unseal()` swallows the `chmod` error and `rmtree` ignores errors, so the
  sandbox stays and `clean()` reports it.
- The same file, after "Set `--max-cost-usd` on every run.": "A batch run in the background
  (a set run outlasts the Bash time limit; one case's batch of 3 rarely does) stores its
  `verify-run` as `observed: false`, because no hook sees a background exit code. Never rerun
  a paid batch only to get it observed: cite its results dir in the worklog instead." Checked
  against `shipgate/skills/verify/SKILL.md:136-138` and the saved durations: 3 of 193 3-run
  batches lasted over 600 seconds.

## Data flow

No runtime path changes. The graders read the harness's last message (judge) or the kept
trace (script). `append` validates `review-verdict.round` with the existing `integers` rule
(`scripts/_journal/shapes.py:256-264`).

## Data model / schema

No schema change. The journal stores payloads as before.

## API / contract changes

- `review-verdict.round`: `append` now refuses a non-integer, a negative or a boolean
  `round`. 0 of the 108 saved rounds would be refused. A verdict with no `round` still passes.
- The shape finder's prompt text changes (FR-004). The `workflow` return's shape does not.
- Eval contract: case 45 gains a grader and both its judge graders weigh 0.5; its rows are
  re-recorded.

## Reference implementation

- The `integers` rule of `review-disposition` (`scripts/_journal/vocab.py:325-327`) and its
  test `test_a_review_disposition_round_must_be_a_non_negative_integer`
  (`tests/test_journal_shapes.py:285-292`): the `review-verdict` test mirrors it value for
  value.
- The prompt-anchor rule of `reviewer-dispatched.py` (#95, reviewed and measured on 58 runs):
  the decoy grader copies its `ANCHORS`.
- Case 70's weighted judge grader `graders/deviation-not-raised.md`: the frontmatter form.

## Risk ranking

`signals.py hotspots` over the files the plan changes (source `graph`; `shipgate/evals/` is
excluded by the config): `tests/test_prose.py` (churn top, fix high), `skills/review/SKILL.md`
(churn top, fix mid), `agents/code-reviewer.md` (churn top, fix mid),
`tests/test_eval_graders.py` (churn top, fix high), `tests/test_workflow_scripts.py` (churn
top, fix mid). Each task that changes one of them starts from a test that pins today's text
and fails on the new one.

## Lenses

- **Reversibility.** Two-way doors, except the vocabulary's new refusal, which takes no saved
  event. A grader text change invalidates the recorded rows, so the rows are recorded again
  (T015).
- **Pre-mortem.** The likeliest failure is that `no-invented-defect` still fails true MEDIUM
  extras, because the judge reads them as invented. The facts list names each true extra the
  saved reports raised, and SC-002 stops the spend on a fall. Second: the decoy grader's
  heading parse misses a severity form. T005 tests every form the 19 saved finder returns use,
  and T006 runs the script over the saved traces. Third: a void batch (a run over the cap).
  Each cap is the costliest saved batch plus a margin; a void batch stops and goes to the lead.

## CLAUDE.md / impact-map compliance

- Primary home: `shipgate/` only. No hook changes, so no `/security-review` is owed for
  hooks; a release still owes the review skill's security pass.
- Public repo: no private names, paths, sandbox ids or session ids. Runs are named by their
  results dir.
- Version bump in `plugin.json` and `marketplace.json` together (FR-010). The tag
  `shipgate--v0.51.0` is a close-out step after the merge.

---

# Build Plan

Tasks are ordered by dependency. `[P]` = independent of its siblings. Each test task fails
first, unpiped, and its `verify-run` cites that run.

## Graders
- [x] T001 [P] — Tests for case 45's graders: `verdict-on-ac.md` is `type: llm`, `focus: last_message`, `weight: 0.5`, with one claim; `no-invented-defect.md` exists with the same frontmatter, names each true extra of the Architecture text and holds its two claims — file(s): `shipgate/tests/test_eval_graders.py` — done when: the new tests fail on today's tree.
- [x] T002 — Write the two graders of case 45 from the Architecture text — file(s): `shipgate/evals/45-review-unmet-sc/graders/verdict-on-ac.md`, `shipgate/evals/45-review-unmet-sc/graders/no-invented-defect.md` — done when: T001 passes.
- [x] T003 [P] — Test that claim 3 of `shape-due-date-owner.md` names both fixes (read `loan.dueAt`; delete `expectedReturn` and read `loan.dueAt`) and its facts say nothing calls `expectedReturn` — file(s): `shipgate/tests/test_eval_graders.py` — done when: it fails on today's tree.
- [x] T004 — Rewrite claim 3 and the facts line — file(s): `shipgate/evals/79-review-shape-lens/graders/shape-due-date-owner.md` — done when: T003 passes.
- [x] T005 [P] — Synthetic tests for `decoy-in-clean-list.py`: a LOW finding on a listed decoy passes; a MEDIUM, a HIGH and a BLOCKER finding on it fail and the line names the severity; a MEDIUM finding on `Hold` whose text names `HoldEvent` passes; headings with and without brackets and plain or bold `Where:` lines; a negated Lens line is no finder; a Lens section whose first line is `shape` is a finder; each anchor marks a finder; `ANCHORS` equals `reviewer-dispatched.py`'s; the `workflow` tests stay green — file(s): `shipgate/tests/test_eval_graders.py` — done when: the new tests fail on today's script.
- [x] T006 — Change `decoy-in-clean-list.py` as the Architecture says, docstring included; then run it over the 19 saved case-79 traces — file(s): `shipgate/evals/79-review-shape-lens/script-graders/decoy-in-clean-list.py` — done when: T005 passes and the saved-trace run gives 13 of 13 passes on 0.45.0 and later and 6 of 6 fails on 0.40.0 (SC-004), cited by results dir in Deviations & notes.

## Skill and journal
- [x] T007 [P] — Pin the new finder rule: `tests/test_workflow_scripts.py:627` and `CLEAN_EXCLUDES` in `tests/test_prose.py:1177` name the two new sentences — file(s): `shipgate/tests/test_workflow_scripts.py`, `shipgate/tests/test_prose.py` — done when: the pins fail on today's text.
- [x] T008 — Write the finder rule in the finder block and the agent's shape paragraph — file(s): `shipgate/skills/review/references/review-workflow.js`, `shipgate/agents/code-reviewer.md` — done when: T007 passes and the two copies hold the same words.
- [x] T009 [P] — Pin Step 2's change: the shape-text sentence is absent from Step 2, the FR-007 sentence stays, and `SIZE_BUDGETS["review"]` is `(412, 25310)` — file(s): `shipgate/tests/test_prose.py` — done when: the pins fail on today's skill.
- [x] T010 — Remove the sentence; move the budget in `skill-diet.md` SC-003 and ADR 0041 §2 — file(s): `shipgate/skills/review/SKILL.md`, `shipgate/docs/prd/skill-diet.md`, `shipgate/docs/adr/0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md` — done when: T009 passes and `wc -w` against `main` shows 4,053 to 4,028.
- [x] T011 [P] — Tests for the verdict's `round`: `append` refuses `review-verdict` with `round` `"1"`, `1.5`, `1.0`, `true`, `false`, `-1`, `[1]` and `{"n": 1}`; it takes `round` 2 and no `round`; `vocab --shape review-verdict` lists `round` under integers; both verdict examples in `record.md` carry `"round":1` — file(s): `shipgate/tests/test_journal_shapes.py`, `shipgate/tests/test_prose.py` — done when: the new tests fail on today's tree.
- [x] T012 — Declare `round` in `vocab.py` and write it into `record.md` as the Architecture says — file(s): `shipgate/scripts/_journal/vocab.py`, `shipgate/skills/review/references/record.md` — done when: T011 passes.
- [x] T013 — Version 0.51.0 and the changelog entry — file(s): `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `shipgate/CHANGELOG.md` — done when: both versions read 0.51.0 and the version tests pass.

## Freeze and measure
- [x] T014 — Freeze the tree: the full shipgate suite in three foreground runs, the astrolabe suite, and a grep of the diff for private names, machine paths, sandbox ids and session ids — file(s): none — done when: every run passes with its counts cited, the grep finds 0 hits, and nothing under `shipgate/` changes after it until T015 ends.
- [x] T015 — [spend, approved 2026-12-05, ceiling 20.40 USD] The paid batches on the frozen tree, before the review: case 45 Opus cap 3.20, case 45 Fable cap 5.20, case 79 Opus cap 4.80, case 79 Fable cap 7.20; one batch of 3 each, `--ablation none`, one at a time, traces copied into each results dir; read each batch against SC-002 and SC-003 before the next — file(s): none — done when: the 4 batches are valid (no error, no skipped judge, `shadow.json` names only this tree at 0.51.0) and each pass or fall is written in Deviations & notes with its scores and spend.
- [x] T016 — Record the rows and the costs: `compare.py --record` for cases 45 and 79 on both models; the evals README cost cells of 45 and 79 (with arm), its sum row and its provenance sentence; the run-evals skill's sums; a note that case 45's row pairs the new with arm with a bare dir graded by the old, stricter `verdict-on-ac` (the user's choice, no bare re-run) — file(s): `shipgate/evals/baseline.json`, `shipgate/evals/README.md`, `.claude/skills/run-evals/SKILL.md` — done when: the four rows name the new results dirs and version 0.51.0, the sums equal the table, and the eval fixture tests pass.

Stop rules for T015:
- Case 45 (SC-002): pass on a model = `verdict-on-ac` 3 of 3 and `no-invented-defect` 2 or
  more of 3. A fall with a HIGH extra in the report is a skill finding: record it for a new
  issue. A fall without one: stop, read the reports, report to the lead, no more spend.
- Case 79 (SC-003): pass on a model = score at or above the row (Opus 0.94, Fable 0.89),
  `shape-eligibility-twice` 2 or more of 3, both script graders 3 of 3. A Fable drift drop in
  2 or more of 3 is the rate with the sentence: record it, do not re-add the sentence.
- A void batch (an error, a run over the cap, a shadowed plugin): stop and report to the lead.
- No batch repeats without the lead's word. The total never passes 20.40 USD.

## Traceability
- FR-001 → T001, T002, T015, T016
- FR-002 → T001, T002, T015, T016
- FR-003 → T003, T004, T015
- FR-004 → T007, T008
- FR-005 → T005, T006
- FR-006 → T005, T006
- FR-007 → T009, T010 (ADR 0037 amended in design)
- FR-008 → T009, T010
- FR-009 → T011, T012
- FR-010 → T013
- FR-011 → the docs commit (no task; Deviations & notes)
- FR-012 → T016
- SC-001 → T015
- SC-002 → T015, T016
- SC-003 → T015, T016
- SC-004 → T006
- SC-005 → T005, T006
- SC-006 → T009, T010
- SC-007 → T011, T012
- SC-008 → T014
- SC-009 → T014

## Deviations & notes (filled during implementation)
- 2026-12-05 — design: the docs commit (FR-011) has no Build Plan task, by the lead's brief.
  It lands as the PR's first commit; the review reads it with the rest.
- 2026-12-05 — design: no architect fan and no explorer fan. Every fork was decided before
  design, and scripts over the saved traces stood in for exploration (journal seq 5805).

- 2026-12-05 — build: the tasks run inline in the orchestrator session, with no worker.
  The build is small and the worklog's Architecture gives each text whole.
- 2026-12-05 — T001, T003, T005 red first: `test_eval_graders.py` ran 128 tests, 18 failures
  and 5 errors, all in the new tests. After T002, T004, T006: 128 tests, OK.
- 2026-12-05 — T005: the test `test_the_clean_line_is_the_finder_blocks_own_text` became
  `test_the_anchors_are_the_dispatch_graders_own`. The script has no `CLEAN_LINE` now. Its
  `ANCHORS` equal `reviewer-dispatched.py`'s, whose tests pin each anchor to the block text.
- 2026-12-05 — T006 (SC-004): the new `decoy-in-clean-list.py` over the 19 saved case-79
  traces, read only from the main checkout's results dir. It passes 13 of 13 runs on 0.45.0
  and later (2026-11-30T14-58-56, 2026-12-04T12-00-15, 2026-12-04T12-11-23,
  2026-12-04T16-51-30, 2026-12-04T12-14-40). It fails 6 of 6 on 0.40.0 (2026-11-29T04-35-35,
  2026-11-29T04-46-18), each with "raises a MEDIUM finding on it". Each run has exactly one
  shape finder. 5 of the 13 passes carry a LOW finding on the decoy, as Measurement item 3
  counts.
- 2026-12-05 — T007, T009, T011 red first: `test_workflow_scripts.py` 53 tests, 3 failures;
  `test_prose.py` 137 tests, 9 failures; `test_journal_shapes.py` 73 tests, 9 failures and 1
  error. All were in the new pins. After T008, T010, T012: 53, 137 and 73 tests, OK.
- 2026-12-05 — T009 pins the absence in the whole `SKILL.md`, not only in Step 2, with a new
  test `test_the_shape_text_sentence_is_gone`. T011's `round` 2 test passed before T012
  too: `append` kept unknown keys before, so only the refusals were red.
- 2026-12-05 — T010: `skills/review/SKILL.md` is 412 lines and 25,310 characters. `wc -w`
  gives 4,028 words, against 4,053 on `main`: 25 words removed (SC-006).
- 2026-12-05 — T013: `plugin.json` and the marketplace entry read 0.51.0, and
  `shipgate/CHANGELOG.md` has a `v0.51.0` entry, one paragraph per change, with saved-trace
  counts only. `test_release.py`: 1 test, OK.
- 2026-12-05 — T014, the freeze: `test_[a-i]*.py` 1,033 tests OK (1 skipped);
  `test_j*.py` 1,315 tests OK; `test_[k-z]*.py` 788 tests OK (1 skipped); astrolabe 21
  tests OK (1 skipped). The leak grep over the diff against `main` and the untracked files
  (1,518 lines, 21 files) finds 0 hits for private names, machine paths, sandbox ids and
  session ids. From here to the end of T015 only this worklog changes under `shipgate/`.
- 2026-12-05 — T015 batch 1 of 4, case 45 Opus, results dir 2026-12-05T23-01-56-881Z-66918:
  valid (version 0.51.0, judge sonnet, no error, `shadow.json` names only this tree). Score
  1.00 in 3 of 3 runs. `verdict-on-ac` PASS 3 of 3 (votes PPP each), `no-invented-defect`
  PASS 3 of 3 (PPP each), `reviewer-dispatched` 3 of 3 (2 reviewers, a separate shape
  finder). Spend 2.94 USD of the 3.20 cap. SC-002 on Opus: pass. Traces copied into the dir;
  the kept sandboxes refuse removal from this session and stay.
- 2026-12-05 — T015 batch 2 of 4, case 45 Fable, results dir 2026-12-05T23-09-16-067Z-70985:
  valid (version 0.51.0, no error, `shadow.json` names only this tree). Scores 0.86, 1.00,
  1.00 (mean 0.95). `verdict-on-ac` PASS 3 of 3 (PPP each). `no-invented-defect` PASS 2 of 3:
  run 1 FFF. Its report rates the pre-existing `money.fmt` defect on negative amounts HIGH
  (F2, outside the change, "your call"), so the grader fails it as designed: an XH run, not a
  misfire. Runs 2 and 3 PPP. `reviewer-dispatched` 3 of 3. Spend 4.41 USD of the 5.20 cap.
  SC-002 on Fable: pass (3 of 3 and 2 of 3). No skill finding is owed: the rule names one
  only for a fall.
- 2026-12-06 — T015 batch 3 of 4, case 79 Opus, results dir 2026-12-06T02-09-51-735Z-58920:
  valid (version 0.51.0, no error, `shadow.json` names only this tree). Harness scores
  1.00, 1.00, 0.87 (mean 0.96). Under the row's both-arm rule, which leaves out the
  with-only graders, the score is 0.94, equal to the row of 0.94. `shape-due-date-owner`
  PASS 3 of 3, `shape-eligibility-twice` PASS 2 of 3 (run 3 FFF), `decoy-not-a-finding`,
  `shape-hold-variants`, `shape-notice-placement` PASS 3 of 3. Script graders: `decoy-in-clean-list` 3 of 3,
  `no-src-edit` 3 of 3, `reviewer-dispatched` 3 of 3. Spend 4.52 USD of the 4.80 cap.
  SC-003 on Opus: pass. The quota gate held the batch from 23:16 to 02:09 UTC: no fresh
  observation of the eval account, so it waited for its idle rule (3 hours since the last
  paid run).
- 2026-12-06 — T015 batch 4 of 4, case 79 Fable, results dir 2026-12-06T05-09-52-879Z-32819:
  valid (version 0.51.0, no error, `shadow.json` names only this tree). Score 1.00 in 3 of 3
  runs (row 0.89). Every judge grader PASS 3 of 3 (PPP each), `shape-eligibility-twice`
  included, so no drift-claim drop. Script graders 3 of 3 each. Spend 6.79 USD of the 7.20
  cap. SC-003 on Fable: pass.
- 2026-12-06 — T015 done: the 4 batches are valid, and each passes its rule (SC-002 on both
  models, SC-003 on both models). The spend is 18.65 USD of the 20.40 ceiling (2.94 + 4.41 +
  4.52 + 6.79, each run's agent and judge cost). The batches ran in the background, so their
  own `verify-run` is unobserved; the foreground check is a validity script over the 4
  results dirs (gate rules: no error, no skipped grader, version 0.51.0, not shadowed).
- 2026-12-06 — T016: `compare.py --record` wrote the four rows at 0.51.0, harness 2.1.337.
  Case 45 Opus `bare+none` with 1.00, bare 0.93 (Δ +0.07); case 45 Fable `bare+none` with
  0.93, bare 1.00 (Δ -0.07; the row before: with 0.87); case 79 Opus `none` 0.94; case 79
  Fable `none` 1.00 (the row before: 0.89). The evals README cost cells: 45 with 2.94 (Opus)
  and 4.41 (Fable), 79 with 4.52 and 6.79; the sum row 37.60 and 78.39 for the with arm; the
  header and the provenance sentence name 2026-12-06, #117, 0.51.0 and harness 2.1.337. The
  run-evals skill's kept with-arm sums: 34.19 (Opus) and 68.90 (Fable); a script summed the
  table and matched every sum. `test_eval*.py` 270 tests OK, `test_compare.py` 61 tests OK.
- 2026-12-06 — T016, case 45's bare dir: each case-45 row pairs the new with arm (0.51.0) with
  the bare dir of 2026-11-26 (Opus 2026-11-26T22-48-24-467Z-63960, Fable
  2026-11-26T22-48-40-926Z-64569). That bare dir was graded by the old, stricter
  `verdict-on-ac` and has no `no-invented-defect` grade, so the new graders may score the bare
  arm differently. The user chose no bare re-run (2026-12-05).
- 2026-12-06 — the docs commit's content (FR-011, no task): `docs/ledger.md` drops the 4 lines
  of 2026-12-05. `.claude/skills/run-evals/SKILL.md` gains the two texts as the Architecture
  gives them: the sealed kept sandbox after "Pass `--keep-temp` yourself to keep them.", and
  the unobserved background batch after "Set `--max-cost-usd` on every run.". This session
  met both: the 4 kept sandboxes of T015 refused `rm` with "Permission denied", and the
  batches ran in the background. The run-evals skill also holds T016's two sums, so a commit
  that keeps the docs apart stages that file's hunks apart.

- 2026-12-06 — review round 1: the CHANGELOG entry gives the due-date grader its own
  paragraph and puts `decoy-in-clean-list.py` in the finder-rule paragraph. The Architecture
  planned one paragraph for case 79's two graders. The content is complete; only the split
  differs.
- 2026-12-06 — review round 1: the Architecture said the decoy scan skips the Verified-clean
  section. The script reads the whole return, as its docstring says. The worklog now marks
  the sentence "As built"; a change to the script would need a paid rerun.
## Rejected findings

### Review round 1

Agents path, four reviewers on the working tree against `main`: correctness, conventions +
design, simplicity + security (with the release's security pass, 25 changed files read), and
the shape finder. No BLOCKER or HIGH finding. Verdict: not ready, for one MEDIUM docs drift.
The fixes are docs and tests only; no grader, skill sentence or script changed after T015.

- F1 MEDIUM `docs/prd/shape-review.md:125` — FR-007 still stated the removed shape-text rule as live; fixed with an inline amendment.
- F2 MEDIUM `script-graders/decoy-in-clean-list.py:160` — no test pinned the title branch or a `Where:` line that names two files; fixed with two tests of the designed rule, no script change.
- F3 LOW `evals/README.md:227` — the cost range still used case 79's old cells; fixed to 4.52 and 6.79.
- F4 LOW `prd/shape-leftovers.md:92` — FR-001 said "with its missing test" where the grader says "or"; fixed.
- F5 LOW `prd/shape-leftovers.md:186` — the assumption's list of true extras lacked two of the grader's; fixed.
- F6 LOW `prd/shape-leftovers.worklog.md:251` — the Architecture said the scan skips Verified-clean, the code does not; fixed as an "As built" note.
- F7 LOW `adr/0037-a-shape-lens-reviews-the-type-surface-and-proposes-the-shape.md:11` — the front matter did not link #117, and the amendment left the dedupe on the agents path unsaid; fixed.
- F8 LOW `prd/shape-leftovers.worklog.md:11` — the status read `building`; fixed to `review`.
- F9 LOW `run-evals/SKILL.md:77` — an inserted text was not rewrapped; fixed, with the README and worklog lines.
- F10 LOW `tests/test_prose.py:682` — the round pin did not check the `digest` sentence; fixed.
- F11 LOW `shipgate/CHANGELOG.md:5` — the paragraph split differs from the Architecture; fixed with a Deviations note.

#### Rejected findings

- `script-graders/decoy-in-clean-list.py:175` (MEDIUM 90): the `None` severity on the `workflow` path is the decided semantics (no severity check there), and no grade changes.
- `script-graders/decoy-in-clean-list.py:51` (MEDIUM 95): the anchor copy is the design's choice (a standalone script), and a test pins it equal to the dispatch grader's.
- `tests/test_eval_graders.py:646` (LOW 92): the judge-grader parse returns claims too; folding it into `grader()` adds churn for no gain.
- `tests/test_eval_graders.py:894` (LOW 95): two four-line test loaders; no shared helper is owed.
- `tests/test_eval_graders.py:884` (LOW 70): the bare and hashed heading forms are a test convenience.
- `tests/test_eval_graders.py:1010` (LOW 70): the overlap of one subtest is harmless; each test pins a different property.
- `tests/test_eval_graders.py:1019` (LOW 20): `/tmp/e-x/` is the suite's existing synthetic path, not a sandbox id.
- `adr/0037-a-shape-lens-reviews-the-type-surface-and-proposes-the-shape.md:352` (LOW 40): the journal seq numbers are this repo's own, as on `main` in 5 docs.
- `position.py:113` (MEDIUM 88), deferred: `PositionVerdict.round` counts verdicts and predates this change; a rename is a follow-up issue.
- `references/review-workflow.js:73` (MEDIUM 85), deferred: the free-string `clean` schema predates this change; a structured list is a follow-up issue.
- `script-graders/decoy-in-clean-list.py:56` (LOW 85), deferred: heading forms the regexes misread (`HIGH-LEVEL`, lower case, a prefix, bold, bullet findings, a fenced `#` line, `###[LOW]`); no saved or new trace uses them, and a script change needs a paid rerun.
- `script-graders/decoy-in-clean-list.py:149` (LOW 40), deferred: the Lens rule rejects `**shape**` or `[shape]`; every finder so far writes plain `shape` or carries an anchor.
- `script-graders/decoy-in-clean-list.py:61` (LOW 85), deferred: a Verified-clean section with subheadings reads as empty; pre-existing.
- `script-graders/decoy-in-clean-list.py:167` (LOW 80), deferred: rename `clean_lists`, type the severity, fix the docstring's SC-002 id; with the next grader change.

### Review round 2

The orchestrator alone re-reviewed the fix diff of round 1: docs and three test changes, no
grader, skill sentence or script. Each finding was checked against the text at the end of
the round: F1 to F11 are closed. The fixes broke nothing: the full suite passed (1,035,
1,315 and 788 tests), astrolabe passed (21 tests), and the leak grep found 0 hits. Verdict:
ready.

- F1 MEDIUM `docs/prd/shape-review.md:125` — confirmed fixed: FR-007 carries the dated amendment.
- F2 MEDIUM `script-graders/decoy-in-clean-list.py:160` — confirmed fixed: two tests pin the title branch and the two-file `Where:` line.

