---
name: review
description: Pre-push review of a change, and a regression-risk ranking of its files. Computes per-file risk from git history and the import graph, runs scored code-reviewer subagents, filters their findings in its own pass, checks the acceptance criteria and runs a final verify. Use when the user asks to review a change before a push or an MR/PR, to rank the changed files by regression risk or say where to look hardest (even "just the ranking"), or to re-review a fix round ("I've addressed F1 and F2, good to push?"). Not for a one-line edit or for explaining a diff.
---

# Review

Review is the last gate before the change leaves your hands. The goal is to catch what
matters without burying the author in nitpicks: real bugs, drift from the agreed design,
repo-rule violations. Quality of findings over quantity.

> **Config:** Read each setting from the `settings:` line of the status brief. For a key that
> line does not show, or with no brief, run
> `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" config <key>`. Exit 2 from it means a
> settings file holds a bad value: show its message and stop. With no `python3`, read
> `.claude/shipgate.json`, then `$CLAUDE_CONFIG_DIR/shipgate.settings.json` (else
> `~/.claude/shipgate.settings.json`); the first file that sets a key wins. Behaviour in words
> comes from `.claude/shipgate.md` (the repo's, then the umbrella's) and the user file
> `$CLAUDE_CONFIG_DIR/shipgate.md` (else `~/.claude/shipgate.md`). They layer per section by
> the rule in `config-template.md`'s header and the README's Configuration section; read them
> first if present.

## Standing rules

> **Journaled project — name the stream before you start.** A project is journaled when
> the status brief is present, or `.claude/shipgate.json` exists and `journal.py config db`
> prints a `db` that is not null. On such a project the verdict is owed to a stream. The
> stream is the branch under review:
> - the checked-out branch, when it is a work branch;
> - for a commit reviewed on the integration branch, the branch that the config's
>   **Branching** pattern gives its issue. Example: `feat/455-cancel-order` for a subject
>   ending `(#455 T1)`, and `<type>/<slug>` with no issue.
>
> The integration branch (`main`, `master`, `develop`) is never a stream. If the status brief
> has no stream of that name, open it with `flow-started
> {request, branch}` in the same append as the verdict. To record nothing because the stream
> does not exist is the one wrong answer. Two events are owed here. The first is
> `phase-entered {phase: review, style}` as Step 1 dispatches the reviewers. `style` lists the
> style skills the config's Style section names, or `[]` when it names none. The second is
> `review-verdict`. Append it the moment Step 6 states the verdict, in that turn and before
> the MR/PR question. The Stop hook checks neither, so these steps are the only thing that
> writes them. The standalone risk ranking reaches no verdict and records nothing.

**Journaled: append `review-verdict` as you state the verdict.** The form is under **Record the
outcome**. Do it in the same turn, before the MR/PR question, for Ready and Not ready alike. A
verdict delivered without the event leaves the stream saying the review never happened.

Before you append a `review-verdict`, a `review-disposition`, `mr-opened`, `review-feedback`
or a go request, read `${CLAUDE_PLUGIN_ROOT}/skills/review/references/record.md`. It holds
every record form and **The user's go**.

**Publishing follows the record, not the momentum.** The journal accepts `mr-opened` only when
the stream holds one of two events, appended after its last `task-done`: a `review-verdict`
with `verdict: ready` that was not forced, or the user's publish go. The newest verdict
decides, so a `not-ready` verdict after a ready one holds publishing again, unless the user's
publish go is on record after the last `task-done`. `--force` does not waive this, and a
forced verdict opens nothing.

Never record a go as the user's yourself, in any form, and never append a
`reply-witnessed`. The PreToolUse hook refuses both, and the journal refuses the retired
`read` marker even with `--force`, so a flow cannot authorize itself by raising a gate and
answering it. An instruction to start the next piece of work authorizes no commit and no
publish.

**Cap the internal loop at two rounds.** Not-ready → fix → re-review is normal once. A second
round should close the gap. If blockers still stand after two rounds, surface the open list
to the user instead of looping. A review that can't converge signals a design or requirements
problem, not a code problem.

This phase **is** the flow's verification: one independent review plus one verify gate. Don't
stack further self-check passes on top ("double-check once more", a second verify of the same
claims, a subagent to re-review the review). Current models already self-verify while working,
and extra re-checking adds cost without catching more.

A missing or unreadable database is an infrastructure failure, not a reason to skip the
append. Surface it loudly. Continue un-journaled only with the user's acknowledgement.

When the `writing_style` setting is `ste-80`, the Writing for people rule applies to
the worklog's round entries and Rejected findings, ledger lines, the MR/PR body and every
reply in the review-feedback cycle. When it is `plain`, the default, write them as before.

## Standalone asks and re-reviews

**Standalone asks**: "rank the changed files by how likely each is to regress", "where should I
look hardest?", "not a code review, just the ranking". Here the risk table *is* the
deliverable. Do these steps:

- Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/signals.py" hotspots --diff <base> --blast --json`
  (`HEAD~1` for the commit at HEAD).
- Keep the JSON's order (risk, then fixes, then commits).
- Answer with a numbered list of the changed files and one line of evidence each (fix%,
  commits, fan-in, staleness).
- When `blast.tests` is a list, add one line under the list: the tests the diff reaches.
  `blast.tests` is a list only when `structure.source` is `graph`.
- Relay a top-level `advisory` as one line. When the code graph is absent, the answer is as
  before, plus that one advisory line.

Dispatch no reviewers. Do not review the diff's contents unless asked.

**Re-review after a round of fixes (before the MR/PR is open)**: "I've addressed F1 and F2,
good to push?", a follow-up commit, a worklog whose *Review round N* section marks findings
fixed at HEAD. The pass is scoped to the **fix diff**, not to the whole change again. The fix
diff is HEAD against the base the previous round reviewed: the commit before the fix, unless
the round entry names another.

Scale the pass to that diff. Use one reviewer that carries all lenses. When the config's Style
section names a style skill, that reviewer also carries the canon lens and loads the skill
first (Step 1). It carries the shape lens too when the signals over the fix diff give a
`type_surface.value` other than `false`. With no commit between rounds, that call covers the
whole change, which errs toward looking. For a fix of a couple of files, the orchestrator
may do the pass alone; say which, and why. Never use the three-lens fan. The pass answers two
questions, in order, and the worklog's "fixed" settles neither:

1. **Is each listed finding actually fixed?** Read the code at HEAD against the finding's
   claim. A finding is closed on evidence, not on the round entry. Evidence is the line that
   now does it right, or a test that pins it.
2. **What did the fixes break?** A fix that rewrites a function drops behaviour the tests never
   pinned: a boundary row, a default, an ordering, an edge case. So walk the FR/SC the fixed
   code serves, not only the findings. Run the suite on the fix scope.

Then give the Step 6 verdict. A new regression is **Not ready** even when every listed finding
is closed. Append the round to the worklog as *Review round N+1*: each finding confirmed or
reopened, and each new finding with `file:line`. Journaled projects record one
`review-verdict` per round. The round counts toward the two-round cap (**Standing rules**).

Write each round in the grammar the HUD parses. It is under **Rejected findings** in
`${CLAUDE_PLUGIN_ROOT}/skills/design/references/worklog-template.md`: read it before the
round's entry.

## Step 1 — Review in parallel, up to three lenses plus canon and shape

This review is the flow's **independent verification**. Fresh-context reviewers catch what
your build context blinds you to. Dispatch `code-reviewer` subagents scaled to the change:
**one reviewer that carries all lenses for a small, contained diff; the full three-lens fan
only for changes where each lens has real surface**:
- **correctness**: logic, null/undefined, races, edge cases, error handling.
- **conventions + design-alignment**: matches repo patterns and the agreed design/worklog;
  flags drift from the chosen approach.
- **simplicity + security**: needless complexity, plus OWASP-class
  weaknesses and (if relevant) prompt injection.

**The canon lens.** When the config's Style section names a style skill, add one more
`code-reviewer`: the canon lens. Add it at every size of diff that changes code, because the
"conventions" lens checks the repo's CLAUDE.md, not the style canon. Its brief names the
style skills and tells it to load each one with the `Skill` tool before it reads the diff. It
reports each place the change breaks a rule the canon states, and names the rule. It scores a
finding on whether the code breaks the rule, never on whether the reviewer agrees with the
rule, and a broken canon rule in changed code is at least MEDIUM. A reviewer without the
canon treats its rules as taste and declines them; that is the gap this lens closes (ADR
0012). Its findings go through Step 2 and into `review-verdict.dispositions` like any other.

**The shape lens.** One more `code-reviewer` reviews type design, ownership, placement,
duplicates and abstractions (ADR 0037). The signals run below decides it, by
`type_surface.value`: `true` → add it; `null` → add it, and name the unknown files that made
it run; `false` → no shape finder, on the `agents` path and on the `workflow` path. When
`type_surface` itself is null or missing, add it and say why in one line. Its brief names the
style skills the config names, if any. On the `agents` path, paste into its brief the text of
`shapeFinderBlock()` in `references/review-workflow.js`: the scope, the 9 questions, the
format and the scoring. Tell it to write `shape` as the template's Shape line and `clean` as
its Verified-clean section. Step 6 says how the report carries both.

Give each reviewer the diff, the worklog (design + build plan), the PRD and the impact map.
Also give two orchestrator lists:
- **do-not-flag**: deviations already logged and authorized in the worklog, and each
  finding an earlier round on this stream rejected or deferred, with its reason (the
  worklog's Rejected findings, a deferred one marked so, and the stream's `rejected` and
  `deferred` dispositions), one line each in your own words. With this list, reviewers
  don't spend findings to re-litigate settled calls.
- **pre-rulings**: items you already know are must-fix. Reviewers confirm their scope rather
  than re-discover them.

Journaled, append `phase-entered {phase: review, style: [...]}` as you dispatch, before the
first reviewer reports:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" append \
  --stream <branch> --type phase-entered --data '{"phase":"review","style":["<skill>"]}'
```

Brief reviewers with the working-tree diff (`git diff <base>`), not a commit made to give them
a stable ref. Commit after the verdict, so the review sees what will land and a fix round does
not stack commits. A commit the user asked for as its own reviewable step is the exception.

**Dispatch from the risk ranking.** Run the signals over the diff before you write any
brief. Include every changed file, since `--diff` mode does not truncate:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/signals.py" hotspots --diff <base> --blast --json
```

The JSON's `ranking` holds the top changed files in risk order, with their `fix`, `churn` and
`fan_in` labels. Open every reviewer brief with a **Read first** line that lists the
ranking's files in that order. Under it, put the diff's **per-file risk signals** as a
compact table (path, commits, fix%, fan-in, `risk`), not as raw JSON. Then reviewers spend
their reading time on the files most likely to regress. Keep `ranking` for the verdict (Step
6), and keep that JSON's `files[].path → risk` for the `workflow` path's `fileRisk`. Take it
from the rows whose `risk` is non-null only. Relay a top-level `graph_note` to the user as
one line.

Under the table, add a **Tests the diff reaches** line with the paths from `blast.tests`.
`blast.tests` is a list when `structure.source` is `graph`, and `null` under the regex
scanner. When it is `null`, leave the line out. Step 6 runs these test files. Relay a
top-level `advisory` to the user as one line. When the code graph is absent, the brief is
as before, plus that one advisory line.

The top-level `available` or `trajectory.available` may be false (`no-git`, `shallow`,
`empty-history`; the reason is `trajectory.reason`, or the top level's). Then the brief says
`Risk signals: unavailable (<trajectory.reason>)` in one line instead of the table, and the
review runs as it always has. You may still mention structure-only data (fan-in, blast).
`no-adapter` arrives in `structure.reason` and only drops the fan-in column.

A diff may be genuinely trivial and mirror a pattern: a config line, or a one-file change that
copies a vetted shape. For such a diff the orchestrator may gate directly with no reviewer
subagent. Say that you're doing it, and record the ruling (journaled projects: a
`gate-decision` event). The independent-review requirement is for changes with judgment
surface, not for every diff.

### The security review

The security lens above is a routine sweep, not a full audit. Escalate to the built-in
`/security-review` for a dedicated OWASP-depth pass in two cases. The first is changes that
touch auth, secrets, or any area the project config lists as security-sensitive (default:
auth, secrets, payments). The second is before a release.

In either case, read `${CLAUDE_PLUGIN_ROOT}/skills/review/references/security-review.md`
as you dispatch the Step 1 reviewers: the pass runs twice, and it sets the order of the gates.

### When the `orchestration.review` setting is `workflow`

With that setting, read `${CLAUDE_PLUGIN_ROOT}/skills/review/references/workflow-path.md`
before you dispatch, and run the fan as it says.

## Step 2 — Filter and rank (the orchestrator's pass)

> **Writing for people.** A report a person reads follows the STE-80 principles: sentences of
> about 20 words with one idea each, common words, one term per concept, the same term every
> time, one action per step, active voice, no clause chains joined by dashes or parentheses.
> Shorter sentences, not fewer facts: every file:line, severity, confidence, failure scenario,
> command, exit code, count and verdict the report carried stays in it. Code, commands and
> error text go in fenced blocks, not in prose.

Reviewers report **everything** they found, scored with confidence and severity. Filtering at
generation time makes models silently drop real bugs. So the filter lives here instead, as a
separate pass. Consolidate by file, dedupe across lenses, then filter:

- **Keep** findings at confidence ≥ 80. Also keep lower-confidence ones whose severity is high
  enough to be worth a check. Verify those yourself (read the cited code), then promote or
  kill each one on evidence. Keep every shape-lens finding that quotes the current type,
  whatever its confidence: reading the type checks it.
- **Drop** what doesn't survive scrutiny. Don't pass speculative noise to the author.

On the `workflow` path this pass starts from the return's `survivors`. They are already
deduped across lenses. Under the default `verify`, the BLOCKER/HIGH ones already went to
refuters that had to cite disproving evidence. So the work here is promotion, killing and
ranking, not consolidation. Every survivor whose `verification` is not `held` reached you
unchallenged (`coverage.unverified` counts them). You must check those.

Rejections are rulings, not silence. Record what you killed and why under the worklog's
**Rejected findings** section, one line each. Journaled projects fold them into the
`review-verdict` counts. Then a later round doesn't re-raise or re-litigate a finding that
already lost on evidence.

**Journaled: record each disposition as you decide it.** Append `review-disposition` when you
kill a finding (`rejected`) or defer it (`deferred`). Do not wait for the verdict. The HUD
shows the state on the finding's card at once. The form is under **Record the outcome**.

A canon-lens finding is a convention violation, not a matter of taste. Kill one only on
evidence that the code meets the rule or that the rule does not cover it, the same bar as
any other finding.

A shape-lens finding names a state that its type allows. Kill one only on evidence that the
type or a constructor already forbids that state, or that the proposed shape still admits
it. "No caller builds it today" and "the two values cannot differ" are no evidence. A
comment is no fix for a shape finding.

When the proposed shape makes a correctness finding's bug impossible to write, list that
finding under the shape finding; the shape finding takes its severity when that is higher.
When the author declines a shape finding on a pre-existing declaration, record it as
`deferred` with the reason, and put it under the worklog's Rejected findings, marked
deferred.

Order by severity (BLOCKER → HIGH → MEDIUM → LOW). At equal severity and confidence, a
finding in a `top`-churn or `top`-fix-rate file outranks one in a `low` file. Risk orders
attention; it never changes a finding's severity. The `workflow` path applies this through
`fileRisk`. On the `agents` path, apply it by hand from the brief's signal table. Every
surviving finding must carry a `file:line` and a concrete fix.

## Step 3 — Repo-rule & design compliance

Independently confirm that the change honors the rules the impact map flagged. Pull these
from CLAUDE.md / the impact map, not from memory. The repo-specific ones below are conditional
examples: apply only those that the repo's CLAUDE.md actually declares.

- New logic landed in the **right place** per the repo's routing rules.
- Schema change → any downstream refresh obligations the CLAUDE.md names (e.g. dump
  refreshes) done.
- New feature flag → registered wherever the repo's flag conventions require.
- Write path didn't get **forked**; cut-over is deliberate.
- Public/external API change → parallel-change + deprecation, not a hard break.
- Tests cover the changed behavior; FR-### / SC-### are satisfied.

## Step 4 — Acceptance-criteria check (the issue's, not just the tasks)

"My build-plan tasks are all checked" is **not** the same as "the issue's acceptance criteria
are met". You can finish exactly the code you planned and still leave an AC unsatisfied.

So before the verdict, pull the **acceptance criteria from the issue**. Take them from wherever
the config's **Forge & tracker** section says ACs live (default: the issue description). Walk
them one by one. If there's no tracked issue, the PRD's SC-### *are* the acceptance criteria.

For each criterion, point to the **concrete evidence** that it's satisfied: a test, a manual
walkthrough, a screenshot. An assertion that it "should" be satisfied is not evidence. Any
criterion you can't demonstrate is **unfinished work on this issue**, not a follow-up: route
back to `implement`. The issue earns a Ready verdict only when *every* AC is demonstrably met.
(This applies to every issue, child issue or standalone.)

## Step 5 — Parity gate (ports and migrations only)

When the change ports or migrates existing behavior, run one more independent pass before the
verdict. A **fresh** adversarial subagent gets three inputs:
- the source-of-truth artifact (legacy code, contract, flow spec);
- the implementation;
- the worklog's **Pre-authorized deltas (ports/migrations only)** list (see `design`).

Its prompt tells it to find any *unauthorized* behavioral difference. It must parse the whole
artifact, not just the happy path: trigger config, error paths, transactionality, timeouts,
concurrency.

The orchestrator arbitrates each finding in one of two ways:
- **accept as an improvement**: add it to that same worklog section with the reasoning
  (journaled projects record a `gate-decision`);
- **route back to `implement`**.

Silent-failure semantics in the source (swallow-and-continue flags, bare catches) are usually
bugs to fix rather than contracts to preserve. But that is a ruling to make explicitly, never
a default.

Not a port → skip this step silently.

## Step 6 — Verify, then verdict

Run the `verify` gate on the suite/build/lint for the touched code: fresh output, exit codes,
real pass counts. When the Step 1 brief listed tests the diff reaches, the gate also runs
those test files by name, as well as the suite. Then give a clear verdict:

- **Ready**: no blockers, rules satisfied, evidence attached. Safe to MR/PR/push.
- **Not ready**: list blockers. Route back to `implement` (code wrong) or `design` (approach
  wrong). Don't soften a blocker into a suggestion.

With a shape finder, print its checked-and-sound declarations under the verdict: its
Verified-clean section on the `agents` path, the return's `clean.shape` on the `workflow`
path. A shape finding keeps its proposed shape as a code block in the report, on both paths.

**Before a ready verdict, write what changed.** Give the worklog a `## What changed`
section: 1 to 5 list items, one line each, that say what the change does for the person
who uses it, not the build steps. The user reads them at the publish question, and the
MR/PR Summary starts from them. After a fix round that changes what the change does,
rewrite the section. `journal.py digest` accepts only this form and names the line it
refuses.

**Journaled: show the digest with a ready verdict.** After the verdict's append, run
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" digest --stream <branch>` and show its
output under the verdict. The script computes what changed, what you decided alone, the
deviations and the files to read first from the journal and the artifacts, so you do not
retell them. A line that names `<file>:<line>` is a section the script could not read:
fix that section and run it again. Print the output as its own message, not inside a code
block, so its table renders.

**Journaled: the fix round records its dispositions too, and closes every one.** Append
`review-disposition` with `fixing` when you dispatch a fix for a finding. Append the closed
state (`fixed`, `rejected` or `deferred`) when the re-review confirms it. Close every `fixing`
key with a `review-disposition` before you append the verdict. `append` refuses a `ready`
verdict while a key is still `fixing` and its own `dispositions` does not close it. The
refusal lists the open keys and prints the `review-disposition` row that closes them. The
verdict's `dispositions` stays the final word.

**Before a fix round, offer a fresh session.** This applies after a `not-ready` verdict when
this session also ran design or implement, or when a shipgate line said the context is past
the `handoff` threshold. Print the brief with
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" handoff --stream <branch>`, and
recommend `/clear`, then `/shipgate`. The brief names the open findings and the fix round.

The fix round is implement work: its style rule applies before the first code edit.

## Disputed findings and the ledger

**When a finding is disputed**, by the user before the push or by a reviewer in a thread,
**steel-man** first. State the strongest case for their position: the real concern it
answers. Then hold or concede against *that*. A finding that survives the strong version
stays. A finding that only beat the weak version is withdrawn, and the reply says which.
Settled facts (a failing test, a security anti-pattern, a violated requirement) are corrected,
not debated.

Jot anything reusable from the review to the project **ledger** the moment it shows up.
Examples: a finding class that recurred across files, a convention the reviewers had to infer,
a check that would have caught the defect earlier. Write one dated line each, while you rank
the findings, not recalled at Capture. The ledger is the file the `ledger` setting names
(default `docs/ledger.md`). Write to it when a settings file sets `ledger` or when that file
already exists. A project with neither gets no new file from a review:

```bash
printf -- '- %s — <gotcha|style|decision>: <one line>\n' "$(date +%F)" >> docs/ledger.md
```

The Capture phase triages them (see `knowledge-base`). State plainly what you verified and
what you did not. Coverage honesty is part of the review.

## The MR/PR and the review-feedback cycle

On the user's publish go, and when reviewer comments arrive on the open MR/PR, read
`${CLAUDE_PLUGIN_ROOT}/skills/review/references/publish.md`: the security run on the commit,
the template, the issue link, the watcher handoff and the review-feedback cycle.

## Record the outcome (journaled projects)

The record forms and **The user's go** (commit and publish) are in `references/record.md`. The
standing rules at the top of this skill say when to read it.
