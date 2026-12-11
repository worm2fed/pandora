---
type: adr
title: "0055. A lead stream renders as a lead, computed from its children"
created: 2026-12-09
updated: 2026-12-09
tags:
  - adr
  - shipgate
  - journal
status: accepted
date: 2026-12-09
issue: "#138 (https://github.com/worm2fed/pandora/issues/138)"
related:
  - ../prd/lead-stream.md
  - ./0053-a-lead-stream-is-marked-when-it-opens-and-lifts-no-gate.md
  - ./0054-a-lead-records-its-briefs-and-next-steps-as-events.md
  - ./0021-the-handoff-brief-is-computed-not-written.md
  - ./0024-the-status-brief-prints-the-bound-streams-and-a-count.md
  - ./0009-the-journal-computes-the-hud-position.md
---

# 0055. A lead stream renders as a lead, computed from its children

> `handoff --stream <lead>` prints a lead handoff, computed from the lead's children and its own
> rows. The status brief, `position`, `digest` and `streams --open` print a lead stream as a
> lead. No phase, task, worklog or build rule shows on it. The JSON keys the HUD reads keep
> their meaning.

The lead ruled this on 2026-12-09, open to the user's veto (stream
`feat/138-lead-in-journal`, seq 6653 and 6655).

## Context

Today `handoff` for the lead's stream prints the wrong things:

- a role that routes a build ("Run /shipgate to resume");
- a phase of `explore → next: clarify`;
- a child's worklog and 5 ADRs to open;
- "0/50 tasks" and a ticked-box gate;
- a publish authorization from a stray row;
- the build rule "Commit only when the user asks".

Only the last 5 decisions, `report to` and the config sections are true for a lead. The
status brief, `position`, `digest` and the HUD print the same build view.

The journal can compute most of what the lead keeps by hand. For each of 32 children it has
the phase, the last event and its age, the open go request, the last verdict and its round,
the PR, and whether the child is done or suspended. A prototype printed them in 32 lines and
3,654 characters. At most 5 children were open at one time. The handoff brief is computed
and never written (ADR 0021), and a lead's handoff follows the same rule.

## Decision

1. **The lead handoff.** For a lead stream, `handoff --stream <lead>` prints these sections
   in this order:
   1. the header and its provenance, as today;
   2. `role`: "the lead of N sessions on this project. The user resumes a lead with
      `/shipgate:lead`", then `request` and `report to`;
   3. **waiting on the user**: each child with an open go request (gate and seq), and each
      child whose newest `next-step` waits for `user`;
   4. **waiting on the lead**, each child that:
      - has a `ready` verdict and no go request after it;
      - has a `design-committed` newer than the lead's newest row that names it;
      - has a newest `next-step` that waits for `lead`;
      - has a last row newer than every lead row that names it, with no `next-step` since;
   5. **open children**: one line each, newest first. A line holds the stream, the phase,
      the last event and its age in days, the last verdict and round, the open go request,
      the PR, the newest `next-step` (`waits_for` and its note) and the brief's path;
   6. **done and suspended children**: at most 5 lines, newest first, then a count;
   7. **the plan**: the newest `next-step` with no `stream`, with its refs;
   8. **decisions**: the lead stream's last 10 gate decisions, each with its seq and its
      `stream`. A relay is marked as the user's;
   9. **rules that bind**: the repo's CLAUDE.md files, the config's Autonomy and
      Security-sensitive areas sections, and "the lead's rules: the user starts
      `/shipgate:lead`". It prints no build rule.

   `handoff --json` prints the same document with `kind: lead`.
2. **The bound.** Every line is at most 160 characters (`BRIEF_LINE_CHARS`). Open children
   print in full, done and suspended children print at most 5, and decisions print at most
   10. With 30 open children, the handoff is about 60 lines and under 8 KB.
3. **The status brief.** A bound lead stream prints:
   - its header, marked `· lead`;
   - one line of child counts (open, waiting on the user, waiting on the lead, suspended,
     done);
   - the last event;
   - the last `BRIEF_DECISION_LIMIT` decisions;
   - one last line, which names `journal.py handoff --stream=<lead>` and says that the user
     starts `/shipgate:lead`.

   It prints no phase, task or verify line. A work stream prints as before, byte for byte.
4. **`position`.** A lead stream prints `kind: lead` and no phases, worklog, PRD, ADRs,
   tasks, verdict or publish line. `position --json` gains `kind` (`lead` or `work`) for
   every stream. Its other keys keep their meaning on every stream, `publish` and `go`
   included. The HUD publish gate reads `publish` for a push from a branch with no stream,
   and its change waits for v2 with the reply-hook rule.
5. **`digest`.** For a lead stream it prints one line: "a lead stream has no go digest;
   each child has its own". It exits 0.
6. **`streams --open`.** It prints `lead` in place of a lead stream's phase.
7. **Where it is computed.** A new module, `scripts/_journal/lead.py`, sits after `fold` and
   before `status` in the layer order (ADR 0027). It computes a lead stream's children and
   one summary per child from the folded streams. `status` imports it for the bound lead
   render, and `handoff` imports it for the lead handoff. The rule that closes a go request
   moves from `scripts/_journal/reply.py` to `approval.py`, so `lead.py` and `reply.py` share it. `lead.py`
   imports at top level only what an earlier module already imports.

## Alternatives considered

- **A command of its own, `journal.py lead`.** Its name would be clear. But the brief, the
  skills and the user already know `handoff --stream`. A second command would split one
  question between two entry points.
- **The lead view in the HUD in v1.** The user would see it at once. But it is a second
  plugin's release. The lead ruled that it waits, and the HUD shows a lead stream with no
  phase and no tasks in the meantime.
- **`position --json` with `publish` held on a lead stream.** It would be honest, since a
  lead stream has nothing to publish. But the HUD publish gate falls back to the bound
  stream's `publish` for a push from `main`. Today the stray row authorizes such a push. A
  change here would hold it, so it is a gate change in another plugin, and it waits for v2.
- **Children as a free list in the lead's notes.** It costs no code. But it is the
  hand-kept state that this change removes.

## Consequences

- A fresh lead reads its position from one command. Its notes keep only what the journal
  cannot hold: the project's standing practice, the user's preferences, lessons and the
  brief texts.
- `status --json` and `position --json` gain keys. The HUD contract fixture is regenerated
  in the same change.
- `lead.py` is one more module that every `journal.py` call imports. Its start-time cost is
  measured as an A/B of two copies of the plugin (root `CLAUDE.md`).
- A child that the lead never named and that the fallback does not reach is missing from
  the handoff. The lead's `brief-sent` row is the fix (ADR 0054).
