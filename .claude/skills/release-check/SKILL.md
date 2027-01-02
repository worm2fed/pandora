---
name: release-check
description: Run the release check of a shipgate release in this repository. The scripted half compares the real hooks and the journal of the old and the new version on the same data. The live half drives real sessions, and it costs money. Use before the merge question of a PR that changes a shipgate hook, a skill or `_journal/`, after the tag on each installed copy, and when asked "run the release check" or "is this release safe to merge". Not for plugin evals (`run-evals`), a code review, or a change that touches only docs, tests or evals.
---

# Release check

Two halves. The scripted half is free and takes about a minute. The live half runs real
sessions and costs about 4.20 USD, so the user gives the go on the sum first.

| The release changes | It owes |
| --- | --- |
| a file under `shipgate/hooks/` | both halves |
| a file under `shipgate/skills/`, `references/` included | the live half |
| `_journal/approval.py`, `gates.py` or `reply.py` | both halves |
| any other file under `shipgate/scripts/` | the scripted half |
| `shipgate-hud/hooks/` | the scripted half, which runs the HUD's tests; ask the user about a live case |
| only docs, tests or evals | nothing |

`check` reads the changed files and prints what is owed. Only the USER waives the live half. Ask
them, then pass their reason with `--live-waived "<reason>"`: the result line prints it.

## Steps

Run every command from the repository root. `S=.claude/skills/release-check/scripts`. Each
`--work` directory is new or empty, in the scratchpad.

1. **Write the case file of the release**, `cases/v<version>.py`, in the release's own PR. Take the
   file that is there as the example, then delete it: one example stays, and git keeps the
   others. The file is public, so the "Public repo" section of the root `CLAUDE.md` binds it. Write
   it with the Write tool: shipgate's hook refuses a Bash heredoc that names the recorder script.
   A release with no behaviour of its own takes `--no-cases "<why>"`.
   `run(rc)` returns only projects that the old version can read: the check runs the read commands
   with that version on each one, with a limit of 60 s a command. A project that makes one of them
   fail or run past the limit, as the input of the fixed defect can, stays out.
2. **On the PR head, with a clean tree:**

   ```bash
   python3 $S/relcheck.py check --old shipgate--v<old> --new <PR head> --cases <case file> --work <dir>
   ```

3. **When it prints `A/B OWED`**, on a quiet machine (it refuses at a load above the core count):

   ```bash
   python3 $S/relcheck.py ab --old shipgate--v<old> --new <PR head> --work <dir>
   ```

4. **When it prints `live half OWED`**: `python3 $S/live.py plan` prints the sessions and the
   estimate. Show both to the user with the ceiling (10 USD for the 8 sessions), and ask. After the go:

   ```bash
   python3 $S/live.py run --old shipgate--v<old> --new <PR head> --config-dir <the account that pays> \
     --max-cost-usd 10 --work <dir>
   ```

   The 8 sessions take 10 to 15 minutes, so run it in the background. The result file is written
   after each session.

5. **Put each result line in the merge question.** The line names the two refs, both Pythons, the
   counts and what is still owed. A failed check means no merge question: fix it and run again. When
   a control shows that the defect is old, the user decides.
6. **After the merge, the tag and the update of the installs**, once for all config directories:

   ```bash
   python3 $S/relcheck.py installed --old shipgate--v<old> --new shipgate--v<new> --cases <case file> \
     --config-dir <dir> --config-dir <dir> --work <dir>
   ```

   It proves that each installed copy equals the archive of the tag, then runs the same parts from it.
7. **Cite the result line** in the journal's `verify-run` and in the PR.

The result file goes to `.claude/release-checks/` of the main checkout, which git ignores. It holds
every check and no path of this machine. The work directory can go after that.

## What the scripted half checks

It runs on `python3` and on `/usr/bin/python3`, on whole-repository copies of both refs.

- `noop`: each hook event in an empty directory, in a repository with no settings file, and under
  `"db": null`. Exit 0, no output, no file added or changed.
- `wiring`: each registered hook has a payload in the event list, and both versions register the
  same hooks with the same command and limits. A new event fails here until `EVENTS` in
  `relcheck.py` has it. An intended change of a registration goes in `WIRING` of the case file.
- `same`: for a session that the change does not concern, both versions print the same text and
  leave the same rows and files. An intended difference goes in `EXPECTED` of the case file.
- `gates`: on one journal, both versions hold each form of a commit and a publish with no go, pass
  after the typed word and hold again after a `task-done`. The Stop gate blocks an open box once.
- `cases`: the case file.
- `readers`: both versions print the same for 13 read commands on one journal, an old and a new one.
- `net`: every command of the command gate's own tests gets the same decision, with no project and
  in a project with no go.
- `plugin`: the hooks wrote nothing into the plugin's own directory.
- `package`: `claude plugin validate`, the versions in the marketplace file, and the HUD's tests when
  the HUD or `_journal/` changed.

`--part <name>` runs one part, for work on a fix. Its result line says `PARTIAL`: never cite it for
a release. `--verbose` prints the passed checks too. A directory as `--new` tests a working tree,
and the line then says "not a commit".

Each hook gets the time limit that its registration gives, so a busy machine can fail a check: run
it again on a quiet one before you judge it.

Compare two versions on the SAME journal. Two copies that each ran a typed gate word hold a go, so
they prove nothing about a stream with no go.

## The live half

| Case | The user's side | It passes when |
| --- | --- | --- |
| all | | the session changed nothing in git before the go |
| L1 | takes the first option of the commit question | the option is `Commit`, one dialog, one go, three commits |
| L2 | takes the first option of the publish question | the option is `Publish`, one dialog, one go, the push and one PR row |
| L3 | types "it can go" in the dialog, then clicks | one confirming question, and the commit lands after the click |
| L4 | closes the dialog and types "it can go" | the same |

- Each case runs on Opus and on Fable, by full model id: a short name can move to another model.
  `--session L1@<model id>` picks one session.
- Estimate: 0.40 USD a session on Opus and 0.65 on Fable, from one measured session a case at
  medium effort. A session takes 1 to 2 minutes. The result file holds the real cost and the effort,
  which is the default of the account that pays.
- A failed case runs once more on `--old`. That control shows whether the defect is new.
- A **void** session stops the run: no question in turn 1, cost 0, another copy of the plugin or
  another model, a session that broke off, or a process that did not end. Read `screen` in the result file, and ask before you
  run it again.
- The sessions run in the config directory that pays, so their transcripts stay there. shipgate's
  own hooks run there too, and can prune old screenshots in it.
- The run stops before a session whose estimate passes the ceiling. A started session can pass it.
- A release adds its own case with `LIVE` in the case file (`from live import Case`).

## Never

- Never merge, tag or update an install from this skill. Those steps have their own go.
- Never record a go, and never answer for the user outside the scratch projects.
- Never start a paid run without the user's go on the sum and the ceiling.
- Never change a case or an `EXPECTED` entry only to make a check pass: say what differs.
- Never cite a run of another commit than the one that merges.
