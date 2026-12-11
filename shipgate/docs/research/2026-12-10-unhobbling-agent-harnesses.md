---
title: "Unhobbling agent harnesses" against shipgate — the overlap and what is left
date: 2026-12-10
status: research note — prepared the user's decision of 2026-12-10; the answers are in Decisions (2026-12-10)
sources:
  - https://claude.dev/blog/unhobbling-agent-harnesses/ (the vendor's claude.dev blog, 2026-12-08)
  - https://code.claude.com/docs/en/goal
  - https://code.claude.com/docs/en/slash-commands (the `/doctor` section and the `/claude-api` table)
  - https://github.com/anthropics/skills/tree/main/skills/claude-api (SKILL.md, the subcommands table)
  - shipgate/docs/research/2026-11-15-agent-harness-audit.md
  - shipgate/docs/research/2026-12-07-batch5-triage.md
  - shipgate/docs/research/2026-12-07-gate-review-prep.md
  - "#37 and the open issues #58, #59, #71, #74, #79, #85, #106, #137, #138, #141, #142"
  - this repository's flow journal, read-only
---

# "Unhobbling agent harnesses" against shipgate

Marks: **[src]** read in the source (the article, a doc page, an issue, the CHANGELOG or an
earlier note), **[here]** measured in this repository on main at 0108f45 (shipgate
0.55.1), **[vendor]** the author's or the vendor's word, not checked. Every number the
article gives is its own measurement: read in the source, but **[vendor]**, because this
note did not re-run it.

## Recommendation

The article repeats most of what shipgate already did. Of its 14 recommendations, 5 are
done, 4 are done in another way, 1 is not needed here, 3 are partly done and 1 is not
done. The partly-done and not-done items give 3 ideas worth a decision; the fourth
(A13) gives none. None of them passes #37's follow-up bar: no
gap gives a wrong result or blocks a real flow today. Each one is an option for the user.

1. **A one-time instruction audit, report only (rank 1, do first).** Run `/doctor
   prompt-audit` over the plugin's skills and agents in a fresh session. Treat each finding
   as a candidate for ADR 0042's measured cut, not as an edit. Cost: one session's tokens,
   no eval, no file change. It is the only idea that needs no new machinery.
2. **A usage window and an elapsed time that the model sees (rank 2).** After #141 reads the
   account's usage windows, the boundary nudge of ADR 0022 can also print them for the
   model. Then a session can hand off or pause before the window closes. Hook change. Wait
   until #141 ships and one more flow stops on a window.
3. **A delegation rule that matches the tier (rank 3).** `model-tiers` invariant 1 makes
   delegation mandatory, and its own lines 65-67 already make it optional on an Opus
   session. One text change aligns them. No wrong result is on record, so it waits.

Two inputs cost nothing and go to work in flight: #138 (a lead in the journal) should read
the journal through general queries before it adds narrow coordination events, and #137
moves the explorer fan text, which the article would call a fixed sub-agent role.

The article would call 2 kinds of shipgate text a hobble, and this note keeps both (see
"Where the article calls shipgate text a hobble"): the reviewer that `review` dispatches
at every size of diff, and the per-task verify gate. The verify gate has data for it; the
reviewer floor is a design choice that no score difference supports or refutes.

## Decisions (2026-12-10)

The user answered this note and the note of the same day on what every agent harness is
missing in one decision, relayed by the lead session. Each answer is a `gate-decision` on
this note's stream.

1. **The prompt audit (rank 1).** A one-time prompt audit of the skills and agents runs
   once, report only. A finding counts only when an eval case shows it on both session
   models.
2. **The usage window for the model (rank 2)** goes on #37's wait list. Its trigger, as
   in #37: after #141 ships, if a second flow stops on a window.
3. **`model-tiers` by tier (rank 3)** goes on #37's wait list. Its trigger, as in
   #37: when a wrong result is on record.
4. **The rejected ideas stay rejected:** `/goal` in place of the verify gate or the review,
   and a turn or token cap on dispatches.

## The source

**[src]** "Unhobbling agent harnesses: Common anti-patterns to avoid", by one author, on the
claude.dev blog (category Playbooks), 2026-12-08, about 21,900 characters. The page
gives no role for the author. The blog is the model vendor's own. The article promotes the
vendor's tools: `/goal`, dynamic workflows in Claude Managed Agents, and the audit modes of
the `claude-api` skill. That shapes the claims: the fix it offers for each anti-pattern is a
vendor feature or a cut.

Its thesis **[src]**: a harness must "balance adding structure with getting out of Claude's
way". Structure that helped earlier models can now "hobble frontier models".

Its evidence **[src]**:

- One toy support-desk benchmark: 44 tickets, and 18 shifts of 12 tickets for the budget
  test. The authors planted each anti-pattern themselves. The article calls the audit
  result "illustrative".
- Every number is cost per ticket in US cents on Opus 5.5. No second model is measured.
- Two anecdotes: a 30-hour proof run with 1,000 agents, and an unquantified claim about
  "several enterprise deployments".
- One reference to another post: Claude Code removed "over 80% of its system prompt" for
  Opus 5 and Fable 5 "with no measurable loss on coding evaluations" **[vendor]**.

## What the article recommends

Each row: the recommendation in the article's terms, its reason, and its evidence. Every
row is **[src]**; every number in the evidence column is **[vendor]**.

| # | Recommendation | Reason | Evidence |
| --- | --- | --- | --- |
| A1 | Remove verification rituals ("double-check your work") | Opus 5 and later check their own work | Measured: a re-lookup ritual raised cost from 1.59 to 1.95 cents a ticket, about 23%, with no accuracy gain claimed |
| A2 | No intermediate or per-call review; one final check against clear completion criteria; send specific failures back; limit retries | Long-horizon work improved | Measured: a reviewer on every tool call raised cost from 1.81 to 3.42 cents, about 89%, and "didn't improve accuracy" |
| A3 | No reasoning scaffolds or think tools | Interleaved thinking does it natively | Assertion. Also: on Opus 5.5 a request to write out reasoning "may even cause a request to be declined" |
| A4 | Use the effort parameter, not boosters (IMPORTANT, MUST, CRITICAL) | Boosters are "a secondary, uncalibrated effort signal" | Measured: "be extra careful" raised cost from 1.59 to 1.77 cents, about 11% |
| A5 | Remove outdated rules; measure with evals before and after, score and cost | Rules for old models add cost | The 80% system-prompt cut (vendor's word); the audit's planted test |
| A6 | Give the goal, the reasons and the completion criteria; prescribe steps only when order or completeness matters; say when a kept rule applies and why | Claude finds a better method | Anecdote: the proof run finished faster on one third of the output tokens without a fixed coordinator |
| A7 | General tools with simple interfaces (shell, SQL); keep narrow tools that enforce a boundary | "a narrow tool can become a ceiling" | Anecdote: a shared SQL database replaced a messaging tool, and the agents made their own tables |
| A8 | No mandatory delegation; say when delegation is worth it | Claude delegates without being told | Measured: a mandate to send fact-finding to a specialist raised cost from 1.63 to 2.52 cents, about 55% |
| A9 | No fixed sub-agent roles (such as roles that mirror an org chart); split work by the context each part needs | A single agent with skills "often outperformed" a team of specialists | Assertion, from unnamed enterprise deployments |
| A10 | Show the real time and token limits; size them to the work | A hidden limit cuts work off; a small visible one makes the model stop early | Measured: a 6,000-token budget resolved 37 of 90 late tickets (41%) against 90 of 90 with 40,000. Time: assertion only |
| A11 | Say whether to finish fast or use the resources; name the early stops to avoid, but keep required approvals | Models stop early | Assertion |
| A12 | Keep hard limits as backstops | Safety | Assertion |
| A13 | Give an unattended agent a tool to report problems (a missing file, a failing credential, a silent tool failure) | The audit uses the reports as evidence | Assertion |
| A14 | Run the audits: `/doctor prompt-audit` (Claude Code), `/claude-api prompt-audit`, `/claude-api harness-audit` | They find the anti-patterns | Measured on planted patterns: cost from 2.23 to 1.72 cents, accuracy from 99.1% to 99.9%. "treat this as illustrative" |

The article also says the right amount of structure "change[s] from model to model" **[src]**.

**[src]** Two of the named tools, read in the public docs:

- `/goal` sets a completion condition. "completion is decided by a fresh model rather than
  the one doing the work": a small fast model, after each turn. It "does not call tools" and
  judges only the transcript. Its tokens are "billed in addition to main-turn spend".
- `/doctor prompt-audit` "checks your `CLAUDE.md` files, skills, and other configuration
  ... for outdated or conflicting instructions" (Claude Code v2.1.283 or later). The
  `claude-api` skill's `prompt-audit` and `harness-audit` print a report with file:line
  findings and a proposed diff. They edit files only when the request asks for it.

## Method

- **Source.** One fetch of the article (HTTP 200, the full text). The figures and the videos
  were read from their alt text and captions only. Two public doc pages and the `claude-api`
  skill's page were read for A2 and A14. No other linked page was fetched.
- **Repository.** The README, the ADR index, ADR 0022, ADR 0041, ADR 0042, the CHANGELOG
  entries of 0.5.0 and 0.42.0 to 0.44.0, the three notes named in the sources, the
  2026-09-25 note for the form, and the skill and agent files named below. Line numbers
  point at main at 0108f45. They still hold at 78bbfc8 (shipgate 0.56.0), which shipped #85
  after this note was written; the note's statements about #85 describe 0108f45.
- **Issues.** `gh issue view` for #37 and the open issues in the sources. #58, #59, #71,
  #74, #79 and #106 were read to rule out an overlap and are not cited below.
- **Booster count [here].** `grep -rowE 'IMPORTANT|MUST|CRITICAL|NEVER|ALWAYS'` over
  `skills/` and `agents/` (`*.md`): 28 files, `references/` included.
- **Journal [here].** This repository's journal, opened read-only (`mode=ro`).
  `journal.py retro --since 2026-11-26` (the window 2026-11-26 to 2026-12-10, since 0.37.0),
  and SQL over `events` for the event types, the skipped phases and the deviation kinds.
  The SQL leaves out the `chore/research-*` streams; the `retro` figures cannot, so they
  count every stream. No other project's journal and no transcript was read.
- **Cost.** 0 USD: no eval, no probe, no audit run.

## The overlap table

Status: ALREADY DONE, DONE DIFFERENTLY, NOT NEEDED, PARTLY, NOT DONE. An evidence cell with
no mark cites an issue, the CHANGELOG or an earlier note: **[src]**.

| # | Status | What shipgate has, with the release, issue and ADR | Evidence |
| --- | --- | --- | --- |
| A1 | ALREADY DONE | 0.5.0 re-tuned for Opus 5 (CHANGELOG 0.5.0): verify is "evidence, not repetition" (`skills/verify/SKILL.md:19-26`, "Don't spawn subagents to double-check your own fresh output"). `review` forbids stacked self-checks (`skills/review/SKILL.md:70-73`), a standing rule since 0.44.0 (#32, ADR 0041). | [here] the text. 0 lines in skills or agents ask for a second check |
| A2 | ALREADY DONE | One independent review after the build (`review`), the verify gate before each status claim, the completion criteria as SC-### in the PRD (`clarify`), and the two-round cap (`skills/review/SKILL.md:65-68`). #27 (0.37.0, ADR 0033) made `verify-run` an observed run, not a claim | [here] 53 closed review cycles: 38 ready at the first verdict (72%), 6 past two verdicts. Observed verify runs: 302 of the 350 runs with an observed field (86%), 358 in all |
| A3 | ALREADY DONE | No skill asks the model to write out its reasoning. The thinking lenses are optional and "Don't force a thinking lens on routine or trivial work" (`skills/feature/SKILL.md:161-164`). "reasoning" in `clarify:124` and `design:67` is a reason for the user, not a scaffold | [here] grep: 0 hits for "think step", "think out loud", "brainstorm", "<thinking>" |
| A4 | ALREADY DONE | 0.5.0 added effort as the second cost lever. The agents set it in front matter: `code-architect` high, `code-explorer` medium, `code-reviewer` medium (`agents/*.md:20-24`). `model-tiers` explains it | [here] 0 capitalised boosters in the 28 `.md` files under `skills/` and `agents/` |
| A5 | ALREADY DONE, stricter | #32 (0.39.0, 0.41.0, 0.42.0, 0.44.0) cut skill text only on a measured ablation (ADR 0042: a section is cut only when its cases "show no lift on both session models"; harmful text goes first). #28 (0.38.0, ADR 0034) keeps a baseline row per case and per model, with cost and time | [here] descriptions about 12,000 characters at the audit, 5,068 at the triage. Case 55 is the article's point made by data: the executive text scored 0.56 with the plugin against 0.83 without it on Opus, and it was rewritten (0.44.0) |
| A6 | DONE DIFFERENTLY | The flow is a fixed phase order by design, because its gates are the user's control points, not the model's crutch. It scales: "Scale ceremony to the change" (`skills/feature/SKILL.md`, section of that name). ADR 0041 puts the standing rules first, each with its reason | [here] 36 `phase-entered` rows name skipped phases: clarify 20, explore 15, route-and-map 12, design 7, review 6, workspace 5, implement 3. `clarify-passed` 11 against `flow-started` 33 |
| A7 | DONE DIFFERENTLY | The journal is narrow on the write side (`append` enforces the gates, a boundary the article keeps) and general on the read side: every research note reads it with SQL in `mode=ro`. `retro` (0.55.0, ADR 0048) prints counts, and a person or the model queries the rest | [here] this note's counts came from one `retro` call and three SQL queries |
| A8 | PARTLY | `model-tiers` invariant 1, "The orchestrator does not type product code" (`skills/model-tiers/SKILL.md:58-59`), and "Every product-code change goes through a worker" (`:71-73`) are a mandate. Lines 65-67 already say that on an Opus session dispatch is "about parallelism and context isolation, not cost. Apply it when the task splits well". #29 was shrunk (0.52.1) and its proposals 2 to 5 dropped | Triage of 2026-12-07: 6 streams recorded a gate decision to build inline and named the reason; 1 stream since 0.45.0 dispatched workers. The audit: workers held 74% of subagent tokens; 536 of 686 dispatches were Opus. No newer token count: no data |
| A9 | DONE DIFFERENTLY | Three agents by phase lens, not by org role: explorer, architect, reviewer. The fans scale: explorers "2-3" (`skills/feature/SKILL.md:180`) with "Scale it" (`:220`); architects "the full fan of three" only for a genuine fork (`skills/design/SKILL.md:44`); reviewers "at least one ... at every size of diff" (`skills/review/SKILL.md:163`). The reviewer's value is fresh context, which the article's A2 keeps | #95 (0.50.0): in saved traces, Opus sent a reviewer in 11 of 22 runs and Fable in 27 of 30; 4 Opus runs cut the signals JSON with `head` before `type_surface`. All 10 graded solo Opus runs scored 1.00: no score difference was measured. The 6 of 6 after the rule is the dispatch grader |
| A10 | PARTLY | Context: ADR 0022's nudge prints the session's context size for the user and the model past 500k, at `design-committed` and at a `not-ready` verdict. The handoff brief is computed and read by the next session (ADR 0021, #23), so the article's "hand-off notes that nothing picked up" do not occur. #85 (in work) shows the context in the HUD and records each session's maximum. #141 (planned, after #85) shows the usage windows to the user only. No elapsed time and no usage window reach the model | No data on how often the nudge fires: it writes no event. #141's issue: a usage limit stopped one multi-session flow for two days |
| A11 | DONE DIFFERENTLY | The gates are the required approvals: the commit and publish gos (ADR 0023), clarify's confirm batch (ADR 0029). In executive mode a phase start asks nothing (#105, 0.48.0), so the model does not stop to ask for routine work | [here] user decisions after implement starts, `retro`'s filter with go, spend and close-out gates left out: 35 of 86 (41%), against 47 of 118 (40%) in the 15 days before. No change: the count neither supports nor refutes the point |
| A12 | NOT NEEDED | No dispatch has a turn budget (triage, #29). The review round cap (two rounds) is the one loop limit | No runaway dispatch on record: no data |
| A13 | PARTLY | A free-text `deviation` kind `blocked` (not one of ADR 0047's named kinds) was used to record a stop. A teammate session records `report_to` (ADR 0047 for kinds; #45) and sends its questions to the lead. No mechanism reports a silent tool failure | [here] `blocked` deviations: 3 since 2026-11-26 |
| A14 | NOT DONE | No audit tool has run on the plugin. The 2026-11-15 audit and #32's ablations did the same work by hand, per model | — |

**The share already done.** Of 14: 5 done, 4 done differently, 1 not needed (A12: there is
no loop to bound), 3 partly done, 1 not done. So 10 of 14 (71%) need nothing, and 3 of
the other 4 are half there.

### What this article adds to the audit of 2026-11-15

The audit read 24 pages of official guidance, among them the Opus 5.5 and Fable 5.2
prompting pages and the two long-running harness posts that this article links. So it
repeats:

- the self-verification point (A1), already in the audit's sources and in 0.5.0;
- "a harness component is a hypothesis about a model limit", the audit's handbook claim,
  which A5 restates;
- the compaction and handoff concern (the audit's finding 4, #23).

It adds:

- **cost numbers per anti-pattern** (A1, A2, A4, A8, A10), though from one planted toy
  benchmark on one model;
- **resource signals as an input to the model** (A10): the audit treated context size as a
  cost for the user (#23, #85), not as a signal the model paces itself by;
- **the audit commands** (A14), which did not exist in the docs the audit read;
- **the general-tool argument** (A7), useful as design input for #138.

## The comparison, idea by idea

### ADOPT as an option: a one-time `/doctor prompt-audit`, report only

- **Smallest form.** One fresh session runs `/doctor prompt-audit` in this repository. It
  edits nothing; the session asks for no edit. The output goes into a scratch file, then
  into a short table: finding, file:line, and the eval case that measures the text, if any.
- **Contracts.** None changes. ADR 0042 stays the rule for a cut: no text goes before its
  ablation on both session models.
- **Hook.** None.
- **Proof.** A finding counts only when a case shows it on both models. A finding with no
  case either gets a case or stays (CHANGELOG 0.42.0: "Text that no grader measures stays").
- **Cost.** One session's tokens on the account's window. No paid eval until the user picks
  a finding.
- **Risk.** Research notes since 2026-11-15 opened more issues than they closed (the triage's
  Part 3). So the output is a list, and each item meets the follow-up bar before it gets an
  issue.

### WATCH: the usage window and elapsed time for the model

- **Why it ranks high for this user.** One person runs long flows over several sessions,
  under a 5-hour and a weekly window. One flow stopped for two days on a window (#141). The
  article says Opus 5.5 is "highly responsive to elapsed time" **[vendor]**, with no
  number. Its measured point is about token budgets (A10): a visible budget that is too
  small made the model stop early, and one sized to the work did not.
- **Smallest form.** After #141 can read the windows, the boundary nudge of ADR 0022 adds
  one clause for the model: the share of the window used and the reset time. No new
  hook event: the same PostToolUse Bash hook at the same two boundaries.
- **What it touches.** `hooks/_nudge.py`, `journal.py nudge`, ADR 0022 (an amendment). A hook
  change takes the full security review and the separate merge question.
- **Risk.** A visible limit that reads as small can make the model stop early, the effect
  the article measured (41% against 100%). The nudge already names a handoff that the next
  session reads, which is the cure for that effect, but no data shows it.
- **Evidence that would make it worth building.** A second flow cut by a window after #141
  ships, or #85's maximum-context records showing sessions that run into a window rather
  than into the handoff threshold.

### WATCH: a delegation rule that follows the tier

- **The text.** `skills/model-tiers/SKILL.md:58-59` and `:71-73` against `:65-67`. On an
  Opus session, the first two require dispatch that the third makes optional.
- **Smallest form.** Invariant 1 and the orchestrator rule say: on a session above Opus,
  product code goes to Opus workers; on an Opus session, dispatch only when the task splits
  well. That is the text of lines 65-67, moved into the invariant.
- **Risk of the change.** On a Fable session the mandate saves cost, and the change keeps
  it. On an Opus session the orchestrator's context grows when it types; the audit found
  cost tracks context size (correlation 0.97). The handoff of #23 limits that.
- **What it touches.** `model-tiers` only. No hook. No eval case measures `model-tiers`, so
  the proof is real flows on both models.
- **Why it waits.** No wrong result is on record. The 6 inline decisions show that the
  orchestrator already resolves the conflict at a gate.

### Design input, no issue: #138 and #137

- **#138.** The article's A7 argues for a general shared store over narrow coordination
  tools. The journal already is that store. So the lead's state can be computed from
  the events and reads that exist (a `retro`-style count, `handoff`), before a new event
  type is added. This is input to #138's design, not a requirement.
- **#137.** The explorer fan text moves into a reference. The repo's rule keeps every word of
  such a move. The article would call "2-3 explorers" a fixed role (A9); the "Scale it" line
  already answers it. No change.

### REJECT: `/goal` in place of the verify gate or the review

`/goal`'s evaluator is a small model that "does not call tools" and judges the transcript
**[src]**. shipgate's verify gate observes the run: the Bash hooks log each command's
hash and exit, and 302 of the 350 verify runs with an observed field since 2026-11-26 were
observed **[here]**. A
transcript judge is weaker evidence than an observed exit code. `/goal` could keep a
teammate session working until its report is sent, but no data shows teammates stopping
early: no data.

### REJECT: a turn or token cap on dispatches

The article keeps hard limits as backstops (A12) and warns against small ones (A10). shipgate
sets none and has no runaway on record. A cap would add the failure the article measured.

### No idea: A13, a tool to report silent failures

No silent tool failure is on record, so A13 gives no idea to decide. The free-text
`blocked` kind and `report_to` cover the stops that happen.

## Where the article calls shipgate text a hobble

1. **The reviewer at every size of diff** (`skills/review/SKILL.md:163`): A8 and A9 would
   call it mandatory delegation. Keep it, as a design choice, not on measured lift. #95
   (CHANGELOG 0.50.0) found that Opus skipped the dispatch in 11 of 22 runs and reviewed its
   own work, while all 10 graded solo Opus runs scored 1.00: the graders judge the report,
   not the dispatch. So no score difference supports or refutes the rule. The reason to keep
   it: a fresh-context reviewer is the final check that the article's A2 keeps. Removing it
   risks the defects a self-review is blind to, which no count here measures.
2. **The verify gate per task** (`skills/implement/SKILL.md:47`, "The loop (per task)"):
   A2 would call it an intermediate check. Keep it. It runs a command, not a reviewer model,
   and it fails often enough to matter: 15 of 358 verify runs failed **[here]**. Removing it
   risks a task marked done on a red test, the unevidenced claim the gate exists for.
3. **`model-tiers` invariant 1** (`skills/model-tiers/SKILL.md:58-59`): a real hobble on an
   Opus session, already softened by lines 65-67 and by practice. See the WATCH above.
4. **The explorer fan** (`skills/feature/SKILL.md:180`): a fixed role on paper, scaled by
   line 220. No change.

Nothing else matches: 0 boosters, 0 reasoning scaffolds, 0 verification rituals.

## Where the article is wrong for this harness, or silent

- **It counts structure that serves the person as structure that serves the model.** Most
  of shipgate's gates exist so that one person keeps control of what ships: the commit and
  publish gos, the confirm batch, the digest. The article keeps "required approvals" in one
  line and says nothing more. None of those gates is a model crutch, so none is a hobble.
- **One model, one toy task.** Every number is Opus 5.5 on a 44-ticket benchmark with
  planted patterns. shipgate runs on two session models, and the article itself says the
  right structure differs by model. ADR 0034's per-model baseline is the right test; one
  benchmark is not.
- **It treats every review as one kind.** A reviewer on every tool call (+89%) and one
  fresh-context review of a finished diff are different things. The article's numbers are
  about the first; shipgate has only the second.
- **No multi-session answer.** Its budget test ends with "hand-off notes that nothing picked
  up". It offers no fix. shipgate's computed handoff (ADR 0021) and the journal are that
  fix.
- **Cost in cents, not in a window.** The user's binding limit is the usage window, not the
  price per task. The article's resource section names time and tokens but not a shared
  account window that several sessions draw from.
- **The audit is the vendor's own tool, measured on the vendor's planted patterns.** It is
  a cheap first read. It is not evidence that a given cut helps.

## Not checked

- The article's figures and videos (alt text and captions only).
- The linked posts other than the `/goal` page, the slash-commands page and the `claude-api`
  skill page; in particular the 80% system-prompt cut and the enterprise claim.
- What `/doctor prompt-audit` reports on this plugin: it was not run.
- Subagent token shares since the audit of 2026-11-15: they need transcripts, which this
  session did not read.
- How often the handoff nudge fires: it writes no event. #85 records the maximum context per
  session once it ships.
- Whether Opus or Fable stops early when a usage window shows: no data.
- Any production project's journal: this note counts this repository's journal only.
