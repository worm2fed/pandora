---
type: worklog
title: "Worklog: A phase start asks nothing in executive mode"
created: 2026-12-04
updated: 2026-12-04
tags:
  - worklog
  - shipgate
status: reviewed
issue: "#105 (shipgate); tracked in #37"
related:
  - "./skill-diet.md"
  - "../adr/0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md"
---

# Worklog: A phase start asks nothing in executive mode

> Design + build plan for #105. No PRD: `feature`'s scaling puts a scoped change in one skill
> at "brief Clarify, worklog optional". No ADR: no contract changes. The executive contract
> keeps its list; this change only stops a phase start from asking outside it.

# Cause

`shipgate/skills/feature/SKILL.md:311-312`, the end of "Detect state, then route":

> Propose the next phase in one line, then proceed. For the heavier phases, proceed once the
> user confirms.

- The sentence makes no difference between the autonomy modes. The executive contract
  (`feature/SKILL.md:50-78`) lists what escalates: a one-way door, a user-visible scope change,
  a security-sensitive area, a true 50/50, the config's **Extra escalations**. A phase start is
  not on the list, but the sentence asks in every mode.
- The sentence names no tool, so the model asks in prose at the end of a turn. A prose
  question is easy to miss, gives no structured answer, and the journal records nothing.
- Evidence (the issue): in a production project with `autonomy: executive`, an Opus 5.5
  session asked twice in prose in one stream: before the review ("Should I start it?") and,
  after a `/clear` and `/shipgate`, before the fix round of a not-ready verdict ("Shall I go
  ahead?").

## The resume case

After a `/clear` the session id changes. The status brief then marks the stream with the
ownership mark, "another session wrote this Nm ago" (`scripts/_journal/status.py:183`,
glossary `docs/glossary.md:33`, ADR 0024). The earlier session was the same user's own, before
the `/clear`. `review/SKILL.md:376-381` itself recommends `/clear`, then `/shipgate`, before a
fix round.

What the skill text gives the model there: the mark only. No skill or reference file says what
the mark asks the model to do (`grep -rn "another session" shipgate/skills` hits only
`review/references/record.md:152`, which is about go requests). So the model has two reasons to
ask: the general phase-start sentence, and its own reading of the mark as a possible conflict.

The new sentence covers it. A fix round is a phase start (review → implement). In `executive`
mode, "a phase start asks nothing unless the executive contract escalates it", and the mark is
not on the contract's list. No new sentence about the mark: the user's `/shipgate` is the
request to resume, and the budget has no room. Open: if a later report shows a model asking
because of the mark alone, the glossary row or the status line can say what the mark means.

# Design

## The sentences

Before (`feature/SKILL.md:311-312`):

```
Propose the next phase in one line, then proceed. For the heavier phases, proceed once the user
confirms.
```

After:

```
Propose the next phase in one line, then proceed. In `executive` mode, a phase start asks
nothing unless the executive contract escalates it. In `ask` mode, ask before a heavier phase
with `AskUserQuestion`, never in prose.
```

- "unless the executive contract escalates it": the contract's last case is "Each case the
  config's **Extra escalations** line names". A config that says "ask before the review" still
  asks. The issue's Proposal asks for exactly this.
- "never in prose": the explicit negative. The tool name alone leaves the prose habit open.
- "heavier phase" stays undefined, as before. Defining it is scope beyond the issue.

## The size budget

`feature` is at its budget exactly: 360 lines, 22,343 characters (`SIZE_BUDGETS` in
`shipgate/tests/test_prose.py:1334`, SC-003 in `skill-diet.md`, ADR 0041 §2). The new
paragraph adds one line and 85 characters. One removal pays for it:

`feature/SKILL.md:328-330`, the opening of "Scale ceremony to the change":

```
The flow is a default, not a toll booth. Match it to the work. Workspace always runs first:
even the smallest fix needs to land on the right branch, though often a one-line confirmation
is enough.
```

becomes `The flow is a default, not a toll booth. Match it to the work.`

No fact is lost. `feature/SKILL.md:281-284` already says "Starting new work and not already on
this feature's branch → `workspace` FIRST" and "(Already on the right branch? Then Workspace is
a one-line confirmation.)". Each bullet of the scale list, the one-line bug too, starts with
Workspace. No test, eval or doc quotes the removed sentence (grep of `shipgate/`).

Result: 359 lines, 22,327 characters. The budget stays as it is: it is a ceiling, and a change
to it would touch the PRD and the ADR for 16 characters.

## No general rule

Considered: one always-on discipline, "a question to the user goes through `AskUserQuestion`;
a turn never ends with a question in prose". Rejected for this change:

1. Scope. It changes the asks of `workspace`, `structured-debug`, `design` and `epic-mode`
   (the table below). The issue covers the phase start only.
2. Conflict. `feature`'s "The stream exists before the first event" says a session that a
   lead's brief started reports to that lead, not to the user. A blanket "every question goes
   through `AskUserQuestion`" would contradict it in every phase. The new `ask`-mode sentence
   has the same conflict for one case only: a lead-started session in `ask` mode, before a
   heavier phase. The old sentence ("once the user confirms") had it too. Review round 1
   defers it (F2).
3. Budget. It costs about 130 characters that `feature` does not have.

The table is the follow-up material. Recommended: one issue for the prose asks in the table.

## Other ask-or-confirm instructions under `shipgate/`

Grep: `AskUserQuestion`, confirm, ask the user, approve, go-ahead, wait for, offer, escalate,
over `shipgate/skills` and `shipgate/agents`, `*.md`. Only instructions that make the model
ask the user something. The executive contract's own list and the citations of it are left
out.

| File:line | Instruction | Mode | Tool |
|-----------|-------------|------|------|
| `feature/SKILL.md:311` | proceed once the user confirms a heavier phase | both | none (this issue) |
| `feature/SKILL.md:275` | ask the user to run `/shipgate:setup`, once | both | none |
| `feature/references/close-out.md:12` | `[ask]` steps in one dialog | both | `AskUserQuestion` |
| `feature/references/close-out.md:18` | a step git refuses: quote git and ask the user | both | none |
| `feature/references/close-out.md:21` | the sweep's `--apply` after one confirmation | both | none |
| `feature/references/epic-mode.md:28` | wait for the go-ahead before merging or the next issue | both | none |
| `feature/references/epic-mode.md:29-36` | commit and publish go | both | the go form (`AskUserQuestion`) |
| `workspace/SKILL.md:14,47,86-87` | confirm the branch before `git switch -c` | both | none ("…?" in prose) |
| `workspace/SKILL.md:60,91` | dirty tree: stop, let the user decide; offer a worktree | both | none |
| `clarify/SKILL.md:123` | the questions | `ask` | "Prefer `AskUserQuestion`" |
| `clarify/SKILL.md:173` | the confirm batch | `executive` | `AskUserQuestion` |
| `design/SKILL.md:79` | ask which approach the user wants | `ask` | none |
| `design/SKILL.md:82` | escalate the contract's cases | `executive` | none (ADR stays `proposed`) |
| `structured-debug/SKILL.md:12,202` | ask for approval of the fix plan and stop | both | none |
| `structured-debug/SKILL.md:149,214` | the user's go-ahead for a mitigation, a comment | both | none |
| `setup/SKILL.md:59` | the interview | both | `AskUserQuestion` |
| `setup/SKILL.md:110-113,196` | offer the user files; let the user choose | both | none |
| `setup/references/update-mode.md:28,31,56,83-93` | offer each fix, one diff each | both | none |
| `review/SKILL.md:376` | offer a fresh session before a fix round | both | none (a recommendation, not a question) |
| `review/references/record.md:127-149` | commit and publish go | both | `AskUserQuestion` |
| `implement/SKILL.md:208` | commit only on the user's go | both | the go form |
| `model-tiers/SKILL.md:95,108` | the go; a worker never asks | both | the go form |

Prose asks with no tool: `workspace`'s branch confirm, `design`'s approach question,
`structured-debug`'s fix plan, `epic-mode`'s go-ahead, `setup`'s offers, the close-out's git
refusal. None is a phase start, so this change leaves them.

## How the change is judged

- Free: prose pins in `test_prose.py` (Build Plan T1). They pin the text, not the behaviour.
- Paid, `[spend, not approved]`: a `claude -p` probe. The eval harness sessions have no
  `AskUserQuestion`, so a grader there cannot see the dialog. A `claude -p --output-format json`
  run can show two things: whether the final message ends with a question, and, in `ask` mode,
  an `AskUserQuestion` call in `permission_denials` (`-p` cannot show the dialog, so the tool
  call is denied and listed).
  - Fixture: the eval fixture `bigshop` with a stream whose Build Plan is complete, the plugin
    from this worktree (`--plugin-dir`), the prompt `/shipgate`, `--max-turns 6`.
  - Variants: `autonomy: executive` (pass: the run enters review, no `?` at the end of the last
    message, no `AskUserQuestion` call) and `autonomy: ask` (pass: an `AskUserQuestion` call in
    `permission_denials`, no `?` at the end of the last message).
  - Runs: 3 per variant per model, Opus and Fable, this branch only: 12 runs.
  - Cost, estimated from the measured probe costs in `shipgate/evals/README.md:208-212` (a
    probe whose skill fires: 0.57 to 0.83 USD on Opus, 1.18 to 1.67 USD on Fable, at
    `--max-turns 4`): about 0.8 USD an Opus run and 1.7 USD a Fable run at 6 turns, so about
    15 USD for the 12 runs, about 20% of the 5-hour window. Not measured: the first run
    measures it, and a one-run smoke per model (about 2.5 USD) can come first.
  - A before arm on `main` doubles it (about 30 USD). Skip it: the issue's two transcripts are
    the before evidence on Opus.

# Build Plan

## Feature

- [x] **T1** Prose pins, test first (red on `main`'s text): `feature`'s routing paragraph
  holds "a phase start asks nothing", names `executive` mode, "the executive contract",
  `ask` mode, `AskUserQuestion` and "never in prose", and no longer holds "proceed once the
  user confirms". Verify: `python3 -m unittest test_prose` in `shipgate/tests`.
- [x] **T2** The two edits to `shipgate/skills/feature/SKILL.md` (the sentences above, the
  scale-ceremony cut). Verify: T1's pins and `TestSkillSize` green.
- [x] **T3** Release 0.48.0: `shipgate/.claude-plugin/plugin.json`, the shipgate entry in
  `.claude-plugin/marketplace.json`, a `shipgate/CHANGELOG.md` entry. Verify: the full suite,
  three runs.

## Spend tasks (not build tasks)

- `[spend, not run: the user's choice, 2026-12-04]` The `claude -p` probe above, 12 runs,
  about 15 USD.

## Measurement plan (the user's choice, 2026-12-04)

The check is the next real flows, on Opus and on Fable, read from their transcripts at 0 USD.
In an `executive` flow, a phase start must not end a turn with a question. In an `ask` flow,
the question before a heavier phase must come as an `AskUserQuestion` dialog, never as prose.

## Traceability

| Issue point | Task |
|-------------|------|
| executive mode: no confirmation for a phase start | T1, T2 |
| the config's escalations still ask | T2 (the contract clause) |
| ask mode: `AskUserQuestion`, never prose | T1, T2 |
| a prose test pins both sentences | T1 |
| judged on Opus and Fable | the measurement plan (real flows) |

## Deviations & notes (filled during implementation)

- 2026-12-04, T1: the red run had 3 failures, for the right reason (the two new sentences
  missing, the old one present). Its `assertNotIn` printed the whole skill text on failure;
  the pin now uses `assertFalse(... in ...)` with a short message.
- 2026-12-04: no worker. The change is two exact replacements in one skill file, below the
  size at which `model-tiers` dispatches.
- 2026-12-04, files: `shipgate/skills/feature/SKILL.md` (the routing sentence, the scale-ceremony cut), `shipgate/tests/test_prose.py` (`TestExecutiveContract.test_a_phase_start_asks_by_mode_and_never_in_prose`), `shipgate/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` (0.48.0), `shipgate/CHANGELOG.md`.

## Review round 1

Workflow run `wf_caa50e02-f1d`, lenses correctness, conventions+design, simplicity+security,
shape (Opus). Counts: 20 found, 11 after dedupe, 2 candidates, 0 refuters, 2 survivors, 0
killed. Both survivors were `not-targeted` (MEDIUM, `verify: high-only`); the orchestrator
checked both against the code.

- F1 MEDIUM `.claude-plugin/plugin.json:3` — no shipgate test pins the plugin.json version, the marketplace entry and the newest CHANGELOG entry to one value; astrolabe has such a test. Deferred: the gap is on `main` too, this change bumps both files by hand and the suite checks it nowhere; issue #109 (the lead's ruling).
- F2 MEDIUM `skills/feature/SKILL.md:312` — in `ask` mode, a lead-started session would put the phase-start question to the user through `AskUserQuestion`, against the lead-report rule (`feature/SKILL.md:102-103`). Deferred: the old sentence asked "the user" too, so the change does not add the conflict; lead-started sessions in this repo run `executive` mode, where the sentence asks nothing; an exception costs about 45 characters that the budget does not have. The worklog's "No general rule" point 2 now says so. The lead kept it deferred.

### Rejected findings

- `skills/feature/SKILL.md:311` (MEDIUM 55): an escalated phase start in `executive` mode names no tool. Out of scope: the executive contract says each phase skill says how it escalates.
- `skills/feature/SKILL.md:311` (LOW 40): "then proceed" reads two ways by mode. The next two sentences settle it per mode.
- `phase-start-ask.worklog.md:91` (LOW 40): the line references point at `main`. They describe the text before the change, which lives on `main`.
- `shipgate/CHANGELOG.md:14` (LOW 35): no skill text says a fix round after `/clear` asks nothing. The phase-start sentence says it: a fix round is a phase start, and the mark is not on the contract's list.
- `shipgate/README.md:67` (LOW 30): the `autonomy` row does not name the phase start. The row says who answers routine gate questions; that stays true.
- `shipgate/CHANGELOG.md:5` (LOW 30): the entry carries build detail. Prior entries carry the same detail (0.47.2).
- `skills/feature/SKILL.md:329` (LOW 20): the cut dropped "Workspace always runs first". `feature/SKILL.md:281-284` and every scale bullet hold it.
- `phase-start-ask.worklog.md:35` (LOW 20): the worklog quotes the session's prose. The quotes come from the public issue #105 and name no project.

## What changed

- In `executive` mode, a phase start no longer asks; a case the executive contract escalates still asks.
- In `ask` mode, the question before a heavier phase comes as an `AskUserQuestion` dialog, never as prose.
- A fix round after a `/clear` is a phase start too, so it asks by the same rule.
