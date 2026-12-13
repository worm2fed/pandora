---
type: worklog
title: "Worklog: Lead v2 — the command gate and the recorder read the lead mark"
created: 2026-12-12
updated: 2026-12-12
tags:
  - worklog
  - shipgate
  - hooks
  - journal
status: designing
prd: "./lead-v2.md"
issue: "#149 (https://github.com/worm2fed/pandora/issues/149)"
related:
  - ../adr/0053-a-lead-stream-is-marked-when-it-opens-and-lifts-no-gate.md
  - ../adr/0023-the-users-go-is-recorded-where-the-user-answers.md
---

# Worklog: Lead v2 — the command gate and the recorder read the lead mark

> Design + build plan companion to `./lead-v2.md`. The decision is ADR 0053, amendment A.
> The design session and the build session are separate sessions on one stream.

---

# Design

> Build note (review round 1, F2 and F3): the code names differ from this Design in two
> places. `open_requests(..., lead_streams=True)` became `session_requests` (the 0.59.0
> list), which `plan_reply` splits once by the lead set; `_request_command_of` and
> `_digest_step_of` became one `_go_db_path` in `gates.py`. The behaviour is the one this
> Design and FR-014 state.

## Approach

Designed inline: the user and the lead answered all seven forks, so one approach is left.
The rules and the texts live in the journal (`scripts/_journal/`), where the go rule and the
hold texts already live (ADR 0023 §11, A7). The hook scripts change only for item 3's two
texts. The core trade-off: the lead mark now changes what two readers do, so the property
"the mark lifts no gate" moves from "no gate reads it" to "a reader may only hold or plan
fewer rows" (ADR 0053 A3).

The forks and their answers (stream `feat/149-lead-v2`):

| Fork | Answer | Seq |
| --- | --- | --- |
| 1. Item 1, the hold on a lead stream's branch | always hold, reason `lead-stream`; the standing go of seq 5445 closes | 7348 (user) |
| 2. Item 2, a gate word in a lead session | record nothing; name up to 5 children with an open request, a command each | 7349 (user) |
| 3. How the hooks read the mark | from the fold the subcommand holds; no hook read | 7308 (lead) |
| 4. Item 3, the publish texts | all five, one shared clause; no HUD change | 7309 (lead) |
| 5. Item 4, the Stop block | texts only; `--force` stays in the CLI | 7310 (lead) |
| 6. The ADR | an amendment of ADR 0053 | 7311 (lead) |
| 7. The release | one PR, shipgate 0.60.0 | 7312 (lead) |

## Architecture

**Item 1: `authorize` (`scripts/_journal/reply.py:344-390`).** After `branch_match` finds a
live stream, `authorize` reads that stream's fold entry. When its `kind` is `lead`, it answers
before it reads any go:

```json
{"gate": "<gate>", "stream": "<lead>", "verdict": "hold", "reason": "lead-stream",
 "message": "<the lead hold>", "request_command": null}
```

A subagent's message gets `AUTHORIZE_SUBAGENT`, as every hold does. A finished lead stream
still answers `pass`, `not-live`. The hold text (a new `_lead_hold_message(stream, gate)`),
for the build session to keep word for word unless a test shows a reason:

> shipgate held this {gate}: the branch names {stream!r}, a lead stream. A lead stream takes
> no go request and no recorded go, so no go opens a {gate} here (ADR 0053, amendment A). A
> lead's commit, push or PR belongs to a work stream: run it in that stream's own checkout,
> where its go request works. Ask the user before this checkout moves to another branch. The
> user can also run the command with their own `!` command. Never record the go on their
> behalf.

It holds no `go-requested`, no digest step and no Publish question: no go can follow it.

**Item 2: the reply plan (`scripts/_journal/reply.py:42-57`, `177-257`).** Two changes:

1. `open_requests` leaves out every request whose stream folds with `kind: lead` (FR-013).
   Such a request is forced, or from before the mark. A reply neither answers nor witnesses
   it. `plan_reply`'s `"open": 0` stays true for the session's requests the plan sees; the
   marker file follows it as today.
2. In the branch with no open request, when the reply is a gate word and
   `session_stream(...)` names a lead stream, the plan writes no row and returns the lead
   line in `context`. `recorded` and `witnessed` stay empty.

The lead line (a new `_lead_reply_line(db_path, lead, gate, with_events)`):

- Children: `lead_children(lead, with_events)` (`scripts/_journal/lead.py:109`), in its
  order. A child counts when it is live (not terminal) and holds an open `go-requested` at
  `gate`, from any session (`approval.closes_request` decides "open"). For each, the newest
  such request.
- A child is named only when `_request_command(db_path, child, gate,
  GATE_QUESTION_PLACEHOLDER)` prints (not None) and its name has at most 200 characters.
  Every other counted child goes into "and N more". At most 5 are named.
- With children:

  > shipgate: no go recorded. {lead!r} is a lead stream and takes no go (ADR 0053,
  > amendment A). Child streams with an open {gate} request: {child!r} (seq {n}):
  > `{command}`; … and {k} more. To ask the user about one, record its go request from this
  > session as printed. {digest step, publish only} Then ask with the header `{Word}` and
  > `{Word}` as the first option: the recorder records the click.

- With none (the confirm item of clarify; the lead kept it):

  > shipgate: no go recorded. {lead!r} is a lead stream and takes no go (ADR 0053,
  > amendment A). No child stream holds an open {gate} request. `{handoff command}` lists the
  > children: record a go request on the one whose work the user approves, then ask with the
  > header `{Word}` and `{Word}` as the first option. {digest step, generic, publish only}

  The handoff command is `_journal_command(db_path, "handoff", "--stream=" + lead)`.

**Item 3: one shared clause.** `scripts/_journal/plugin.py` gains:

```python
DIGEST_STEP_WORDS = "and print its output, as printed, as a message right before the question"

def digest_step(db_path=None, stream=None) -> str:
    """For `Publish`: the digest step of review/references/record.md (#149)."""
    command = (_journal_command(db_path, "digest", "--stream=" + stream)
               if db_path is not None and stream else None)
    shown = command or "journal.py digest --stream <stream>"
    return f"For `Publish`, first run the digest, `{shown}`, {DIGEST_STEP_WORDS}."
```

`hooks/pre_tool_use.py` imports no journal module, so it keeps a copy:
`DIGEST_STEP = digest_step()`'s generic text as a literal. A test pins the two equal. The
five texts:

| Text | Where | Clause |
| --- | --- | --- |
| The forgery net's tail | `hooks/pre_tool_use.py:200-211` (`TAIL`) | generic, after "run it as printed" |
| The command gate's fallback hold | `hooks/pre_tool_use.py:1779-1781` | generic, publish gate only |
| The command gate's hold, both branches | `scripts/_journal/reply.py:315-341` (`_hold_message`) | the stream's own command, publish gate only |
| The `mr-opened` refusal | `scripts/_journal/gates.py:331-341` | the stream's own command |
| The retired read-go refusal | `scripts/_journal/gates.py:384-390` | the stream's own command when the row names a gate |

The recorder's line after a witness (`_confirm_line` in `plan_reply`) does not change: it
holds no command, and the digest came before the first question. The witness branch of the
hold does get the clause, after `_confirm_line`. `gates.py` gets the db path through
`_db_file(conn)`, as `_request_command_of` does, in a small `_digest_step_of(conn, stream)`.

**Item 4: the Stop detail.** `scripts/_journal/check.py:180-183`, for an unverified box:

> {path}: Build Plan box {task_id} is ticked but no task-done event records it — run the
> verify, then append the verify-run (outcome=pass) and the task-done for {task_id} in one
> batch; if the box is not warranted, record the gate-waived waiver printed below

`scripts/_journal/handoff.py:229-234`:

> ticked in the worklog with no task-done: {ids} — run the verify, then append the
> verify-run and the task-done in one batch, or the Stop gate blocks

The finding's `suggested_command` (a `task-done` append) and rule C stay.

## Data flow

- Command gate: hook → `journal.py authorize --gate G --branch B --json` → fold every work
  stream (`_fold_work_streams`) → `branch_match` → **new: the matched entry's `kind`** →
  `lead-stream` hold, or the go rule as today → JSON → the hook's `deny` with `message`.
- Recorder: hook → `journal.py reply --session S --json` (the reply on stdin) → fold every work
  stream → `open_requests` (**new: lead streams left out**) → match or witness as today; with
  no request and a gate word → `session_stream` → **new: a lead stream plans no row and the
  lead line** → JSON → the hook writes `events` with `append --batch` (none here) and emits
  `context`.
- No new write path. No row type, payload key or fold key changes.

## Data model / schema

None. No migration, no event type, no payload key. The fold, `status --json`,
`position --json` and the HUD contract fixture stay byte-identical.

## API / contract changes

- `authorize --json`: `reason` gains the value `lead-stream`; `request_command` is null for
  it. The command gate's hook reads only `verdict`, `message` and `request_command`
  (`hooks/pre_tool_use.py:1766-1781`). shipgate-hud does not call `authorize`. The README's
  reason list (`README.md:301`) gains the value.
- `reply --json`: no new key. On the lead path `events` is empty and `context` holds the lead
  line.
- The texts of five holds and refusals, of the Stop detail and of the handoff line.

## Reference implementation

- The hold: `authorize`'s `witness-waits` branch (`scripts/_journal/reply.py:375-389`): a
  hold with its own reason and message, and the subagent suffix. It is the proven shape
  (`reply.py` fix-rate 0.0 over 12 months).
- A printed command: `_request_command` and `_journal_command` (`scripts/_journal/plugin.py:93`,
  `:158`) through `_suggest`: the absolute script path, `--db`, `--stream=` and `NO_COMMAND`
  or None for a name that does not print on one line (#55, ADR 0023 A7).
- A child's open request: `lead._open_go_request` (`scripts/_journal/lead.py:181`) with
  `approval.closes_request`; the new helper filters by gate and keeps the newest.

## Risk ranking (signals, source graph)

| File | fix | churn | fan-in | Pinned before the change by |
| --- | --- | --- | --- | --- |
| `hooks/pre_tool_use.py` | high | top | low | `test_hooks.py:3646-3656`, `:4811-4817` |
| `scripts/_journal/handoff.py` | low | top | mid | T002 adds a pin of the ticked line |
| `scripts/_journal/gates.py` | low | high | low | `test_journal_gates.py:602-615` |
| `scripts/_journal/check.py` | mid | high | mid | `test_journal_check.py:443` |
| `scripts/_journal/plugin.py` | low | high | top | T002 pins `_request_command`'s output |

`scripts/_journal/reply.py` is not in the ranking's top five (fix low, churn mid). Its pins are
`TestAuthorize` and `TestReplyPlan` (`test_journal_approval.py:657`, `:967`), §9 included
(`:798`, `:819`).

## Pre-mortem

"This shipped and caused an incident. Why?"

1. **A work branch is held as a lead's.** `branch_match` tries fallback names (`feature/`,
   the last path segment). A branch `fix/audit` with no stream of its own matches a lead
   stream named `audit`. Today the same branch already reads that lead stream's go; now it
   holds. Mitigation: live streams match first and an exact name wins, so a work branch with
   its own stream never reaches the fallback. T010 pins it.
2. **The lead line floods the context.** A stream name has no length cap. Mitigation: at most
   5 names, each at most 200 characters and printable, the rest counted.
3. **The child list crashes the plan.** `reply` would exit non-zero, and the hook writes no
   row: no go, the safe side. `lead_children` checks every type it reads. T020 covers a
   malformed `brief-sent`.

## CLAUDE.md / impact-map compliance

- Primary home: `shipgate/scripts/_journal/` (the journal owns the go rule and the texts).
- Hooks: the no-op path does not change (FR-011). The hook scripts gain no import, read or
  process.
- Top-level imports: `_journal/reply.py` imports `lead_children` from `.lead` at top level;
  `status.py`, earlier in the layer order (`_journal/__init__.py`), imports `.lead` already.
  A start-time change is measured as an A/B of two plugin copies (T060).
- Version: shipgate 0.60.0 in `shipgate/.claude-plugin/plugin.json` and
  `.claude-plugin/marketplace.json`, in this change. shipgate-hud does not change.
- Public repo: no private name, path, session id or terminal name in any file.

## Security notes (for the review)

`shipgate/hooks/` is a security-sensitive area. This change edits two hook scripts (texts
only) and the two journal subcommands that the hooks run.

**Inputs each changed part trusts:**

- `hooks/pre_tool_use.py`: as in 0.59.0, the payload (`tool_input.command`, `cwd`,
  `agent_id`), the branch from `git`, and `authorize`'s JSON (`verdict`, `message`,
  `request_command`, printed only when printable). New: two text constants. No new input.
- `authorize`: the branch (argv), and every stream's rows. Every session of the project can
  write the journal. New input: the matched stream's mark, a `flow-started` with `kind: lead`
  or a `deviation` with `kind: lead-stream`, forced or not.
- The reply plan: the session id, the reply (at most 32 characters, or option labels), and
  every stream's rows. New inputs: the driven stream's mark; the lead's `brief-sent` rows
  (`data.stream`) and the children's `report_to` (the fallback); each child's `go-requested`
  rows (`gate`, seq) and the rows that close them.
- `check.py`, `handoff.py`, `gates.py`: texts only. No new input.

**What a planted row or a hostile stream name can do:**

- A planted mark on a work stream: `authorize` holds that branch's commit, push and PR
  creation, whatever go it holds. The reply plan drops that stream's requests and plans no
  row for a gate word there. Effect: the model's commands on one branch need the user's `!`.
  It opens nothing. A mark on a stream with build evidence needs `--force` (ADR 0053 point
  2), and the forced row stays in the journal.
- A planted mark plus a `brief-sent` (or a `report_to` under the fallback): the lead line
  names more streams. It names; it records nothing.
- A forced `go-requested` on a lead stream: left out, so no go lands there (FR-013).
- A mark planted on the stream of the session's only open request: the request is left
  out, and the gate word does not fall through to the driven stream (FR-014). With FR-013
  alone it would: the go would move to a stream that holds no request (found in the build,
  T020; the lead ruled FR-014).
- A hostile stream name: the hold and the lead line print names with `repr()`. A command
  goes through `_suggest`, which quotes with `shlex.quote` and prints none for a name that
  does not print on one line. The lead line skips a name over 200 characters.
- What stays out of reach: the go rule (`user_go`, `publish_authorization`), `mr-opened`, the
  Stop gate and the forgery net do not read the mark. No path writes a go row that 0.59.0
  would not write; the new paths write fewer.

**Bounds:** at most 5 names in the lead line, each at most 200 characters; one fold per
journal run, as before; the hook timeouts (`authorize` 5 s, `reply` 4 s) do not change. A
journal that fails still passes the command (ADR 0023 §15) and writes no reply row.

**The review's checks:** the full built-in `/security-review` on the commit at publish, and
the review skill's working-tree pass before it. Ask it to try: a mark that turns a hold into
a pass; a reply that writes a go on a lead stream; a reply that writes a go row 0.59.0 would
not write, on any stream (a planted mark that moves a go to another stream, FR-014); a name
or a `brief-sent` that breaks a printed command; the no-op path in a project with no
journal.

---

# Build Plan

Tasks are ordered by dependency. `[P]` = independent of its siblings (parallelizable).
Tests come first in each slice: each test task fails before its code task and passes after.
Run each proving command alone, unpiped, in the foreground of the main session, in its own
Bash call, from the repo root. The shipgate suite runs as three parts:

```bash
python3 -m unittest discover -s shipgate/tests -p 'test_[a-i]*.py'
python3 -m unittest discover -s shipgate/tests -p 'test_j*.py'
python3 -m unittest discover -s shipgate/tests -p 'test_[k-z]*.py'
```

## Setup / foundations
- [x] T001 — Baseline on the unchanged branch. Run the three suite parts on `python3`, then `test_hooks.py` on `/usr/bin/python3` (3.9). Record the 3.9 run as its own `verify-run` beside a `deviation` of kind `known-issue-144` that names #144, and list the failing test names here. #144 is in flight: when its fix is on `main` before the build starts, take `main` in first, and the baseline may show fewer failures. A 1000-line run-log test is a known flake (#144 item 3). Verify: `/usr/bin/python3 -m unittest discover -s shipgate/tests -p 'test_hooks.py'` — file(s): `shipgate/docs/prd/lead-v2.worklog.md` — done when: the three parts pass, and the 3.9 run fails only the known tests of #144, each named here.
- [x] T002 — Pins before the change, on the unchanged code: the handoff's ticked line as printed today; `_request_command`'s output for a plain and a dash-leading stream; a lead stream's `status --json` `go` and `publish` and its `position --json` (the HUD reads them); a work branch whose own stream exists is answered from that stream while a lead stream with a matching slug is live. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_journal_handoff.py'` and the same for `test_journal_approval.py` and `test_journal_status.py` — file(s): `shipgate/tests/test_journal_handoff.py`, `shipgate/tests/test_journal_approval.py`, `shipgate/tests/test_journal_status.py` — done when: the pins pass on the unchanged code.

## Item 1: the hold on a lead stream's branch (FR-001 to FR-004)
- [x] T010 — Tests for `authorize` (in `TestAuthorize` or a new `TestAuthorizeOnALeadStream`):
  - a live lead stream, either mark form, with no go, a commit go, a publish go and a waiting witness: `hold`, `lead-stream`, `request_command` null, for `--gate commit` and `--gate publish`;
  - the message holds `held this <gate>`, the stream, "a lead stream", "`!`" and "Never record the go on their behalf", and holds no `go-requested`, no `digest` and no `Publish`;
  - `--subagent` adds the subagent sentence;
  - a finished lead stream answers `pass`, `not-live`;
  - SC-002: for each fixture of this class, a mark (flow-started `kind: lead` on a new stream; a `lead-stream` deviation; a forced one on a stream with a `task-done`) never turns a `hold` into a `pass`;
  - T002's slug pin still passes;

  Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_journal_approval.py'` — file(s): `shipgate/tests/test_journal_approval.py` — done when: they fail first, then pass after T011.
- [x] T011 — The `lead-stream` branch in `authorize` and `_lead_hold_message` (the Design's text). Verify: as T010 — file(s): `shipgate/scripts/_journal/reply.py` — done when: T010 and every existing `TestAuthorize` test pass.
- [x] T012 — Hook tests in a `CommandGateCase` journal with a live lead stream named for the checkout's branch and a user publish go on it: `git commit`, `git push` and `gh pr create` are denied with the lead text and no `go-requested`; a planted `lead-stream` deviation on a work stream that holds a user go denies `git push` on its branch; a finished lead stream's branch passes. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_hooks.py'` — file(s): `shipgate/tests/test_hooks.py` — done when: they fail on the unchanged `reply.py`, then pass after T011.

## Item 2: a gate word in a lead session (FR-005 to FR-008, FR-013)
- [x] T020 — Tests for the reply plan (in `TestReplyPlan` or a new `TestReplyPlanInALeadSession`). Session A drives a lead stream (its newest binding row is a `brief-sent` there):
  - a typed `publish`, a typed `push`, and a `Publish` click under a `Publish` header, each with no open request of A: `events` is empty;
  - the line names 1, 5 and 5 children for 1, 5 and 6 children with an open publish request from session B, each with `(seq N)` and a `go-requested` command for the child, the last with "and 1 more"; for `publish` it holds `DIGEST_STEP_WORDS`;
  - a typed `commit` names only children with an open commit request;
  - a finished child, a child whose request a go or a witness closed, a child with a 201-character name, and a child named by a `brief-sent` with no rows are not named; the long name is counted in "N more";
  - no child with an open request: the line holds the lead's handoff command;
  - a malformed `brief-sent` (`stream` not a string) does not break the plan;
  - unchanged: A's own open request on a child gets the go (§4); a gate word in a session that drives a work stream gets the go on it (§9, `:798`); `yes` with no request plans nothing (`:819`);
  - FR-013: a forced `go-requested` of A on the lead stream, then `publish`: no row on the lead stream;
  - SC-004: a forced `lead-stream` deviation on A's work stream and a `brief-sent` that names stream C with an open request of B: a typed `publish` plans no row on any stream;

  Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_journal_approval.py'` — file(s): `shipgate/tests/test_journal_approval.py` — done when: they fail first, then pass after T021.
- [x] T021 — `open_requests` leaves out lead streams; the lead branch of `plan_reply`; `_lead_reply_line` with the bounds of the Design; `lead_children` imported from `.lead`. Verify: as T020 — file(s): `shipgate/scripts/_journal/reply.py` — done when: T020 passes, every existing `TestReplyPlan` test passes, and `test_journal_layout.py` passes.
- [x] T022 — Hook end-to-end tests in a `ReplyHookCase` journal: in a lead session, a typed `publish` writes no row and the hook's `additionalContext` names the child with its request command; a `Publish` answer through `AskUserQuestion` likewise; an unjournaled project stays a no-op. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_hooks.py'` — file(s): `shipgate/tests/test_hooks.py` — done when: they fail on the unchanged `reply.py`, then pass after T021.

## Item 3: the digest step in the publish texts (FR-009)
- [x] T030 — Tests:
  - `digest_step()` with no arguments equals the hook's `DIGEST_STEP`; with a db and a stream it prints the absolute `digest --stream=<stream>` command;
  - the forgery net's refusal (any reason) holds `DIGEST_STEP_WORDS`;
  - the fallback hold holds it for `git push` and not for `git commit` (the stub journal of `:4805`);
  - `authorize`'s publish hold holds it, with the stream's command, in both branches (no go, witness waits); the commit hold does not;
  - the `mr-opened` refusal and the read-go refusal at the publish gate hold it;
  - the pins of `test_hooks.py:3646-3656`, `:4636`, `:4816` and `test_journal_gates.py:602-615` still pass;

  Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_hooks.py'`, `-p 'test_journal_approval.py'` and `-p 'test_journal_gates.py'` — file(s): `shipgate/tests/test_hooks.py`, `shipgate/tests/test_journal_approval.py`, `shipgate/tests/test_journal_gates.py` — done when: they fail first, then pass after T031.
- [x] T031 — `DIGEST_STEP_WORDS` and `digest_step` in `plugin.py`; the clause in `_hold_message` (both branches, publish only), `MR_OPENED_REFUSAL`, `READ_GO_REFUSAL` (with `_digest_step_of(conn, stream)`), `TAIL`, the fallback hold and the hook's `DIGEST_STEP`. Verify: as T030 — file(s): `shipgate/scripts/_journal/plugin.py`, `shipgate/scripts/_journal/reply.py`, `shipgate/scripts/_journal/gates.py`, `shipgate/hooks/pre_tool_use.py` — done when: T030 passes.

## Item 4: the Stop block (FR-010)
- [x] T040 [P] — Tests: the rule A detail of an unverified box holds "run the verify", "in one batch" and "gate-waived", and no `--force`; a verified box's detail is unchanged; `test_journal_check.py:443` asserts "run the verify" in place of "record a verify-run"; the Stop hook's block text holds the detail and the waiver command; the handoff's ticked line holds "run the verify" (T002's pin updates with it). Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_journal_check.py'`, `-p 'test_journal_handoff.py'` and `-p 'test_hooks.py'` — file(s): `shipgate/tests/test_journal_check.py`, `shipgate/tests/test_journal_handoff.py`, `shipgate/tests/test_hooks.py` — done when: they fail first, then pass after T041.
- [x] T041 [P] — The two texts of the Design. Verify: as T040 — file(s): `shipgate/scripts/_journal/check.py`, `shipgate/scripts/_journal/handoff.py` — done when: T040 passes.

## Docs and release (FR-012)
- [x] T050 — The docs and the version:
  - README: **The user's go** (the command gate bullet: a lead stream's branch always holds; the recorder bullet: a gate word in a lead session records no go), **A lead session** (keep "lifts no gate" and "ADR 0053"; say what the two readers do), the `authorize` row (`README.md:301`, the reason `lead-stream`) and the `reply` row;
  - the glossary's **lead stream** row: the command gate holds its branch (ADR 0053, amendment A);
  - CHANGELOG `v0.60.0 —` entry on top, in the form of 0.59.0;
  - `shipgate/.claude-plugin/plugin.json` and the shipgate entry of `.claude-plugin/marketplace.json` at 0.60.0;

  Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_[k-z]*.py'` (the release and prose tests) — file(s): `shipgate/README.md`, `shipgate/docs/glossary.md`, `shipgate/CHANGELOG.md`, `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` — done when: the version-agreement and prose tests pass.
- [x] T051 — Re-read ADR 0053 amendment A against the build. Change it only where the build differs, and log each difference under Deviations. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_prose.py'` — file(s): `shipgate/docs/adr/0053-a-lead-stream-is-marked-when-it-opens-and-lifts-no-gate.md` — done when: the ADR states what the code does.

## Verify and review
- [x] T060 — Start-time A/B (SC-008). Export two copies of the plugin into the scratchpad: the branch point (35840e7) and the branch. On a copy of a fixture journal with a lead stream, time `journal.py authorize --gate publish --branch <lead>` and `journal.py reply --session <s> --json` (stdin `{"via":"prompt","text":"publish"}`), and the no-op path of `hooks/pre_tool_use.py` and `hooks/reply.py` in a project with no journal. Alternate the copies, drop a warm-up round, run the whole A/B twice, and write the medians here. Verify: the A/B script in the scratchpad, cited as typed — file(s): `shipgate/docs/prd/lead-v2.worklog.md` — done when: each difference of medians is within the spread of the two runs, or at most 5 ms, or the cost is named here.
- [x] T061 — Fetch origin; if `main` moved, take it in and re-run the touched tests. Then the final runs, each alone: the three suite parts; `test_hooks.py` on `/usr/bin/python3` compared with T001 (no failure beyond T001's known ones; its own `verify-run` beside a `known-issue-144` deviation); `python3 -m unittest discover -s astrolabe/tests`; `claude plugin validate shipgate`. Verify: each command as listed — file(s): none — done when: all pass, apart from T001's known 3.9 failures (SC-005, SC-009).
- [x] T062 — The private-name grep of the diff against 35840e7 (root `CLAUDE.md`, "Public repo"): no private project name, tracker id, machine path, session id or terminal name. Verify: `git diff 35840e7 -- . ':!shipgate/docs/prd/lead-v2.worklog.md' | grep -nE '/Users/|/home/|/private/|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-'`, then the whole diff against the names in `PANDORA_PRIVATE_NAMES` (set in the shell, never committed), and the private-name tests of both suites — file(s): none — done when: no hit.
- [x] T063 — The review: the review skill's working-tree pass, with the Design's **Security notes** as its security brief; then, at publish, the full built-in `/security-review` on the commit. The merge gets its own question from the lead, and the PR says "Closes #149". Verify: the review verdict — file(s): none — done when: no open finding.

## Traceability
- FR-001 → T010, T011, T012
- FR-002 → T010, T011
- FR-003 → T010, T011
- FR-004 → T010, T012
- FR-005 → T020, T021, T022
- FR-006 → T020, T021, T022
- FR-007 → T020 (the unchanged cases), T002
- FR-008 → T010 (SC-002 matrix), T020 (SC-004), T063
- FR-009 → T030, T031
- FR-010 → T040, T041
- FR-011 → T022, T060, T061
- FR-012 → T050, T051
- FR-013 → T020, T021
- FR-014 → T020, T021 (added in the build: deviation of kind `design-change`)
- SC-001 → T010, T012
- SC-002 → T010
- SC-003 → T020, T022
- SC-004 → T020
- SC-005 → T001, T061
- SC-006 → T030
- SC-007 → T040
- SC-008 → T060
- SC-009 → T061
- SC-010 → T020

Uncovered ids: 0 listed, 0 new task, 0 linked to a planned task, 0 with a reason.

## Deviations & notes (filled during implementation)

- T001, the baseline (after the merge of `origin/main` at `2d64c5f`, no #144 fix on `main`
  yet). The three suite parts on `python3` pass: 1096 tests (1 skipped), 1541 tests and
  872 tests (1 skipped). `test_hooks.py` on `/usr/bin/python3` (3.9) fails 8 of 321 tests.
  Seven are the known failures of #144:
  - `TestCommandGateReadsNoFile.test_the_fast_path_reads_no_file`, five subtests (`ls -la`,
    `echo commit`, `git log --grep commit`, `echo git push`, `git commit-tree x`);
  - `TestPreToolUseNoOpPath.test_the_fast_path_reads_no_file`;
  - `TestPreToolUseWritesTheStartRow.test_no_absolute_home_writes_nothing_whatever_the_config_dir_says`
    (`home='relative/home'`).

  The eighth is the known flake of #144 item 3:
  `TestRunLogWriter.test_two_processes_appending_500_rows_each_leave_1000_whole_lines`
  (999 rows of 1000).

- T002 adds two hook pins beyond the plan, at the brief's request ("pin both before any
  change"): `TestLeadV2NoOpPins` (`test_hooks.py`: the command gate and the recorder, in a
  nested project with no journal, on a branch named like a lead stream: exit 0, no output,
  no file) and `TestReplyHookJournalFailurePin` (a `reply` that fails writes no row and
  prints nothing). Both pass on the unchanged code.

- **Design change, item 2 (FR-014, lead ruling of 2026-12-12; journal `gate-decision` on
  gate `implement` and a `design-change` deviation).** With `open_requests` alone leaving
  out lead streams, the plan's "no open request" branch ran for a session whose only open
  request sat on a stream with a planted mark, and the gate word recorded a go on the
  driven stream, a stream with no request. `plan_reply` now also reads the unfiltered list
  (`open_requests(..., lead_streams=True)`): the rows come only from the filtered list, the
  driven-stream branch runs only when the unfiltered list is empty, and with left-out
  requests only, a gate word prints the lead line for the lead stream of the newest left-out
  request at that gate (else the newest one), any other reply nothing. The test
  `test_a_left_out_request_moves_no_go_to_the_driven_stream` fails 4 ways on a copy built as
  the design was written (a go on the driven stream each time) and passes on the branch.
- Item 2, small additions to the design's lead line, each a bound on untrusted input:
  a child that is itself a lead stream is skipped (a go request there is refused, so its
  printed command would fail); a lead name over 200 characters prints as "This lead stream"
  and gets the generic handoff command; a counted child that does not print adds
  "whose name prints on one line (N do not)" to the no-child line. The digest step in the
  lead line is the generic one: the line can name up to 5 streams.

- Item 3, a pin that changes with its text (SC-005): `TestPrintedGoRequestsRunAsPrinted`
  (`test_hooks.py`) took the one printed command of a hold or a refusal as the go request.
  The digest step prints a second command. Its helper `printed` now takes the one go
  request and also runs each printed digest command as printed (forgery net, `/bin/sh -c`,
  exit 0). `_digest_step_of` prints the stream's own command only on a live stream, by the
  rule of `_request_command_of`; on a finished or empty stream the refusal keeps "no
  `python3` command" and names the generic digest command.

- T051: amendment A of ADR 0053 matches the build after one change: A2 gains the FR-014
  bullet (the lead ruling above). The digest clause and the Stop text get no ADR, as fork 6
  ruled. T050 took `origin/main` in first (shipgate 0.59.1, #150); 0.59.2 (#144) is not on
  `main` yet.

- T060, the start-time A/B (SC-008). Two copies of the plugin, the branch point (35840e7)
  and the branch, on a copy each of one fixture journal: a lead stream with a user publish
  go, driven by session S, and 3 children with an open publish request of session B. The
  copies alternate each round; round 0 is a warm-up and is dropped; 30 rounds kept; median
  in ms, with the quartiles. The base copy answers `authorize` with `authorized`, the branch
  with `lead-stream`.

  | Path | Run 1 base | Run 1 branch | Run 1 diff | Run 2 base | Run 2 branch | Run 2 diff |
  | --- | --- | --- | --- | --- | --- | --- |
  | `journal.py authorize` | 74.1 [73.2-74.8] | 73.8 [73.0-75.2] | -0.3 | 74.6 [73.7-75.7] | 74.7 [73.5-76.1] | +0.1 |
  | `journal.py reply` | 74.2 [73.4-75.0] | 74.3 [73.8-74.7] | +0.1 | 74.8 [73.8-76.0] | 74.4 [73.7-75.6] | -0.4 |
  | the command gate hook, no journal | 34.9 [34.7-35.6] | 35.3 [34.9-36.2] | +0.4 | 35.4 [34.8-36.3] | 35.2 [34.8-36.1] | -0.2 |
  | the recorder hook, no journal | 21.9 [21.4-22.6] | 21.6 [21.4-22.3] | -0.3 | 22.1 [21.7-22.6] | 22.4 [21.8-22.9] | +0.4 |

  Every difference is within ±0.4 ms and inside the quartiles of both runs; the bar was 5 ms.

- T061, the final runs (origin fetched first; `main` had not moved past 0.59.1). The three
  suite parts on `python3`: 1106 tests (1 skipped), 1564 tests and 877 tests (1 skipped),
  all OK. `test_hooks.py` on `/usr/bin/python3` (3.9): 8 of 331 fail, the same 8 as T001
  (the 7 of #144 and the run-log flake), so no new failure. The astrolabe suite: 27 tests,
  OK (1 skipped). `claude plugin validate shipgate`: passed (one directory warning: no icon,
  as before).
- T062: the grep of the diff and the PRD for machine paths, session ids, run ids, terminal
  and teammate names gives no hit (the worklog's only hit is T062's own pattern). The
  private-name tests of both suites pass. `PANDORA_PRIVATE_NAMES` is not set in the build
  session's shell, so the check of the diff against the private names is left to the lead.
- T063: the review ran two rounds (below). No finding is open: each is fixed, rejected or
  deferred with its reason.

## Review round 1

Three lens finders (correctness, simplicity+security, shape) through the review workflow:
21 found, 21 after dedupe, 15 candidates, 0 refuters (no BLOCKER or HIGH), 15 survivors,
0 killed, 6 below the floor. The briefed security reviewer read 20 of 20 changed files and
found nothing at confidence 8 or above; every probe held (the report's numbers are in the
round's notes below).

- F1 MEDIUM `_journal/reply.py:190` — `_open_request_at` restated `lead._open_go_request` with a gate filter; fixed: `_open_go_request` takes an optional gate and the lead line calls it.
- F2 MEDIUM `_journal/reply.py:43` — `open_requests` took a boolean flag and `plan_reply` called it twice to rebuild a partition; fixed: `session_requests` is the 0.59.0 list, and `plan_reply` splits it once by the lead set.
- F3 MEDIUM `_journal/gates.py:564` — `_digest_step_of` repeated the liveness lookup of `_request_command_of` and each refusal read the stream twice; fixed: one `_go_db_path`, read once per refusal.
- F4 MEDIUM `_journal/reply.py:201` — the new lead functions typed the gate as `str`; fixed: `GoGate`.
- F5 LOW `_journal/check.py:186` — the Stop detail said the waiver is "printed below", which `journal.py check` in text mode does not print; fixed: "record a gate-waived waiver for T001 (the Stop block prints its command)".
- F6 LOW `_journal/reply.py:346` — the comment on `open: 0` said every open request got a row; fixed: it says a request on a lead stream gets no row and is not counted, so the marker may go.
- F7 LOW `_journal/reply.py:219` — the lead line built its own stream map; fixed: `lead._by_stream` and `_lead_children`.
- F8 LOW `_journal/reply.py:225` — the lead line built a command for every child past the 5-name cap; fixed: no command past the cap.
- F9 LOW `_journal/gates.py:417` — on a lead stream the read-go refusal printed a go request command that the journal refuses; fixed: `_go_db_path` gives none for a lead stream, so the refusal prints no command and the generic digest step (test `test_the_refusal_on_a_lead_stream_prints_no_command`, red before).

### Rejected findings

- `_journal/reply.py:297` (MEDIUM 80): a left-out request on a lead stream never closes, so the session's typed gate word stays dead; this is the consequence amendment A3 states (a planted mark can drop one session's gate word) and the lead ruled FR-014 so; the click on a new go request for the driven stream still records the go.
- `hooks/pre_tool_use.py:203` (LOW 60): `DIGEST_STEP` is a second copy of the generic text; the design keeps it because the hook imports no journal module, and a test pins the two equal.
- `_journal/plugin.py:184` (LOW 40): a backtick in a stream name breaks the Markdown code span; the command stays shell-safe inside single quotes, as in 0.59.0.
- `_journal/reply.py:234` (LOW 40): a planted `brief-sent` decides which streams the lead line names; a go there still needs the user's click, and such a writer can already force a go row.
- `_journal/reply.py:222` (LOW 35): the lead line's scan is quadratic per child with no cap on children; it is the cost of `lead._open_go_request`, which the lead handoff already pays, and DoS-class.
- `_journal/reply.py:302` (LOW 55): `plan_reply` looked up the driven stream's entry again by name; the fix of F2 replaced that lookup with the lead set.
- `_journal/reply.py:487` (MEDIUM 80): deferred: a TypedDict union for `authorize`'s answer would type the pre-existing answer of every branch; out of scope here.
- `_journal/reply.py:55` (MEDIUM 75): deferred: one `takes_go(entry)` predicate in `fold.py` for every site; the gates side is done by F3 and F9.
- `_journal/plugin.py:179` (MEDIUM 72): deferred: `digest_step` takes two Optionals that only work together; low value for one function with three callers.

## Review round 2

One reviewer with all lenses on the fix diff (round 1 state to now). F1 to F9 confirmed
fixed on evidence; the fixes broke no requirement (FR-006, FR-008, FR-013, FR-014, the
refusal texts, `lead_summaries`, the layer rule, Python 3.9). Four new findings, all LOW:

- N1 LOW `_journal/gates.py:388` — on a lead stream the read-go refusal (and a forced `mr-opened`) still says to record a go-requested, which the journal refuses there without `--force`; deferred: no go row and no lifted gate, and only a retired marker or a forced row reaches it.
- N2 LOW `_journal/gates.py:571` — `_go_db_path`'s docstring said a lead stream refuses a go request, but a forced one is accepted; fixed: the docstring names both cases.
- N3 LOW `_journal/reply.py:479` — two `GoGate` parameters get a plain `str` from their callers; deferred with the `authorize` answer type (round 1).
- N4 LOW `prd/lead-v2.worklog.md:75` — the Design still names the functions that F2 and F3 replaced; fixed: a build note under Design.

## What changed

- On a branch that names a live lead stream, the model's commit, push and PR creation are held whatever go the lead stream holds, and the hold names steps that work.
- In a lead session, a gate word with no request of its own records nothing and lists up to 5 child streams with an open request and their go request commands.
- A lead mark never moves a go: a request on a lead stream gets no row, and a gate word goes to the driven stream only when the session holds no open request at all.
- Every text that holds or refuses a publish tells the session to print the digest right before the Publish question.
- The Stop block says to run the verify and names the gate-waived waiver; it no longer offers a forced task-done.
