# The security review

> Read by `review` as it dispatches the Step 1 reviewers, when the change owes a security
> review (`SKILL.md`, **The security review**).

The built-in command reads only commits. It takes its diff from the branch's commits against
`origin/HEAD`. Review runs before the commit, so on the working tree that diff is empty. The
command then reviews no code and reports no finding. So the pass runs twice:

1. **Before the commit, brief one reviewer.** Load the `security-review` skill for its
   criteria and its false-positive rules only. Do not act on its empty diff. Brief one
   subagent with that text, the working-tree path and a short threat model. Its input is
   `git diff <base>` for the tracked files, and each file that
   `git ls-files --others --exclude-standard` lists, read in full. This leaves the index and
   the other worktrees as they are: no `git add -N`, no detached worktree, no commit made for
   the review.
2. **Check that the reviewer read the change.** It reports the files it read. Count the
   changed files that still exist: `git diff --name-only --diff-filter=d <base>` plus the
   untracked list. A reviewer that read 0 files, or fewer than that count, did not review the
   change. Run it again. Never report its "no finding".
3. **After the commit and before the push, run the built-in command on the commit.** It now
   has a diff, and in past flows it found what the briefed reviewer had missed. This run is
   the audit of what lands, not a second self-check. Check that its FILES MODIFIED section is
   not empty. With no finding, record the run as a second verdict. A finding is a `not-ready`
   verdict and a fix round. Push nothing until the fix round ends. The fix lands as a new
   commit after its re-review, on a new commit go, and the built-in command runs again on
   that commit before the push.
4. **Ask the gates in that order.** Before the commit, ask the commit go only. Ask the
   publish go after the built-in run on the commit has recorded a ready verdict. A publish
   go covers the push until the next `task-done`, so a go asked earlier would cover the push
   past a later finding, unless the briefed-pass hold below holds it.

**The briefed-pass hold.** When a stream records a briefed pass, the command gate holds its
push and its MR/PR creation until a ready built-in verdict is newer than its last
`task-done`, also with the user's publish go. `mr-opened` is refused too, also with
`--force`. Each fix round ends with a `task-done`, so each fix round owes a new built-in run
on its commit. Only the user waives a skipped built-in run, with a security-review waiver:
"Publish without the built-in review" in the shipgate-hud publish dialog, or their own `!`
command, which the hold prints. Never record a go or a waiver on the user's behalf. No waiver
ends a `not-ready` verdict or a built-in finding: a built-in `not-ready` verdict voids every
waiver until a newer ready built-in verdict is on record. A false positive is closed in a new
ready verdict that rejects the finding. When the built-in run found it, that verdict is a
built-in one: it carries the run's `security_review`.

Each verdict names the security review it rests on, in `security_review` (form: the record
file that `SKILL.md`'s **Standing rules** name).
