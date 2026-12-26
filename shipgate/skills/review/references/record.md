# Record the outcome (journaled projects)

> Read by `review` before it appends a `review-verdict`, a `review-disposition`, `mr-opened`,
> `review-feedback` or a go request (`SKILL.md`, **Standing rules**).

On a journaled project (the status brief is present, or `.claude/shipgate.json` exists and
`journal.py config db` prints a `db` that is not null), three moments here are events. Append
each one when it happens:
- the Step 6 verdict, as it is stated, not after the MR/PR question;
- the MR/PR going up;
- reviewer feedback landing.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" append \
  --stream <branch> --type review-verdict \
  --data '{"verdict":"ready","round":1,"findings":{"blocker":0,"high":1,"medium":3},
           "criteria":{"SC-001":"met","SC-002":"met"},
           "dispositions":{"src/api.py:42":"fixed","src/db.py:?":"rejected"},
           "ranking":{"source":"graph","files":[{"path":"src/api.py","fix":"top","churn":"high","fan_in":"mid"}]}}'
```

`ranking` is the Step 1 hotspots JSON's `ranking`, copied as it is: the ranking the
reviewer briefs were dispatched from. When the signals were unavailable, it is
`{"source":"none","unavailable":<reason>}`; record that too. A fix-round verdict that does not
rerun the signals copies the ranking of the round it re-reviews. `journal.py stats` reads the
`source` of the last verdict that carries `ranking` to count how often the graph fed the
review.

`round` is the review round the verdict closes: 1 for the first round, as in
`review-disposition`. `digest` prints the newest verdict's `round` in its header; a verdict
without one shows no round.

Write two more keys with the verdict. The HUD's Review tab draws them, and without them it
shows every criterion unticked and every finding open:
- `criteria` maps each PRD success criterion you checked in Step 4 to `met` or `unmet`.
  The key is the criterion's PRD id (`SC-001`). The HUD draws only `SC-` ids, so when the
  issue has no PRD, leave `criteria` out.
- `dispositions` maps each finding you reported to what happened to it: `fixed`,
  `rejected` or `deferred`. The key is `<path>:<line>`, or `<path>:?` when the finding has
  no line. A finding with no disposition counts as open.

A disposition key is the finding's location, `<path>:<line|?>`. Never use an invented label
as the key, such as `null-guard` or `F2`. A free label matches no card and no worklog line,
so the HUD cannot show the finding's state. `append` refuses a key that is not a location, in
a verdict's `dispositions` and in a `review-disposition`'s `dispositions` and `labels`.
`--force` does not change that. Put the human name in `labels`, keyed by the location.
Two findings at one location share one key: record the state that comes first in the order
`fixing`, `deferred`, `rejected`, `fixed`, and name the other finding and its state in the
worklog.

Keep the keys compact. For the path, use the last segments of the path the review reported,
at most three, and enough to be unique (`skills/review/SKILL.md`, not
`/home/.../skills/review/SKILL.md`). The HUD matches such a tail against the finding's full
path. The whole payload must stay under the journal's 1 KB cap on a work stream, or the
append is refused. With many findings, keep the dispositions and drop the `findings`
counts first. Then cut `ranking.files` to its first 3 entries. Never drop `ranking` itself
or its `source`. A verdict that closes about 20 findings still does not fit, even with no
counts and 3 ranking files. Then append `review-disposition` rows with state `fixed` for
those findings just before the verdict, and let the verdict's map carry the rest. `position`
folds both, and the latest event wins for each key.
`journal.py vocab --shape review-verdict` lists both keys and the values each one accepts.

When the change owed a security review (**The security review** in Step 1 of `SKILL.md`),
the verdict also carries `security_review`: `{"kind":"briefed","files":8}`. A change that
owed none leaves the key out.
- `kind` is `briefed` for a reviewer with the built-in criteria on the working tree, and
  `builtin` for the command on a commit. `none` records that a review was owed and did not
  run; say why in `note`.
- `files` is the number of files the review read. `append` refuses `briefed` or `builtin`
  with no `files` or with `files: 0`, because a review of an empty diff is no review.
- `ref` is the commit the built-in command read. `append` refuses `builtin` without it.

The built-in run on the commit is a second `review-verdict`. It carries
`{"kind":"builtin","files":8,"ref":"<sha>"}` and copies `criteria`, `dispositions` and
`ranking` from the verdict before it, because the HUD draws the newest verdict only. With no
`task-done` since the last `verify-run`, it needs no new verify. It counts as a round for
the `round` numbering, not for the two-round cap (`SKILL.md`, **Standing rules**).

A passing `verify-run` that you append after a `ready` verdict moves the stream back to
implement. When no `task-done` follows it, append `phase-entered` with `{"phase":"review"}`
right after it: else the position says implement, and `capture-done` records the review as
skipped. After a failed `verify-run` or a `not-ready` verdict this does not apply: the fix is
implement work.

The verdict comes at the end of a round. Between verdicts, record each decision as it is
made with `review-disposition`. Send one key or a few keys at a time, with the same keys as
the verdict. `round` is the review round the decision belongs to: 1 for the first round.
`append` takes any non-negative integer:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" append \
  --stream <branch> --type review-disposition \
  --data '{"dispositions":{"src/api.py:42":"fixing"},"round":1,"labels":{"src/api.py:42":"null-guard"}}'
```

Each key is a finding location, `<path>:<line|?>`, as above; a human name goes in `labels`.
`append` refuses a payload over the 1 KB cap of 1024 bytes, counted as JSON with a space after
each `,` and `:`. It sets no limit on the count of keys, so split a long key set over two or
more events.

`labels` is optional. It maps a key to a short human name (`{"<key>": "<short name>"}`).
The name travels beside the key and never takes its place. Keep each name to a word or two,
because `labels` counts toward the same 1 KB cap. A later event without a label keeps the
earlier one. `journal.py vocab --shape review-disposition` prints the shape with `labels`.

The states are `fixing` (a fix is dispatched), `fixed`, `rejected` and `deferred`. Only
this event takes `fixing`. Append the closed state when the fix is confirmed. A later event
wins for its key, so the newest record is the finding's current state. The verdict's
`dispositions` still lists every finding: it is the final word for the round.
`journal.py vocab --shape review-disposition` prints the shape. The event implies no phase,
so it is safe to append from the fix round in `implement`.

The stream may not exist yet (a commit reviewed on the integration branch). Then opening it
and recording the verdict is one `--batch` (JSONL on stdin; stdin form: see `verify`):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" append --stream <type>/<issue>-<slug> --batch <<'EOF'
{"type":"flow-started","data":{"request":"<the change, one line>","branch":"<type>/<issue>-<slug>"}}
{"type":"review-verdict","data":{"verdict":"not-ready","round":1,"findings":{"blocker":1,"high":0,"medium":2}}}
EOF
```

The verdict is `ready` or `not-ready`. Use those two spellings and no others, because the
publish gate in `SKILL.md` reads them.

A review run through the `Workflow` tool sets `review-verdict.data.workflow_run_id` to the
tool result's `runId`. Then the run's agent transcripts stay reachable from the record. Report
its `counts` (`found`, `deduped`, `candidates`, `refuters`, `unverified`, `survivors`,
`killed`) as the finding counts; don't recount by hand. A run that returned `aborted` earns no
verdict at all. Record the fallback `deviation` (`kind: workflow-fallback`) and review again.
`journal.py vocab --shape <type>` prints the payload for this and the next two events.

Then append `mr-opened` {ref, url} once the MR/PR exists. The event name is historical and
covers a PR just as well. Append `review-feedback` {ref, threads} each time comments arrive.
It holds counts and references only; the finding text and thread bodies stay in the request.

### The user's go (commit and publish)

A go is the user's approval of one gate on one stream: `commit`, or `publish` (a push and the
MR/PR creation). A publish go also covers the commit. On a journaled project the command gate
holds a model's `git commit` until one of the two is in force, and a `git push`,
`gh pr create` or `glab mr create` until a publish go is. A ready verdict is no go.
On a stream that records a briefed security pass, the publish go is not enough: the
briefed-pass hold holds the push until a ready built-in `/security-review` verdict is newer
than the last `task-done`, or the user waives a skipped run (`security-review.md`).

**When a go ends.** A go ends at the stream's next `task-done`. It also ends when the stream is
suspended, finished or started again, and when the user answers a later question at that
gate with anything but an exact go. Such a reply to a commit question ends an older publish
go too.
With `commit_go: build`, a commit go given in implement does not end at a `task-done`: it
ends when the stream leaves implement, or at a `deviation` of kind `scope` or
`plan-change`. An open MR/PR ends no go, so one go covers every repository of a change.

**How much one commit go covers.** The `commit_go` setting says it. With `task`, the default,
it covers every commit until the stream's next `task-done`. With `build`, a go given in
implement covers the build's commits. The question at the build's first commit names the
plan's commit groups ("Commit C1 to C7 as the plan lists them?"), or the task ids of each
commit when the plan names no groups. With `commit`, ask before each commit, also while
a publish go is in force: the journal takes every request.

**Record the go request first, and read the answer before you open a question.** The journal
answers the request, so no check for a commit go comes before it. With `commit_go: task` or
`build`, a commit needs no go request while the user's publish go is in force: the publish go
covers it. The publish go is in force when `go.publish.kind` is `authorized` in
`journal.py position --stream <branch> --json`. Each time the flow needs a go, it gets it in
one form:

1. **Record the go request** on the stream whose work the user approves, then ask:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" append --stream <branch> \
     --type go-requested --data '{"gate":"commit","question":"Commit T003-T005?"}'
   ```

   Send the request on its own: one call, in no message with the question. When the request
   lands, ask (step 2). When the journal refuses it because a commit go is in force (exit 4,
   the in-force refusal), commit now and ask nothing. The text names the go and says when it
   ends, and `--force` does not waive it. When another session works on that stream, tell it
   that its commit passes. The publish gate has no in-force refusal. For several streams,
   append the requests one by one, not in one `--batch`. Leave a refused stream out of the
   question's options: its commit passes already.

2. **Ask with `AskUserQuestion`.** The header is the gate: `Commit` or `Publish`. The first
   option is the gate word: `Commit` or `Publish`. For several streams, ask one multi-select
   question whose option labels are the stream names, and record one go request per stream
   first. For the `publish` gate, run the digest of each stream you ask about just before
   you ask, and print its output, as printed, as a message right before the question. When
   the ready verdict comes right before the question, the digest under it is that message.
   The user reads it in the chat before the dialog opens, and the option carries no preview.
3. **The recorder records the answer.** An answer that is the gate word, a selected stream
   name, or a typed `commit`, `publish`, `push`, `yes`, `y`, `ok`, `go`, `approve` or `all` is an
   exact go. You record nothing.
4. **Any other reply gets one confirming question.** The recorder writes a witness, and
   its context line says that the reply was no exact go ("it can go", "commit and start
   the next batch"). Unless the reply refuses, record a new go request (the line prints
   the command), then ask one confirming question with the same header and the gate word
   as the first option. The recorder records the click as the go. When the answer to the
   confirming question is no go either, the user did not confirm: record nothing and ask
   no more. Every new question needs a new go request.

A session that asks the user about another session's stream records the go request itself,
on that stream. It runs the digest for that stream with the other session's worktree as its
working directory (`cd <worktree> && python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py"
digest --stream <stream>`), because the PRD and the worklog are uncommitted there. It prints
that output as its own message, then asks. A session that reports to a lead sends, with its ready verdict, its stream name and its
worktree path, not the digest text.
The go then authorizes the session that works on the stream; it does not
bind the asking session. A worker never asks the user: when the command gate holds its
commit, it reports the hold and hands the question back.

The user can also approve a publish in the shipgate-hud publish dialog ("Approve
publishing"), or run the append in their own shell with `!`. Give the user the command
with the stream name and the script's full path written out (`commit` in place of both
`publish` words for the commit gate):

```bash
! python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" append \
  --stream <branch> --type gate-decision --actor user \
  --data '{"gate":"publish","question":"Open the MR/PR now?","decision":"publish",
           "mode":"ask","raised_by":"user","source":"shell"}'
```
