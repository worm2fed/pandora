---
type: worklog
title: "Worklog: A briefed security pass holds the publish until the built-in review is on record"
created: 2026-12-13
updated: 2026-12-14
tags:
  - worklog
  - shipgate
  - shipgate-hud
status: review
issue: "#58 (https://github.com/worm2fed/pandora/issues/58)"
prd: "./briefed-pass-hold.md"
related:
  - "../adr/0023-the-users-go-is-recorded-where-the-user-answers.md"
  - "../adr/0056-a-lead-resumes-through-a-skill-that-only-the-user-starts.md"
  - "../../../shipgate-hud/docs/adr/0005-the-publish-gate-checks-the-published-branch.md"
  - "../../../shipgate-hud/docs/adr/0010-the-publish-dialog-records-the-approval.md"
---

# Worklog: A briefed security pass holds the publish until the built-in review is on record

> Design and build plan for `./briefed-pass-hold.md` (#58). The decision records are ADR 0023
> amendment C (the rule) and ADR 0056 amendment A (the binding). The HUD's ADR texts are in
> this worklog until shipgate-hud 0.14.2 is on `main`. Release: shipgate 0.61.0 and
> shipgate-hud 0.15.0, in one PR.

---

# Design

## Approach

Designed inline, with no architect fan. The user's answers (forks 2 and 6, confirm item 3)
and the lead's rulings (the other forks, confirm items 1 and 2) leave one approach:
- one pure helper in `_journal/approval.py` names the hold; `publish_authorization` and
  `authorize` read it;
- `binds_session` leaves out four more rows;
- the HUD decodes one optional key and gains three hold kinds and one recording answer.

The trade-off: the contract gains an optional key (`reason` on a `held` publish) so that the
HUD can offer the right answer. A text-only change would make the HUD's dialog ask again after
each approval (fork 4).

## The rule, as the helper computes it

Input: one stream's rows, in any order; the helper reads them in seq order.

```
briefed      = any review-verdict with security_review.kind == "briefed"   (any seq, forced or not)
if not briefed: no hold
last_td      = max seq of task-done, else 0
after        = review-verdicts with seq > last_td and verdict in (ready, not-ready),
               a forced ready left out
if after and after[-1].verdict == "not-ready":        hold "not-ready"
if some built-in not-ready verdict (any seq, forced or not) has no later
   built-in ready verdict with no "forced" key:       hold "builtin-finding"
if any v in after with kind builtin, verdict ready:   no hold
if a waiver with seq > last_td:                       no hold
else:                                                 hold "security-review"
```

Three names, not two. `builtin-finding` and `security-review` are both an owed hold (no ready
built-in verdict after the last `task-done`), but they need different ways forward, and the
HUD offers the waiver on `security-review` only. Two names and a `waivable` flag would be one
more key that must agree with the name. A built-in finding voids every waiver until a newer
ready built-in verdict, also after the fix round's `task-done` (the lead's ruling from the
user's words, lead stream seq 7831).

A **waiver** is a `gate-decision` whose `gate` is `security-review`, whose `decision`,
trimmed and folded, is `waived`, with `raised_by: user`, a `source` in `USER_MARKERS`
(`dialog`, `shell`, `question`, `prompt`) and an actor of role `user`. The check mirrors
`_go_gate` and `_user_go_events` (`approval.py:14-56`), so the helper reads a marker the same
way the go does.

`security_review` that is not an object, or a `kind` that is not a string, is no briefed pass
and no built-in verdict: an imported row was never checked (#124's rule).

## Architecture

```mermaid
flowchart LR
  R[journal rows] --> H[approval.security_review_hold]
  H --> PA[approval.publish_authorization]
  H --> AZ[reply.authorize publish branch]
  PA --> MO[gates._validate_mr_opened]
  PA --> F[fold.fold_stream: publish]
  F --> ST[status --json]
  F --> PO[position --json / text]
  PO --> HO[handoff open gates]
  ST --> HUD[shipgate-hud journal.ts decodePublish]
  PO --> HUD
  HUD --> G[publish.ts gateVerdict: SecurityReview / NotReady / BuiltinFinding holds]
  G --> D[register.tsx dialog: Publish without the built-in review]
  D -->|journal.py append, source dialog| R
  AZ --> PT[hooks/pre_tool_use.py: unchanged, reads verdict and message]
```

**`shipgate/scripts/_journal/vocab.py`**
- `PublishHoldReason = Literal["security-review", "builtin-finding", "not-ready"]`.
- `SECURITY_REVIEW_GATE = "security-review"` and `WAIVED_DECISION = "waived"`.

**`shipgate/scripts/_journal/approval.py`**
- `security_review_hold(events) -> Optional[PublishHoldReason]`: the rule above. Pure.
- `PublishHeld` gains an optional `reason: PublishHoldReason`. Python 3.9: a `total=False`
  subclass carries the optional key; `kind` stays required.
- `publish_authorization(events)`: the 0.60.0 body computes `base`; when `base` is
  `authorized` and `security_review_hold(events)` names a hold, it returns
  `{"kind": "held", "reason": <hold>}`. Every other path returns what 0.60.0 returns.
- `user_go`, `commit_authorization` and `go_answer` do not change.

**`shipgate/scripts/_journal/reply.py`** (`authorize`, `reply.py:451-507`)
- The lead hold stays first (`reply.py:478`).
- At `gate == "publish"` only: `hold = security_review_hold(events)`.
- Go authorized and `hold` set: `verdict: hold`, `reason: <hold>`, `message` from
  `_security_hold_message(db_path, stream, hold)`, `request_command: None`; the subagent tail
  as for every hold.
- Go authorized and no hold: the 0.60.0 pass.
- No go: the 0.60.0 reason and text, plus `_security_hold_sentence(hold)` when `hold` is set.
  With no hold the text is byte for byte 0.60.0's.
- `plan_reply` does not change. Its stream choice changes only through `binds_session`.

**`shipgate/scripts/_journal/plugin.py`**
- `_suggest` gains an optional `actor` (printed as `--actor <actor>` before `--data`).
- `waiver_command(db_path, stream) -> Optional[str]`: `_suggest` of a `gate-decision` with
  `gate: security-review`, `decision: waived`, `raised_by: user`, `mode: ask`,
  `source: shell` and `question: "publish <stream> without the built-in /security-review"`,
  actor `user`. None when `_suggest` cannot print it (a stream name that does not print on one
  line). The texts say that the user runs it with `!`: the forgery net refuses it from the
  model.

**`shipgate/scripts/_journal/gates.py`** (`_validate_mr_opened`, `gates.py:345-361`)
- When `publish_authorization` is `held` with a `reason`, the refusal is the hold's own text
  (the steps of C6), plus "`--force` does not waive this". Otherwise `MR_OPENED_REFUSAL` as
  in 0.60.0.

**`shipgate/scripts/_journal/sessions.py`** (`binds_session`, `sessions.py:119-126`)
- Also `False` for `flow-completed`, `flow-abandoned`, and a `gate-decision` whose `gate`,
  trimmed and folded, is `close-out` or `security-review`. `event_session`'s docstring names
  the new rows and ADR 0056 amendment A.

**`shipgate/scripts/_journal/handoff.py`** (`handoff.py:239-245`) and **`position.py`**
(`position.py:397`, the text render)
- A `held` publish with a `reason` prints the hold and its way forward in one line. A `held`
  with no `reason` prints the 0.60.0 line.

**`shipgate-hud/hooks/journal.ts`** (on top of 0.14.2)
- `PublishHoldReason = 'security-review' | 'builtin-finding' | 'not-ready'`.
- The `held` variant of `PublishAuthorization` gains `reason?: PublishHoldReason`.
- `decodePublish` (`journal.ts:469`): for `held`, an absent `reason` gives `{ kind: 'held' }`;
  the three names give the key; any other value, `null` included, is a
  shape error at `<path>.publish.reason`. The rule of `decodeKind` in 0.14.2: absent is
  checked first, a present value decodes strictly.

**`shipgate-hud/hooks/publish.ts`** (on top of 0.14.2's `LeadHold`, `gateStreamOf`,
`heldSentence`, `unreviewedStreams`)
- `Hold` gains `{ kind: 'SecurityReview'; head; stream }`, `{ kind: 'NotReady'; head;
  stream }` and `{ kind: 'BuiltinFinding'; head; stream }`.
- `streamVerdict`: `authorized` passes; `held` with no `reason` holds `Unreviewed` (as
  today); `security-review` holds `SecurityReview`; `not-ready` holds `NotReady`;
  `builtin-finding` holds `BuiltinFinding`.
- The answers: `HoldAnswer` gains `'Waive'`; `WAIVE = 'Publish without the built-in review'`.
  - `canApprove(holds)`: an `Unreviewed` hold names a stream (0.14.2), and no hold of the line
    is `NotReady` or `BuiltinFinding` (the lead's ruling on T005).
  - `canWaive(holds)`: every hold of the line is a `SecurityReview` hold (the lead's ruling on
    T005).
  - `waivedStreams(holds)`: each stream a `SecurityReview` hold names, once, in textual order,
    leaving out a stream that a lead hold names (the rule of 0.14.2's A6 fix).
  - `holdOptions`: `[REFUSE, ONCE]`, then `APPROVE` when `canApprove`, else `WAIVE` when
    `canWaive`. At most one recording answer.
  - `holdAnswerOf`: `WAIVE` means `'Waive'` only when `canWaive`; any other text refuses.
- The record: `waiversOf(holds)` (one `Waiver` per `waivedStreams` entry, with its heads),
  `waiverData(waiver)` (the payload of FR-016) and `waiverArgs(waiver)`, the twins of
  `approvalsOf`, `approvalData` and `approvalArgs`. The env is `approvalEnv`.
- The texts: `subjectOf`, `stepOf` and `lineSteps` gain the three arms. `MISSING` gets the
  true condition (FR-018). The security-review, not-ready and finding clauses follow the
  rules in **The texts** below. A line with none of the new holds keeps 0.14.2's text byte for byte, except
  the `MISSING` fix.

**`shipgate-hud/hooks/register.tsx`**
- `passesOn` (the dialog's answer to a pass): `'Waive'` runs `waiverArgs` for each waiver
  with `approvalEnv($.session.id())`, as `'Approve'` runs `approvalArgs`, then passes. A failed
  run still passes (HUD ADR 0010 point 3).
- `vetoText` (`register.tsx:1300`): "record a deviation with `kind: veto` once you agree".

## The texts (drafts; the build may reword them, the rules bind)

The built texts differ from these drafts; the tests pin the built ones. Since T032 the `builtin-finding` texts say "found something and no ready built-in verdict came after it", not "on an earlier commit", and since T021 the HUD's texts say "another gate may still hold the command".

Rules for every new text:
- Name only steps that work. Name no step that the journal refuses on that stream.
- The model never records a go or a waiver. Each text says so.
- A printed command is the full `waiver_command`, and only in shipgate's skipped-run text. The
  HUD prints no command line with a stream name (0.14.2's rule).
- "Let it through once" passes the HUD's gate only, and another gate may still hold the
  command. No text promises the other gate's verdict: shipgate's command gate reads the branch
  of the command's directory, the HUD's gate the published branch.

shipgate, the skipped-run hold (`authorize`, reason `security-review`):

```
shipgate held this publish: stream 'feat/x' records a briefed security pass and no ready
built-in /security-review verdict since its last task-done. If this line also commits, run
the commit on its own first: the user's publish go covers it. Then run the built-in
/security-review on the commit and record its verdict with "security_review": {"kind":
"builtin", "ref": "<sha>", "files": <n>}; a finding is a not-ready verdict and a fix round.
Only the user waives the built-in run: with "Publish without the built-in review" in the
shipgate-hud publish dialog, or with their own `!` command:
`<waiver_command>`. If the user has just chosen that option in the dialog for this command,
run the command once more. Never record a go or a waiver on the user's behalf.
```

shipgate, the not-ready hold (`authorize`, reason `not-ready`):

```
shipgate held this publish: stream 'feat/x' records a briefed security pass, and its newest
review-verdict since its last task-done is not-ready. No waiver lifts this hold. Fix the
finding in a fix round: the fix, its task-done, the re-review, and the built-in
/security-review on the fix commit. If the finding is a false positive, record a new ready
verdict that closes it as rejected. The user can still run the command with their own `!`
command. Never record a go or a verdict on the user's behalf.
```

shipgate, the finding hold (`authorize`, reason `builtin-finding`):

```
shipgate held this publish: stream 'feat/x' records a briefed security pass, and a built-in
/security-review run found something on an earlier commit with no ready built-in verdict
after it. No waiver lifts this hold. If this line also commits, run the commit on its own
first. Then run the built-in /security-review on the fix commit and record its verdict with
"security_review": {"kind": "builtin", "ref": "<sha>", "files": <n>}. If its finding is a
false positive, close it as rejected in that ready verdict. The user can still run the
command with their own `!` command. Never record a go or a verdict on the user's behalf.
```

shipgate, the sentence after a `no-go` or `witness-waits` text: "This stream also owes the
built-in /security-review on the commit, or the user's waiver, before the push." / "This
stream also owes a ready built-in /security-review run on the fix commit before the push; no
waiver applies." / "This stream's newest verdict is also not-ready: the push waits for the fix
round."

The HUD, the security-review hold (dialog):

```
shipgate-hud holds `git push` for stream feat/x: it records a briefed security pass and no
ready built-in /security-review verdict since its last task-done. "Publish without the
built-in review" records your waiver of that run on stream feat/x; "Let it through once"
records nothing and passes this gate only: another gate may still hold the push.
Let it through?
```

The HUD, the not-ready hold (dialog):

```
shipgate-hud holds `git push` for stream feat/x: it records a briefed security pass, and its
newest review-verdict since its last task-done is not-ready. No waiver lifts this hold: the
push waits for a fix round and a new built-in run, or a ready verdict that closes the finding
as a false positive. "Let it through once" records nothing and passes this gate only. Your
own `!` command runs it. Let it through?
```

The HUD, the finding hold (dialog):

```
shipgate-hud holds `git push` for stream feat/x: it records a briefed security pass, and a
built-in /security-review run found something on an earlier commit with no ready built-in
verdict after it. No waiver lifts this hold: the push waits for a ready built-in run on the
fix commit. "Let it through once" records nothing and passes this gate only. Your own `!`
command runs it. Let it through?
```

The HUD's `MISSING` (FR-018): "the newest `review-verdict` since the last `task-done` with
`verdict: ready` (a forced one does not count), or the user's approval: a `gate-decision`
with `gate: publish`, `raised_by: user`, `decision: publish` and the marker `source: dialog`
or `source: shell`, recorded after the last `task-done`".

## Data flow

- Read: every `status --json`, `position --json` and `authorize` runs the helper over one
  stream's rows, already in memory. No new process, file read or import.
- Write: the HUD's waiver answer runs `journal.py append` once per waived stream, through the
  same `$.process.run` path and env as "Approve publishing". The user's `!` command runs the
  printed `waiver_command`. shipgate writes nothing new.

## API / contract changes

- `status --json` and `position --json`: `publish` of kind `held` may carry `reason`
  (`security-review`, `builtin-finding` or `not-ready`). Additive. Every entry of 0.60.0's golden fixture stays
  as it is. A reader that reads only `kind` (shipgate-hud 0.14.x) sees `held`.
- `authorize --json`: three new `reason` values with `verdict: hold`. The PreToolUse hook reads
  neither by name.
- `binds_session`: four more rows bind no session. `status --session` binds differently at 12
  of 101 rows that end a stream in this repo's journal (ADR 0056 amendment A).
- The journal takes a new `gate-decision` gate value, `security-review`. The shape does not
  change (`gate` is a free string).
- shipgate-hud: the dialog of a held line can show "Publish without the built-in review". The
  dependency range stays `shipgate >=0.32.0`.

## Reference implementation

- **The helper:** `publish_authorization` and `_user_go_events` (`approval.py:37-162`). Same
  module, same row reading (seq order, the last `task-done`, the forced ready left out, the
  user marker and actor). It is the reference because it is the rule the gate and the HUD
  already share (ADR 0009), not because it is the nearest code.
- **The hold text with a printed command:** `_hold_message` (`reply.py:406-435`) and
  `_request_command` (`plugin.py:93-101`). The waiver command reuses `_suggest`'s quoting and
  its one-line rule.
- **The HUD's second recording answer:** "Approve publishing": `approvalsOf`, `approvalData`,
  `approvalArgs`, `approvalEnv` (`publish.ts:1255-1302`) and its run in `register.tsx`. The
  waiver is its twin; it passed review in 0.10.0 and 0.11.1.
- **The HUD's decode of an optional key:** 0.14.2's `decodeKind` (absent first, strict when
  present).

## Risk ranking (signals, source `graph`)

| File | fix | churn | fan-in |
| --- | --- | --- | --- |
| `shipgate-hud/hooks/register.tsx` | high | top | low |
| `shipgate/tests/test_hud_contract.py` | mid | top | mid |
| `shipgate-hud/hooks/publish.ts` | top | high | low |
| `shipgate/scripts/_journal/vocab.py` | low | top | top |
| `shipgate-hud/hooks/journal.ts` | low | top | top |

`register.tsx` and `publish.ts` are `top` or `high`: T003 pins the HUD's suite before any
edit, and every new answer gets its test first. `vocab.py` and `journal.ts` have a `top`
fan-in: the declarations tasks (T004, T005) change them alone, reviewed before any body.

## HUD ADR texts (placed by T027 after shipgate-hud 0.14.2 is on `main`)

### HUD ADR 0005, amendment B

Header: `status: accepted (amendment A accepted 2026-12-13, shipgate-hud 0.14.2, #158;
amendment B accepted 2026-12-13, shipgate-hud 0.15.0, #58)`, `updated` the build's date,
`issue` adds `#58`, `related` adds shipgate ADR 0023 and `../../../shipgate/docs/prd/briefed-pass-hold.md`.
Summary line: "**Amended 2026-12-13 (shipgate-hud 0.15.0, #58):** a stream that the journal
holds for its built-in security review holds with its own kind. The dialog offers the user's
waiver of a skipped built-in run, never of a not-ready verdict or an open built-in finding,
and never beside "Approve publishing"."

```
## Amendment B (2026-12-13, #58): the security-review, not-ready and finding holds

Status: accepted. The user chose the waiver through this dialog and the `!` command (fork 2
of #58) and limited it to a skipped built-in run (confirm item 3). The lead ruled that a
dialog offers at most one recording answer (confirm item 2), and that a built-in finding voids
every waiver until a newer ready built-in verdict. The rule is shipgate ADR 0023, amendment C.

### Context

From shipgate 0.61.0, a stream that records a briefed security pass is held at the publish
gate until a ready built-in `/security-review` verdict is newer than its last `task-done`,
or until the user waives a skipped run; a `not-ready` verdict there holds until a fix
round, and a built-in finding holds until a ready built-in run. The
journal prints the hold as `publish: {kind: held, reason}`. Read as a plain `held`, the hold
offers "Approve publishing", whose go ends no such hold: the dialog would ask again after
each approval.

### Decision

B1. **The reason is read.** `publish` of kind `held` may carry `reason`: `security-review`,
    `not-ready` or `builtin-finding`. No key is the hold of 0.14.2. Any other value is a read that failed, and
    the gate holds as for any failed read.
B2. **Three hold kinds.** A held stream with `security-review` holds `SecurityReview`; with
    `not-ready`, `NotReady`; with `builtin-finding`, `BuiltinFinding`. None is an
    `Unreviewed` hold, so none offers "Approve publishing" and no approval records on its
    stream.
B3. **The waiver answer.** A line whose every hold is a `SecurityReview` hold offers
    "Publish without the built-in review" as its third answer. It records one
    `gate-decision` per distinct `SecurityReview` stream, in textual order, by the actor
    `user`, with `gate: security-review`, `decision: waived`, `raised_by: user`,
    `mode: ask`, `source: dialog` and a question that names the held commands. The run sets
    `CLAUDE_CODE_SESSION_ID` as ADR 0010 does. Then the line passes this gate. A failed
    record still passes. A stream a lead hold names gets no waiver.
B4. **At most one recording answer, and none past a finding.** A recording answer passes
    the whole line, so a line with any `NotReady` or `BuiltinFinding` hold offers `Refuse`
    and `Let it through once` only: no "Approve publishing" and no waiver. Otherwise a line
    with an `Unreviewed` hold offers "Approve publishing" and no waiver, as in 0.14.2. The
    waiver shows only when every hold of the line is a `SecurityReview` hold, so a later try
    that holds for the security review alone offers it. A line of lead holds or failed reads
    offers `Refuse` and `Let it through once` only.
B5. **The texts.** The `SecurityReview` text names the stream, the built-in run, the waiver
    answer and the user's own `!` command. The `NotReady` text names the stream, the fix
    round and the false-positive verdict. The `BuiltinFinding` text names the stream and the
    ready built-in run owed on the fix commit. Both of these say that no waiver applies. All
    three say that "Let it through once" passes this gate only. The `Unreviewed` text states the true
    condition: the newest verdict since the last `task-done` is ready (a forced one does
    not count), or the user's approval.
B6. **The lead hold comes first.** `gateStreamOf` turns a lead stream into a lead hold
    before `publish` is read (amendment A), so no new kind names a lead stream.

### Where the two gates differ

- **The hook order.** shipgate's command gate is a PreToolUse hook. This gate is a mod's
  `tool.check`, which the mod API of Claude Code 2.1.346 runs after the PreToolUse hooks,
  with their decision in the verdict beneath it. This gate asks before it reads that
  verdict. So after a waiver click the command gate's earlier answer denies that one call;
  when both gates read the same stream, the command passes when the model runs it again.
  Not probed live.
- **"Let it through once"** passes this gate only. shipgate's command gate checks the branch
  of the command's directory, not the published branch, so it may or may not hold the same
  command. The texts say only that another gate may still hold it (the rule of amendment A:
  a text never promises the other gate's verdict).

### What a planted row or value gains

- A planted briefed or `not-ready` verdict adds a hold. A planted ready built-in verdict ends
  the `SecurityReview` and `BuiltinFinding` holds, as a ready verdict ends the `Unreviewed`
  hold today.
- A waiver row needs a `source` marker. shipgate's forgery net refuses a model's append that
  carries one, so the model writes no waiver through its tools.
- A `reason` outside the three values holds as a failed read. It never passes.

### Alternatives considered

- **Read `reason` and change only the text.** The dialog would still offer "Approve
  publishing", whose go ends no hold.
- **"Approve publishing" also records the waiver.** One click would then publish past the
  built-in run without the user choosing that.
- **Offer both recording answers on a mixed line.** Rejected by the lead: one meaning and one
  write per dialog.

### Consequences

- The HUD writes a second kind of row, the waiver, by the same path as the approval.
- With a shipgate older than 0.61.0 no `reason` arrives, and the gate behaves as 0.14.2.
- The `Hold` union gains three variants; every reader with no exhaustive switch gets its case
  from a test.
```

### HUD ADR 0005, amendment A: the closing note on "Known limit: the close-out window"

```
*Closed 2026-12-13 (shipgate 0.61.0, #58):* a close-out row and a row that ends a stream
bind no session (shipgate ADR 0056, amendment A). The lead stays bound to its lead stream,
and this gate holds a fallback publish there with the lead hold. With a shipgate older than
0.61.0 the window stays.
```

### HUD ADR 0010, pointer under decision 1

```
*Pointer 2026-12-13 (shipgate-hud 0.15.0, #58):* a line held only for a stream's built-in
security review offers "Publish without the built-in review" in place of "Approve
publishing". It records the user's waiver (`gate: security-review`, `source: dialog`) by the
path of decision 2. A dialog offers at most one recording answer (HUD ADR 0005,
amendment B).
```

## Security notes (for the review)

`shipgate/scripts/_journal/` runs inside every hook call that reaches the journal, and
`shipgate-hud/hooks/` runs on every user's machine in every project they open (root
`CLAUDE.md`; the config's Security-sensitive areas). No file under `shipgate/hooks/` changes.

**What each changed path trusts**
1. `security_review_hold`, `publish_authorization`, `authorize`: the journal's rows, which
   any session of the project writes. It trusts `security_review.kind`, `verdict`,
   `forced`, the `task-done` seqs, and a waiver row's `gate`, `decision`, `raised_by`,
   `source` and actor role. A field of the wrong type is no briefed pass, no built-in verdict
   and no waiver.
2. `waiver_command`: the stream name (from the journal; `_suggest` quotes it with `shlex`
   and prints nothing for a name that does not print on one line) and the db path from the
   sidecar (the same rule).
3. `binds_session`: a row's `type` and `gate`.
4. The HUD's decode: `publish.reason` from the `journal.py` its own lookup found (beside the
   plugin or the plugin cache, never a path from the project).
5. The HUD's waiver run: the stream name (the `streamName` brand: not empty, no control
   character), the held commands' heads (a closed set), the session id from the engine. The
   args go to `$.process.run` as a list: no shell reads them. The payload is
   `JSON.stringify` of fixed keys.

**What a planted row can do, and the bound**
- **A planted briefed verdict** (`append` takes `review-verdict` from the model): it adds a
  hold on its stream. It opens nothing.
- **A planted `not-ready` verdict:** it adds the not-ready hold. A planted built-in
  `not-ready` also voids every waiver until a newer ready built-in verdict. It opens nothing.
- **A planted ready built-in verdict:** it ends an owed hold (both names), and a ready one
  closes a not-ready hold. `append` needs a passing `verify-run` after the last `task-done`, a `ref`
  and `files` above 0 for it, all of which the model can write. The bound: the stream is then
  where 0.60.0 left it. The push still needs the user's publish go; `mr-opened` and the HUD
  still need a ready verdict or the go, as in 0.60.0. This is decision 16's known limit.
- **A planted `task-done`** (needs a passing `verify-run` that names it): it ends the user's
  go and any waiver, and it voids every earlier built-in verdict. It ends a not-ready hold,
  but an owed hold follows at once. So it only adds holds.
- **A planted waiver:** it needs a `source` marker. The forgery net refuses a model's
  `gate-decision` append that carries `source`, at any gate and with any actor
  (`pre_tool_use.py` `judge_event`); T015 proves it for this row in each append form. A
  waiver with no marker, another marker, another actor or an older seq ends nothing. Written
  by the user's `!`, the HUD's dialog or a model's own script (decision 21's accepted limit),
  it ends the skipped-run hold until the next `task-done`, and nothing else: no go, no end of
  a not-ready or finding hold. The bound: 0.60.0's behaviour.
- **A planted close-out row or `flow-completed` / `flow-abandoned`:** it removes a binding
  and never adds one. Any normal row binds a session, so it gains nothing a normal row does
  not give. A `flow-completed` also finishes the stream, as before.
- **A planted waiver on a lead stream:** taken, and inert. A lead stream records no briefed
  pass without `--force`, and the lead hold comes first in `authorize` and in the HUD.
- **A hostile `reason`** (a broken or future `journal.py`): a shape error; the HUD holds as
  for a failed read and offers no recording answer.

**The law that bounds all of them:** the rule only adds holds to 0.60.0. For every row set,
when 0.60.0's `publish_authorization` or `authorize` holds, 0.61.0's holds too. The waiver
only ends a hold that 0.61.0 adds. T006 and T010 test this law over their tables. A second
law: a built-in `not-ready` verdict with no later ready built-in verdict voids every waiver, at
any seq (T006).

**What does not change**
- No hook script changes. The no-op path: in a project with no journal each hook writes
  nothing, prints nothing and exits 0 (T002 pins it before any edit). A journal failure in
  the command gate passes the command (`command_gate` passes on any answer but `hold`).
- The HUD's no-journal path runs no process (0.14.2's pin). Its fail-closed `.catch` denies a
  publish command on a throw in the new code.
- `user_go`, the recorder and the forgery net do not change. Only the recorder, the HUD's
  dialog and the user's `!` write a go or a waiver that counts.

## CLAUDE.md / impact-map compliance

- Two plugins in one PR: shipgate 0.61.0 and shipgate-hud 0.15.0. Each `plugin.json` and its
  marketplace entry move together. Release notes live in each `CHANGELOG.md` only.
- Tags after the merge: `shipgate--v0.61.0` and `shipgate-hud--v0.15.0`
  (`claude plugin tag --push` in each plugin directory).
- Python 3.9: no `match`, no runtime `X | Y`; the optional `reason` key uses a `total=False`
  TypedDict.
- Every shipgate test module starts with `import _sandbox`. The binding tests use the nested
  layout when they find a directory from the working directory.
- Public repo: tests and fixtures use generic names (`feature/x`, `chore/lead`). No session
  id, terminal name or private name in any file. The engine's declarations are cited by
  version only; no line of them is copied.
- The HUD's ADR 0005 and 0010 change only after 0.14.2 is on `main` (T027).

---

## What changed

- On a stream whose review ran the briefed security pass, a push or a PR now waits for a ready built-in `/security-review` verdict on the commit, also after your publish go.
- A built-in finding holds the push until a fix round and a new ready built-in run; no click lifts it.
- You can skip the built-in run with "Publish without the built-in review" in the shipgate-hud dialog, or with your own `!` command; the model can never record that waiver.
- After a lead records your close-out answer, the lead session stays bound to its lead stream, so the HUD keeps showing it.
- A stream with no briefed pass, and a project with no journal, see no change.

# Build Plan

Tasks are ordered by dependency. Tests come before the code they test (red, then green). Each
task names its verify command. Proving runs: each alone, unpiped, in the foreground, in the
main session, with a 600000 ms timeout, cited as typed. Start only after shipgate-hud 0.14.2
is on `main`; T001 takes it into this branch.

## Pins (before any edit)

- [x] T001 — Take in `main` with shipgate-hud 0.14.2: `git fetch origin`, merge `origin/main` into this branch, and confirm that `shipgate-hud/.claude-plugin/plugin.json` says 0.14.2 and that #158's HUD ADR texts are in place; record the merge commit here — file(s): none — done when: the branch holds 0.14.2 and the tree is clean. Verify: `git --no-optional-locks status`, `git log --oneline -3`
- [x] T002 — Pin shipgate's no-op path: a test class `TestBriefedPassNoOpPins` in `test_hooks.py` (nested layout, branch `feature/x`, no journal): `git push`, `gh pr create --fill` and `git commit -m x && git push` through `pre_tool_use` write nothing, print nothing and exit 0, and the tree does not change; the existing pins `TestUnjournaledProjectIsInert`, `TestPreToolUseNoOpPath`, `TestLeadV2NoOpPins`, `TestCommandGateFailurePolicy` and `TestADbNullProjectPassesTheGates` stay as they are. Record the pass counts of the three suite parts and the astrolabe suite on `python3` — file(s): `shipgate/tests/test_hooks.py` — done when: it passes on the untouched code, on `python3` and on `/usr/bin/python3`, and the counts are in this worklog. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_hooks.py'`, `/usr/bin/python3 -m unittest discover -s shipgate/tests -p 'test_hooks.py'`, the three parts, `python3 -m unittest discover -s astrolabe/tests`
- [x] T003 — Pin the HUD: record the pass count of the untouched suite on 0.14.2; from here to T030 no existing HUD test line is removed or changed, except lines this worklog lists — file(s): none — done when: the suite passes and its count is here. Verify: `claude plugin test shipgate-hud`; at T030, `git diff -U0 <0.14.2 merge commit> -- shipgate-hud/tests/ | grep -E '^-[^-]'` prints only listed lines

## Declarations (reviewed alone before any body)

- [x] T004 — shipgate declarations only: `PublishHoldReason`, `SECURITY_REVIEW_GATE`, `WAIVED_DECISION` in `vocab.py`; the optional `reason` on `PublishHeld`; `security_review_hold` declared and raising `NotImplementedError`, called by nothing yet; `waiver_command` declared the same way; `_suggest`'s `actor` parameter, unused — file(s): `shipgate/scripts/_journal/vocab.py`, `shipgate/scripts/_journal/approval.py`, `shipgate/scripts/_journal/plugin.py` — done when: the j-part and `test_journal_approval.py` pass unchanged on `python3` and `/usr/bin/python3`, and the lead has read the declarations alone. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_journal_approval.py'`, `/usr/bin/python3 -m unittest discover -s shipgate/tests -p 'test_journal_approval.py'`
- [x] T005 — HUD declarations only: `PublishHoldReason` and the optional `reason` in `journal.ts` (the decoder leaves it out until T019); `Hold.SecurityReview`, `Hold.NotReady`, `Hold.BuiltinFinding`, `'Waive'`, `WAIVE`, `Waiver`, `canWaive`, `waivedStreams`, `waiversOf`, `waiverData`, `waiverArgs` in `publish.ts`; each new switch arm and body throws `unimplemented` — file(s): `shipgate-hud/hooks/journal.ts`, `shipgate-hud/hooks/publish.ts` — done when: the type check exits 0, the untouched tests pass, and the lead has read the declarations alone. Verify: the type check of T024, `claude plugin test shipgate-hud`

## The rule

- [x] T006 — Test first: the helper table of SC-001 (each case with its expected hold) in a new class `TestSecurityReviewHold`; `publish_authorization` returns `{kind: held, reason}` only in the cases of FR-011 and today's value in every other case; the law of the security notes over the table (when 0.60.0's rule holds, 0.61.0's holds); the void law: on every row set that holds a built-in `not-ready` verdict with no later non-forced ready built-in verdict, adding a waiver at any seq never ends the hold — file(s): `shipgate/tests/test_journal_approval.py` — done when: it fails on T004's stub, then passes after T007. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_journal_approval.py'`
- [x] T007 — The body of `security_review_hold`, and `publish_authorization` reads it — file(s): `shipgate/scripts/_journal/approval.py` — done when: T006 passes on `python3` and `/usr/bin/python3`, and `test_journal_status.py`, `test_journal_position.py` and `test_hud_contract.py` pass unchanged. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_journal_approval.py'`, `/usr/bin/python3 -m unittest discover -s shipgate/tests -p 'test_journal_approval.py'`, `python3 -m unittest discover -s shipgate/tests -p 'test_hud_contract.py'`

## The binding

- [x] T008 — Test first (SC-006), nested layout: a lead session's close-out row on a finished child, and its `flow-completed` there, leave `session_match` on the lead stream; a waiver row and a `flow-abandoned` bind no session; a child's own `flow-completed` binds as before; `last_writer` skips the four rows; `plan_reply` with a typed `publish` and no open request in a lead session after a close-out plans no row and prints the lead line; the binding tests of ADR 0056 (`test_journal_status.py` around `test_a_lead_whose_newest_row_is_on_a_completed_child`) keep their values — file(s): `shipgate/tests/test_journal_status.py`, `shipgate/tests/test_journal_lead.py` — done when: it fails on the untouched `sessions.py`, then passes after T009. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_journal_status.py'`
- [x] T009 — `binds_session` leaves out the four rows; `event_session`'s docstring names them — file(s): `shipgate/scripts/_journal/sessions.py` — done when: T008 passes on `python3` and `/usr/bin/python3`, and `test_journal_lead.py`, `test_attribution.py` and `test_journal_check.py` pass unchanged. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_journal_status.py'`, `/usr/bin/python3 -m unittest discover -s shipgate/tests -p 'test_journal_status.py'`, `python3 -m unittest discover -s shipgate/tests -p 'test_journal_lead.py'`

## The command gate and `mr-opened`

- [x] T010 — Test first (SC-002, FR-006 to FR-009) in `TestAuthorize`: the reasons and texts of each state; the skipped-run text holds the built-in step, `"kind": "builtin"`, the dialog answer's label, the printed waiver command with `--actor user` and `"source": "shell"`, and "once more"; the not-ready text holds the fix round, "No waiver" and the false-positive verdict, and no waiver command; the finding text (`builtin-finding`, after the fix round's `task-done`, also with a waiver on record) holds the fix commit's built-in run and "No waiver", and no waiver command or dialog label; the no-go text plus the one sentence; a stream with no briefed pass gets 0.60.0's message byte for byte (the expected strings written out); the commit gate as in 0.60.0; a lead stream answers `lead-stream` first; a subagent gets the subagent tail; the law over the states (when 0.60.0 holds, 0.61.0 holds) — file(s): `shipgate/tests/test_journal_approval.py` — done when: it fails on the untouched `authorize`, then passes after T011. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_journal_approval.py'`
- [x] T011 — `authorize` reads the helper at the publish gate; `_security_hold_message`, `_security_hold_sentence`; `waiver_command` and `_suggest`'s `actor` — file(s): `shipgate/scripts/_journal/reply.py`, `shipgate/scripts/_journal/plugin.py` — done when: T010 passes on `python3` and `/usr/bin/python3`; no `NotImplementedError` is left in `_journal/`. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_journal_approval.py'`, `/usr/bin/python3 -m unittest discover -s shipgate/tests -p 'test_journal_approval.py'`, `grep -n NotImplementedError shipgate/scripts/_journal/*.py`
- [x] T012 — Test first (SC-003, FR-010) in `TestGateMrOpened`: `mr-opened` exits with the gate code and appends nothing under each hold, with and without `--force`; its refusal holds the hold's steps; it is accepted after a ready built-in verdict and after a waiver on a skipped-run hold, and never after a waiver on a not-ready or finding hold — file(s): `shipgate/tests/test_journal_gates.py` — done when: it fails, then passes after T013. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_journal_gates.py'`
- [x] T013 — `_validate_mr_opened` prints the hold's refusal when `reason` is set — file(s): `shipgate/scripts/_journal/gates.py` — done when: T012 passes, and `MR_OPENED_REFUSAL`'s tests pass unchanged. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_journal_gates.py'`
- [x] T014 — Test first, then the body (FR-012): `handoff`'s open-gates line and `position`'s text name each hold and its way forward; a `held` with no `reason` prints 0.60.0's line — file(s): `shipgate/tests/test_journal_handoff.py`, `shipgate/tests/test_journal_position.py`, `shipgate/scripts/_journal/handoff.py`, `shipgate/scripts/_journal/position.py` — done when: the new tests fail, then pass, and the old ones pass unchanged. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_journal_handoff.py'`, `python3 -m unittest discover -s shipgate/tests -p 'test_journal_position.py'`
- [x] T015 — The forgery net proof (SC-005), a pin of today's behaviour, not red first: a model's append of the exact waiver row (`gate: security-review`, `decision: waived`, `raised_by: user`, `source: dialog` and `shell`) is denied in each form: `--data`, `--data=`, `--batch` with a quoted heredoc whose JSONL line names `"actor": "user"`, and inside `bash -c`; the same row with no `source` passes the hook and ends no hold (with T006's case) — file(s): `shipgate/tests/test_hooks.py` — done when: it passes on `python3` and `/usr/bin/python3`. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_hooks.py'`, `/usr/bin/python3 -m unittest discover -s shipgate/tests -p 'test_hooks.py'`
- [x] T016 — The contract (SC-004): three new golden scenarios, a stream with each hold (`security-review`, `builtin-finding`, `not-ready`), each with the user's publish go; regenerate the HUD's fixture; every existing golden entry stays byte for byte — file(s): `shipgate/tests/test_hud_contract.py`, `shipgate-hud/tests/fixtures.journal.ts` — done when: the contract test passes and `git diff` of the fixture adds lines only. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_hud_contract.py'`, `git diff -U0 -- shipgate-hud/tests/fixtures.journal.ts | grep -E '^-[^-]'` prints nothing

## The skill texts

- [x] T017 — `security-review.md` (FR-024: the hold, the fix round's new built-in run, the user-only waiver of a skipped run, the built-in finding that voids it until a newer ready built-in verdict, the false-positive verdict; step 4 keeps its order rule) and `record.md` ("The user's go": one sentence on the hold). No cut: if a pin of `test_prose.py` moves, grep the phrase first and keep every glossary term — file(s): `shipgate/skills/review/references/security-review.md`, `shipgate/skills/review/references/record.md` — done when: `test_prose.py` passes and `review/SKILL.md` is unchanged. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_prose.py'`

## shipgate-hud

- [x] T018 — Test first (SC-008, decode): `reason` absent, `security-review`, `builtin-finding` and `not-ready` decode; `"Security-Review"`, `""`, `null`, `1` are shape errors at `$.features[0].publish.reason` and `$.publish.reason`; every golden entry of T016 decodes to the reason it prints — file(s): `shipgate-hud/tests/journal.test.ts` — done when: it fails on T005, then passes after T019. Verify: `claude plugin test shipgate-hud`
- [x] T019 — `decodePublish` reads `reason` — file(s): `shipgate-hud/hooks/journal.ts` — done when: T018 passes and the suite passes. Verify: `claude plugin test shipgate-hud`
- [x] T020 — Test first (FR-014 to FR-018): the `gateVerdict` rows for a target and a bound stream with each reason; the options law: no line offers both `APPROVE` and `WAIVE`, a `NotReady` line and a `BuiltinFinding` line offer neither, a mixed `Unreviewed` and `SecurityReview` line offers `APPROVE` and records on the `Unreviewed` streams only; the flip law: adding a `reason` to a held stream never turns a hold into a pass; `waiversOf` leaves out a stream a lead hold names; `waiverData` is exactly the payload of FR-016; the texts of FR-017 and FR-018 (stream name, built-in step, the waiver label, `!`, "passes this gate only"; the `NotReady` and `BuiltinFinding` texts hold no waiver label); every 0.14.2 text test stays as it is, except the `MISSING` lines this worklog lists — file(s): `shipgate-hud/tests/publish.test.ts` — done when: it fails on T005's stubs, then passes after T021. Verify: `claude plugin test shipgate-hud`
- [x] T021 — `streamVerdict`, the answers, the waiver record and the texts — file(s): `shipgate-hud/hooks/publish.ts` — done when: T020 passes and every other test passes. Verify: `claude plugin test shipgate-hud`
- [x] T022 — Test first (SC-008, the dialog): with a world whose stream has the skipped-run hold, `WAIVE` runs exactly one `append` with `waiverArgs` and `CLAUDE_CODE_SESSION_ID`, then passes; `Refuse`, `Let it through once`, a typed `Publish without the built-in review` on a `NotReady` or a `BuiltinFinding` line and a dismissed dialog run no `append`; a not-ready line and a finding line offer `Refuse` and `Let it through once` only; a failed waiver run still passes; the veto prompt says `kind: veto` — file(s): `shipgate-hud/tests/register.test.ts` — done when: it fails, then passes after T023. Verify: `claude plugin test shipgate-hud`
- [x] T023 — `passesOn` runs the waivers; `vetoText` names the kind; no `unimplemented` throw left — file(s): `shipgate-hud/hooks/register.tsx` — done when: T022 passes, the suite passes, and `grep -n unimplemented shipgate-hud/hooks/*.ts shipgate-hud/hooks/*.tsx` prints nothing. Verify: `claude plugin test shipgate-hud`
- [x] T024 — The HUD type check, by the README's first trap and the rule the lead gives for reading the engine's declarations; record the engine version only, never a line of the declarations — file(s): none — done when: `tsc` exits 0. Verify: `tsc -p shipgate-hud`

## Docs, release and checks

- [x] T025 [P] — shipgate: the README (the command gate's holds, their three reasons and the waiver; the `authorize` reasons row; the binding rule beside ADR 0056), the CHANGELOG entry `v0.61.0` (its only home: the rule, the two reasons, the waiver, `reason` in the contract, the binding, the known limits), the version 0.61.0 in `plugin.json` and the marketplace — file(s): `shipgate/README.md`, `shipgate/CHANGELOG.md`, `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` — done when: all say 0.61.0 and the README copies no changelog entry. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_release.py'`, `claude plugin validate shipgate`
- [x] T026 [P] — shipgate-hud: the README's publish gate section (the three holds, the waiver answer, at most one recording answer, the `!` waiver command in the generic form of the approval's), the CHANGELOG entry `v0.15.0`, the version 0.15.0 in `plugin.json` and the marketplace; the range stays `shipgate >=0.32.0` — file(s): `shipgate-hud/README.md`, `shipgate-hud/CHANGELOG.md`, `shipgate-hud/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` — done when: all say 0.15.0. Verify: `claude plugin validate shipgate-hud`, `python3 -m unittest discover -s shipgate/tests -p 'test_release.py'`
- [x] T027 — Place the HUD ADR texts of this worklog: HUD ADR 0005 amendment B and its header, the closing note under amendment A's close-out limit, the pointer under HUD ADR 0010 decision 1 — file(s): `shipgate-hud/docs/adr/0005-the-publish-gate-checks-the-published-branch.md`, `shipgate-hud/docs/adr/0010-the-publish-dialog-records-the-approval.md` — done when: the three texts are in place on top of 0.14.2's. Verify: `claude plugin validate shipgate-hud`
- [x] T028 — The start-time A/B (SC-011): two plugin copies (the merge base with 0.14.2 and the build), on a copy of this repo's journal in the scratchpad: `status --json --session <s>` and `authorize --gate publish --branch <b> --json`. Alternate the copies, drop a warm-up round, run the A/B twice; bar +5 ms. Near the bar, split the cost in-process first — file(s): none — done when: both runs are under the bar and their numbers are here. Verify: the A/B script, run twice
- [x] T029 — The replay (SC-007): the scratchpad replay of the rule and of the binding, on the build's code, over this repo's journal (read-only) — file(s): none — done when: it prints 1 held `mr-opened` row of 70 (the veto of lead seq 7831 does not move it: the journal holds 1 built-in `not-ready` verdict and no waiver) and 37 of 37 close-outs on the lead stream, or the worklog says why the counts moved. Verify: the replay script
- [x] T030 — The final runs, after `git fetch origin` and taking in `main` if it moved: the three shipgate parts on `python3`; `test_hooks.py`, `test_journal_approval.py`, `test_journal_gates.py` and `test_journal_status.py` on `/usr/bin/python3`; the astrolabe suite; `claude plugin validate shipgate`; `claude plugin validate shipgate-hud`; `claude plugin test shipgate-hud`; `tsc -p shipgate-hud`; the T003 diff check; a grep of the diff against fd53d90 for private names, tracker ids, paths and session ids — file(s): none — done when: every command exits 0 and the grep finds no hit. Verify: the commands above, each in its own run

- [x] T031 — Review round 1 fix round: F1 to F19 of "Review round 1" (F20 at T030); the code fixes by the two workers, tests first where behaviour changed, the doc fixes by the orchestrator — file(s): shipgate/scripts/_journal/approval.py, gates.py, handoff.py, position.py, sessions.py, shipgate/tests/test_journal_approval.py, test_journal_status.py, test_hooks.py, shipgate-hud/hooks/publish.ts, shipgate-hud/tests/publish.test.ts, register.test.ts, both READMEs, shipgate/CHANGELOG.md, ADR 0023, HUD ADR 0005, security-review.md, shipgate-hud/.claude-plugin/plugin.json, .claude-plugin/marketplace.json — done when: each fix is in, its test passes, and no existing test line changed beyond the planned `MISSING` line. Verify: the module runs below, `claude plugin test shipgate-hud`, `tsc`

- [x] T032 — Review round 3, by the user's decision (lead stream seq 7956): a ready built-in verdict lifts the owed hold only when it is newer than both the last `task-done` and the newest built-in `not-ready` verdict; the `builtin-finding` texts drop "on an earlier commit"; N1 to N5 and the rest of F19 — file(s): shipgate/scripts/_journal/approval.py, gates.py, reply.py, vocab.py, shipgate/tests/test_journal_approval.py, test_journal_gates.py, shipgate-hud/hooks/publish.ts, shipgate-hud/tests/publish.test.ts, the PRD, ADR 0023, ADR 0056 — done when: the edge rows and their neighbours pass, red first; both laws stay green; no existing test line changes. Verify: the module runs, `claude plugin test shipgate-hud`, the three shipgate parts

## Publish (no build tasks; the lead asks the user for each go)

- The full built-in `/security-review` on the commit, with the security notes above as its
  brief.
- The commit, the push and the PR, which says "Closes #58".
- The merge, on its own question from the lead.
- The tags `shipgate--v0.61.0` and `shipgate-hud--v0.15.0` on the merged commit.

## Traceability

- FR-001 → T006, T007
- FR-002 → T006, T007, T010, T012
- FR-003 → T006, T007, T010
- FR-004 → T006, T007, T015
- FR-005 → T004, T006, T007
- FR-006 → T010, T011
- FR-007 → T010, T011
- FR-008 → T010, T011
- FR-009 → T010, T011
- FR-010 → T012, T013
- FR-011 → T006, T007, T016
- FR-012 → T014
- FR-013 → T008, T009
- FR-014 → T018, T019
- FR-015 → T020, T021, T022
- FR-016 → T020, T021, T022, T023
- FR-017 → T020, T021
- FR-018 → T020, T021
- FR-019 → T022, T023
- FR-020 → T016, T018, T026
- FR-021 → T006, T010, T014, T020
- FR-022 → T002, T030
- FR-023 → T015, T020
- FR-024 → T017
- FR-025 → T025, T026, T030
- SC-001 → T006
- SC-002 → T010
- SC-003 → T012
- SC-004 → T016
- SC-005 → T015
- SC-006 → T008
- SC-007 → T029
- SC-008 → T018, T020, T022
- SC-009 → T002, T003
- SC-010 → T002, T003, T030
- SC-011 → T028
- SC-012 → T024, T025, T026, T030

Uncovered ids: 0 listed, 0 new task, 0 linked to a planned task, 0 with a reason.

## Follow-ups (none built, none filed)

- **The digest names a waiver on record.** Bar: not passed (display; the waiver is the user's
  own row). Home: shipgate, `digest`.
- **A dialog publish go binds its session.** The waiver binds none, a `source: dialog` go
  binds. A lead that approves a child's push from its own checkout moves to the child. Bar:
  not passed (0 such rows found; the close-out case is fixed here). Home: shipgate, ADR 0023
  §13.
- **A lead's `capture-done` on a child binds the lead** (ADR 0056 amendment A's limit). Bar:
  not passed (0 of 37 close-outs). Home: shipgate.
- **A waiver row on a lead stream is taken.** It is inert. Bar: not passed. Home: shipgate,
  with #158's follow-up on a go row on a lead stream.
- **The hook order is not probed live.** Both orders are covered by the texts. Bar: not
  passed. Home: the shipgate-hud README, once proven.

## Deviations & notes (filled during implementation)

- 2026-12-13 — Design session: this worklog, the PRD and the two shipgate ADR amendments.
  `links uncovered` on the PRD: 37 ids, 0 uncovered. The ranking above is the one
  `design-committed` records.
- 2026-12-13 — The lead's veto (lead stream seq 7831, read from the user's words of seq 7800;
  this stream seq 7832): a built-in `not-ready` verdict with no newer ready built-in verdict
  voids every waiver, also after the fix round's `task-done`. The helper gains a third hold
  name, `builtin-finding`; the HUD a third hold kind, `BuiltinFinding`, with no waiver answer.
  Changed: the PRD (FR-003, FR-004, FR-005, FR-008, FR-009, FR-014, FR-015, FR-017, FR-024,
  SC-001, SC-002, SC-008; the executive line became a constraint), ADR 0023 amendment C,
  the rule, the texts, the HUD ADR text, the security notes and T005, T006, T010, T012, T016,
  T017, T018, T020, T022, T029. The replay counts do not move. A second `design-committed`
  records it.

- 2026-12-13 — Build session, T001: merged `origin/main` (5f95da8, shipgate-hud 0.14.2) into the branch as the merge commit 3983e55, no rebase. `plugin.json` says 0.14.2; HUD ADR 0005 amendment A is in place. The design files stay uncommitted.

- 2026-12-13 — T002: `TestBriefedPassNoOpPins` (`test_hooks.py`) passes on the untouched code. Baseline counts on `python3`, with the pin: `test_[a-i]*` 1110 (1 skipped), `test_j*` 1564, `test_[k-z]*` 877 (1 skipped), astrolabe 27 (1 skipped); `test_hooks.py` 335 on `python3` and on `/usr/bin/python3`.

- 2026-12-13 — T003: the untouched HUD suite on 0.14.2 passes, 1324 pass, 0 fail, 7 files (`claude plugin test shipgate-hud`). The T030 diff check runs against the merge commit 3983e55.

- 2026-12-13 — T004: the lead read the declarations alone and ruled that they stand, with three notes. (1) ADR 0023 C4 and the helper's docstring now name the order of the holds when two apply: `not-ready`, `builtin-finding`, `security-review` (design-change; the rule's pseudocode already had this order). (2) `authorize`'s three reasons come from the vocab `Literal`, not new string literals. (3) T015 runs the printed `waiver_command` string, as printed, through the hook.

- 2026-12-14 — T005: the lead read the HUD declarations alone and ruled that they stand, with one ruling (lead seq 7875, from the user's answer at seq 7800): a recording answer passes the whole line, so a line with any `NotReady` or `BuiltinFinding` hold offers no recording answer, and the waiver shows only when every hold is a `SecurityReview` hold. Changed (design-change): HUD ADR 0005 amendment B3 and B4 in this worklog, `canApprove` and `canWaive` above, PRD FR-015. T020 pins it as a law. Notes: `PublishHoldReason` moved above the doc comment of `PublishAuthorization`; `Position.publish` reaches the stored `$.state` view, and the view's shape tag stays `shipgate-hud.view-v6`, because the HUD moves the tag only when a stored value lacks a key the new code needs (0.6.0, 0.8.0, 0.9.0) and `reason` is optional; a test pins a stored 0.14.2 view with no `reason`. Each reader of `Hold` with no exhaustive switch gets its case for the three new kinds by a test, and no stub survives. File notes: the type lives in `types/index.d.ts`, not `journal.ts`; `register.tsx` gained a throwing `'Waive'` arm for the exhaustive `passesOn` switch.

- 2026-12-14 — T004 and T005 recorded: `test_journal_approval.py` 112 OK on `python3` and `/usr/bin/python3` with the declarations; the j-part last ran on the tree before them (1564 OK, T002) and runs again in T030. The HUD type check is a scratch tsconfig in the session scratchpad whose `typeRoots` point at the main checkout's engine declarations (engine 2.1.346): 0 errors on 0.14.2 and 0 with the declarations; the HUD suite 1324 pass.

- 2026-12-14 — T027: placed HUD ADR 0005 amendment B (dated 2026-12-14, the build's date, with the lead's T005 ruling in its status line), its header and summary line, the closing note under amendment A's close-out limit, and the pointer under HUD ADR 0010 decision 1 (it also says that a line with a finding offers no recording answer). Two slips of the draft fixed in both copies: "outside the two values" became three, and "gains two variants" became three.

- 2026-12-14 — T021 review: the draft of FR-017 had the HUD's texts say that shipgate's command gate "still holds the command unless the project turned that gate off". That promises the other gate's verdict, which the lead's rule forbids: shipgate reads the branch of the command's directory, the HUD the published branch, so `git push origin feature/x` from `main` is checked against another stream or none. Changed (design-change): FR-017, the texts rule, the security-review dialog draft, HUD ADR 0005 amendment B "Where the two gates differ" (both copies); the HUD's texts now say "passes this gate only: another gate may still hold the command", 0.14.2's lead wording.

- 2026-12-14 — T006 to T017 (shipgate) and T018 to T023 (shipgate-hud) were built by two Opus workers in parallel, tests first; the orchestrator reviewed each diff against this design. Red-then-green per task: T006 failures=8, errors=120 on the stub, then 119 OK; T008 failures=14 and 3, then green; T010 failures=9, errors=17, then 127 OK; T012 failures=13, then 153 OK; T014 failures=3 and 3, then green; T018 7 fail, T020 45 fail, T022 6 fail, then green. T015 is a pin (3 tests): the hook denies the waiver row with `source` `dialog` and `shell` by `--data`, `--data=`, `--batch` with a quoted heredoc and `"actor": "user"`, and `bash -c`, and it denies the printed `waiver_command` string run as printed (for `feature/x` and `-odd`), on `python3` and `/usr/bin/python3`; the row with no `source` passes the hook and ends no hold. The laws of T006: the rule only adds holds, over 16105 row sets and 78915 waiver placements; the void law over 7616 row sets and 37452 waiver placements. The HUD laws of T020 run over 1000 and 600 generated hold lines. Existing test lines changed: none in shipgate; one in shipgate-hud, the planned `MISSING` line (the `NEEDS` constant in `publish.test.ts`, FR-018).
- 2026-12-14 — Deviations of the workers, accepted: the shipgate hold texts live in `gates.py`, not in the `authorize` module, because the layout test forbids an import from a later layer and `mr-opened` needs the same steps; the new tests are new classes, so no existing line changed; the binding tests pass `--db` and find no directory from the working directory, so they need no nested layout; T016 adds a third golden journal, so no existing golden seq moves; `approvalsOf` returns no approval and `waiversOf` no waiver when the dialog does not offer that answer (the T005 ruling); `handoff`'s hold line is short to fit `BRIEF_LINE_CHARS`.
- 2026-12-14 — Rulings on the workers' questions: the `not-ready` and `builtin-finding` sentences after a no-go text add no "never record" clause, because the 0.60.0 text before them already ends "Never record the go on their behalf" and no waiver applies; the waiver's gate is read exactly, as `_go_gate` reads a go's gate, while the binding reads it trimmed and in any case, so a padded gate only removes a binding; a built-in ready, then a built-in `not-ready`, then a briefed ready with no `task-done` between holds nothing, as FR-003 and the rule say (listed as an edge in the report).
- 2026-12-14 — T024: `tsc` 0 errors (engine 2.1.346). T025, T026: shipgate 0.61.0 and shipgate-hud 0.15.0 in both `plugin.json` files and the marketplace; the two CHANGELOG entries; both READMEs; the glossary gains "briefed-pass hold" and "security-review waiver". The HUD view's shape tag stays `shipgate-hud.view-v6`.
- 2026-12-14 — T028, the A/B (30 rounds per copy, alternated, a warm-up round dropped): run 1 `status --json --session` +1.9 ms, `authorize --gate publish` +1.1 ms; run 2 +1.6 ms and +0.3 ms. Both runs are under the +5 ms bar.
- 2026-12-14 — T029, the replay on the build's code: 1 of 71 `mr-opened` rows held (`not-ready`); 38 of 38 close-out rows leave the lead bound to its lead stream (0 of 38 on 0.60.0). The counts moved from the design's 70 and 37 because one `mr-opened` and one close-out row were written after the design; neither changes a result. The replay judges a stream's kind from the whole journal: a lead stream converted later is the lead's stream at an earlier close-out too.

- 2026-12-14 — T031, the review round 1 fix round: the shipgate worker fixed F5, F6, F7, F9, F10, F15, F16, F17 (F9 red first: `FAILED (errors=3)`, `TypeError`); the HUD worker fixed F1, F8, F14, F18 (7 red, then 1422 pass); the orchestrator fixed F2, F3, F4, F11, F12, F13, the README half of F14, and F19. No existing test line changed in shipgate; in shipgate-hud only the planned `MISSING` line.

- 2026-12-14 — T030, the final runs after `git fetch origin` (main unmoved at 5f95da8): `test_[a-i]*` 1114 OK (1 skipped), `test_j*` 1608 OK, `test_[k-z]*` 877 OK (1 skipped); on `/usr/bin/python3` `test_hooks.py` 338, `test_journal_approval.py` 129, `test_journal_gates.py` 153, `test_journal_status.py` 233, all OK; astrolabe 27 OK (1 skipped); both `claude plugin validate` pass; `claude plugin test shipgate-hud` 1422 pass; `tsc` 0 errors (engine 2.1.346); the T003 check lists only the planned `MISSING` line; the replay gives 1 of 71 and 38 of 38; the private-name grep finds nothing. The first j-part run failed 3 tests of `test_journal_retro.py`: F9 was reverted and every run above came after it.

- 2026-12-14 — T032, review round 3 (the user's decision, lead stream seq 7956): the edge "a built-in ready, then a built-in `not-ready`, then a briefed ready, no `task-done` between" now holds `builtin-finding` until a new ready built-in run. The helper checks the open finding before a ready built-in verdict after the last `task-done`. Red first: `FAILED (failures=8)`, then green; new rows: with a `task-done` between, with a forced built-in ready after the `not-ready`, with a waiver, with a new ready built-in run (no hold), and a forced built-in `not-ready` then a briefed ready. The laws: the rule only adds holds over 16105 row sets and 78915 waiver placements; the void law over 7616 row sets and 37452 placements, 5016 of the row sets holding (4932 before). The golden fixture did not change. The `builtin-finding` texts in shipgate and the HUD now say "found something and no ready built-in verdict came after it", since a finding can sit on the same commit. Changed: FR-003, FR-008, ADR 0023 C2 and C6, the rule's pseudocode. N1, N2 and the rest of F19: ADR 0023 C and ADR 0056 A rewrapped to 92 columns. N3, N4, N5 fixed. The replay on this code: 1 of 71 `mr-opened` rows held (seq 4868, 2026-11-30, `not-ready`), 38 of 38 close-out rows bound to the lead stream: no count moved.

## Review round 1

Agents path (the `workflow-fallback` deviation): four `code-reviewer` agents on Opus over the working tree against 5f95da8, with the lenses correctness, conventions + design, briefed security (the `security-review` skill's criteria, the threat model of the security notes) and shape. No BLOCKER or HIGH finding. The briefed security pass read the 40 changed files (26 code and doc files in full, the test files by class, the PRD by its FR index) and ran its 9 probes: each clean. The correctness reviewer fuzzed 200,000 row sets with hostile field types: 0 law failures, 0 exceptions. Verdict: not ready, for the fix round below.

- F1 LOW `shipgate-hud/hooks/publish.ts:1712` — `waiverArgs` passes the stream as its own argument, so a stream name that starts with `-` fails to record the waiver; use `--stream=<name>`.
- F2 MEDIUM `shipgate/README.md:135` — the `status` row says `reason` comes with every briefed-pass hold; FR-011 sets it only where the 0.60.0 rule authorizes.
- F3 MEDIUM `shipgate/README.md:490` — "every hold or refusal of a publish names the digest step" is no longer true: the briefed-pass texts name none, and no Publish question follows them.
- F4 MEDIUM `shipgate/skills/review/references/security-review.md:28` — step 4's reason ("a go asked earlier would let the push pass a later finding") is stale on a stream with a briefed pass.
- F5 MEDIUM `shipgate/scripts/_journal/approval.py:65` — a go shares `PublishHeld`, so the type of a go admits `reason`.
- F6 MEDIUM `shipgate/scripts/_journal/gates.py:349` — the three hold-text tables are keyed by `str`, not by `PublishHoldReason`.
- F7 MEDIUM `shipgate/scripts/_journal/approval.py:146` — the rule of the counted verdicts (after the last `task-done`, a forced ready left out) is written twice, in the helper and in the 0.60.0 base.
- F8 LOW `shipgate-hud/hooks/publish.ts:486` — on a line with a stream that lacks review and a security-review stream, "Approve publishing" also lets the security-review stream through this gate, and the question does not say so.
- F9 LOW `shipgate/scripts/_journal/sessions.py:133` — `binds_session` raises `TypeError` on a `source` that cannot be hashed (pre-existing; a raw SQLite row reaches it, and a crash in `authorize` passes the command).
- F10 LOW `shipgate/tests/test_hooks.py:3927` — T015 does not pin the here-string and pipe forms of the waiver append, which the hook denies.
- F11 LOW `shipgate/CHANGELOG.md:89` — the entry and ADR 0023 C5 say the hook reads `verdict` and `message` only; it reads `request_command` too.
- F12 LOW `shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md:?` — amendment C's consequences state the hook order as a fact; it is documented, not probed live.
- F13 LOW `shipgate-hud/.claude-plugin/plugin.json:4` — the description and its marketplace entry do not name the waiver.
- F14 LOW `shipgate-hud/hooks/publish.ts:?` — `holdsFinding` also covers `NotReady`, against the PRD's term "finding hold"; the HUD README mixes "lacks review" and "is not reviewed".
- F15 LOW `shipgate/scripts/_journal/approval.py:170` — `_security_kind` returns an open `str`, not a `SecurityReviewKind`.
- F16 LOW `shipgate/scripts/_journal/position.py:387` — the held-with-reason line is built twice, in `position` and in `handoff`.
- F17 LOW `shipgate/scripts/_journal/approval.py:193` — `_is_waiver` restates the user-row test of `_user_go_events`.
- F18 LOW `shipgate-hud/hooks/publish.ts:1386` — `SecurityKind` restates three `Hold` kinds by hand instead of deriving them.
- F19 LOW `shipgate-hud/README.md:186` — doc lines past the file's wrap width (the HUD README, HUD ADR 0005 B1 and B5, ADR 0023 C4 and C6).
- F20 LOW `shipgate/docs/prd/briefed-pass-hold.worklog.md:5` — the front matter of the worklog and the PRD is stale (`updated`, `status`).

### Rejected findings

- `shipgate-hud/hooks/publish.ts:1681` (MEDIUM 90): deferred — `Waiver` and `Approval`, `waiversOf` and `approvalsOf`, `recordWaiver` and `recordApproval` are twins of one shape; the design names them twins and the lead reviewed the `Waiver` declaration (T005); a tagged `UserRecord` is a follow-up.
- `shipgate/scripts/_journal/sessions.py:120` (LOW 80): deferred — the gate `close-out` is spelled bare here and in `closeout.py` and `retro.py`; one constant in `vocab.py` touches files outside this change.
- `shipgate/scripts/_journal/plugin.py:140` (LOW 70): deferred — `_suggest`'s `actor` is `Optional[str]` by the reviewed T004 signature; a `Literal` is a follow-up.
- `shipgate/scripts/_journal/reply.py:452` (LOW 70): deferred — `authorize` returns `Dict[str, Any]` (pre-existing); a typed answer is a follow-up.
- `shipgate-hud/hooks/publish.ts:1700` (LOW 60): deferred — no contract case sends the HUD's waiver payload through `_is_waiver`; the approval has the same gap; a follow-up.
- `shipgate-hud/hooks/publish.ts:1654` (LOW 75): deferred — `approvalArgs` has F1's defect since 0.10.0; its fix changes a 0.14.2 test pin, so it is a follow-up.
- `shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md:?` (LOW 50): rejected — the ADRs keep the counts of the decision (70, 37), and the worklog logs why the replay now counts 71 and 38.
- `shipgate-hud/tests/publish.test.ts:?` (LOW 50): rejected — the separate import lines keep every existing test line unchanged, as the additive-only pin asks.

## Review round 2

One `code-reviewer` on Opus with every lens (correctness, conventions + design, security, shape) over the fix round, at the two-round cap. 18 of F1 to F19 are fixed on evidence; F19 is fixed in part. F20 is fixed: the front matter of the worklog and the PRD says `updated: 2026-12-14`. A fuzz of the tree against 5f95da8 over 60,000 row sets with no briefed pass and 60,000 with one: 0 differences in `publish_authorization` and `go_answer` where 0.60.0 must hold, 0 breaks of "the rule only adds holds", 0 exceptions. No BLOCKER, HIGH or MEDIUM finding. The five new LOW findings stay open at the cap, deferred to the lead with the rest of F19: none changes a hold, a text the model reads, or a test.

- N1 LOW `shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md:541` — amendment C has lines of 94 and 95 characters (541, 601 to 603, 620, 624, 627); the file wraps at 92.
- N2 LOW `shipgate/docs/adr/0056-a-lead-resumes-through-a-skill-that-only-the-user-starts.md:148` — amendment A has lines of 94 and 95 characters (148, 168, 199) past the file's width.
- N3 LOW `shipgate/scripts/_journal/vocab.py:180` — the waiver comment omits `raised_by: user`, which the helper requires.
- N4 LOW `shipgate/scripts/_journal/reply.py:493` — pyright reports `stream: str | None` passed to `_security_hold_message(stream: str)`; the same pattern stands at 484, 506 and 517, and the stream is never None on that path.
- N5 LOW `shipgate/scripts/_journal/gates.py:391` — the comment says each handoff line stays within `BRIEF_LINE_CHARS`; that holds for the value, while the printed line with its prefix is 161 to 162 characters, as other open-gate lines are.

### Rejected findings

- `shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md:541` (LOW 85): deferred — N1, open at the two-round cap; a wrap-only change for the lead's open list.
- `shipgate/docs/adr/0056-a-lead-resumes-through-a-skill-that-only-the-user-starts.md:148` (LOW 70): deferred — N2, open at the cap; a wrap-only change.
- `shipgate/scripts/_journal/vocab.py:180` (LOW 80): deferred — N3, open at the cap; a comment-only change.
- `shipgate/scripts/_journal/reply.py:493` (LOW 90): deferred — N4, open at the cap; the stream is set on that path, as at the three older call sites.
- `shipgate/scripts/_journal/gates.py:391` (LOW 55): deferred — N5, open at the cap; a comment-only change.
- `shipgate/scripts/_journal/sessions.py:133` (LOW 35): deferred — F9 reverted at T030: the j-part failed 3 tests of `test_journal_retro.py` (`TestRetroCraftedJournal`, case "list source"), which pin that a crafted journal with a list `source` exits 1 through that raise; `binds_session` keeps 0.60.0's line, and a guard that keeps retro's report is a follow-up.
- `shipgate-hud/README.md:186` (LOW 85): deferred — F19 in part: the HUD docs now fit their width; the ADR lines left are N1 and N2.

## Review round 3

The user's third round (lead stream seq 7956), for the edge and the open LOW findings. One `code-reviewer` on Opus with every lens over this round's diff. N1 to N5 and the rest of F19 are fixed on evidence: the rewrapped ADR amendments keep every word (687 words and 15 list items in ADR 0056 A; 45 list items in ADR 0023 C, the only word changes being the intended edits). The edge holds as the user decided, and the rule still only adds holds. No BLOCKER, HIGH or MEDIUM finding.

- G1 LOW `shipgate/scripts/_journal/gates.py:366` — the not-ready texts' false-positive route ("record a new ready verdict that closes it as rejected") leads to the `builtin-finding` hold when the not-ready verdict is built-in; a lost round, never a wrong pass.
- G2 LOW `shipgate/docs/prd/briefed-pass-hold.worklog.md:225` — the draft texts still say "on an earlier commit"; fixed with a pointer under the drafts' header.

### Rejected findings

- `shipgate/scripts/_journal/gates.py:366` (LOW 80): deferred — G1, open after the third round (no fourth round): the fix names a built-in ready verdict in the false-positive route of the not-ready texts (shipgate, the HUD, FR-008).

## Rejected findings
