---
type: worklog
title: "Worklog: A readable changelog"
created: 2026-12-25
updated: 2026-12-25
tags:
  - worklog
  - shipgate
  - shipgate-hud
  - docs
status: review
issue: "#59 (https://github.com/worm2fed/pandora/issues/59); tracked in #37"
prd: "./readable-changelog.md"
related:
  - ../adr/0057-the-changelog-is-written-for-a-person-who-upgrades.md
  - ./commit-go-scope.md
---

# Worklog: A readable changelog

> Design + build plan companion to `./readable-changelog.md`.

---

## What changed

- Each release of shipgate and shipgate-hud has one heading with its date, so you can list the versions and link to one.
- An entry says first what you must do, then what changed, in at most 12 short bullets.
- The old long text is one link away: the file at its tag. Every upgrade fact of it is in the new text.
- A test checks the form of both files, and the root `CLAUDE.md` states it for the next release.
- No plugin changes its behaviour: no new version, no new entry and no tag.

# Design

## Approach

Rewrite both files in one pass to one strict form. A committed test holds the form. A one-time
check proves that no upgrade fact is lost. The check reads the old text from git
(`git show 866e8e6:<plugin>/CHANGELOG.md`), so the repository holds no copy of it.

The trade-off: the form test cannot prove that a sentence is true. So a reviewer who did not write
the entries compares a sample with the old text.

No architect ran. The user ruled forks F1 to F4 and the lead ruled F5 to F10, so no fork was open.

## Release shape

**No bump.** No skill, hook, script or setting changes, so no plugin changes its behaviour. There is
no new version, no new entry and no new tag. One PR with two commits: shipgate, then shipgate-hud.
GitHub shows the new files after the merge. An installed copy gets them with the next release.

## The form

The PRD holds the rules (FR-001 to FR-017). This is the shape of a file:

```text
# Changelog

<header: what the file is, and the link to the old text>

## <version> — <date>

<one or two sentences, with the links>

**Upgrade**
- <bullet>

**Added**
- <bullet>

*The versions below have no tag.*

## <version> — <date>

...

[old]: <the old file at its tag>
[#106]: https://github.com/worm2fed/pandora/issues/106
[commit ba6e35b]: https://github.com/worm2fed/pandora/commit/<full sha>
[ADR 0023]: docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md
```

- **The header** of shipgate's file: "What changed in the **shipgate** plugin, newest first. Each
  entry links its issue and, for a decision, its ADR: the story of the change is there. The long
  form of the entries up to 0.63.0 is in [the changelog as of 0.63.0][old]." The HUD's header says
  the same with its name and 0.15.2.
- **The old links.** `https://github.com/worm2fed/pandora/blob/shipgate--v0.63.0/shipgate/CHANGELOG.md`
  and `https://github.com/worm2fed/pandora/blob/shipgate-hud--v0.15.2/shipgate-hud/CHANGELOG.md`.
- **The labels.** `[#n]` goes to `/issues/n`. GitHub sends a PR number on to the PR, so a PR has the
  same form. In shipgate's file, `[ADR nnnn]` is relative and `[HUD ADR nnnn]` is absolute. In the
  HUD's file, `[HUD ADR nnnn]` is relative and `[shipgate ADR nnnn]` is absolute, on `blob/main`.
- **The no-tag line** is `*The versions below have no tag.*`. It stands once per file: above
  `## 0.17.0` and above HUD `## 0.11.1`. It says nothing about what an install gets.
- **The fold sentence.** 0.28.2: "Includes 0.28.0 and 0.28.1, which have no tag." 0.34.1: "Includes
  0.34.0, which has no tag." 0.7.0: "Includes 0.3.0, 0.4.0, 0.4.1, 0.5.0 and 0.6.0, which came to
  this repository with it."
- **A folded entry states the result.** A thing that 0.28.0 added and 0.28.1 removed is not in the
  entry of 0.28.2.

## When an entry does not fit the caps

The entries at risk are 0.28.2 (152 old lines with its fold), HUD 0.8.0 (112), HUD 0.9.0 (105),
0.23.0 (103), 0.25.0 (94), 0.20.0 (82), 0.22.0 (81) and 0.7.0 (42 with its fold). In the sample,
0.28.2 needed 8 bullets. The steps, in this order:

1. Merge the bullets that name the same command, setting or file.
2. Take out each statement that is no upgrade fact by the fact rows.
3. Move the detail of a contract to the link: "`position --json` gains the trace", not each key.
4. If the facts that must stay still need more than 12 bullets, the orchestrator adds the version to
   `OVER_CAP` in the form test, with its number. It also adds a line under **Deviations & notes**
   that names the entry and says why. A worker never does this.

The form test fails on an `OVER_CAP` entry that has 12 bullets or fewer, so the list cannot go
stale. The 300 characters of a bullet have no exception.

## Reference implementation

These entries are the form that the user accepted. The build uses them as they stand, unless a check
finds a fault in one. 0.63.0 was 57 lines and is 26. 0.28.2 with its fold was 152 lines and is 25.

```markdown
## 0.63.0 — 2026-12-25

The flow asks for a commit go once, not before each commit, and a go ends with its work.
[#106], [ADR 0023]

**Upgrade**
- To be asked before each commit, set `commit_go: commit`. A config that asks for it in words
  only no longer works: until you set it, the journal refuses the second request.
- A go now also ends when the stream is suspended, finished or started again, and when you
  answer a later go question with anything but an exact go, also about something else. After a
  "no" to a commit question, the push asks again too.

**Added**
- The setting `commit_go`: `task` (the default, one go until the next `task-done`), `build` (one
  go for all commits of a build) or `commit` (a go for each commit).

**Changed**
- While a commit go is in force, a new commit `go-requested` is refused with exit 4, with
  `--force` too. The flow then commits and asks nothing.
- With `task` or `build`, a publish go in force also covers the commit.
- `mr-opened` is refused when the only go has ended and no ready verdict stands.

**Fixed**
- The first option of the commit question is always `Commit`. A session could name it `Go`, and
  your click then cost one more question.

## 0.28.2 — 2026-11-22

Your own answer is the go for a commit or a publish, and the commit waits for it. Includes 0.28.0
and 0.28.1, which have no tag. [#22], [#52], [#55], [ADR 0023]

**Upgrade**
- In a project with a running flow, the model's next commit waits for your go. For an unattended
  project, set `enforce.command_gate: false`.
- `--force` no longer passes the `mr-opened` rule, and a forced ready verdict no longer
  authorizes a publish.
- The model can no longer run `journal.py import`. To move a journal to another machine, run it
  yourself with `!`.

**Added**
- You give a go with a click on `Commit` or `Publish`, or with a typed word: `commit`, `publish`,
  `push`, `all`, `yes`, `y`, `ok`, `go` or `approve`. A hook records it, not the model.
- A reply in other words gets one confirming question.
- A hook holds the model's `git commit`, `git push`, `gh pr create` and `glab mr create` until the
  branch's stream has a go. It does nothing in a project with no journal.
- `status --json` and `position --json` print the go of each gate under `go`.

**Fixed**
- The hold prints the full command that records a go request, so a session with no skill loaded
  can follow it.

## 0.26.0 — 2026-11-20

The Stop hook can now block a session that ticked plan boxes and recorded no `task-done`. Before,
it never found the stream and never blocked. [#21], [ADR 0020]

**Upgrade**
- A session that writes a worklog is blocked at Stop while a ticked box has no `task-done`, also a
  box from an earlier session. Record the `task-done` rows, or one waiver: a `deviation` with
  `kind: gate-waived`, the `task_ids` and a reason in `note`. The block prints the command.

**Added**
- `journal.py doctor` shows the last Stop check and the last block.
- `journal.py check --json` lists each worklog it did not judge under `skipped`, with the reason.

**Fixed**
- A passing `verify-run` clears the finding on a forced `task-done`, also when it comes later.
- A printed command works for a stream name that starts with `-`.

**Removed**
- The Stop check for a PRD with no `gate-decision`. It could never fire.
```

The HUD's entry:

```markdown
## 0.15.2 — 2026-12-25

The publish gate says when your approval ends. The gate holds the same commands as before.
[#106], [HUD ADR 0010], [shipgate ADR 0023]

**Changed**
- The gate's question and refusal say that your approval must still be in force. It ends at the
  next `task-done`, when the stream is suspended, finished or started again, and when you answer a
  later go question with anything but an exact go.
```

## The versions, their dates and the commit links

The date is the date of the first commit on `main` with that version in the plugin's `plugin.json`:
`git log --first-parent -m --reverse --format='%h %cs' 866e8e6 -- <plugin>/.claude-plugin/plugin.json`,
then `git show <commit>:<plugin>/.claude-plugin/plugin.json` for each. A commit after a date means
that the entry names no issue, PR or ADR and links that commit. `#455` in the old 0.13.6 text is an
id of an eval case, no issue.

```text
shipgate, 91 headings, 23 with a commit link
0.63.0 2026-12-25 · 0.62.0 2026-12-24 · 0.61.2 2026-12-15 · 0.61.1 2026-12-14
0.61.0 2026-12-14 · 0.60.0 2026-12-13 · 0.59.2 2026-12-13 · 0.59.1 2026-12-12
0.59.0 2026-12-11 · 0.58.0 2026-12-11 · 0.57.0 2026-12-11 · 0.56.0 2026-12-11
0.55.1 2026-12-10 · 0.55.0 2026-12-08 · 0.54.0 2026-12-07 · 0.53.0 2026-12-07
0.52.2 2026-12-07 · 0.52.1 2026-12-07 · 0.52.0 2026-12-07 · 0.51.0 2026-12-06
0.50.0 2026-12-05 · 0.49.0 2026-12-05 · 0.48.2 2026-12-04 · 0.48.1 2026-12-04
0.48.0 2026-12-04 · 0.47.2 2026-12-03 · 0.47.1 2026-12-02 · 0.47.0 2026-11-30
0.46.0 2026-11-30 · 0.45.0 2026-11-30 · 0.44.0 2026-11-30 · 0.43.0 2026-11-29
0.42.0 2026-11-29 · 0.41.0 2026-11-29 · 0.40.0 2026-11-28 · 0.39.0 2026-11-28
0.38.1 2026-11-26 · 0.38.0 2026-11-26 · 0.37.0 2026-11-26 · 0.36.0 2026-11-25
0.35.0 2026-11-25 · 0.34.1 2026-11-25 · 0.33.0 2026-11-24 · 0.32.0 2026-11-23
0.31.0 2026-11-23 · 0.30.3 2026-11-23 · 0.30.2 2026-11-23 · 0.30.1 2026-11-23
0.30.0 2026-11-23 · 0.29.0 2026-11-22 · 0.28.2 2026-11-22 · 0.27.1 2026-11-21
0.27.0 2026-11-20 · 0.26.0 2026-11-20 · 0.25.1 2026-11-19 · 0.25.0 2026-11-09
0.24.0 2026-11-08 · 0.23.0 2026-11-07 · 0.22.0 2026-11-04 · 0.21.0 2026-11-02
0.20.0 2026-11-02 · 0.19.0 2026-10-30 · 0.18.0 2026-10-20
(no tag below)
0.17.0 2026-10-19 · 0.16.2 2026-10-14 ba6e35b · 0.16.1 2026-10-14 c5cab8b
0.16.0 2026-10-13 d72bea1 · 0.15.0 2026-10-12 · 0.14.7 2026-10-08 2051fc0
0.14.6 2026-10-08 1f54e8e · 0.14.5 2026-10-08 · 0.14.4 2026-10-07 4789dd6
0.14.3 2026-10-07 0046787 · 0.14.2 2026-10-07 643e7f5 · 0.14.1 2026-10-06 e9abce6
0.14.0 2026-10-06 cc121f5 · 0.13.6 2026-10-01 f347f97 · 0.13.5 2026-10-01 6fb60e2
0.13.4 2026-09-29 4ee74b3 · 0.13.3 2026-09-28 18219f2 · 0.13.2 2026-09-26 a6be679
0.13.1 2026-09-26 b70a0a4 · 0.13.0 2026-09-26 · 0.12.1 2026-09-10 488f44e
0.12.0 2026-09-02 a14dec0 · 0.11.0 2026-09-02 · 0.10.0 2026-08-24 608d930
0.9.0 2026-08-24 43ba7e3 · 0.8.0 2026-08-20 3dd3b5f · 0.7.1 2026-08-19 3190561
0.7.0 2026-08-18 bfade61

shipgate-hud, 30 headings, 11 with a commit link
0.15.2 2026-12-25 · 0.15.1 2026-12-15 · 0.15.0 2026-12-14 · 0.14.2 2026-12-13
0.14.1 2026-12-13 · 0.14.0 2026-12-11 · 0.13.0 2026-12-11 · 0.12.1 2026-12-07
0.12.0 2026-11-23
(no tag below)
0.11.1 2026-11-21 · 0.11.0 2026-11-08 · 0.10.0 2026-11-07 · 0.9.0 2026-11-04
0.8.0 2026-11-02 · 0.7.0 2026-11-02 · 0.6.2 2026-10-31 · 0.6.1 2026-10-20 4104462
0.6.0 2026-10-20 · 0.5.1 2026-10-16 9d49d8d · 0.5.0 2026-10-15
0.4.1 2026-10-15 3b2f754 · 0.4.0 2026-10-15 · 0.3.0 2026-10-15 3226b5e
0.2.5 2026-10-14 5673bfa · 0.2.4 2026-10-08 36dcec1 · 0.2.3 2026-10-07 dbc62b3
0.2.2 2026-10-07 4789dd6 · 0.2.1 2026-10-07 6ef6797 · 0.2.0 2026-10-07 643e7f5
0.1.0 2026-10-07 5c209c5
```

## The form test

`shipgate/tests/test_changelog.py` starts with `import _sandbox`. One function,
`problems(text, plugin)`, returns a list of messages. The test asserts an empty list for each file
in `PLUGINS`. It reads files of this repository only: no git, no network. Its rules:

| Rule | PRD |
|---|---|
| The first line is `# Changelog`; every other heading matches `^## (\d+\.\d+\.\d+) — (\d{4}-\d{2}-\d{2})$` | FR-001, FR-004 |
| Versions go down, each one once; dates never go up | FR-002 |
| Below a heading: one paragraph of at most 300 characters, then only groups and bullets | FR-005, FR-010 |
| Groups are of the five names, in order, each once, each with a bullet | FR-006 |
| At most 12 bullets, or the `OVER_CAP` number; 300 characters a bullet; 100 a source line | FR-009 |
| The paragraph has at least one link label | FR-012 |
| A bullet has no label that the paragraph has | FR-013 |
| No `#n`, `ADR n` or `[...]` outside a label and outside code style | FR-014 |
| Each label has one definition and each definition is used | FR-015 |
| `[#n]` ends in `/issues/n`; `[commit x]` ends in a full sha that starts with `x` | FR-014 |
| A relative target, and a `blob/main/` target, is a file here with the label's ADR number | FR-015 |
| The no-tag line stands at most once, between two entries | FR-017 |
| The newest HUD heading, the HUD's `plugin.json` and its marketplace entry carry one version | FR-025 |

A link to an old file at its tag (`blob/<tag>/`) is checked for its form only: `git` is not read. A
length counts the text without the labels. A second test class holds a small good file and one bad
example per rule, so that no rule is empty.

`PLUGINS` holds `shipgate` in the first commit and gets `shipgate-hud` in the second one. So each
commit passes the suite.

## The fact check

A one-time tool in the build session's scratchpad. It is not committed, because its rows quote the
old text (F4). Its counts go in this worklog. A prototype ran on the sample. It found one fact that
the sample had left out (a settings file above 1 MB counts as `task`), and no invented name.

- **`candidates`** lists the old sentences that can hold an upgrade fact: a sentence with a name
  (`NAME`) and a change word (`WORD`). The prototype gives 593 for shipgate and 120 for the HUD.

  ```python
  NAME = r"`[^`]+`|>=\s?\d+\.\d+\.\d+|\bexits? (code )?\d"
  WORD = (r"\b(new|now|no longer|refus\w+|fails?|remov\w+|retired?|renam\w+|gone|default|breaking"
          r"|break|by hand|needs?|requires?|must|holds?|blocks?|upgrade|moves?|moved|migrat\w+"
          r"|turns? off|instead|only when|gains?|loses?|adds?|writes?|prints?)\b")  # ignore case
  # a sentence ends at [.:!?] before a capital, a backtick, * or (, or at a " - " bullet
  SPLIT = r"(?<=[.:!?])\s+(?=[A-Z`*(])|\s-\s(?=[*`A-Z])"
  ```

- **The rows.** A fact worker writes one row per candidate:
  `version <tab> kind <tab> must|no <tab> tokens <tab> reason`. The kind is one of FR-019's eight.
  A `must` row names one or more tokens, split by `|`, that the new entry has to contain: the name,
  the value or the word that carries the fact. A `no` row gives one reason of a closed list:
  `evidence`, `internal`, `test`, `eval`, `doc-only`, `duplicate` (with the row it repeats) or
  `folded-away` (a thing that 0.28.0 added and 0.28.1 removed). The worker also adds a row for an
  upgrade fact that no candidate shows. The fact workers write the rows before a rewriter starts,
  and they never see a new entry.
- **`rows`** checks each `must` row: all its tokens are in the new entry of its version, or of the
  version that took it in. It also fails on a candidate with no row and on a `no` row with no
  reason.
- **`invented`** checks the other way: each name in code style and each number of a new entry is in
  the old text that the entry covers.
- **`versions`** checks that each of the 129 old versions has a heading or is named in the fold
  sentence of its target.

Each command exits 1 and prints each miss. A token that is present does not prove the meaning. The
reviewer's sample (T020) covers that.

### Facts that must stay by name

The rows of these facts carry an id, and `rows` prints each id with its result.

| Id | The fact | Entry | Asked by |
|---|---|---|---|
| K1 | Until `commit_go: commit` is set, the in-force refusal wins over an instruction in words | 0.63.0 | `commit-go-scope.md` FR-023, ADR 0023:659 |
| K2 | A later reply that is no exact go ends the older go, also about something else | 0.63.0 | `commit-go-scope.md` FR-031, ADR 0023:649 |
| K3 | After a "no" to a commit question, the push asks again too | 0.63.0 | `commit-go-scope.md` FR-031, ADR 0023:649 |
| K4 | The command gate holds more than before: a go also ends with its stream | 0.63.0 | ADR 0023:646 |
| K5 | A forced `mr-opened` or a forced ready verdict no longer publishes | 0.28.2 | ADR 0023:271 |
| K6 | An executive project gets the confirm dialog; `clarify_confirm: off` turns it off | 0.34.1 | ADR 0029:209 |
| K7 | The old `runs` folder under another config directory can be deleted by hand | 0.38.1 | ADR 0032:273 |
| K8 | A user publish decision from before 0.23.0 with no marker no longer authorizes | 0.23.0, HUD 0.10.0 | ADR 0015:44 |
| K9 | A release that changes how a count is computed says so (0.59.0: a recount gains only `by_model`) | 0.59.0 and each other one | ADR 0050:45, `README.md:735`, `skills/retro/SKILL.md:149` |

K1 to K3 are the three facts of FR-021. The ten places of FR-022 are the ADR, README and skill
lines in the last column: eight in the ADRs, one in the README and one in the skill.

## The readers of the two files

| Reader | What it reads | Change |
|---|---|---|
| `shipgate/tests/test_release.py:20` | the newest `^v<version>` line | `ENTRY` becomes `^## (\d+\.\d+\.\d+) — `; its comment and its message name the new form |
| `shipgate/tests/test_prose.py:629` | "the request or the issue names no reference" | the changelog leaves the list; the PRD and ADR 0029 keep the pin; the test's name follows |
| `shipgate/tests/test_prose.py:1689` | "a call to `shipgate:feature` fails" | the changelog leaves the list; the README keeps the pin; the test's name follows |
| `shipgate/tests/test_prose.py:2135` to `:2137` | the 0.63.0 entry, cut at `^v` | removed, with its five uses at `:2185`, `:2189`, `:2206`, `:2287` and `:2308` |
| `shipgate/tests/test_prose.py:87`, `:231`, `:296` | every `*.md`, for copies of a callout | none |
| `shipgate/scripts/signals.py:170`, `shipgate/tests/test_signals.py` | the path pattern `**/CHANGELOG.md` | none |
| `shipgate/README.md:735` to `:737`, `:964`; `shipgate-hud/README.md:534` | a link, or a fact about the file | none |
| `shipgate/skills/retro/SKILL.md:149` | a fact about the file | none |
| The HUD's tests, `claude plugin validate`, `claude plugin test` | nothing in the file | none |

`test_prose.py` is a high-risk file by the signals (churn top, fix high). The change removes the
changelog from assertions only. The module has 197 tests before the change and 197 after it.

## The quotes in other documents

- **Three research lines** name an entry and its text:
  `research/2026-12-10-unhobbling-agent-harnesses.md:155` (0.5.0), `:205` (0.42.0) and `:280`
  (0.50.0). `research/2026-12-07-batch5-triage.md:12` and `:494` name a range as a source. Each
  stays true for its version, and the words are at the tag. No change.
- **ADR 0052:46** and the comment at `test_prose.py:1653` say that the older entries keep the name
  `feature`. FR-011 keeps that true.
- **57 lines** in worklogs give a line number of a changelog in a finding. They were stale before
  this change. They are history. No change.
- **Shared phrases.** A search with the white space made equal found 995 spans of 10 words or more
  that a changelog shares with 203 other files. Those files hold their own copy, so nothing breaks.
- **No document** links to an anchor of a changelog.

## The text of the root `CLAUDE.md`

The bullet "Release notes have one home" gets these sentences at its end:

> A `CHANGELOG.md` entry is for a person who upgrades, and it has one form
> (`shipgate/docs/adr/0057-…`; `shipgate/tests/test_changelog.py` checks it for both plugins):
> `## <version> — <date of the merge>`, newest first; one or two sentences that say what the release
> is, with its links (`[#106]`, `[ADR 0023]`, defined at the end of the file); then bullets under
> **Upgrade**, **Added**, **Changed**, **Fixed** and **Removed**, in this order, each only when it has
> a bullet. One bullet is one change: what changes for the user, and what they must do. What they
> must do and what stops working go under **Upgrade**. The cause, the evidence and the tests stay
> in the issue, the PR and the ADR. When the merge slips a day, correct the date before the merge;
> after it, the heading never changes. A test pins the form, never a sentence of the changelog.

The build writes the ADR's full file name in place of the `…`. It changes no other sentence of the
file.

## The method

About 4,300 old lines become 121 entries. The work has six ranges:

| Range | Plugin | Versions | Old entries | Headings | Old lines |
|---|---|---|---|---|---|
| S1 | shipgate | 0.63.0 to 0.54.0 | 15 | 15 | 638 |
| S2 | shipgate | 0.53.0 to 0.40.0 | 20 | 20 | 559 |
| S3 | shipgate | 0.39.0 to 0.29.0 | 16 | 15 | 620 |
| S4 | shipgate | 0.28.2 to 0.21.0 | 12 | 10 | 716 |
| S5 | shipgate | 0.20.0 to 0.3.0 | 36 | 31 | 781 |
| H1 | shipgate-hud | 0.15.2 to 0.1.0 | 30 | 30 | 1,015 |

- **Two fact workers** write the rows: one for S1 to S3, one for S4, S5 and H1.
- **Three rewriters** write the entries: S1 and S2, S3 and S4, S5 and H1. No rewriter wrote the rows
  of its range.
- All five run on Opus. To say what changes for a user is a judgment, not mechanical work.
- **A worker writes a part file in the scratchpad**, never a changelog. So two workers never edit
  one file. The orchestrator joins the parts, adds the header and the no-tag line, and generates
  the definitions from the labels.
- **A rewriter gets**: the old text of its range, the PRD's FR-005 to FR-017, the four entries above,
  the versions table, and its own copy of the tool for `invented` and `versions`. It does not get
  the rows. The orchestrator runs `rows` and sends back what is missing. So the rows stay an
  independent check.
- **Each brief** holds the root `CLAUDE.md` section "Public repo" word for word.

## CLAUDE.md / impact-map compliance

- Primary home: `shipgate/CHANGELOG.md` and `shipgate-hud/CHANGELOG.md`. The rule's home is the root
  `CLAUDE.md`.
- No file under a plugin's `hooks/` changes. No version changes.
- Risk ranking of the plan's files: `shipgate/tests/test_prose.py` (churn top, fix high),
  `CLAUDE.md` (churn top, fix low), `shipgate/tests/test_release.py` (churn low, fix low). The
  ranking leaves the changelogs out by its default pattern.

## What could go wrong

- **A fact is lost because its row says `no`.** The reviewer reads every `no` row of the kinds
  `setting`, `hold`, `floor` and `step`, beside the sample of 18 entries.
- **A token is present, and the sentence is wrong.** The sample compares the meaning. One false
  statement in a range sends the whole range to a second full read.
- **An entry of the old text describes something that a later version changed.** The entry says what
  its own version did. It does not use today's behaviour.
- **A tag goes away.** The link to the old text then breaks. ADR 0057 says that the two tags stay.

---

# Build Plan

Tasks are ordered by dependency. `[P]` = independent of its siblings. The build session runs each
proving command alone, unpiped and in the foreground.

## Setup / foundations

- [x] T001 — The form test, red first: `problems()`, the rule table above, a good example and one bad example per rule, `PLUGINS` with both plugins for the red run — file(s): `shipgate/tests/test_changelog.py` — done when: `python3 -m unittest discover -s shipgate/tests -p 'test_changelog.py'` passes for the examples and fails for both old files with the heading message.
- [x] T002 — The one-time tool with `candidates`, `rows`, `invented` and `versions`, reading the old text with `git show 866e8e6:<path>` — file(s): none (the scratchpad) — done when: `candidates` prints 593 and 120, and a small set with one missing token, one candidate with no row and one invented name makes the commands exit 1.
- [x] T003 — The fact rows, by two fact workers, before any entry is written: all candidates judged, the rows K1 to K9 with their ids — file(s): none (the scratchpad) — done when: `rows` reports 0 candidates with no row and 0 `no` rows with no reason; the counts per kind go in **Deviations & notes**.
- [x] T004 — The pilot: the entries 0.63.0, 0.28.2, 0.26.0 and HUD 0.15.2 of this worklog go through the form test and the three commands; the orchestrator corrects an entry or a brief — file(s): none (the scratchpad) — done when: the four entries pass, or the change to each is noted below.

## shipgate (the first commit)

- [x] T010 [P] — Rewrite S1 and S2 — file(s): none (a part file in the scratchpad) — done when: the form rules, `invented`, `versions` and then `rows` pass for the range.
- [x] T011 [P] — Rewrite S3 and S4 — file(s): none (a part file in the scratchpad) — done when: as T010.
- [x] T012 [P] — Rewrite S5 and H1 — file(s): none (two part files in the scratchpad) — done when: as T010.
- [x] T013 — Join the shipgate parts: the header, the entries, the no-tag line, the definitions — file(s): `shipgate/CHANGELOG.md` — done when: `test_changelog.py` passes with `PLUGINS = ("shipgate",)`, the file has 91 version headings and at most 1,500 lines, and the tool's three commands exit 0 on the file.
- [x] T014 — The readers: the new `ENTRY` of the version test; the changelog leaves the seven checks of the prose tests, and two tests get a name that fits — file(s): `shipgate/tests/test_release.py`, `shipgate/tests/test_prose.py` — done when: `-p 'test_release.py'` and `-p 'test_prose.py'` pass, with 197 tests in the second.
- [x] T015 — The form's home: the sentences above in the bullet "Release notes have one home" — file(s): `CLAUDE.md` — done when: the bullet holds them, and `git diff 866e8e6 -- CLAUDE.md` shows no other change.

## shipgate-hud (the second commit)

- [x] T016 — Join the HUD part, and add `shipgate-hud` to `PLUGINS` with the check of its version — file(s): `shipgate-hud/CHANGELOG.md`, `shipgate/tests/test_changelog.py` — done when: `test_changelog.py` passes for both files, the file has 30 version headings and at most 500 lines, and the tool's three commands exit 0 on the file.

## Polish

- [x] T017 — The facts by name: `rows` prints K1 to K9 — file(s): none — done when: each id is found in the entry that the table names; the output goes in **Deviations & notes**.
- [x] T018 — The links, once, outside the tests: each `[#n]` is an issue or a PR of this repository (`gh issue list` and `gh pr list`), and each `[commit x]` is an ancestor of `main` (`git merge-base --is-ancestor`) — file(s): none — done when: 0 dead links.
- [x] T019 — The privacy read: the diff has no private name, tracker id, path, session id or handle; each entry is read for an incident detail that names a project — file(s): none — done when: 0 hits.
- [x] T020 — The review of the sample: a reviewer who wrote no entry and no row compares 18 entries with the old text, three per range, one of them with an **Upgrade** group; the reviewer also reads every `no` row of the kinds `setting`, `hold`, `floor` and `step` — file(s): `shipgate/CHANGELOG.md`, `shipgate-hud/CHANGELOG.md` — done when: the last round has 0 missing upgrade facts and 0 false statements; a range with a false statement gets a full second read.
- [x] T021 — The final runs: shipgate's suite in its three parts, `/usr/bin/python3` on `test_changelog.py`, `claude plugin test shipgate-hud`, `claude plugin validate` for each plugin; the table of measures below gets its last column — file(s): `shipgate/docs/prd/readable-changelog.worklog.md` — done when: each exits 0.

After the merge, the close-out opens `shipgate/CHANGELOG.md#0630--2026-12-25` on GitHub and looks at
the outline (SC-008). There is no tag to make.

## Measures

| | Before | Target | After |
|---|---|---|---|
| Lines, shipgate | 3,318 | 1,500 or less | 1,810 |
| Lines, shipgate-hud | 1,019 | 500 or less | 503 |
| Version headings, shipgate | 0 | 91 | 91 |
| Version headings, shipgate-hud | 0 | 30 | 30 |
| Old sentences judged | 0 | 713 | 713 |
| Upgrade facts missing | not known | 0 | 0 of 422 |

A reader can run one check: `grep -c '^## ' shipgate/CHANGELOG.md` prints 91.

## Traceability

- FR-001, FR-002, FR-004 to FR-006, FR-009, FR-012 to FR-015 → T001, T013, T016
- FR-003 → T001 (the form), T010 to T012 (the table's dates), T015 (the rule for a new entry)
- FR-007, FR-008, FR-010, FR-011 → T010, T011, T012, T020
- FR-016, FR-017 → T010 to T013, T016 (`versions`)
- FR-018 → T013, T016
- FR-019 → T002, T003, T010 to T013, T016, T020
- FR-020 → T002 (`invented`), T020
- FR-021, FR-022 → T003, T017
- FR-023 → T015
- FR-024 → T001, T014
- FR-025 → T014, T016, T021
- FR-026 → no task: no task changes a version; T021 runs the version test
- SC-001, SC-002 → T013, T016, T021
- SC-003 → T013, T016
- SC-004 → T003, T013, T016
- SC-005 → T013, T016
- SC-006 → T020
- SC-007 → T021
- SC-008 → no task: only the merged file shows it; the close-out checks it

## Deviations & notes (filled during implementation)

- **T001.** A heading that has not the form stops the check of that file. With no true list of the
  entries, each later message is noise. The version check runs for each plugin of `PLUGINS`, not for
  the HUD alone, so the second commit changes one line of the test. The rules have 66 bad examples.
- **T003.** Two workers judged all 713 candidates: 0 with no row, 0 `no` rows with no reason. They
  wrote 872 rows: 422 `must` and 450 `no`. 123 of the `must` rows hold a fact that no candidate
  shows. The rows per kind, `must` and `no`:

  | setting | name | default | hold | floor | step | contract | place |
  |---|---|---|---|---|---|---|---|
  | 40, 16 | 47, 22 | 180, 220 | 87, 92 | 15, 7 | 22, 9 | 10, 75 | 21, 9 |

- **T003, rows that the orchestrator changed.** One K9 row for 0.61.0 went: its fact is not in the
  old text, so FR-020 keeps it out. One row came: a settings file above 1 MB counts as `task`
  (0.63.0). One token of 0.28.2 became `go request`, because a true sentence need not name the event.
- **T004, the pilot changed three of the four entries.** HUD 0.15.2 passed as it was.
  - 0.63.0: "a config that asks for it in words" became "an instruction". The entry gained the 1 MB
    rule.
  - 0.28.2 had 9 missing facts and grew from 8 bullets to 12. It gained how long a go lasts, that a
    publish go covers the commit, the hook's name and cost, the marker file, the refusal of a
    changed `CLAUDE_CODE_SESSION_ID`, the dry run, the `cd` case and the branch with no live stream.
  - 0.26.0: the way out of the block is its own bullet, and a worklog that no live stream owns never
    blocks.
  - The rewriters' brief names these kinds of gap.
- **T010 to T012.** The rewriters wrote 121 entries. The first run of `rows` found 11 missing facts
  in 422; each one is in its entry now, or its token was too narrow and changed (three tokens). The
  orchestrator then took out about 60 bullets that name nothing a user can notice, such as an internal
  key, the wording of a skill or the order of keys (FR-008).
- **T013 and T016, the line targets are not met.** `shipgate/CHANGELOG.md` has 1,810 lines, not
  1,500, and `shipgate-hud/CHANGELOG.md` has 503, not 500. The headings, the blank lines, the group
  lines and the link definitions alone take 771 lines of shipgate's file. A cut to the target
  would drop facts, so the facts stay. SC-002 names an estimate that the content does not fit.
- **No entry is in `OVER_CAP`.** The three largest entries have 12 bullets: 0.33.0, 0.28.2 and
  0.25.0.
- **Contradicted facts.** The old text says these things, and the new text leaves them out:
  - 0.30.3: "a later release removes" `journal.py session`. The command is still there
    (`shipgate/scripts/_journal/cli.py:1197`).
  - 0.27.1: "`session --get` prints" the stored session. 0.30.3 retired it.
  - 0.19.0: the Stop gate "blocks" on two new cases. 0.26.0 says that the gate never blocked before
    it. The entry says what the rules cover.
  - 0.61.0 changed which sessions `stats` counts and does not say so. ADR 0050 asks for it. FR-020
    lets a new entry say nothing that the old one does not say, so the entry stays silent.
- **0.55.0 links ADR 0049.** The old text names it only as a part of "ADR 0048 to ADR 0050".
- **T017, the facts by name.** `rows` found K1 to K4 in 0.63.0, K5 in 0.28.2, K6 in 0.34.1, K7 in
  0.38.1, K8 in 0.23.0 and HUD 0.10.0, and K9 in 0.59.0, 0.33.0, 0.19.0 and 0.18.0.
- **T018.** 185 links, 0 dead. Both old tags are on `origin` and hold their file.
- **T019.** A search of the whole diff for private names, tracker ids, paths, session ids and handles
  has 0 hits.
- **T020, four readings.** No reader wrote an entry or a row.
  1. 18 entries of the plan's sample, and all 124 `no` rows of the kinds setting, hold, floor and
     step: 1 missing fact, 5 false statements, 2 bullets in a wrong group. The reader changed 2 of the
     124 rows: a `go-requested` under `commit_go: build` still lands (0.63.0), and the model cannot
     record your decision at the commit gate (0.28.2). Beside the plan, a second reader judged the
     meaning of all 422 `must` rows, because a token proves little: 6 misses, 1 false statement and 3
     bullets in a wrong group.
  2. A full second read of S1, S2 and S4, and 9 new entries of the other ranges: 9 false statements
     and 4 missing facts, none high. The largest group: "no live stream" for "no stream or a finished
     one", but a dormant stream is held too.
  3. 18 entries of shipgate, three or more per range: 0 and 0. All 30 of the HUD: 3 false statements
     and 1 missing fact, all corrected.
  4. The four corrected entries of the HUD: 0 and 0.

- **T021, the final runs.** shipgate: 1,148 tests in the part `[a-i]`, 805, 622 and 178 in the three
  slices of the j-part, 883 in the part `[k-z]`. The j-part as one run passed its 600 s limit, so the
  slices count. `test_changelog.py` (6) and `test_release.py` (1) pass on Python 3.9 too. The HUD has
  1,422 tests, astrolabe 27, and both plugins validate.
- **The form test is stricter than the design's table** (review round 1). The no-tag line must stand
  below 0.18.0 and HUD 0.12.0, as FR-017 says; the table said "at most once". An `OVER_CAP` number is
  the exact number of bullets. The header is one paragraph with no loose reference. The link to the
  old text goes to the tag of the version that its text names. A web address in a text and an
  underlined heading are refused. The function is `problems(text, plugin, over_cap, oldest_tagged)`,
  so an example never reads the real tables.

## Review

One reviewer with all lenses and one with the shape lens, on the agents path. No security pass ran:
the config asks for one when a hook changes, and none does. For the confidentiality of private
evidence it asks for the "Public repo" section in each brief and for a leak to block. The first
reviewer read both changelogs and all other added text for that and found 0 leaks.

### Review round 1

- F1 MEDIUM `shipgate/tests/test_changelog.py:96` — A group with no blank line above it was read as a part of the paragraph.
- F2 MEDIUM `shipgate/tests/test_changelog.py:119` — A nested bullet passed when it started with `*`, `+` or a number.
- F3 MEDIUM `shipgate/tests/test_changelog.py:60` — A label in code style broke the reference check in both directions; the shape lens found the same.
- F4 MEDIUM `shipgate/tests/test_changelog.py:159` — The first real `OVER_CAP` entry would have broken the example tests; the argument is required now.
- F5 MEDIUM `shipgate/tests/test_changelog.py:131` — An `OVER_CAP` number could be higher than the entry's count, so the list could go stale.
- F6 MEDIUM `shipgate/tests/test_changelog.py:198` — The no-tag line could be absent or stand at the wrong version; both reviewers found it.
- F7 MEDIUM `shipgate/tests/test_changelog.py:47` — Two functions listed the kinds of label; one owns them now.
- F8 LOW `shipgate/tests/test_changelog.py:30` — An indented heading and an underlined one passed.
- F9 LOW `shipgate/tests/test_changelog.py:181` — The header was not checked for lists, references and labels.
- F10 LOW `shipgate/tests/test_changelog.py:81` — An empty bullet and a bare web link passed.
- F11 LOW `shipgate/tests/test_changelog.py:34` — The link to the old text could go to a tag that its text does not name.
- F12 LOW `shipgate/tests/test_changelog.py:43` — `flat` had the name of another function in `test_prose.py`; it is `one_line` now.
- F13 LOW `shipgate/docs/prd/readable-changelog.worklog.md:11` — The status and the measures were not final.

#### Rejected findings

- `shipgate/tests/test_changelog.py:17` (LOW 85): One record for each plugin in place of the tables. A plugin that a table lacks fails with a `KeyError` at once, and the second commit changes one line of the test.
- `shipgate/tests/test_release.py:23` (LOW 80): Remove the version test, which the new module repeats for shipgate. The design keeps it with its new pattern; a double check does no harm.
- `CLAUDE.md:133` (LOW 75), deferred: The text does not give the limits (12 bullets, 300 and 100 characters). The design fixes the text word for word, so the lead decides. The test names each limit when an entry passes it.

### Review round 2

The first reviewer read the fix with all lenses and the shape lens: F1 to F13 are fixed, each with
its line or its example. Four new findings, all fixed. The orchestrator checked these alone, because
each is one line or one example.

- N1 LOW `shipgate/tests/test_changelog.py:35` — A wrapped line that starts with a number and a full stop got a false problem.
- N2 LOW `shipgate/tests/test_changelog.py:94` — A paragraph could start with a bold group label such as `**Upgrade:**`.
- N3 LOW `shipgate/tests/test_changelog.py:163` — Six branches had no bad example.
- N4 LOW `shipgate/docs/prd/readable-changelog.worklog.md:261` — The notes did not name the new signature and two new rules.
