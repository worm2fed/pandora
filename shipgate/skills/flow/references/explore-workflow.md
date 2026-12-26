# The explore fan through the Workflow tool

> Read by `flow` when the `orchestration.explore` setting is `workflow`, before the
> explore fan.

When the `orchestration.explore` setting is `workflow` (the default is `agents`), run that
fan through the `Workflow` tool instead:

- Copy the script; do not Read it. Run one Bash `cp` of
  `${CLAUDE_PLUGIN_ROOT}/skills/flow/references/explore-workflow.js` into the scratchpad
  directory that your session's environment names, as `shipgate-explore-workflow.js`.
  `CLAUDE_PLUGIN_ROOT` is not set in Bash: write the plugin root as an absolute path, the
  part before `skills/` in the path you read this file from. Quote both paths.
- Call `Workflow` with that copy as `scriptPath`, and with `args` (below). The tool accepts a
  file in the scratchpad. It refuses a bundled plugin file and any other temporary directory.
  On a re-run in the same session, pass the path the tool result names.
- If your environment names no scratchpad directory, the `cp` fails or is denied, or the tool
  refuses the path: Read the script, pass its full text as `script`, and record a `deviation`
  (journaled projects) with `kind: workflow-script-inline` and the reason in `note`.
- Pass `args = {lenses: [{name, prompt}], brief, model}`, with one entry per lens you would
  have dispatched.
- `brief` is **required**. It is the only context the explorers get, so the script throws on
  an empty one. It carries the config excerpts and recall pointers each explorer needs. It
  also carries "one paragraph per finding, refs as file:line". Without that line explorer
  detail is unbounded, and the return object grows past what you want in context.
- `model` is **required**: one tier below the session, per `model-tiers`. The explore fan
  has no Opus floor, because the explorers only locate code.

The script returns `{lenses: [{lens, findings}], essentialFiles}`. Each essential file lists
why every lens flagged it. The script caps the list at 25 files, in order of first mention,
and at 20 findings per lens; it logs both drops. A lens entry with no `name` or `prompt`
throws before any agent runs.

A return that carries `aborted` means every lens explorer died and the run explored nothing.
Treat it as the degradation case, not as "there was nothing to find".

Step 2 of the explorer fan in `explore-fan.md` is unchanged and non-negotiable: **you still
read those files yourself**. The workflow locates; you build the understanding. A lens prompt
that reads another ref follows the fetch-first rule in `explore-fan.md`. If `Workflow` is unavailable or
the user refuses the call, run the explorer fan of `SKILL.md` and record a `deviation` with
`kind: workflow-fallback`.

A session that a lead's brief started cannot get the user's opt-in for the `Workflow` tool
itself: it runs the explorer fan and records the same `workflow-fallback` deviation, unless its
brief says the user opted in.
