---
type: adr
title: "0040. setup runs only when the user invokes it"
created: 2026-11-28
updated: 2026-11-28
tags:
  - adr
  - shipgate
  - skills
status: accepted
date: 2026-11-28
issue: "#32 (shipgate); child of #37"
related:
  - "../prd/skill-diet.md"
  - "./0028-settings-live-in-shipgate-json-and-layer-per-key.md"
---

# 0040. setup runs only when the user invokes it

> `setup` gets `disable-model-invocation: true`. Its description leaves the model's context,
> and the model cannot load it with the Skill tool. The user runs `/shipgate:setup`.

Accepted by the user on 2026-11-28, in the lead's question dialog.

## Context

- `setup` writes project files: `.claude/shipgate.json`, `.claude/shipgate.md`, the journal
  and a `.gitignore` line. It runs once per project, and in update mode when a setting
  changes.
- Its description holds 788 characters in every session of every project.
- Claude Code: `disable-model-invocation: true` "removes the skill from Claude's context
  entirely". The user still runs it as `/plugin:skill`. A Skill tool call is blocked unless the
  user's message holds the command, and the model is told to ask the user to run it.
- The texts that point at `setup` already name the command: the status brief's legacy-lines
  line and `journal.py doctor` print `/shipgate:setup`, and `feature` offers `/shipgate:setup`.

## Decision

Set `disable-model-invocation: true` in `setup`'s frontmatter. Keep a short description for
the `/` menu (254 characters in the worklog's draft). Every text that tells the model to run
setup tells it to ask the user to run `/shipgate:setup`.

## Alternatives considered

- **Keep it model-invocable.** A user who says "set up shipgate here" in words gets it
  without a command. The cost is 788 characters in every session, and a model can write
  project config on its own reading of an ask.
- **`user-invocable: false`.** It hides the skill from the `/` menu and keeps it in the
  model's listing: the opposite of the goal.

## Consequences

- 788 fewer characters in every session, and no project config written without the user's
  command.
- An ask in words ("switch the autonomy to executive") no longer loads `setup`. The model asks
  the user to run `/shipgate:setup`, or edits `.claude/shipgate.json` directly, which
  `journal.py config` validates.
- `feature` and the README say "ask the user to run `/shipgate:setup`". A prose test pins
  the frontmatter flag.
