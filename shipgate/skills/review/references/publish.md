# The MR/PR and the review-feedback cycle

> Read by `review` on the user's publish go, and when reviewer comments arrive on the open
> MR/PR (`SKILL.md`, **The MR/PR and the review-feedback cycle**).

## Opening the MR/PR (on the user's publish go)

When the change owed a security review, the built-in `/security-review` runs on the commit
before the push (step 3 of the file that **The security review** in `SKILL.md` names).

With no tracker/remote, stop at "Ready, evidence attached" and let the user handle pushing.
On a journaled project the verdict is recorded, and the user's publish go is in force, *before*
the push and the MR/PR. When no publish go is in force, record a go request, print the digest,
then ask with the header `Publish` and `Publish` as the first option. See **The user's go**, in the
record file that `SKILL.md`'s **Standing rules** name.

**Use the canonical template. Don't invent a body.** If the config's **Forge & tracker**
section names a template (its location + the exact command to fetch it), read it from there.
It may live in a different repo than the code, and it changes, so the config/repo is the source
of truth. With no config, fall back to the repo's own template
(`.github/PULL_REQUEST_TEMPLATE.md` / `.gitlab/merge_request_templates/default.md`) or the
forge default (**Summary / Trade-offs & risks / Verification**). Either way, fill it from what
this flow already produced. You don't reverse-engineer any of it:
- **Summary** ← the worklog's What changed section, then the PRD for the why.
- **Trade-offs / risks** ← the impact map (data obligations, write-path, flags, public API).
  Write "none" only if there genuinely are none.
- **Verification** ← the `verify`-gate evidence. Tick "tests added/passing", "behind flag",
  etc. only for lines that are actually true.

Match the body's length to what a reviewer needs. Cover the substance, with no filler sections
and no restating of the diff. The same goes for every written deliverable this flow produces.

**Link the issue.** Use the issue-link form the config declares. Cross-repo issues need the
project-qualified form, e.g. `group/project#NNNN`, since a bare `#NNNN` resolves to a
non-existent same-repo issue. Default: the forge's native `#NNNN` / `Closes #NNNN`. Honor any
extra title/body rules the config declares.

**Hand off to the MR watcher.** This applies if the config declares an **MR watcher**. Once
this change's MR/PR is open, register two kinds of work with the watcher's watch list, using
the registration command the config names:
- any review request this work is blocked on;
- any follow-up work gated on this one merging.

The note must carry the held work and its next action (e.g. "unblocks #1234 — rebase + open
the request"). Say what you're registering as you do it. No watcher declared → skip silently.

## The review-feedback cycle (after the MR/PR is open)

Reviewer comments re-enter the flow here. This is a loop between Review and Implement, not a
new phase:

1. **Read every thread** before you change anything. Some comments are questions or
   already-answered concerns. Reply to those; don't code.
2. **Route real changes back to `implement`.** If the repo's convention says so (e.g. fixup +
   autosquash), fold them into the commits they amend. Don't stack "address review" commits.
3. **Re-run the `verify` gate on the changed scope** and re-review what changed. Don't
   re-review the whole MR/PR again.
4. **Push, reply in each thread** with what changed (or why you disagree), and resolve the
   threads you've addressed.
5. Hand back to the MR watcher (if declared) and wait. On merge, run the close-out (`flow`,
   **Close-out**). Its first step is the residual ledger triage. The main Capture already ran
   when the review verdict landed, so anything new here came from this feedback cycle.
