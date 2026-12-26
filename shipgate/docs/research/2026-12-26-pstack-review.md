---
title: The public plugin pstack against pandora — what to add, and what to leave
date: 2026-12-26
status: research note — analysis and a plan for the user's decision; nothing is built and no issue is filed
sources:
  - https://github.com/cursor/plugins/tree/3f7f415a49/pstack (MIT licence, by poteto; plugin version 0.15.51)
  - https://code.claude.com/docs/en/skills (the section "Run and verify your app")
  - shipgate/docs/research/2026-12-07-batch5-triage.md
  - shipgate/docs/research/2026-12-10-unhobbling-agent-harnesses.md
  - "#37 (the follow-up bar and the wait list), #106"
  - this repository's flow journal and merged worklogs, read-only
---

# pstack against pandora

Marks: **[src]** read in pstack at commit 3f7f415a49. **[here]** counted or read in this
repository on main at f246d7b (shipgate 0.63.1, shipgate-hud 0.15.2, astrolabe 0.5.1).
**[seq N]** is a row of this repository's flow journal. pstack paths start at `pstack/`.
Pandora paths that start with `skills/`, `agents/` or `evals/` are under `shipgate/`.

## Result

pstack is a large set of prompts for one person's way of work. It has 60 skills, 22 playbooks,
2 agents and one automation of 3 skills **[src]**. It has no hook, and no file reports a
measurement of pstack itself **[src]**. Of its 87 parts, pandora covers 43 in full and 28 in part;
5 are not covered and 11 do not fit. Seven ideas are worth a place in a plan. None passes #37's
follow-up bar today.

1. **A release check that lives in the repo.** Live checks found 3 defects that the suite and the
   review had passed. The method and its 7 named scripts are outside the repo.
2. **The control of a paid eval batch, named before the spend.** Two batches had
   one. No file in the repo asks for it when a batch compares two plugin versions.
3. **The fact a change is safe because of, with its proof.** Three designs here rested on a fact
   that did not hold.
4. **A proof mark on a review finding.** Take the mark and the rerun. Do not take pstack's rule
   that drops each finding with no run.
5. **One row for a measured number in `verify`.** One timing here was void, and one changed its
   verdict between two runs.
6. **Enforcer first.** Ask for a check before a text rule. The reason is that a check cannot be
   skipped. The local before-and-after counts do not prove more than that.
7. **One test for private forms over the whole repo.** The rule covers every file. The tests for
   private forms read 8 of 788 files.

The numbers are ranks, by evidence. The order to build is another one: see **The plan**.

## The three hypotheses

| Hypothesis | Verdict | Why |
| --- | --- | --- |
| A finding survives only when a run proves it (`interrogate`) | **Holds in part** | The mark and the rerun fit. The drop rule does not. pstack tells a reviewer to leave out all that it did not run (`skills/interrogate/SKILL.md:19`) **[src]**. Pandora's reviewer reports everything, and a later pass filters (`agents/code-reviewer.md`, "coverage, not filtering"). Another strict rule was tried here on 2026-09-02, "default refuted when uncertain". It killed 33 findings, and the coordinator revived 8 of them (24%) on evidence (`docs/prd/workflow-orchestration.worklog.md:127-130`). That is an analogy, not a test of pstack's rule. Many findings here are about texts, types and rules, which no run can show |
| The eval playbook's control arm, preregistration, negative control and blinding | **Holds in a smaller form** | Most of it is here. The recipe for an old version exists (`.claude/skills/run-evals/SKILL.md`, "Testing an older plugin version"). `evals/README.md:316-318` asks for a run on the unchanged tree when a row comes from another harness. A written plan is a habit, with a column "A fall changes" (`docs/prd/skill-diet.worklog.md:330`). Gap: no text covers a compare of two plugin versions, and none asks for the plan. The negative control exists (the `guards` set and the negative probes). Blinding is mostly there: 0 of 31 eval prompts name an eval, a grader or a judge **[here]**. A judge from another vendor is not a fit |
| The one fact a change is safe because of, with a ladder of proof (`blast-radius`) | **Holds**, in another place | The home is the design, not `route-and-map`. The map lists what a change reaches, before the change exists. The fact is known when the design is written, and the reviewer attacks it |

The three smaller ideas: the benchmark checklist holds as one row (item 5). The table of rule and
enforcer holds as one question at Capture (item 6), not as a table. Cutting prose by ablation is
already done here, and more strictly (ADR 0042).

## What the quick read missed

- **The project verification skill** (`skills/create-verification-skill/SKILL.md:27-40`) **[src]**.
  It is the best match for a real gap: this repo's release check (item 1).
- **A verdict covers a patch, not a commit** (`skills/poteto-mode/playbooks/shipping.md:7`)
  **[src]**. It was worth a check here. The check found no case, so it is not taken.
- **Delete the text once a check holds the rule** (`skills/no-prose/SKILL.md:20-25`) **[src]**. It
  goes into item 6.
- **Test the premise that two failed fixes share** (`skills/principle-attack-the-premise/SKILL.md`)
  **[src]**. Pandora has the stop, but not the test. It waits, with a trigger.
- **Read adherence from the trace, never from the report** (`playbooks/eval.md:22`) **[src]**. It
  goes into item 2.

## The inventory and the comparison

One row per skill, playbook, agent and automation. **Mechanism**: T text only, S script, F subagent
fan, M several vendors' models, X external tool. **Class**: **S** covered, as strong or
stronger; **P** covered in part, with the gap named; **N** not covered; **F** not a fit, with the
reason.

### Skills, without the principles (36)

| pstack | What it does | Mech. | Pandora: file and rule | Class |
| --- | --- | --- | --- | --- |
| architect | Sketches types and module borders before code | T, F | `skills/design/SKILL.md`, "one per philosophy"; `skills/implement/SKILL.md`, "Declare only." | S |
| arena | N candidates for one task; picks a base and grafts | F, M | `skills/design/SKILL.md` compares three blueprints, "Read all three blueprints". The judge from another vendor needs other vendors' models | F |
| automate-me | Mines chat history and writes a personal mode | F | Outside the scope. shipgate's retro reads counts, no transcript (ADR 0048, ADR 0049) | F |
| benchmark-checklist | Seven questions for a measured number | T | Root `CLAUDE.md` holds the A/B rule for this repo only. `skills/verify/SKILL.md` has no claim row for a number | P |
| blast-radius | Finds what breaks elsewhere; proves the one safety fact | T | `skills/route-and-map/SKILL.md` computes the reach from the import graph, which is stronger. Gap: no safety fact, no proof by a run | P |
| bro | Restates the last message in plain words | T | The `writing_style` setting and the repeated callout (ADR 0006) | S |
| correct | Makes a repeated mistake impossible, at the highest level that works | T | `skills/retro/SKILL.md` maps "a repeated deviation" to a kind of fix. Gap: no text says that a check comes before a text rule | P |
| create-formal-verification-skill | Checks one property with a model checker or a prover | X | None. One property here was checked by all short sequences instead (`docs/prd/commit-go-scope.worklog.md:916`) | N |
| create-verification-skill | Writes a project skill that drives the real app | T | For users: Claude Code ships `/run-skill-generator` and `/verify`. For this repo: `evals/two-turn/` drives one flow. Gap: the release check | P |
| figure-it-out | Designs a workflow when no playbook fits | T, F | `skills/flow/SKILL.md`, "Scale ceremony to the change" | S |
| how | Explains a subsystem | F | `agents/code-explorer.md`; `skills/flow/references/explore-fan.md`, "read the files they flag yourself" | S |
| in-your-own-words | Restates the user's goal | T | `skills/clarify/SKILL.md`, "anchor the *why*" | S |
| interrogate | Adversaries break a change; a rerun proves each finding | F, M | `skills/review/SKILL.md` Steps 1 and 2; refuters on the workflow path. Gap: a finding names no run | P |
| ketchup | Catches the user up and lists the open calls | T | `journal.py status`, `handoff` and `digest` compute it (ADR 0021, ADR 0030) | S |
| ketchup-video | The same as a silent video | X | Outside the scope | F |
| maintain-formal-verification-skill | Keeps the formal check in line with the code | X | None, as above | N |
| maintain-verification-skill | Keeps the verification skill in line with the app | F | Claude Code's `/verify` records its own recipe. For this repo it goes with the release check | P |
| make-bot-ui | Builds a web page that wakes a bot | X | Outside the scope | F |
| no-comments | A hostile reviewer deletes comments | F | `skills/model-tiers/SKILL.md`, "Comments only for what the code cannot say". Gap: no separate pass. No evidence | P |
| no-prose | Turns prose into checks; prunes the rest by a blind test | T, M | ADR 0042: a cut needs an ablation on both session models, which is stronger. Done in #32. Gap: as `correct`, the check first and then no text | P |
| poteto-help | Points a question to a skill | T | `skills/flow/SKILL.md` finds the phase from the journal | S |
| poteto-mode | The router and the standing rules | T, F, M | `skills/flow/SKILL.md`; hooks hold the gates | S |
| recall | Rebuilds the state of recent work from chats | F | `skills/knowledge-base/SKILL.md`, "Report an empty recall"; the status brief (ADR 0024) | S |
| reflect | Turns a session's lessons into skill edits | T | `skills/knowledge-base/SKILL.md`: the ledger takes a lesson the moment it shows, Capture triages it. Gap: as `correct` | P |
| reframe | Teaches the expert words for the thing in work | T | `skills/clarify/SKILL.md`, "domain words used precisely?"; the glossary. Gap: no search for outside terms. No evidence | P |
| setup-pstack | Writes the model per role | T | `skills/setup/SKILL.md`; settings per key and layer (ADR 0028) | S |
| sharpen | Makes a prompt deeper | T | `skills/clarify/SKILL.md`: a coverage scan and a PRD with measurable criteria | S |
| show-me-your-work | An append-only decision log, checked at the end | S, F | The journal is an append-only event store (ADR 0001). It checks a run against the hook's log (ADR 0033) | S |
| statechart | Draws a checked model as a chart | S, X | None. No evidence | N |
| swarm | Fans out N workers and joins the reports | F | The explore and review fans; `skills/model-tiers/SKILL.md`, "delegation multiplies cost" | S |
| tdd | Failing test first, when it is cheap | T | `skills/verify/SKILL.md`, "A test that has never failed proves nothing" | S |
| teach | Explains code with small drawings | T | Outside the scope | F |
| technical-writing | A writing standard for docs | T | The `ste-80` callout; ADR 0057 for the changelog, with a test of its form | S |
| typescript-best-practices | 16 TypeScript rules | T | astrolabe, "Non-negotiables" and its three references | S |
| unslop | A list of AI writing tells | T | The `ste-80` callout. Gap: no list of tells. No evidence | P |
| why | Finds the reason from commits and PRs | T | `skills/structured-debug/SKILL.md`, "Trace the provenance"; ADRs as the record | S |

### Principles (24), all text only

| pstack | Pandora: file and rule | Class |
| --- | --- | --- |
| attack-the-premise | `skills/implement/SKILL.md`, "the same approach has failed twice"; `skills/review/SKILL.md`, "Cap the internal loop at two rounds". Gap: nobody writes down and tests the shared premise | P |
| boundary-discipline | astrolabe, "Validation at exactly two boundaries" | S |
| build-the-lever | `scripts/signals.py`, `scripts/journal.py` and the eval scripts are such tools. Gap: the release check's scripts live outside the repo | P |
| encode-lessons-in-structure | As `correct` | P |
| exhaust-the-design-space | `skills/design/SKILL.md`: the full fan for a genuine fork | S |
| experience-first | `skills/clarify/SKILL.md`, "what job the user is actually hiring this feature to do". Gap: no rule on the quality of the experience. No evidence | P |
| explain-the-number | As `benchmark-checklist` | P |
| fix-root-causes | `skills/structured-debug/SKILL.md`, "Prove it counterfactually" | S |
| foundational-thinking | `skills/implement/SKILL.md`, "Types round" | S |
| guard-the-context-window | `skills/design/SKILL.md`, "Hand off to a fresh session"; the context nudge (ADR 0022) | S |
| laziness-protocol | `skills/design/SKILL.md`, "Don't gold-plate" | S |
| make-operations-idempotent | No rule in shipgate or astrolabe. No evidence | N |
| migrate-callers-then-delete-legacy-apis | `skills/implement/SKILL.md`, "update them atomically in the same change" | S |
| minimize-reader-load | `agents/code-reviewer.md`, "Needless complexity, duplication". Gap: no word on layers or hidden state. No evidence | P |
| model-the-domain | astrolabe, "make illegal states" in its first sentence; the shape lens (ADR 0037) | S |
| never-block-on-the-human | `skills/flow/SKILL.md`, "The executive contract" | S |
| outcome-oriented-execution | `skills/implement/SKILL.md`, "parallel-change + deprecation". Gap: no text on planned breakage. No evidence | P |
| prove-it-works | `skills/verify/SKILL.md`; a run is observed, not claimed (ADR 0033) | S |
| redesign-from-first-principles | `skills/clarify/SKILL.md`, "first-principles", tests a stated limit. Gap: no rule to redesign as if the new need was always there. No evidence | P |
| separate-before-serializing-shared-state | One worktree per stream; `skills/verify/SKILL.md`, "no shared file, port or test database", for runs only. Gap: no design rule for product code. No evidence | P |
| sequence-verifiable-units | `skills/implement/SKILL.md`, "Verify before you check the box" | S |
| subtract-before-you-add | `skills/design/SKILL.md`, "via-negativa" | S |
| test-behavior-not-implementation | astrolabe, "Question low-value tests that only assert mocked implementation details" | S |
| type-system-discipline | astrolabe, "Shape rules" | S |

### Playbooks (22)

| pstack | What it does | Mech. | Pandora: file and rule | Class |
| --- | --- | --- | --- | --- |
| authoring-a-skill | Writes or edits a skill | T | ADR 0039, ADR 0041 and ADR 0042, with size, prose and trigger tests | S |
| autonomous-run | Works alone until a predicate holds | T, F | Claude Code has `/loop` and `/goal`. The note of 2026-12-10 rejects `/goal` in place of the gates | F |
| autopilot-full | One owner per PR, up to the merge | S, F | The merge without the user runs against ADR 0023: the go is the user's | F |
| autopilot-stack | The same with stacked PRs, no merge | S, F | `skills/flow/references/epic-mode.md`: one issue, one PR, one review | F |
| babysit | Drives a PR to merge-ready | S | `skills/review/references/publish.md`, "The review-feedback cycle"; the watcher is project config. Gap: no watcher of its own. No evidence | P |
| bug-fix | Reproduces, finds the cause, fixes | T, F | `skills/structured-debug/SKILL.md`, "one variable at a time" | S |
| eval | A blind test of a skill change | F, M | `.claude/skills/run-evals/SKILL.md`, `evals/README.md`; a baseline per model (ADR 0034). Gap: no text covers a compare of two plugin versions, and none asks for the plan | P |
| feature | Builds behaviour from a named shape | T, F | `skills/flow/SKILL.md`, the whole flow | S |
| hillclimb | Improves one metric in a loop | T, F | None. No evidence that a flow needed it | N |
| investigation | A read-only answer | T | `skills/route-and-map/SKILL.md`, "Standalone asks" | S |
| multi-phase-plan | A plan as a checklist per PR | T | `skills/design/SKILL.md`, the Build Plan; epic mode | S |
| opening-a-pr | Small commits and a short PR text | T | `skills/review/references/publish.md`, "Use the canonical template"; the computed digest (ADR 0030) | S |
| pause-safely | Stops so that a new agent can resume | T | `flow-suspended`; `journal.py handoff` (ADR 0021) | S |
| perf-issue | Fixes a measured slowness | T, F | No path of its own. As `benchmark-checklist` | P |
| prototype | A throwaway build for one decision | T | `skills/flow/SKILL.md`, "run a spike or probe *before* the PRD" | S |
| refactoring | Changes structure, keeps behaviour | T, F | `skills/design/SKILL.md`, "pins the file's current behaviour before the change"; the parity gate of `review` | S |
| runtime-forensics | Reads a live process | T, X | `skills/structured-debug/SKILL.md`, "Observe the real system", names browser traces and a debugger. Gap: no CPU or heap profile. No evidence | P |
| session-pickup | Resumes another agent's work | T | The handoff brief is computed (ADR 0021) | S |
| shipping | Lands a checked stack | S, F | `skills/review/references/security-review.md`, "The briefed-pass hold"; a separate merge question for a hook change. Gap: a verdict names no patch | P |
| trace-forensics | Reads a captured profile | T, X | `skills/structured-debug/SKILL.md` names browser traces and logs only. No evidence | P |
| visual-parity | Pixel-exact match against a baseline | T, X | Screenshots per width before `task-done` (ADR 0031). Gap: a person or a model compares, not a diff. No evidence | P |
| worktree-cleanup | Removes old worktrees | S, F | `journal.py closeout` and `sweep`, from observed evidence (ADR 0025, ADR 0026) | S |

### Agents and the automation

| pstack | What it does | Mech. | Pandora: file and rule | Class |
| --- | --- | --- | --- | --- |
| comment-sicko | The reviewer of `no-comments` | T | As `no-comments` | P |
| poteto-agent | The default helper agent, with the standing rules in `worker.md` | T | `skills/model-tiers/SKILL.md`, "Built-in worker discipline", pasted into each brief | S |
| benny: setup-benny | Installs two chat automations | T, X | Outside the scope | F |
| benny: triage-issue-reports | Sorts one chat report, may file a ticket | T, X | Outside the scope | F |
| benny: reproduce-and-fix-issues | Reproduces a report in the UI, may open a draft PR | T, X | Outside the scope. Its rule that a fix needs a failing baseline is in `skills/verify/SKILL.md`: "Reproduce first (must fail)" | F |

**The count** (87 rows): 43 covered, 28 covered in part, 5 not covered, 11 not a fit.

pstack also has eleven guide pages, a Claude Code adapter and a triage reference for review bots.
They explain the rows above and add no mechanism. The adapter tells the agent to skip a step that
Claude Code cannot run, and to say so (`docs/harness/claude-code.md:61`) **[src]**.

## Where pandora is stronger

- **Gates in code.** pstack's rules are text, and it ships no hook **[src]**. Here hooks and the
  journal hold a commit, a push, a `task-done` and a PR event.
- **Observed runs.** pstack asks the agent to paste output. Here the hook's log confirms the
  command and its exit code (ADR 0033).
- **The user's go.** pstack lets an agent merge under a grant. Here only the user records a go
  (ADR 0023).
- **Measured text.** pstack describes a blind ablation and reports none **[src]**. Here a baseline
  holds a row per case and model with its cost (ADR 0034), and #32 cut text on it.
- **Computed reach and state.** The blast radius, the risk ranking, the handoff and the close-out
  come from scripts.

## The evidence

The sections have the numbers of the ranks.

### 1. The release check

- The project asks for a release check on each hook change (#37). No file in the repo says how to
  run one. `evals/two-turn/README.md` covers one flow.
- The journal names 7 check scripts in a directory outside the repo; one of them served two
  releases **[here]**. Five rows give their size: 32, 38, 50, 56 and 58 checks.
- **The live half found 3 defects** after the suite and the review had passed:
  - 0.28.0: auto mode refused the go that the design rested on. The check failed on both models,
    and the release got no tag **[seq 1989]**.
  - 0.28.1: 1 of 4 runs failed, because a refusal named no command. No tag **[seq 2094]**.
  - At 0.63.0, an older defect: a session named the first option `Go`, so a click cost one more
    dialog (`docs/prd/commit-go-scope.worklog.md:812-818`).
- The scripted half has no defect on record. The triage of 2026-12-07 says the same for the
  releases from 0.37.0 to 0.52.0 (`docs/research/2026-12-07-batch5-triage.md:456`). So the live
  half is where the value is.

### 2. The control of an eval batch

- 2026-11-29: a guard batch for the skill diet cost 45.42 USD. On Fable, case 45 fell from 0.87 to
  0.60, and case 46 scored 0.67 against 1.00 in the bare arm. The worklog says "No run separates
  them" (`docs/prd/skill-diet.worklog.md:1360`). Three batches on the version before, for the cells
  in doubt, then cost 11.26 USD (`:1391`).
- One batch had a full control before that: on 2026-10-12 the branch base ran on 23 cases the same
  day (`docs/prd/ste-writing-style.worklog.md`, the T001 note). It showed a drift of more than 0.10
  on 5 rows with no change of text.
- So a control for the cells in doubt cost about a quarter of the batch. The plan of the
  baseline that runs now has this form: "a 0.63.0 twin of 22, 23, 24, 26 is asked only if one
  falls" **[seq 8787]**.
- One batch has 3 runs per case and model. For the severity split in those runs the worklog gives p
  of about 0.23, "so chance can explain the split" (`:1463`). So a control can end with no answer,
  and the plan has to say what happens then.
- Two controls paid off in the live checks. One on 0.62.0 showed that a defect was not new
  **[seq 8459]**. One showed that a check no longer tests the fix, because the model behind a name
  had moved from Opus 5.5 to 5.6 **[seq 8473, seq 8475]**.

### 3. A safety fact that did not hold

| The design rested on | What showed that it is false | Cost |
| --- | --- | --- |
| The model may write the user's go (0.28.0) | The live check: auto mode refuses the write (`docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md`, amendment A) | Two releases with no tag, 0.28.0 and 0.28.1 |
| The new read in `authorize` turns no hold into a pass, because it "never raises" (`docs/prd/commit-go-scope.worklog.md:750`) | Review: a read of more than 5 seconds passes the command too | 1 HIGH and a fix round |
| `git update-ref -d` runs before `worktree remove` | A probe in the build: `worktree remove` then refuses, exit 128 **[seq 2166]** | The step order of ADR 0026 changed in the build |

### 4. How a finding was proved

- 64 of the 74 worklogs list about 1,400 findings with a severity. In a count of 1,375 of them, 26
  (2%) name a run, a probe or a repro **[here]**. So the record cannot say how a finding was
  proved.
- The journal's last state per finding key: 1,325 fixed, 302 rejected and 223 deferred
  **[here]**.
- Two HIGH findings describe what happens at run time. The record does not say how they were found:
  - a crafted heading made `authorize` pass its time limit, and the commit then passed
    (`docs/prd/commit-go-scope.worklog.md:919`);
  - a `cd` before the parallel form reached only the first command in sh and bash
    (`docs/prd/verify-parallel-form.worklog.md:303`).
- The scale tops out at reading: "80+ means verified by reading the code"
  (`agents/code-reviewer.md`). A refuter also reads: it cites "the file:line that disproves the
  claim" (`skills/review/references/review-workflow.js`).

### 5. A number that did not hold

- The first timing of the parallel test form is void: 550 s against 1,084 s. Its runs one by one
  started at a load of 21.74 on a 10-core machine (`docs/prd/verify-parallel-form.worklog.md:284`).
- #142: two A/B runs gave +4.0 ms and +5.3 ms against a bar of +5 ms. The lesson went into the root
  `CLAUDE.md`. No shipgate skill has it, so no other project gets it.

### 6. A text rule against a refusal

Two habits look like experiments. Neither proves an effect.

| Habit | The change | Before | After | What it shows |
| --- | --- | --- | --- | --- |
| A commit go is asked while one is in force (3 production journals) | A text rule in 0.54.0 | 55 of 76 pairs (72%) | 17 of 29 pairs (59%) | On pairs, chance can explain the fall (one-sided Fisher p 0.13). The habit was still common, and a refusal replaced the text in 0.63.0 |
| A deviation has no `kind` (this journal) | `append` refuses it from 0.54.0 | 80 of 203; but 0 of the last 30 | 0 of 91 | The habit had stopped before the refusal. The refusal guarantees the field "by construction" (ADR 0047) |

**A correction to merged texts.** `docs/prd/commit-go-scope.md:64-66`, ADR 0023 (amendment B) and
#37 compare 57% with 59% and say that the text rule changed nothing. The 57% is 55 of 96 gos, and
the 59% is 17 of 29 pairs. 20 of the 96 are the first go of a stream and are in no pair
(`docs/research/2026-12-07-gate-review-prep.md:501-509`). On pairs it is 72% and 59%. On
gos it is 57% (55 of 96) and 36%: 17 of 47, when each of the 18 streams in the recount on #106
adds its first go. On gos, chance does not explain the fall (p 0.01), but a stream also asked fewer
gos in the second window. So the data does not say that the text rule changed nothing, and it does
not prove that the rule worked. The decision of #106 can still stand: its trigger was 3 streams
with 3 or more gos, against a bar of 2, and that count does not use this share.

Capture mostly writes text. 66 of 110 `capture-done` rows name 174 destinations: 12 are
`CLAUDE.md`, 19 are skill files, 55 are a README or a changelog, and 1 is a test **[here]**. A
test can also land in the build before Capture, so the 1 is a lower bound.

### 7. Private forms

- The rule covers "any file here". The tests that check its forms read astrolabe's 7 files and
  `skills/lead/SKILL.md`: 8 of 788 tracked files **[here]**. For the rest, each session greps its
  own diff.
- The half that looks for real project names skips when `PANDORA_PRIVATE_NAMES` is not set. It was
  not set in this session's shell.
- No leak is on record. One review finding removed a teammate label
  (`docs/prd/commit-go-scope.worklog.md:944`).

### Evidence looked for and not found

- **Who found the HIGH of the commit-go build.** The record confirms one HIGH among four reviewers.
  It does not say which reviewer, or that a probe found it. Item 4 would record that.
- **A change that shipped after its last review.** 52 streams name the commit that the built-in
  security review read. In 49 the merged head is that commit. In the other 3, the later commits
  are one skill-text fix and two merges of main **[here]**.
- **A user or a flow that needed a loop on a metric, a formal check, a pixel diff or an
  idempotency rule.** Nothing in this journal.
- **Production data.** This note reads this repository's journal only. The production counts above
  come from merged documents.

## What pandora should not take

| Idea | Why not |
| --- | --- |
| Drop each finding that no run proves | It loses findings on types, rules and texts, which no run can show |
| Several vendors' models for review, design and judging | The flow runs on one vendor's models. No data here shows that a second vendor finds more |
| An agent that merges under a grant (`autopilot-full`) | Against ADR 0023 |
| A verdict bound to a `git patch-id` | 0 cases in 52 streams. Trigger: one product change that merges after its last ready verdict with no new review |
| Write down and test the premise of two failed fixes | The two-round cap and the sunk-cost rule already say stop. One case still took four rounds until a ruling ended it **[seq 2075]**. From 0.45.0 to the review of 2026-12-07, 0 of 44 cycles reached a third not-ready verdict (`docs/research/2026-12-07-gate-review-prep.md:63`). Trigger: a new stream that fails twice on one premise |
| A generator for a project verification skill in shipgate | Claude Code ships `/run-skill-generator`, and its `/verify` records a recipe |
| A formal model, a statechart, a metric loop, a pixel diff, a forensics playbook | No evidence of a need. Each adds a tool or a description |
| One skill per principle | Each description costs context in each session, or the skill never loads by itself. pstack turns that loading off for 59 of its 60 skills **[src]** |
| A table of each rule and its enforcer in `CLAUDE.md` | It is a second copy that drifts. The rule can name its test in its own sentence, as many already do |
| A hostile comment pass, a list of AI tells, chat automations, videos | No evidence, or outside the scope |

## The plan

**The bar.** #37 builds a follow-up only when it gives a wrong result or blocks a real flow. No
candidate does that today. So each build below is an exception that only the user can grant. The
last table names the home and the trigger of each one when the user keeps the bar.

Costs are for the with arm, 3 runs per case, from the table in `evals/README.md`. "Room" is the
space left in the size budget (ADR 0041), measured **[here]**. The first column is the rank by
evidence.

### Now, cheap (project files, no plugin release)

| Rank | Candidate | Target and change | Release, design | Cost | Measure | Bar |
| --- | --- | --- | --- | --- | --- | --- |
| 2 | **The control of a paid batch, named before the spend** | `.claude/skills/run-evals/SKILL.md` and `evals/README.md`: a batch starts from a plan, in the table form that the worklogs use, with a column "A fall changes". The plan names the control: the version before, for the cases that fall only, with the same harness and the same full model id. It says which runs do not count and what happens when 3 runs do not decide. The trace shows which text each arm opened. `evals/compare.py`: one line that counts the rows recorded on another plugin version, as it does for another harness | No bump, no hook. No design session | About 30 lines of text, about 10 lines of code and a test. No size budget on either file. The text costs 0 USD. A control costs one batch for each cell (case and model) that falls: 11.26 USD for 3 cells in the example | The next 3 paid batches name a control before the first run. No fall ends as "no run separates them" | Does not pass: no wrong result shipped. It writes down what two batches did |
| 7 | **A test for private forms over all tracked files** | A new module in `shipgate/tests/`: a home path, a session id or a mail address outside an allow rule fails the suite. It prints a loud line when the name list is not set | No bump, no hook. No design session | About 100 lines. Known hits to allow: 18 home paths in 10 files, 6 ids in 3 test files, 150 addresses in 69 files. 143 of the addresses use a reserved or example domain, so one rule covers them; the other 7 are the published author address in the 4 manifests. 0 USD | It fails on a planted form in a doc | Does not pass: 0 leaks on record. It is deterministic, and a public leak cannot be undone |

### Next release candidates (shipgate text)

| Rank | Candidate | Target and change | Release, design | Cost | Measure | Bar |
| --- | --- | --- | --- | --- | --- | --- |
| 3 | **"Safe because", with its proof** | `skills/design/references/worklog-template.md`: a section of 1 to 3 lines, each a fact, then the command or test that proves it, or "unproven". `skills/design/SKILL.md`, Step 4: one sentence that asks for a run when a run is cheap. The reviewer already gets the worklog, so its text does not change | Minor bump, no hook. No design session of its own | About 12 lines. Room: 1,056 characters in `design`; the template has no budget. Cases 51, 52, 53, 55, 68: 5.83 USD on Opus, without 53, which has no Opus figure; 15.21 on Fable | Over 10 designs: facts that turn out false after `design-committed`. Base: the 3 above | Nearest to the bar: one false fact made a merged version that could not work in auto mode. That defect is fixed |
| 4 | **A proof mark on a finding** | `agents/code-reviewer.md`: a finding gets a `Proof` line, the command and the output that shows the failure, or "read only". `skills/review/references/review-workflow.js`: an optional `proof` field that the refuter and the survivor keep. `skills/review/SKILL.md`, Step 2: rerun the command of each kept BLOCKER or HIGH. No finding is dropped for a missing run | Minor bump. No hook when the HUD's reader of the worklog ignores the mark; a short design checks that first | About 25 lines and a script test. Room: **22 characters and 1 line in `review`**, so Step 2 needs a swap of words, or a new budget in ADR 0041 and the skill-diet PRD. The agent has no budget. Cases 45, 46, 48, 70, 79: 12.00 USD on Opus, 21.63 on Fable | Over 10 reviewed streams: the share of BLOCKER and HIGH findings with a command (now unknown), and how many of those are later rejected | Does not pass. No false finding is on record as shipped |
| 5 | **A measured number** | `skills/verify/SKILL.md`, the table of claims: one row. "Faster" or "slower" needs both sides in turn, several runs, the median and the range, and a load below the core count. A gap inside the range is "no measurable difference". The work must have run | Patch bump, no hook. No design session | 1 row, about 350 characters. Room: 4,794. Cases 22, 23, 24, 26 as guards: 2.70 USD on Opus, 5.39 on Fable. No case measures the row | Timing claims in worklogs that give a range and a load | Does not pass. The void number was caught before use |
| 6 | **Enforcer first** | `skills/knowledge-base/SKILL.md`, Capture: before a rule goes into `CLAUDE.md` or a skill, ask if a test, a type, a lint or a hook can hold it. If yes, propose that check, seen red on the real case, and leave the rule out of the text. `skills/retro/SKILL.md`: the row for a repeated deviation names a check before a text line | Patch bump, no hook; fits one release with rank 5. No design session | About 8 lines. Room: 5,729 characters in `knowledge-base`, 9,119 in `retro`. Cases 38 and 43: 1.06 USD on Opus, 2.40 on Fable. No case covers `retro` | Of the next 20 captures that add a rule in text, how many name the check they looked for | Does not pass. The local counts prove no effect of either form |

### Needs the user's call (a new capability)

| Rank | Candidate | Target and change | Release, design | Cost | Measure | Bar |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | **A release check in the repo** | A project skill `.claude/skills/release-check/` with one script. Launch: the tree of the PR head under a temporary `HOME`, with the login links that the run-evals scripts make. Doctor: the right version loads. Drive: live cases through a terminal driver that extends `evals/two-turn/two_turn.py`, then the no-op path and the hook output against the last tag. Evidence: a results file that stays after the clean-up. The live cases are the main part | No bump, no hook. One short design session: which live cases are fixed, and which a release adds | About 100 lines of skill text and one script of a few hundred lines, from the scripts that exist. Each release: the check at 0.63.0 took 13 nested sessions on two models **[seq 8459]**. At about 0.50 USD for one Opus session (the two-turn README), that is 6.50 USD or more. One more description, in this repo's sessions only | Defects found before a tag. Check scripts written outside the repo: 7 so far, then 0 | Does not pass: the check runs today. It buys a check that any session can repeat, and the method no longer depends on one session's own files |

### The order, if the user grants the builds

1. Rank 2 first: it is the form for each paid batch below. Rank 7 fits the same PR.
2. Rank 1 after the user's yes. It serves the next hook release. #37 asks for no release check on
   ranks 3 to 6, because they change no hook.
3. Ranks 5 and 6 as one patch release. Their cases do not overlap.
4. Ranks 3 and 4 as one minor release, or two. One touches the design texts, the other the review
   texts, and their cases differ, so a fall still names its cause.

All case costs together, one with arm: 21.59 USD on Opus, without case 53, and 44.63 USD on Fable.
The baseline that runs now on 0.63.1 is the first row to compare with. A case that falls gets its
control as rank 2 says.

**One open point on time.** The retro of #37 reads the month after 2026-12-25. A release of ranks 3
to 6 inside that month changes skill texts in its window. The user can hold them until the retro.

### If the user keeps the bar

| Rank | Home | Trigger |
| --- | --- | --- |
| 1 | Wait list | The next defect found after a tag that a live case would have shown |
| 2 | Wait list | A second paid batch whose fall no run separates |
| 3 | Wait list | The next design that rests on a fact that turns out false |
| 4 | Wait list | A false finding that costs a fix round |
| 5 | Wait list | A timing that is cited and then voided |
| 6 | Wait list | The next rule that goes into a skill or `CLAUDE.md` as text, that a check could have held, and that is then broken |
| 7 | Wait list | One private form found in a tracked file |

## Method

- **Source.** 123 files of `pstack/` at commit 3f7f415a49, read through the GitHub API: every skill,
  reference, playbook, agent, guide page and template. Not read: 7 images, and 513 files under
  `scripts/`, most of them in `statechart`; 43 of those are text files of a test corpus. No script
  ran, and nothing was installed. Three readers made the inventory. The comparison is one reader's
  judgment. One fresh reviewer checked it in two rounds: the class of 7 rows, the order of the
  ranks and the evidence of item 6 changed on that review.
- **Repository.** The skills, the agents, the evals README, the run-evals skill, the ADR index, the
  worklogs and #37 at f246d7b.
- **Journal.** This repository's journal, opened read-only: 118 streams and about 8,800 rows from
  2026-08-20 to 2026-12-26. The scripts for the counts are not part of this change.
- **The count of findings.** A line in a worklog that starts with an id and a severity. A wider id
  pattern gives 1,452 in place of 1,375. "Names a
  run" is a word match (probe, repro, replay, measured and their forms), so it can be off by a few.
- **Cost.** 0 USD: no eval and no nested session.

## Not checked

- The code of pstack's scripts. What this note says about them comes from the skill texts.
- Whether an eval run can read the graders that sit in the plugin tree under test. No check of the
  traces looks for it. It is a question for rank 2, "the trace shows which text each arm opened".
- The size and the content of the 7 release-check scripts: they are outside this repository.
- Whether a mark or a new section changes what Opus or Fable does. Only the cases above can say.
- 74 local workflow run ids stand in 45 tracked files. The root `CLAUDE.md` does not name such ids
  as private. Whether it should is the user's question.
