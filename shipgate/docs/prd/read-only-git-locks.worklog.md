---
type: worklog
title: "Worklog: Read-only git calls keep the index as it is"
created: 2026-12-03
updated: 2026-12-03
tags:
  - worklog
  - shipgate
status: built
issue: "#107 (shipgate); tracked in #37"
related:
  - "./closeout-repo.worklog.md"
---

# Worklog: Read-only git calls keep the index as it is

> A scoped fix in one module (`shipgate/scripts/_journal/closeout.py`). No PRD: the issue
> states the expected behaviour. No ADR: the fix adds an option to two printed commands.

---

# Root cause

## Repro (2026-12-03, shipgate 0.47.1, git 2.56.1)

A fresh repository with committed files. `touch -t 203001010000 a` makes the index's stat
data for `a` stale; its content stays the same. Each command runs in its own fresh copy:

| Command | `.git/index` after it |
|---|---|
| `git status --porcelain` | rewritten |
| `git --no-optional-locks status --porcelain` | unchanged |
| `git diff HEAD` | rewritten |
| `git --no-optional-locks diff HEAD` | rewritten |
| `GIT_OPTIONAL_LOCKS=0 git diff HEAD` | rewritten |
| `git -c diff.autoRefreshIndex=false diff HEAD` | unchanged |

A rewrite goes through `.git/index.lock`. A process killed between the lock's creation and
its rename leaves a stale lock, and every later index write in that repository fails.

## Cause

1. **`git status` refreshes the index under git's optional lock.** `GIT_OPTIONAL_LOCKS=0`
   or `git --no-optional-locks` turns the write off. The close-out prints two plain status
   calls: the observe script's `git -C "$w" status --porcelain --ignored ...`
   (`_journal/closeout.py:438`) and `_clean()`'s `test -z "$(git -C <tree> status
   --porcelain)"` (`_journal/closeout.py:518-519`). `skills/workspace/SKILL.md:59` tells
   the session to run a plain `git status --porcelain`.
2. **Porcelain `git diff` refreshes the index whenever `diff.autoRefreshIndex` is true (the
   default), and ignores the optional-lock setting.** So `--no-optional-locks` does not
   help a diff. `signals.py` avoids porcelain diff for this reason (`diff_files`, its
   docstring at `signals.py:628`). Four skill lines tell the session to run a plain
   `git diff` against the working tree: `skills/route-and-map/SKILL.md:86`,
   `skills/review/SKILL.md:180`, `skills/review/references/security-review.md:13` and `:18`.

Not affected: `git rev-parse`, `ls-files`, `symbolic-ref`, `for-each-ref`, `rev-list`,
`worktree list` and `diff-tree` take no index lock. `agents/code-explorer.md:35` names
`git diff <a>..<b>`, a diff of two commits that does not read the index.
`skills/workspace/SKILL.md:118` describes git's behaviour and gives no command.
`hooks/session_start.py` builds `journal.py status` arguments, not git's.

---

# Design

- **The close-out: the flag form.** The observe script's status line and `_clean()` take
  `git --no-optional-locks`, before `-C`: one copied line keeps it, which an environment
  variable set elsewhere does not. Writes keep their lock: `merge --ff-only`, `fetch`,
  `worktree remove`, `switch`, `branch -d`, `update-ref`. `_git()` takes a required `locks`
  keyword (`take` or `skip`), so each command it builds names its choice (review round 1).
  The observe script is one long
  Bash call that writes a temporary directory, so no read-only auto-allow covers it today
  and the flag costs no new permission prompt.
- **The skill lines stay as they are.** A probe measured what Claude Code auto-allows (see
  **Deviations & notes**): the plain `git status` and `git diff` run without a prompt, and
  every lock-free form needs one. A new prompt in every review costs more than a rare stale
  lock from a short command (the lead's rule). They are open, below.

---

# Build Plan

Tasks are ordered by dependency. Tests are tasks.

- [x] T001 — Red tests: the observe script's status line and `_clean()`'s command, run through `bash -c` against a repository with stale stat data, leave `.git/index` byte-identical, and the same commands without `--no-optional-locks` change it (the control) — file(s): `shipgate/tests/test_closeout.py` — done when: the new tests fail on 0.47.1.
- [x] T002 — The fix: `--no-optional-locks` in the observe line and in `_clean()` — file(s): `shipgate/scripts/_journal/closeout.py` — done when: T001's tests pass and the three suite runs pass.
- [x] T003 — Version 0.47.2 and the CHANGELOG entry — file(s): `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `shipgate/CHANGELOG.md` — done when: both versions read 0.47.2 and the three suite runs pass.
- [x] T004 — Review round 1 fixes: `_git()` takes a required `locks` keyword (`take` or `skip`), `_clean()` builds its status through it, and the write test that could not fail is removed — file(s): `shipgate/scripts/_journal/closeout.py`, `shipgate/tests/test_closeout.py` — done when: the three suite runs pass.

## Deviations & notes (filled during implementation)

- The lead's design put `--no-optional-locks` on the skill lines too. The repro shows git
  ignores it for `git diff`. Two lock-free diff forms keep the output of the plain form
  for a patch (tested with a stat-dirty unchanged file and a changed file):
  `git -c diff.autoRefreshIndex=false diff` and plumbing `git diff-index -p`. For
  `--name-only` and `--name-status`, the first also lists the stat-dirty unchanged file.
- **The permission probe (2026-12-03).** A nested `claude -p` (Claude Code 2.1.335, model
  haiku, `--permission-mode default`, `--setting-sources project`, a throwaway repository)
  ran each form in its own Bash call. Cost 0.0059 USD. Result:

  | Form | Result |
  |---|---|
  | `git status --porcelain` | ran |
  | `git --no-optional-locks status --porcelain` | denied (needs approval) |
  | `git diff HEAD` | ran |
  | `git -c diff.autoRefreshIndex=false diff HEAD` | denied (needs approval) |
  | `git diff-index -p HEAD` | denied (needs approval) |

  By the lead's rule, a lock-free form that is not auto-allowed while its plain form is
  leaves the skill line as it is.
- T001: red on 0.47.1. `TestReadOnlyGitKeepsTheIndex` (3 tests): the observe line and
  `_clean()` rewrote `.git/index` (2 failures); the writes test passes by design. The first
  control of `_clean()` ran the command built for the other repository and saw no write;
  the control now builds its own command. Three existing pins of the old command text
  (`test_closeout.py:660`, `:979`, `:1227`) now name the guarded form.
- Suite after T002 and T003 (temporary HOME and CLAUDE_CONFIG_DIR): `test_[a-i]*` 986 tests
  OK (1 skipped), `test_j*` 1,190 OK, `test_[k-z]*` 744 OK (1 skipped).
- Suite after T004 (temporary HOME and CLAUDE_CONFIG_DIR): `test_[a-i]*` 985 tests OK
  (1 skipped; one test removed in round 1), `test_j*` 1,190 OK, `test_[k-z]*` 744 OK (1 skipped).
- **Open.** These skill lines still run a git command that can rewrite the index:
  `skills/workspace/SKILL.md:59` (`git status --porcelain`),
  `skills/route-and-map/SKILL.md:86` (`git diff -U0 <base>`),
  `skills/review/SKILL.md:180` (`git diff <base>`),
  `skills/review/references/security-review.md:13` (`git diff <base>`) and `:18`
  (`git diff --name-only --diff-filter=d <base>`). They can change when Claude Code
  auto-allows a lock-free form, or when a user's allow rule covers one.

## Review round 1

The review Workflow (run `wf_b089cf0b-8ea`) ran 3 lenses (correctness, simplicity+security, shape) on the working tree: 9 findings, 8 after dedupe, 5 survivors, 3 below the floor of 60, 0 refuters (no BLOCKER or HIGH). The security lens checked the quoting of the tree path in `_clean()` with hostile paths (spaces, quotes, `$(...)`, backticks, a leading `-`) and the `"$w"` in the observe line, and found both sound.

- F1 MEDIUM `_journal/closeout.py:516` — `_git()` did not say whether a command reads or writes, so a new read built through it would take the index lock again; `_git()` now takes a required `locks` keyword (`GitLocks = Literal["take", "skip"]`), and `skip` prints `git --no-optional-locks`.
- F2 LOW `_journal/closeout.py:522` — `_clean()` repeated `_git()`'s assembly and quoting of `git -C <tree>`; it now calls `_git(tree, "status", "--porcelain", locks="skip")`.

### Rejected findings

- `_journal/closeout.py:504` (LOW 85): deferred, not rejected. `CloseoutStep.kind` is a `str` with its three values in a comment; the type dates from 0.30.0, and this fix does not touch it.
- `_journal/closeout.py:440` (LOW 70): the flag is spelled in the observe line and in `_git()`; after F1 the observe line is the only literal outside `_git()`, it is a bash template that cannot call `_git()`, and the tests run both commands, so a constant adds a name and no check.
- `_journal/closeout.py:522` (LOW 60): deferred, not rejected. `_clean()` fails open: a git error, or a git older than 2.15 that rejects `--no-optional-locks`, gives empty stdout and `test -z` passes. The fail-open for a bad path dates from 0.30.0. The commands it guards, `merge --ff-only` and `switch`, refuse by themselves to overwrite local changes. Git 2.15 is from 2017. The key is shared with F2, so the journal records it as fixed.
- `tests/test_closeout.py:1689` (LOW 55): `test_the_writes_keep_their_lock` tested `_git()` alone and could not fail; it is removed. The pins at `test_closeout.py:979` and `:1227` check the printed write steps.
- `_journal/closeout.py:440` (LOW 40): the close-out's printed commands may now need a permission prompt; the lead ruled that they take the flag whatever the probe shows, because the observe script is one long Bash call that writes a temporary directory and no read-only auto-allow covers it today.

## Review round 2

The orchestrator re-reviewed the fix diff alone: one code file and one test file. F1 is closed: `_git()` has no default for `locks`, so a call without it raises `TypeError`, and each of the 6 write calls passes `locks="take"`. F2 is closed: `_clean()` calls `_git()`. The printed text is the same as after T002; the pins at `test_closeout.py:660`, `:979` and `:1227` and the two index tests pass. The removed test covered nothing the pins do not. The full suite passed in three runs (counts under Deviations & notes). No new finding.

## What changed

- The close-out's printed status commands (the observe script's worktree check and the clean-tree check) no longer rewrite the index, so a killed close-out leaves no stale `index.lock`.
- The skill lines that run a plain `git status` or `git diff` stay as they are: Claude Code asks permission for every lock-free form.
