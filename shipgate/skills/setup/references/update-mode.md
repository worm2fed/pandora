# Setup — update mode

> Read by `setup` when a config or a settings file already exists. **Never clobber.**

Each ask and each offer in this file is an `AskUserQuestion`. Print the diff or the note it is
about as a message right before it.

1. **Show what exists.** Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" config`.
   It needs no journal, and it prints each setting with its value and its source. Exit 2
   names a value outside its set: show the message, and ask for the right value. Ask what
   the user wants to change. Change a setting by its key in the settings file that holds it
   (`project` or `user` in the source), and keep every other key and its order. Change a
   section of words **in place** in the config. Leave the rest alone, including hand-written
   sections the template doesn't know about.
2. **Read the report.** In a journaled project run `journal.py doctor --json`; with no
   journal (`"db": null`), use `journal.py config --json`. Apply any pending schema
   migration with `init` (idempotent, safe to re-run). When a migration actually ran, append
   `--type schema-migrated` to the `shipgate` stream with the from/to schema versions. Read:
   - A newer settings file: `sidecar.version` (`doctor`) or `settings.version.value`
     (`config --json`) as an integer higher than 2, or a problem of kind `version`, means a
     newer shipgate wrote it. Stop. Tell the user to update shipgate, then re-run setup.
     Never rewrite a newer file down to this version. The move script refuses it too.
   - `settings.problems` (`doctor`) or `problems` (`config --json`): each value outside its
     set (`bad-value`), each legacy line that does not parse (`bad-legacy`), each unknown key
     (`unknown-key`), each `project` key in the user settings file (`scope`), a newer
     version (`version`) and each file that is no JSON object (`not-json`). Name each one to
     the user, with its fix.
   - `settings.legacy` (`doctor`) or `legacy.count` (`config --json`): the legacy lines, the
     settings that an older config still writes as bullets in `shipgate.md`.
   - `settings.nested_files`: a settings file inside a nested repo marks a second project
     root there. Offer to move its keys into the project settings file and delete it; show
     both files' change before the edit.
   - `sidecar.stray_keys`: the keys of the settings file that `settings.schema.json` does not
     name. Tell the user which keys they are and offer to drop them.
3. **Move the legacy lines.** When any exist, preview the move from the project root:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/lean_config.py" --move-settings <project root>
   ```

   It reads the project config, each nested repo's config and the user config, and writes
   nothing. It prints a summary, one line per note and a unified diff of every file it would
   change: the configs lose their legacy lines, and the settings files gain the keys. Show
   the user every diff and every note, then ask. On a yes, run the same command with
   `--apply`. The notes the user must see:
   - a value from a nested repo's config now applies to every repo of the project;
   - a pinned value keeps today's result where the per-key rule would change it;
   - a line that does not parse, or that conflicts with another, stays where it is; so do
     all the lines of a key whose value the move would change for a config deeper below the
     root (the note names that config);
   - a `project` setting from the user config is copied into this project only, and stays in
     the user config for the other projects until they move it too;
   - a user-config line that moves to the user settings file now applies, key by key, in
     every other project too, also where a section of that project's config hid it before;
   - the move creates `.claude/shipgate.json` with `"db": null` in a project that has no
     settings file: the project still has no journal;
   - each difference between a removed home, ledger or database bullet and the settings file
     (the settings file already wins), and each home or ledger bullet that stays because it
     differs from the default and the settings file does not set it: offer to set that key
     in the settings file, with the user's yes.

   After the apply, run `journal.py config` again: each value must equal the value before
   the move, and the source is now a settings file. A second preview finds nothing to move.
4. **Strip the boilerplate.** A config written from the template, or by an earlier setup,
   carries text that explains the plugin (ADR 0019). Run the recogniser on it. Add
   `--user <user config>` when a user config exists. In a nested repo inside an umbrella
   checkout, also add `--umbrella <umbrella config path>`, once per umbrella config:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/lean_config.py" .claude/shipgate.md [--user <user config>] [--umbrella <path> …]
   ```

   The umbrella config paths come from `config.files` in the output of
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/signals.py" hotspots --json`. The entries with
   role `umbrella` are the paths.

   The script prints a summary line and the removals as a unified diff, and writes nothing.
   Show the user the diff and ask. On a yes, run the same command with `--apply`. A line the
   script does not recognise stays, always. The script removes a block only when every
   sentence in it is boilerplate it knows. A block that also holds a project sentence stays
   whole, and the script reports it as `mixed`, for the user to split by hand.

   **Then handle the mixed blocks.** The summary counts them (`, M mixed block(s) kept`), and
   the script prints one `mixed:` line for each, with its lines, its anchor and a hint. The
   `mixed:` lines printed after an `--apply` run give the line numbers of the written file.
   Name each mixed block to the user with its hint. Then offer the fix that fits it:
   - A mixed `Executive contract` bullet names project-specific cases. Offer to add the extra
     cases to an `Extra escalations` line, then delete the bullet. The same run may have
     removed a placeholder `Extra escalations` bullet, so the line may need creating. On a
     yes, make that edit by hand.
   - A mixed prose block holds a project sentence beside the boilerplate. Offer to move the
     project sentences to their own paragraph. On a yes, make that edit. Then run the script
     again, show that diff, and on a yes run it with `--apply`. The gate repeats: a run
     without `--apply` writes nothing.

   **Then offer to drop the sections equal to the user config's.** With `--user`, the summary
   reports each section whose body equals the user config's section. A section that an
   umbrella config also holds is reported as shadowed: it must stay, because dropping it
   would hand the section to the umbrella, not to the user config. When the summary reports
   equal sections that are not shadowed, preview their removal with the same flags, without
   `--apply`:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/lean_config.py" .claude/shipgate.md --user <user config> --only-equal --drop-equal [--umbrella <path> …]
   ```

   `--only-equal` marks only the equal sections, so this run never carries the boilerplate
   removal. Show that diff, name the equal sections that are not shadowed, and ask whether to
   remove them from the project file. On a yes, run the same command with `--apply`.

   Each offer in this step and in item 3 applies only the diff it showed. A yes to one is
   never a yes to another.
5. **Finish.** A settings file of version 1 that the move did not touch: raise its
   `version` to 2, with the user's yes. Drop the stray keys the user agreed to drop. Append
   `setup-completed` with `"mode":"update"`.
