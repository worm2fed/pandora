---
type: adr
title: "0049. A retro reads other journals by path, as counts only"
created: 2026-12-08
updated: 2026-12-08
tags:
  - adr
  - shipgate
  - journal
  - privacy
status: accepted
date: 2026-12-08
issue: "#35 (https://github.com/worm2fed/pandora/issues/35); tracked in #37"
related: ["../prd/retro.md", "0046-the-artifact-graph-is-built-per-call-and-never-stored.md", "0048-the-retro-counts-in-a-command-and-proposes-in-a-user-only-skill.md"]
---

# 0049. A retro reads other journals by path, as counts only

> `journal.py retro` reads the project's journal as J1 and each `--journal PATH` as J2, J3 in
> the order given, read-only. For every journal, J1 included, the output holds counts, labels,
> dates, the command's own words and the names the plugin itself defines. It holds no path,
> stream name, session id, actor label or row text. It reads no transcript.

The user decided the scope on 2026-12-08 (fork 2). Counts only for J1 too is an executive
decision of the design, open to the user's veto.

## Context

- 5 of the 17 decisions of 2026-12-07 rested on production counts: #34, #42, #58, #106 and
  the observed gate. A replay of the audit of 2026-11-15 on this repository's journal alone
  misses #22 (forced `mr-opened` events) and #31 (idle streams): both were only in
  production journals.
- The lead's scripts already set a privacy rule, and the lead used it on three production
  journals: read-only, streams as labels, counts only.
- The counts went into public issue comments (#35's comment of 2026-12-07 holds a table of
  them). This repository is public.
- A read-only open is not trivial. `mode=ro` fails on the SQLite that macOS ships when a WAL
  journal has no `-shm` file, and other builds can leave an empty `-wal` and a `-shm` file.
  `_links_open_ro` in `links.py` handles both: `mode=ro`, then `immutable=1`. `links.py` is
  experimental, and the gate review of 2026-12-22 may remove its commands.
- The transcripts hold the user's own words. A count of repeated asks needs those words in a
  model's context, so that text leaves the machine and enters another project's session.

## Decision

1. **Several journals.** `--journal PATH` adds a journal. Each prints as its own block with
   the same sections. There is no sum across journals.
2. **Counts only, for every journal.** No path, stream name, session id, actor label or row
   text in the text or the JSON output. A deviation `kind` is free text, so only the kinds the
   plugin itself names print (ADR 0047); every other kind counts as one number of distinct
   kinds and one number of rows, as the gate review's script counted them. An error names
   the journal's label and the reason, not its path.
3. **Read-only.** Each journal opens with `mode=ro` and falls back to `immutable=1`. The
   command never opens a journal for writing and never writes to one. The read-only open
   moves from `links.py` into `store.py`, and `links.py` calls it there.
4. **No transcripts in v1.** Measure 4 of #37's definition of done (the maximum context of a
   flow session) comes from the journal once #85's hook records it. The command gains that
   section then.

## Alternatives considered

- **The project's journal only.** Simpler, and no other project's data is read. It does not
  replace the scripts: 5 of 17 decisions needed production counts.
- **Stream names for J1.** The project's own names are not a leak inside the project, and a
  "streams to close" proposal would name them. But the output goes into public comments, and
  one rule for every journal is one test. `sweep` already names the dormant streams of the
  project.
- **A sum across journals.** It hides the journal that differs: on 2026-12-07 the observed
  share was 29% in one production journal and 86% here, and the trigger of 2026-12-22 reads
  each journal apart.
- **The transcripts' token counts now.** It gives measure 4 today. But the transcript format
  is not a documented contract of Claude Code, and #85 puts the measure in the journal.

## Consequences

- One command run replaces a script per journal. The output is safe to paste into a public
  issue.
- The no-leak rule is a test: fixture journals with unique marker strings in every field,
  and 0 markers in the output.
- The read-only open has one home, `store.py`. The retro does not break if `links.py` goes.
- A proposal of the skill that needs a stream's name (streams to close) points to `sweep`,
  which runs on the project's own journal.
- Repeated asks and corrections stay unmeasured until a later decision on the transcripts.
