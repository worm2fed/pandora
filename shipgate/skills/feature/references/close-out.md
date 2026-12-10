# Close-out

> Read by `feature` when the user says the MR/PR merged, when a watcher's `merged` event
> names the stream, and for a sweep of dormant streams.

The user's "merged", or a watcher's `merged` event for the stream's MR/PR, starts it. No hook
reads the word (ADR 0026), and the user's word is not evidence.

1. Run `journal.py closeout --stream <s>`. Run its observe script in one Bash call, then the
   printed rerun with `--observed <the directory it printed>`.
2. `not-merged` (exit 4): stop, append nothing, and say what the forge and git showed.
3. With `[ask]` steps, ask one `AskUserQuestion`: header `Close-out`, multi-select, one
   option per `[ask]` step. Then run the printed record with the user's choice.
4. Run the steps in order: each `[run]` step and the chosen `[ask]` steps; `[skip]` is done.
   A last step marked `only when the user chose step N` runs only then. When the user chose
   the steps a `when the user chose` line names, run that line in place of the last step.
5. Report before the last step: from inside the worktree, it ends the working directory.
6. Never add `--force`, `-f` or `-D`. A step git refuses stops: quote git and ask the user
   with `AskUserQuestion`.

`journal.py sweep` works the same way for dormant streams: observe, show the proposals, and
after one `AskUserQuestion` (header `Sweep`) run the printed `--apply`. An `unknown` stream is
the user's to decide; `--apply` appends nothing for it.
