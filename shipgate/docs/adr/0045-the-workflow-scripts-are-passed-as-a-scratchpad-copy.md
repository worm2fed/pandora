---
type: adr
title: "0045. The Workflow scripts are passed as a scratchpad copy"
created: 2026-11-30
updated: 2026-11-30
tags:
  - adr
  - shipgate
  - skills
status: accepted
date: 2026-11-30
issue: "#98 (shipgate); reopens ADR 0043; tracked in #37"
related:
  - "./0043-the-workflow-scripts-are-passed-by-path.md"
  - "../prd/workflow-script-copy.md"
---

# 0045. The Workflow scripts are passed as a scratchpad copy

> `review` and `feature` copy the bundled Workflow script into the session's scratchpad with
> one Bash `cp` and pass the copy as `scriptPath`, so the script never enters the context. The
> inline `script` stays as the fallback, with a `deviation`.

The user decided points 1 to 5 on 2026-11-30 (forks F1 to F3; point 4 is the security
escalation). The lead decided points 6 and 7, open to the user's veto. The lead relayed all of
them (stream seq 4987-4991).

## Context

- ADR 0043 planned `scriptPath` at the installed plugin's file. The tool refused it, and the
  ADR was rejected. Today a skill reads the script and writes its full text as `script`.
- On 2026-11-30 a session in this repository passed a copy in its scratchpad, and the tool
  accepted it (#98). Four 0 USD checks on Claude Code 2.1.332 followed (worklog, Evidence):
  1. A copy in the scratchpad: the tool accepted it for both scripts. Each script threw on its
     missing `model` before any agent started.
  2. A copy in a fresh `mktemp -d` directory: the tool refused it. The scratchpad is special:
     the tool counts it as a directory the session may read.
  3. The plugin's own file, from a directory source and from the plugin cache: the tool
     refused it. ADR 0043's refusal still holds.
  4. No environment variable holds the scratchpad path, and `CLAUDE_PLUGIN_ROOT` is not set in
     Bash. The only portable source of the path is the system prompt line
     `Scratchpad directory: <path>`.
- The saved transcripts of this repository's sessions give the cost of the inline text on
  Opus 5.5: about 9,700 output tokens and 63 seconds per review call for a script of about
  20,000 characters (median of 16 inline against 25 path calls). Today's review script is
  30,737 characters, and its inline calls wrote 13,723-15,764 output tokens. The explore call
  costs about 2,400 output tokens and 17 seconds. A flow that runs both fans pays about
  12,900-15,000 output tokens and 80 seconds, and holds the script text twice in the context
  for the rest of the session.
- This repository's config lists "anything that reads or writes outside the plugin's own
  directory" as a security-sensitive area. The copy is such a write.

## Decision

1. **The copy.** Before a fan's first Workflow call, the skill copies the script with one Bash
   `cp` into the scratchpad directory that the session's environment names. The destination
   name is fixed and prefixed: `shipgate-review-workflow.js`, `shipgate-explore-workflow.js`.
   The source is the script in the plugin's `references/` directory, written as an absolute
   path, because `CLAUDE_PLUGIN_ROOT` is not set in Bash. The skill does not Read the script.
2. **The call.** The skill passes the copy as `scriptPath`. A re-run in the same session
   passes the path the tool result names; for a scratchpad copy that is the same path.
3. **The fallback.** When the environment names no scratchpad directory, the `cp` fails or is
   denied, or the tool refuses the path, the skill reads the script and passes its full text
   as `script`, as before this ADR. On a journaled project it records a `deviation` with
   `kind: workflow-script-inline` and the reason in `note`, on every fallback, so a query by
   kind counts how often the fallback ran, and `note` names the cause. When `Workflow` is
   unavailable or the user refuses the call, the `agents` fan runs, as today.
4. **Security.** The copy is a security-sensitive write. The build's review runs the security
   pass, and `/security-review` runs on the commit. The pass checks:
   1. The only write is one `cp` per fan into the scratchpad that the system prompt names,
      and no other path: not the working tree, not the user's home, and no other directory
      under `$TMPDIR` or `/tmp`.
   2. The source is the plugin's own script under the plugin root, and both paths are quoted.
   3. The destination is a fixed prefixed name, overwritten on every fan: no stale copy, and
      no user file of the plain name is overwritten.
   4. Nothing runs the copy except the Workflow tool, which runs it as it runs the inline text.
      `cp` keeps the source's mode (644 in the plugin).
   5. The scratchpad's session directory and its parent are mode 0700 on the check's machine,
      so another local user cannot swap the copy. The same user can, but can also edit the
      plugin cache, so the trust is the same as before.
   6. The fallback writes nothing else.
5. **Tests.** Prose tests pin the sentences of points 1-3. A script test pins that both scripts
   throw on empty `args` before any agent starts, which is what makes the 0 USD check free.
   No eval: when the model reads the script instead of copying it, the cost is today's, so a
   fall would change no decision. The model's compliance and the saving are measured at 0 USD
   from the transcripts of the first real flows: on Opus after the release, on Fable after
   2026-12-03 23:00 Europe/Lisbon.
6. **Scope and order.** One change edits both references (`review/references/workflow-path.md`
   and `feature/references/explore-workflow.md`). It changes neither script and neither
   `SKILL.md`. It is built after #87 D4 merges, rebased on it, as shipgate 0.46.0.
7. **This ADR is new.** ADR 0043 keeps `rejected` for its own decision, the plugin path, and
   points here.

## Alternatives considered

- **A copy in a temporary directory (`mktemp -d`).** The tool refuses it (check 2).
- **A copy in the working tree.** The tool accepts it, but it writes a project file that shows
  in `git status` and can be committed.
- **The plugin's own path.** The tool refuses it (check 3; ADR 0043).
- **Only the path the tool returns.** It needs a first inline call, so the first call saves
  nothing. It stays as the re-run rule.
- **`allowed-tools` in the skill frontmatter, so the `cp` asks no permission.** No shipgate
  skill uses it, and it widens the permission for the whole skill.
- **A path built from environment variables.** No variable names the scratchpad, and its root
  and slug rule are not documented (check 4).
- **Keep the inline text.** It always works, at the cost measured above.

## Consequences

- A flow that runs both fans on Opus 5.5 saves about 12,900-15,000 output tokens, starts the
  fans about 80 seconds sooner, and keeps the script text out of the context.
- The release adds one Bash `cp` per fan on every user's machine. That changes what an
  installed plugin does, so the PR body names it.
- In the default permission mode the `cp` asks the user for permission, once per fan. The
  build observed it (worklog, T031): the prompt offers to always allow the plugin's
  `references` directory for the project, so the read of the source outside the project is
  what asks. A denied prompt stops the turn for the user; when the session goes on, the
  fallback runs.
- The tool's acceptance of the scratchpad is checked, not documented. If a later version
  refuses it, the fallback runs, and the `workflow-script-inline` deviations show it.
- A surface whose system prompt names no scratchpad (not checked: desktop, web, the Agent SDK,
  `claude -p`) falls back on every flow, with a `deviation`.
- The copy stays in the scratchpad until the system clears it. It holds only the plugin's own
  public script.
