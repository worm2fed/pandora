---
type: adr
title: "0052. The orchestrator skill is named flow"
created: 2026-12-08
updated: 2026-12-08
tags:
  - adr
  - shipgate
status: accepted
date: 2026-12-08
issue: "#137; tracked in #37"
related: ["0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md", "0042-skill-text-is-cut-on-a-measured-ablation-and-harmful-text-goes-first.md"]
---

# 0052. The orchestrator skill is named flow

> The orchestrator skill `feature` is now `flow`: its `name:`, its directory and every live
> reference. Records written before 0.57.0 say `feature` and mean this skill. The explorer
> fan moved to `references/explore-fan.md` with every word kept.

## Context

Every flow loads the orchestrator: a feature, a bug, a scoped fix, an analysis, a docs
change, a close-out, a lead session and each session that a lead starts. Its description says
"Orchestrator of the gate-driven flow". Only its name said `feature`, so a reader and a model
that picks a skill by name took it for the skill of feature work.

The #137 analysis measured the skill on main at shipgate 0.54.0. It held 22,342 characters,
1 under its budget of 22,343. The analysis put the explorer fan sections at 2,865 characters;
the block that moved holds 2,633 characters and 394 words. 2 of 30 journal streams ran a fan.
The sections from character 19,801 on (2,541 characters) fell past the 20,000-character
estimate of the window that a compaction attaches again (ADR 0041). A rename touched about
73 live references in 25 files, and no hook file.

The user decided on 2026-12-08: rename the skill to `flow`, and move the explorer fan to a
reference. Where a lead's rules live is still open, and this ADR does not decide it.

## Decision

1. The skill's `name:` is `flow`. Its directory is `shipgate/skills/flow/`. Every live
   reference names `flow`: the other skills and references, the command file, the config
   template, `setup`'s generated text, the tests, the eval probe that names the skill, the
   evals README, a grader, the README, the glossary and NOTICE. The test fixtures of old
   templates and the old configs that `test_lean_config.py` feeds in keep `feature`: they
   stand for what older versions wrote.
2. History keeps the old name. The CHANGELOG's earlier entries, the ADRs, the PRDs, the
   worklogs and the research notes say `feature` where they were written before 0.57.0.
   There, `feature` means this skill. ADR 0041 and the skill-diet PRD gain one dated
   amendment each, because the size test reads the budget from them.
3. `lean_config.py` keeps the old template sentences in its catalogue, so a config written
   from an older template is still recognised. The new sentences join the catalogue.
4. No alias and no stub. Claude Code documents no alias for a plugin skill, so a call to
   `shipgate:feature` fails after the rename. The session sees the new name in its skill
   listing. A stub skill would cost a listing entry in every session.
5. The explorer fan block (the three steps, the config excerpts, the risk-signal table, the
   code graph commands, the fetch-first rule and the "Scale it" sentence) moved to
   `skills/flow/references/explore-fan.md`. One pointer sentence replaces it. The move keeps
   every word: the worklog holds the count.

## Alternatives considered

- **Change only the `name:` field and keep the directory.** About 30 path references would
  stay, but the directory would say `feature` for a skill named `flow`.
- **`orchestrate`.** A verb like the phase skills, but it collides with the
  `orchestration.*` settings, which mean the fan mode.
- **Merge the skill into the `/shipgate` command.** One word would name the plugin and the
  skill, and nobody checked that `/shipgate` resolves to a plugin skill without its prefix.
- **A stub `feature` skill that points at `flow`.** It keeps the old name working, but it is
  no documented pattern, and it costs a listing entry in every session.

## Consequences

- A brief, a handoff note or a memory file outside the repo that names `shipgate:feature`
  needs an edit. The first call by the old name fails once.
- A user's `.claude/shipgate.md` written from an older template keeps "the `feature` skill"
  in its prose. The prose is stale but harmless, and `setup`'s update mode still recognises
  it as template text.
- A feature session that skips the pointer dispatches its explorers without the config
  excerpts, the risk-signal table, the code graph commands and the fetch-first rule. No
  event records an explorer brief, so no validator catches it. ADR 0042 §4 allows the move
  of uncovered text with no case.
