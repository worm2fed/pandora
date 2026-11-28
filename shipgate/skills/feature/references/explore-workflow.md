# The explore fan through the Workflow tool

> Read by `feature` when the `orchestration.explore` setting is `workflow`, before the
> explore fan.

When the `orchestration.explore` setting is `workflow` (the default is `agents`), run that
fan through the `Workflow` tool instead:

- Read `${CLAUDE_PLUGIN_ROOT}/skills/feature/references/explore-workflow.js` and pass its full
  text as `script`. Bundled files are outside the working directory, so the tool refuses
  `scriptPath`.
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

Step 2 of the explorer fan in `SKILL.md` is unchanged and non-negotiable: **you still read
those files yourself**. The workflow locates; you build the understanding. A lens prompt that
reads another ref follows the fetch-first rule in `SKILL.md`. If `Workflow` is unavailable or
the call is refused, run the explorer fan of `SKILL.md` and record a `deviation`.
