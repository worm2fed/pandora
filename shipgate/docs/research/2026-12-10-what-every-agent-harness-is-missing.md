---
title: "What every agent harness is missing" — an article held against shipgate
date: 2026-12-10
status: research note — prepared the user's decision of 2026-12-10; the answers are in Decisions (2026-12-10)
sources:
  - https://glass.ramp.com/news/what-every-agent-harness-is-missing
  - https://arxiv.org/abs/2608.25512
  - https://code.claude.com/docs/en/hooks
  - ./2026-11-15-agent-harness-audit.md
  - ./2026-12-07-batch5-triage.md
  - ./2026-12-07-gate-review-prep.md
  - ../adr/0023-the-users-go-is-recorded-where-the-user-answers.md
  - ../adr/0042-skill-text-is-cut-on-a-measured-ablation-and-harmful-text-goes-first.md
  - ../adr/0047-a-deviation-names-its-kind.md
  - ../adr/0048-the-retro-counts-in-a-command-and-proposes-in-a-user-only-skill.md
  - "#37 (its plan), #85, #142"
  - this repository's flow journal, read-only
---

# "What every agent harness is missing", held against shipgate

Each fact is marked: **read** (read in the source on 2026-12-10: the article, a doc page,
an issue, an ADR or an earlier note), **measured** (measured in this repository on
2026-12-10), or **author** (only the author says it). A table cell with no mark is
**read**.

## Recommendation

1. **The article is of low direct use for shipgate.** Its one idea is "everything in the
   harness is a plugin". It argues for a company that runs many agents for many teams on
   one runtime that it owns. shipgate is one plugin on a runtime it does not own (Claude
   Code), for one person. Five of the article's seven claims either do not apply or are
   already in shipgate.
2. **One idea is useful: "swap a plugin, measure performance, and keep building".** The
   swap part is cheap in shipgate already: settings such as `orchestration.review` and
   `code_graph` choose a component. The measure part is not cheap. The evals cost money,
   and the production journal cannot split a count by session model, plugin version or
   setting. Measured here: 0 of 6,729 events in this repository's journal carry a model,
   a plugin version or a setting.
3. **The option to put to the user (a new capability, not a follow-up):** the
   `session-started` row records the session's model and the plugin version, and `retro`
   splits its counts by them. The user runs flows on two session models, and #37's
   definition of done asks for per-model results. Do it after #85 ships, as its own small
   change. It is a hook change, so it takes the full security review.
4. **Watch two more:** a `layer` on a deviation (which layer caused it: plugin text,
   plugin code, Claude Code, the model, or the user's own setup), and the settings in force
   on the same session row. Neither has data that shows a wrong result today.
5. **Reject the rest** for this user: a plugin rewrite, a shared harness for many teams,
   a swappable encrypted store, and an agent that writes its own plugins.

## Decisions (2026-12-10)

The user answered this note and the note of the same day on unhobbling agent harnesses in
one decision, relayed by the lead session.

1. **The per-session record of the model and the plugin version (rank 1)** is issue #142.
   It is built after #85.
2. **A `layer` tag on deviations (rank 3)** goes on #37's wait list. Its trigger, as in #37:
   when a fix goes to the wrong layer twice.
3. **The settings in force on the session row (rank 2)** goes on #37's wait list. Its
   trigger, as in #37: when a settings decision lacks data.
4. **The rejected ideas stay rejected:** a plugin rewrite, an agent that writes its own
   plugins, a shared harness for many teams, and a swappable encrypted store.

#142 supersedes the smallest form of rank 1 below. No hook payload carries the model
(measured for #85: SessionStart, UserPromptSubmit, PostToolUse, PostToolUseFailure and
Stop). So the record rides #85's `session-ended` row, and the model comes from the
transcript. `retro` splits the observed share of verify runs, the review cycles at the first
verdict, the deviations and the user decisions after implement (read, #142).

## Why this note

The user asked how useful this article is for shipgate. It came out on 2026-12-09. Its title
promises what every harness is missing. shipgate is a harness around a coding agent, so the
question is which of its claims point at a real gap here.

## Method

| Step | Input | Size |
| --- | --- | --- |
| Read the article | The page, fetched once as HTML and turned into text with a stdlib script | about 12,000 characters, read in full |
| Read the source of its central claim | The arXiv abstract page of the paper it cites | 1 page |
| Read the runtime contract | Claude Code's hooks reference, for the fields a SessionStart hook gets | 1 page, partly read (see **What was not checked**) |
| Read shipgate on main (0.55.1) | README, glossary, ADR index (50 ADRs), the three audit-era notes, #37's plan | as cited |
| Count the journal | This repository's journal, read-only: `journal.py retro` and a direct SQLite read | 6,729 events; retro window 2026-11-11 to 2026-12-10 |

No eval ran. No paid service was used. No text of this repository or its journal went to an
outside service.

## Who wrote it, and what they sell

- The author leads Laminar, "Ramp's custom harness and managed
  agents platform" (read, quoted).
- The page is on Glass News, the engineering blog of Glass. Glass is Ramp's agent product,
  and the page ends with a waitlist link for it (read).
- Laminar "runs millions of sessions a day across 100+ agents" (author).
- The article's closing vision is a Glass that writes, tests and stores custom plugins for
  each company (read). So the article argues for the architecture that Glass is built on.
  It is a position piece, not a study: it reports no measurement of its own claims.

## What the article claims

In the article's own terms first. The evidence column says what the claim rests on.

| # | Claim | The article's reason | Evidence |
| --- | --- | --- | --- |
| C1 | Everything in the harness should be a plugin, and new function can be added "independently of other existing plugins" (quoted) | A 2026 paper on "spatiotemporal composability"; the author ported its library, Cordis, from TypeScript to Python as Pydis and shows a harness built from 9 plugins | Assertion, plus a code sample. The paper exists (read, see below) |
| C2 | A product and its harness are different layers; Codex or Claude Code is not "the entire harness" | When you investigate an agent's trajectory, you must know which layer is responsible. A product may need a harness primitive such as "pausing a loop for an approval or steering a subagent mid-turn" (quoted); owning the harness lets the team add it natively | Assertion and an analogy ("You wouldn't call Salesforce a database") |
| C3 | Invest in a harness that "makes changing your mind cheap" (quoted) | "Half of what we build in harnesses today" goes obsolete. Examples: compaction made unneeded by 10M-token windows, a tool-call script mode made unneeded by models that emit parallel calls, swarm patterns beaten by one stronger model. "Swap out a plugin, measure performance, and keep building" (quoted) | Assertion with three hypothetical examples; no measurement |
| C4 | Many teams should share one harness, and each team adds its own last 20% as plugins | Off-the-shelf harnesses "hit a wall" on bespoke needs; one team's plugin becomes another's starting point; the code stays proprietary | Assertion, plus a quote from a vendor CEO on vertical agent platforms |
| C5 | Persistence is a service slot, so a team can swap the store | Example: an M&A team stores sessions in its own bucket, encrypted with its own KMS key, with a one-line wiring change | Illustration code; no report that it ran |
| C6 | A harness must be legible: "every abstraction you add on top of it needs to earn its place" (quoted) | Four years of the author's work with LLMs; `llm.generate()` as the ideal | Assertion from experience |
| C7 | With clean plugin boundaries, the agent itself can write, test and store plugins for a company | Most companies will not staff a platform team | Vision for the vendor's product |

### The paper behind C1

The arXiv page names the paper "A Programming Paradigm for Spatiotemporal Composability",
dated 2026-08-26, by three authors (read). Its abstract defines two properties (read):

- **temporal composability**: the runtime can fully revert a component's side effects when
  the component is removed;
- **spatial composability**: components declare their dependencies, and the runtime
  activates and deactivates them as the context changes.

The abstract says the authors built these ideas into Cordis. The article says DeepSeek
released the paper. The abstract page shows no affiliation, so this note did not verify
that (author). The article uses only the slogan "everything is a plugin". It does not use
the paper's two properties.

## What shipgate has for each claim

shipgate on main is 0.55.1. In the article's terms, Claude Code is the runtime that owns the
loop, and shipgate is a plugin on it: skills, agents, hooks, scripts and a journal.

| # | What shipgate has today | Partly there | Absent |
| --- | --- | --- | --- |
| C1 | shipgate is itself a plugin on Claude Code's plugin system. Inside it, components are chosen by settings: `orchestration.review` and `orchestration.explore` (`agents` or `workflow`, `shipgate/README.md:72-73`), `code_graph` (`auto`, `off`, `root`, `shipgate/README.md:75`, ADR 0007), `clarify_confirm` (`shipgate/README.md:68`), a style skill for the canon reviewer (ADR 0012), knowledge-base stores declared in the config. Hooks no-op when a project does not use shipgate (repo rule for `<plugin>/hooks/`) | Temporal composability: experimental commands leave by a stop rule (`links bind` and `findings`, #113), the legacy config read leaves after 2027-01-23 (#71), evidence roots are pruned (ADR 0031, ADR 0032) | A general "remove a component and revert all its effects". No data shows a need |
| C2 | The pause for approval: the user's go is recorded where the user answers (ADR 0023); a PreToolUse guard refuses a publish with no go. Steering: a teammate session reports to its lead (`report_to`, `shipgate/skills/feature/SKILL.md:101-106`), and every question goes to the lead (#110, 0.55.1) | Which layer is responsible: a deviation names a `kind` (ADR 0047), and the 2026-11-15 audit split two habits off as "outside the plugin" (`2026-11-15-agent-harness-audit.md:162-166`). No record names the layer | A lead's state in the journal: in work as #138 |
| C3 | The principle is already adopted: "Every harness component is a hypothesis about a current model limit" (`2026-11-15-agent-harness-audit.md:78-79`). Skill text is cut on a measured ablation (ADR 0042, #32). The eval baseline holds rows per case and model (ADR 0034). Compaction: the handoff brief (ADR 0021) and the context nudge (ADR 0022) | Measure after a swap: only the evals split by model, and they cost money (see **Does the gap cost us**) | A production count split by session model, plugin version or setting (measured: 0 of 6,729 events; `shipgate/hooks/session_start.py:241-246` records only `session` and `source`; the journal's `meta` table keeps the plugin version of the day the database was made, `shipgate/scripts/_journal/store.py:103`) |
| C4 | Config layers per section and per key: repo, umbrella, user (ADR 0018, ADR 0028). A shared style plugin (astrolabe) under a project's own style skill | | A shared harness for many teams. shipgate has one user |
| C5 | The journal's path is a setting (`db`); the store is local SQLite (ADR 0001). Raw evidence stays outside the repo, and notes carry counts only (repo rule) | | A swappable or encrypted store. No need |
| C6 | The #37 follow-up bar: a follow-up is built only when it gives a wrong result or blocks a real flow. Stdlib scripts with no dependency. A skill body fits the compaction window (ADR 0041). #137 cuts the orchestrator's size | | |
| C7 | `/shipgate:retro` turns journal counts into proposals for skills, rules and cuts; only the user starts it, and it edits nothing (ADR 0048, `shipgate/README.md:216`) | | An agent that writes and ships its own plugins. Rejected below |

## Does the gap cost us

Counts from this repository's journal, window 2026-11-11 to 2026-12-10, previous window in
brackets (measured, `journal.py retro`):

- events 3,607 (705); work streams 56 (21); sessions 97 (19).
- deviations 185 (14). With no `kind`: 48 of 185, 26% (12 of 14, 86%). Since 0.54.0,
  `append` refuses a deviation with no `kind` (#34).
- verify runs 567 (91); observed 302 of 350, 86%.
- review findings: precision 907 of 1,110, 82%.
- user decisions after implement starts, go gates out: 118 of 243, 49%.

Facts that bear on C3, the one gap that can cost:

- The user runs flows on two session models. The 2026-11-15 audit counted 108 Opus and 46
  Fable main sessions and said "No result below is split by model yet"
  (`2026-11-15-agent-harness-audit.md:53-54`) (read).
- #37's definition of done asks for an eval baseline "per session model" and a retro over
  one month of journals (read). The retro command has no model split: `retro.py` has no
  model field (measured).
- The re-baseline of the evals on both models cost 211.64 USD, of it 10.33 USD void by the
  account's 5-hour limit (read, #37 plan, step 6).
- Every count above is a sum over both models and over every release in the window. A
  change that helps one model and hurts the other shows as no change.

No data shows a wrong result from any other gap in the table. For C2's layer question:
"no data". No record says how often a fix went to the wrong layer.

## Judgement

Ranked by value for this user: one person who runs long multi-session flows with a lead
session and teammate sessions, on two session models, under usage limits. The #37 bar
applies: each ADOPT below is a new capability, so it is an option with its cost, for the
user to decide.

| Rank | Idea (claim) | Verdict | Smallest form, or the reason |
| --- | --- | --- | --- |
| 1 | Measure after a swap: split production counts by session model and plugin version (C3) | **ADOPT, as an option** | `session-started` gains `model` and `plugin`. The hooks reference says only SessionStart input carries `model`, and Claude Code "doesn't always include it" (read, quoted); a missing value is stored as absent, never guessed. The plugin version comes from the plugin's own manifest, as `plugin_version()` reads it (`shipgate/scripts/_journal/plugin.py:84`). `retro` splits four of its existing counts by model through the session label on each event: observed verify runs, review precision, user decisions after implement, deviations. Touches `shipgate/hooks/session_start.py`, `shipgate/scripts/_journal/retro.py`, the vocab shape of `session-started`, the README's `retro` row. A hook change: full `/security-review`, a separate merge question, a version bump. Proof: a hook test with and without `model` in the input, a retro test over a two-model fixture, then one real week whose retro prints a split. Cost: one small flow. Do it after #85, which is in work on the same hook family and records a session's maximum context |
| 2 | Record the settings in force on the same row (C1, C3) | **WATCH** | The swap side is built (the settings). With rank 1 in place, the settings line could ride the same row, and `retro` could compare two settings. Build it when a setting decision has no data to decide on. Today no open decision turns on a setting |
| 3 | Name the responsible layer (C2) | **WATCH** | A `layer` key on a deviation and on a retro proposal: plugin text, plugin code, Claude Code, the model, the user's setup. ADR 0047 gives the `kind`; the layer is not recorded. Build it when a retro proposal sends a fix to the plugin that belongs to another layer, twice. No data today |
| 4 | Re-check each component when the model changes (C3) | **Already there** | The audit's principle, ADR 0042, the eval baseline per model. Nothing to build |
| 5 | A pause for approval and steering mid-turn (C2) | **Already there** | ADR 0023 and the publish guard; `report_to` and #110. The lead's own state is #138, in work |
| 6 | Every abstraction earns its place (C6) | **Already there** | The #37 follow-up bar, ADR 0041, #137 |
| 7 | Rebuild shipgate as a plugin graph with revertible effects (C1) | **REJECT** | shipgate does not own the loop. Claude Code's plugin system is the composition layer, and shipgate's settings are its slots. A rewrite fixes no measured fault |
| 8 | An agent writes, tests and ships its own plugins (C7) | **REJECT** | The repo is public, and a hook runs on every user's machine. A change needs the user's go and, for a hook, a full security review. `retro` already proposes, and the user decides (ADR 0048) |
| 9 | A shared harness for many teams (C4) | **REJECT** | One user. The config layers cover per-project behaviour |
| 10 | A swappable, encrypted session store (C5) | **REJECT** | The journal is local and holds pointers, not content. The public-repo rule keeps private evidence out |

### The three most useful ideas, and the first

1. Split production counts by session model and plugin version (rank 1).
2. The settings in force on the same row (rank 2).
3. Name the responsible layer (rank 3).

Do rank 1 first, after #85 ships. It is the only one that fixes something the data shows:
every journal count mixes two models, and the only per-model numbers cost real money. It
cannot inform the 2026-12-22 decisions, because the rows only start when it ships. It does
serve the retro that #37's definition of done asks for.

## What the article gets wrong or leaves out, for a harness like this one

- **It measures nothing.** It says "swap out a plugin, measure performance", but it shows no
  measure and no result. For shipgate the swap is the cheap part and the measure is the
  expensive part.
- **Bigger windows do not make context discipline obsolete under usage limits.** The
  2026-11-15 audit found that cost tracks context size (0.97) and that the median
  compaction came at about 850k tokens (read). A longer window lets a session grow, and
  each turn then costs more. The handoff brief stays useful whatever the window.
- **The source is not verified as stated.** The article says DeepSeek released the paper.
  The arXiv page lists three authors and no affiliation (read).
- **It leaves out the person.** Its harness has teams and a platform group. It does not
  name the gates where a person decides, the record of who decided, or the limit of one
  person's review attention. For a single user these are the core of the harness (ADR 0023,
  the executive contract).
- **It leaves out the risk of a plugin that writes plugins.** A component that writes code
  that runs inside the harness is a supply-chain risk. The article treats it as a feature.
- **It leaves out verification.** A completion claim is not evidence. shipgate's verify gate
  and the observed share of verify runs answer that; the article does not raise it.

## What was not checked

- The paper's full text and its authors' affiliation: the abstract page only.
- The Cordis and Pydis code: not read. No claim of this note rests on them.
- The hooks reference: the part past about 80,000 characters was not read in full, so the
  example SessionStart input and the model-switch hook inputs were not read verbatim. A
  design for rank 1 reads them first.
- Results per session model in production: they cannot be counted, which is the point of
  rank 1.
- How often a fix went to the wrong layer: no record exists.
- The journals of other projects: not read for this note.
