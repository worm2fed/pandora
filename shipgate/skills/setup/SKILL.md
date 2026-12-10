---
name: setup
description: Bootstrap or reconfigure shipgate in a project: detect its shape, interview with defaults, write `.claude/shipgate.json` and `.claude/shipgate.md`, and create the flow journal. Re-run it to change a setting or to move the legacy lines of an older config.
disable-model-invocation: true
---

# Setup

One pass turns an un-bootstrapped checkout into a shipgate project. It writes the settings
file that the hooks, the scripts and the skills read, the prose config the model reads, and
the journal both write to. The alternative is what users do today. They copy
`config-template.md` by hand, fill in placeholders they can't evaluate yet, and never create a
journal at all.

Two files, two roles (ADR 0028). A **setting** is a value from a fixed set (`autonomy`,
`writing_style`, `artifact_homes` and the rest of `${CLAUDE_PLUGIN_ROOT}/settings.schema.json`).
Settings live in the project settings file `.claude/shipgate.json` and in the user settings
file `$CLAUDE_CONFIG_DIR/shipgate.settings.json` (else `~/.claude/shipgate.settings.json`).
The config `.claude/shipgate.md` holds behaviour in words only. Setup never writes a setting
into a config. `journal.py config` prints every setting with its source.

**Detect first, ask second.** Read everything you can read from the repo. Then show the user
what you found, so they only have to *correct* it. A setup that interrogates the user about
things `git remote get-url origin` already answers is a worse setup.

## Step 1 — Detect

Run these before asking anything. Report the findings as a short list:

- **Git root** — `git rev-parse --show-toplevel`. Not a git repo? That alone is no reason to
  stop, because an umbrella root is often a plain folder (next bullet). Stop, and say so, only
  when the directory is no git repo **and** holds no nested repos. shipgate's branching, forge,
  and artifact conventions all assume one.
- **Umbrella layout** — nested repos (`ls -d */.git source/*/.git packages/*/.git 2>/dev/null`).
  If nested repos exist, this is an umbrella, whether or not the umbrella root is itself a git
  repo. Config, settings file and journal belong at the **umbrella root**, because features
  span services. Branches never belong there. Flag the umbrella: it decides what "the repo"
  means for the rest of setup. In a plain-folder umbrella, the forge and integration-branch
  detection below run inside a nested repo, not at the root. The scripts use the settings file
  at the root to find the umbrella's config from inside a nested repo. A settings file inside
  a nested repo would mark a second project root there; setup never writes one.
- **Forge** — `git remote get-url origin`. `github.com` → the `forge` setting `github`
  (`gh`, PRs). `gitlab` → `gitlab` (`glab`, MRs). Anything else, or no remote, is a question.
- **Integration branch** — git's default branch:
  `git symbolic-ref --short refs/remotes/origin/HEAD`, falling back to
  `git remote show origin`. **Never assume `main`**. Plenty of repos are on `master`.
- **Existing config** — `.claude/shipgate.md` and `.claude/shipgate.json`. Either present ⇒
  **update mode** (Step 4), not a fresh write.
- **User files** — does the user settings file exist? Does the user config
  (`$CLAUDE_CONFIG_DIR/shipgate.md`, else `~/.claude/shipgate.md`) exist? Existence only; the
  interview offers to write them (Step 2).
- **Python 3** — `python3 --version`. The journal requires it. Its absence is not fatal (see
  Degradation).
- **Existing artifact homes** — does `docs/prd/`, `docs/adr/`, `docs/`, or a wiki/vault dir
  already exist and hold pages? An existing convention beats the default. Propose what's there.

## Step 2 — Interview

Use `AskUserQuestion`, and batch related questions. Give each option your recommendation and
one line of reasoning. Keep it short enough that accepting every default is a valid path
through. Cover only what detection could not settle. Each answer below names the setting it
fills, or the config section for an answer in words:

- **Artifact homes** (`artifact_homes`, `ledger`) — PRDs (default `docs/prd/`), ADRs (default
  `docs/adr/`), worklogs beside the PRD as `<name>.worklog.md`, the ledger (default
  `docs/ledger.md`). Pre-fill from what you found on disk.
- **Journal** (`db`) — on (recommended) or off, and where:
  - `.claude/shipgate.db` *(default)* — travels with the checkout, disposable, gitignored.
  - `~/.local/share/shipgate/<project>.db` — survives a re-clone, one place to back up.
  - a custom path — for anything else. Never put it inside a container bind mount, because
    SQLite corrupts there.
- **Autonomy** (`autonomy`) — `ask` *(default)*: every gate question goes to the user.
  `executive`: the orchestrator answers routine gate questions itself and records them. It
  escalates only the cases in `feature`'s executive contract, plus the **Extra escalations**
  line of the config's Autonomy section (words, so it stays in the config).
- **Worker guardrails** — any hard rules for this repo that a worker must never compress.
  Examples: a build script that belongs to CI, a generated directory never edited by hand, a
  schema dump refreshed by one command, the read-only lint gate to use instead of a fixer.
  The built-in worker discipline in `model-tiers` already covers staging, `--no-verify`,
  repo-wide formatters, spend limits and comments, so don't repeat those. Write one
  imperative line each into the config's **Worker guardrails** section. Worker briefs paste
  that section verbatim. A rule that lives only in the user's head is a rule no worker will
  ever see.
- **Orchestration** (`orchestration.review`, `orchestration.explore`) — how the Review and
  Explore fans run. `agents` *(default)* is the hand-driven Agent fan. `workflow` runs the fan through the `Workflow` tool and a bundled
  script. With `workflow`, findings come back schema-typed and verified, and the raw reports do
  not enter the session's context. Recommend `workflow` for Review when the `Workflow` tool
  appears in the session's tool list, because that fan is the one that pays off. Leave Explore
  on `agents` unless the user wants both. Either way, the phase falls back to `agents` when
  the tool is absent.
- **Writing style** (`writing_style`) — `plain` *(default)*: the PRD, ADR, worklog, ledger
  lines, MR/PR body and tracker comments keep the prose style the project has today. `ste-80`: they follow the same
  "Writing for people" rule the reports already do (short sentences, common words, one term
  per concept, every fact kept). Offer it. Never recommend it over a team's own style.
- **UI files** (`ui.globs`) — ask only when the project has a web frontend: HTML templates,
  style sheets, or a component framework (React, Vue, Svelte, Angular) in its dependencies.
  Recommend globs for the directories that hold those files, such as `web/templates/*`. A
  bare extension glob also matches files that draw no screen, so prefer directories. With
  globs set, a task that touches a UI file needs a screenshot at each width of `ui.widths`
  before `task-done`, because its tests can pass while its screen is wrong. A project with
  no web frontend gets no question, and the default `[]` keeps the check off.
- **Anything detection flagged as ambiguous** — umbrella layout confirmation, a tracker living
  in a different project than the code, an unrecognized forge.

**Do not walk the user through every template section.** Sections nobody cares about get a
sensible default or get deleted. An absent section or setting *means* the built-in default,
which is the whole point of the template. The user can add the watcher, style skill, debug
sources, epic workflow and the rest later by editing the config.

**Then offer the user files, once per setup run, on a machine with no user settings file.**
Check that the user settings file exists; this check needs existence only, not its content.
The existence check is the only memory of the offer: a declined offer leaves no file, so a
later `setup` run offers again. When there is no user settings file, offer once in this run,
with `AskUserQuestion`, to write the answers that are personal:

- to the user settings file: `autonomy`, `writing_style`, `orchestration`, and `code_graph`
  and `handoff` when the user set them;
- to the user config, as words: the Library docs line of the Code tooling section, the
  Extra escalations line of the Autonomy section, and the ledger's promotion target for
  preferences.

The user accepts or declines. On a yes, write those answers to the user files, and leave them
out of the project files. Never copy a user value into a project file. A setting resolves per
key, nearest first: the project settings file, then the user settings file, then the default.
The user settings file never sets a `project`-scope key (`db`, `ledger`, `artifact_homes`,
`enforce`, `code_signals`, `forge`, `ui`); `journal.py config` reports one that it holds and
ignores it. Never create the user config directory: write a user file only where that
directory exists.

## Step 3 — Write

Order matters. Never leave a settings file pointing at a database that was not created.

1. **`.claude/shipgate.md`** — a lean file of behaviour in words, with the section names and
   keys of `${CLAUDE_PLUGIN_ROOT}/config-template.md`:
   - a one-line title: `# shipgate configuration — <project>`;
   - the sections the interview filled with words (Worker guardrails, Extra escalations,
     Branching, the Forge & tracker prose, page conventions, promotion targets), and no
     others. **Delete the sections that don't apply** rather than leaving them empty;
   - `- Key: value` bullets only. No template comments, and no prose that explains the
     plugin;
   - no setting. A value from a fixed set goes into the settings file (item 3).

   The template's comments and the README are the homes of the explanations, so the config
   does not repeat them. No `<angle-bracket placeholder>` may survive into the written file,
   because the skills will follow a placeholder literally as an instruction. When no section
   has words to hold, write no config.
2. **Initialize the journal** (skip if declined or no `python3`):
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" --db <chosen-path> init
   ```
   For a global/custom path, create the parent directory first. Confirm the file exists before
   continuing. If `init` fails, stop and report. Do not write a settings file.
3. **`.claude/shipgate.json`** — the project settings file, version 2:
   ```json
   {
     "version": 2,
     "db": ".claude/shipgate.db",
     "ledger": "docs/ledger.md",
     "artifact_homes": { "prd": "docs/prd/*.md", "adr": "docs/adr/*.md",
                         "worklog": "docs/prd/*.worklog.md" },
     "enforce": { "stop_gate": true, "auto_capture": true, "command_gate": true },
     "autonomy": "executive",
     "orchestration": { "review": "workflow" },
     "forge": "github"
   }
   ```
   Keys in the order of `settings.schema.json`. Always write `version`, `db`,
   `artifact_homes` and `enforce` in a journaled project: the hooks capture artifacts only
   by the homes this file names. Write `forge` from detection. Write each other setting only
   when its answer differs from the default and from the user settings file; an absent key
   means the user value, else the default. `ledger` is optional: leave it out for
   `docs/ledger.md`. The three `enforce` flags default to true. `command_gate` holds a
   model's `git commit`, `git push` and MR/PR creation until the user's go is recorded (ADR
   0023). Write it `false` only when the user says the project runs unattended, with no
   user to answer.

   **A declined journal** writes `"db": null` in place of a path: the file then marks the
   project root, and every hook acts as in a project with no journal. Write such a file only
   when the user chose a project setting (one that differs from its default and from the
   user settings file, `forge` aside, which only the journal's close-out reads). With no such
   setting, write no settings file at all.

   The file is JSON the user may edit by hand: shipgate checks every value on read. A value
   outside its set stops `journal.py config` and the scripts with exit 2 and a message that
   names the file, the key and the allowed values; the hooks use the default. Check the
   result with `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" config`: exit 0, and each
   value you wrote shows source `project`.
4. **Gitignore.** Always ignore the db: `shipgate.db*` at the path you chose (the glob covers
   `-wal`/`-shm`). There is nothing to ignore when the db lives in a global dir. Check
   `git check-ignore -v` first. Many repos already ignore `.claude/`, and a duplicate rule is
   noise. **The settings file:** commit it when the artifact homes are the team's shared
   convention and the db path is repo-relative. Then it is reproducible for every teammate.
   Ignore it when the db path is absolute or the homes are your personal layout. A
   machine-specific path in git is a bug waiting for someone else's clone. Recommend
   accordingly, and let the user choose with `AskUserQuestion`.
5. **Record it** — append the meta event:
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" append --stream shipgate \
     --type setup-completed --data '{"db":"<path>","mode":"create"}'
   ```
6. **Leave everything unstaged.** Write the files. The user reviews and commits. Never
   `git add`.

Then print what was created, one line each. Add the one-line **what changes now**: this
project is journaled. The phase is recorded rather than guessed, artifact writes are
auto-captured, and a session won't end with a lifecycle event missing. Say the stream rule
while you are there: **one stream per issue, named for its branch**. An epic's children are
separate branches, so they are separate streams. This rule lets the SessionStart hook put the
checked-out branch's stream first and drop the finished ones.

## Step 4 — Update mode

Config and/or settings file already present. **Never clobber.** Read
`${CLAUDE_PLUGIN_ROOT}/skills/setup/references/update-mode.md` and follow its steps.

## Degradation

- **No `python3`** — configure *without* a journal: the settings file, if Step 3 writes one,
  says `"db": null`. Write it by hand, in the shape of Step 3, and check it is valid JSON. Say
  plainly that the flow will run un-journaled. The phase is then inferred from artifact
  shape, exactly as shipgate has always worked. Update mode cannot move legacy lines without
  `python3`: name them, and the user moves them by hand. Setup succeeds; it does not fail on
  this.
- **User declines the journal** — the same outcome: `"db": null`, or no settings file. Every
  hook then exits immediately in this project, which is the intended no-op.
- **Abandoned halfway** — safe by construction if you keep Step 3's order. A config without a
  settings file is un-journaled. A db without a settings file is an unused file. A settings
  file pointing at a db that doesn't exist is the one broken state. Never write it.
- **`init` or `doctor` fails** (locked, corrupt, unwritable path) — report the actual error.
  Leave the project in whatever consistent state it was in. Offer a different journal
  location with `AskUserQuestion`.

## Output

Report the files written, the user file if you wrote one, and whether the boilerplate pass
stripped anything. Report the journal path (or why there is none), what got gitignored, and
the autonomy mode. Confirm nothing was staged. Then hand back. Setup does not start a flow;
the user runs `/shipgate` when they're ready.
