# Record the diagnosis (journaled projects)

> Read by `structured-debug` before its first append on a journaled project.

The appends in steps 2 and 4 take this form. The stream is the one named in the pre-flight
of `SKILL.md` (`fix/1290-date-off-by-one`: one stream per issue, like any other flow). The event
gives the diagnosis by pointer:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" append \
  --stream <branch> --type debug-root-cause \
  --data '{"cause":"<one sentence>","introduced_by":"<commit>","refs":["docs/prd/<slug>.worklog.md#root-cause"]}'
```

When the stream does not exist yet, open it and record into it in one `--batch` (JSONL on
stdin; for the stdin form, see `verify`). A missing stream is never a reason to wait for a
branch:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" append --stream fix/<slug> --batch <<'EOF'
{"type":"flow-started","data":{"request":"<the report, one line>","branch":"fix/<slug>"}}
{"type":"debug-root-cause","data":{"cause":"<one sentence>","introduced_by":"<commit>","refs":["<where the evidence lives>"]}}
EOF
```

On a journaled project the diagnosis is not delivered until its event is in. The report and
the append go out in the same turn. Four events carry a debug flow, and you append each one
when it happens:
- `bug-reproduced`, once expected vs actual is pinned down.
- `debug-root-cause`, when the cause is established.
- `gate-decision`, for every fork you settle on the way to the fix. *That is the event for a
  decision*, whatever you would naturally call it. It carries `raised_by`: `user` when the
  user raised or corrected the point, `orchestrator` when you asked or decided it. Add
  `--actor user` for the user's own calls.
- `verify-run`, for the evidence the fix holds. That is exactly what the failing-test-first
  run produces.

**`bug-reproduced` and `debug-root-cause` are the two that bloat — pointer, not prose.** The
repro steps, the environment fingerprint, the hypothesis table and the evidence trail live in
the worklog or on the tracker issue. The event carries one sentence plus `refs` naming the
section that holds them. The journal refuses a payload over 1 KB for exactly that reason. A
diagnosis pasted into the journal is a diagnosis nobody can search, review or reuse.

**Use the canonical names and shapes.** `journal.py vocab` lists the types, and
`vocab --shape <type>` prints the payload each one takes. `append` refuses anything else. An
event named something plausible-but-unlisted is inert: it records, but no gate or report
ever reads it, and that looks like success. If a debug flow genuinely needs a concept the
vocabulary lacks, mint it deliberately with `--new-type`. Do not invent a near-miss of a
name that already exists. A missing or unreadable database is an infrastructure failure,
not a reason to skip the append. Surface it loudly. Continue un-journaled only with the
user's acknowledgement.
