---
type: adr
title: "0056. A lead resumes through a skill that only the user starts"
created: 2026-12-09
updated: 2026-12-09
tags:
  - adr
  - shipgate
  - skills
  - journal
status: accepted
date: 2026-12-09
issue: "#138 (https://github.com/worm2fed/pandora/issues/138)"
related:
  - ../prd/lead-stream.md
  - ./0053-a-lead-stream-is-marked-when-it-opens-and-lifts-no-gate.md
  - ./0055-a-lead-stream-renders-as-a-lead-computed-from-its-children.md
  - ./0024-the-status-brief-prints-the-bound-streams-and-a-count.md
  - ./0040-setup-runs-only-when-the-user-invokes-it.md
  - ./0041-a-skill-body-puts-its-standing-rules-first-and-fits-the-compaction-window.md
---

# 0056. A lead resumes through a skill that only the user starts

> The lead's rules go in `skills/lead`, which the model never loads on its own. After a
> `/clear` the user types `/shipgate:lead`. The skill runs the lead's handoff first, and its
> first row binds the new session. The status brief adds no line for a session that is not
> bound to a lead stream. A session that wrote on a lead stream has it bound beside the
> stream it drives.

Decided by the user on 2026-12-08 (where the rules live, and fork 5; stream
`feat/138-lead-in-journal`, seq 6651). The lead ruled the skill's outline and its added
rule on 2026-12-09, open to the user's veto (seq 6656).

## Context

The status brief is hook output in every session of a journaled project, on every user's
machine (ADR 0024). A session that is no lead must pay nothing new.

A fresh lead does not get its stream back today:

- 6 of 6 lead session starts in this repo bound no stream (3 `startup`, 3 `clear`);
- each `/clear` started a new session id, which wrote its first row right after its own
  `session-started`;
- the lead's checkout is on the integration branch, which is never a stream.

So the lead stream shows only in the count line. The hook payload names no lead, and the
plugin names no terminal tool. The hook cannot know that a session is a lead's.

A line for any unbound session in a project with a live lead stream would reach every child
session at its first start, before its `flow-started`, and every fresh session on `main`.

The analysis of #137 found that no plugin file holds 4 of 9 lead practices. A skill that only
the user starts costs a session that is no lead 0 characters: `setup` (ADR 0040) and
`retro` (ADR 0048) are the precedent.

The model writes no `source` marker on a gate decision: the forgery net refuses one at any
gate (`hooks/pre_tool_use.py:19-40`). So no rule in a skill can make a lead's own row on a
child non-binding. For example, the lead's record of the user's close-out answer binds the
lead's session to the child, until the child completes.

## Decision

1. **The skill.** It lives at `skills/lead/SKILL.md`, with `disable-model-invocation: true`.
   Its body is 3,000 to 4,500 characters, standing rules first (ADR 0041):
   - **never on its own**: start a session or spend without the user's word; merge, tag or
     publish without the user's go; record a go; rule a fork that the executive contract
     escalates; type product code; write in another session's worktree;
   - **start or resume**: find the live lead stream (`streams --open`), or open one
     (`flow-started` with `kind: lead`; or convert one with the `lead-stream` deviation).
     Run `handoff --stream <lead>` first, before the lead's own notes. The session's first
     row on the lead stream binds it;
   - **brief a session**: one worktree and one stream per issue, and a `brief-sent` row. The
     brief carries four rules to the other session:
     1. the brief is its whole context;
     2. every question goes to the lead, never to the user;
     3. a relayed decision goes in as `--actor orchestrator` with `raised_by: user`, never at
        gate `commit` or `publish`;
     4. a design session and a build session are separate sessions on one stream.

     It also carries `report_to`: the lead and the command the brief gives to reach it;
   - **relay**: the consequential forks go to the user in one dialog. The lead rules the
     routine ones. Each is recorded (ADR 0054);
   - **the go and the merge**: pointers to the plugin text that covers them. That is the go
     request on the other stream and its digest (`review/references/record.md`), and the
     close-out (the orchestrator skill's `references/close-out.md`). The project's own
     checks before a merge are project config;
   - **keep the record**: a `next-step` at each report, and the plan as a ref. At each idle
     point the lead suggests a fresh lead session.

   It names no terminal tool.
2. **The resume.** After a `/clear` or a new start, the user types `/shipgate:lead`. The
   status brief prints no new line for a session with no bound lead stream, and the count
   line gets no tag. The text stays byte-identical.
3. **The binding.** `status` keeps choosing the stream a session drives as before
   (`session_stream`). It also binds the live lead stream on which the session has its
   newest binding row, when that stream is not already bound. This covers three cases:
   - a lead that drives a build of its own: the build stream and the lead stream are both
     bound;
   - a lead whose newest row is on a child: the child, and the lead stream beside it;
   - a lead whose newest row is on a child that has since completed: the lead stream alone.

   `status --json` gains `lead_match`. `session_match` keeps its meaning, so the HUD binds
   as before.
4. **What the hook does.** Nothing new. The hook script does not change. The journal decides
   the binding from the session's rows.

## Alternatives considered

- **A brief line for every unbound session while a lead stream is live.** The model would
  see the lead after a `/clear`. But the model cannot start the skill, and each child session
  would read the line at its first start. It costs every session that is no lead one line.
- **The lead render only for a session bound by its newest row.** No new key. But a lead
  that drives a build, or that recorded a close-out answer on a child, would lose its lead
  view.
- **A rule in the skill that makes the lead's rows on a child non-binding.** It needs no
  code. But the only non-binding form is a `source` marker, and the forgery net refuses
  one from the model.
- **A reference of the orchestrator skill, or an agent definition.** The first costs about
  200 characters in every orchestrator load. The second replaces Claude Code's system
  prompt on the main thread. The user chose the user-only skill.

## Consequences

- A session that is no lead pays 0 characters. The skill's description stays out of the
  model's context. The user's `/` menu gains one entry.
- A fresh lead resumes in two steps: the user types `/shipgate:lead`, and the skill prints
  the handoff. The resume depends on the user knowing that the session is a lead. It is
  started on purpose, as before.
- A child session never loads the lead's rules. Its brief carries the four rules it needs.
  No plugin text names them for a child.
- The status brief can print one more bound stream for a lead session. A golden test pins
  the brief of a project with no lead stream.
