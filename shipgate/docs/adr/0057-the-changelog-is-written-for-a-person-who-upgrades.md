---
type: adr
title: "0057. The changelog is written for a person who upgrades"
created: 2026-12-25
updated: 2026-12-25
tags:
  - adr
  - shipgate
  - shipgate-hud
  - docs
status: accepted
date: 2026-12-25
issue: "#59 (https://github.com/worm2fed/pandora/issues/59)"
related:
  - ../prd/readable-changelog.md
  - ../prd/readable-changelog.worklog.md
  - ./0052-the-orchestrator-skill-is-named-flow.md
---

# 0057. The changelog is written for a person who upgrades

> A changelog entry says what changes for the user and what they must do. The story of the change
> stays in its issue, PR and ADR, and the old long text stays at its tag only.

## Context

The two changelogs grew to 4,337 lines for 129 versions. Each entry told the cause, the evidence,
each rule and each test, in paragraphs. No viewer could list the versions.

The same story is held in the ADRs, the PRDs, the worklogs, the commit messages, the issues and the
PRs. A test of ten entries found each fact elsewhere (PRD, Problem).

Four things had to be decided: what a heading and a link look like, what happens to the versions
with no tag, what happens to the old text, and where the form is written down. Tests also pinned
whole sentences of the changelog, so an entry could not get shorter without a test change.

## Decision

1. **The form.** One heading `## <version> — <date>` per version. Then one or two sentences with the
   links. Then short bullets under Upgrade, Added, Changed, Fixed and Removed. The PRD holds the
   exact rules (FR-001 to FR-015). The user chose the heading and the place of the links.
2. **The versions with no tag** (the user's choice). The eight that another version took in are
   named there and have no heading. The 49 that are older than the first tag keep a heading,
   because each was the version on `main` for a time.
3. **The old text goes** (the user's choice). One link at the top of each file points to the old
   file at its tag. The tag keeps every word, so an old quote of the changelog can be checked.
4. **The form has one home**, the root `CLAUDE.md`. shipgate is a general plugin: its skills carry
   no rule about this repository's changelog.
5. **A test pins the form, never a sentence.** A sentence that must stay the same for the flow is
   pinned in the skill, the README or the glossary.

## Alternatives considered

- **A short title in the heading.** The version list would show a topic for each release. A later
  edit of a title would break each link to it.
- **A link on each bullet**, as the issue proposed. Most releases have one issue, so the same link
  would repeat, and 39 old versions have no issue, PR or ADR to link.
- **Fold every version with no tag into the next tagged one**, as the issue proposed. 0.18.0 would
  take 33 versions and HUD 0.12.0 would take 21.
- **An archive file in the repository.** It keeps the old text one click away with no network. It
  costs 321 KB in every installed copy, a second file to keep generic, a new signals exclude, and a
  second place where a search finds an outdated rule.
- **A rule in a shipgate skill.** Each shipgate user would carry this repository's rule, and the
  change would need a release.

## Consequences

- A reader finds a version, links to it, and reads what to do first.
- An entry no longer explains why. A reader who wants the reason follows the link.
- The link to the old text needs GitHub. A deleted or moved tag breaks it, so the tags
  `shipgate--v0.63.0` and `shipgate-hud--v0.15.2` must stay.
- A document that quotes an old entry stays true for its version, and the quote is found at the
  tag. Line numbers of the changelog in old worklogs were already stale, because each new entry
  moved them.
- An entry whose facts do not fit the caps needs a line in `OVER_CAP` of the form test and a line
  in the worklog that names it.
- A session that adds a release adds an entry of the new form. The form test says what is wrong.
