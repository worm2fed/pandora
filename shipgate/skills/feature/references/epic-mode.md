# Epic mode — one issue at a time

> Read by `feature` when the work is an epic of child issues: before the first child issue, at
> each round boundary and before a design is queued ahead. Read by `design` before it queues a
> design, commits a queued one or records that a merge invalidated one.

Some work is big enough to be an **epic**: decomposed into child issues (via the
epic-decomposition command the config's **Epic workflow** section names, if any). Do NOT build
the whole epic in one pass. Track the decomposition as a **parent tracking issue with a
task-list checklist of child issues**. Use sub-issues / task lists when the tracker supports
them, and a plain checklist in the epic PRD when it doesn't. **Each child issue is a separate
deliverable**: its own branch, its own MR/PR, its own review. Work them one at a time.

- **Loop, issue by issue.** Take the next child issue. Respect the dependency ordering the
  tracker expresses, e.g. blocked-by links. Run the near-full flow for *that issue*: Workspace
  (branch named for that issue's id) → Route & Map → Explore (as needed) → Implement → Review
  **including its acceptance-criteria check** → its own MR/PR.
- **Pipeline the rounds — don't idle while workers build.** While workers implement issue N,
  the orchestrator's context is free and cheapest to use. Run Route & Map / Explore / Clarify /
  Design for issue **N+1** with the user, so a fully specced design is queued when N lands.
  - Default depth: **1-2 issues ahead**. The config's Epic workflow section may declare a
    `Design-ahead depth` to go deeper.
  - Track queued designs as normal worklogs. Mark them queued, not started.
  - **Staleness rule:** review feedback or a merged MR/PR can change the ground a queued design
    assumed. At each round boundary, re-validate the next queued design against what actually
    merged before you implement it. If the assumptions broke, re-open its design.
- **The stop gates merge-and-build, not design.** Each issue is reviewed and merged
  independently. Report it done and **wait for the go-ahead** before *merging it or starting to
  implement* the next issue. Ask for the go-ahead to start the next issue with
  `AskUserQuestion`, in both autonomy modes; the commit and publish gos below keep their own
  dialog. Don't silently roll implementation from one issue into the next.
  - **"Start the next item" is never a go for this one.** A commit needs the user's commit
    go, and a push or an MR/PR needs the user's publish go: record a `go-requested`, then ask
    with the gate as the header and the gate word as the first option (form: `review`,
    **The user's go**). While a commit go is in force, ask no new one. After a reply that
    is no exact go, record a new `go-requested` and ask one confirming question with the
    same header; the recorder records the click. Never record a go as the user's
    yourself, in any form: a PreToolUse hook and the journal refuse it. Journaled
    projects refuse `mr-opened` unless the newest verdict is an unforced ready one, or
    the publish go is recorded.
  - Design-ahead work on upcoming issues is explicitly allowed (and encouraged) during that
    wait. The gate exists so the user controls what gets built, not to park the orchestrator.
- **Shared vs per-issue artifacts.** The epic-level PRD and design are shared context, written
  once at the epic level. Each *issue* still gets its own worklog Build Plan and its own MR/PR.
  Never collapse several issues into one branch/MR/PR: that breaks separate-deliverable review
  and traceability.
- **Finishing the epic's issues ≠ finishing the epic.** Each issue meets *its* acceptance
  criteria. The epic is done only when its own Definition of Done is met across all of them.
  Tick each child off the tracking checklist as it merges.

## Records of a design queued ahead

Designing ahead in epic mode uses the epic stream. Append `design-queued` {issue, assumes} on
`epic/<slug>` when you park a design for a later child. Append `design-invalidated`
{issue, reason} at the round boundary where a merge breaks what the design assumed. Append
each when it happens, never batched. Carry `issue` on all three events. `status` drains a
queued design by matching that key. So a `design-committed` without it leaves the design
listed as queued forever.
