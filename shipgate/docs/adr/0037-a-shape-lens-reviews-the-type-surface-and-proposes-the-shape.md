---
type: adr
title: "0037. A shape lens reviews the type surface and proposes the shape"
created: 2026-11-27
updated: 2026-12-05
tags:
  - adr
  - shipgate
status: accepted
date: 2026-11-27
issue: "#87 (https://github.com/worm2fed/pandora/issues/87); refs #33, #117"
related:
  - 0012-the-canon-reviewer-loads-the-style-skill-itself.md
  - 0014-a-finding-disposition-is-recorded-when-it-is-decided.md
  - 0038-the-shape-rules-stay-in-astrolabe-and-shipgate-owns-the-review-contract.md
  - ../prd/shape-review.md
  - ../prd/shape-leftovers.md
  - ../research/2026-11-27-shape-review.md
---

# 0037. A shape lens reviews the type surface and proposes the shape

> The review fan gains a fifth lens, `shape`, that runs in the same parallel phase when the
> diff has type surface (amended 2026-11-28: a changed code or interface file). Its findings
> carry the current type, the illegal state and the proposed shape as code. A shape finding
> dies only on evidence that the named state cannot be built, or that the proposal does not
> remove it.

**Status: accepted, 2026-11-27.** Every review with type surface pays for one more finder, and
the review workflow's finding schema and return change. Both are one-way doors. The user chose
this option in the lead's question dialog (forks F1, F2 and F4 of #87).

## Context

A team's pre-review on a production project raised 23 shape findings on 4 units of work that
shipgate had passed as ready. The author accepted 15 (research note, section 2). shipgate's
four lenses saw 6 of the 23 and lost them at three points:

- the Step 2 filter killed 3 on correctness arguments ("the two values cannot differ");
- one of those 3 sat at confidence 55, under the floor of 60, because the finder scored the
  chance of a bug and not whether the type admits the state;
- 2 were closed with a comment in place of a type change, and the `fix` field allowed it.

No lens owns the class. "Wrong abstractions" is one clause of the simplicity + security lens.
The scope of every lens is the diff, so a pre-existing type the change propagates, and the
type on the other side of a boundary, are never read. The workflow schema drops the agent's
"verified clean" section, so nobody sees what was checked.

The canon lens (ADR 0012) reviews the change against the style skill's rules. It runs only
when the config names a style skill, and its attention goes to convention violations: the
`switch`, the missing `readonly`, the bare id.

## Decision

Add a `shape` lens to the review workflow script, to the `code-reviewer` agent's lens table
and to the review skill.

- **Trigger, computed.** `signals.py hotspots --diff` already runs in Step 1. Its JSON gains
  `type_surface`: per changed file, the language family and whether an added or removed line
  declares something (a type, an interface, an enum, a class, a schema, an exported function
  or constant), from one regex set per language family; an untracked code file counts in
  full. The top-level value is `true` when any file has type surface, `false` when every
  file is documentation, configuration, CI, SQL or a migration, and `null` when a changed
  file belongs to no known family. The orchestrator names `shape` on `true` and on `null`
  (the review errs toward looking), and on `false` it names no shape finder. The re-review
  after a fix round reads the same key over the fix diff. With the signals unavailable, the
  orchestrator names `shape` and says why in one line. *Amended 2026-11-28: the value comes
  from the file family alone (see the Amendment).*
- **Rules.** When `styleSkills` is given, the shape finder loads each skill with the `Skill`
  tool before it reads the diff, as the canon finder does. It also carries a list of
  language-neutral shape questions, at most 10 lines, so a project with no style skill still
  gets a shape review. A prose test counts the lines.
- **Scope.** The declarations the change adds or edits; the pre-existing declarations it only
  uses or passes on, tagged `pre_existing`; the type on the other side of a boundary the
  change crosses, when that type is in the repository. A declaration the change edits is in
  the first set, with full severity. A pre-existing declaration the change only uses or
  passes on is capped at MEDIUM and may be declined. *Amended 2026-11-29: "full severity"
  means no cap; a finding on an edited declaration rises above MEDIUM only in Step 2 (see
  the second Amendment).*
- **Format.** The finding schema gains an optional `shape` object: `current`,
  `illegal_state`, `proposed`, `self_check`, `pre_existing`. Each finder may also return a
  short `clean` list. A survivor keeps `shape.proposed` unclipped; the return carries `clean`
  per lens.
- **Scoring.** Confidence scores whether the current type admits the named state. A shape
  finding with no consequence is MEDIUM; with a verified consequence in the diff it takes the
  consequence's severity. *Amended 2026-11-29: the finder rates every shape finding MEDIUM,
  or LOW for a nit; the verified consequence is a correctness finding, and only Step 2 raises
  the shape finding to its severity (PRD FR-007; see the second Amendment).*
- **Refutation.** A refuter of a shape-lens finding, and the orchestrator in Step 2, kill it
  only by citing the type or constructor that already forbids the named state, or by showing
  that the proposal still admits it. "No caller builds it today" and "the two values cannot
  differ" are no refutation. The sentence "A comment is no fix for a shape finding." is the
  same in the script, the agent and the review skill's Step 2, and a prose test keeps the
  copies identical. astrolabe states the code side in its own cast rule; neither plugin
  quotes the other.
- **The confidence floor.** A shape-lens finding whose `shape` quotes the current type and
  names the state goes to the candidates whatever its confidence. Reading the type checks it,
  so the floor of 60 must not hide it (one counterpart was lost at 55). *Amended
  2026-11-29: removed; a shape-lens finding meets the floor like any lens (see the second
  Amendment).*
- **Declines.** A decline is a `deferred` disposition with its reason. Before the next round
  on the same stream, the orchestrator puts every rejected or deferred finding of the earlier
  rounds into `doNotFlag`, with the reason.
- **Ownership.** "Wrong abstractions" moves from the simplicity + security lens to `shape`.

The finder runs on the worker tier like every finder: Opus on an Opus session and on a Fable
session. It keeps the agent's default effort (medium) until the eval case measures a gain at
high.

## Alternatives considered

- **A shape-first serial round.** The shape finder runs alone; the other lenses read its
  findings and point their bugs at a shape. It costs the same tokens plus about 5 min of
  wall time per review (median; 7.5 min at p90). Step 2 can merge a bug under its shape from
  parallel results, so the serial step buys little for its time.
- **Widen the canon lens.** No new finder. But canon runs only with a style skill, and a lens
  with mixed duties is where the 6 counterparts were lost. The canon brief would also have to
  hold two scoring rules.
- **Widen the simplicity + security lens.** No new finder, and it already names "wrong
  abstraction". It would carry security, complexity and shape in one attention budget, and
  the finder brief would hold three refutation rules.
- **Fold the shape into `why` and `fix`.** No schema change. But both fields are clipped to
  300 characters in a survivor, so the proposal arrives cut, and nothing marks a comment as
  no fix.

## Consequences

- A review with type surface costs one more finder: 0.9 to 2.2 USD (measured medians: the
  canon finder 0.85 USD, the other review's shape agent 2.15 USD), the same on an Opus and a
  Fable session. Step 2 reads 3 to 6 more findings: about +0.05 to 0.25 USD on Opus 5.5 and
  +0.10 to 0.50 USD on Fable 5.2.
- A review with no type surface costs what it costs today.
- The workflow script's return gains optional fields (`shape` on a finding, `clean` per
  lens). An orchestrator that ignores them works as before. The HUD reads the worklog and the
  journal, not the return, so it does not change.
- Step 2 gains one rule for a class of finding, beside the canon rule. A shape finding killed
  against that rule is a defect of the review, not a ruling.
- The declarations-first round can run the same lens alone (`lenses: ['shape']`), so the
  prevention round and the final review share one contract.
- #33's rejection-reason enum gets one constraint from here: "not a bug" is no valid reason
  for a shape finding.
- Deterministic tests pin the lens text, the schema and the return. One eval case with four
  planted shape defects and one sound decoy measures it on both session models (about 15 to
  21 USD for 3 runs each), only on the lead's word.

## Amendment, 2026-11-28: the trigger reads the file family only

The user decided "by family only" in the lead's question dialog on 2026-11-28. The line-level
detection above (one regex set per language family, a hunk-header rule for a line inside a
type, full reads of untracked files) kept missing changes to a type's shape in review: a
member of a type nested in a namespace or module, a new field in a schema builder, a Go
`const ( )` block. Each fix would have been one more pattern, so the mechanism was removed.

- `type_surface` lists each changed file, untracked files included, with its family. A file
  of a code family or an interface definition has surface, whatever its change; a file of
  documentation, configuration, CI, SQL, a migration, a style sheet or markup, a shell
  script, an image or a font has none; any other file is unknown.
  No line of a file is read.
- `value` is `true` when any file has surface, `false` when every file has none, and `null`
  when none has surface and one is unknown. The orchestrator's rule is unchanged: `shape`
  on `true` and on `null`, no shape finder on `false`.
- Cost: the shape finder now also runs on a code diff that only edits bodies, one more
  finder at 0.9 to 2.2 USD a review, the same on an Opus and a Fable session. A diff of
  documentation, configuration, CI or migrations only still costs nothing more (FR-009).
- The lead's decisions of 2026-11-28: the dedupe never merges a shape-lens finding
  with any finding, another shape finding or a canon finding included, so each record keeps
  its own lens, severity, text, proof and refuter rule.

## Amendment, 2026-11-29: lens precision

**Status: accepted, 2026-11-29.** The user chose each point below in the lead's question
dialog on 2026-11-29, after the paid run D3 and review rounds 10 to 12 (journal seq 4790 to
4793). The evidence is counted from the 6 D3 traces of eval case 79 (agents path, shipgate
0.40.0, 142 raw findings, both reviewers on Opus 5.5 in all 6 runs) and from the worklog's
rounds 10 to 12 (workflow path). The worklog's "Next deliverable: lens precision" section
holds the counts. The fourth point, the finder's severity, came later the same day, after
#32's guard runs of eval cases 45 and 46 (journal seq 4817 to 4823).

- **The confidence floor: the lift is removed.** A shape-lens finding meets the same floor
  as every other lens: 60 on the `workflow` path, and Step 2's keep rule on the `agents`
  path. The Scoring rule above stays: confidence scores whether the type admits the state.
  - In D3 the shape finder scored each of the 4 planted defects at 92 to 98, in 6 of 6
    runs. Neither the floor of 60 nor the keep rule of 80 drops one, on either session
    model.
  - In D3 the lift carried 5 shape-lens items under 60 into final reports: 2 false, 1
    decoy claim, 1 debatable, and 1 true claim that the other reviewer also raised at 72.
    In round 12 it made a candidate of a finding at confidence 20 whose fix proposed no
    change.
  - A confidence minimum of 30, 40 or 50 would have changed no D3 report. So a minimum
    would add a number that the record cannot choose.
  - The lift's reason, 1 counterpart lost at 55, predates the Scoring rule.
- **Question 5 keeps its recompute half.** The neutral question reads "Owner: does code read
  each stored value from its owner instead of recomputing it?". The clause "does each
  value, constant and derived value have one owner" is gone.
  - That clause drew 2 findings that called a fact recorded at a moment (an event's time) a
    second owner: round 10 F1 and round 11 F10, both from the Opus finder. 2 of 2 refuters
    held F10.
  - The planted recomputed value (a due date that the loan stores) was found in 6 of 6 D3
    runs, at 92.
  - A second copy of a constant stays with question 6 ("defined once"). With a style
    skill, astrolabe's own owner rule applies (ADR 0038).
- **The refutation rule stays.** The refuter block in the script and Step 2's kill rule do
  not change. Known limit: a finding that names a second owner, a second definition or a
  wrong place names no state that a type can forbid, so by the letter nothing kills it. The
  narrowed question and the floor remove the 2 recorded false ones at their source. In D3
  one orchestrator (an Opus session) rejected such a finding, at MEDIUM 70, on a modelling
  argument.
- **SC-001 counts a decoy finding at MEDIUM or higher.** Case 79's decoy grader fails a run
  on a finding about the decoy at MEDIUM or higher, from any lens. A LOW item passes.
  - In D3 the all-lens reviewer reported the decoy at LOW 85 in 6 of 6 runs (dead code,
    which was true of that fixture). No confidence rule removes it.
  - A grader by lens cannot be judged on the final message: 0 of 6 final reports name a
    finding's lens.
  - A shape finding with no consequence is MEDIUM (Scoring above), so the bar still catches
    a shape claim at its default severity.
- **The finder no longer raises a shape finding's severity.** The finder's scoring sentence
  reads "Rate every shape finding MEDIUM, or LOW for a nit. Only the orchestrator's filter
  raises one, when `proposed` makes a correctness finding's bug impossible to write." The
  clause "If a line of this diff is already wrong because of the type, cite that line in
  `why` and take its severity." is gone, and so is "at full severity" in the scope sentence.
  A shape finding rises above MEDIUM only by Step 2's existing rule (PRD FR-007). Step 2,
  the refuter block and the pre-existing cap do not change.
  - The evidence: #32's guard runs of cases 45 and 46 (shipgate 0.44.0, agents path, 12
    runs, every reviewer on Opus 5.5). Both cases predate the lens. On the 6 Fable sessions
    the shape finder rated "`status` accepts any string" HIGH 92 to 95, 6 of 6. Two of the
    six quote the clause.
  - By the Scoring rule the finding is true and MEDIUM. The parameter is a declaration the
    diff adds. No line of the diff supplies a value outside the set. In case 45 the cited
    consequence, the missing `WHERE` clause, is a bug that the proposed enum does not make
    impossible to write.
  - The all-lens reviewer raised the same behaviour in 8 of 9 runs, always MEDIUM (70 to
    90). Briefs that carried the clause: HIGH in 6 of 7. The one brief that carried only "no
    consequence is MEDIUM": MEDIUM.
  - In the reports, the claim at MEDIUM or LOW passed the cases' severity graders in 6 of 7
    runs; at HIGH, as a must-fix or inside the blocker, it failed 4 of 4. The Fable
    orchestrators kept or worsened the finder's HIGH in 4 of 6 runs.
  - The Opus sessions dispatched a separate shape finder in 1 of 6 runs, and it rated the
    claim MEDIUM 92. That dispatch gap is a separate issue and not part of this amendment.
  - Case 79: in D3 the finder rated 23 of 24 planted findings HIGH. They now arrive at
    MEDIUM. The 4 planted graders and `decoy-in-clean-list` check no severity. The decoy
    grader (C1) fails at MEDIUM or higher, and the finder already rated the decoy MEDIUM 70
    to 80 in 6 of 6, so this point does not move it. The all-lens reviewer raised 23 of 24
    planted findings itself, so a real consequence keeps its own record, and Step 2 can raise
    the shape finding by FR-007.
  - A1 stays as written. On the `workflow` path refuters see only BLOCKER and HIGH, so the
    refuter rule now fires only on a shape finding that a finder rates above its text.
  - No verdict rule and no scope change: 1 Fable run in 6 made the claim a must-fix, and the
    parameter is added by the diff in 12 of 12 runs. Cases 45 and 46 keep their graders:
    case 46's grader already passes a finding at MEDIUM.
- **Measurement.** One rerun of case 79 on the build's frozen tree: the with arm, 3 runs per
  model, traces saved. Opus 5.5 first, ceiling 6.00 USD. Fable 5.2 only if the Opus batch is
  valid and meets SC-001 and SC-002, ceiling 8.50 USD. 14.50 USD in total, approved by the
  user on 2026-11-29. A miss leaves the case parked and changes no lens text. A void batch
  stops and goes to the user. The rerun's traces are also read for each planted finding's
  severity and for `verdict-not-ready`.
  - For the fourth point, a second check, approved by the user on 2026-11-29: cases 45 and
    46 on Fable 5.2, the with arm, 3 runs each, on the same frozen tree, ceiling 10.50 USD.
    It passes when the shape finder rates the `status` claim MEDIUM or LOW in every run that
    raises it, and no failing grader of either case traces to a shape-lens finding. A fall
    changes no lens text in the build session.

Consequences:

- The workflow script loses `hasShapeProof` and its log line. Its return keeps its shape. A
  shape finding under the floor now comes back in `belowFloor`, one line, like any other.
- The review skill loses one sentence in Step 2 and one in `references/workflow-path.md`.
  The agent file does not change.
- The finder block loses the raise clause and "at full severity" and gains one sentence. Step
  1 pastes the same block on the `agents` path, so both paths change. A shape finding reaches
  the report at MEDIUM or LOW unless Step 2 raises it by FR-007.
- A review costs what it cost before.
- Two-way door: no contract changes. If a rerun shows a planted defect lost under the floor,
  one release can bring a keep line back. If one shows a real shape defect ranked too low,
  one release can bring a raise rule back, with its count.

## Amendment, 2026-11-30: the report step

**Status: accepted, 2026-11-30.** The user chose each point below on 2026-11-30, relayed by
the lead (journal seq 5038 to 5040). The evidence is counted from every saved trace of the
review with a shape finder: case 79 on shipgate 0.40.0 (3 Opus 5.5 and 3 Fable 5.2 runs) and
on 0.45.0 (3 Opus runs), and cases 45 and 46 on 0.44.0 (6 Opus and 6 Fable runs). All ran
the `agents` path. The worklog's "Next deliverable: the report step" section holds the
counts.

- **The clean list leaves the report.** Step 6 loses the sentence "With a shape finder, print
  its checked-and-sound declarations under the verdict". The shape finder still returns the
  list. PRD FR-005 now asks the shape finder for the list, and SC-002 is graded on the
  finder's return by a script grader over the trace.
  - Since 0.43.0 the shape finder returned the list in 10 of 10 runs (Opus 4, Fable 6). On
    0.45.0 it named the decoy in 3 of 3 runs.
  - Since 0.43.0 a final report printed the list in 0 of 4 Opus runs and 1 of 6 Fable
    runs. Before the sentence (0.40.0): 0 of 3 on each model.
  - The sentence sits at character 21,558 of 25,696, names no heading, and has no slot in
    any template. The orchestrator reads only `record.md` and the worklog's round grammar
    at report time (3 of 3 Opus runs on 0.45.0), and neither has a slot.
  - The other sentence of the same paragraph stays: "A shape finding keeps its proposed
    shape as a code block in the report, on both paths." The proposed `Hold` union reached
    the report as code in 3 of 3 runs on 0.45.0, against 2 of 6 before the sentence.
- **The shape text stands.** *Amended 2026-12-05: removed; the sentence did not bind (see the
  fourth Amendment).* Step 2 gains one sentence after the FR-007 rule: "When another
  lens reports the same defect, keep the shape finding's text and proposed shape in the
  report, and list the other finding under it." It is the report's form of the lead's
  decision of 2026-11-28 above: the dedupe never merges a shape-lens finding, so each record
  keeps its own text. The `workflow` script already keeps both records. On the `agents`
  path the orchestrator merges, and no sentence said whose text stands.
  - In 1 of 3 Opus runs on 0.45.0, two planted graders fell on the report's text alone.
    The shape finder raised both defects at MEDIUM 92 and 95, and Step 2 kept both.
  - The eligibility finding lost "the two rules can drift", a sentence that both reviewers
    gave. The due-date finding took the other reviewer's fix ("add an FR and a test") over
    the shape finder's (`expectedReturn` returns `loan.dueAt`, as code). The shape finder's
    text carried both claims.
  - The two graders passed in the other 2 Opus runs on 0.45.0 and in 6 of 6 runs on 0.40.0
    (3 per model). So the effect of the sentence on Fable is unknown.
- **Measurement.** Prose pins and a unit test of the script grader on canned traces. Then one
  rerun of case 79 on the build's frozen tree: the with arm, 3 runs per model, traces saved.
  Opus 5.5 first, ceiling 5.10 USD. Fable 5.2 only if the Opus batch is valid and meets
  SC-001 and SC-002, ceiling 7.05 USD. 12.15 USD in total, approved by the user on
  2026-11-30. The ceilings take the costliest saved run per model (1.69 and 2.34 USD with the
  judge) times 3. A miss leaves the case parked. A void batch stops and goes to the user.

Alternatives considered:

- A slot for the list in the worklog's round grammar. No count, a paid run to prove it, and
  the HUD parses that grammar.
- The same sentence reworded with a heading and a place. No count; the present wording got
  Opus 0 of 4 and Fable 1 of 6.
- Removal with no grader. Then only `decoy-not-a-finding` checks the decoy, and a finder that
  stops reading the decoy as sound goes unseen.
- A source tag on each kept finding. No count, and a tag does not keep a dropped sentence.
- No rule for the shape text. It reads run 2 as judge noise: the judge passed a fix that
  starts with "delete it" in the other 2 runs.

Consequences:

- The review skill loses one sentence in Step 6 and gains one in Step 2. Step 1's pointer
  says that Step 6 carries the shape. The size goes from 416 lines and 25,696 characters to
  416 and 25,664. The agent file, the finder block and `references/workflow-path.md` do not
  change, and the `workflow` return keeps `clean`.
- The user no longer sees, in the report, which declarations the shape lens judged sound.
  The finder's list stays in its return. "State plainly what you verified and what you did
  not" stays in the review skill.
- Case 79 loses its LLM grader `decoy-in-clean-list` and gains a script grader of the same
  name. Script graders sit beside the harness score, so case 79's score has 8 graders
  instead of 9, and its 0.40.0 and 0.45.0 scores do not compare 1 to 1 with later ones.
- A review costs what it cost before.
- Two-way door: no contract changes. If the rerun shows the shape-text sentence does not
  bind, one release removes it.

## Amendment, 2026-12-05: the shape text goes, and a LOW nit may stay in the clean list

**Status: accepted, 2026-12-05.** The user chose the removal on 2026-12-05, relayed by the
lead (journal seq 5812). The lead chose the clean-list point, open to the user's veto (seq
5815). The evidence is counted from every saved trace of case 79: shipgate 0.40.0 (3 Opus 5.5
and 3 Fable 5.2 runs), 0.45.0 (3 Opus runs) and 0.47.2 (7 Opus and 3 Fable runs). All ran the
`agents` path. The counts are in the worklog of #117 (`../prd/shape-leftovers.worklog.md`,
Measurement).

- **The shape-text sentence leaves Step 2.** The third Amendment added "When another lens
  reports the same defect, keep the shape finding's text and proposed shape in the report,
  and list the other finding under it." It did not bind:
  - The eligibility finding's drift claim: the shape finder gave it in 19 of 19 runs and the
    other reviewer in 17 of 19. The report kept it in 8 of 9 runs before the sentence and in
    8 of 10 after it. After it, Opus kept it in 7 of 7 runs and Fable in 1 of 3. In both
    Fable drops, both reviewers gave the claim, so the sentence applied and did not hold.
  - The due-date fix: where the two reviewers led with different fixes, the report followed
    the shape finder in 3 of 6 runs before and 3 of 4 after. Where both led with "read
    `loan.dueAt`", the Opus report led with "delete it" in 3 of 3 runs, one before the
    sentence and two after. That is Opus's own call on a function with no caller.
  - Step 6 keeps "A shape finding keeps its proposed shape as a code block in the report, on
    both paths." Step 2 keeps its dedupe across lenses. The `workflow` script still never
    merges a shape-lens finding (the decision of 2026-11-28). On the `agents` path the
    orchestrator merges as before, and no sentence says whose text stands.
- **A LOW nit may stay in the clean list.** The finder rule "A declaration with a finding is
  not in the clean list." becomes "A declaration with a finding at MEDIUM or higher is not in
  the clean list. One with only a LOW nit may stay in it." The same words stand in
  `shapeFinderBlock()` and in the agent's shape paragraph.
  - On the current decoy (0.45.0 and later) the finder raised a LOW nit on `HoldEvent` and
    still listed it as sound in 5 of 13 runs: Opus 4 of 10, Fable 1 of 3. Each nit named the
    unnamed literal unions, at confidence 40 to 55. The judge grader `decoy-not-a-finding`
    passes a LOW item on the decoy by design.
  - The rule came from 0.40.0, where the finder rated the old decoy MEDIUM and listed it in 6
    of 6 runs. The new rule still forbids that case, and the script grader
    `decoy-in-clean-list.py` now fails it.

Alternatives considered:

- Keep the sentence, or write a new form of it. No saved count supports any form.
- Keep the clean-list rule and fail every flagged and listed decoy. 5 of 13 runs would fail
  on a nit that the judge grader accepts.

Consequences:

- The review skill loses one sentence of 25 words. Its size goes from 414 lines and 25,454
  characters to 412 and 25,310 (ADR 0041 §2).
- Case 79 is measured again on both models on the build's frozen tree (#117, SC-003). A
  Fable drop of the drift claim in 2 of 3 runs is the rate with the sentence, so it does not
  argue to re-add it.
- Two-way door: no contract changes. The `workflow` return keeps `clean`.
