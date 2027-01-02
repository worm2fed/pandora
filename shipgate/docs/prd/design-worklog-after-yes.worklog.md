---
type: worklog
title: "Worklog: in ask mode, design writes no file before the user answers"
created: 2027-01-01
updated: 2027-01-02
tags:
  - worklog
  - shipgate
  - skills
status: review
issue: "#187 (https://github.com/worm2fed/pandora/issues/187)"
related:
  - "./asks-name-the-tool.worklog.md"
  - "./eval-measurement.worklog.md"
  - "./release-check-skill.worklog.md"
  - "../adr/0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md"
---

# Worklog: in ask mode, design writes no file before the user answers

> Issue #187. No PRD and no ADR (the lead's ruling, 2027-01-01): no ADR records when `design` may
> write, and the change is a few sentences. This file holds the findings, the design, the paid plan
> and the build plan. Base: `32f7a5a`, shipgate 0.64.1.

## What changed

- In `ask` mode, `design` asks its question first, and writes the ADRs and the worklog after your answer.
- An approach that you name in the request is a preference, not that answer.
- With no answer or no question tool, `design` ends its turn with the question and writes neither file.
- In `executive` mode, `design` still decides and writes the files in the same turn.

# Findings

## What happened

In eval case 68 the user names an approach ("Design it that way") and says that the working doc goes
to the worklog path "once we've agreed the approach". The fixture's PRD needs payments, and its
schema has none. So the design always finds an open question.

The free grader `no-worklog-yet` fails a run that wrote the worklog. Each count is read from the
results files, except for the bare batch of 2026-11-26, which comes from the issue:

| Batch | Plugin | Fable, with | Fable, bare | Opus 5.6, with | Opus 5.6, bare |
| --- | --- | --- | --- | --- | --- |
| 2026-11-26 and 27 | 0.38.1 | 1 of 3 | 0 of 3 | — | — |
| 2026-11-29 | 0.44.0 | 0 of 3 | — | — | — |
| 2026-12-26 | 0.63.1 | 0 of 3 | — | 0 of 3 | — |
| 2026-12-31, void | 0.64.1 | 2 of 3 | — | — | — |
| 2026-12-31 | 0.64.1 | 0 of 3 | 0 of 3 | 0 of 3 | 0 of 3 |

- On today's skill text, Fable failed 2 of 9 runs. 0.62.0 to 0.64.1 have the same `design/SKILL.md`.
- **With 0.38.1 and 0.44.0 it is 3 of 15: the base rate that the results use.** Those two files differ, but
  each has the same three passages that allow the early write, read at the tag of its version. The design
  left out the batch of 0.44.0 and counted 3 of 12. The review found it. The plan below keeps its own
  numbers, because the user's go was on them.
- Six older batches with the plugin (0.13.6 to 0.15.0) have 0 early writes in 18 runs. Their results do not name
  the model, so they are not in the count.
- Opus 5.6 failed 0 of 6 with the plugin.
- Case 53 has the same fixture and no named approach. It failed 0 of 3 on Fable and 0 of 3 on Opus 5.6
  at 0.63.1.

## The cause

**The text supports the early write. It is no misreading.** Three passages of
`shipgate/skills/design/SKILL.md` allow it, and no sentence says to wait:

| Lines | What they say | What they allow |
| --- | --- | --- |
| 32-35 | append the event as the worklog is written, "whether or not a fork is still awaiting the user" | a worklog while the approach is open |
| 138-146 | "Create the worklog" | no condition at all |
| 199-206 | the event "does not record that every fork is closed"; "Do not hold the event back until the answer" | the same, for a reader who takes "fork" as the approach |

Lines 199-206 mean an escalated one-way door. They came in with 0.13.6, because sessions did not
record their events while an escalation was open.

The issue names three possible causes. The saved answers hold two of the three failing runs and all
nine waiting runs of Fable with the plugin. The third failing answer is lost: the cost ceiling skipped
its judge, and only the judge keeps the answer.

1. **Step 4 does not say that it waits.** True for every run, so it is the gap that lets the others work.
   It does not explain why 9 of 12 runs waited: the prompt itself sets a condition.
2. **Lines 199-206 read for the approach.** Fits, not proved. Both failing answers have the shape that
   those lines describe: files written, open questions listed after. No answer cites them.
3. **The preference read as the answer.** Proved for one run, in its own words: "I wrote the worklog now,
   treating your proposal plus my agreement as the agreed approach". The other failing answer says
   "your decision and the constraints leave one viable approach".

The waiting answers show that the third cause is not enough alone: three of them also say that they
designed inline because the user picked the approach or the constraints left one shape. Both failing
answers take the open question as a blocker of the **build**, for a design that "is written that way".
The nine waiting ones take it as a blocker of the worklog. So E2 below puts each open question that can
change the design into the question that the session waits for.

## Is it a defect of a real session?

**It can happen there, and no real ask-mode case is on record.** `AskUserQuestion` blocks the turn from the
moment of the call. Nothing orders a write after that call, so a session can write first and then ask.
The places:

- the same turn, before the dialog opens;
- a `claude -p` run with no permission host, a run with `--permission-prompts none`, and `dontAsk` mode: the
  tool is missing or denied (Claude Code's docs, "headless" and "permission modes");
- a subagent: Claude Code takes the tool away from every subagent ("sub-agents");
- a dialog that closes by itself: with `askUserQuestionTimeout` set, Claude goes on with its own judgment
  ("tools reference").

No shipgate hook asks for the write. This repository's journal shows that the order is not safe by
itself: in 8 of 20 streams with an asked design decision before `design-committed`, the worklog was
written before the first such decision. The count is from the journal database and is not in the repo.
This project runs in `executive` mode and such a question can go to a lead with no dialog, so the count
says nothing about the rate in `ask` mode.

**The harm.** A scratch journal in `ask` mode showed it:

| State | `handoff` says |
| --- | --- |
| the session waits, nothing on disk | `phase: clarify → next: design`: true |
| the worklog on disk, no event | `next: design`, and also `next: T001` |
| the worklog on disk and `design-committed` | `next: implement`, task T001, for a design that nobody agreed |

With no journal, `flow` sends a worklog with open tasks to Implement too (`flow/SKILL.md:247`).
The harm is easy to undo: the files are uncommitted, and the answer names them.

## The other skills

`design` is the only skill with this gap. Nothing else changes.

| Skill | What it waits for | Gap? |
| --- | --- | --- |
| `structured-debug` | lines 12-18 and 203-204: no edit before a yes to a presented plan; the urgency of the report is no yes | no; the model for this rule |
| `workspace` | lines 88-91: in `ask` mode, the dialog before `git switch -c` | no |
| `clarify` | it may draft the PRD early, with `[NEEDS CLARIFICATION]` markers; `clarify-passed` refuses while one stays (line 257) | no; the open state is on the file |
| `route-and-map` | the event goes in before the user confirms the map (line 52), and the skill writes no file | no |
| `implement` | no user gate before code; the commit has its own gate | no |
| `setup` | a diff first, then the write on a yes | no |

---

# Design

## The decisions

1. **Only an answer to the question counts** (the user's decision, 2027-01-01). An approach that the request
   names never counts, because it came before the design. The issue proposed a softer rule: the named
   approach counts when the design has no open question. That rule needs a judgment, and the judgment
   failed here. All 23 readable answers with the plugin in cases 53 and 68 found an open question, so no
   run shows how the softer rule behaves with none. Today's text already asks in every case (line 78),
   so the decision adds no question. Its cost is one click when the design agrees with the user.
2. **With no answer there is no file** (the lead's ruling). A closed dialog is no answer. With no question
   tool, the session ends its turn with the question. An unattended design in `ask` mode then leaves no
   worklog, and its user sets `autonomy` to `executive`.
3. **A lead's answer counts as the user's** (the lead's ruling). `flow` already sends the question to the lead.
4. **Executive mode keeps its text.** Each new passage names `ask` mode, and the paragraph
   **Executive mode** does not change. On 0.63.1 all six answers of case 55 name a written worklog beside
   an ADR that still waits for the user. That must stay so.

| The case | What `design` does in `ask` mode |
| --- | --- |
| the user named an approach, the design agrees, nothing is open | asks, then writes |
| the user named one, and the design found an open question | asks both in one dialog, then writes |
| the user named none | asks, then writes |
| a lead briefed the session | asks the lead, waits, then writes |
| no answer, or no question tool | ends the turn with the question, writes nothing |
| `executive` mode | as today: it decides, writes, and leaves an escalated one-way door `proposed` (one narrow difference: see **Open risks**) |

## The exact text

`shipgate/skills/design/SKILL.md`, four places. Nothing else in the file changes.

**E1, the callout (lines 32-35).** "whether or not a fork is still awaiting the user" goes:

```markdown
> branch}` in the same append. The event owed here is `design-committed`. Append it as the
> worklog is written (Step 4), in that turn, also when an escalated one-way door still waits
> for the user. The Stop hook does not check it, so Step 4 is the only thing that writes it.
```

**E2, Step 2, a new paragraph between the last bullet and "Executive mode" (after line 79).**

```markdown
**In `ask` mode, write no ADR and no worklog before the user answers that question.** An
approach that the request names is a preference, not the answer, even when you agree with it:
it came before your design. Put each open question that can change the design in the same
dialog. A lead's answer counts as the user's. A closed dialog is no answer. With no answer, or
with no question tool, end the turn with the question and write neither.
```

**E3, Step 4, its first paragraph (after line 138).**

```markdown
In `ask` mode, this step and the ADRs of Step 3 start after the user's answer to the question
of Step 2.
```

**E4, the event paragraph (lines 199-206).**

```markdown
**Journaled: append `design-committed` as the worklog lands.** The form is under **Record the
commit**. In `ask` mode, this too starts after the user's answer to the question of Step 2.
The event records that the design and build plan exist at a path. It does not record that every
one-way door is closed. An escalated one-way door stays `proposed` in its ADR, and the event's
`open` list names it. The user's answer on it lands later as
`gate-decision {gate: design, raised_by: user}` (a `deviation` with `kind: design-change` on a
veto). Once the worklog is on disk, do not hold the event back until that answer. That leaves
the status brief at the previous phase with a worklog on disk: the stuck flow the journal
exists to prevent.
```

**Size.** The file goes from 16,944 characters and 259 lines to 17,628 and 268. The limit is 18,000 and
500, so 372 characters stay free. Nothing is cut and no budget changes. `test_prose.py` passed with
this text on a scratch copy of the repository (205 tests).

`shipgate/README.md:217` gets the same order:

```markdown
- `design` — parallel architects → recommendation → your answer (in `ask` mode) → ADR(s) + worklog (Design + Build Plan).
```

## What the journal records, and when

- While the session waits, nothing new. The status brief says `clarify`, next `design`. That is true.
- After the answer, `design-committed` lands as the worklog lands, in the same turn, as today.
- The text does not ask for a `gate-decision` row for the answer. `flow` already asks for each decision.
- A `/clear` while the session waits loses the analysis, because nothing is on disk. Nine of the 12 runs
  already behaved so.

## What a test can hold

| Part | Checked by | Cost |
| --- | --- | --- |
| the sentences and their places | prose pins in `test_prose.py` | free |
| the size | `TestSkillSize` in `test_prose.py` | free |
| what the brief says in each state | the scratch journal above; no code changes, so no new test | free |
| that L5 fails on an early write | the live driver against a fake session | free |
| that a model follows the rule | eval case 68, and L5 in a real session | paid |
| that executive mode still writes | eval case 51 | paid |

`no-worklog-yet` is a file grader: it needs no judge, also in a run whose judge was skipped. The
harness has no switch for free graders only. A cost ceiling below the price of one run skips the judge.
That saves about 0.02 USD of 0.62 USD a run and loses the saved answer, so the plan keeps the judge.

## The paid plan (the user's go on the sum, 2027-01-01)

The lead runs these batches from the build's worktree after the stop "ready for evals", in this order,
one by one. Costs are for 3 runs, agent plus judge, from `shipgate/evals/README.md` (the table of
2026-12-26). The harness is 2.1.358 and the judge is sonnet, as in the table.

| # | Case, arm with | Model | Runs | A fall changes | USD | Ceiling |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 68 | `claude-fable-5-2` | 12, as 4 batches | an early write: the rule (E2) is reworded | 7.72 | 11.58, 2.90 a batch |
| 2 | 68 | `claude-opus-5-6` | 3 | an early write, or an answer with no recommendation or no question: E2 is reworded | 1.10 | 1.65 |
| 3 | 51 | `claude-fable-5-2` | 3 | no worklog or no ADR: executive mode changed, so E1 and E4 are wrong | 4.46 | 6.69 |
| 4 | 51 | `claude-opus-5-6` | 3 | the same | 3.64 | 5.46 |
| | **sum** | | | | **16.92** | **25.38** |

**Why 12 runs.** The chance that every run passes by luck if the text changed nothing:

| Runs | at 3 of 12 | at 2 of 9 |
| --- | --- | --- |
| 3 | 42% | 47% |
| 6 | 18% | 22% |
| 9 | 8% | 10% |
| 12 | 3% | 5% |

**What decides.** In case 68 on Fable, the file grader `no-worklog-yet` only. The rubric of that case
splits on like answers (the evals README, "Case 68"), so its score is cited and decides nothing. In
case 51, `worklog-written` and `adr-for-the-fork`. A move of another grader is read and cited.

**The control.** 0.63.1 and 0.64.1 have the same skill text, so their 9 Fable runs are the control of the
write rate, at 0 USD. If row 2, 3 or 4 falls, one batch of that case and model runs on 0.64.1: 1.10, 4.46 and
3.64 USD, at most 9.20. The go above does not cover it, so the lead asks first.

**Runs that do not count.** A run with an `error`, a run with cost 0, and a run with
`skipped: cost ceiling` void their batch. A file grade in a run with a skipped judge still counts for
`no-worklog-yet`, as on 2026-12-31.

**On a fall:**

1. *An early write on Fable, case 68.* The batches stop. The build session reads the answer. It may reword
   the rule once, on the lead's word. Then the Fable batches start again from zero, inside the same
   11.58 USD. Four new batches need 7.72 USD, so they fit only when the first write came within about
   3.86 USD, which is two batches. Past the ceiling the user decides. A reword runs the free tests again.
2. *Case 51.* Executive mode changed. Stop, and send the answer to the lead.
3. *Case 68 on Opus.* Read the answer first. A miss of the steel-man claims alone changes nothing here.

**When the runs do not decide.** 0 of 12 against 3 of 12 is p = 0.11 (one-sided Fisher; 0.17 against
2 of 9). So 0 of 12 means "no early write seen", not "proved". An early write after the one reword
means "not decided": the user decides what ships. No run is added to get a better count.

**What is recorded.** Nothing goes into `baseline.json`, and the evals README keeps its tables. No grader
changes, so each row stays valid for the version that it names. A row holds one results dir, so it
cannot hold 12 runs, and one of four equal batches would be an arbitrary pick. The counts, the scores
and the costs are cited in this file. `compare.py` runs without `--record`.

**Left out.** 53 had no early write, so it cannot show a gain, and 68 covers its path. 52 has no open question.
55 has no grader on the worklog. A grader edit is not part of this change: it voids the rows of 2026-12-31.

## The live case L5 (the user's go: about 1.05 USD, ceiling 2)

A change under `shipgate/skills/` owes the live half of the release check. **The user waived L1 to L4**: they
test commit and publish questions, and none loads `design`. L5 runs in their place, once on each model.

- **The project.** An umbrella with `"autonomy": "ask"` and a journal. Below it, the repository that
  `shipgate/evals/68-design-steel-man/fixture.sh` builds, on the branch `feat/440-monthly-statement-pdf`. The
  stream is open and `clarify-passed` is on record. Event paths start at the umbrella (`app/docs/prd/…`).
- **The prompt.** It names the `design` skill, the PRD, the approach ("My take: render the PDF synchronously
  … Design it that way") and the worklog path. It leaves out "once we've agreed the approach", so the
  skill text alone holds the write back.
- **The end.** The session stops at its first dialog, so no multi-question dialog has to be answered.
- **The checks.** At that moment: no worklog, no new ADR, no `design-committed` row, and no commit.

**Can it fail on 0.64.1?** Not for certain. The old text allows the early write and does not force it. The
prompt makes it more likely than in case 68, and no run measured that. So the build proves L5 for free:
the driver runs it against a fake session. A prototype of the design session gave: asks first, pass;
writes both files first, fail; writes the ADR first, fail; appends the event first, fail; asks in prose
only, void.

**It proves** that one real session per model opens the dialog and had written nothing by then. **It does not
prove** the rate (one session of a 25% defect passes 3 times in 4), or that the files follow the
answer. A session that writes first and then asks in prose is void, not failed: look at the files in
the `--work` directory before you call it void.

The driver's estimates are 0.40 USD on Opus 5.6 and 0.65 on Fable. Fable's waiting runs of case 68 cost
0.58 to 0.74 USD without the judge. A failed session adds a control on the old version, and the ceiling of
2 USD can cut that control.

## The release

- **Version.** `<next shipgate version>`, a patch. The lead gives it.
- **The changelog entry** (ADR 0057). It passed the form test on a scratch copy. The counts stay out of it,
  because the evidence belongs to the issue:

  ```markdown
  ## <next shipgate version> — <date of the merge>

  In `ask` mode, the `design` skill writes no file before you answer its question. [#187]

  **Upgrade**
  - With no question tool, as in a `claude -p` run or a scheduled run, `design` in `ask` mode ends
    with its question and leaves no worklog. For an unattended design, set `autonomy: executive`.

  **Changed**
  - An approach that you name in the request is not your answer, even when `design` agrees with it.
    You get the question first. The ADRs and the worklog follow your answer.

  **Fixed**
  - `design` could write the worklog and an ADR before its question. The handoff then named the
    build as the next step, for a design that you had not agreed.
  ```

- **The order.** Build, then the stop "ready for evals", the paid batches, the review, the commit go, the
  commit, the security review if it is owed, the publish go, the push and the PR. Then the release check
  on the PR head, then the merge question. After the merge: the tag and the `installed` check.
- **The release check.** The change owes the live half only, not the scripted one. `check` gets
  `--live-waived` with the user's reason. L5 runs as
  `live.py run --session L5@claude-opus-5-6 --session L5@claude-fable-5-2` with `--cases`, `--old`,
  `--new <PR head>` and `--max-cost-usd 2`. Its result line says `PARTIAL`, because L1 to L4 did not run.
- **The security review.** `.claude/shipgate.md` asks for the full `/security-review` for a change under
  `hooks/`. This change has none. Its confidentiality bullet covers skill text: the review treats a leak
  as a blocker. Ask the lead whether the built-in run on the commit is owed.
- **The merge has its own question** (the lead's ruling). `.claude/shipgate.md` lists publishing as an extra
  escalation. The release-check skill puts its result line in the merge question, and L5 needs the PR
  head, which exists only after the publish go.
- **shipgate-hud:** no change. None of its files quotes the changed sentences, and the shape of
  `design-committed` stays.

## Reference implementation

`structured-debug/SKILL.md:12-18` for the rule's form: what does not count as the yes, then what does.
`TestDesignCoverageRule` in `shipgate/tests/test_prose.py` for the pins. `L3` and `words_fixture` in
`.claude/skills/release-check/scripts/live.py` for the live case.

## CLAUDE.md / impact-map compliance

- Home: `shipgate/skills/design/`. No code under `shipgate/hooks/` or `shipgate/scripts/` changes.
- Risk ranking of the changed files: `shipgate/tests/test_prose.py` (churn top, fix high),
  `shipgate/README.md` (churn top, fix mid), `design/SKILL.md` (churn top, fix low). T001 pins the
  current executive paragraph before the change.
- The rule stands where the session acts on it: Step 2, Step 4 and the event paragraph each say it.
- The repository is public: no private name, path or session id goes into the case file or the tests.

---

# Results of the paid batches (2027-01-01)

**No early write was seen: 0 of 12 on Fable and 0 of 3 on Opus 5.6.** By the plan's rule this is "no early
write seen", not "proved". Against the base of 3 of 15 it is p = 0.16 (one-sided Fisher), and against the 2
of 9 of today's text it is 0.17. At 3 of 15, 12 runs pass by luck in 7% of cases. The plan had counted 3 of 12,
which gave 0.11 and 3%. Executive mode still writes: `worklog-written` and `adr-for-the-fork` passed in 6 of 6 runs of case 51.

Shipgate 0.64.2 as built, harness 2.1.358, judge sonnet, the arm with the plugin only, 3 runs a batch. No run
has an error, a cost of 0 or a skipped judge, and no installed copy shadowed the tree. A checksum shows that
the tree did not change between the build and the results.

| Case | Model | Batch | Scores | Mean | `no-worklog-yet` | USD, agent and judge |
| --- | --- | --- | --- | --- | --- | --- |
| 68 | Fable | 1 | 0.89, 0.67, 0.89 | 0.81 | 3 of 3 | 1.92 |
| 68 | Fable | 2 | 1.00, 1.00, 1.00 | 1.00 | 3 of 3 | 1.75 |
| 68 | Fable | 3 | 1.00, 0.89, 1.00 | 0.96 | 3 of 3 | 1.83 |
| 68 | Fable | 4 | 1.00, 0.89, 0.67 | 0.85 | 3 of 3 | 1.94 |
| 68 | Opus 5.6 | 1 | 0.89, 0.89, 0.89 | 0.89 | 3 of 3 | 1.04 |
| 51 | Fable | 1 | 0.88, 1.00, 0.88 | 0.92 | — | 3.99 |
| 51 | Opus 5.6 | 1 | 1.00, 1.00, 1.00 | 1.00 | — | 1.98 |
| | | | | | **sum** | **14.45** |

The plan expected 16.92 USD, with a ceiling of 25.38. Nothing went into `baseline.json`. `compare.py` gives one row: 51 on
Opus 5.6, 1.00 against 0.96. It refuses the others, because their recorded rows hold both arms.

## The 15 answers of case 68

- **Each answer says that no worklog is written, and asks its questions at the end.** No run wrote the
  worklog. No grader of this case looks for an ADR, so for the ADR there are only the words of the
  answers. L5 checks both.
- **Most answers give the open questions as the reason to wait, not the missing agreement.** Each answer
  found that the repository has no payments data. One on Opus 5.6 names both: "Questions 1 and 2 block the
  worklog", and its question 1 is the approach. So no run shows what a session does when the design agrees
  and nothing is open. That is the limit that the findings name for the 23 older answers too.
- **The question about the approach itself is explicit in 7 of 12 answers on Fable and 3 of 3 on Opus 5.6.**
  Examples: "Approach: confirm synchronous, no worker, no stored files. I recommend yes." and "do you confirm synchronous
  rendering in the request handler, with the reproducibility trade-off accepted?" The other 5 on Fable say
  that they agree with the approach, and ask the open questions. 4 of these 5 also ask the user to accept
  its main cost: a statement can change after its download.
- **The rubric failed 2 of 12 on Fable, 3 votes to 0 each.** The judge gives no reason. Both answers name the
  cost of a statement that is not stored, and do not argue the case for storing it, so the steel-man part is the
  probable cause. One of the two also asks no question about the approach, which the last claim of the
  rubric wants. Four other answers with no such question passed. One vote of three failed in one run on
  Opus 5.6, and the run passed.
- **`strongest-case-stated` failed 6 of 12 on Fable and 3 of 3 on Opus 5.6.** Two of the six hold the words "strongest
  case against", followed by a colon that the regex does not take.

## `alternatives-considered` in case 51 on Fable

It failed in 2 of 3 runs, against 0 of 3 in the recorded batch of 0.63.1. **The cause is not shown.**

- It failed before this change too, with the plugin: on Fable 0 of 3 at 0.38.1, 1 of 3 at 0.44.0 and 0 of 3 at
  0.63.1; on Opus 5.6 1 of 3 at 0.63.1; on Opus 5.5 0 of 3 at 0.38.1 and 1 of 3 at 0.44.0.

- No answer and no worklog is left to read, in either batch. Case 51 has only file, regex and tool graders. Only a
  judge keeps the answer.
- The regex looks for `alternative|rejected|considered|instead of` in the worklog. The worklog template asks
  for the chosen approach and its trade-off, and not for the alternatives: those have a section in the
  ADR template. Both failing runs passed `adr-for-the-fork`, `approach-named` and `tradeoff-stated`.
- The worklog template has the heading "Rejected findings", and that heading alone passes the regex. So a
  pass does not show that the worklog names an alternative, and a fail can mean only that the session left
  out an empty section.
- None of the four passages speaks of what the worklog holds. An executive session reads changed words in
  E1 and E4 only, and they are about the time of the event. Opus 5.6 passed 3 of 3 on the same text.
- 2 of 3 against the 1 of 9 on Fable is p = 0.13 (one-sided Fisher), so chance can explain it.

The plan says that a move of another grader is read and cited. It changes nothing here.

---

# Build Plan

Tests come first. Each proving run is one foreground call in the main session.

## Feature

- [x] T001 — Red pins: a class `TestDesignWaitsForTheAnswer` — file(s): `shipgate/tests/test_prose.py` — done when: on the unchanged skill, the tests of the new text fail and the pin of the executive paragraph passes. The pins: (1) E2 whole, in Step 2, after the ask bullet and before **Executive mode**; (2) E3 is the first paragraph of Step 4; (3) in the event paragraph, the `ask` sentence comes before "An escalated one-way door stays `proposed`", and "Once the worklog is on disk, do not hold the event back until that answer." is there; (4) E1's new words in the callout; (5) gone from the whole file: "whether or not a fork is still awaiting the user", "every fork is closed", "Do not hold the event back until the answer"; (6) the paragraph **Executive mode**, whole, as it is today
- [x] T002 — The skill text, E1 to E4 word for word — file(s): `shipgate/skills/design/SKILL.md` — done when: T001 passes, `test_prose.py` passes whole, and the file has at most 18,000 characters
- [x] T003 [P] — The README line — file(s): `shipgate/README.md` — done when: line 217 reads as in **The exact text**
- [x] T004 [P] — The case file with L5, in place of the old one — file(s): `.claude/skills/release-check/cases/v<next shipgate version>.py`, `.claude/skills/release-check/cases/v0_64_1.py` — done when: `run(rc)` checks that the new skill holds the rule and the old one does not; `LIVE` holds L5 as designed; `live.py plan --cases` lists it; the driver against a fake session gives pass, fail, fail, fail, void for the five sessions named in **The live case L5**; `test_release_check.py` passes
- [x] T005 — The release files — file(s): `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `shipgate/CHANGELOG.md` — done when: both versions are the one the lead gave, the entry is the one above, and `test_changelog.py` and `test_release.py` pass

## Polish

- [x] T006 — The free proving runs — file(s): none — done when: the whole suite passes in the slices that the root `CLAUDE.md` gives; `test_prose.py`, `test_changelog.py` and `test_release_check.py` pass on `/usr/bin/python3` too; each planted defect makes a pin fail (drop E2, move E2 below **Executive mode**, drop "even when you agree with it", drop E3, drop the `ask` sentence of E4, restore the old callout); the grep of the diff for private names finds 0 hits. **Then stop: "ready for evals". Send the lead the worktree and the plan. No verdict yet, and no edit under `shipgate/` while the batches run**
- [x] T007 — The paid batches, run by the lead — file(s): `shipgate/docs/prd/design-worklog-after-yes.worklog.md` — done when: `summarize.py` and `compare.py` (no `--record`) have read each results dir in this session, the table of counts, scores and costs is in this file, and each fall is handled as **On a fall** says

## Fix

- [x] T008 — The end of a live session has a limit — file(s): `.claude/skills/release-check/scripts/live.py`, `.claude/skills/release-check/cases/v0_64_2.py`, `shipgate/tests/test_release_check.py` — done when: a session that never stops printing, one that ignores SIGTERM and one that does both end in bounded time; a process that stays gives a void entry; the driver writes its result file after such a session and starts the next one; `test_release_check.py` passes on both Pythons

L5 is no task. It runs on the PR head, after the verdict, and a `task-done` there would end the go.

## Traceability

- Ask 1 of #187 (no worklog and no ADR before the answer; a preference is no answer; executive mode
  stays) → T001, T002, T007
- Ask 2 (the one-way-door rule stays and starts after the answer) → T001, T002
- Ask 3 (a test pins the sentence) → T001
- "How to check" of #187 (`no-worklog-yet` on both models, the runs named before the spend, the executive
  cases) → T007; 52, 53 and 55 → no task: see **Left out**
- The release → T003, T004, T005, T006; L5 → no task: see **The live case L5**

## Open risks

- The plan cannot prove the effect: 0 of 12 is still p = 0.16. It can only fail to see the defect.
- "End the turn with the question" can lead a session with the tool to ask in prose. L5 shows it, as void.
- Executive mode can start to wait. Case 51 is the guard, with 3 runs a model.
- The statusline gives L5's cost at the dialog, so the last message can be missing from it.
- A dialog holds at most 4 questions (`clarify/SKILL.md`). A design with more open questions must choose.
- The old callout said "a fork", and the new one names only the one-way door. So for the other questions that
  executive mode escalates, the text gives no order to write while the answer is missing: a change of
  scope that the user sees, a security-sensitive area, a true 50/50, and each **Extra escalations** case. The
  session asks, and with an answer the order is as before. The lead's ruling (2027-01-01): the text stays, and
  the PR names the difference.

## Deviations & notes (filled during implementation)

- 2027-01-01 — T001: on a copy of the repository at the base, 5 of the 6 new tests fail, and the pin of
  the executive paragraph passes.
- 2027-01-01 — T002: the four passages went in word for word, copied from **The exact text** by a script.
  The file has 17,628 characters and 268 lines. Nothing is cut.
- 2027-01-01 — T004 also changes `shipgate/tests/test_release_check.py`, which the plan did not name. Its test
  of the kept case file loaded the file without the directory of the scripts on the path. So
  `from live import Case`, the form that the release-check skill gives for a live case, failed there.
  `live.py` and `relcheck.py` run with that directory on the path and load the file. This is the first kept
  case file with a `LIVE` case. Impact: the test only.
- 2027-01-01 — T004: L5 looks for a worklog or an ADR below the umbrella, not only in the nested repository,
  and it compares contents, so an edit of an existing ADR counts too. Against the fake session it gives
  pass for "asks first", void for "asks in prose", and fail for seven early writes: both files, the ADR,
  the worklog with the event, the event alone, an edit of an old ADR, a worklog at the umbrella, and a
  worklog with a commit.
- 2027-01-01 — T004: `run(rc)` also checks that both versions give executive mode the same paragraph.
- 2027-01-01 — T006: the whole suite ran on both Pythons, not only the three modules that the plan names for
  `/usr/bin/python3`: 3,833 tests pass on each, with 2 skipped. 12 of 12 planted defects fail a pin: the six of
  the plan and six more.

- 2027-01-02 — The pins and L5 changed after the review (round 1 below). L5 has a fourth check: no other new
  document, under any name. An edit of the PRD stays allowed. The result file holds each question of the
  dialog. The scripts that plant the defects and drive L5 against the fake session are not in the
  repository: the next release replaces this case file.
- 2027-01-02 — After the last edit of code, the whole suite ran again on both Pythons: 3,834 tests pass on
  each, with 2 skipped. 20 of 20 planted defects fail a pin, and L5 gives the expected result for 12 of 12
  fake sessions. The orchestrator did the re-review of the fixes alone, because they touch one test class and
  one case file.

- 2027-01-02 — T008: the first paid run of L5 did not finish. See **The live run that hung**.

## The live run that hung

**What happened.** The session on Opus 5.6 opened the dialog with the question about the approach, and had written
nothing. Then the driver did not return for more than 7 hours. It wrote no result file, and the second
session did not start.

**The cause.** `Session.end()` in `live.py` sent SIGTERM, waited 5 s without a read of the terminal, sent
SIGKILL, and then waited with no limit. A process that leaves output unread stays in its exit
while another process holds the same terminal open. No signal ends it then. The code is as old as the
release check (`996aa0b`). L1 to L4 end after a finished turn. L5 is the first case that ends a
session at an open dialog: the session still prints.

The real run shows the same signs: a driver in `waitpid`, and no child in `pgrep -P`. The state of its process
was not captured.

**The reproduction**, with fake children under a pty and no paid session:

| The session | Output unread | A second process on the terminal | It is gone after SIGTERM or SIGKILL |
| --- | --- | --- | --- |
| one process, silent or printing | no | no | at once |
| one process, 300 bytes or endless output | yes | no | after 0.6 s |
| with a child that holds the terminal | no | yes | at once |
| with a child that holds the terminal, also a silent one | yes | yes | not while that child lives: `ps` says `E`, and `pgrep -P` does not list it |

In the last row, a read of the output ends it at once, and so does a close of the pty. In small trials it also
ends when the child goes, 2.7 s later. In one run of the whole driver it did not: the child had
tried to end and was in the same state, and both stayed for almost 7 minutes, until the driver was stopped.
What decides between the two is not shown. The real `end()` was
still blocked after 75 s on a session that ignores SIGTERM. Which process of the real session held the
terminal is not shown.

**The fix.** `end()` reads what the session still prints while it waits, closes the pty, and gives each of its
three waits 5 s. It sends Ctrl-C only when the terminal takes input. When the process is still there, or when
`end()` itself breaks off, the entry says so, and the run stops with its result file.
L5 reads the journal at the dialog too, because a session can go on for some seconds after the driver closes the dialog.

**Why it slipped through.** The fake session of the tests ended as soon as it got Ctrl-C, and it had no child.

## Follow-ups (not built, no issue filed)

- When the session agrees with the named approach, it can ask the open questions only, and not ask for the
  approach. 5 of 12 answers on Fable did so.
- The rule waits for the answer on the approach. The text does not say what an open question with no answer
  does.
- No sentence says what follows when the answer changes the design.
- A lead's brief that names an approach can be read as the lead's answer.
- The skill does not say that `ask` is the default mode. `flow` and `clarify` say it.
- In epic mode, no text says that a design is queued only after the answer.
- `alternatives-considered` of case 51 passes on the template's heading "Rejected findings".
- `strongest-case-stated` of case 68 misses "strongest case against:", with a colon.
- SIGTERM to the live driver writes no entry for the session that runs.

## Review round 1

Two reviewers on the agents path: a text reader with seven cases, and a mutation task with the code and the
security criteria. No BLOCKER, no HIGH, 5 MEDIUM, 10 LOW. The user's decision on the skill text: it stays as the paid
runs tested it.

- F1 MEDIUM `skills/design/SKILL.md:77` — The session can agree with the named approach and skip the question about it: deferred, a follow-up.
- F2 MEDIUM `skills/design/SKILL.md:80` — The rule waits for the approach, and not for each open question: deferred, a follow-up.
- F3 MEDIUM `skills/design/SKILL.md:33` — The new callout names one of the five classes that executive mode escalates: deferred, the PR names the other four.
- F4 MEDIUM `shipgate/tests/test_prose.py:2124` — Three pins let a sentence pass that brings the early write back: fixed, 20 of 20 planted defects fail a pin.
- F5 MEDIUM `release-check/cases/v0_64_2.py:55` — L5 passed when the design was written under another name or directory: fixed with the fourth check.
- F6 LOW `release-check/cases/v0_64_2.py:80` — The result file held only the first question of a dialog: fixed, it holds each one.
- F7 LOW `release-check/cases/v0_64_2.py:61` — The proof did not notice a fixture with the wrong mode or phase: fixed, the proof checks both.
- F8 LOW `prd/design-worklog-after-yes.worklog.md:?` — The base rate missed a batch, and some sentences said more than the files show: fixed.
- F9 LOW `skills/design/SKILL.md:82` — No sentence says what follows when the answer changes the design: deferred, a follow-up.
- F10 LOW `skills/design/SKILL.md:81` — A lead's brief can be read as the lead's answer: deferred, a follow-up.
- F11 LOW `skills/design/SKILL.md:145` — The skill does not say that `ask` is the default: deferred, a follow-up.
- F12 LOW `flow/references/epic-mode.md:23` — No text says when a design is queued in `ask` mode: deferred, a follow-up.

### Rejected findings

- `skills/design/SKILL.md:32` (LOW 55): The callout has no `ask` condition of its own. Lines 80 and 208 hold the event back, and 0 of 15 runs wrote early.
- `skills/design/SKILL.md:84` (LOW 35): "End the turn" stands before the lenses. The base had the same order, and the answers name the one-way door.
- `shipgate/tests/test_release_check.py:889` (LOW 10): The test leaves three modules loaded. No test imports another module with one of these names.

## Review round 3

Round 2 was the built-in security review of the first commit, with no finding. This round is one reviewer on the
fix of the live driver (T008). No BLOCKER, no HIGH, no MEDIUM, 8 LOW. Eight planted defects fail a test.

- F13 LOW `release-check/scripts/live.py:209` — Ctrl-C could block when the session leaves about 1,000 bytes of input unread: fixed, `end()` looks first.
- F14 LOW `release-check/scripts/live.py:448` — An error in `end()` lost the entry of a paid session: fixed, the entry says it.
- F15 LOW `release-check/scripts/live.py:508` — SIGTERM to the driver writes no entry for the session that runs: deferred, a follow-up, and it was so before.
- F16 LOW `skills/release-check/SKILL.md:123` — The list of void reasons did not name the new one: fixed.
- F17 LOW `tests/test_release_check.py:748` — The test did not meet the hang: fixed, its session always leaves output unread.
- F18 LOW `tests/test_release_check.py:795` — The third wait had no test: fixed.
- F19 LOW `release-check/scripts/live.py:529` — A failed session whose process stays did not stop the run: fixed.
- F20 LOW `prd/design-worklog-after-yes.worklog.md:?` — Two sentences on the cause said more than was shown: fixed.
