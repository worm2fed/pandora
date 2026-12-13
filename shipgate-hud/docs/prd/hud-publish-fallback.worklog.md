---
type: worklog
title: "Worklog: The publish gate reads no go from a lead stream"
created: 2026-12-13
updated: 2026-12-13
tags:
  - worklog
  - shipgate-hud
status: designed
issue: "#158 (https://github.com/worm2fed/pandora/issues/158)"
prd: "./hud-publish-fallback.md"
related:
  - "../adr/0005-the-publish-gate-checks-the-published-branch.md"
  - "../adr/0010-the-publish-dialog-records-the-approval.md"
  - "../../../shipgate/docs/adr/0053-a-lead-stream-is-marked-when-it-opens-and-lifts-no-gate.md"
---

# Worklog: The publish gate reads no go from a lead stream

> Design and build plan for `./hud-publish-fallback.md` (#158). The decision record is HUD
> ADR 0005, amendment A, with a dated pointer in HUD ADR 0010. Release: shipgate-hud 0.14.2.

---

# Design

## Approach

Designed inline, with no architect fan: the user's answer to fork 1 and the lead's rulings on
forks 2 to 9 (stream seq 7682 to 7690) leave one approach. It is the smallest change that
makes a lead stream's `publish` unreadable for the gate:
- the decoders read `kind`;
- `register.tsx` builds a `LeadStream` variant that carries no `publish`;
- `publish.ts` turns that variant into a new hold kind with its own text.

The trade-off is a stricter HUD gate in a lead session. It holds a publish with no stream of
its own, which shipgate's command gate passes. The user chose that (fork 1).

## The defect on 0.14.1 (proven with a fixture journal)

A scratch journal: a lead stream with a user publish go, a session bound to it, the checkout
on `main`. The path (line numbers at 250260a):
1. `register.tsx:1842` `tool.check{Bash}` → `gateInputsOf` → `publishInputsOf` (`:1651`).
2. `refresh` → `bindSession` (`:723`): `status --session --branch=main` gives `sessionMatch`
   = the lead stream → `boundRefresh` (`:773`): `position --stream <lead> --json`.
3. `boundOf` (`:1601-1604`) copies `refreshed.position.publish`: `authorized`. No decoder
   reads `kind` (`journal.ts` `decodeFeature` `:501-515`, `decodePosition` `:868-911`).
4. `branchTarget` (`:1567-1577`): `status --branch=main` gives no match → `NoStream`.
5. `publish.ts` `gateVerdict` (`:161`) → `targetVerdict` (`:193`) → `boundVerdict` (`:208`) →
   `streamVerdict` (`:222`): `Pass Authorized`.

With the go: `git push`, `git push origin <tag>`, `git push --tags`,
`git push origin --delete <branch>` and `gh pr create --fill` pass with no dialog, and so does
`git push origin <lead stream>` (`streamVerdict` via `targetVerdict` `:196`). With no go:
`git push` holds `Unreviewed` on the lead stream, offers "Approve publishing", and the
journal takes that approval on the lead stream (exit 0; the fold then prints `authorized`).

## Architecture

Three pure layers change, and one effect layer. `views.tsx` and `position.ts` do not change:
nothing there draws `publish` (fork 5).

```mermaid
flowchart LR
  S[status --json entry] -->|kind| D[journal.ts decoders]
  P[position --json] -->|kind| D
  D --> R[register.tsx branchTarget / boundOf]
  R -->|TargetBinding.LeadStream / BoundStream.LeadStream| G[publish.ts gateVerdict]
  G -->|Hold.LeadStream| T[hold texts, dialog options]
```

**`hooks/journal.ts`**
- `StreamKind = 'work' | 'lead'` (exported).
- `StatusFeature.kind: StreamKind` and `PositionDoc.kind: StreamKind`.
- `decodeKind: Decoder<StreamKind>`: an absent key (`undefined`) is `work`; `"work"` and
  `"lead"` are themselves; any other value is a shape error at the key's path
  (`$.features[i].kind`, `$.kind`), with `expected` "'work' or 'lead'". `null` is a shape
  error too: absent is not null (the rule of `nullable`). The other keys decode as before.

**`hooks/publish.ts`**
- `TargetBinding` gains `{ kind: 'LeadStream'; branch: BranchName; stream: StreamName }`.
- `BoundStream` gains `{ kind: 'LeadStream'; stream: StreamName }`.
- `Hold` gains `{ kind: 'LeadStream'; head: PublishHead; stream: StreamName; via: LeadVia }`,
  with `LeadVia = 'Target' | 'Bound'`: the lead stream was the target, or the bound stream
  the target fell back to.
- `targetVerdict`: `LeadStream` → a lead hold, `via: 'Target'`. `boundVerdict`: `LeadStream` →
  a lead hold, `via: 'Bound'`. `streamVerdict`, `lineVerdict` and the `Stream` arms do not
  change.
- `unreviewedStreams`, `canApprove`, `holdOptions`, `holdAnswerOf`, `approvalsOf`,
  `approvalData` and `approvalArgs` do not change: they collect `Unreviewed` holds only, so a
  lead hold adds no approval (FR-004 follows from the types; T006 pins it).
- The texts: `subjectOf`, `stepOf` and `lineSteps` gain a `LeadStream` arm. `heldText` and
  `denyReason` keep their output byte for byte on a line with no lead hold (FR-009). On a line
  with a lead hold, the `MISSING` clause applies only to the other holds, and the lead clauses
  follow (below).

**`hooks/register.tsx`**
- `branchTarget` (`:1567`): the `status --branch` entry's `kind` decides:
  `lead` → `{ kind: 'LeadStream', branch, stream }`, else today's `Stream` with its `publish`.
- `Refreshed.Bound` gains `streamKind: StreamKind`, set in `boundRefresh` (`:773`) from the
  decoded `position --json`. `viewAfter` (`:818`) drops it: `HudView.Bound` and the `$.state`
  contract do not change, and the view's shape tag stays `shipgate-hud.view-v6` (fork 8).
- `boundOf` (`:1601`): `streamKind` `lead` → `{ kind: 'LeadStream', stream }`, else today's
  `Stream`.

## The texts (drafts; the build may reword them, the rules below bind)

> Superseded in part by review rounds 1 and 2 (below): the target clause names no shipgate
> claim, the bound clause and the target step were reworded. The code and FR-007 hold the
> final texts.

Rules (fork 4, lead stream seq 7681):
- Name only steps that work on a lead stream: the checkout of the work stream the command
  belongs to; "Let it through once"; the user's own `!` command.
- Name no `review-verdict` step, no `go-requested` command and no go recorded on the user's
  behalf.
- Name `!` generically: never print a command line that holds the stream's name (see the
  security notes).
- For `via: 'Target'`, say that shipgate's command gate holds the same command, and that the
  user's own `!` command runs it. The text stays true in either hook order.

Drafts:
- `subjectOf`: `` stream <name>, a lead stream ``.
- The lead clause (dialog and refusal): "A lead stream takes no go, so no review verdict and
  no approval opens a publish there (shipgate ADR 0053, amendment A). It runs in the checkout
  of the work stream it belongs to, or as the user's own `!` command."
- The target clause (`via: 'Target'` only): "shipgate's own command gate holds a publish of a
  lead stream's branch as well, so only the user's own `!` command runs it."
- The model's step: "run the command in the checkout of the work stream it belongs to, where
  that stream's go works".
- The model's tail on a line with no `Unreviewed` hold: "or stop and ask the user: a lead
  stream takes no approval. The user can let it through once in the dialog this gate shows,
  or run it with their own `!` command. Never record a go on their behalf." A line that also
  holds a work stream `Unreviewed` keeps today's tail for that stream and adds this one.

One bound lead hold, as the dialog shows it:

```
shipgate-hud holds `git push` for stream lead/x, a lead stream. A lead stream takes no go, so
no review verdict and no approval opens a publish there (shipgate ADR 0053, amendment A). It
runs in the checkout of the work stream it belongs to, or as the user's own `!` command.
"Let it through once" records nothing. Let it through?
```

## Data flow

Read only. `status --branch` and `position --stream` already run for each checked line; the
change reads one more key from each. No new process, no new file read, no new write. The
approval path writes less: never on a lead stream.

## API / contract changes

- journal.py's JSON: the HUD reads `kind` (shipgate 0.58.0). Additive on the read side; no
  shipgate change. The range stays `shipgate >=0.32.0`.
- User-visible: the lead hold's dialog (two options) and texts. Every other hold, text and
  option is byte-identical (FR-009).
- `$.state`: no change.

## Reference implementation

- **The hold with no approval:** `Hold.Unreadable` in `hooks/publish.ts`: its own subject
  (`subjectOf`), its own step (`READ_STEP`), and no approval, because `unreviewedStreams`
  skips it. The lead hold mirrors it. It is the reference because the same shape already
  passed review twice (R2-N1, D14), not because it is the nearest sibling.
- **The absent key with a meaning:** `decodeReviewRound` (absent is `Unprinted`, shipgate
  before 0.52.0) and `decodeCapTokens` (absent is `Unknown`) in `hooks/journal.ts`: absent is
  checked first; a present value decodes strictly.
- **A variant with no payload it must not carry:** `TargetBinding.NoStream`.

Signals on the reference files were not compared: the three are in the files this change
already edits, and the reading above settles the choice.

## Risk ranking (signals, source `graph`)

| File | fix | churn | fan-in |
| --- | --- | --- | --- |
| `shipgate-hud/README.md` | high | top | - |
| `shipgate-hud/tests/register.test.ts` | high | top | low |
| `shipgate-hud/hooks/register.tsx` | high | top | low |
| `shipgate-hud/tests/journal.test.ts` | mid | top | low |
| `shipgate-hud/hooks/publish.ts` | top | high | low |

`register.tsx` and `publish.ts` are `top` or `high`: T001 and T002 pin their current
behaviour before any edit.

## Security notes (for the review)

`shipgate-hud/hooks/` runs on every user's machine in every project they open (root
`CLAUDE.md`; the config's Security-sensitive areas).

**What the changed code trusts**
1. `kind` in `status --json` stream entries and at the top of `position --json`, printed by
   the `journal.py` the HUD's own lookup found (`journalScript`, beside the plugin, or the
   plugin cache; never a path from the project). The fold computes it from journal rows:
   `stream_kind` yields only `work` or `lead`.
2. The stream name in the hold text. It already passes the `streamName` brand
   (`journal.ts:80-82`: not empty, no control character), and 0.14.1 already prints it in the
   `Unreviewed` hold.

**What a planted row or a hostile value can do, and the bound**
- **A planted lead mark** (`flow-started` with `kind: lead`, or a `lead-stream` deviation):
  it turns a stream's holds into lead holds and removes "Approve publishing" for that stream.
  It never turns a hold into a pass (FR-011, SC-006). On a stream with build evidence the
  mark needs `--force`, and the row stays (shipgate ADR 0053 point 2).
- **A `kind` outside `work` and `lead`** (a broken or future journal.py): a shape error, so
  the read fails and the gate holds `Unreadable`. It never passes.
- **No `kind`** (shipgate 0.32.0 to 0.57.x): a work stream, as 0.14.1 reads every stream.
  That shipgate has no lead stream and its command gate holds no lead branch either.
- **A hostile stream name:** no control character gets through the brand, so no line break
  enters the dialog. Backticks or markdown in the name can shape the text, as in 0.14.1. The
  lead texts print no command line with the name, so a name cannot craft a `!` command that
  the user copies.
- **No new process, read or write.** The approval path never writes on a lead stream.

**What does not change**
- The no-op path: `publishInputsOf` returns `NoProject` before any read (`register.tsx:1653-1655`).
  The kind is read only inside a `Target`. T001 pins it before the edit.
- The fail-closed `.catch` (`register.tsx:1847`): a throw in the new code denies a publish
  with `FAIL_CLOSED`, so a stub left behind by T003 denies, never passes.
- The gate stays a net for a forgetful model, not a boundary (`publish.ts:94-96`).

## Known limits (named in HUD ADR 0005, amendment A)

- **The close-out window.** After the lead records a close-out answer on a finished child,
  `session_match` is null until the lead's next row on its own stream. The bound stream is
  then `None`, and a publish with no stream of its own passes as `NoStream`, before and after
  this change. Proven with the fixture: `session_match: null`, `branch_match: null`,
  `lead_match: <lead>`, and `git push` from `main` passes with no dialog.
  The user decided that its fix goes into #58 (a comment on #58 holds the cause); #58
  closes this limit. No follow-up of this change covers it.
- **The hook order.** Not proven; no live probe (fork 2). The texts are true in either order.
- **A finished lead stream as the target** holds here and passes in shipgate (`not-live`).

## CLAUDE.md / impact-map compliance

- One plugin: shipgate-hud. No file under `shipgate/` or `astrolabe/` changes.
- A behaviour change: the version moves to 0.14.2 in `shipgate-hud/.claude-plugin/plugin.json`
  and in the marketplace entry, in the same change. The release notes live in
  `shipgate-hud/CHANGELOG.md` only; the README links to it.
- The tag `shipgate-hud--v0.14.2` goes on the commit that bumps the version, once it is on
  `main` (`claude plugin tag --push` in `shipgate-hud/`).
- Public repo: tests and fixtures use generic names (`lead/x`, `feature/target`).

---

## What changed

- In a session bound to a lead stream, a push or a PR with no stream of its own now asks: an old go on the lead stream opens nothing.
- A push of a lead stream's own branch now holds, whatever go the lead stream holds.
- The dialog for a lead hold offers only "Refuse" and "Let it through once", so one click can no longer record a go that never ends on a lead stream.
- The hold text names only the ways that work on a lead stream: the work stream's checkout, "Let it through once", or the user's own `!` command.
- A work stream, and a project with no journal, see no change.

# Build Plan

Tasks are ordered by dependency. Tests come before the code they test (red, then green). Each
task names its verify command. Run `claude plugin test shipgate-hud` from the repo root.

## Pins (before any edit)

- [x] T001 — Pin the no-op path: a project with no sidecar, and one whose sidecar says `"db": null`, pass each of `git push`, `git push origin v1`, `git push --tags`, `git push origin --delete feature/x` and `gh pr create --fill` to the verdict beneath, with no process run, no dialog and no text — file(s): `shipgate-hud/tests/register.test.ts` — done when: it passes on the untouched hooks (the tests at `register.test.ts:1289`, `:1299` and `:1882` stay as they are). Verify: `claude plugin test shipgate-hud`
- [x] T002 — Pin the work-stream gate: record the pass count of the untouched suite; from here to T013 no existing test line is removed or changed — file(s): none — done when: the untouched suite passes and its count is in this worklog. Verify: `claude plugin test shipgate-hud`; at T013, `git diff -U0 250260a -- shipgate-hud/tests/ | grep -E '^-[^-]'` prints nothing

## Declarations (reviewed alone before T004)

- [x] T003 — Declarations only: `StreamKind` and `kind` on `StatusFeature` and `PositionDoc` (the decoders set `work` until T005); `TargetBinding.LeadStream`, `BoundStream.LeadStream`, `Hold.LeadStream` with `LeadVia`; `Refreshed.Bound.streamKind`; each new switch arm throws `unimplemented` — file(s): `shipgate-hud/hooks/journal.ts`, `shipgate-hud/hooks/publish.ts`, `shipgate-hud/hooks/register.tsx` — done when: `tsc -p shipgate-hud` exits 0, the untouched tests pass, and the lead or a reviewer has read the declarations alone. Verify: `tsc -p shipgate-hud`, `claude plugin test shipgate-hud`

## The kind

- [x] T004 — Test first: `kind` decodes in both commands (SC-005): `"lead"` is lead; absent and `"work"` are work; `"Lead"`, `""`, `null`, `1` and `[]` are a shape error at `$.features[0].kind` and at `$.kind`; every golden status entry and every golden position decodes to the kind it prints: the two entries of the lead scenario as lead, every other entry as work (deviation D1) — file(s): `shipgate-hud/tests/journal.test.ts` — done when: it fails on T003's placeholder, then passes after T005. Verify: `claude plugin test shipgate-hud`
- [x] T005 — `decodeKind`, read by `decodeFeature` and `decodePosition` — file(s): `shipgate-hud/hooks/journal.ts` — done when: T004 passes and the rest of the suite still passes. Verify: `claude plugin test shipgate-hud`

## The verdict and the texts

- [x] T006 — Test first: the `gateVerdict` table at `publish.test.ts:571-650` gains the target case `target is a lead stream` and the bound case `bound lead stream`; the 60 rows of today stay as they are; each new row's verdict is written out (a lead target holds `LeadStream` with `via: 'Target'` whatever the bound; `NoStream` or `Unresolved` over a bound lead stream holds `LeadStream` with `via: 'Bound'`; a work target decides over a bound lead stream as today); the flip law (SC-006): for every row and every line of the several-publish table, marking a work stream as lead never turns a hold into a pass and never adds "Approve publishing" to `holdOptions`; the dialog (FR-004): `holdOptions` is `[Refuse, Let it through once]` and `approvalsOf` is empty for a lead line and for a lead plus `Unreadable` line; a lead plus `Unreviewed` line offers "Approve publishing" and `approvalsOf` names the work stream only; the texts (SC-004, FR-006, FR-007): every lead hold's `holdQuestion` and `denyReason` hold the stream's name, "lead stream" and `!`, and neither holds `review-verdict` nor `go-requested`; `via: 'Target'` names shipgate's command gate; no lead text holds the stream's name inside a `!` command line; every non-lead text test stays as it is — file(s): `shipgate-hud/tests/publish.test.ts` — done when: it fails on T003's stubs, then passes after T007. Verify: `claude plugin test shipgate-hud`
- [x] T007 — `targetVerdict` and `boundVerdict` lead arms; `subjectOf`, `stepOf`, `lineSteps`, `heldText` and `denyReason` for lead holds, byte-identical for lines with no lead hold — file(s): `shipgate-hud/hooks/publish.ts` — done when: T006 passes and every other test passes unchanged. Verify: `claude plugin test shipgate-hud`

## The gate's inputs

- [x] T008 — Test first, with a lead world built from `EXAMPLE_FEATURE` and `EXAMPLE_POSITION` with `kind: 'lead'` and the checkout on `main`: (SC-001) with a user publish go on the lead stream, each of `git push`, `git push origin v1`, `git push --tags`, `git push origin --delete feature/x` and `gh pr create --fill` asks one dialog with exactly `Refuse` and `Let it through once`, and `Refuse` denies; (SC-002) `git push origin <lead stream>` holds with and without a go; (SC-003, FR-005) no answer (`Refuse`, `Let it through once`, a typed `Approve publishing`, a dismissed dialog) runs an `append`, and `Let it through once` passes; a line with a lead hold and an `Unreviewed` work stream, answered "Approve publishing", runs one `append`, on the work stream; (FR-008) a `kind` of `"Lead"` in the bound position fails the refresh, the pane names `$.kind`, and a push holds `Unreadable` with no approval; the same in the target's status entry names `$.features[0].kind`; a session bound to a work stream behaves as in 0.14.1 — file(s): `shipgate-hud/tests/register.test.ts` — done when: it fails on T003's stubs and T005's decoder, then passes after T009. Verify: `claude plugin test shipgate-hud`
- [x] T009 — `branchTarget` builds `TargetBinding.LeadStream`; `boundRefresh` sets `streamKind`; `boundOf` builds `BoundStream.LeadStream`; no `unimplemented` stub is left — file(s): `shipgate-hud/hooks/register.tsx` — done when: T008 passes, the suite passes, and `grep -n unimplemented shipgate-hud/hooks/*.ts shipgate-hud/hooks/*.tsx` prints nothing. Verify: `claude plugin test shipgate-hud`

## Docs, version and the checks

- [x] T010 — Type check against the engine 2.1.346 declarations, by the rule the lead gives for reading them; record the first line of `claude-code/index.d.ts` — file(s): none — done when: `tsc` exits 0. Verify: `tsc -p shipgate-hud`
- [x] T011 [P] — README: the publish gate section names the lead hold (where it applies, its two answers, what its text says), the difference from shipgate's command gate on a branch with no stream, the close-out window and the hook order as known limits; the link to the changelog stays the only release text — file(s): `shipgate-hud/README.md` — done when: the section describes 0.14.2's gate and copies no changelog entry. Verify: `claude plugin validate shipgate-hud`
- [x] T012 [P] — The release: the CHANGELOG entry `v0.14.2` (its only home), the version 0.14.2 in the manifest and in the marketplace entry; the range stays `shipgate >=0.32.0` — file(s): `shipgate-hud/CHANGELOG.md`, `shipgate-hud/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` — done when: both files say 0.14.2 and the entry names the defect, the lead hold, the dialog and the known limits. Verify: `python3 -m unittest discover -s shipgate/tests -p 'test_release.py'`, `claude plugin validate shipgate-hud`
- [x] T013 — The final runs, after `git fetch origin` and taking in `main` if it moved (it moved to a docs change after 250260a): `claude plugin validate shipgate-hud`; `claude plugin test shipgate-hud`; `tsc -p shipgate-hud`; `python3 -m unittest discover -s shipgate/tests -p 'test_release.py'`; `python3 -m unittest discover -s shipgate/tests -p 'test_hud_contract.py'`; `python3 -m unittest discover -s shipgate/tests -p 'test_journal_shapes.py'`; `python3 -m unittest discover -s astrolabe/tests`; the T002 diff check; a grep of the diff for private names, tracker ids, paths and session ids — file(s): none — done when: every command exits 0, the T002 check prints nothing and the grep finds no hit. Verify: the commands above, each in its own run

## Publish (no build tasks; the lead asks the user for each go)

- The full built-in `/security-review` on the commit, with the security notes above as its
  brief.
- The commit, the push and the PR, which says "Closes #158".
- The merge, on its own question from the lead.
- The tag `shipgate-hud--v0.14.2` on the merged commit (`claude plugin tag --push` in
  `shipgate-hud/`).

## Traceability

- FR-001 → T006, T007, T008, T009
- FR-002 → T006, T007, T008, T009
- FR-003 → T006, T007
- FR-004 → T006, T007, T008
- FR-005 → T008
- FR-006 → T006, T007
- FR-007 → T006, T007
- FR-008 → T004, T005, T008, T009
- FR-009 → T002, T006, T007, T013
- FR-010 → T001, T013
- FR-011 → T006
- FR-012 → T011, T012, T013
- SC-001 → T008
- SC-002 → T008
- SC-003 → T006, T008
- SC-004 → T006
- SC-005 → T004
- SC-006 → T006
- SC-007 → T001, T002, T013
- SC-008 → T010, T012, T013

Uncovered ids: 0 listed, 0 new task, 0 linked to a planned task, 0 with a reason.

## Follow-ups (none built, none filed)

- **The journal takes a user publish go on a lead stream** (from the user's own `!` command).
  Bar: not passed. After this change neither gate reads a lead stream's publish, so the row
  opens nothing; the fold only prints it as `authorized`. Home: shipgate.
- **The HUD draws a bound lead stream as a work stream with no phase** (every phase `todo`,
  no plan). Bar: not passed (display only). Home: shipgate-hud, beside shipgate ADR 0055.
- **The HUD's test fixture types carry no `kind`** (`tests/fixtures.ts` `FeatureJson`,
  `PositionJson`): a golden file that dropped `kind` would still compile. Bar: not passed (test
  coverage, no wrong result). Home: shipgate-hud, in a change that may edit existing test lines.
- **The order of shipgate's PreToolUse hook and the HUD's `tool.check`** is documented in
  neither plugin. Bar: not passed (both hold). Home: the shipgate-hud README, once proven live.

## Deviations & notes (filled during implementation)

- **D1 (design-change, the lead's ruling (a), stream seq 7727 and 7728).** Fork 9 assumed that
  the generated contract fixture holds no lead stream. It holds one since shipgate 0.58.0:
  `STATUS_GOLDEN.lead` lists `chore/golden-lead` with `"kind": "lead"`, and
  `POSITION_GOLDEN.lead` prints `"kind": "lead"` at its top level
  (`shipgate/tests/test_hud_contract.py`, `LEAD`). SC-005 and T004 now check that every golden
  entry decodes to the kind it prints: the two lead entries as lead, every other entry as work.
  The register tests still build their lead world by hand from `EXAMPLE_FEATURE` and
  `EXAMPLE_POSITION`, because they need the example artifacts. HUD ADR 0005 amendment A
  (Consequences) and the PRD's constraint line are corrected. The follow-up "a lead scenario in
  `test_hud_contract.py`" is dropped: it exists. Nothing under `shipgate/` changes.
- **D2 (design-change, the lead's ruling (b), stream seq 7738 and 7739).** `StatusFeature.kind`
  breaks two existing test lines that pin the decoded entry exactly:
  `shipgate-hud/tests/journal.test.ts:76-82` (a `toEqual`) and `:89` (the key list). The lead
  kept the kind on the entry and made those two lines the only exception to T002's rule: they
  change additively (`kind: 'work'` in the `toEqual`, `'kind'` in the key list). The kind is a
  plain field: a lead variant of `StatusFeature` with no `publish` would make
  `byStream.get('epic-golden')?.publish` (`:87`) a `tsc` error. The no-publish rule holds where
  the gate reads: `TargetBinding.LeadStream` and `BoundStream.LeadStream` carry no `publish`.
- **T003 review.** The lead read the declarations alone and let them stand. Notes for later
  tasks: no `unimplemented` throw and no placeholder kind survive T009 (T013 greps for both);
  every reader of a `Hold` or a `TargetBinding` with no exhaustive switch (`unreviewedStreams`,
  `canApprove`, `lineSteps`, the `MISSING` clause) gets its lead case from a test; no task id,
  issue number or session label in a product code comment.
- **The type check (T010's rule).** `tsc` reads the engine 2.1.346 declarations in place, from
  the main checkout, through a scratch tsconfig outside the repo that extends
  `shipgate-hud/tsconfig.json` with `typeRoots` set to that directory. It lists 3 engine
  declaration files and 22 HUD files.
- **T004 red, then green.** On the placeholder, 7 of the 8 new tests failed (1254 pass, 7 fail);
  the "work and absent" test passed, as a placeholder of `work` must. The golden test's red run
  also carried a test bug: it named the raw entry by its `feature` slug, not by `stream`. After
  T005 that test failed on the bug alone (1260 pass, 1 fail); with `stream` the suite passes
  (1261 pass, 0 fail). The golden test's lead part was not seen red alone; "lead decodes as
  lead" was.
- **T006 placement.** The new rows, the law, the dialog and the text tests live in a new
  block at the end of `tests/publish.test.ts` with their own fixtures, so the 60 rows of today
  stay as they are and no existing line changes. The law runs over 224 lines (every line of one
  or two commands over the work cases, under every work bound) and 7 markings each, with one
  `expect` per test. Red on T003's stubs: 1270 pass, 35 fail.
- **T007 texts.** A line with a lead hold names `MISSING` only when it also holds an
  `Unreviewed` work stream; a lead hold beside an unread journal names no `review-verdict`
  (SC-004). A line with no lead hold takes the 0.14.1 code path for every text. The first green
  run had one wrong test expectation (the step list starts with a capital); fixed in the test:
  1305 pass, 0 fail.
- **T008 red, then green.** 15 register tests in a new block inside `publish gate`. Red on the
  untouched `register.tsx`: 1311 pass, 9 fail. The 9 are the 0.14.1 defect itself: each of the
  five fallback publishes passed on the lead stream's user go with no dialog, the lead branch
  passed or offered an approval, a typed "Approve publishing" wrote a row on the lead stream, and
  the mixed line offered an approval on the lead stream. The FR-008 target test passed already on
  T005's decoder. One test bug was fixed before the red run (the bound FR-008 world also set
  `"Lead"` on the status entry). After T009: 1320 pass, 0 fail. No `unimplemented` throw and no
  placeholder kind remain in `shipgate-hud/hooks/`.
- **T002 baseline.** The untouched suite, after the merge of `origin/main` (fd53d90, no HUD
  file): `claude plugin test shipgate-hud` → 1251 pass, 0 fail, 7 files.

## Review round 1

Agents path (deviation `workflow-fallback`): one all-lens reviewer, one shape reviewer and one
security reviewer briefed with the built-in criteria and the security notes above. Verdict:
not ready (seq 7772). Security: all six probes hold (P1 a lead mark adds holds only; P2 no
answer appends on a lead stream; P3 a hostile `kind` fails closed; P4 a hostile name plants no
command line; P5 the no-op path and the fail-closed `.catch` are unchanged; P6 no new process,
read, write or env read).

- S1 MEDIUM `hooks/register.tsx:1583` — The kind-to-binding mapping was a two-way ternary written twice, so a new kind would become a work stream with its publish; now one exhaustive `gateStreamOf`.
- A1 MEDIUM `hooks/publish.ts:1150` — The target text said shipgate's command gate holds a lead branch, which is true only from shipgate 0.60.0; the text, the README, the ADR and the CHANGELOG now name the version.
- A2 LOW `hooks/publish.ts:1233` — A target lead hold said only the user's `!` runs it yet offered "Let it through once"; it now says that answer passes this gate only.
- A3 LOW `hooks/publish.ts:1227` — The target step repeated "ask the user"; reworded to check the branch named.
- A4 LOW `hooks/publish.ts:1147` — "A publish with no stream of its own" was wrong for an `Unresolved` target; reworded.
- A6 LOW `hooks/publish.ts:1336` — Two journal reads that disagree on a stream's kind could let "Approve publishing" record on it; `unreviewedStreams` now leaves out a stream a lead hold names (also security SEC-1).
- S4 LOW `hooks/publish.ts:1204` — `canApprove` and the lead-hold test were recomputed inline; now named.
- S5 LOW `hooks/publish.ts:1153` — The lead hold type and one text were unnamed; now `LeadHold` and `LEAD_ASK`.
- A12 LOW `hooks/publish.ts:1195` — The held-commands sentence was built twice; now `heldSentence`.
- A10 LOW `tests/publish.test.ts:814` — An issue number in a test file that had none, and a task id in a comment of `tests/register.test.ts:1033`; removed (A9 on that line of `register.test.ts` is rejected below).
- A11 LOW `shipgate-hud/README.md:271` — One paragraph was not rewrapped; rewrapped.

The four tests added in the fix round were written with their fixes, not red first.

### Rejected findings

- `hooks/register.tsx:544` (MEDIUM 85): `Refreshed.Bound` pairs `streamKind` with `position.publish`; deferred, because the lead accepted that declaration, `Position` keeps `publish` by ruling, and `gateStreamOf` is the gate's one reader.
- `tests/fixtures.ts:26` (MEDIUM 85): The fixture types have no `kind`; deferred, because declaring it changes the existing line `OlderFeatureJson`, which T002 forbids; a follow-up.
- `hooks/journal.ts:221` (LOW 50): `PositionDoc.kind` beside `publish`; rejected, settled by the lead's rulings on the plain kind field and on `Position`.
- `hooks/publish.ts:1168` (LOW 20): Markdown in a hostile stream name; rejected, the class is pre-existing in 0.14.1 and the criteria exclude it.
- `hooks/publish.ts:1281` (LOW 55): The mixed-line refusal says "run the command again"; rejected, a rerun holds again with the lead-only text, which sends the model to the user.
- `tests/register.test.ts:1177` (LOW 60): Only `"Lead"` reaches the register tests; rejected, the other values take the same decode path, pinned by the decoder tests, and both read sites are pinned.
- `prd/hud-publish-fallback.worklog.md:284` (LOW 90): SC-008 has no final runs yet; rejected, T013 runs after the review.
- `tests/register.test.ts:1033` (LOW 40): SC-007 "written before the change" cannot be seen in the tree; rejected, verify-run seq 7734 records the pins green before any hook edit.
- `hooks/journal.ts:397` (LOW 85): An unknown third kind fails the whole status read; rejected, FR-008 asks for it.

## Review round 2

One re-reviewer with all lenses, on the fix diff. Every round-1 fix was confirmed, and each of
the four new tests fails on the round-1 code. Verdict: not ready (seq 7780), at the two-round
cap. The user chose to drop the claim (lead stream seq 7788; this stream seq 7789) and allowed a
third look.

- N1 MEDIUM `hooks/publish.ts:1159` — The target text said shipgate's command gate holds a lead branch's publish, but shipgate checks the branch of the command's directory (`shipgate/hooks/pre_tool_use.py:1765`), so from a work checkout "Let it through once" pushed the lead branch; the text now says only that "Let it through once" passes this gate only, that another gate may still hold the command, and that the user's own `!` runs it.
- L1 LOW `prd/hud-publish-fallback.md:104` — FR-006, FR-007 and the worklog drafts still described the round-1 texts; amended, and the drafts marked superseded.
- L2 LOW `hooks/publish.ts:1223` — On a line where two reads disagree, the unreviewed hold on the lead stream had no reason; it is now named as a lead stream.
- L3 LOW `shipgate-hud/CHANGELOG.md:34` — A paragraph was left short; rewrapped.

### Rejected findings

- `hooks/register.tsx:1587` (LOW 55): `GateStream` is spread into a `TargetBinding`; rejected, the variants match field for field today and the nit gives no wrong result.

## Review round 3

The third look, by the orchestrator alone, on the round-3 fix diff only (113 changed lines,
mostly docs; the user allowed it). FR-009 holds: with no lead hold, `heldSentence` names each
hold as before. The target text names no version, no directory and no promise about another
gate. Red check: on a scratch copy with the round-2 hooks, the 5 changed or new text tests and
the 2 SC-002 register tests fail; two other register tests fail there only because the copy
has no `shipgate/` beside it. In the worktree: 1324 pass, 0 fail. No new finding.

## Rejected findings
