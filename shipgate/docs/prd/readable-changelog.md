---
type: prd
title: "PRD: A readable changelog"
created: 2026-12-25
updated: 2026-12-25
tags:
  - prd
  - shipgate
  - shipgate-hud
  - docs
status: clarified
issue: "#59 (https://github.com/worm2fed/pandora/issues/59); tracked in #37"
worklog: "./readable-changelog.worklog.md"
related:
  - ../adr/0057-the-changelog-is-written-for-a-person-who-upgrades.md
  - ./commit-go-scope.md
---

# PRD: A readable changelog

> Each release of shipgate and shipgate-hud gets one heading and a few short bullets that say what
> changes for the user.

## Problem

A person who upgrades shipgate or shipgate-hud cannot find what changed for them.

- `shipgate/CHANGELOG.md` has 3,318 lines and 99 entries. `shipgate-hud/CHANGELOG.md` has 1,019
  lines and 30 entries. Each entry starts with a plain text line, so no viewer lists the versions
  and no link points at one.
- An entry tells the story of the change: the cause, the evidence, each rule and each test. The
  text-only fix 0.28.2 has 24 lines. The entry of 0.23.0 has 103.
- What the user must do after an upgrade sits in the middle of that text.

The story is held elsewhere. Ten entries of different size and age, 238 sentences, were tested
against the other files of the repository, the commit messages, and the texts of the issues and
PRs. A script matched 222 sentences. The other 16 were checked by hand, and each fact was found.
A random check of 24 sentences found the script right for 22. One of the other two was found by
hand, and the last sentence holds no fact.

## Goals & non-goals

**Goals**
- A reader sees the list of versions and can link to one.
- A person who upgrades reads what they must do first, then what changed, in short bullets.
- Nothing that a user needs to upgrade is lost.
- New entries keep the form, and a test says when one does not.

**Non-goals**
- astrolabe. It has no `CHANGELOG.md`: its notes live in its `README.md`.
- A change of any skill, hook, script or setting. No plugin changes its behaviour.
- A rule about changelogs for other projects that use shipgate.
- A correction of what the root `CLAUDE.md` says about install and tags (a follow-up).

## Users & stories

- As a user of the plugin, I want to see what an upgrade asks of me, so that I can act on it.
- As a user who skipped releases, I want one heading per version, so that I can read from mine up.
- As the maintainer, I want to link to one version from an issue or a message.
- As a session that releases a plugin, I want one written form and a test, so that I add the entry
  without a guess.

## Functional requirements

**The heading**
- **FR-001** — Each version has one heading: `## <version> — <date>`, for example
  `## 0.63.0 — 2026-12-25`. The version has no `v`. The heading holds no title.
- **FR-002** — The versions are in descending order, and the dates never go up from top to bottom.
- **FR-003** — The date is the day the version reached `main`. For a new entry, it is the day of
  the merge. After the merge the heading never changes, because the link to it holds the date.
- **FR-004** — The file has no other heading than its title and the version headings.

**The entry**
- **FR-005** — Below the heading, one or two sentences say what the release is. They hold at most
  300 characters, links left out.
- **FR-006** — Then come the groups **Upgrade**, **Added**, **Changed**, **Fixed** and **Removed**,
  in this order, as bold lines. A group is there only when it has a bullet. A security fix goes
  under **Fixed**.
- **FR-007** — **Upgrade** holds what the user must do and what stops working. No other group
  repeats it.
- **FR-008** — One bullet states one change: what changes for the user, and what they do about it.
  A bullet may hold one short sentence that says why. The cause, the evidence and the tests stay
  in the issue, the PR and the ADR.
- **FR-009** — A version has at most 12 bullets. A bullet has at most 300 characters, links left
  out. A source line has at most 100 characters, a link definition left out.
- **FR-010** — A release that changes nothing for a user has the sentences and no group.
- **FR-011** — An entry uses the names of its time. Before 0.57.0 the orchestrator skill is
  `feature` (ADR 0052).

**The links**
- **FR-012** — Each version has at least one link, in the sentences below its heading: its issue,
  and its ADR for a decision. A PR stands in when there is no issue. An old version with none of
  these links its commit.
- **FR-013** — A bullet has a link only when its issue or ADR is not one of the version's links.
- **FR-014** — The text holds a short label (`[#106]`, `[ADR 0023]`). The end of the file holds one
  definition per label. A link to a file of the same plugin is relative. A link to a file of the
  other plugin is absolute, because an installed plugin has no folder of the other one beside it.
- **FR-015** — Each label has a definition, each definition is used, and each link to a file of
  this repository points at a file that exists.

**The versions with no tag**
- **FR-016** — Eight versions have no heading. The version that took them in names them: 0.28.0 and
  0.28.1 in 0.28.2, 0.34.0 in 0.34.1, and 0.3.0, 0.4.0, 0.4.1, 0.5.0 and 0.6.0 in 0.7.0.
- **FR-017** — The other 49 versions with no tag keep a heading: 28 of shipgate (0.17.0 and older)
  and 21 of shipgate-hud (0.11.1 and older). One line above the first of them says that the
  versions below have no tag.

**The old text**
- **FR-018** — The old text goes. One link at the top of each file points to the old file at its
  tag: `shipgate--v0.63.0` and `shipgate-hud--v0.15.2`. The repository holds no second copy.
- **FR-019** — Each upgrade fact of an old entry is in the new entry of that version, or in the
  version that took it in. The kinds of upgrade fact are a closed list:

  | Kind | What it is |
  |---|---|
  | `setting` | a setting that comes, goes or gets another name, default or set of values |
  | `name` | a skill, command, flag or hook that comes, goes or gets another name |
  | `default` | what happens with no setting changed, a cost to the user included |
  | `hold` | a hold, refusal, block or exit code that comes, goes or changes |
  | `floor` | a minimum version of Claude Code, shipgate or Python |
  | `step` | something the user must do or may do by hand |
  | `contract` | a key or an event that another program reads, when it goes or changes its meaning |
  | `place` | a file or folder on the user's machine that the plugin starts or stops writing |

- **FR-020** — A new entry says nothing that the old entry does not say.
- **FR-021** — The new 0.63.0 entry still says three things that FR-023 and FR-031 of
  `commit-go-scope.md` ask of it. Until `commit_go: commit` is set, the in-force refusal wins over
  an instruction in words. A later reply that is no exact go ends the older go, also a reply about
  something else. After a "no" to a commit question, the push asks again too.
- **FR-022** — The README, a skill and the ADRs say in ten places that the changelog states a
  fact. Each of those facts stays in the changelog. The worklog lists them.

**The form's home**
- **FR-023** — The root `CLAUDE.md` states the form once, in the bullet "Release notes have one
  home". No skill text states it.
- **FR-024** — A test checks the form of both files. A test never pins a sentence of a changelog.
- **FR-025** — Every reader of the two files keeps working: the version test, the prose tests, the
  signals excludes and the README links.
- **FR-026** — No plugin version changes, and no release is made. An installed copy gets the new
  file with the next release.

## Success criteria

- **SC-001** — The headings of `shipgate/CHANGELOG.md` are its title and 91 versions. Those of
  `shipgate-hud/CHANGELOG.md` are its title and 30 versions.
- **SC-002** — `shipgate/CHANGELOG.md` has at most 1,500 lines (from 3,318), and
  `shipgate-hud/CHANGELOG.md` at most 500 (from 1,019).
- **SC-003** — Each of the 129 old versions has a heading or is named in the version that took it
  in.
- **SC-004** — Each old sentence that can hold an upgrade fact is judged, and every fact that must
  stay is found in the new entry: 0 missing, 0 not judged. By the prototype these are 713
  sentences, 593 of shipgate and 120 of shipgate-hud.
- **SC-005** — No name in code style and no number of a new entry is missing from the old text that
  the entry covers: 0 found.
- **SC-006** — A reviewer who did not write the entries compares 18 of them with the old text,
  three per work range. In the last round they find 0 missing upgrade facts and 0 false
  statements.
- **SC-007** — The three parts of shipgate's test suite, `claude plugin test shipgate-hud`, and
  `claude plugin validate` for both plugins pass.
- **SC-008** — After the merge, GitHub shows the version list in the file's outline, and
  `shipgate/CHANGELOG.md#0630--2026-12-25` opens the 0.63.0 entry.

## Constraints & assumptions

- The repository is public. A new entry follows the root `CLAUDE.md` section "Public repo".
- GitHub builds a heading's anchor from its text: lower case, no punctuation, a hyphen for each
  space. An existing heading with an em dash, `### F1 — Where the digest is shown` of ADR 0030,
  has the anchor `f1--where-the-digest-is-shown`.
- For all 72 tagged versions, the date of the tagged commit equals the date of the first commit on
  `main` with that version. So one rule gives every date.
- The Claude Code docs name git tags for a dependency's version range only. No page says in one
  sentence which copy a direct install gets. So the changelog says only that the old versions have
  no tag, which is true either way.
- 39 old versions name no issue, PR or ADR. Five of them are folded, so 34 entries link a commit.

## Assumptions (executive)

- [behaviour] [source: the lead's ruling on fork F5] Which groups does an entry have? → Upgrade, Added, Changed, Fixed, Removed, as bold lines — the outline then lists only versions
- [behaviour] [source: issue #59] What does an entry with no change for a user hold? → its sentences and no group — a bullet states what changes for the user
- [behaviour] [source: ADR 0052] Which name does an old entry use for a renamed skill? → the name of its time — a user of that version knows that name
- [technical] [source: the lead's ruling on fork F6] What does a test pin? → the form, never a sentence — a pinned sentence keeps an entry long
- [technical] [source: the lead's ruling on fork F9] Where does the form test live? → `shipgate/tests`, for both files — `test_hud_contract.py` already reads the HUD's folder
- [technical] [source: fork F4, the user's answer] Where do the rows of the fact check live? → outside the repository — they quote the old text, which the user dropped

## Open questions

None.
