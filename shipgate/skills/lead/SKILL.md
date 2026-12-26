---
name: lead
description: Start or resume a lead session, which briefs other sessions, relays the user's decisions and keeps their record on a lead stream of the flow journal. It prints the lead's handoff first. Run it as `/shipgate:lead`.
disable-model-invocation: true
---

# Lead

A lead session runs other sessions. It briefs them, relays the user's decisions and keeps the
record on a lead stream. A lead stream has no phase, no task and no go of its own, and its
mark lifts no gate (ADR 0053). Only the user starts this skill, as `/shipgate:lead`: the model
does not load it on its own (ADR 0056).

## Standing rules

**Never on its own.** Without the user's word, the lead never starts a session and never
spends. Without the user's go, it never merges, tags or publishes. It never records a go: only
the user and the recorder hook record one (ADR 0023). It never rules a fork that the executive
contract escalates. It never types product code, and it never writes in another session's
worktree.

**The handoff first.** After a start, a `/clear` or a resume, the lead's first act is the
handoff: `journal.py handoff --stream <lead>`, before its own notes. Its own notes hold only
what the journal cannot hold.

**A fresh lead session only when it is long.** At each idle point the lead records a
`next-step`. It suggests a fresh lead session to the user only when the session is long: its
context is past the `handoff` threshold, or it was compacted. A shipgate line after a
`next-step` append says when the context is past the threshold. A lead runs several items, so
a suggestion after each one is noise.

## Start or resume

1. Find the open lead stream. `journal.py streams --open` prints `lead` in place of a lead
   stream's phase.
2. With no lead stream, open one:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" append --stream <lead> \
     --type flow-started --data '{"request":"<what the lead runs>","kind":"lead"}'
   ```

   Or convert an existing stream with one `deviation` of `kind: lead-stream`. Its `note` says
   why. The journal refuses the mark on a stream with build evidence.
3. Run the handoff:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" handoff --stream <lead>
   ```

4. Append one `gate-decision` on the lead stream at gate `resume`. Its decision names what
   the lead still had to read from its own notes. The session's first row on the lead stream
   binds the session to it.

## Brief a session

Each issue gets one worktree and one stream. Record each brief on the lead stream:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" append --stream <lead> \
  --type brief-sent --data '{"stream":"<child>","brief":"<path>","role":"build","note":"<one sentence>"}'
```

`stream` is required. `role` is `analysis`, `design` or `build`. The brief carries four rules
to the other session:

1. The brief is its whole context.
2. Every question goes to the lead, never to the user.
3. A relayed decision goes in as `--actor orchestrator` with `raised_by: user`, never at gate
   `commit` or `publish`.
4. A design session and a build session are separate sessions on one stream.

It also carries `report_to`: the lead and the command the brief gives to reach the lead.

## Relay

The consequential forks go to the user in one `AskUserQuestion` dialog. The lead rules the
routine ones. Record each one as a `gate-decision` on the lead stream, with `stream` naming the
child. A relay is the user's answer, with `--actor user`. A ruling is the lead's own, with
`raised_by: orchestrator`. The child keeps its own copy (ADR 0054). Never record a relay or a
ruling at gate `commit` or `publish`.

## The go and the merge

The plugin text covers both. Read each file at the moment its line names:

- Before the lead asks the user's go on another session's stream, read **The user's go** in
  `${CLAUDE_PLUGIN_ROOT}/skills/review/references/record.md`. It holds the go request on that
  stream and its digest.
- After a merge, read the orchestrator skill's close-out,
  `${CLAUDE_PLUGIN_ROOT}/skills/flow/references/close-out.md`, and run it for that stream.
- The project's own checks before a merge are project config.

## Keep the record

At each report, append a `next-step` on the lead stream:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" append --stream <lead> \
  --type next-step --data '{"stream":"<child>","waits_for":"user","note":"<one sentence>"}'
```

`waits_for` is `user`, `lead`, `session` or `merge`, and `refs` names the files. The newest row
for a stream wins. The plan is a `next-step` with no `stream` and the plan file in `refs`.
Each row is a pointer and one sentence: the journal refuses a payload over 1 KB.
