---
name: design
description: Turn a clarified PRD into a committed design and a build plan. Runs code-architect subagents in parallel to compare approaches, recommends one, lets the user pick, records genuine decision forks as ADRs, and writes the worklog (Design + Build Plan sections). Use after the Clarify gate passes and before implementation.
---

# Design

Design is where you decide *how*, with real alternatives, before you commit the team's time
to building. The output is two things. One is a **design** the implementer can follow. The
other is a **build plan** they can execute task by task. Both live in one worklog.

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
> If the config's Style section names a style skill, invoke it before you decide a new type,
> a changed signature or a declarations task.

> **Journaled project — name the stream before you start.** A project is journaled when
> the status brief is present, or `.claude/shipgate.json` exists and `journal.py config db`
> prints a `db` that is not null. On such a project the design is owed to a stream.
> The stream is the branch this PRD's work takes. Use the stream the status brief lists for
> the PRD's `Issue:`. In the normal flow it exists from clarify. Otherwise use the name the
> config's **Branching** pattern gives the issue, whether or not that branch is checked out
> or exists yet. No stream of that name? Open it with `flow-started {request,
> branch}` in the same append. The event owed here is `design-committed`. Append it as the
> worklog is written
> (Step 4), in that turn, whether or not a fork is still awaiting the user. The Stop hook
> does not check it, so Step 4 is the only thing that writes it.

## Step 1 — Explore design options in parallel

Subagents don't read the project config themselves. So each architect brief must include the
relevant config excerpts: the knowledge base's recall pointers, and any store/page conventions
the architects would otherwise miss.

Then dispatch **`code-architect` subagents scaled to how open the solution space is**. When
the design has a genuine fork, run the full fan of three at once, one per philosophy:
`minimal-change`, `clean-architecture`, `pragmatic-balance`. Committed, distinct
philosophies are what surface the real trade-off. A single "balanced" design hides the
choice you're actually making. When constraints leave essentially one viable approach, one
architect is enough, or you design inline. Don't fan out to manufacture alternatives that
don't exist. Give each architect the PRD, the impact map from `route-and-map`, the essential
files surfaced during exploration, and any relevant prior ADRs.

## Step 2 — Synthesize and recommend

> **Writing for people.** A report a person reads follows the STE-80 principles: sentences of
> about 20 words with one idea each, common words, one term per concept, the same term every
> time, one action per step, active voice, no clause chains joined by dashes or parentheses.
> Shorter sentences, not fewer facts: every file:line, severity, confidence, failure scenario,
> command, exit code, count and verdict the report carried stays in it. Code, commands and
> error text go in fenced blocks, not in prose.

Read all three blueprints. Then **read the key files they cite yourself**. Don't design off
their summaries alone. The orchestrator reading the actual code is what keeps the design
honest. Present to the user:

- A short summary of each approach and its core trade-off.
- The concrete differences that matter (files touched, new abstractions, risk).
- **Your recommendation, with reasoning** grounded in this codebase and the impact map.
  Several existing precedents can sometimes serve as the reference implementation. Then
  compare them with
  `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/signals.py" hotspots <candidate-files> --json`.
  Prefer the proven one: lower `fix_rate`, higher `age_days`, higher `fan_in`. State that
  choice in the worklog's **Reference implementation** rationale. The signals can be
  unavailable; the JSON's `reason`, `trajectory.reason` and `structure.reason` say why. Then
  choose on reading alone, and say so. When that JSON says `structure.source` is `graph`, you
  may also see who already uses each candidate, one call per candidate symbol:
  `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/signals.py" graph --repo <repo> --json callers <symbol>`.
  Relay a top-level `advisory` as one line. When the code graph is absent, compare as before,
  plus that one advisory line.
- Then ask which approach the user wants. Make a real recommendation. "Here are three
  options, you decide" wastes the analysis you just did.

**Executive mode** (the `autonomy` setting is `executive`): Escalate to the user only in the
cases `feature`'s executive contract names. The reversibility lens below finds one of them, and
an approach you genuinely can't rank is another. The ADR in Step 3 is the record; note that it
was an executive decision. Present the committed choice and its rationale in the phase summary,
so the user can veto it.

Before you commit to the recommendation, run a few quick lenses on the leading approach. If
the config's **Thinking lenses** section maps lens skills to Design, invoke them. Otherwise
just apply the idea. Always run reversibility and pre-mortem. Run the rest when their
condition holds:
- **reversibility** — Is this a one-way door (schema migration, public API, shared write
  path), or is it easily undone? One-way doors deserve more deliberation *and* an ADR.
  Reversible choices can move fast. This lens directly informs what you record in Step 3.
- **pre-mortem** — Ask "assume this design shipped and caused an incident — why?" Surface the
  top failure mode now, while changing the design is free. Fold the mitigation into the plan.
- **steel-manning** — Use it when the runner-up is close, or is the user's own preference.
  State the runner-up's strongest case: the real concern it answers, as its best advocate
  would put it. Then answer *that*. A choice that only beats the weak version is not yet a
  decision. Agreement by reflex is the failure mode. Skip this lens when the choice is
  trivial or cheaply reversible.
- **second-order** — Use it when the change has downstream coupling (not a two-way door). Ask
  "and then what?" at three horizons: the next request, the next deploy (what the team does
  because of this), and 10× scale or adoption. Stop at the first effect that changes the
  decision. Don't invent cascades.
- **via-negativa** — Ask whether the problem goes away if you remove something, or do not add
  it (a layer, a flag, a dependency). Ask it of every blueprint, not only the minimal-change
  one. Never remove a load-bearing guard, test or validation to get there.
- **TRIZ** — Use it when two requirements seem mutually exclusive ("stable AND evolving",
  "fresh AND cached"). Don't take the midpoint. Separate them in time, space, condition or
  level: a versioned contract over an evolving implementation, a TTL, strict only for
  sensitive ops. If one option is plainly better, or a standard pattern already resolves it,
  just pick it. If a cheap measurement would settle which side matters, measure instead.
- **margin-of-safety** — Use it when the design sets a timeout, limit, pool size or capacity.
  Size the buffer to the cost of being wrong, not to the point estimate. Measure before
  padding. Skip the buffer where the value adjusts live at no cost.

## Step 3 — Record decision forks as ADRs

When the `writing_style` setting is `ste-80`, the Writing for people rule applies to
each ADR. When it is `plain`, the default, write it as before.

Write an ADR for each genuine either/or where the team will want to remember *why* it went one
way. Do not write one for every detail. Real forks are things like a data model, a sync vs
async boundary, or a build-vs-reuse call. Write each ADR in the ADR home, the directory of the
`artifact_homes.adr` setting. The default is `docs/adr/NNNN-<title>.md`. A home outside the
repo, such as a wiki, is no setting: when the config's Knowledge base section names one in
words, write the ADR there. Follow any page conventions the project config declares. Use
`${CLAUDE_PLUGIN_ROOT}/skills/design/references/adr-template.md`. Number the ADRs
sequentially.
ADRs are immutable once accepted. To change a decision, write a new ADR that supersedes the
old one. The ADR *is* the record. Only if the decision carries product-significant weight,
note it in the knowledge base (via `knowledge-base`) with a link back to the ADR.

Carry the `Issue:` reference from the PRD header into every ADR and into the worklog. Each
artifact should stand alone, so a reader (or `grep #ID`) finds the whole trail without
hopping.

## Step 4 — Write the worklog

When the `writing_style` setting is `ste-80`, the Writing for people rule applies to
the worklog. When it is `plain`, the default, write it as before.

Create the worklog in the worklog home, the directory of the `artifact_homes.worklog`
setting, from
`${CLAUDE_PLUGIN_ROOT}/skills/design/references/worklog-template.md`. The default home is
`docs/prd/<feature-kebab>.worklog.md`, next to its PRD. Follow any page conventions the
project config declares. The worklog has two sections with different lifecycles:

- **Design** — the *how*: architecture, components, data flow, API/contract changes, data
  model. This section is stable once agreed; treat edits as deliberate. Fill the template's
  **Reference implementation** section. New code should mirror the vetted reference
  implementation that the design names. The nearest sibling is not automatically a pattern
  source, because scaffolds and stubs encode garbage. A previous slice's output is a source
  only for the surfaces that were actually reviewed. Template drift compounds slice over
  slice. When the work **ports or migrates existing behavior**, also fill
  **Pre-authorized deltas (ports/migrations only)**. List there every intentional divergence
  from the source-of-truth artifact, declared up front. The review phase's parity gate
  consumes this list. Anything not on it counts as an unauthorized behavioral difference.
- **Build Plan** — ordered tasks, **with tests as tasks** (never a separate doc). Mark a task
  `[P]` when it's independent of its siblings and could be done in parallel. Each task names
  the file(s) it touches and what "done" means. Write each task line as the worklog
  template's Build Plan rule says: a bullet, a box, then the id `T` and digits, bare or
  bold (`- [ ] T001 — title`, `- [ ] **T001**: title`). The journal skips a line in any
  other form. When the project sets `ui.globs`, put each task's files in backticks after
  `file(s):`, or write `file(s): none`. The journal marks a UI task from those paths, and a
  UI task needs screenshots before `task-done`. So `design-committed` refuses a task line
  with neither form, and its refusal names that line.
  This section is *living*: implementation ticks the boxes and logs deviations here. A slice
  can **introduce new domain shapes** (entities, value objects, error unions, command/handler
  signatures) or change an exported signature. Then plan a **declarations task** ahead of that
  slice's body tasks. It holds types and signatures only, with bodies throwing `unimplemented`.
  Its "done" is a test-inclusive type-check passing, plus a review of the declarations alone
  (see `implement` — Types round). Scope it to the slice, never the whole feature. A
  feature-wide types round is big design up front wearing a functional hat. Keep the
  declarations task after exploration, because some shapes only exist once the wire and DB
  reality are known.

Order the build plan so dependencies are respected. Put setup/shared foundations first, then
the feature slices, then polish. Verify that every PRD requirement (FR-###) and success
criterion (SC-###) maps to at least one task. A requirement with no task is a requirement
you'll forget to build. An id that no task can build, such as a criterion an eval measures,
gets a Traceability line with the reason.

**Check it with `links uncovered` (experimental).** Once the worklog is written, before
`design-committed`, run the check on this stream's PRD only:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" links uncovered <prd> --json
```

Its `ids` list holds each FR and SC id that no task covers, by the rule above, with its
`class`. The check tests the artifact graph of ADR 0046: it stays only if it finds a gap
that a design missed. For class `no-worklog`, set the worklog's `prd:` to the PRD and run it
again. Give each other listed id a task, or a Traceability line with the reason. An id with
a reason line stays listed: count it as with a reason. Then write one line under
**Traceability**:
`Uncovered ids: <n> listed, <n> new task, <n> linked to a planned task, <n> with a reason.`
The last three add up to the first. With no `python3`, no PRD or a non-zero exit (1: the
settings file cannot be read), write `Uncovered ids: not checked (<why>).` The check never
blocks `design-committed`.

**Rank the plan's files by risk, and plan from the ranking.** Run the signals over the
existing files the build plan changes:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/signals.py" hotspots <files the plan changes> --json
```

The JSON's `ranking` lists the top files with their `fix`, `churn` and `fan_in` labels, and
the `source` of the structure half. A task that changes a `top` or `high` file gets a test
that pins the file's current behaviour before the change. Name those files in the
worklog's **Design** section. Copy `ranking` unchanged into `design-committed` (below), so
the journal shows which ranking the design used. When the signals are unavailable,
`ranking` is `{"source":"none","unavailable":<reason>}`; record that too. Relay a top-level
`graph_note` as one line.

**Journaled: append `design-committed` as the worklog lands.** The form is under **Record the
commit**. The event records that the design and build plan exist at a path. It does not
record that every fork is closed. An escalated one-way door stays `proposed` in its ADR, and
the event's `open` list names it. The user's answer lands later as
`gate-decision {gate: design, raised_by: user}` (a `deviation` with
`kind: design-change` on a veto). Do not hold the event back until the
answer. That leaves the status brief at the previous phase with a worklog on disk: the stuck
flow the journal exists to prevent.

## Record the commit (journaled projects)

This is Step 4's append. Append `design-committed` as the worklog lands, with artifacts by
path, so a later session knows exactly what to open:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" append \
  --stream <branch> --type design-committed \
  --data '{"issue":"<issue-id>","worklog":"docs/prd/<slug>.worklog.md",
           "adrs":["docs/adr/0007-async-export.md"],"open":["docs/adr/0008-schema-change.md"],
           "ranking":{"source":"graph","files":[{"path":"api/export.py","fix":"top","churn":"high","fan_in":"mid"}]}}'
```

`open` lists the ADRs still awaiting the user's answer. Omit it when there are none.
`journal.py vocab --shape
design-committed` prints the rules it must meet. The
design is committed from your side the moment the worklog exists. If the status brief does not
list the stream, open it in the same `--batch`. Put a `flow-started` line first (for the stdin
form, see `verify`).

In epic mode, before you queue a design, commit a queued one or record that a merge
invalidated one, read `${CLAUDE_PLUGIN_ROOT}/skills/feature/references/epic-mode.md`. It holds
the `design-queued` and `design-invalidated` records and the `issue` key they share with
`design-committed`.
A missing or unreadable database is an infrastructure failure, not a reason to skip the
append. Surface it loudly. Continue un-journaled only with the user's acknowledgement.

## Step 5 — Hand off to a fresh session

The build runs best in a new session. Every later turn pays for the design context, and the
artifacts now hold the state. Journaled: once `design-committed` lands, print the handoff
brief:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" handoff --stream <branch>
```

Show it in the phase summary and recommend a fresh session: `/clear`, then `/shipgate`. The
new session builds the same brief from the journal, so it does not need this conversation.
A nuance that lives only in the conversation must go into the worklog first. Un-journaled,
write the same items from the worklog by hand: role, phase, artifact paths, next task, open
gates, the rules that bind, where to report.

## Guardrails

- **Honor the impact map and CLAUDE.md.** The design must respect where code belongs and
  whatever obligations the impact map flagged. Call out explicitly any task that touches a
  shared write path, a migration, or a public API. Those carry breaking-change obligations
  that the implementer must handle deliberately.
- **Don't gold-plate.** Design for the PRD, not for an imagined future. The minimal-change
  architect exists to keep the others honest.
- **Stop after the plan.** Hand off to `implement`; don't start coding here.
