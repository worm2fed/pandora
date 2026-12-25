# Changelog

What changed in the **shipgate-hud** plugin, newest first. Each entry links its issue and, for a
decision, its ADR: the story of the change is there. The long form of the entries up to 0.15.2 is in
[the changelog as of 0.15.2][old].

## 0.15.2 — 2026-12-25

The publish gate says when your approval ends. The gate holds the same commands as before. [#106],
[HUD ADR 0010], [shipgate ADR 0023]

**Changed**
- The gate's question and refusal say that your approval must still be in force. It ends at the next
  `task-done`, when the stream is suspended, finished or started again, and when you answer a later
  go question with anything but an exact go.

## 0.15.1 — 2026-12-15

The publish gate now names the right step for a false positive that the built-in `/security-review`
found. The gate holds the same commands as before. [#58]

**Fixed**
- The `NotReady` text asks for a built-in ready verdict when the built-in run found the false
  positive. Before, another kind of ready verdict led to a second hold.

## 0.15.0 — 2026-12-14

The publish gate now has its own question for a stream that owes its built-in security review.
[#58], [HUD ADR 0005], [shipgate ADR 0023]

**Upgrade**
- With shipgate 0.61.0, on a stream with a briefed security pass, three holds do not offer "Approve
  publishing": the built-in `/security-review` is owed, the built-in run left a finding, or the
  verdict is not ready. Other streams, and an older shipgate, work as in 0.14.2.
- On a line with such a finding or not-ready hold, you can only choose **Refuse** or **Let it
  through once**. No waiver applies: the finding needs a fix round first, or a false-positive
  verdict.

**Added**
- The answer **Publish without the built-in review**, when that review is all that is missing. It
  records your waiver for each held stream, a `gate-decision` with `gate: security-review` and
  `decision: waived`, and the line passes. It passes also when the record fails.

**Changed**
- On these holds, **Let it through once** passes this gate only. Another gate may still hold the
  command, and the text says so.
- The gate holds when it cannot read the `reason` of a hold.

**Fixed**
- The Veto prompt asks for a `deviation` with `kind: veto`. Since 0.54.0, shipgate refuses a
  deviation with no `kind`.

## 0.14.2 — 2026-12-13

A go on a lead stream no longer opens the publish gate. [#158], [HUD ADR 0005], [shipgate ADR 0053]

**Upgrade**
- A publish of a lead stream's own branch now holds, whatever its go. In a session bound to a lead
  stream, so does a publish whose branch has no stream, for example `git push` from `main`, a tag
  push or `gh pr create --fill`.
- To publish, use the checkout of the work stream, answer **Let it through once**, or run your own
  `!` command. For a lead stream's own branch, another gate may still hold the command.

**Changed**
- On a lead stream the dialog offers only **Refuse** and **Let it through once**, and records
  nothing. When the line also holds a work stream without review, "Approve publishing" records on
  that work stream only.
- The gate holds when a stream's `kind` has an unknown value.
- A known limit: after a lead session records your close-out answer on a finished child, a publish
  with no stream passes until the session's next row on its own stream.

## 0.14.1 — 2026-12-13

The context line is shorter, so the pane header no longer wraps for it. [HUD ADR 0012]

**Removed**
- The model's context window (`window 1M`) from the pane header and from the line under the prompt.

## 0.14.0 — 2026-12-11

The pane header shows how full your usage limits are. The line under the prompt shows only when the
context is past the cap. [#141], [HUD ADR 0012], [HUD ADR 0013]

**Added**
- The pane header shows each usage window that Claude Code reports: `5h`, `7d` and `spend`, for
  example `5h 62% (resets 01:10)`. `5h` and `spend` show the reset time. Off a subscription there is
  no usage part.
- A window whose reset has passed reads `5h -` until a new reading comes. The share is from this
  session's own last response, so an idle session can show an old one.

**Changed**
- The header takes the warning colour also when a window is at 100% or more.
- The line under the prompt shows only at or past the cap. It never shows with `handoff` set to
  `off`, or with a shipgate older than 0.56.0. The pane header holds the figures.

**Removed**
- The count `N to veto` on the band. The Flow tab keeps the count and the Veto buttons.

## 0.13.0 — 2026-12-11

A line under the prompt shows the context of the session and the handoff cap. [#85], [HUD ADR 0012]

**Added**
- In a journaled project, each session shows a line such as `context 312k · cap 500k · window 1M`.
  The pane header repeats it, in the warning colour past the cap.
- The cap comes from shipgate 0.56.0. With an older shipgate, or `handoff` set to `off`, the line
  has no cap.
- The number is at most one response old. After a compaction, the line shows `context -` within 60
  s. When Claude Code cannot report the numbers, there is no line.

## 0.12.1 — 2026-12-07

The Review tab shows the same round number as shipgate's `digest`. [#129]

**Fixed**
- A round without a board prints the verdict's own round, not the count of verdicts. A verdict that
  recorded no round shows no number. With a shipgate older than 0.52.0, you still see the count.

## 0.12.0 — 2026-11-23

A project whose sidecar says `"db": null` has no journal, and the HUD shows nothing there. [#60],
[shipgate ADR 0028]

**Upgrade**
- Needs shipgate `>=0.32.0`. Update both together: with shipgate 0.32.0 and `"db": null`, an older
  HUD shows a failure and holds publish commands.

**Changed**
- With `"db": null` in the nearest `.claude/shipgate.json`, the band and the pane draw nothing, no
  `journal.py` process runs, and publish commands pass. `/hud` says why.
- Only `null` counts. With no `db`, a `db` of another type or a broken sidecar, `journal.py` still
  runs. Its failure shows in the pane, and the publish gate holds.
- A sidecar with version 2 no longer shows a warning. A version above 2 still does.

*The versions below have no tag.*

## 0.11.1 — 2026-11-21

"Approve publishing" now records the session that approved. [#46], [HUD ADR 0010]

**Fixed**
- The approval could name the session that started last, or the parent session. That session was
  then bound to the approved stream. When Claude Code gives no id, the approval names no session
  from shipgate 0.27.1 on. An older shipgate then names the session that started last.

## 0.11.0 — 2026-11-08

The review board comes back after `/clear`, `/resume` and `/branch`, and in a new process.
[HUD ADR 0009], [HUD ADR 0011]

**Added**
- The HUD now saves each stream's review rounds, with your Accept and Kill marks. It loads them
  again for the same stream. Your ticks on the success criteria are not saved.
- The rounds are in a JSON file of the HUD's own under your Claude Code configuration directory. It
  keeps the newest 20 streams, near 1 MiB, and deletes the rest.
- The HUD deletes the saved board of a completed stream. It does not save a board that was captured
  under no stream.

## 0.10.0 — 2026-11-07

You can approve a publish in the dialog, and shipgate accepts it. [#1], [#14], [HUD ADR 0008],
[HUD ADR 0010], [shipgate ADR 0015]

**Upgrade**
- Needs shipgate `>=0.23.0`. After a shipgate release, the first `/reload-plugins` can fail the
  dependency check. Run it a second time.
- A publish decision of yours from before shipgate 0.23.0 has no `source` marker and no longer
  counts. The gate holds that stream and asks again.

**Added**
- The answer **Approve publishing**, when a held stream lacks review. It records your approval on
  each such stream until its next `task-done`, so later pushes pass and `mr-opened` is accepted. The
  command passes also when the record fails.
- This approval is the only event that the HUD writes. To approve from the prompt, run your own `!`
  command with `source: shell`; the README shows it.

**Changed**
- The question says what each answer records. **Let it through once** still records nothing. A
  dismissed dialog or free text refuses. When the journal cannot be read, the dialog has only
  **Refuse** and **Let it through once**.
- A `fixing` from before a `not-ready` verdict now counts as open.

**Fixed**
- A `fixing` from before a `ready` verdict shows dim as `fixing?`, and no count includes it.

## 0.9.0 — 2026-11-04

A review round without a board now says what each finding was. [#12], [#13], [HUD ADR 0008],
[HUD ADR 0009]

**Upgrade**
- Needs shipgate `>=0.22.0`. A session that you opened before a shipgate release keeps the old
  shipgate in memory and refuses to load the HUD. An organization-managed check can also block
  `/model` until you run `/reload-plugins`.

**Added**
- Under each finding key, the round shows the first sentence of the matching list item in the
  worklog. The HUD looks under headings that start with `Review round` and under `Rejected
  findings`.
- The round shows a finding's short label after its key.
- The pane shows one warning line when `.claude/shipgate.json` has a newer version than the HUD
  knows. The HUD still works with the keys it knows.

**Fixed**
- A finding that two lenses report under one path, in upper and lower case, now shows its state on
  both cards. Before, only one card got it.
- A review that starts from a `review-workflow.js` path alone shows its run id. Before, its header
  read `run ?`.

## 0.8.0 — 2026-11-02

The Review tab works without a board and shows the live state of each finding. The HUD also recovers
after `/clear` in a managed session. [#5], [#8], [HUD ADR 0007], [HUD ADR 0008]

**Upgrade**
- Needs shipgate `>=0.21.0`. With an older `journal.py`, the pane names the minimum version and the
  publish gate is off until you update shipgate.

**Added**
- With `review: agents`, the Review tab draws the round from the journal: the verdict, its note,
  each finding with its state, and the success criteria. Before, it said "No review captured".
- A card shows `fixing`, `fixed`, `rejected` or `deferred` in place of Accept and Kill, as soon as
  the review decides it. Your own mark comes first.

**Changed**
- The band counts a `fixing` finding as open. With no board, it counts only those recorded after the
  last verdict.
- A **READ FIRST** line never loses its three labels: the head line now names them once (`fix ·
  churn · fan-in`). A line that is too wide loses the head of its path first.

**Fixed**
- After `/clear`, `/resume` or `/branch`, the band and the pane no longer stay stale when your
  organization skips `classic.*` hooks. The HUD now compares the session id on each clock tick, tool
  call and prompt, and never delays them.
- A finding keeps its state on the card when the fix moved its line.

## 0.7.0 — 2026-11-02

The HUD draws what shipgate 0.20.0 records: the risk ranking, the canon findings and missing risk
signals. [HUD ADR 0007], [shipgate ADR 0012]

**Upgrade**
- Needs shipgate `>=0.20.0`. A 0.18.0 or 0.19.0 `journal.py` is still read, but the new blocks stay
  empty.

**Added**
- The Review tab starts with **READ FIRST**: the files of the verdict's ranking in risk order. The
  Design tab shows the design's ranking as `RISK RANKING`.
- A finding of the canon lens carries a `canon` tag.
- The Flow tab warns when a route-and-map entry recorded no risk signals.

**Changed**
- A refresh runs one more command, `log --stream <s> --json`. When it fails, the refresh fails. When
  only its output is cut, on a long stream, the position still shows, and the Flow and Review tabs
  say that the trace was not read.

## 0.6.2 — 2026-10-31

A session that recorded only your own decisions now binds to its stream. shipgate 0.19.0 does this.
[#4], [shipgate ADR 0010]

**Upgrade**
- Needs shipgate `>=0.19.0`. When you install or update the HUD, that shipgate comes with it. A
  0.18.0 `journal.py` is still read in full, without the new binding.

**Fixed**
- The pane no longer says "This session drives no stream" for such a session.

## 0.6.1 — 2026-10-20

An older shipgate no longer makes the publish gate hold every push. [commit 4104462]

**Upgrade**
- Needs shipgate `>=0.18.0`. When you install or update the HUD, a matching shipgate comes with it.
  With a shipgate outside the range, the HUD stays disabled.
- With a `journal.py` older than 0.18.0, the publish gate is off and publishes pass. The band shows
  a notice, and the pane names the minimum version. Update shipgate: the next refresh finds it, with
  no reload.

**Changed**
- Any other failed read, such as a locked database or a crash, still holds the gate.

## 0.6.0 — 2026-10-20

The HUD shows the right stream for each session, and the publish gate checks the branch that you
publish. [HUD ADR 0004], [HUD ADR 0005], [HUD ADR 0006], [shipgate ADR 0009]

**Upgrade**
- Needs shipgate 0.18.0 or newer.
- In an umbrella, a session that wrote to no stream binds only when the nested branches name exactly
  one live stream. Else it shows no band, and its pane names the nearby live streams. A session
  opened inside an issue worktree still binds its one stream before its first write.
- The gate checks the stream of the branch that the command publishes, for example from `git -C`, a
  `cd`, a refspec or `--head`. When that branch has no stream, or the command names no single
  branch, it checks the session's own stream.
- The gate checks every publish command in a line, and holds the line when one of them holds. One
  **Let it through once** covers the whole line. It also reads a literal `sh -c`, `bash -c` or
  `eval` string.
- The gate now holds in five cases where a publish passed: a failed nested probe, a cut search for
  `journal.py`, a missing script file, a refresh between two reads, and a plugin reload.

**Changed**
- The timeline shows a skipped phase as `↷`, a phase entered again as `↺`, and "no phase entered"
  when there was none. A dormant or finished stream is marked as such.
- The Plan tab shows the plan as the Stop gate reads it, with `* [x]` tasks. ADRs in a custom home
  show too.

**Fixed**
- A failed probe shows as a failure in the pane, and no longer as "no stream".
- A broken entry in a review return no longer becomes a card, and a broken stored board no longer
  breaks the band. The band also fits below 10 columns.

## 0.5.1 — 2026-10-16

The Plan tab no longer shows the plan of another stream with the same slug. [commit 9d49d8d]

**Fixed**
- When a stream names no worklog, the HUD skips a worklog that another live stream names. Before, an
  epic could show its child's plan with no task done. The worklog of a completed stream is not
  protected.

## 0.5.0 — 2026-10-15

The Design tab draws a flowchart as a picture in the terminal. [HUD ADR 0003]

**Changed**
- Nodes are boxes and edges are lines with arrowheads and labels. Before, the terminal showed a
  list.
- A picture wider than the pane is drawn top to bottom. The old text form stays, with a note, when
  that is still too wide or the chart is too large, for example over 60 nodes.

## 0.4.1 — 2026-10-15

The Review tab keeps several rounds and shows what the last verdict recorded. [commit 3b2f754]

**Upgrade**
- The ticks that you set in 0.4.0 are not kept. Your Accept and Kill marks are.

**Added**
- Each review run is a new round. A stream keeps its five newest rounds, and a press on a header
  folds or opens a round. A dropped round takes its marks with it.
- A `review-verdict` can record `criteria` and `dispositions`. A `met` criterion shows `☑`, an
  `unmet` one `☒`. A card shows `fixed` or `rejected` in place of the buttons, and is no longer
  open.

**Changed**
- Your press on a criterion overrides the journal's status until a newer verdict.

**Fixed**
- When you deny or interrupt a Bash call, the pane no longer shows an `aborted` error. The publish
  gate then asks, and says that the refresh was cut.

## 0.4.0 — 2026-10-15

The pane shows the findings of the review workflow, and draws the diagrams of the design.
[HUD ADR 0002]

**Added**
- The **Review** tab, with hotkey `4`. It is the default tab in the `review` phase. It shows each
  finding of the shipgate review workflow as a card, then the PRD's success criteria as a checklist.
- **Accept** and **Kill** on each card submit a prompt. Accept asks the orchestrator to fix the
  finding, and Kill to record it as rejected with your reason.
- The board, marks and ticks last for the session only, and `/clear` resets them. The band shows
  `review N open`, or `review aborted`.
- New hooks on `Workflow` calls and on submitted prompts collect the review. They never change a
  prompt. When a return is cut, the HUD reads the task's output file, at most 4 MiB.
- The Design tab draws a `mermaid` flowchart, as text in the terminal and as SVG on desktop, mobile
  and vscode. Those three also draw an `svg` block. Any other diagram shows as code. The HUD makes
  no network call.

## 0.3.0 — 2026-10-15

The HUD now holds a publish command until the stream is reviewed. [commit 3226b5e]

**Upgrade**
- A new hook holds `git push`, `git subtree push`, `gh pr create`, `gh pr new`, `glab mr create` and
  `glab mr new`, also from a worker subagent. A command passes after a `ready` verdict, or your own
  publish decision, that is newer than the last `task-done`.
- Else a dialog asks you: **Refuse**, or **Let it through once** for that one call. Any other answer
  refuses, and so does a dismissed dialog.
- The dialog also opens when the journal cannot be read. When the hook itself fails, it refuses a
  publish command and passes any other command.

**Added**
- The gate does nothing in a project without the sidecar, with no `journal.py` found, or in a
  session with no stream or no surface. It writes nothing to the journal.
- Known limits: it does not hold `"$(…)"` inside double quotes, `sh -c '…'`, `eval "…"`, `… | bash`,
  `ssh host git push` or `find -exec`. A verdict that the model records itself still authorizes a
  publish.

## 0.2.5 — 2026-10-14

A new stream no longer shows the Build Plan of an older one. [commit 5673bfa]

**Fixed**
- The HUD takes a worklog only from the events that commit or work it, such as `design-committed`
  and `task-done`. A stream with no committed worklog shows no plan until its design lands.

## 0.2.4 — 2026-10-08

The HUD shows the stream that this session drives, not only the stream of the checked-out branch.
[commit 36dcec1]

**Changed**
- The HUD first takes the live stream that this session last wrote to, then the branch's. So
  parallel sessions each see their own. This needs shipgate 0.14.5; with an older one, the HUD goes
  by the branch alone.

## 0.2.3 — 2026-10-07

The HUD stays on the directory where the session started. [commit dbc62b3]

**Fixed**
- A `cd` into a nested repo no longer makes the pane report "journal database not found".
- After a plugin reload, a refresh finds the project again and clears an old error.

## 0.2.2 — 2026-10-07

The HUD finds a stream that is checked out in a git worktree. [commit 4789dd6]

**Fixed**
- In an umbrella, the HUD also looks into `.worktrees/`, beside the repos and inside each one.
  Before, the pane said that there was no stream.

## 0.2.1 — 2026-10-07

The HUD works in a session that you open inside a nested repo of an umbrella. [commit 6ef6797]

**Fixed**
- The HUD looks for `.claude/shipgate.json` in the session directory and in each directory above it.
  Before, it said that there was no journal.

## 0.2.0 — 2026-10-07

The HUD works in an umbrella checkout. [commit 643e7f5]

**Changed**
- When the session directory's branch has no stream, the HUD asks the nested repos (`*/`, `source/*`
  and `packages/*`). It shows the most recently active stream among their branches.

**Fixed**
- The band wraps onto more rows. Before, a long band lost the verify time and the veto count.

## 0.1.0 — 2026-10-07

The first version: a Claude Code mod that shows where a shipgate flow stands. It reads the journal
and writes nothing. [commit 5c209c5]

**Added**
- A band above the prompt with the stream, the phase, the tasks done, the last verify and the count
  of decisions that you can veto.
- A pane, opened with `/hud` or at session start, with the phase timeline and three tabs: Flow with
  a one-press Veto, Plan with unrecorded ticks flagged, and Design.
- It refreshes on journal appends, artifact writes, `/clear` and `/resume`, and once a minute.
- It shows only the checked-out branch's stream. It does nothing in a project without
  `.claude/shipgate.json`, or in a session with no surface.

[old]: https://github.com/worm2fed/pandora/blob/shipgate-hud--v0.15.2/shipgate-hud/CHANGELOG.md
[#1]: https://github.com/worm2fed/pandora/issues/1
[#4]: https://github.com/worm2fed/pandora/issues/4
[#5]: https://github.com/worm2fed/pandora/issues/5
[#8]: https://github.com/worm2fed/pandora/issues/8
[#12]: https://github.com/worm2fed/pandora/issues/12
[#13]: https://github.com/worm2fed/pandora/issues/13
[#14]: https://github.com/worm2fed/pandora/issues/14
[#46]: https://github.com/worm2fed/pandora/issues/46
[#58]: https://github.com/worm2fed/pandora/issues/58
[#60]: https://github.com/worm2fed/pandora/issues/60
[#85]: https://github.com/worm2fed/pandora/issues/85
[#106]: https://github.com/worm2fed/pandora/issues/106
[#129]: https://github.com/worm2fed/pandora/issues/129
[#141]: https://github.com/worm2fed/pandora/issues/141
[#158]: https://github.com/worm2fed/pandora/issues/158
[commit 3226b5e]: https://github.com/worm2fed/pandora/commit/3226b5e1d0272b074900b76c29e6c396addfa612
[commit 36dcec1]: https://github.com/worm2fed/pandora/commit/36dcec1cddfe774cd96c47c253fb427ca3f00028
[commit 3b2f754]: https://github.com/worm2fed/pandora/commit/3b2f75491be3fc55baea44d536053e4697d0c15b
[commit 4104462]: https://github.com/worm2fed/pandora/commit/41044623f5e38bd8aad8f8917002f2ee1c50d846
[commit 4789dd6]: https://github.com/worm2fed/pandora/commit/4789dd6eb25b4ad3534736345594770df373abe4
[commit 5673bfa]: https://github.com/worm2fed/pandora/commit/5673bfa3d9be690ae6a11c3176b46e4708e2fe1e
[commit 5c209c5]: https://github.com/worm2fed/pandora/commit/5c209c524690e63c9dcef75b8792997723182045
[commit 643e7f5]: https://github.com/worm2fed/pandora/commit/643e7f58be69eb716e9066f1940af863d5bc2d34
[commit 6ef6797]: https://github.com/worm2fed/pandora/commit/6ef6797287a5c2f63df1c3c84b1bb040d21a1380
[commit 9d49d8d]: https://github.com/worm2fed/pandora/commit/9d49d8d30bb139d99eb5e40730c3503e44a99514
[commit dbc62b3]: https://github.com/worm2fed/pandora/commit/dbc62b30cac65f2176bdb1a7ffc4d70d0e876733
[HUD ADR 0002]: docs/adr/0002-diagrams-drawn-by-the-hud.md
[HUD ADR 0003]: docs/adr/0003-terminal-diagrams-as-a-box-drawing-grid.md
[HUD ADR 0004]: docs/adr/0004-a-session-binds-to-a-stream-only-on-evidence.md
[HUD ADR 0005]: docs/adr/0005-the-publish-gate-checks-the-published-branch.md
[HUD ADR 0006]: docs/adr/0006-type-model-follows-astrolabe-adapted-to-a-mod.md
[HUD ADR 0007]: docs/adr/0007-the-trace-is-read-from-the-event-log.md
[HUD ADR 0008]: docs/adr/0008-the-review-tab-reads-folded-dispositions.md
[HUD ADR 0009]: docs/adr/0009-the-verdict-only-round-reads-the-worklog.md
[HUD ADR 0010]: docs/adr/0010-the-publish-dialog-records-the-approval.md
[HUD ADR 0011]: docs/adr/0011-the-review-board-is-kept-in-the-store.md
[HUD ADR 0012]: docs/adr/0012-the-context-line-reads-the-mod-runtime.md
[HUD ADR 0013]: docs/adr/0013-the-usage-windows-join-the-pane-header.md
[shipgate ADR 0009]: https://github.com/worm2fed/pandora/blob/main/shipgate/docs/adr/0009-the-journal-computes-the-hud-position.md
[shipgate ADR 0010]: https://github.com/worm2fed/pandora/blob/main/shipgate/docs/adr/0010-a-user-row-records-its-writing-session.md
[shipgate ADR 0012]: https://github.com/worm2fed/pandora/blob/main/shipgate/docs/adr/0012-the-canon-reviewer-loads-the-style-skill-itself.md
[shipgate ADR 0015]: https://github.com/worm2fed/pandora/blob/main/shipgate/docs/adr/0015-the-user-approves-a-publish-outside-the-model-tools.md
[shipgate ADR 0023]: https://github.com/worm2fed/pandora/blob/main/shipgate/docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md
[shipgate ADR 0028]: https://github.com/worm2fed/pandora/blob/main/shipgate/docs/adr/0028-settings-live-in-shipgate-json-and-layer-per-key.md
[shipgate ADR 0053]: https://github.com/worm2fed/pandora/blob/main/shipgate/docs/adr/0053-a-lead-stream-is-marked-when-it-opens-and-lifts-no-gate.md
