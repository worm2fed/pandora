---
type: adr
title: "0043. The Workflow scripts are passed by path"
created: 2026-11-28
updated: 2026-11-30
tags:
  - adr
  - shipgate
  - skills
status: rejected
date: 2026-11-28
issue: "#32 (shipgate); child of #37"
related:
  - "../prd/skill-diet.md"
  - "./0045-the-workflow-scripts-are-passed-as-a-scratchpad-copy.md"
---

# 0043. The Workflow scripts are passed by path

> `review` and `feature` pass the bundled script to the Workflow tool as `scriptPath`, so the
> script never enters the context. The inline `script` stays as the fallback when the tool
> refuses the path.

Rejected by its own check on 2026-11-28. The user accepted the approach on condition of a
0 USD check, and the check showed that the tool refuses the plugin's path.

## Context

- Today a skill reads the script and then writes its full text as the tool's `script`
  argument. `review-workflow.js` is 23,076 characters and `explore-workflow.js` 5,021. A flow
  that runs both carries about 7,000 tokens of input and writes about 7,000 tokens of
  output for them.
- The skills say the tool takes `scriptPath` only inside the working directory. The docs now
  say: "Claude can start a workflow only from a script file the session is already allowed to
  read", and the Agent SDK reference says the tool refuses `scriptPath` when the session has
  no `Read` tool. Changelog 2.1.251 moved that check before the read; 2.1.295 made the
  refusal say "pass the script inline via `script`".
- A plugin can ship a `workflows/` directory. Its scripts run as `/plugin:name` commands for
  the user. The Workflow tool's `name` input resolves built-in and `.claude/workflows/`
  scripts; that it resolves a plugin's is not documented.
- Both scripts throw before any agent starts when a required argument is missing
  (`finderBrief`, `brief`), so a call with empty `args` costs nothing.

## Decision

1. Before any skill change, one 0 USD check per script: call Workflow with
   `scriptPath: ${CLAUDE_PLUGIN_ROOT}/skills/<skill>/references/<script>.js` and empty `args`,
   in a session that read nothing from the plugin directory first. The throw on the missing
   argument shows that the tool accepted the path. A refusal shows it did not.
2. If the tool accepts it, the skills pass `scriptPath` and stop reading the script. The
   inline `script` stays as the fallback for a refusal, with a `deviation` event.
3. No `workflows/` directory: an undocumented resolution, and it would put `/shipgate:*`
   commands in the user's menu that throw when run without arguments.

## Alternatives considered

- **A `workflows/` directory and `name`.** It is the intended way to start a script by name,
  but only the user's command form is documented for a plugin.
- **Keep the inline text.** It always works. It costs about 14,000 tokens per flow, half of
  them output tokens that the model writes before the review can start.

## Consequences

- If the check passes, a flow that runs both fans saves about 7,000 input and 7,000 output
  tokens, and the review starts sooner.
- The read permission is the session's. A user who denies reads outside the working
  directory gets the refusal, and the fallback runs as today.
- The explore change can ship before #87. The review change ships after #87, which edits the
  Workflow section of `review`.

## The check, 2026-11-28

One Workflow call in a session whose working directory is a worktree of this repository:
`scriptPath` at the installed plugin's `skills/review/references/review-workflow.js` (outside
the working directory, in no added directory), `args` empty. The tool refused it before the
script ran, so no agent started and nothing was spent:

> scriptPath must be a script path this tool returned, or a file you can already read (the
> working directory or a directory you have added)

So "a file the session may read" means the working directory and the added directories, and
the skills' sentence "a bundled plugin file never is" holds. A user's installed plugin lives
under the Claude config directory, outside every project, so the path fails for every user.

What stays possible, not part of #32:

- **The persisted copy.** The tool accepts a path it returned. The skills already pass it on a
  re-run in the same session, so a second review round costs no script text.
- **A copy into the working tree.** The skill copies the script into the project (one Bash
  call) and passes that path. It writes a file outside the plugin's own directory, a
  security-sensitive area of this repository's config, so it needs its own decision and its
  own 0 USD check.
- **`/add-dir` by the user** for the plugin's directory. It is the user's setting, not the
  plugin's.

The 14,000 tokens per flow stay until one of these is decided.

Decided on 2026-11-30 by ADR 0045 (#98): a copy in the session's scratchpad, which the tool accepts.
