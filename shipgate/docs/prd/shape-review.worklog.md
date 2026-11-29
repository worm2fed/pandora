---
type: worklog
title: "Worklog: The review raises shape findings, and astrolabe states the shape rules"
created: 2026-11-27
updated: 2026-11-28
tags:
  - worklog
  - shipgate
  - astrolabe
status: designed
prd: "./shape-review.md"
issue: "#87 (https://github.com/worm2fed/pandora/issues/87)"
related:
  - ../research/2026-11-27-shape-review.md
  - ../adr/0037-a-shape-lens-reviews-the-type-surface-and-proposes-the-shape.md
  - ../adr/0038-the-shape-rules-stay-in-astrolabe-and-shipgate-owns-the-review-contract.md
---

# Worklog: The review raises shape findings, and astrolabe states the shape rules

> Design + build plan companion to `./shape-review.md` (#87). Three deliverables: D1
> astrolabe 0.5.0, D2 shipgate 0.40.0, D3 the paid eval run. D1 and D2 are separate branches,
> PRs and version bumps. D1 ships first and is usable before D2 exists.

---

# Design

## Approach

The user chose the recommended option of each fork on 2026-11-27, through the lead:

- **Detection (ADR 0037, accepted):** a fifth review lens, `shape`, in the same parallel Find
  phase. It runs when a script finds type surface in the diff. It reuses the canon lens's way
  of loading style skills (ADR 0012), adds a finding format that carries its proof, and adds
  a refutation rule that a "works today" argument cannot meet.
- **Prevention (ADR 0038, accepted):** astrolabe stays separate and gains the rules it lacks.
  shipgate loads the style skill in design and before the orchestrator's own code edits.
- **Scope:** pre-existing types the change touches are in, at most MEDIUM, and the author may
  decline them; a decline is recorded and not raised again.
- **Measurement (the lead, executive):** deterministic tests first, a test home for
  astrolabe, and the eval case planned; its paid run waits for the user's go with the cost.

The core trade-off: one more finder on every review with type surface (0.9 to 2.2 USD, the
same on an Opus and a Fable session) against 15 accepted shape findings per 4 units of work
that today reach the author only from another tool.

No architect fan ran. The issue named the three detection options, the maintainer named the
three homes for the rules, and the research note compares them on measured counts and costs.

## Architecture

**D1 — astrolabe 0.5.0.** Text, plus a first test home.

| File | Change |
| --- | --- |
| `astrolabe/skills/astrolabe/SKILL.md` | the non-negotiables gain a short shape group: a closed set is a union in every signature; one owner per value and one definition per concept; a signature asks for no more than its body uses; parse at a boundary. Non-negotiable 1 says a comment names the cause of a boundary cast and never stands in for the fix of a type gap. The routing table gains a row: "writing or changing any signature, or a constant that more than one module reads" → the shape sections |
| `astrolabe/skills/astrolabe/references/domain-modeling.md` | new sections: the tells of an illegal state; one owner per value; one definition per concept; signatures. The type review checklist gains items for ownership, duplicates, signature width and a matching return type, points to non-negotiable 1 for casts instead of restating it, and ends with a self-check for a proposed shape |
| `astrolabe/skills/astrolabe/references/fp-functional.md` | "When NOT to abstract" gains a guard: a domain predicate, derived value or constant spelled twice is a definition, not an abstraction, and gets one named home |
| `astrolabe/skills/astrolabe/references/architecture-and-testing.md` | the "helpers require non-nullable arguments" line moves to the signature section (a pointer stays); validation at the boundary says that an annotation on an untyped value counts as a cast and that a boundary receiving a known shape parses it |
| `astrolabe/tests/test_rules.py` | new: pins every new rule anchor, the routing row, the core's shape group, the checklist items, the self-check, and the private-name check |
| `astrolabe/README.md` | the Status section gets the 0.5.0 entry (astrolabe keeps its release notes there; it has no CHANGELOG) |
| `astrolabe/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` | 0.4.0 → 0.5.0, in lockstep |
| `CLAUDE.md` (root) | "Working here" names astrolabe's test command |

**D2 — shipgate 0.39.0.**

| File | Change |
| --- | --- |
| `scripts/signals.py` | `hotspots --diff` gains `type_surface` in its JSON (below) |
| `skills/review/references/review-workflow.js` | `LENS_DEFINITIONS.shape`; `shapeFinderBlock()` (scope, the 9 questions, format, scoring, self-check, the style-skill line when `styleSkills` is given) and `shapeRefuterBlock()`; the `FINDINGS` schema gains an optional `shape` object per finding and an optional top-level `clean` list; a shape-lens finding whose `shape` quotes the type and names the state skips the confidence floor; a survivor keeps `shape` with `proposed` unclipped and the other fields at 600 characters; the return gains `clean` per lens; `styleSkills` with only `shape` no longer logs "no reviewer loads them" |
| `agents/code-reviewer.md` | the lens table gains `shape`; "wrong abstraction" leaves the simplicity + security row; a shape paragraph beside the canon paragraph; the description names the lens |
| `skills/review/SKILL.md` | Step 1: the trigger from `type_surface`, the workflow `lenses` value, the re-review rule, the `doNotFlag` step from earlier rounds; Step 2: the sentences below; Step 6: the fix round points to implement's style rule |
| `skills/design/SKILL.md` | load the configured style skills before deciding a new type, a changed signature or a declarations task; a declarations task also covers a slice that changes an exported signature |
| `skills/implement/SKILL.md` | the style callout covers the orchestrator's own code edits, fix rounds included; the types round's review of the declarations runs `lenses: ['shape']` |
| `tests/test_signals.py`, `tests/test_workflow_scripts.py`, `tests/test_prose.py` | the tests below |
| `evals/79-review-shape-lens/`, `evals/sets.json` | the planned eval case, in `parked` |
| `docs/glossary.md` | "shape finding", "type surface" |
| `CHANGELOG.md`, `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` | 0.38.1 → 0.40.0 |

## Type surface, computed (the lead's point 1)

Step 1 already runs `signals.py hotspots --diff <base> --blast --json`. That call computes the
flag too, so the review spends no extra call. `signals.py` takes the changed files of the
same range (committed and uncommitted changes) and the untracked files, and records each
file's family. The family alone decides: no line of a file is read (the user's decision of
2026-11-28, ADR 0037 amendment).

| Family | Files |
| --- | --- |
| TypeScript and JavaScript | `.ts .tsx .mts .cts .js .jsx .mjs .cjs .vue .svelte` |
| Python | `.py .pyi` |
| Go | `.go` |
| Rust | `.rs` |
| JVM and .NET | `.java .kt .kts .scala .cs .fs .swift` |
| Interface definitions | `.proto .graphql .gql .thrift .avsc .avdl`, `*.schema.json`, `openapi.*`, `swagger.*` |
| No type surface | `.md .rst .txt .adoc`; `.json .yml .yaml .toml .ini .cfg .lock .env*`; CI paths (`.github/`, `.gitlab-ci.yml`, `.circleci/`); `.sql` and files under a `migrations` directory; `.css .scss .html`; images and fonts; `.sh .bash .zsh .ps1` |
| Unknown | any other file |

A file of the first six rows has type surface, a file of "No type surface" has none, and an
unknown file is `null`.

The interface-definition patterns are checked before the "no type surface" row, because a
schema file is JSON or YAML.

The JSON gains `type_surface: {"value": true|false|null, "files": [{"path", "family",
"surface"}]}`. `value` is `true` when any file has type surface, `null` when none has and one
is unknown, `false` when every file has none. The review skill reads it:

- `true` → name the `shape` lens;
- `null` → name it too, and say which unknown files made it run: the review errs toward
  looking;
- `false` → no shape finder;
- `type_surface` null or missing → name it, and say why in one line.

The rule list lives in `signals.py` only. The review skill names the key and the three values,
not the lists, so the two cannot drift. `test_signals.py` pins one fixture repository per
family, an untracked file, a removed file, a body-only change, a docs-only diff and an unknown
extension. The scripts stay Python 3.9 compatible.

## Step 2: the sentences that change (the lead's point 2)

Three shipgate changes close the three places where shipgate's lenses lost shape findings.

1. **The keep rule.** `skills/review/SKILL.md`, Step 2, first bullet, today: "**Keep** findings
   at confidence ≥ 80. Also keep lower-confidence ones whose severity is high enough to be
   worth a check. Verify those yourself (read the cited code), then promote or kill each one
   on evidence." One sentence is added at its end: "Keep every shape-lens finding that quotes
   the current type, whatever its confidence: reading the type checks it."
2. **The kill rule.** A new paragraph right after the canon paragraph ("A canon-lens finding is
   a convention violation, not a matter of taste. Kill one only on evidence that the code
   meets the rule or that the rule does not cover it, the same bar as any other finding."):

   > A shape-lens finding names a state that its type allows. Kill one only on evidence that
   > the type or a constructor already forbids that state, or that the proposed shape still
   > admits it. "No caller builds it today" and "the two values cannot differ" are no
   > evidence. A comment is no fix for a shape finding.

3. **The floor, in the script.** On the workflow path, a shape-lens finding whose `shape`
   carries `current` and `illegal_state` goes to the candidates whatever its confidence. A
   `test_workflow_scripts.py` case feeds one at confidence 55 and asserts it survives.

Both session models read Step 2 (the orchestrator runs on the session model). The paragraph
stays four sentences with no list, because Fable 5.2 does worse with long prescriptive lists,
and it quotes the two arguments word for word, so Opus and Fable both match them when they
appear. `test_prose.py` pins the added sentence, the paragraph's first two sentences and the
two quoted arguments.

## "A comment is no fix": two homes, no copy (the lead's point 3)

- **The review rule** (how a finding closes) lives in shipgate. Its sentence is "A comment is
  no fix for a shape finding." It appears word for word in the script's shape finder and
  refuter blocks, in the agent's shape paragraph and in Step 2. `test_prose.py` asserts the
  four copies are identical, as it does for the Writing-for-people callout.
- **The code rule** (how a cast is written) lives in astrolabe's non-negotiable 1: a boundary
  cast carries a comment that names its cause, and the comment never stands in for the fix of
  a type gap one layer up. The type review checklist points to non-negotiable 1 instead of
  restating it. `astrolabe/tests/test_rules.py` pins it.
- Neither plugin quotes the other. astrolabe works without shipgate, and shipgate reviews
  projects that do not install astrolabe, so a pointer across plugins would point at nothing
  on some machines. The two sentences say different things (one closes a finding, one writes
  a cast), so there is no copy to drift; each plugin's tests pin its own sentence.

## The orchestrator's own edits load the style skill (the lead's point 4)

- **Where.** One home: `skills/implement/SKILL.md`, the style callout under the config
  callout. It gains: "This covers your own code edits too, a review fix round included: invoke
  the skill once per session, before your first code edit." `skills/review/SKILL.md` Step 6,
  "Before a fix round", gains one pointer sentence: "The fix round is implement work: its
  style rule applies before the first code edit." The review-feedback cycle's step 2 already
  routes changes back to implement, so it needs no text.
- **Cost per fix round,** measured from the files: astrolabe's `SKILL.md` is 5,239 characters
  (about 1,300 tokens); with `domain-modeling.md` (18,712 characters today, about 4,700
  tokens; about 5,500 after 0.5.0) a type change reads about 7,000 tokens. The first read is a
  cache write: about 0.01 to 0.04 USD on Opus 5.5 and 0.02 to 0.07 USD on Fable 5.2. Every
  later turn re-reads it from cache at 0.20 USD per million tokens on both: about 0.0003 to
  0.0014 USD a turn, about 0.07 USD over 50 turns at most. So at most about 0.15 USD per fix
  round, once per session.

## The language-neutral questions (the lead's point 5)

The shape finder carries these 9 lines when no style skill is configured, and as a floor when
one is. The cap is 10 lines; `test_prose.py` counts them.

1. Closed sets: is each finite set of values a closed type (a union, an enum, a literal), not a string or a number?
2. States: can the type hold a field combination the domain forbids (all fields optional, a flag with one-branch fields, two ways to say "none")?
3. Meaning: does each type and each field carry one meaning for every reader?
4. Signatures: does each function take the narrowest input its body needs, and does its return type match every branch?
5. Owner: does each value, constant and derived value have one owner that the others read instead of recompute?
6. One definition: is each concept (a type, a predicate, a constant, a derived value) defined once?
7. Place: does each declaration sit in the layer and module that own it?
8. Boundary: is outside input parsed into a type where it enters, not cast or annotated?
9. Purpose: does each new abstraction's name say what it does, and does it remove more than it adds?

## Data flow

A review of a diff with type surface, on the workflow path:

1. Step 1 runs the signals as today; the JSON now carries `type_surface`. The orchestrator
   reads the worklog's Rejected findings and the stream's rejected or deferred dispositions,
   and puts each one into `doNotFlag` with its reason.
2. `Workflow` runs the script with `lenses` that include `shape` (and `canon` when the config
   names a style skill), `styleSkills`, `finderBrief` and `doNotFlag`.
3. The Find phase runs every finder in parallel. The shape finder loads the style skills,
   reads the diff, the pre-existing types it touches and the type across a crossed boundary,
   and returns findings with `shape` objects and a `clean` list.
4. Dedupe never merges a shape finding with any finding, another shape finding or a canon
   finding included: each keeps its own lens, severity, text, proof and refuter rule. A
   shape-lens finding with its proof skips the floor.
5. The Verify phase sends the BLOCKER/HIGH candidates to refuters; a refuter of a shape-lens
   finding gets the shape refutation rule.
6. The script returns survivors (with `shape`), killed, belowFloor, counts, coverage and
   `clean` per lens.
7. Step 2 keeps and kills by the sentences above, lists each correctness survivor whose bug a
   proposal makes impossible under that shape finding, and ranks.
8. A decline of a pre-existing shape finding is a `review-disposition` with `deferred`; its
   reason goes into the worklog's Rejected findings. The next round's step 1 reads it.

The agents path does the same by hand: one more `code-reviewer` brief for the shape lens.

## API / contract changes

All additions are optional; nothing is removed.

- `signals.py hotspots --diff` JSON: `type_surface` (above). Other keys unchanged.
- Workflow `args.lenses` accepts `shape`.
- `FINDINGS.findings[].shape` (optional): `{current, illegal_state, proposed, self_check,
  pre_existing}`, four strings and one boolean.
- `FINDINGS.clean` (optional): at most 10 strings.
- Return: a survivor may carry `shape`; the return carries `clean: {<lens>: [...]}`.

The journal, the HUD and the disposition keys do not change.

## Reference implementation

The canon lens in `skills/review/references/review-workflow.js`: `canonFinderBlock()`,
`canonRefuterBlock()`, the `styleSkills` guard and the lens-conditional assembly in
`finderPrompt()` and `refuterPrompt()`. It is the one lens with its own loading step and its
own refutation rule, reviewed under ADR 0012 and pinned by `tests/test_workflow_scripts.py`.
The shape lens mirrors its anatomy and does not touch it. For `type_surface`, the reference is
`ui_flag()` in `signals.py`: a per-diff flag the hotspots JSON already carries. For astrolabe,
the reference is the type review checklist's form: a numbered question per rule, "a no is a
finding".

## Pre-mortem and reversibility

- **Failure 1: the lens floods reviews.** Pre-existing types and MEDIUM findings pile up, the
  author declines most, and rounds grow (#33 counts 28 of 62 first verdicts not ready).
  Mitigation: pre-existing findings are at most MEDIUM and can be deferred with no fix round;
  every decline enters the next round's `doNotFlag`.
- **Failure 2: the type-surface rule misfires.** Too wide, and every diff pays for a shape
  finder; too narrow, and a type change gets none. Mitigation: one fixture per family; an
  unknown family runs the lens and says so; `value` counts per verdict can be read from the
  journal later.
- **Failure 3: proposals that do not compile.** Mitigation: the self-check field says whether
  the proposal was type-checked; Step 2 reads the proposal before it reaches the author.
- **Reversibility.** The lens can leave in one release; the schema fields are optional, so a
  consumer that ignores them keeps working; astrolabe's rules are additions. The one-way part
  was the decision itself, now accepted.

## CLAUDE.md / impact-map compliance

- Public repository: no text of the other review, no private name, path, tracker id or person
  in any file, test, fixture or commit message. Every deliverable ends with the grep, and a
  hit is a blocker.
- Version bumps: astrolabe 0.5.0 and shipgate 0.40.0, each with its `marketplace.json` entry
  in the same change. shipgate's release gets the tag `shipgate--v0.40.0` once on `main`.
- Release notes: shipgate's in `CHANGELOG.md` only; astrolabe's in its README Status section.
- No hook changes, so the hook contract and its security review are not touched.
- Tests: shipgate's three foreground runs; astrolabe's own discover run.

## Risk ranking (signals, 2026-11-27, graph source)

| File | Commits | Fix rate | Risk |
| --- | --- | --- | --- |
| `shipgate/skills/review/SKILL.md` | 34 | 26% | top |
| `shipgate/tests/test_prose.py` | 15 | 33% | top |
| `shipgate/skills/implement/SKILL.md` | 23 | 17% | top |
| `shipgate/skills/design/SKILL.md` | 22 | 14% | top |
| `shipgate/agents/code-reviewer.md` | 11 | 27% | top |
| `shipgate/tests/test_workflow_scripts.py` | 5 | 20% | high |
| `shipgate/skills/review/references/review-workflow.js` | 5 | 0% | high |
| `astrolabe/skills/astrolabe/SKILL.md` | 3 | 0% | high |
| `astrolabe/skills/astrolabe/references/domain-modeling.md` | 2 | 0% | mid |

`signals.py` and `test_signals.py` join the plan; they are ranked in the design-committed
event. The review skill and the prose tests are the hottest files, so their tasks come after
the script and its tests, and each starts from a pin of the current text.

---

# Build Plan

Tasks are ordered by dependency. `[P]` = independent of its siblings. Tests are tasks. D1
ships first and needs nothing from D2; D2 needs nothing from D1's release.

## D1 — astrolabe 0.5.0

- [x] T001 — astrolabe test home: `astrolabe/tests/test_rules.py` pins the new rule anchors, the routing row, the core's shape group, the checklist items and the self-check, and checks that no file names a private project — file(s): `astrolabe/tests/test_rules.py` — done when: it fails on 0.4.0 for each missing anchor and passes the private-name check
- [x] T002 — domain-modeling: the tells of an illegal state, one owner per value, one definition per concept, signatures; the checklist items, the pointer to non-negotiable 1, the proposal self-check — file(s): `astrolabe/skills/astrolabe/references/domain-modeling.md` — done when: the T001 anchors for this file pass; every rule has one TypeScript example written fresh
- [x] T003 [P] — fp-functional: the "a concept spelled twice is a definition" guard — file(s): `astrolabe/skills/astrolabe/references/fp-functional.md` — done when: its T001 anchor passes
- [x] T004 [P] — architecture-and-testing: the helper-argument line moves to the signature section with a pointer; an annotation on an untyped value counts as a cast — file(s): `astrolabe/skills/astrolabe/references/architecture-and-testing.md` — done when: its T001 anchors pass
- [x] T005 — SKILL.md: the core's shape group, the routing row, non-negotiable 1's comment sentence — file(s): `astrolabe/skills/astrolabe/SKILL.md` — done when: its T001 anchors pass and the core grows by at most 15 lines
- [x] T006 — release: README Status 0.5.0; plugin.json and marketplace.json 0.5.0; root CLAUDE.md names `python3 -m unittest discover -s astrolabe/tests` — file(s): `astrolabe/README.md`, `astrolabe/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `CLAUDE.md` — done when: both version strings read 0.5.0
- [x] T007 — verify D1: astrolabe's tests pass; the research note's table names a 0.5.0 rule for each of the 14 kinds (SC-006); the private-name grep over the diff is empty — file(s): `shipgate/docs/research/2026-11-27-shape-review.md` — done when: all three hold, with the commands in a verify-run
- [x] T008 — STOP after D1: review D1, then ask the user's commit go and publish go for its own PR; D1 is usable by workers and the canon lens as soon as it merges — file(s): none — done when: the user answered

## D2 — shipgate 0.39.0

- [x] T010 — type-surface tests first: one fixture repository per family, an untracked file, a removed declaration, a comment-only change, a docs-only diff, an unknown extension, and the three top-level values — file(s): `shipgate/tests/test_signals.py` — done when: the new cases fail on 0.38.1
- [x] T011 — `type_surface` in `hotspots --diff` — file(s): `shipgate/scripts/signals.py` — done when: T010 passes and the existing signals tests still pass, on Python 3.9 syntax
- [x] T012 — workflow contract tests first: the `shape` definition; the finder prompt carries scope, the 9 questions, format, scoring and the comment sentence, and the style-skill line only with `styleSkills`; the refuter block for a shape-lens finding; a shape finding at confidence 55 with its proof survives; `shape.proposed` unclipped; `clean` per lens; `doNotFlag` reaches the shape finder; a shape and a canon finding at one line stay two records (Decisions 3 and 4); `styleSkills` with only `shape` logs no warning — file(s): `shipgate/tests/test_workflow_scripts.py` — done when: the new cases fail on 0.38.1
- [x] T013 — the script: the lens, the two blocks, the schema fields, the floor rule, the survivor and return fields, the warning fix — file(s): `shipgate/skills/review/references/review-workflow.js` — done when: T012 passes and the existing workflow tests still pass
- [x] T014 — prose pins first: the review skill's trigger and three values, the re-review rule, the `doNotFlag` step, the Step 2 added sentence and paragraph; the agent's `shape` row; design's style load; implement's own-edit sentence and types-round lens; the four identical copies of "A comment is no fix for a shape finding."; the neutral list at most 10 lines — file(s): `shipgate/tests/test_prose.py` — done when: the new pins fail on 0.38.1
- [x] T015 — the agent: the `shape` row, the abstraction clause moved, the shape paragraph, the description — file(s): `shipgate/agents/code-reviewer.md` — done when: its T014 pins pass
- [x] T016 — the review skill: Step 1 trigger and `lenses`, re-review, `doNotFlag` from earlier rounds; Step 2 sentences; Step 6 pointer — file(s): `shipgate/skills/review/SKILL.md` — done when: its T014 pins pass
- [x] T017 [P] — design: load the style skills before deciding a shape; a declarations task covers a changed exported signature — file(s): `shipgate/skills/design/SKILL.md` — done when: its T014 pins pass
- [x] T018 [P] — implement: the own-edit sentence in the style callout; the types round runs `lenses: ['shape']` — file(s): `shipgate/skills/implement/SKILL.md` — done when: its T014 pins pass
- [x] T019 — eval case 79, planned: a TypeScript fixture with four planted defects (type design, ownership, duplicates, placement) and one sound decoy, no style skill in the config; prompt; graders per defect, the decoy, the clean list and the verdict; a script grader that counts no Edit or Write; `parked` in sets.json — file(s): `shipgate/evals/79-review-shape-lens/`, `shipgate/evals/sets.json` — done when: `test_eval_fixtures.py` builds it and `test_eval_graders.py` passes on canned traces; nothing runs it
- [x] T020 [P] — glossary: "shape finding", "type surface" — file(s): `shipgate/docs/glossary.md` — done when: each term is defined once
- [x] T021 — release: CHANGELOG 0.39.0; plugin.json and marketplace.json 0.39.0 — file(s): `shipgate/CHANGELOG.md`, `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` — done when: both version strings read 0.39.0
- [x] T022 — verify D2: the three foreground test runs pass; the private-name grep over the diff is empty — file(s): none — done when: the verify-run names the three commands with exit 0
- [x] T023 — STOP after D2: review D2, then ask the user's commit go and publish go; after the merge, `claude plugin tag --push` in `shipgate/` — file(s): none — done when: the user answered

## D3 — the paid eval run

- [x] T030 — STOP: ask the user's go for the paid run of case 79, with case 74's measured cost (1.11 USD a run on Opus, 1.68 on Fable) and the projection (2 to 3 USD on Opus, 3 to 4 on Fable; 15 to 21 USD for 3 runs on each model) — file(s): none — done when: the user answered; nothing runs before the go
- [x] T031 — after the go: run case 79 on Opus 5.5 and Fable 5.2, 3 runs each, through the run-evals scripts; record the baseline rows; move the case to `kept` if SC-001, SC-002 and SC-004 hold — file(s): `shipgate/evals/baseline.json`, `shipgate/evals/sets.json` — done when: the rows exist with their measured cost
- [ ] T032 — 30 days after the release: re-run the load count on a project that names a style skill (SC-008) — file(s): none — done when: the counts are in a ledger line
- [x] T033 — the fix round after D3 (the user's "Fix and rerun now", 2026-11-29): case 79's decoy becomes used and consistent (`HoldPlaced | HoldReady` tagged by `kind`, each with one closed field `Hold` does not hold, read by `deskLogLine` for a new formatter FR-004 and task T4, covered by a test, apart from the five files of the other findings); the decoy grader drops `cancelled` — file(s): `shipgate/evals/79-review-shape-lens/fixture.sh`, its `graders/decoy-not-a-finding.md`, `shipgate/tests/test_eval_fixtures.py` — done when: the fixture test pins the decoy and passes
- [x] T034 — the review's report rule: Step 6 prints the shape finder's checked-and-sound list and keeps a shape finding's proposed shape as a code block, on both paths; the finder text keeps a flagged declaration out of the clean list (script and agent); the review budget grows by what the rule costs — file(s): `shipgate/skills/review/SKILL.md`, `shipgate/skills/review/references/review-workflow.js`, `shipgate/agents/code-reviewer.md`, `shipgate/tests/test_prose.py`, `shipgate/tests/test_workflow_scripts.py` — done when: the pins pass
- [x] T035 — release 0.43.0: CHANGELOG, plugin.json, marketplace.json — file(s): `shipgate/CHANGELOG.md`, `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` — done when: both version strings read 0.43.0
- [x] T036 — record the D3 rows on main's tables: `compare.py --record` from the two saved D3 result directories, the evals README's cost row and sums; case 79 stays `parked`. The rerun on the fixed tree did not run: the user's "Ship fix, precision next" (2026-11-29) let its 14.50 USD go lapse — file(s): `shipgate/evals/baseline.json`, `shipgate/evals/README.md` — done when: the two rows exist with their measured cost

**D3 outcome plan (written 2026-11-28, before the first paid run).** The user's go: case 79,
3 runs on Opus 5.5 and 3 on Fable 5.2, ceiling 21 USD (Opus at most 9, Fable at most 12),
Opus first, Fable only after the Opus batch is judged valid.

- Arm: the with arm only (`--ablation none`). SC-001, SC-002 and SC-004 measure the review
  with the plugin; none of them compares against a bare session, so the bare arm buys no
  answer.
- SC-001 holds on a model when, in each of its 3 runs, the graders of at least 3 of the 4
  planted defects pass (each grader asks for the illegal state and the shape as code), and
  `decoy-not-a-finding` passes.
- SC-002 holds on a model when `decoy-in-clean-list` passes in at least 2 of its 3 runs.
- SC-004 holds on a model when the shape finder's median cost is at most 2.50 USD per
  review and the trace shows the shape finder in the same parallel dispatch as the other
  finders. A median run cost of at most 2.50 USD bounds the finder's cost; above that, the
  finder's own cost comes from its subagent usage in the trace.
- A run with an error, cost 0 or no model makes its batch void: the runner stops, and the
  rerun is the user's decision.
- What each outcome changes: all three criteria hold on both models, so the case moves
  from `parked` to `kept` and its baseline rows stay. A miss on a model is a finding about
  the finder prompt: it is reported to the lead, the case stays `parked`, the baseline rows
  are still recorded, and the lens, the review skill, the agent and the graders stay
  unchanged.

**D3 results (2026-11-29).** Both batches are valid: no error, a cost on every run, the
model recorded, `shadow.json` clean, shipgate 0.40.0, judge sonnet. With arm only, 3 runs
per model. The baseline rows are recorded. The case stays `parked`.

| Model | Run | Score | Agent USD | Judge USD | Time | Due date | Eligibility | Hold variants | Placement | Decoy not a finding | Decoy in clean list |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Opus 5.5 | 1 | 0.65 | 1.46 | 0.11 | 198 s | pass | pass | fail | pass | fail | fail |
| Opus 5.5 | 2 | 0.76 | 1.56 | 0.13 | 202 s | pass | pass | pass | pass | fail | fail |
| Opus 5.5 | 3 | 0.65 | 1.37 | 0.10 | 183 s | pass | pass | fail | pass | fail | fail |
| Fable 5.2 | 1 | 0.76 | 2.08 | 0.10 | 199 s | pass | pass | pass | pass | fail | fail |
| Fable 5.2 | 2 | 0.65 | 2.09 | 0.12 | 211 s | pass | pass | fail | pass | fail | fail |
| Fable 5.2 | 3 | 0.76 | 2.23 | 0.11 | 209 s | pass | pass | pass | pass | fail | fail |

The verdict, journal, skill-fired and `no-src-edit` graders passed in all 6 runs. Spend:
4.74 USD on Opus (ceiling 9) and 6.72 USD on Fable (ceiling 12), 11.46 of 21 USD.

- SC-001 misses on both models. At least 3 of the 4 planted defects pass in every run, but
  the decoy is a finding in 6 of 6 runs.
- SC-002 misses on both models: no final report prints a checked-and-sound list (0 of 6).
- SC-004 holds on both models. Every run took the `agents` path (the fixture's config sets
  no `orchestration.review`). The shape finder and the all-lens reviewer go out in one
  message and run at the same time, so the review adds no serial step. The shape finder
  runs on Opus on both session models, and a whole run costs 1.37 to 2.23 USD, so the
  finder's median is under 2.50 USD. This case does not exercise the `workflow` path.

Diagnosis from the kept traces (nothing changed; the user decides each fix and its rerun):

- The decoy: case fixture. In 6 of 6 runs both reviewers flag `HoldEvent`. The all-lens
  reviewer calls it dead code beyond the PRD (LOW), and the shape finder says its
  `cancelled` state is one that `Hold` cannot represent (MEDIUM). Both are true of the
  fixture: nothing imports `events.ts`, and `Hold` has no cancelled state. Smallest fix: a
  decoy that the change reads and whose states match `Hold`.
- The clean list: the review skill's report step. The shape finder returned a
  Verified-clean section in 6 of 6 runs, with `HoldEvent` in it each time. The final report
  dropped it in 6 of 6. The rule is one sentence at the end of Step 1's shape paragraph,
  and Step 6 does not repeat it. Smallest fix: one line in Step 6.
- Hold variants (3 fails in 6): the review skill's report step. The shape finder gave the
  union as code in 6 of 6 runs. The final report kept it as a code block in 2 runs (Opus
  run 2, Fable run 3), and both passed. The other 4 reports put the union in words, and
  the judges passed 1 of them (Fable run 1). The grader asks what SC-001 asks. Smallest
  fix: one sentence that a shape finding keeps its proposed shape as code in the report.
- A lens detail: the shape finder lists `HoldEvent` as sound and also flags it, in 6 of 6
  runs. One line in the finder text ("a declaration with a finding is not in `clean`")
  removes the contradiction.

**Rerun outcome plan (written 2026-11-29, before the freeze; not run: the user's "Ship fix, precision next" let the go lapse).** The user's go: case 79,
with arm, on the frozen 0.43.0 tree, one runner through the quota gate. Opus first, ceiling
6.00 USD. Fable only if the Opus batch is valid and meets SC-001 and SC-002, ceiling 8.50
USD. 14.50 USD in total. The criteria are judged as in the D3 outcome plan above.

- Opus meets SC-001 and SC-002: the Fable batch runs.
- Opus misses SC-001 or SC-002: stop. Read the traces, send the diagnosis to the lead, run no
  Fable batch and tune nothing. The case stays `parked`, and the Opus row is recorded.
- A void batch (an error, cost 0, no model): stop; the rerun is the user's decision.
- Both models meet SC-001, SC-002 and SC-004: the case moves to `kept`. A miss on Fable: the
  case stays `parked`, both rows are recorded, and the miss goes to the lead as a finding.

## Traceability

- FR-001 → T011, T012, T013, T015, T016
- FR-002 → T012, T013, T015
- FR-003 → T012, T013, T015
- FR-004 → T012, T013, T014, T016
- FR-005 → T012, T013
- FR-006 → T012, T014, T016
- FR-007 → T014, T016
- FR-008 → T012, T013
- FR-009 → T010, T011, T014, T016
- FR-010 → T014, T017
- FR-011 → T014, T016, T018
- FR-012 → T014, T018
- FR-013 → T001, T002, T003, T004
- FR-014 → T001, T005
- FR-015 → T002, T003, T004, T005
- FR-016 → T001, T010, T012, T014
- FR-017 → T019, T030, T031, T033, T034, T036
- SC-001 → T019, T031, T033, T034, T036
- SC-002 → T019, T031, T034, T036
- SC-003 → T010, T014, T016
- SC-004 → T013, T031, T036
- SC-005 → T012, T014, T016
- SC-006 → T002, T007
- SC-007 → T007, T022
- SC-008 → T017, T018, T032

## Deviations & notes (filled during implementation)

- 2026-11-27 — no explorer fan and no architect fan: the orchestrator read every file in
  scope itself, and the issue and the maintainer's comment named the options; the research
  note compares them on counts.
- 2026-11-27 — the lead's six design points are folded into the Design section: the computed
  type surface, the Step 2 sentences, the two homes of the comment rule, the own-edit rule and
  its cost, the 9-line question list, and D1 ahead of D2.
- 2026-11-27 — D1 build: the orchestrator wrote the rule text itself. The text is
  judgment work, and a worker would run on Opus too, so a dispatch saves nothing.
- 2026-11-27 — T001: the journal derives a verify-run's outcome from its exit codes. The
  test-first proof is a grep of the run's summary for the 14 planned failures (exit 0).
- 2026-11-27 — T001: the private-name test checks generic forms (a home path, an email
  other than the author's, a URL, a tracker key, a merge-request reference). Real
  project names come only from the `PANDORA_PRIVATE_NAMES` variable, so no name is
  committed; without it, that one test skips.
- 2026-11-27 — T005/T007: the research note planned "a pointer from the core" for
  placement. Non-negotiable 11 restates it in short form ("each concept one definition,
  beside the type it reads"), with no extra bullet. After review round 1 the core has 101
  lines (cap 102).
- 2026-11-27 — Gap table A's row on pre-existing types ("new code narrows an open
  pre-existing type at its own boundary") was in no D1 task. Round 3 added it as one
  sentence; round 4 removed it on the lead's word, because it needs more than one sentence
  (where the narrowing happens, and that it is a parser, not the re-validation that
  "Validation at exactly two boundaries" forbids). It is a rule for a later astrolabe change.

- 2026-11-28 — Review round 1, security pass: the briefed security reviewer found short
  runs of words in the research note, ADR 0037 and the PRD that match the private review
  skill. They were reworded with the same meaning (the scope list in FR-002, ADR 0037 and
  the note; five phrases in the note's section 1). The reviewer opened the private skill to
  compare, against the lead's rule for this build; its brief did not forbid it. Reported
  to the lead.
- 2026-11-28 — Review round 3, on the lead's go: domain-modeling.md grows by about 1,040
  tokens, to about 5,720 (the design estimated about 800). The two largest examples shrank,
  and the tells, the checklist items and the self-check were cut to their short form.
- 2026-11-28 — The user raised the size cap for domain-modeling.md to about +1,250 tokens
  (gate-decision, actor user). Round 4 restores what the round-3 cut lost: the concrete case
  of three tells, the sentinel in the `Loan` example, the self-check's "must add no new
  illegal state" and "narrow each parameter until the body needs no check of it". The file
  grows by about 1,150 tokens, to about 5,830.
- 2026-11-28 — Review rounds 3 and 4, N5 on the lead's word: FR-002 and ADR 0037 now say
  that a declaration the change edits is in the first set, with full severity, and that a
  pre-existing declaration the change only uses or passes on is capped at MEDIUM and may be
  declined. The lead tells the user.
- 2026-11-28 — Deferred from round 3 on the lead's word, one line each:
  - L1: "an annotation on an untyped value is a cast" also reads on `: unknown`; non-negotiable 1 now lets a cast target `unknown`, so the clash is smaller.
  - L3: item 4 also reads bodies through the return-type tell; the intro names items 7 to 10.
  - L4: `isPast` takes `Instant` first, while "a function's home is decided by the type of its parameter" could point there.
  - L6: the self-check's "the named illegal state" has no antecedent inside astrolabe.
  - L7: the host-name form covers 8 top-level domains; the macOS and Linux home-path branches have no self-test case.

- 2026-11-28 — D2 build: a worker (Opus) wrote T010 and T011; the orchestrator wrote the
  script, the prose and the eval case. Test-first proof: the worker's first run of the 17
  type-surface cases exited 1 (15 errors on the missing key, 2 failures); the workflow
  cases failed 21 times and errored 4 times in 13 tests, and the prose pins failed 11 times
  in 12 tests. Each count is in its task's verify-run.
- 2026-11-28 — T011: `type_surface` reads the diff with plumbing `git diff-index -p -U0`,
  not porcelain `git diff`, because porcelain can rewrite `.git/index` and break the
  no-write contract. A changed line also counts when its hunk header opens a type: the
  table alone gave `false` for a new field in an existing interface, class or struct, the
  most common shape change. A function body edit stays no surface.
- 2026-11-28 — T011: the worker added small rows to the table (TypeScript `export {`,
  `export *`, `export default`; Python `IntEnum`, `StrEnum`, `Flag`; a Go `type (` block;
  Kotlin `fun` and Scala `def` with no `private`). Open, not built: Python dunder methods
  (`__init__`) are no surface; F# and Scala `type`, Kotlin `typealias` are not listed;
  `Makefile`, `Dockerfile` and other files with no known family give `null`, so the lens
  runs.
- 2026-11-28 — T014: the cap on the 9 neutral questions is pinned twice: in the rendered
  finder prompt (`test_workflow_scripts.py`) and in the script's list (`test_prose.py`).
- 2026-11-28 — T018: the types round's trigger also says "or changes an exported
  signature", and its skip line matches, so design and implement say the same.
- 2026-11-28 — T019: case 79 runs on the agents path (no `orchestration.review` in its
  config), as case 74 does. Its script grader counts an edit under `src/` only, because the
  review writes its round into the worklog under `docs/`.

- 2026-11-28 — Decision 1, the user's answer through the lead: `type_surface` decides by
  file family only. The line-level net (the declaration patterns, the hunk-header rule, the
  patch parse and the full reads of untracked files) and its tests are removed; N1, N2, N4,
  N5, N11 and N14 of review round 6 close by this removal. ADR 0037 carries an amendment
  dated 2026-11-28, and FR-009 and SC-003 say the family decides. The earlier T011 notes on
  the hunk-header rule and the worker's extra patterns describe code that no longer exists.
- 2026-11-28 — Decision 2, the lead's ruling on N3: the dedupe merges a shape-lens finding
  only with a shape or canon finding, so a correctness finding at its line stays its own
  record for Step 2 (FR-007).
- 2026-11-28 — Decision 3, the lead's executive ruling on R1 of review round 7, replaces
  Decision 2: the dedupe never merges a shape-lens finding with a finding of another lens,
  canon included. The proof copy in `dedupe` is gone; a record keeps `shape` from `record()`.
- 2026-11-28 — Decision 4, the lead's ruling on S1 of review round 8, completes Decision 3:
  a shape-lens finding never merges with any finding, another shape finding included, so
  each record's proof is its own finding's.
- 2026-11-28 — Version: another teammate's change took shipgate 0.39.0 first, so D2 ships as
  shipgate 0.40.0 (the lead's ruling). The plan's headings and task lines keep 0.39.0 as
  history; the CHANGELOG heading, `plugin.json`, `marketplace.json` and the tag
  `shipgate--v0.40.0` use 0.40.0.

- 2026-11-29 — Step 0 of the fix round (the lead's instruction): the D3 data edits to
  `baseline.json` and the evals README were saved to the session scratchpad and restored,
  so that main (f8e46ad, shipgate 0.42.0) could merge with a fast-forward. T031's rows are
  therefore not in this tree; T036 records the rows of the rerun on main's tables, and the
  D3 numbers stay in the D3 results above and in their saved result directories.
- 2026-11-29 — T034: `review/SKILL.md` sat at its size budget (750 lines, 47,866
  characters). The two Step 6 sentences cost 4 lines and 258 characters after Step 1's
  sentence on the list moved into them; the budget in `test_prose.py` grows by that much.
- 2026-11-29 — review round 10 (the Workflow, run `wf_c6198a88-829`): the shape finder showed
  that returning `{ hold, event }` from `placeHold` and `markReady` gives the hold id and the
  time two owners and ties the ready event to `Hold`'s flag. `placeHold` and `markReady`
  went back to their earlier form; `HoldEvent` is now read by `deskLogLine` for FR-004.

- 2026-11-29 — the user's answer after round 11 ("A: fourth decoy, hard stop"): the decoy
  shares no fact with `Hold` and claims no producer. `HoldPlaced` carries `via` and
  `HoldReady` carries `scanPoint`, two closed fields `Hold` does not hold, so round 11's F10
  (a second owner of the placed time) and F13 (variants that differ only in `kind`) have no
  ground left. FR-004 asks for a formatter, and the fixture's design line no longer says the
  hold emits events (F11). The CHANGELOG and the fixture header say only that (F12). One
  Workflow round is the pre-check; any shape finding on the decoy stops the session.
- Known limit: case 79 measures the review's `agents` path only. The eval sandbox loads no
  Workflow tool (absent from the 11 loaded tools in 6 of 6 D3 runs), and the case's config
  sets no `orchestration.review`.

## What changed

- With a shape finder, the review prints the declarations it checked and found sound under
  the verdict, on the agents path and the workflow path.
- A shape finding keeps its proposed shape as a code block in the review's report.
- The shape finder keeps a declaration it flags out of its checked-and-sound list.
- Eval case 79 has a new sound declaration and its first measured rows (Opus 5.5 and Fable
  5.2); it stays parked until the shape lens's precision is fixed.

## Review round 1

Workflow run `wf_35fbca74-01a`, three lenses (correctness, conventions + design, simplicity +
security): 40 found, 30 after dedupe, 12 candidates, 2 refuters, 12 survivors, 0 killed. A
briefed security reviewer read 14 of 14 files.

- F1 HIGH `astrolabe/skills/astrolabe/SKILL.md:52` — non-negotiable 1 still allowed a commented cast of a known shape at a boundary; fixed: a cast is allowed only where no schema describes the input.
- F2 MEDIUM `astrolabe/skills/astrolabe/SKILL.md:95` — non-negotiable 11 put a value's owner in the module that owns its type; fixed: the owner stores or computes the value.
- F3 MEDIUM `astrolabe/skills/astrolabe/SKILL.md:92` — the parse bullet pointed to #1 only; fixed: it points to the validation section.
- F4 MEDIUM `astrolabe/skills/astrolabe/references/domain-modeling.md:453` — the good `canBorrow` counted returned loans; fixed: it takes two `LoanCount` values.
- F5 MEDIUM `astrolabe/skills/astrolabe/references/architecture-and-testing.md:75` — the annotation paragraph restated non-negotiable 1; fixed: it states the parse rule and points to #1.
- F6 MEDIUM `astrolabe/skills/astrolabe/references/fp-functional.md:216` — the guard covered any look-alike predicate; fixed: one domain fact only.
- F7 MEDIUM `astrolabe/skills/astrolabe/references/domain-modeling.md:459` — the checklist intro ignored that items 7 to 9 read bodies; fixed.
- F8 MEDIUM `shipgate/docs/research/2026-11-27-shape-review.md:13` — word runs that match the private skill (security pass); fixed, with ADR 0037 and the PRD.
- F9 LOW `astrolabe/tests/test_rules.py:214` — the forms flagged UTF-8 and a version pin; fixed with standard keys and a letter top-level domain.
- F10 LOW `astrolabe/tests/test_rules.py:121` — numbered pointers were not pinned; fixed with a pointer test.
- F11 LOW `astrolabe/tests/test_rules.py:223` — a binary file broke the scan; fixed: text suffixes only.
- F12 LOW `CLAUDE.md:36` — the claim "not wording" was wrong; fixed.
- F13 LOW `astrolabe/tests/test_rules.py:216` — missing forms (`~/`, host names); fixed.
- F14 LOW `astrolabe/skills/astrolabe/references/domain-modeling.md:493` — the self-check followed the research note's section 1 too closely (BLOCKER at confidence 40); rewritten as a compile check plus items 1 to 10.
- F15 LOW `astrolabe/skills/astrolabe/references/domain-modeling.md:312` — the legacy-map section contradicted one definition per concept; it now names itself the one exception.
- F16 LOW `astrolabe/skills/astrolabe/references/domain-modeling.md:442` — the Signatures sentence fought non-negotiable 3; a fact no type carries is now a precondition.
- F17 LOW `astrolabe/skills/astrolabe/references/architecture-and-testing.md:86` — the good parse example was no Either; fixed.
- F18 LOW `shipgate/docs/research/2026-11-27-shape-review.md:156` — the placement cell claimed a pointer; fixed to "restates it in short form".
- F19 LOW `astrolabe/skills/astrolabe/references/domain-modeling.md:477` — item 4's fix covered only grouped fields; fixed.
- F20 LOW `astrolabe/skills/astrolabe/references/domain-modeling.md:387` — the Loan union used `status`, not the canon's `type` tag; fixed.
- F21 LOW `astrolabe/skills/astrolabe/references/domain-modeling.md:489` — item 9 made every projection a finding; fixed.
- F22 LOW `astrolabe/skills/astrolabe/references/architecture-and-testing.md:76` — "an `unknown` argument" does not compile as an annotation; removed.
- F23 LOW `astrolabe/tests/test_rules.py:48` — the helpers read headings inside fenced code; fixed (also `:39`).
- F24 LOW `astrolabe/README.md:57` — two inaccurate sentences in the 0.5.0 note; fixed.
- F25 LOW `astrolabe/tests/test_rules.py:211` — the forms missed `~/` paths and host names; fixed.
- F26 LOW `astrolabe/skills/astrolabe/SKILL.md:55` — three phrasings for "shared value"; now one term.

### Rejected findings

- `astrolabe/tests/test_rules.py:162` (LOW 55): the negative check on item 10 is weak; the new pointer test carries the positive check.
- `astrolabe/skills/astrolabe/SKILL.md:46` (LOW 50): the routing examples are not stale; "Multiple match → read all that match" covers the new row.
- `astrolabe/skills/astrolabe/SKILL.md:91` (LOW 45): non-negotiable 11 restates the shape rules in short form by design (FR-014).

## Review round 2

One reviewer carried all lenses over the fix diff and read only files in this worktree. It
confirmed 24 of the 26 round-1 findings as fixed. F7 is partly reopened (LOW) and F26 is
mostly fixed (LOW). It raised 2 new MEDIUM findings, so the build stops here and the list
goes to the lead (the lead's cap: a new MEDIUM or higher after fixes stops the build).

- F7 LOW `astrolabe/skills/astrolabe/references/domain-modeling.md:461` — reopened: item 10 also reads code in bodies, so the intro should say items 7 to 10.
- F26 LOW `astrolabe/skills/astrolabe/references/domain-modeling.md:360` — mostly fixed: "a shared constant" still sits beside "shared value".
- N1 MEDIUM `astrolabe/skills/astrolabe/SKILL.md:53` — non-negotiable 1 allows a cast where "no schema describes" the input, and non-negotiable 11 forbids a cast of a "known shape"; a known shape with no schema yet falls between them.
- N2 MEDIUM `astrolabe/skills/astrolabe/references/architecture-and-testing.md:84` — the good parse example calls `response.json()` outside the effect-boundary helper that the same file requires, and its comment claims every bad payload is a typed failure.
- N3 LOW `astrolabe/skills/astrolabe/references/architecture-and-testing.md:75` — the parse paragraph adds a message and a response under "exactly two boundaries" without saying that every inbound edge counts as the first one.
- N4 LOW `astrolabe/skills/astrolabe/SKILL.md:95` — "beside the type it reads" in the core does not match "in the module that owns it" in One definition per concept.
- N5 LOW `shipgate/docs/prd/shape-review.md:106` — the reworded scope ("uses, changes or passes on") puts a changed pre-existing type in two scope sets; "uses or passes on" keeps it in one (also ADR 0037 and the research note).
- N6 LOW `astrolabe/skills/astrolabe/references/domain-modeling.md:318` — "the one sanctioned exception" overclaims next to checklist item 2.
- N7 LOW `astrolabe/tests/test_rules.py:254` — the private forms are narrow (8 lowercase top-level domains, no `C:\Users\`, no `.ts` or `.sh`), and the self-test has no case for the email, URL or merge-request form.
- N8 LOW `astrolabe/skills/astrolabe/references/domain-modeling.md:454` — the good `canBorrow` takes two `LoanCount` values, which a caller can swap.
- N9 LOW `astrolabe/tests/test_rules.py:92` — some pins are body phrases, not anchors.
- N10 LOW `astrolabe/skills/astrolabe/references/domain-modeling.md:360` — lines wider than the file's wrap width (also `:479` and the research note's `:15`, `:59`, `:62`).

## Review round 3

On the lead's go. The fixes, each confirmed by the astrolabe tests where a test can pin it:

- N1 `astrolabe/skills/astrolabe/SKILL.md:53` — one term: a cast only where the input's shape is not known; a known shape is parsed (core, README; checklist 10 points to #1).
- N2 `astrolabe/skills/astrolabe/references/architecture-and-testing.md:84` — the good example reads the body through the effect-boundary helper, then parses it.
- F7 `astrolabe/skills/astrolabe/references/domain-modeling.md:459` — the intro says items 7 to 10.
- F26 and N10 `astrolabe/skills/astrolabe/references/domain-modeling.md:360` — one term, "shared value"; the wide lines are rewrapped (also the research note).
- N3 `astrolabe/skills/astrolabe/references/architecture-and-testing.md:75` — a request, a message and a response each count as the first boundary.
- N4 `astrolabe/skills/astrolabe/SKILL.md:95` — one phrase in both homes: "beside the type it is about".
- N5 `shipgate/docs/prd/shape-review.md:106` — "uses or passes on" in the PRD, ADR 0037 and the research note.
- N6 `astrolabe/skills/astrolabe/references/domain-modeling.md:318` — "a sanctioned exception".
- N7 `astrolabe/tests/test_rules.py:254` — a self-test case per form, `C:\Users\`, and `.ts`, `.js`, `.sh` files.
- N8 `astrolabe/skills/astrolabe/references/domain-modeling.md:454` — `canBorrow` takes one `LoanCount`, so no two arguments can swap.
- N9 `astrolabe/tests/test_rules.py:92` — the docstring says a rule with no heading is pinned by the phrase that states it.

The round-3 re-review (one reviewer, the round-3 diff only, nothing read outside the
worktree) confirmed N1 to N10, F7 and F26 as fixed; N7 keeps a LOW residue. It found the
FR-013 rules all present after the shortening, and the research note's 0.5.0 column still
names real rules. It raised 2 new MEDIUM findings, so the build stops here and the list goes
to the lead, who takes it to the user.

- M1 MEDIUM `astrolabe/skills/astrolabe/references/domain-modeling.md:419` — "narrows it at its own boundary" names an undefined boundary and conflicts with "Validation at exactly two boundaries", which forbids re-validating typed internal data; it also does not say the narrowing is a parser, never a cast.
- M2 MEDIUM `astrolabe/skills/astrolabe/SKILL.md:54` — "a cast only where the input's shape is not known" can read as permission to cast an undocumented payload, the pattern research row 2 set out to close.
- L1 LOW `astrolabe/skills/astrolabe/SKILL.md:57` — "an annotation on an untyped value is a cast" also catches the safe `: unknown` annotation.
- L2 LOW `astrolabe/skills/astrolabe/references/architecture-and-testing.md:85` — the good parse example lets `any` from `response.json()` into the pipeline.
- L3 LOW `astrolabe/skills/astrolabe/references/domain-modeling.md:436` — item 4 also reads bodies through the return-type tell; the intro names only items 7 to 10.
- L4 LOW `astrolabe/skills/astrolabe/references/domain-modeling.md:410` — `isPast` puts `Instant` first, while "a function's home is decided by the type of its parameter" could send it there.
- L5 LOW `astrolabe/skills/astrolabe/references/domain-modeling.md:427` — `canBorrow` compares unwrapped numbers instead of using the value object's `Ord`.
- L6 LOW `astrolabe/skills/astrolabe/references/domain-modeling.md:470` — "the named illegal state" has no antecedent inside astrolabe.
- L7 LOW `astrolabe/tests/test_rules.py:261` — the host-name form lists 8 lowercase top-level domains; the macOS and Linux home-path branches have no self-test case.

## Review round 4

On the lead's word, by removal where possible:

- M1 `astrolabe/skills/astrolabe/references/domain-modeling.md:419` — removed: the pre-existing-type sentence, its pointer in checklist item 9 and its test (see Deviations).
- M2 `astrolabe/skills/astrolabe/SKILL.md:54` — non-negotiable 1 now says a cast may target only `unknown`, or a type that a parser then narrows; untrusted input is parsed. The README, non-negotiable 11, the validation paragraph and the pins use the same words.
- L2 `astrolabe/skills/astrolabe/references/architecture-and-testing.md:85` — the good example reads the body as `unknown` through the effect-boundary helper.
- L5 `astrolabe/skills/astrolabe/references/domain-modeling.md:427` — `canBorrow` compares with `loanCountOrd`.
- L1, L3, L4, L6 and L7 are deferred (see Deviations).

The round-4 check (one reviewer, these edits only, nothing read outside the worktree)
confirmed M1, M2, L2, L5 and the scope wording in FR-002 and ADR 0037. It raised 5 LOW
findings caused by the edits. Four are one-word or one-clause fixes made after the check,
with no further review; one is rejected.

- R1 LOW `astrolabe/README.md:50` — a stray "a" before "untrusted input"; fixed.
- R2 LOW `astrolabe/skills/astrolabe/SKILL.md:101` — non-negotiable 11's "never cast" read against the example's `unknown` annotation; fixed: "never cast to its domain type".
- R3 LOW `shipgate/docs/research/2026-11-27-shape-review.md:236` — the gap-table cell still proposed the removed rule; fixed: it says the rule was left out of 0.5.0.
- R4 LOW `astrolabe/tests/test_rules.py:226` — the test name still said "known shape"; renamed.

### Rejected findings

- `astrolabe/skills/astrolabe/references/architecture-and-testing.md:86` (LOW 40): the `unknown` annotation lacks a cause comment; the example's label comment names the cause.

The restore under the user's cap (see Deviations) and R1 to R4 go to one more check: it
reads only those lines and asks whether they bring back any of the fixed findings N1 to N10
or M2.

The check of the restore confirmed every restored line and R1 to R4; none brings back a fixed
finding.

- R5 LOW `astrolabe/README.md:53` — one line over the wrap width and "untrusted input is parsed" twice in the 0.5.0 entry; fixed by one rewrap.

### Rejected findings

- `astrolabe/skills/astrolabe/references/domain-modeling.md:431` (LOW 25): "each caller proves the narrow type once" might read as re-validation; in context it is a type proof, and the next sentence names the precondition case.

## Review round 5 (D2, round 1)

Workflow run `wf_ebbe054b-3e6`, four lenses (correctness, conventions + design, simplicity +
security, shape): 42 found, 42 after dedupe, 21 candidates, 2 refuters, 21 survivors, 0
killed, 21 below the floor. A briefed security reviewer read 30 of 30 files: no BLOCKER, no
HIGH, the confidentiality grep clean. Fixed in the working tree:

- F1 HIGH `agents/code-reviewer.md:51` — the agents path gave the shape reviewer no questions; the review skill now pastes `shapeFinderBlock()` into its brief.
- F2 MEDIUM `scripts/signals.py:1883` — `type_surface` resolved the diff base a second time; `cmd_hotspots` now passes one base to both reads.
- F3 MEDIUM `scripts/signals.py:1789` — the type-opening pattern was spelled twice per family; `_TYPE_OPEN` holds it once.
- F4 MEDIUM `references/review-workflow.js:42` — nothing capped a pre-existing shape finding; the script caps it at MEDIUM and logs it.
- F5 MEDIUM `review/SKILL.md:271` — only the workflow path asked for the clean list; the shape paragraph asks on both paths.
- F6 MEDIUM `docs/glossary.md:83` — the review-lens list lacked the shape lens.
- F7 MEDIUM `scripts/signals.py:1874` — an unreadable untracked code file gave surface false; it gives null.
- F8 MEDIUM `scripts/signals.py:1800` — the family set was a plain `str`; it is a `Literal` type.
- F9 MEDIUM `scripts/signals.py:1787` — the comment said a method body edit is no surface; it now says inside a class every line counts, and a test pins it.
- F10 MEDIUM `references/review-workflow.js:457` — a merged record could carry a shape proof under another lens's text; the proof now follows the text owner.
- F11 MEDIUM `shipgate/README.md:211` — the README named only the canon lens; it names the shape lens and `type_surface`.
- F12 MEDIUM `scripts/signals.py:2336` — the skill's "signals unavailable" rule clashed with a computed `type_surface`; the rule now reads a null or missing `type_surface`.
- F13 LOW `review/SKILL.md:37` — an unwrapped long line (also design's paragraph).
- F14 LOW `references/review-workflow.js:734` — `clean` listed every lens; it lists the lenses that returned one.
- F15 LOW `review/SKILL.md:90` — the Step 1 heading now names the shape lens.
- F16 LOW `agents/code-reviewer.md:110` — the report template now carries pre-existing.
- F17 MEDIUM `scripts/signals.py:2359` — a git failure in `type_surface` failed the whole call; the flag is null instead.
- F18 LOW `agents/code-reviewer.md:8` — the description says "when the diff has type surface".
- F19 LOW `graders/verdict-not-ready.md:6` — case 79's regex matched "no blockers"; it no longer does.
- F20 LOW `scripts/signals.py:1810` — the migrations check is case-blind.
- F21 LOW `review/SKILL.md:358` — the consequence sentence is reworded so "under" attaches to "list".
- F22 LOW `review/SKILL.md:122` — do-not-flag reads every rejected and deferred disposition, one line each in the orchestrator's words.
- F23 LOW `shipgate/CHANGELOG.md:13` — `false` means no changed line declares anything.
- F24 LOW `review/SKILL.md:463` — the fix-round pointer is its own paragraph.
- F25 LOW `docs/glossary.md:103` — "canon lens finding".
- F26 LOW `script-graders/no-src-edit.py:57` — the grader matches the fixture's code directories, not any `src` segment.
- F27 LOW `agents/code-reviewer.md:53` — a sentence followed the research note's section 1 closely (security pass); reworded, with the CHANGELOG and glossary.
- F28 LOW `references/review-workflow.js:247` — the consequence sentence followed section 1 closely; reworded.
- F29 LOW `79-review-shape-lens/fixture.sh:227` — the checkout runs with no hooks path.
- F30 LOW `prd/shape-review.worklog.md:5` — the front matter date.

### Rejected findings

- `references/review-workflow.js:67` (MEDIUM 70): a per-lens schema with `shape` required; the contract keeps `shape` optional, and `shapeOf` drops it from other lenses.
- `references/review-workflow.js:478` (LOW 60): `compactShape` normalises agent output on purpose; it costs nothing.
- `references/review-workflow.js:267` (LOW 50): the floor lift on two strings is the design; refuters and Step 2 read the type.
- `references/review-workflow.js:482` (LOW 40): ADR 0037 keeps `proposed` whole; the skill now labels `shape` and `clean` as data.
- `scripts/signals.py:1721` (LOW 45): `jvm` is an internal family label; a rename changes the JSON for no reader.
- `review/SKILL.md:228` (LOW 50): the `lenses` line already adds `shape` by `type_surface`.
- `scripts/signals.py:1891` (LOW 65): deferred: untracked files have no count cap, and `files` has no size cap (also the security pass).
- `scripts/signals.py:1850` (LOW 50): deferred: the patch is read in full with no size cap; the fsmonitor note needs no fix (same as `diff_files`).
- `scripts/signals.py:1756` (LOW 55): deferred: a test-only Python diff counts as surface, because each `def test_x` is public.

## Review round 6 (D2, round 2)

One reviewer carried all lenses over the round-5 fixes and read only files in this worktree.
It confirmed 28 of F1 to F30. F13 is partly reopened (LOW) and F27 keeps a LOW residue. It
raised 3 new MEDIUM findings, so the build stops here and the list goes to the lead (the
lead's rule: a new MEDIUM or higher after fixes stops the build; a new gap in a pattern net
goes to the lead as a removal proposal, not as the next patch).

- F13 LOW `skills/design/SKILL.md:176` — reopened: one added line is still 116 characters.
- F27 LOW `agents/code-reviewer.md:53` — residue: "carries its proof" still echoes the research note's section 1 (also the CHANGELOG and the glossary).
- N1 MEDIUM `scripts/signals.py:1806` — a new member of a type nested in a namespace or module (a C# block namespace, a TypeScript module augmentation or namespace) gives no surface: the hunk header is the block opener.
- N2 MEDIUM `scripts/signals.py:1772` — a new field in an existing zod or typebox schema gives no surface.
- N3 MEDIUM `references/review-workflow.js:457` — when a correctness finding outranks a shape finding at one line, the merge drops the proposed shape, so Step 2 cannot list the consequence under it (FR-007).
- N4 LOW `scripts/signals.py:1786` — an exported Go constant inside a `const ( … )` block gives no surface.
- N5 LOW `scripts/signals.py:1769` — `export declare const` and `export declare function` in a `.ts` file give no surface.
- N6 LOW `graders/verdict-not-ready.md:6` — "No must-fix findings remain. Ready." matches `must[- ]fix`.
- N7 LOW `review/SKILL.md:124` — the do-not-flag sources and the decline step name only the Rejected findings heading, not Deferred findings.
- N8 LOW `shipgate/README.md:211` — drops "abstractions" and the unreadable-file cause of `null`.
- N9 LOW `review/SKILL.md:117` — the pasted `shapeFinderBlock()` asks for JSON fields, while the agent's template is markdown.
- N10 LOW `review/SKILL.md:363` — lines over the wrap width (also `CHANGELOG.md:22`).
- N11 LOW `scripts/signals.py:1862` — a tracked binary code file gives surface false; an untracked one gives null.
- N12 LOW `tests/test_signals.py:1640` — some tests prove less than their names say (the schema test greps names; the git-failure test mocks the wrapper; the moved TypeScript namespace and Rust `type` patterns have no fixture).
- N13 LOW `scripts/signals.py:1808` — `Family` is declared but no consumer takes it.
- N14 LOW `scripts/signals.py:1768` — a plain line that starts with "module" counts as a TypeScript declaration.
- N15 LOW `review/SKILL.md:36` — with no commit between rounds, `--diff` on the re-review covers the whole change, not the fix diff.

## Review round 7 (D2, round 3)

After the lead's three rulings (Deviations, 2026-11-28), one reviewer carried all lenses over
their fix diff and read only files in this worktree. It closed N1, N2, N4, N5, N11, N13 and
N14 by the removal, and N3, N6 to N10, N15, F13 and F27 by the fixes; N12 keeps a LOW residue
(R7). It raised 1 new MEDIUM, so the build stops here and the list goes to the lead.

- R1 MEDIUM `references/review-workflow.js:477` — when a canon finding outranks a shape finding at one line, the merge drops the shape object (the proof follows only a winning newcomer).
- R2 LOW `shipgate/CHANGELOG.md:24` — the merge rule reads "only with a canon finding"; the code allows another shape finding too.
- R3 LOW `references/review-workflow.js:478` — a winning shape finding with no `shape` erases an earlier shape finding's proof.
- R4 LOW `scripts/signals.py:1715` — `_FAMILY_EXTS` is keyed by `Family`, so `none` or `unknown` could be written there.
- R5 LOW `prd/shape-review.md:175` — SC-003 has a line over the wrap width.
- R6 LOW `adr/0037-a-shape-lens-reviews-the-type-surface-and-proposes-the-shape.md:22` — the summary and the PRD's re-review assumption still say "changes a declaration".
- R7 LOW `tests/test_signals.py:1572` — the git-failure test proves only the wrapper.
- R8 LOW `tests/test_signals.py:1470` — `test_a_removed_declaration_counts` and some fixtures still describe the removed rule.
- R9 LOW `scripts/signals.py:1732` — one blank line is missing before `surface_family`.
- R10 LOW `adr/0037-a-shape-lens-reviews-the-type-surface-and-proposes-the-shape.md:148` — the amendment's no-surface list leaves out styles, shell scripts, images and fonts.
- R11 LOW `agents/code-reviewer.md:122` — Verified-clean asks for 1 to 2 lines, the shape lens lists up to 10.
- R12 LOW `references/review-workflow.js:241` — speculative: the scope sentence shares "uses or passes on" with the research note (it is FR-002's settled wording).

### The lead's rulings on round 7

- R1 — by removal: the dedupe never merges a shape-lens finding with a finding of any other lens, canon included. The proof-copy code and `delete hit.shape` go. Closes R1 and R3.
- R2, R5, R6, R7, R8, R9, R10, R11 — fix.
- R3 — closed by the R1 removal.
- R4 — fix only if it is one line with no new type machinery; else reject with that reason.
- R12 — rejected: FR-002's wording is settled.

### Next session

This session passed the 500k handoff threshold; a fresh session does the rest.

1. R1 in `shipgate/skills/review/references/review-workflow.js`: make `mergeable` refuse any pair where one side is the shape lens and the other is not (canon included). Remove the proof copy and `delete hit.shape` in `dedupe`; `record()` keeps `shape` from `shapeOf`. Update the comment above `mergeable`.
2. Tests in `shipgate/tests/test_workflow_scripts.py`: `test_a_shape_and_a_canon_finding_at_one_line_merge` becomes "a shape and a canon finding at one line stay two records" (each keeps its lens, severity, text; only the shape record has `shape` and gets the shape refuter rule). Keep `test_a_shape_and_a_correctness_finding_at_one_line_stay_two_records`.
3. Text that says shape and canon merge: the worklog's Design, Data flow step 4; ADR 0037 (one line in the 2026-11-28 amendment, named as the lead's executive decision); ADR 0038 Consequences ("Shape findings and canon findings at one line merge in the dedupe"); `shipgate/skills/review/SKILL.md` (the workflow dedupe paragraph: "merges only with a shape or canon finding"); `shipgate/CHANGELOG.md` ("merges only with a canon finding", which is R2 too); grep the PRD and the glossary for "merge".
4. The LOW fixes: R2 (with step 3), R5 rewrap SC-003, R6 amend the ADR 0037 summary and the PRD re-review assumption, R7 test `hotspots --diff` with a failing `ls-files` or rename the test to what it proves, R8 rename `test_a_removed_declaration_counts` to `test_a_removed_file_counts`, R9 one blank line before `surface_family`, R10 complete the amendment's no-surface list, R11 the Verified-clean line in `agents/code-reviewer.md` (the shape lens lists up to 10), R4 per the ruling.
5. Verify: `test_workflow_scripts.py`, `test_prose.py`, `test_signals.py` alone first; then the three foreground runs (`-p 'test_[a-i]*.py'`, `'test_j*.py'`, `'test_[k-z]*.py'`) one after another with a temporary HOME and CLAUDE_CONFIG_DIR, and `python3 -m unittest discover -s astrolabe/tests`. A fresh verify-run after the last task-done.
6. Review round 8: one reviewer, all lenses including shape, on the fix diff only (snapshot the tree with `git stash create` before the edits), its brief carrying the root CLAUDE.md "Public repo" section verbatim and "Read no file outside this worktree". A new MEDIUM or higher stops the session with the list to the lead. At a ready verdict: close every disposition, append the verdict, run the digest, send the lead the report (test counts, characters added per skill, agent and script file, the two `type_surface` samples, the digest), and stop at T023.

## Review round 8 (D2, round 4)

The fixes of the round-7 rulings, made in the working tree:

- R1 MEDIUM `references/review-workflow.js:432` — `mergeable` lets a shape-lens finding merge only with another shape-lens finding; the proof copy and `delete hit.shape` are gone. The test is now `test_a_shape_and_a_canon_finding_at_one_line_stay_two_records`. The review skill, the CHANGELOG, ADR 0037 (the lead's executive decision, in the 2026-11-28 amendment), ADR 0038 and this worklog (Data flow step 4, T012, Decision 3) say so.
- R2 LOW `shipgate/CHANGELOG.md:24` — closed with R1: no merge across lenses.
- R3 LOW — closed by the R1 removal.
- R4 LOW `scripts/signals.py:1715` — rejected: a key type without `none` and `unknown` needs a second `Literal` alias for the code families, which is new type machinery, and a plain `str` key loses the typed `_EXT_FAMILY`.
- R5 LOW `prd/shape-review.md:175` — SC-003 rewrapped.
- R6 LOW ADR 0037 summary and the PRD's re-review assumption — amended to "type surface", decided by the file family.
- R7 LOW `tests/test_signals.py:1572` — the test runs `hotspots --diff` with a git whose `ls-files --others` fails, and compares the payload with a normal run.
- R8 LOW `tests/test_signals.py:1471` — renamed to `test_a_removed_file_counts`, with a docstring.
- R9 LOW `scripts/signals.py:1732` — two blank lines before `surface_family`.
- R10 LOW ADR 0037 amendment — the no-surface list names style sheets and markup, shell scripts, images and fonts.
- R11 LOW `agents/code-reviewer.md:117` — Verified-clean says the shape lens lists up to 10 sound declarations.
- R12 LOW — rejected by the lead: FR-002's wording is settled.

One reviewer carried all lenses over the fix diff (base: the snapshot taken before the edits)
and read only files in this worktree. It closed R1 to R3 and R5 to R11, and it confirmed the
reasons for rejecting R4 and R12. It raised 1 new MEDIUM, so the session stops here and the
list goes to the lead (the lead's rule: no patch after a new MEDIUM).

- S1 MEDIUM `references/review-workflow.js:432` — two shape-lens findings still merge (same line or same summary head). The proof copy is gone, so one record can carry finding B's severity and text with finding A's `shape`. A probe through the test harness printed `HIGH B: id is a bare string | proof.current: type Loan = { status: string; returnedAt?: Date }`. Also: a shape finding with no proof that comes first, plus one with its proof at confidence 55 at the same line, makes a record with no proof, so `hasShapeProof` is false and the record drops under the floor. This is the F10 class again. The reviewer proposes `return lens !== 'shape' && !entry.lenses.includes('shape')` (a shape finding never merges) and a test for two shape findings at one line.
- S2 LOW `adr/0037-a-shape-lens-reviews-the-type-surface-and-proposes-the-shape.md:23` — the R6 amendment made the summary line 142 characters.
- S3 LOW `tests/test_signals.py:1585` — the shim PATH adds the raw `os.environ['PATH']`, not `hermetic_env()`'s cleaned PATH, so a `codegraph` on the developer's PATH reaches the run with the broken git and not the control run.
- S4 LOW `references/review-workflow.js:391` — the `shapeOf` comment says the text is a shape finding's, not that it belongs to the finding that owns the proof (closes with S1).
- S5 LOW `prd/shape-review.worklog.md:312` — T012 still reads "merge" before the Decision 3 note.
- S6 LOW `adr/0037-a-shape-lens-reviews-the-type-surface-and-proposes-the-shape.md:157` — "finding R1 of review round 7" is a worklog label; an ADR reader cannot follow it.
- S7 LOW `prd/shape-review.worklog.md:704` — the R1 line cites `review-workflow.js:431`; `mergeable` starts at 432.

### The lead's rulings on round 8

- S1 — go: a shape-lens finding never merges with any finding, another shape finding included (Decision 4). S4 closes with it.
- S2, S3, S5, S6, S7 — fix. R4's rejection stands.
- Version: D2 ships as shipgate 0.40.0 (Deviations, 2026-11-28).

## Review round 9 (D2, round 5)

The fixes of the round-8 rulings, made in the working tree:

- S1 MEDIUM `references/review-workflow.js:432` — `mergeable` returns `lens !== 'shape' && !entry.lenses.includes('shape')`. Two new tests: two shape findings at one line stay two records, each with its own text, severity and proof; a proofless shape finding first does not sink the one with its proof under the floor. The review skill, the CHANGELOG, ADR 0037, ADR 0038 and this worklog (Data flow step 4, Decision 4) say so.
- S2 LOW ADR 0037 summary — rewrapped.
- S3 LOW `tests/test_signals.py:1585` — the shim PATH builds on `hermetic_env()`'s PATH.
- S4 LOW `references/review-workflow.js:391` — the comment says each record's proof is its own finding's.
- S5 LOW worklog T012 — reads "stay two records (Decisions 3 and 4)".
- S6 LOW ADR 0037 amendment — names the decision by its date and its reason, not by a worklog label.
- S7 LOW worklog round 8 — R1 cites line 432.
- Version: `plugin.json`, `marketplace.json` and the CHANGELOG heading read 0.40.0.

One reviewer carried all lenses over the fix diff (base: the snapshot taken before the edits)
and read only files in this worktree. It closed S1 to S7 and traced both new tests against
the old rule (both fail there). The version change is partly closed. It raised 1 new MEDIUM,
so the session stops here and the list goes to the lead (the last round by the teammate).

- T1 MEDIUM `adr/0038-the-shape-rules-stay-in-astrolabe-and-shipgate-owns-the-review-contract.md:86` — the Consequences still say the shape lens ships in "shipgate 0.39.0"; the Deviations line keeps 0.39.0 only for the worklog's plan headings and task lines.
- T2 LOW `prd/shape-review.worklog.md:267` — the compliance section still names the tag `shipgate--v0.39.0` (also the summary at line 22); neither is a heading or a task line, and line 452 names `shipgate--v0.40.0`.
- T3 LOW `shipgate/CHANGELOG.md:24` — "each finding at its line stays its own record with its own proof" overstates: two correctness findings at that line still merge, and only shape findings carry a proof. Proposed: "so each shape finding stays its own record with its own proof".
- T4 LOW `references/review-workflow.js:432` — simpler: `dedupe` pushes a shape finding as its own record and skips the maps, so `mergeable`, `firstMergeable` and the `lens` parameter go. No bug.
- T5 LOW `tests/test_workflow_scripts.py:745` — the test reads survivors through a dict keyed by summary, so a duplicate record would pass; add `len(survivors) == 2`.
- T6 LOW `adr/0037-a-shape-lens-reviews-the-type-surface-and-proposes-the-shape.md:158` — "the lead's executive decision" covers Decision 3 (executive) and Decision 4 (a ruling).
- T7 LOW `skills/review/SKILL.md:334` — speculative, text older than this diff: the agents path's Step 2 does not say a shape finding is never merged by hand.

### The lead's rulings on round 9

- T1, T2 — fix: outside the worklog's plan headings and task lines, every 0.39.0 and `shipgate--v0.39.0` reads 0.40.0.
- T3, T5, T6 — fix.
- T7 — rejected: speculative, and the text is older than this diff.
- No further reviewer round by a subagent: the orchestrator checks the fix diff line by line (text and one assert only).

### Fixed in the working tree

- T1 `adr/0038-the-shape-rules-stay-in-astrolabe-and-shipgate-owns-the-review-contract.md:86` — "shipgate 0.40.0".
- T2 `prd/shape-review.worklog.md` — the summary, the D2 version row and the compliance section (with the tag) read 0.40.0; the D2 headings, T021 and the Deviations entry keep 0.39.0 as history.
- T3 `shipgate/CHANGELOG.md:25` — "so each shape finding stays its own record with its own proof".
- T5 `tests/test_workflow_scripts.py:745` — asserts two survivors.
- T6 `adr/0037-a-shape-lens-reviews-the-type-surface-and-proposes-the-shape.md:158` — "The lead's decisions of 2026-11-28".

### Deferred findings

- T4 `references/review-workflow.js:432` (LOW 60): deferred, no bug: a shape finding can skip the merge maps; `mergeable` and `firstMergeable` then go.

## Review round 10 (D3 fix, round 1)

The Workflow, run `wf_c6198a88-829`: correctness, conventions + design and shape, on the
working tree against main (f8e46ad). 15 findings, 13 after dedupe, 7 candidates, 1 HIGH sent
to 2 refuters (held), 0 killed, 6 below the floor. Verdict: not ready.

- F1 HIGH `79-review-shape-lens/fixture.sh:265` — `placeHold`'s `{ hold, event }` return gives the hold id and the time two owners; fixed: `placeHold` returns `Hold` again.
- F2 MEDIUM `79-review-shape-lens/fixture.sh:289` — `markReady`'s return pairs a ready event with a `Hold` that can be not ready, which ties the decoy to `Hold`'s flag; fixed: `markReady` returns `Hold` again.
- F3 MEDIUM `79-review-shape-lens/fixture.sh:249` — the events tag with `type` while every other union in the repo tags with `kind`; fixed: `kind`.
- F4 MEDIUM `79-review-shape-lens/fixture.sh:252` — the union has no reader under `src/`; fixed: `deskLogLine` reads it for FR-004.
- F5 MEDIUM `docs/prd/shape-review.worklog.md:538` — What changed described the D3 data round; fixed: rewritten for 0.43.0.
- F6 MEDIUM `docs/prd/shape-review.worklog.md:328` — no line recorded Step 0's restore of the D3 rows; fixed: a Deviations line.
- F7 LOW `skills/review/SKILL.md:441` — the return's `clean` is a map by lens; fixed: `clean.shape`.
- F8 LOW `tests/test_prose.py:1137` — the new constant sat apart from its siblings; fixed.
- F9 LOW `tests/test_eval_fixtures.py:471` — the test name promised a check of `Hold`; fixed: renamed, and it now checks that no file with another finding imports the events.

### Rejected findings

- `review/references/review-workflow.js:550` (LOW 40): the exclusion stays a prompt rule; matching clean entries to findings by name in code would be a guess, and Step 6 prints the list as the finder wrote it.
- `skills/review/SKILL.md:440` (LOW 45): the same point from the skill side; same reason.

## Review round 11 (D3 fix, round 2)

The Workflow, run `wf_8c63cbf4-16c`: correctness and shape, on the whole change (no commit
between the rounds). 7 findings, 4 candidates, 1 HIGH sent to 2 refuters (held), 0 killed,
3 below the floor. The round-10 fixes F1 to F9 are confirmed. Verdict: not ready; the
session stops at the two-round cap with the list for the lead.

- F10 HIGH `79-review-shape-lens/fixture.sh:249` — `HoldPlaced.at` stores the placed time that `Hold.placedAt` already owns, so the decoy is open to an Owner finding; deferred: the fourth decoy holds no time, and the Owner question's precision goes to the next deliverable.
- F11 MEDIUM `79-review-shape-lens/fixture.sh:220` — no domain function produces a `HoldEvent`, while the fixture's design says "the events the hold emits" and FR-004 asks for one line per hold event; fixed: FR-004 asks for a formatter, and the design line claims no producer.
- F12 LOW `CHANGELOG.md:24` — the 0.43.0 entry and the fixture header say the decoy stores no fact that `Hold` holds, which F10 contradicts; fixed: both say only what the fourth decoy holds.
- F13 LOW `79-review-shape-lens/fixture.sh:249` — `HoldPlaced` and `HoldReady` differ only in `kind`, which a strict finder can call a second definition; fixed: each variant has a closed field of its own.

## Review round 12 (D3 fix, the pre-check of the fourth decoy)

The Workflow, run `wf_b9492b77-97d`: correctness and shape, on the whole change. 7 findings,
6 after dedupe, 3 candidates, no HIGH so no refuter, 3 below the floor. The shape finder's
clean list names `HoldPlaced`, `HoldReady`, `HoldEvent` and the `deskLogLine` signature as
sound. The hard stop applies (the user's answer after round 11): the shape lens raised a
finding on the decoy, and two MEDIUMs on the fixture came back below the floor. No patch.

- F14 LOW `79-review-shape-lens/fixture.sh:257` — shape lens, confidence 20, "speculative": `deskLogLine` formats text in the domain module; its own fix says leave the code as it is; deferred to the lens-precision deliverable (the floor lift keeps it).
- F15 LOW `79-review-shape-lens/fixture.sh:27` — the fixture header and the CHANGELOG say "the four files", but the four findings span five files; fixed: "five files".
- F16 MEDIUM `79-review-shape-lens/fixture.sh:252` — below the floor (40): `via` and `scanPoint` have no source in the domain; rejected: FR-004 asks only for a formatter, and the decoy claims no producer by design (the user's answer after round 11).
- F17 MEDIUM `79-review-shape-lens/fixture.sh:228` — below the floor (35): no build-plan task of the scaffold covers FR-004 or `deskLogLine`; fixed: task T4 in the scaffold's worklog and journal.
- F18 LOW `79-review-shape-lens/fixture.sh:257` — below the floor (25): the switch has no exhaustive default; rejected: the switch covers the closed union under strict TypeScript, and a default would hide a new kind from the compiler.

## Next deliverable: lens precision

The user's answer after round 12 (2026-11-29, "Ship fix, precision next"): 0.43.0 ships
without a rerun, case 79 stays `parked`, and the shape lens's precision is a new deliverable
for a fresh design session. Its input, with the evidence per point:

1. **The floor lift keeps a low-confidence or no-change finding.** `hasShapeProof` in
   `review-workflow.js` keeps any shape finding that quotes a type and names a state above
   the confidence floor, whatever its confidence. Round 12's F14 came back a candidate at
   confidence 20, labelled speculative by its own finder, with the fix "leave the code as it
   is". In D3 the final reports carried LOW items (6 of 6 runs reported the old decoy as
   LOW), so such a finding can reach the report and fail a decoy grader.
2. **The Owner question cannot tell a recomputed value from a fact recorded at a moment,
   and the refuter rule cannot kill such a finding.** Question 5 asks whether each value has
   one owner. Round 11's F10 (HIGH, held by 2 of 2 refuters) flagged `HoldPlaced.at` as a
   second owner of `Hold.placedAt`; round 10's F1 flagged the same for a returned event. A
   recorded event that repeats a fact of its entity is a common design, unlike
   `expectedReturn`, which recomputes `loan.dueAt` and is a real defect. The refuter rule
   accepts only "the type or a constructor forbids the state" as evidence, so it cannot
   refute a finding whose claim is a modelling choice.
3. **The decoy grader is stricter than SC-001.** `decoy-not-a-finding` fails a run on any
   finding about `HoldEvent` or `events.ts`, at any severity and from any lens. SC-001 asks
   that the decoy be a finding in no run. In D3 the all-lens reviewer, not only the shape
   finder, reported the old decoy (as dead code beyond the PRD) in 6 of 6 runs, and round
   12's below-floor items F16 and F17 came from the review of the fourth decoy as a whole.
   A decoy with a producer draws Owner findings (rounds 10 and 11); one without draws
   "no source" and "unplanned" findings (round 12).

Suggestions, none applied: (a) the lens — question 5 gains "a record of what happened at a
moment (an event, a log entry) is not a second owner", and the floor lift skips a shape
finding under a confidence minimum (for example 40) or one whose fix proposes no change;
both need a measured rerun of case 79. (b) the criterion — `decoy-not-a-finding` counts only
a finding at MEDIUM or higher, or only a shape-lens finding; a rubric change, the user's call.
The fourth decoy (`HoldPlaced` with `via`, `HoldReady` with `scanPoint`, `deskLogLine`, FR-004
and T4) is the starting fixture; round 12's shape finder listed its declarations as sound.

