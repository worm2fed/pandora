---
type: adr
title: "0050. A retro records no event, and its trend is a recount"
created: 2026-12-08
updated: 2026-12-08
tags:
  - adr
  - shipgate
  - journal
status: accepted
date: 2026-12-08
issue: "#35 (https://github.com/worm2fed/pandora/issues/35); tracked in #37"
related: ["../prd/retro.md", "0048-the-retro-counts-in-a-command-and-proposes-in-a-user-only-skill.md", "0049-a-retro-reads-other-journals-by-path-as-counts-only.md"]
---

# 0050. A retro records no event, and its trend is a recount

> A retro appends nothing. Beside each count it prints the same count over the previous
> window of the same length, recounted from the journal's rows. #35's `retro-done` event is
> not built.

The lead ruled this on 2026-12-08 (fork 4), open to the user's veto.

## Context

- #35 proposed a `retro-done` event with the counts, so that the next retro shows the
  trend.
- The journal is append-only, and each row carries the time it was written. A count over a
  closed window reads the same rows every time. A replay on 2026-12-08 reproduced the counts
  of the gate review of 2026-12-07 and of the audit of 2026-11-15 from the rows, within the
  rows written later on 2026-12-07.
- No event records the plugin version. `meta.plugin_version` holds the newest one only. The
  gate review used release bands from hard-coded merge times for that reason.
- The decisions of a retro already have homes: `gate-decision` rows on the analysis
  stream, and a comment on the issue.
- With several journals, a stored event could hold another project's counts in this
  project's journal. ADR 0049 keeps every other journal read-only.

## Decision

1. **No new event type.** The command and the skill append nothing.
2. **The trend is a recount.** Each count of a window reads only the rows written before the
   window's end, and the command prints the previous window beside it.
3. **A definition change is visible.** When a release changes how a count is computed, a
   recount of an old window changes too. The CHANGELOG entry of that release says so.

## Alternatives considered

- **`retro-done` with the counts** on the tool's own stream `shipgate`, the project's counts
  only. It keeps what a past retro saw under the definition of its time, and it could hold
  the plugin version for release bands. It adds a vocabulary type, its shape and tests, and
  a second source for numbers that the rows already give.
- **`retro-done` with a pointer only** (the window and the plugin version). It gives release
  bands later. No decision of 2026-12-07 needed a band that a date window could not give.

## Consequences

- No vocabulary, shape or `append` change. The Stop gate and the hooks are not touched.
- A trend over more than two windows is two or more calls with other dates.
- Release bands stay out. If a later retro needs them, a pointer event is the smallest way
  to add them.
