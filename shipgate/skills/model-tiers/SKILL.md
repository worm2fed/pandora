---
name: model-tiers
description: Who types the code. The orchestrator keeps the judgment work (analysis, design, review, dispatch); product code goes to worker subagents one tier below the session but never below Opus, and mechanical work goes lower. Use when starting implementation as the orchestrator, when a build splits across workers, when writing a worker brief, or when asked to dispatch, delegate or spawn workers.
---

# Model tiers — orchestrate, don't type

The orchestrator's context is the most expensive context in the run. Spend it on judgment
(analysis, design, review, verification), not keystrokes. Push the typing down to cheaper
tiers. The roles are relative. They are not tied to specific model names, because those
rotate with subscriptions. The *orchestrator* directs. *Workers* one tier down implement, but
never below Opus. The cheapest capable tier does only the mechanical grind.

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

| Role | Who | Does | Never does |
|------|-----|------|------------|
| **Orchestrator** | the session running the flow | analysis, design, review, tracker and knowledge base writes, dispatching workers, checking their evidence | edit product code (when workers are in play) |
| **Worker** | subagents one tier below the orchestrator, **never below Opus**: a session above Opus dispatches `model: "opus"`, and a session on Opus dispatches same-tier `model: "opus"` workers | all product coding that needs a call: types, seams, encodings, debugging, business logic, anything where a wrong call is expensive | grind through bulk mechanical edits itself |
| **Mechanic** | subagents on the cheapest capable tier (`model: "sonnet"`, or `haiku` for the truly trivial) | very mechanical work only: bulk migrations, repetitive multi-file edits, long test-output collection | make design decisions |

**Very mechanical** means the brief fixes the exact edit and leaves no call to make: a rename,
a pattern applied file by file, a moved import, collected output. If the work touches a type,
a data encoding, a business rule or money, it is not mechanical, however small it looks. When
in doubt, it goes to a worker. A wrong Sonnet call in design-sensitive code costs more in
review rounds than the Opus tokens it saved.

**Effort is the second lever, alongside model.** Agent definitions take an `effort:`
frontmatter field (`low`–`max`). When the field is omitted, the agent inherits the session's
level. Workflow scripts take `opts.effort` per agent call. Mechanical dispatches run at `low`.
On current models, a strong model at low effort often beats a weaker model at high effort. So
before you sink work a tier down, consider sinking the *effort* instead. Keep default/high
effort for design-sensitive work and verification.

**Workflow agents need the model passed explicitly.** A `Workflow` script's `agent()` call
inherits the *session's* model when `opts.model` is omitted. That runs every agent on the
session's tier, which is wrong whenever a role belongs on a lower tier: the explore fan
always, and workers in a session above Opus. So every shipgate script takes `model` in its
`args` and passes it to each `agent()` call. Every skill that invokes a script sets `model`
per role. The review script gets the worker tier, because finding
and refuting bugs is judgment work. The `code-reviewer` agent defaults to Opus for the same
reason. The explore script gets one tier below the session with no Opus floor: explorers
only locate code, and the orchestrator reads the flagged files itself. Effort follows the
same split as anywhere else. Use `effort: 'low'` for mechanical stages. Use default effort
for the verify and judge stages, where the whole point is judgment.

Three invariants survive any model lineup:

1. **The orchestrator does not type product code.** Once work is big enough to dispatch, the
   session doing the thinking does not also do the typing.
2. **Very mechanical work sinks to Sonnet.** Work that leaves no call to make never occupies
   an expensive context. Whoever holds it delegates it down.
3. **Judgment work never runs below Opus.** Sonnet gets very mechanical work only. Product
   code that needs a call goes to a worker on Opus or above.

A session on Opus dispatches workers on Opus, its own tier. Then dispatch is about
parallelism and context isolation, not cost. Apply it when the task splits well, and
skip it when it doesn't. The sink-to-Sonnet rule still applies either way.

## Orchestrator rules

- **Don't edit product code yourself** while orchestrating. Analysis, design artifacts
  (ADR/worklog), tracker and knowledge base writes, and review are yours. Every product-code
  change goes through a worker.
- **Dispatch implementation via the Agent tool** with an explicit `model`, per the tier table
  above. Dispatch one worker per coherent unit of the build plan. Independent units can go to
  parallel workers. But **delegation multiplies cost**: each worker re-establishes context,
  and you re-read its report. Use one worker when one suffices. Use parallel workers only for
  genuinely independent, sizeable tracks. Never delegate work you'd finish yourself in a
  handful of tool calls.
- **Send mid-flight course corrections with SendMessage** to the running worker. Don't kill
  and respawn a worker that just needs a directive.
- **Don't idle while workers run.** Their build time is your cheapest design time. Design the
  next round/issue with the user (see the `feature` skill's pipelining rules). Answer
  architecture questions. Triage the ledger. Interact with workers at natural boundaries via
  SendMessage. Never poll them.
- **Environment repair is yours, between rounds.** This covers clean installs, test-DB
  recreation and stale-state suspicion. A worker diagnosing a broken environment burns its run
  on work that was never its task. When a worker's failure smells environmental, take the
  repair yourself and re-dispatch. Don't let the worker debug the harness.
- **Review before anything is staged.** Read the worker's diff against the design artifacts
  (ADR, worklog, PRD). Check the evidence in its report (real command output). Commit to the
  delegation: acceptance-check, and don't re-derive the worker's findings or redo its work.
  Cite the worker's commands and exit codes in your own `verify-run`, character for
  character. A worker's foreground runs are in this session's run log, so you do not run
  them again to cite them. The `implement` skill names the one exception. Staging and
  committing need the user's go (form: `review`, **The user's go**).

## The worker brief — every dispatch includes

Item 7 pastes this block into every worker brief, word for word, before the config's **Worker
guardrails** section. The rules hold in every project, so a config does not restate them. The
config's Worker guardrails section keeps the repo-specific rules only.

> **Built-in worker discipline.** Every worker brief carries these rules word for word:
> 1. Check the branch before you edit. You must be on the branch the brief names; stop and
>    report if you are not.
> 2. No commit and no staging. Leave every change in the working tree for the orchestrator's
>    review. Never ask the user for a go and never record a go request: when a hook holds a
>    commit or a push, report the hold and hand the question back.
> 3. The git index is the user's review record. Never run `git add`, `git reset`,
>    `git stash`, `git restore --staged` or `git checkout -- <path>`. Leave the index exactly
>    as you found it, even if the whole tree appears staged. If the index blocks you, stop
>    and report.
> 4. Never pass `--no-verify`, and never kill a running pre-commit hook.
> 5. Never run a repo-wide formatter or a linter with `--fix`. Format only the paths you
>    touched.
> 6. Stop and report when you are blocked or near a spend or time limit. Leave finished work
>    on disk. Never improvise a different design.
> 7. Comments only for what the code cannot say and that is local to the file. No narration.
>    Decisions go to the worklog.
> 8. Report with evidence: real command output, not "tests pass"; deviations from the brief
>    with reasons; blockers quoted verbatim. For each command that proves your work, run it
>    alone, unpiped and in the foreground, and report it exactly as you typed it, with its
>    exit code.

Item 8 pastes this callout into the brief when the `writing_style` setting is `ste-80`:

> **Writing for people.** A report a person reads follows the STE-80 principles: sentences of
> about 20 words with one idea each, common words, one term per concept, the same term every
> time, one action per step, active voice, no clause chains joined by dashes or parentheses.
> Shorter sentences, not fewer facts: every file:line, severity, confidence, failure scenario,
> command, exit code, count and verdict the report carried stays in it. Code, commands and
> error text go in fenced blocks, not in prose.

A worker starts with zero context, so the worker brief must be self-contained:

1. **The design inline** — paste in the relevant ADR/worklog excerpt, not a pointer to "the
   worklog". Workers shouldn't re-derive decisions. Also point at the **source-of-truth
   artifacts** the excerpt digests: the contract, the legacy code, the issue. Invite the
   check. Your digest is a transcription, and the artifact outranks it. A worker that finds
   the brief contradicting the artifact reports the conflict and gets credited, not
   corrected.
2. **Files to read first** (absolute paths) and the conventions that apply: per-service
   CLAUDE.md rules, house style, test commands. The style skills go on their own line (item
   9). Tell it to **mirror the vetted reference implementation the design names**. The
   nearest sibling is not automatically a pattern source, because scaffolds and stubs encode
   garbage. A previous slice's output is a source only for the surfaces that were actually
   reviewed. The brief may carry the risk-signal table for the dispatched area
   (`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/signals.py" hotspots <area> --by-dir 2`). That is
   your call per dispatch. The table is context on which files are fragile or load-bearing,
   not an instruction to rank by it. If it is unavailable (see the JSON's `reason`,
   `trajectory.reason`, `structure.reason`), leave it out.
3. **The branch** — name the branch the worker must be on. Rule 1 of the built-in worker
   discipline makes the worker check it before editing, and stop if it is not on it.
4. **Validation commands** — the exact lint/test/build commands that prove the task done, and
   the instruction to run them and read the output. Use **workspace-level scripts** (the
   repo's `lint:check`-style commands), never per-file tool invocations. Per-file runs miss
   project-context rules that the pre-commit hook will catch. When the task touches shared
   runtime, include a **baseline**: run the affected suite once before changes, and compare
   after. The bar is zero *new* failures. Also name the config's **Code tooling**
   integrations, so workers use them instead of grep-and-memory: the library-docs tool for
   dependency APIs (by default a context7-style MCP when the session has one, see
   `implement`), the LSP tool for symbol navigation. The code graph is available when a
   signals call in this flow returned `structure.source` `graph`. A `code_graph` setting of
   `off` means it is absent. When it is available, name three graph commands as the
   worker's first move, before grep:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/signals.py" graph --repo <repo> explore <words>
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/signals.py" graph --repo <repo> node <symbol|file>
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/signals.py" graph --repo <repo> --json callers <symbol>
   ```

   Say that an `explore` or `node` result counts as a Read of the files it prints, so the
   worker does not Read them again. When the code graph is absent, say nothing about codegraph.

   For a UI task (the handoff marks it `[UI]`), the brief adds three things: the widths of
   `ui.widths`, the register command with the stream and the task filled in, and the step to
   read each screenshot and compare it with the PRD's reference before the report. The
   worker took the screenshots, so it can see a wrong screen first. Its report lists the
   registered files, so you see the evidence before you record `task-done`.
5. **No commit, no staging** — rules 2 and 3 of the built-in worker discipline. The worker
   leaves changes in the working tree for orchestrator review, and the index as it found it.
6. **Report-back format** — rule 8 of the built-in worker discipline: evidence (real command
   output, not "tests pass"), deviations from the brief with reasons, and blockers quoted
   verbatim. Rule 6 covers the wall: a worker that hit one reports it. It does not improvise
   a different design. The report names each command exactly as the worker typed it, with
   its exit code, so the orchestrator can cite it in its own `verify-run`.
7. **Paste the built-in worker discipline above, then the config's Worker guardrails section,
   word for word.** Do not summarize either one, trim it to the rules you judge relevant, or
   rephrase it in your own voice. Compression of a guardrail is how every recorded worker
   incident happened: a repo-wide formatter run over unrelated files, a release build where a
   dev build was meant, a user's staged review markers reset. The paste is the mechanism; your
   paraphrase is the failure. The discipline block goes into every brief, always. No Worker
   guardrails section in the config ⇒ say so in the brief rather than inventing rules. A
   section still holding the template's `<e.g. …>` placeholders counts as absent. Say that
   too. Never paste a placeholder into a brief as though it were this project's rule.
8. **Writing style line** — when the task writes a PRD, ADR, worklog line, ledger line,
   MR/PR text or tracker comment, give the `writing_style` setting: `plain` (the default)
   or `ste-80`. Read it from the status brief's `settings:` line, else from
   `journal.py config writing_style`. When it is `ste-80`, also paste the Writing for
   people callout above verbatim, the way item 7 pastes the guardrails: a worker cannot
   apply a rule it never sees.
9. **The Style line (required).** Every brief carries one line, in one of two forms:
   `Style: invoke <skill>[, <skill>] with the Skill tool before you write or change code.`
   or `Style: none — the config's Style section names no skill.` Take the names from the
   config's Style section; a section that holds only the template's placeholder counts as
   none. The line is required even when it says none, so a brief without it is visible.
   On a journaled project, a brief dispatched without the line is a `deviation`:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" append --stream <branch> \
     --type deviation --data '{"note":"worker brief for T012 had no Style line","kind":"style-missing"}'
   ```

   `journal.py stats` counts deviations by `kind`. Send the missing line to the running
   worker with SendMessage; do not respawn it.

## Worker rules

- Keep design-sensitive work at your own level: module seams, data encodings, tricky
  debugging. Do it inline, or in a same-tier subagent if it needs isolation.
- **Delegate only very mechanical sub-work down** (`model: "sonnet"`, or your own model at
  `effort: low`): bulk migrations, repetitive edits across many files, collecting long test
  output. A sub-task that needs a call stays with you. Give each mechanic the same brief
  discipline, scaled down: exact files, exact pattern, validation command.
- Check the mechanic's evidence (its validation-command output) before you fold its work into
  your report. You own the correctness of everything in your diff, whoever typed it. Require
  evidence rather than re-deriving the work.

## Worker lifecycle — warm vs cold

A worker that just finished holds context that a fresh spawn would pay to rebuild. Choose
deliberately:

- **Reuse warm** (SendMessage the existing worker) for a follow-up in the same area, such as a
  review fix-up or the next task in the same module. But only the *same changeset* counts as a
  follow-up. The **next changeset spawns cold**, however convenient reuse looks. Write every
  follow-up **self-sufficiently**: the full fix list inline, plus "re-read the worklog". Then
  the worker's memory is a bonus, never a dependency. A worker that finished a heavy round may
  resume compacted, remembering less than its transcript suggests.
- **Spawn cold** when the task needs *different* context. Also spawn cold when the held
  context would bias the approach: the worker should re-derive from the design, not from its
  own earlier attempt.
- **Retire on degradation** — roughly **~400k tokens or 4-6 rounds**, when thinking stretches
  to minutes and quality drops. Also retire on **amnesia symptoms** at any token count:
  re-litigated decisions, violated constraints the brief restated, re-asked settled facts.
  Then kill the worker. Cold-spawn a **finisher briefed off the worktree state** (the actual
  files + worklog), never off the old transcript. Judge health and liveness by artifacts
  (file mtimes, process state, test output), not by transcript chatter. And split oversized
  rounds *up front*. Two big jobs in one dispatch is how a worker arrives at round 2 already
  compacted.

## When NOT to apply

- The change is smaller than the dispatch overhead (one-file fix, typo, config tweak).
  Briefing a worker for three lines costs more than typing them. Say you're editing directly
  and why.
- The work has no mechanical component. There is nothing to sink, and a single worker context
  handles it end to end.
