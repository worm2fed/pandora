---
type: worklog
title: "Worklog: The close-out reads the stream's repository and the MR's project"
created: 2026-12-02
updated: 2026-12-02
tags:
  - worklog
  - shipgate
status: built
issue: "#102 (shipgate); tracked in #37"
related:
  - "../adr/0025-close-out-and-sweep-are-computed-from-observed-evidence.md"
  - "../adr/0026-the-close-out-runs-local-steps-and-asks-once.md"
  - "./brief-and-close-out.worklog.md"
---

# Worklog: The close-out reads the stream's repository and the MR's project

> A scoped fix in one module (`shipgate/scripts/_journal/closeout.py`). No PRD: the issue
> states the expected behaviour. No ADR: ADR 0025 and ADR 0026 name no directory for the
> observe script and no form of the glab call.

---

# Root cause

## Repro (2026-12-02, shipgate 0.47.0)

An umbrella directory with a `.git` and `.claude/shipgate.json`, and a nested repository
`umbrella/nested/` with its own `.git` and no settings file. The session's working
directory is `umbrella/nested/`. The stream `feat/x` has an `mr-opened` with the URL
`https://gitlab.example.invalid/group/project/-/merge_requests/2`.
`journal.py closeout --stream feat/x` prints:

```
  cd <tmp>/umbrella || exit 1
  glab mr view 2 -F json > "$d/forge.json"
```

Expected: `cd <tmp>/umbrella/nested`, and a glab line that names `group/project`.

## Cause

1. **The git steps run in the settings directory.** `cmd_closeout` and `cmd_sweep`
   (`_journal/cli.py:1057-1060`, `:1075-1077`) pass `resolution.project_dir`, the directory
   that holds the settings file. `build_closeout` puts it in `facts["project_dir"]`
   (`closeout.py:561`), and `observe_script` prints `cd <project_dir>` (`closeout.py:368`).
   `build_sweep` passes the same value (`closeout.py:806`). A nested repository that takes
   its umbrella's settings resolves to the umbrella, so every git step reads the umbrella.
   On the rerun, the worktree-removal and branch commands use the main worktree from
   `worktrees.txt`, which then comes from the umbrella too. With no worktree observed,
   they fall back to `project_dir` (`closeout.py:585`), the same wrong directory.
2. **The glab view drops the project.** `_glab_iid` (`closeout.py:343-345`) keeps only the
   number of the MR URL, and the script prints `glab mr view <iid>` (`closeout.py:385`).
   glab resolves the project from the current directory, which by cause 1 is the umbrella.
   The gh path passes the whole URL (`closeout.py:376`) and is not affected.

Introduced by 9e9116e (shipgate 0.30.0, the close-out); 7f31d0d (0.30.1) moved the code
into the `_journal` package unchanged. It slipped through because every close-out test
used one repository whose root is also the settings directory, and the glab test pinned
only the first four words of the view line.

---

# Design

- **The repository.** A new `nearest_repo(project_dir, start)` in `_journal/project.py`
  returns the nearest directory from `start` up to the project root that holds a `.git`
  entry (a directory, or a linked worktree's file), else None. `config_candidates` now
  calls it, so the config layers and the git steps use one walk and agree on the
  repository (review round 1). `repo_dir` in `closeout.py` returns it, or the project root
  when `start` is None, lies outside the project root, or no such directory exists below it. `build_closeout` and
  `build_sweep` pass it to `observe_script` as `facts["repo_dir"]` (renamed from
  `project_dir`), and the rerun's fallback main worktree (`closeout.py:585`) uses it too.
  The config, the Close-out rules and the journal still come from `project_dir`.
- **Why Python at plan time, with no git process.** A test pins it with a directory layout
  alone: no git, no network. The rerun's fallback needs the same value in Python, so the
  shell form cannot serve it. ADR 0025 rejected a `journal.py` that runs git itself, so a
  `git rev-parse --show-toplevel` subprocess at plan time is out too.
- **Rejected: the shell at run time** (`cd "$(git -C <start> rev-parse --show-toplevel)"`
  with the settings directory as the fallback). It puts a command substitution in the
  printed script, a test must run git to pin it, and the rerun's fallback would still need
  a Python answer. It differs from the `.git` walk only when `GIT_DIR` or `GIT_WORK_TREE`
  is set, which the close-out does not support.
- **The glab project.** `_glab_iid` becomes `_glab_mr(url)`, which returns a `GlabMr`
  (`iid: int`, `project_url: str`): the MR number (ASCII digits) and the project URL: `https://<host><path before /-/merge_requests/<n>>` (or before
  `/merge_requests/<n>` in the old form). The view line is
  `glab mr view <n> -R <project URL, shell-quoted> -F json`. `glab mr view --help` (glab on
  this machine) says `-R` accepts "the full URL or Git URL". The URL still reaches the CLI
  only through `_forge_url`, so it starts with `https://` and can never be a flag. A URL
  with no MR path, or with a user or a token before the host, keeps today's
  `glab mr list --source-branch=…` fallback, so no credential is printed.

---

# Build Plan

Tasks are ordered by dependency. Tests are tasks.

- [x] T001 — Red tests: the nested layout (cwd in a nested repo and in a linked worktree under an umbrella with the settings file) prints `cd <nested>`; cwd outside any repo prints `cd <settings dir>`; the sweep's script follows the same rule; the rerun's fallback main worktree is the nested repo; the glab view line carries `-R <project URL>`, quoted, for the `/-/` and the old URL form; a non-https URL never reaches glab; the gh line is unchanged — file(s): `shipgate/tests/test_closeout.py` — done when: the new tests fail on 0.47.0.
- [x] T002 — The fix: `repo_dir`, `facts["repo_dir"]`, the fallback main worktree, `_glab_mr` and the `-R` view line — file(s): `shipgate/scripts/_journal/closeout.py` — done when: T001's tests pass and the three suite runs pass.
- [x] T003 — Version 0.47.1 and the CHANGELOG entry — file(s): `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `shipgate/CHANGELOG.md` — done when: both versions read 0.47.1 and the three suite runs pass.

## Deviations & notes (filled during implementation)

- T001: the new tests were red on 0.47.0. `TestTheStreamRepository` (7 tests): 3 failed on
  the `cd` line or the fallback `git -C <umbrella>`; the 4 others pass on 0.47.0 by design
  (the umbrella and no-repo cases pin today's behaviour). The `TestObserveScript` unit tests
  errored on the renamed `repo_dir` key; with the old key, 0.47.0 printed
  `glab mr view 2 -F json` (no `-R`). The repro script printed `cd <tmp>/umbrella` before the
  fix and `cd <tmp>/umbrella/nested` plus `glab mr view 2 -R
  https://gitlab.example.invalid/group/project` after it.
- T002: `_glab_mr` also refuses a path whose project part has a `-` segment
  (`https://<host>/-/merge_requests/2`), so it never prints `-R https://<host>/-`.
- Suite after T002 and T003 (temporary HOME and CLAUDE_CONFIG_DIR): `test_[a-i]*` 981 tests
  OK (1 skipped), `test_j*` 1,190 OK, `test_[k-z]*` 744 OK (1 skipped).

## Review round 1

The review Workflow (run `wf_221e0e71-240`) ran 3 lenses (correctness, simplicity+security, shape) on the working tree: 16 findings, 14 after dedupe, 8 survivors, 6 below the floor of 60, 0 refuters (no BLOCKER or HIGH). The security lens checked the quoting of the `cd` path, the `-R` value and the MR number, and found each one quoted or digits only; its one finding is F3.

- F1 MEDIUM `_journal/closeout.py:359` — `repo_dir` repeated the `.git` walk of `config_candidates`; the walk is now `nearest_repo` in `_journal/project.py`, and both call it (the simplicity lens reported the same at `:360`, LOW 70).
- F2 MEDIUM `_journal/closeout.py:344` — `_glab_mr` returned an anonymous `(str, str)` read by position; it now returns the `GlabMr` NamedTuple with `iid: int` and `project_url: str`.
- F3 MEDIUM `_journal/closeout.py:356` — the project URL kept the userinfo of the MR URL, so a token would print in the script; a URL with `@` in its host part now falls back to `glab mr list`, pinned by a new test.
- F4 LOW `_journal/closeout.py:352` — `\d` matched non-ASCII digits; the pattern is now `[0-9]+`, pinned by a new test.
- F5 LOW `_journal/closeout.py:350` — `_glab_mr` checked the `https` scheme a second time after `_forge_url`; the check is removed, and the function builds its `https://` value itself.

### Rejected findings

- `_journal/closeout.py:386` (MEDIUM 70): deferred, not rejected. `observe_script` takes `facts: Dict[str, Any]`, an open `kind` and an open `forge`; that shape dates from 0.30.0, this fix keeps it, and both callers and the tests pin the `repo_dir` key.
- `_journal/closeout.py:592` (MEDIUM 45): the forge evidence and the git evidence can come from two repositories when the session runs in another repository than the MR's project; the issue defines the working directory as the stream's repository. Open for the lead.
- `_journal/closeout.py:838` (MEDIUM 40): the sweep observes one repository for every stream; that is the sweep's design since 0.30.0, and the fix only moves the repository from the settings directory to the working directory's.
- `_journal/closeout.py:617` (LOW 35): the rerun's fallback main worktree reads the rerun's working directory; the observe run and the rerun are one session's consecutive calls.
- `_journal/closeout.py:417` (LOW 35): glab may send its credentials to any host whose name contains `gitlab`; `forge_from_url` chose glab by that rule before this change, and glab sends a token only to a host it is configured for.
- `_journal/closeout.py:353` (LOW 30): a blank or odd project segment still gives a `-R` value that glab rejects; glab then fails loudly and `forge.json` reads as not observed.

## Review round 2

The orchestrator re-reviewed the fix diff alone: two code files and one test file. Each round 1 finding is closed at its location: F1 by `nearest_repo` in `_journal/project.py` and its call in `config_candidates`, F2 by `GlabMr`, F3 by the `@` check and `test_a_user_or_a_token_in_the_mr_url_never_reaches_glab`, F4 by `[0-9]+` and `test_an_mr_number_is_ascii_digits_only`, F5 by the removed scheme check. `config_candidates` walks the same chain as before, and its tests in `test_journal_handoff.py` pass. The full suite passed in three runs: 983 tests (1 skipped), 1,190 tests, 744 tests (1 skipped). No new finding.

## What changed

- A session in a nested repository that uses its umbrella's settings now closes out its own repository: the observe script's git steps, and the worktree and branch commands, run in the working directory's repository.
- `journal.py sweep` observes the same repository.
- The GitLab view names the MR's project (`glab mr view <n> -R <project URL>`), so glab no longer guesses it from the current directory.
- A recorded MR URL with a user or a token never reaches the printed script.
