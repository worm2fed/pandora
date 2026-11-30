---
type: worklog
title: "Worklog: The Workflow scripts are passed as a scratchpad copy"
created: 2026-11-30
updated: 2026-11-30
tags:
  - worklog
  - shipgate
status: built
prd: "./workflow-script-copy.md"
issue: "#98 (shipgate); reopens ADR 0043; tracked in #37"
related:
  - "../adr/0043-the-workflow-scripts-are-passed-by-path.md"
  - "../adr/0045-the-workflow-scripts-are-passed-as-a-scratchpad-copy.md"
  - "./skill-diet.md"
---

# Worklog: The Workflow scripts are passed as a scratchpad copy

> Design + build plan companion to `./workflow-script-copy.md`. The design session ran the
> checks below as evidence, not as verify-runs. The build followed on 0.45.0 as 0.46.0.

---

# Evidence

## The 0 USD checks (2026-11-30, Claude Code 2.1.332, Opus 5.5)

Paths are written in generic form. `<scratchpad>` is the session's scratchpad directory, as
the session's system prompt names it. On the check's machine it has the form
`/private/tmp/claude-<uid>/<cwd-slug>/<session-id>/scratchpad`. `<plugin-root>` is the plugin
directory that the session loaded the skills from. The working directory was a worktree of
this repository, and the session read neither script before the checks.

### Check 1: a copy in the scratchpad

Setup: one Bash `cp` per script, from `<plugin-root>/skills/review/references/` and
`<plugin-root>/skills/feature/references/` into `<scratchpad>/`. No Read of either file.

Calls:

```
Workflow({scriptPath: "<scratchpad>/review-workflow.js", args: {}})
Workflow({scriptPath: "<scratchpad>/explore-workflow.js", args: {}})
```

Result: the tool accepted both paths. It printed `Workflow launched in background` and
`Script file: <scratchpad>/review-workflow.js` (the same path it was given). Then each task
failed on the script's own first check:

```
Error: review-workflow: args.model is required — Workflow agents otherwise inherit the session model
    at <anonymous> (workflow.js:95:9)
Error: explore-workflow: args.model is required — Workflow agents otherwise inherit the session model
    at <anonymous> (workflow.js:42:9)
```

Both tasks report `agent_count 0`, `subagent_tokens 0`, `tool_uses 0`, and 13 ms and 10 ms.

Reading: **yes**. The tool loads a script from the scratchpad. The script runs and throws on
its first required argument (`model`, which comes before `finderBrief` and `brief`), so no
agent starts and the check costs 0 USD. The path the tool reports as the script file is the
copy itself, so a re-run in the same session passes the same path.

### Check 2: a copy in a fresh temporary directory

Setup: `mktemp -d` made a directory under `$TMPDIR`, outside the scratchpad and outside the
working tree. One `cp` per script into it.

Calls:

```
Workflow({scriptPath: "$TMPDIR/tmp.XXXXXXXXXX/review-workflow.js", args: {}})
Workflow({scriptPath: "$TMPDIR/tmp.XXXXXXXXXX/explore-workflow.js", args: {}})
```

Result: the tool refused both before the script ran:

```
scriptPath must be a script path this tool returned, or a file you can already read (the
working directory or a directory you have added): <path>
A session that cannot call Read cannot load any scriptPath. Pass the whole script inline
through Workflow's `script` input instead.
```

Reading: **the scratchpad is special**. The tool counts the scratchpad as a directory the
session may read. Another readable path on the same disk does not count. So the copy must go
into the scratchpad, and no other temporary directory is a fallback.

### Check 3: the installed plugin's own file

Calls (three):

```
Workflow({scriptPath: "<plugin-root>/skills/review/references/review-workflow.js", args: {}})
Workflow({scriptPath: "<plugin-root>/skills/feature/references/explore-workflow.js", args: {}})
Workflow({scriptPath: "<config-dir>/plugins/cache/<marketplace>/shipgate/<version>/skills/review/references/review-workflow.js", args: {}})
```

The first two name the plugin root of a `directory` marketplace source (a local checkout).
The third names a user-scope install in the plugin cache.

Result: the same refusal text as check 2, three times.

Reading: **ADR 0043's refusal still holds on 2.1.332**, for a directory source and for a
cached install.

### Check 4: how a skill names the scratchpad

`env` in the session's Bash:

- No variable holds the scratchpad path.
- `CLAUDE_PLUGIN_ROOT` is not set in Bash. Claude Code puts the plugin root into a skill's
  text when it loads the skill. A reference file that the model reads with Read gets no such
  substitution; the model takes the root from the skill's base directory.
- `CLAUDE_CODE_SESSION_ID` is set. `CLAUDE_CODE_CHILD_NOTES_DIR` names a sibling of the
  scratchpad (`<session-dir>/started`). It is set because a lead session started this one
  (`CLAUDE_CODE_CHILD_SESSION` is set), and no document names it.
- `TMPDIR` names the per-user system temporary directory, which check 2 shows the tool
  refuses.

The root of the scratchpad path and the rule that makes `<cwd-slug>` are not documented, so a
skill cannot build the path. The only portable source is the environment section of the
session's system prompt, which has the line `Scratchpad directory: <path>`.

A skill sentence therefore points the model at that line: copy the script with one Bash `cp`
into "the scratchpad directory that your session's environment names", and pass that path.
On a surface whose system prompt names no scratchpad directory, the model has no path. The
skill then passes the full text as `script`, as today, and records a `deviation`. This session
did not check which surfaces (desktop app, web, the Agent SDK, `claude -p`) name a scratchpad:
each needs a session on that surface.

## The saving, measured from saved transcripts

Source: the saved transcripts of this repository's sessions, 2026-11-02 to 2026-11-30. For each
Workflow call: the `output_tokens` of the assistant message that holds the call, and the
seconds from the previous user entry to that message. In this repository the scripts are in the
working tree, so its sessions could pass `scriptPath` at the repository's own file; those are
the path rows. Calls under 1,000 output tokens (the checks above) are left out.

| Call | Model | n | Median output tokens (min-max) | Median script characters | Median seconds |
|---|---|---|---|---|---|
| review, inline `script` | Opus 5.5 | 16 | 12,926 (10,764-18,941) | 20,261 | 84 |
| review, `scriptPath` | Opus 5.5 | 25 | 3,183 (1,773-7,001) | 0 | 21 |
| review, inline `script` | Fable 5.1 | 2 | 12,556 (12,351-12,762) | 21,642 | 112 |
| review, `scriptPath` | Fable 5.2 | 3 | 4,330 (2,854-4,758) | 0 | 38 |
| explore, inline `script` | Opus 5.5 | 4 | 4,961 (4,208-6,594) | 5,007 | 40 |
| explore, `scriptPath` | Opus 5.5 | 1 | 2,582 | 0 | 23 |
| explore, inline `script` | Fable 5.1 / 5.2 | 3 | 4,886 (4,811-7,876) | 5,007 | 52-72 |

Reading:

- Review on Opus 5.5: the inline text costs about 9,700 output tokens more per call (the
  median difference) and starts the review about 63 seconds later. Those calls carried a
  script of about 20,000 characters. Today's `review-workflow.js` is 30,737 characters. The
  three inline calls of a 27,029-30,737 character script (2026-11-29) wrote 13,723-15,764
  output tokens, so the difference is now about 10,500-12,600.
- Explore on Opus 5.5: about 2,400 output tokens and 17 seconds per call (one path sample).
- The input side: the Read result of the script (25,384-33,693 characters for review, 5,523
  for explore) and the `script` input of the call both stay in the context for the rest of the
  session. Every later turn reads them again from the cache, and they count toward
  compaction. The copy puts neither into the context.
- Per flow that runs both fans on Opus 5.5: about 12,900-15,000 output tokens and 80 seconds,
  plus the script text twice in the context. ADR 0043's 7,000 + 7,000 tokens is out of date,
  because the review script has grown from 23,076 to 30,737 characters.
- The Fable rows are too few to compare Fable inline with Fable path; they show the same
  order of size.

---

# Design

## Approach

ADR 0045, decided on 2026-11-30 (stream seq 4987-4991). Two reference files change at the
sentence level. Neither script changes, and neither `SKILL.md`. The core trade-off: one Bash
`cp` per fan, a security-sensitive write into the session's scratchpad, buys back about
12,900-15,000 output tokens and 80 seconds per flow on Opus 5.5 (Evidence).

## Architecture

- `skills/review/references/workflow-path.md`: the two bullets at lines 11-14 (on 0.44.0),
  "Read `${CLAUDE_PLUGIN_ROOT}/skills/review/references/review-workflow.js`." and "Call
  `Workflow` with its full text as `script` ...", become three bullets: copy, call, fallback.
- `skills/feature/references/explore-workflow.md`: the bullet at lines 9-11 ("Read ... and
  pass its full text as `script`. Bundled files are outside the working directory ...")
  becomes the same three bullets. In the last paragraph, "or the call is refused" becomes "or
  the user refuses the call", so a refused path does not read as that case.
- The pointers `review/SKILL.md:230` and `feature/SKILL.md:224` stay unchanged.
- #87 D4 edits one other sentence of `workflow-path.md` (lines 67-68 on 0.44.0, the
  confidence-floor sentence of the return paragraph). The two changes share no sentence.
  Shared files: `test_prose.py`, the CHANGELOG and the version files.

## Data flow

```
fan → cp "<plugin-root>/skills/<skill>/references/<script>.js" "<scratchpad>/shipgate-<script>.js"
    → Workflow({scriptPath: "<scratchpad>/shipgate-<script>.js", args})
    → task notification → the return, as today
re-run in the same session → scriptPath: the path the tool result names
no scratchpad line | cp fails or is denied | path refused
    → Read the script → Workflow({script: <full text>, args}) → deviation workflow-script-inline
Workflow unavailable | the user refuses the call
    → the agents fan → deviation, as today
```

## API / contract changes

- No script change. No journal vocabulary change: `deviation.kind` is a free string, and
  `workflow-script-inline` is a new value of it.
- On a user's machine, each fan now runs one Bash `cp` into the session's scratchpad. The
  CHANGELOG entry and the PR body name this. In the default permission mode the `cp` asks
  for permission once per fan, because it reads the plugin's file outside the project (T031).

## Draft sentences

The build may reword them; the prose pins follow the final words. Review:

```
- Copy the script; do not Read it. Run one Bash `cp` of
  `${CLAUDE_PLUGIN_ROOT}/skills/review/references/review-workflow.js` into the scratchpad
  directory that your session's environment names, as `shipgate-review-workflow.js`.
  `CLAUDE_PLUGIN_ROOT` is not set in Bash: write the plugin root as an absolute path, the
  part before `skills/` in the path you read this file from. Quote both paths.
- Call `Workflow` with that copy as `scriptPath`, and with `args` (below). The tool accepts a
  file in the scratchpad. It refuses a bundled plugin file and any other temporary directory.
  On a re-run in the same session, pass the path the tool result names.
- If your environment names no scratchpad directory, the `cp` fails or is denied, or the tool
  refuses the path: Read the script, pass its full text as `script`, and record a `deviation`
  (journaled projects) with `kind: workflow-script-inline` and the reason in `note`.
```

Explore: the same three bullets with `skills/feature/references/explore-workflow.js` and
`shipgate-explore-workflow.js`. The full path keeps the moved-section anchor of
`test_prose.py` (`MOVED_SECTIONS`).

## Reference implementation

The re-run sentence of `workflow-path.md` (a path the tool returned, passed as `scriptPath`)
and check 1 of the Evidence section. The 0 USD check itself is the model for T012: both scripts
throw on their `model` check before any `agent()` call.

## CLAUDE.md / impact-map compliance

- Primary home: `shipgate/skills` (two references). No hook changes. shipgate only.
- Version: shipgate 0.46.0 in `shipgate/.claude-plugin/plugin.json` and
  `.claude-plugin/marketplace.json`, in the same change; the tag `shipgate--v0.46.0` after the
  merge.
- Security-sensitive area "anything that reads or writes outside the plugin's own directory":
  yes. The review runs the security pass with ADR 0045's six checks, and `/security-review`
  runs on the commit.
- Extra escalation "changes what an already-installed plugin does on someone else's machine":
  yes, at the publish gate.
- Public repo: the Evidence uses generic paths only. Grep the diff before each report.
- Schema, data, feature flag: n/a.

---

# Build Plan

The build starts after #87 D4 merges. Tasks are ordered by dependency. `[P]` = independent of
its siblings. Tests are tasks.

## Setup / foundations
- [x] T001 — Rebase the branch on `main` after #87 D4 merges (shipgate 0.45.0) — file(s): none — done when: `main` shows D4's merge, the branch is rebased on it, and `python3 -m unittest discover -s shipgate/tests` passes.

## Feature
- [x] T010 — Prose pins for the review path: the copy bullet (`cp`, the scratchpad, `shipgate-review-workflow.js`, no Read, `CLAUDE_PLUGIN_ROOT` not set in Bash), the call bullet (`scriptPath`, the re-run path) and the fallback bullet (`script`, `deviation`, `workflow-script-inline`); "full text as `script`" only in the fallback bullet — file(s): `shipgate/tests/test_prose.py` — done when: the pins fail against the 0.45.0 text.
- [x] T011 — Prose pins for the explore path: the same three bullets for `shipgate-explore-workflow.js`, the anchor `skills/feature/references/explore-workflow.js` kept, and "the user refuses the call" in the last paragraph — file(s): `shipgate/tests/test_prose.py` — done when: the pins fail against the 0.45.0 text.
- [x] T012 [P] — Script pin: both scripts throw on empty `args` before any `agent()` call — file(s): `shipgate/tests/test_workflow_scripts.py` — done when: it passes on today's scripts and fails on an uncommitted probe copy whose `model` check moves after the first `agent()`.
- [x] T020 — Rewrite the review bullets (FR-001, FR-003, FR-004, FR-005) — file(s): `shipgate/skills/review/references/workflow-path.md` — done when: T010 passes.
- [x] T021 — Rewrite the explore bullet and the refusal clause (FR-002 to FR-006) — file(s): `shipgate/skills/feature/references/explore-workflow.md` — done when: T011 passes and the moved-section test still passes.

## Polish
- [x] T030 — Version 0.46.0 and the CHANGELOG entry, which names the new Bash `cp` per fan on the user's machine and the inline fallback — file(s): `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `shipgate/CHANGELOG.md` — done when: both versions read 0.46.0 and the full suite passes.
- [x] T031 — The `cp` in the default permission mode: observe it once if a session in that mode is at hand (a nested interactive session runs a model turn, so ask before), else record that the first real flow checks it — file(s): `shipgate/docs/prd/workflow-script-copy.worklog.md` — done when: the worklog records the result or the deferral (SC-004).

## After the release (not build tasks)
- The review phase: the security pass with ADR 0045's six checks; `/security-review` on the
  commit (SC-003). The PR body names the change to what an installed plugin does (SC-004).
- SC-002: the 0 USD transcript measurement of the first real flows, by the method of the
  Evidence section: Opus after the release, Fable after 2026-12-03 23:00 Europe/Lisbon. The
  result goes in this worklog.

## Traceability
- FR-001 → T010, T020
- FR-002 → T011, T021
- FR-003, FR-004, FR-005 → T010, T011, T020, T021
- FR-006 → T011, T021
- FR-007 → T020, T021, the review's security pass
- FR-008 → T010, T011, T012
- SC-001 → T010, T011, T012
- SC-002 → after the release
- SC-003 → the review phase
- SC-004 → T031, the publish gate

## Deviations & notes (filled during implementation)

- T001: the lead fast-forwarded the branch to `main` at shipgate 0.45.0 (#87 D4 merged), so no rebase ran. The anchors the design names are unchanged: `workflow-path.md` lines 11-14 and `explore-workflow.md` lines 9-11. The base suite passed in three runs: 955 tests (1 skipped), 1,190 tests, 739 tests (1 skipped).
- T010/T011: the new pins (`TestWorkflowScriptCopy`, 4 tests) failed against the 0.45.0 text: 7 failing subtests. T012: the `EmptyArgs` pin passed on today's scripts and failed on both probe copies in the scratchpad, where an `agent()` call runs before the `model` check (2 failures). The probe copies stayed out of the repo.
- T020/T021: the sentences are the design's drafts, unchanged. The explore call bullet says "`args` (below)", as the review bullet does; the `args` bullet follows it.
- T031 (SC-004): observed on 2026-11-30, Claude Code 2.1.332. One nested interactive session ran on Opus 5.5 in `--permission-mode default`, with `--setting-sources project` (no user allow rule and no user hook), in an empty project directory under a Python pty. The prompt asked only for the copy step of the new review sentence, with `<plugin-root>` a checkout outside the project. The model ran one Bash `cp` of `"<plugin-root>/skills/review/references/review-workflow.js"` to `"<scratchpad>/shipgate-review-workflow.js"`, both paths quoted, with no Read. **The `cp` asks the user.** The prompt text:

  ```
  Bash command
  Copy review workflow script into scratchpad
  cp "<plugin-root>/skills/review/references/review-workflow.js" "<scratchpad>/shipgate-review-workflow.js"
  Do you want to proceed?
  ❯ 1. Yes
    2. Yes, and always allow access to <plugin-root>/skills/review/references from this project
    3. Yes, and switch to auto mode · auto mode handles these prompts for you
    4. No
  Esc to cancel · Tab to amend
  ```

  Reading: option 2 names the source directory, not the scratchpad, so the read of the plugin file outside the project is what asks. Option 2 stores the rule per project and per `references` directory: the rule names the path of that directory. An installed plugin's path carries its version, so the rule likely ends at the next update; not checked. The probe pressed Esc, so nothing was copied ("Did not run 1 call"). It cost one short Opus turn. The probe did not check a plugin installed in the plugin cache, or a user with allow rules.

## Review round 1

The review Workflow ran 4 lenses (correctness, conventions+design, simplicity+security, shape) on the working tree: 31 findings, 27 after dedupe, 9 survivors, 18 below the floor of 60, 0 refuters (no BLOCKER or HIGH). The fan passed its script as a scratchpad copy, the change's own path. The briefed security reviewer read 11 of 11 changed files: all six checks of ADR 0045 pass, no finding.

- F1 LOW `adr/0045-the-workflow-scripts-are-passed-as-a-scratchpad-copy.md:66` — the ADR said a count by kind measures surfaces with no scratchpad, but the kind covers four causes; it now says the count is of fallbacks and `note` names the cause (shape lens rated it MEDIUM; it changes no behaviour).
- F2 LOW `prd/workflow-script-copy.worklog.md:211` — the API section still said the permission prompt is not checked; it now states T031's result.
- F3 LOW `prd/workflow-script-copy.worklog.md:9` — the worklog status and intro said design only; status is `built` and the intro names the build.
- F4 LOW `prd/workflow-script-copy.worklog.md:12` — the `related` list lacked ADR 0045; added.
- F5 LOW `shipgate/CHANGELOG.md:12` — T031's reading claimed one prompt per project after "always allow"; the rule names a path that carries the plugin version, so the reading now says it likely ends at the next update, not checked.
- F6 LOW `tests/test_prose.py:1666` — the agents-fan pin passed on the old review text, against SC-001; it now pins only the explore sentence, which fails on 0.45.0.
- F7 LOW `adr/0045-the-workflow-scripts-are-passed-as-a-scratchpad-copy.md:?` — check 1 forbade `/tmp`, where the scratchpad lives on macOS; it now forbids any other directory under `$TMPDIR` or `/tmp`.
- F8 LOW `references/workflow-path.md:19` — promoted from below the floor (55): a denied `cp` stops the turn for the user, as T031's screen shows ("Interrupted · What should Claude do instead?"); the CHANGELOG and ADR 0045 now say the fallback runs when the session goes on.
- F9 LOW `shipgate/CHANGELOG.md:15` — promoted (45): "Skills no longer Read the script" ignored the fallback; it now says they read it only there.
- F10 LOW `adr/0043-the-workflow-scripts-are-passed-by-path.md:13` — promoted (50): ADR 0043 gained a pointer to 0045 but its `related` list did not; added.

### Rejected findings

- `_journal/digest.py:50` (MEDIUM 60): deferred, not rejected; a `workflow-script-inline` deviation shows in the publish digest's Deviations part. Making it a bookkeeping kind is a journal script change outside #98's scope; the lead decides whether the user should see the fallback there.
- `tests/test_prose.py:1621` (LOW 70): `WORKFLOW_COPIES` repeats the skill segment of its key; a mismatch makes the pinned path absent from the text, so the test fails loudly, never silently.
- `references/workflow-path.md:13` (MEDIUM 55): "the scratchpad directory that your session's environment names" read as an environment variable; T031 and this review's own copy took the system prompt's line on the first try, and with no such variable the text leads to the fallback, not to another path.
- `references/workflow-path.md:18` (LOW 45): after an inline fallback a re-run passes the path the tool result names, which the tool also returns for inline text; no extra cost.
- `references/workflow-path.md:14` (LOW 40): "the part before `skills/`" with a second `skills/` in the root; a wrong root names no file, so the `cp` fails and the fallback runs.
- `skills/setup/SKILL.md:85` (LOW 35): setup does not name the per-fan prompt; out of scope, and the CHANGELOG names it.
- `adr/0045-the-workflow-scripts-are-passed-as-a-scratchpad-copy.md:86` (LOW 20): "Europe/Lisbon" is already on `main` in another worklog; not a new leak.

## Review round 2

The orchestrator re-reviewed the fix diff alone: wording in 5 docs and one test, no change to a skill sentence. Each round 1 finding is closed at its location: F1 and F7 in ADR 0045 Decision points 3 and 4.1, F2 to F5 in this worklog, F6 in `TestWorkflowScriptCopy`, F8 and F9 in the CHANGELOG and ADR 0045 Consequences, F10 in ADR 0043's front matter. F6's new pin fails on the 0.45.0 explore text, which says "or the call is refused". The full suite passed in three runs: 955 tests (1 skipped), 1,190 tests, 744 tests (1 skipped). No new finding.

## What changed

- With a `workflow` orchestration setting, the review and explore fans copy their script into the session's scratchpad with one Bash `cp` and pass the copy as `scriptPath`, so the model no longer writes the script out: about 12,900-15,000 output tokens and 80 seconds less per flow on Opus 5.5.
- In the default permission mode that `cp` asks the user once per fan; the prompt offers to always allow the plugin's `references` directory for the project.
- When the session names no scratchpad, the `cp` fails or is denied, or the tool refuses the path, the fan passes the inline script as before and records a `workflow-script-inline` deviation.
