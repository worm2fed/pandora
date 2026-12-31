# CLAUDE.md — pandora

pandora is a **public** plugin marketplace (`shipgate/`, `shipgate-hud/`, `astrolabe/`). Each
plugin is its own deliverable with its own version; its `README.md`, `CHANGELOG.md` and
`.claude-plugin/plugin.json` are authoritative for what it does.

## Public repo — nothing employer- or customer-specific

Everything committed here is world-readable. Plugins are developed against private
projects, and evidence from those projects is what improves them — but the evidence must
not travel into the repo. Never write into any file here (docs, skills, agents, tests,
fixtures, examples, ADRs, PRDs, worklogs, changelogs, commit messages):

- an employer, customer, product or project name, or its domain / hostname;
- a tracker reference from a private project (issue ids, MR/PR numbers,
  epic slugs, board names);
- branch or stream names, file paths, repo names or usernames from a private checkout;
- people's names or handles (including the maintainer's, in fixtures);
- incident details specific enough to identify the project.

Write the generic form instead: "a production project", "the reference export", `#1234`,
`feature/x`, `fix/1290-date-off-by-one`, `user@alice`. Measurements from private journals
are fine as **counts and sizes only**. Raw exports and any file that carries private data
live outside the repo (the session scratchpad, or `.claude/` which is gitignored for the
journal db only — check before assuming).

Before finishing any change, grep the diff for the private project's name, its tracker id
pattern and its paths; treat a hit as a blocker, not a nit. `shipgate/tests/test_private_forms.py`
checks every tracked file for home paths, session ids, terminal and person labels and mail
addresses, and for the names in `PANDORA_PRIVATE_NAMES`, but it does not read a new file
before `git add`.

## Working here

- shipgate's tests run with `python3 -m unittest discover -s shipgate/tests` from the repo
  root (never `-t .`: `shipgate/tests` has no `__init__.py`; test modules import each other
  by plain name). The suite also runs as three parts by file pattern:
  `-p 'test_[a-i]*.py'`, `-p 'test_j*.py'` and `-p 'test_[k-z]*.py'`. The first part takes
  about 430 s. When it runs past a 600000 ms timeout, run it as two slices:
  `-p 'test_[a-g]*.py'` and `-p 'test_[h-i]*.py'`. The second (the j-part) takes about 660 s,
  so run it as three slices from the start: `-p 'test_journal_[a-h]*.py'`,
  `-p 'test_journal_[i-z]*.py'` and `-p 'test_journal.py'`. The slices of a part take every
  file of it once, so their counts add up to the part's. On a machine with 8 or more cores, up
  to three parts or slices can run at the same time in one call, in the form that shipgate's
  `verify` skill gives. On a 10-core machine the whole suite took 592 s in two such calls (the
  first three slices, then the other three, in file order), and 1,238 s one by one. When a
  part fails there, run that part again alone before you judge it: some tests have time
  bounds. The main session runs the first two parts itself, with that timeout: a subagent's
  Bash call that runs past 180 s moves to the background, and the journal then does not
  observe the run. A main-session run moves to the background too when a message arrives while
  it runs: run that part again in the foreground before you cite it. A run of one module takes
  seconds and is not limited by this.
  shipgate's scripts stay Python 3.9 compatible (no `match`, no runtime `X | Y`).
- astrolabe's tests run with `python3 -m unittest discover -s astrolabe/tests` from the
  repo root. They pin rule headings, each rule's anchor phrase and the pointers between
  files; a reword of an anchor phrase updates its test. Their private-name test checks
  generic forms only, unless `PANDORA_PRIVATE_NAMES` (comma-separated, set in your shell,
  never committed) names the private projects to look for.
- Every shipgate test module starts with `import _sandbox` (ADR 0044; `test_sandbox.py`
  checks it). It points `HOME` and `CLAUDE_CONFIG_DIR` at a temporary directory for the
  whole test process. It stops a process the test process starts when either variable
  starts with `~` or is an absolute path outside the system temporary directory. Both
  variables matter: a `flow-started` append, a terminal append, a screenshot capture and
  `journal.py screens --prune` prune the evidence root under the Claude config directory
  (ADR 0031), and every hook reads the user's settings there. The Bash hooks write the run
  log under `$HOME/.claude/shipgate/runs`, whatever `CLAUDE_CONFIG_DIR` says, and the first
  two appends prune it (ADR 0032, amended by #81). A test still gives a process its own
  temporary directories when it needs isolation from other tests, as `run_journal` in
  `shipgate/tests/test_journal.py` and `run_hook` in `shipgate/tests/test_hooks.py` do.
  The sandbox also pins `python3` and `node` to their real binaries, first on `PATH`, so a
  version-manager shim still runs under a temporary `HOME` (ADR 0044, amended by #118). A
  test that starts `python3` or `node` by name under its own `PATH` builds that `PATH` from
  `os.environ["PATH"]`, to keep the pins.
- A shipgate test of code that finds a directory from the working directory (the project
  root, the repository, the config layers) uses a nested layout: an umbrella with
  `.claude/shipgate.json` and a nested repository below it, the working directory in the
  nested one. With one directory as both the settings directory and the repository root,
  a test cannot tell them apart (#102; `TestTheStreamRepository` in
  `shipgate/tests/test_closeout.py`).
- An in-process hook test runs the `_common` that the test process already imported, not
  the `_common` of a plugin copy. So the test takes a path that `_common` computes (the
  manifest, the plugin root) from `_common.__file__`, not from the copy
  (`TestNoManifestRead` in `shipgate/tests/test_session_end.py`).
- A shipgate hook test that writes a go request in another session's name runs
  `journal.py` with `CLAUDE_CODE_SESSION_ID` set to that session, as `ReplyHookCase.request`
  does. The `journal()` helper in `shipgate/tests/test_hooks.py` inherits the parent
  shell's session id, and `append` refuses a go request whose actor label names another
  session (`TestRecorderInALeadSession`, #149).
- A module of `shipgate/scripts/_journal/` imports at top level only what an earlier
  module of the package already imports, and loads the rest on first use: every
  `journal.py` call, the hooks' calls included, imports every module.
  `TestShapesImportCost` in `shipgate/tests/test_journal_shapes.py` pins this for `shapes.py`.
  Measure a start-time change as an A/B of two copies of the plugin. Alternate the two
  copies, drop a warm-up round, and run the A/B twice: a difference near the bar can flip
  between runs (#142, a bar of +5 ms: +4.0 ms, then +5.3 ms, on an 11 to 22 ms spread).
  Check `uptime` first. In a later A/B, a load average above the core count gave paired
  medians from -7.2 to +2.4 ms; on a quiet machine, four runs gave -1.0 to -1.6 ms.
  Before you change code for it, split the cost in-process.
- A read-only open of a WAL database opens with `mode=ro` and falls back to `immutable=1`
  when the open or its first read fails (`_open_ro` in `shipgate/scripts/_codegraph.py`,
  `open_read_only` in `_journal/store.py`). With no `-wal` and `-shm` file, `mode=ro`
  fails on the SQLite that macOS ships with `/usr/bin/python3`, and leaves both files
  behind on other builds. Run its test on `/usr/bin/python3` too. The SQLite of
  `/usr/bin/python3` also keeps both files after the last close, and with them a journal in a
  read-only directory opens and takes a row. So a test of a journal that cannot be opened runs
  `PRAGMA wal_checkpoint(TRUNCATE)` and removes both files first
  (`TestLeadContextLineOnABrokenJournal` in `shipgate/tests/test_hooks.py`, #167).
- A path that comes from a settings file (a checkout writes it) resolves inside
  `except (OSError, RuntimeError, ValueError)`. `Path.resolve()` raises ValueError on a NUL,
  and RuntimeError on a symlink loop before Python 3.13 (`journal_path` and `_display_path`
  in `shipgate/scripts/_journal/project.py`). A test for it runs on `/usr/bin/python3` too.
- A new read in `journal.py authorize` can turn a hold into a pass: the command gate passes a
  command when `authorize` fails or takes more than 5 seconds (ADR 0023 §15;
  `AUTHORIZE_SECONDS` in `shipgate/hooks/pre_tool_use.py`). So such a read is bounded, never
  raises, and has a test through the real hook with slow and broken inputs, not only with
  raised errors (`TestNoFileReadTurnsAHoldIntoAPass` in `shipgate/tests/test_hooks.py`). In
  #106 one setting read through `project_settings` also parsed every `shipgate.md`, and a
  heading with 1,500 inner spaces took more than 5 seconds. Each hook path that reads a
  setting through `project_settings` pays for that parse. So a new one reads the setting only
  after its cheap checks: the newest row, its session and the stream (`lead_advice` and
  `nudge_line` in `shipgate/scripts/_journal/handoff.py`, #167, #182). Since #182 the parse
  takes time in proportion to the file, but for the compile of a `Fix pattern` (next bullet), and
  1 MB of empty lines still takes 4 to 6 seconds. A slow heading no longer shows which path parses
  a config, so a test audits the files that `journal.py` opens (`TestWhichCallsOpenAConfigFile` in
  `shipgate/tests/test_hooks.py`).
- `re.compile` on a text from a file raises more than `re.error`: OverflowError or ValueError (a
  huge repeat count), RecursionError (deep nesting), ValueError (`(?a)(?u)x`) and, on 3.9.6,
  RuntimeError (`(?(2))`). So a read that must not raise uses `_compiles` in
  `shipgate/scripts/_config.py` (#182). The compile is not linear: two alternatives with one long
  common prefix take 0.5 to 0.9 s at 100 KB and more than 20 s at 1 MB.
- A test that a parser takes linear time runs each input in a process of its own with a wide limit
  (20 s), which also ends a red run. The input is so large that the slow form runs past the limit:
  see it red first. It never takes a ratio of two short times: in #182 three false ratios of 7 to
  12 under load were 2.0 alone. A new pattern in `_config.py` needs a worst input in `PATTERNS` of
  `TestTheReadersAreLinear` (`shipgate/tests/test_config.py`), and a new loop needs one in `CASES`:
  the guard sees `re` calls only. A text that states a worst time takes it from the slowest input
  that any probe found, empty lines included: the design of #182 had not measured them, and its
  time for 1 MB was too low.
- A rewrite of a pattern that must keep its result keeps the old pattern in the test as the
  reference (`TestTheReadersMatchTheOldPatterns` in `shipgate/tests/test_config.py`). Each literal
  of the pattern is in the generated lines or in a named case. Each upper count, and each function
  that uses the reader, has a named case. In #182 the first tests compared every line of up to 5
  tokens and 5,000 random longer ones for each reader, and still missed 7 of 55 planted defects.
  Among the gaps: the `+` marker, the `–` separator, a label of four words and the wrapped lines of
  `title_bullets`.
- A text line that a model may reuse as a path (a script's output, a skill's example) ends
  in that path, or in words with no `/` and no `.`. A path that is not one plain word goes
  in `--json` only. In #164 a session gave `sqlite3` the last word of `config db`, the
  settings file's path, and `sqlite3` created an empty database.
- Apple's `/usr/bin/python3` sets `sys.pycache_prefix` to
  `$HOME/Library/Caches/com.apple.python`. A test that audits every file a process opens
  allows the standard library's mirror under that prefix (`audit_driver` in
  `shipgate/tests/test_hooks.py`). A test that asserts no write under a relative `HOME`
  runs the process with `PYTHONDONTWRITEBYTECODE=1`. `PYTHONPYCACHEPREFIX` gives every
  Python a prefix, so such a test can fail on any Python, not only on Apple's (#144).
  `audit_driver` writes its list in a `finally`, because a hook can end with `sys.exit`. An
  empty list also comes from a driver that did not report, so a new audit test needs a control
  that sees a file or a process (#167).
- A test that takes a snapshot of a scratch repository sets `maintenance.auto` to `false` and
  `gc.auto` to 0 before its first commit: `git commit` starts maintenance in the background,
  and its lock file comes and goes in the snapshot (`make_repository` in
  `.claude/skills/release-check/scripts/_lib.py`).
- A test of a shell line that a skill gives runs the line in `sh`, `bash` and `zsh`: they
  differ. In `cd d && one & two`, bash and dash run the `cd` in the background with `one`, so
  `two` stays in the old directory; zsh moves both. `sh` can be bash, dash or zsh, so a test of
  one shell's behaviour names that shell, never `sh` (`shipgate/tests/test_parallel_form.py`,
  #173).
- A pinned text that changes in the same step as its code is still seen red: extract the base
  commit with `git archive <base> | tar -x -C <scratch dir>`, copy the new test modules into
  it, and run them there. Extract the whole repo: a test that reads a file outside its plugin
  fails in a copy of the plugin alone. Never revert the worktree to see red.
- A sample in `shipgate/tests/test_private_forms.py` is invented, and joined from parts so
  that the file holds no form itself. A real value that the test found never goes into a
  sample, also not behind a character that hides it from the pattern (#177).
- A check that compares two versions also asserts that its base works: two versions that are
  broken in the same way print the same text. Trust a new fixed part of `release-check` only
  after a planted defect made it fail: in its review round 1, 24 of 36 planted defects passed
  while its own tests were green (`shipgate/docs/prd/release-check-skill.worklog.md`).
- A before-and-after count uses one unit on both sides and shows the trend before the change.
  Take it from `journal.py retro` when it has the count: it reads both windows the same way.
  #106 compared 57% of all commit gos with 59% of pairs of gos; on pairs it was 72% and 59%. A
  habit can also stop before the change: 0 of the last 30 deviations before the refusal had no
  `kind` (`shipgate/docs/research/2026-12-26-pstack-review.md`, section 6).
- A move of skill text into `references/` keeps every word: compare word counts against
  `main` after each move. Only cross-references may change; the worklog names each one.
- A cut to fit a skill's size budget keeps every glossary term (`shipgate/docs/glossary.md`)
  and every phrase another doc quotes: grep each cut phrase first (#150: a cut of "very"
  broke the term "very mechanical"). A raise of a `SIZE_BUDGETS` entry amends ADR 0041 §2
  and the skill-diet PRD's SC-003 in the same change: a size test checks that both name
  each budget.
- A form that a hook reads word for word is stated in each skill text that asks for it, not
  only by a pointer to a reference: a session can load one skill and never open the
  reference. In #106 `implement` named the header of the commit question and pointed to
  `review` for the rest. One model then labelled the first option `Go` in 4 of 4 sessions,
  and `Commit` in 4 of 4 once the text named it.
- Plugins are independent: read the plugin's own `README.md` / `CHANGELOG.md` before
  editing it; do not assume one plugin's conventions apply to another.
- shipgate's settings for this repo are in `.claude/shipgate.json`, and its config (behaviour
  in words) is `.claude/shipgate.md`; the journal is `.claude/shipgate.db` (local,
  gitignored). shipgate reads each `- <Label>: <action>` bullet under "Close-out" in
  `.claude/shipgate.md` as a step and asks it at every close-out, so a rule that is no step
  goes in another section (`TestThisRepoConfig` in `shipgate/tests/test_closeout.py` pins the
  two steps).
- A behaviour change to a plugin bumps its version in `<plugin>/.claude-plugin/plugin.json`
  and the matching entry in `.claude-plugin/marketplace.json`, in the same change.
- A PR that changes a shipgate hook, skill or script gets the release check before its merge
  question: the project skill `.claude/skills/release-check/`. It holds the script, the live
  cases with their cost, and the case file that each release replaces with its own.
- Every shipgate release gets a git tag `shipgate--v<version>` on the PR's merge commit on
  `main`: run `claude plugin tag --push` in `shipgate/` once that commit is on `main`. The
  tags up to v0.38.0, and v0.39.0, sit on their bump commits.
  shipgate-hud declares `shipgate >=0.32.0`, and Claude Code resolves that range against
  these tags: it takes the highest tag in the range, so an untagged release never reaches a
  HUD user. shipgate-hud releases are tagged too:
  `shipgate-hud--v<version>` on the PR's merge commit on `main` (v0.12.0 sits on its bump
  commit), by `claude plugin tag --push` in `shipgate-hud/`.
- Release notes have one home. A plugin with a `CHANGELOG.md` keeps them only there; its
  `README.md` links to the changelog and never copies entries, because copies drift.
  astrolabe has no `CHANGELOG.md`: its notes live in its `README.md` "Status" section,
  newest first, and its ReleaseTest pins `v<version>` in that `README.md`.
  A `CHANGELOG.md` entry is for a person who upgrades, and it has one form
  (`shipgate/docs/adr/0057-the-changelog-is-written-for-a-person-who-upgrades.md`;
  `shipgate/tests/test_changelog.py` checks it for both plugins):
  `## <version> — <date of the merge>`, newest first; one or two sentences that say what the
  release is, with its links (`[#106]`, `[ADR 0023]`, defined at the end of the file); then
  bullets under **Upgrade**, **Added**, **Changed**, **Fixed** and **Removed**, in this order,
  each only when it has a bullet. One bullet is one change: what changes for the user, and what
  they must do. What they must do and what stops working go under **Upgrade**. The cause, the
  evidence and the tests stay in the issue, the PR and the ADR. When the merge slips a day,
  correct the date before the merge; after it, the heading never changes. A test pins the form,
  never a sentence of the changelog.
- Hooks under `<plugin>/hooks/` run on every user's machine in every project they open:
  the no-op-when-not-applicable path is a correctness requirement.
