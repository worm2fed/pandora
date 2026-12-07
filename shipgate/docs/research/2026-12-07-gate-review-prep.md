---
title: preparation of the December gate review of the harness epic — close, build or wait, with the data
date: 2026-12-07
status: research note — prepared the user's decision on #37 of 2026-12-07; the answers are in Decisions (2026-12-07)
sources:
  - "#37 and the items of its December gate review: #30, #33, #34, #42, #48, #54, #58, #67, #79, #106, #113, #133, with their comments"
  - "#52 and #131, for the history of the lexer exemption and the verify text of 0.52.2"
  - shipgate/docs/research/2026-12-07-batch5-triage.md
  - this repository's flow journal, read-only
  - the flow journals of three production projects, read-only, counts only
  - shipgate/docs/prd/commit-go-scope.md (#106's design) and ADR 0009, ADR 0015, ADR 0023, ADR 0033
  - shipgate/evals/README.md (the cost table)
---

# Preparation of the December gate review of #37

## Result

1. Decide now: CLOSE #67, #48 and #30; CLOSE #54 (one marker check on the day); BUILD #34.
   Kind-less deviations are 17%, 67% and 0% in production. The newest release did not change
   the habit.
2. #106: 55 of 96 production commit gos (57%) were asked while an earlier go was still in
   force. A text rule ("ask no new commit go while one is in force") removes them. It is skill
   text only and can ship now, with no hook-contract change. The build-scope go of the design
   removes at most 21 more (22%), in 6 streams that would still ask 3 or more times. Build it on
   the day if two weeks of counts confirm that.
3. #58 now passes #37's bar. In 2 of 18 production PR streams, the flow recorded a briefed
   security pass and then no builtin verdict before `mr-opened`. But 12 of 18 record no
   `security_review` key at all, so the first rule (hold every push until a builtin verdict)
   would hold 14 of 18. The revised rule: hold the push when the stream records a briefed pass
   and no ready builtin verdict newer than the last `task-done`. Replay: 2 holds in production,
   0 here (23 PR streams since 0.37.0).
4. #42: CLOSE, no change. The Stop gate works as built: 7 blocks across the four journals, each
   one cleared in its own session with no second block. The round budget would have fired 0
   times in 44 cycles since 0.45.0. One read remains: the reasons of the 6 production waivers.
5. Still waiting for the day: the observed gate, its compound-call fix and #79 (3 rows on
   0.52.2 across all journals), and the `links` rule (#133 is in design).

The user decided the settled items the same day. The answers are in Decisions (2026-12-07).

## Decisions (2026-12-07)

The user answered on 2026-12-07. The answers are in the section "The December gate review" of
#37. The comment on each issue holds the detail and the reopen conditions that this section
adds to #37's text.

**Decided and closed on 2026-12-07.**

- #54: closed. ADR 0023 keeps its accepted lexer limits, and no new exemption goes into the
  forgery net. The note recommended the close with one marker check on the day. The issue
  closed now, and its closing comment makes the marker check a reopen condition: a go with no
  request and the marker `question` or `prompt` that a hand check cannot explain.
- #67: closed: hardening below the bar (0 planted-journal signals in four journals).
- #48: closed: the hook's no-op path costs 13.9 ms over bare Python; a split would save at most
  about 7 ms.
- #30: closed unbuilt: 0 lost-work incidents since 2026-10-19.
- #42: closed with no Stop-gate change: 7 blocks since 2026-11-22, each cleared in its own
  session. Rule C stays, and the session keeps the right to write its own waiver. The note left
  one read open, the reasons of the 6 production waivers. The issue closed without that read.
  Its closing comment names three reopen conditions: 2 or more waivers with a reason that does
  not hold, 2 or more finished streams in a month that leave a `fixing` key open, or a session
  that cannot clear a block.
- #33: closed with #42. Its round budget is not built (0 of 44 review cycles since 0.45.0
  reached a third not-ready verdict).

**Built now (one PR, no hook).**

- #34: `append` refuses a deviation with no `kind` and names the common kinds. The comment on
  #34 adds: it writes nothing, the kinds are `scope`, `gate-waived`, `style-missing`, a kind for
  a `report_to` row such as `report-to`, or a free word, and `kind` stays a free string. The two
  skill lines that prescribe a kind-less deviation get a kind in the same change.
- #106's text rule: ask no new commit go while one is in force (55 of 96 production commit gos
  were asked while one was).

**Built on 2026-12-22.**

- #58: the briefed-pass rule. The push is held when the stream records a briefed security pass
  and no ready builtin verdict newer than the last `task-done` (replay: 2 holds of 18 production
  PR streams since 2026-11-22, 0 of 23 here since 0.37.0). It is a hook-contract change: a full
  security review, the separate merge question and the release check. It shares one PR with #106's build-scope go if that
  passes its trigger. The same shipgate-hud release gives the veto prompt a `kind` for the
  deviation it asks for (`shipgate-hud/hooks/register.tsx`), because `append` refuses one with
  none since #34.

**Decided on 2026-12-22, each with its trigger.**

- #106's build-scope go: built when 2 or more production streams still ask 3 or more commit gos
  in the two weeks after the text rule ships. Else it closes, and the design stays on main as
  not adopted.
- The observed gate and the fix for a compound cited call: built only when, on rows from 0.52.2
  on, not-observed rows (without `commands: []` and contradicted rows) are 5% or less in every
  journal with at least 30 such rows. Else `observed` stays advisory, and the fix waits for a
  gate.
- #79: joins the observed gate if that is built; else it closes.
- The experimental `journal.py links` commands (#113, #133): `uncovered` stays when it named at
  least one real gap in a real flow that the design had missed; `export` stays when the user
  used an export. Else each is removed. #133 was in design during the review and shipped later
  the same day as 0.53.0.

## Method

- **Analysis only.** 0 USD: no eval and no paid probe. The review changed no code.
- **The day.** "The day" and "12-22" mean the gate review day, 2026-12-22.
- **The window.** Since 2026-11-22, the day the command gate shipped (15 days). "Since 0.37.0"
  means since 2026-11-26, and "since 0.45.0" since 2026-11-30, as in the batch 5 triage.
- **The journals.** This repository's journal, opened read-only (`mode=ro`). The journals of
  three production projects, read-only and counts only. "Production 1" is the largest of them.
  "Production" alone means the sum of the three. This note takes no name, path, stream name or
  row text from them.
- **The counts script.** A counts-only, read-only Python script produced every count. It is
  kept outside the repository. It takes a journal path and `--since <date>`, and it prints one
  section per item: `[#42]`, `[#42 with #33]`, `[#106 and #58]`, `[#58]`, `[#34]`,
  `[observed gate, #79]`, `[forced]`, `[#67]`, `[#30]` and `[#113, #133]`. It prints counts,
  release bands and its own labels for streams, never a stream name or the text of a row.
- **The definitions.** A go is a user's `gate-decision` at `commit` or `publish` whose decision
  is the gate word and that carries a source marker (the `is_go` definition of the earlier
  go-count script). A review cycle is the run of non-builtin `review-verdict` events up to and
  including a `ready`, as in the triage. Release bands use each release's merge time on main, so
  a band is an upper bound on the version of a production row.
- **Two versions of the script.** Version 2 adds two lines: the gate, marker and place of each
  go with no request (the marker is one of the four, else `other`), and the union of #42's two
  candidate counts. The production runs used version 1. The run on this repository used
  version 2.
- **Revision 2.** The first revision used this repository's journal only. Revision 2 added the
  production counts. They flipped #58's rule, split #106 into a text rule now and a build later,
  and settled #42.

## The decision table

| Item | Recommendation | Settled, or waits for what | Question for the user (options, recommendation first) |
| --- | --- | --- | --- |
| #42 Stop gate, with #33's round budget | CLOSE, no change | Settled; one read: the 6 production waiver reasons | Close #42 with no Stop-gate change? · Close, no change (Rec.) · Close after the 6 production waiver reasons are read · Make the waiver the user's now |
| #54 lexer gaps | CLOSE; ADR 0023 keeps the accepted limits | Settled; on the day, version 2 of the script shows the markers of the 6 production gos with no request | Close #54 and keep ADR 0023's accepted-limits list? · Close (Rec.) · Close after the marker check · Keep it open |
| #58 push hold | BUILD, shrunk to the briefed-pass rule | Settled; build on the day, with #106 or alone | Which push hold for #58? · Hold the push when the stream records a briefed pass and no ready builtin verdict newer than the last task-done (Rec.) · Hold every push until a builtin verdict or kind none · No hold · Close #58 |
| #67 planted journal | CLOSE | Settled: 0 signals in four journals | Close #67 as hardening below the bar? · Close (Rec.) · Move it to the wait list · Build the read-boundary bound |
| #79 HUD observed share | Follows the observed gate: CLOSE if no gate | Waits for the observed-gate decision | Asked with the observed gate (below) |
| #48 compile cost | CLOSE | Settled | Close #48 (13.9 ms over bare Python per Bash call)? · Close (Rec.) · Build the module split in its own PR |
| #30 git restore rule | CLOSE by the bar | Settled: 0 loss rows in four journals since 2026-10-19 | Close #30? · Close (Rec.) · Build: implement only, every caller, the four verbs on a dirty path |
| #34 deviation `kind` | BUILD (the user's decision); one form | Settled | When a deviation has no kind, what does append do? · Refuse it, write nothing, name the common kinds (Rec.) · Write it and print a warning line · Write it as kind `unspecified` |
| #106, the text rule | BUILD NOW, skill text only | Settled | Ship "ask no new commit go while one is in force" now? · Ship now, text only (Rec.) · Ship it with the #106 build · Keep asking a go per commit group |
| #106, the build-scope go | WAIT FOR THE DAY | Waits for two weeks of counts after the text rule | Build #106's build-scope go on 12-22? · Build if 2 or more production streams still ask 3 or more commit gos (Rec.) · Build it as designed in any case · Close it, keep the design as not adopted |
| Observed gate and the compound-call fix | WAIT FOR THE DAY; expect CLOSE | Waits for at least 30 rows per journal on 0.52.2 or later (today: 1 here, 2 in production 1) | Gate on `observed`? · Decide on 12-22: build only if not-observed rows are 5% or less (Rec.) · Close: advisory only · Build now |
| `links uncovered` / `links export` (#113, #133) | WAIT FOR THE DAY; the rule of #37 decides | Waits for #133's first real design phases | No question now. On the day: keep `uncovered` if it named at least one real gap that the design missed; keep `export` if the user used one |

## Production counts used (window since 2026-11-22, counts only)

| Count | This repo | Production 1 | Production 2 | Production 3 |
| --- | --- | --- | --- | --- |
| Events in the window; work streams | 4,197; 43 | 2,628; 29 | 498; 8 | 152; 5 |
| Stop-gate blocks; second blocks | 2; 0 | 4; 0 | 1; 0 | 0; 0 |
| `gate-waived` deviations (task ids) | 1 (3) | 6 (9) | 0 | 0 |
| Review cycles since 0.45.0; past two rounds; a third not-ready | 26; 0; 0 | 16; 1; 0 | 1; 0; 0 | 1; 1; 0 |
| Finished streams with review rows; a `fixing` key left | 37; 0 | 16; 1 | 4; 0 | 3; 0 |
| Commit gos; streams with one or more; streams with 3 or more | 2; 1; 0 | 69; 12; 7 | 22; 6; 3 | 5; 2; 1 |
| Consecutive commit-go pairs; with 0 `task-done` between | 1; 1 | 57; 46 | 16; 8 | 3; 1 |
| Go requests (commit + publish); witnessed replies | 57; 3 | 132; 30 | 23; 0 | 8; 3 |
| Gos with no request before them | 1 | 6 | 0 | 0 |
| PR streams; builtin verdict before `mr-opened`; briefed; both; no `security_review` key | 37; 34; 19; 19; 3 | 17; 3; 5; 3; 11 | 0 | 1; 0; 0; 0; 1 |
| Publish go before the builtin verdict | 34 of 34 | 0 of 3 | n/a | n/a |
| Deviations with no kind | 35 of 134 (26%) | 11 of 66 (17%) | 26 of 39 (67%) | 0 of 5 |
| Verify rows on 0.52.2 or later; observed | 1; 1 | 2; 2 | 0 | 0 |
| Forced events in the window | 0 | 0 | 0 | 0 |
| Planted-journal signals (all time) | 0 | 0 | 0 | 0 |
| Rows naming a git restore verb with a loss word (all time) | 1 | 0 | 0 | 0 |

## The sections

### #42: retarget the Stop gate, with #33's round budget

**1. What it proposes.** Measure one month of the Stop gate, then retarget it at what slips: a
review round with no verdict, open `fixing` keys at the end, or a round budget that refuses a
third not-ready verdict without the user's `review-cap`. A change would block a session or an
append that today passes.

**2. Evidence today** (script sections `[#42]` and `[#42 with #33]`).

- Blocks in the window: 2 here (both 2026-11-26), 5 in production (4 in production 1, 1 in
  production 2). The production blocks fall in four release bands, one of them 0.52.0 to
  0.52.1, so the gate still fires on recent releases.
- All 7 blocks ended in their own session with no second block. 6 of the 7 sessions then
  recorded `task-done` rows (production 1: 6, 12, 17 and 2; production 2: 1; here: 8). That is
  the slip the gate exists for: ticked boxes with no `task-done`.
- Waivers: 1 here, and its reason holds (the boxes belong to another stream that shares the
  worklog). Production 1 has 6, all by the orchestrator, for 9 task ids; 4 of them were written
  in a blocked session after its block. Their reasons are text, so the counts cannot judge them.
- Rule C (a forced `task-done` with no passing verify-run) has never fired: no journal holds a
  forced `task-done`, ever.
- The candidates: 1 of 60 finished streams with review rows left a `fixing` key (production 1).
  A ready verdict refuses open `fixing` keys (`gates.py:229-254`), so that key was set after the
  last verdict. Version 2 of the script prints the union of the two candidate counts. On the day it shows
  whether production 1's two counts of 1 are one stream.
- Round budget: since 0.45.0, 44 closed cycles across the four journals, 2 past two rounds
  (max 3), 0 with a third not-ready verdict. Production 2 holds 2 `review-cap` decisions in the
  window: the prose cap is in use.
- Skips by reason are not stored: the journal keeps only the last check (`check.py:24`).

**3. What could flip it.** Settled for the candidates and the round budget. One open read: if 2
or more of the 6 production waivers have a reason that does not hold, the waiver should become
the user's (#42 item 4). Reading those reasons is outside the review's counts-only scope.

**4. Recommendation: CLOSE, no change.** The gate stays as it is, rule C included: rule C costs
nothing on the no-op path and is the only check on `--force`. No-op path: unchanged.

**5. Cost of a build** (only for the waiver change). `check.py` (`_waived_task_ids`) and
`gates.py` (`_validate_waiver`, `:359`) would accept only a user's waiver. It changes what blocks
a session, so it is a hook-contract change: a full `/security-review`, the separate merge
question and the release check. No eval case reads the Stop gate; tests judge it, 0 USD.

**Decided:** closed with no change, together with #33 (see Decisions).

### #54: the forgery net's lexer gaps

**1. What it proposes.** Teach the PreToolUse lexer heredoc bodies, arithmetic, process
substitution, coprocesses, quotes inside `${…}`, a pipe that ends a line, and the runners in
the text-only table. A forged go or a recorder run hidden in those shapes would be refused
instead of passing.

**2. Evidence today.**

- ADR 0015's threat model is a flow that forges the go through its tools, not deliberate
  circumvention. Every listed shape is a deliberate circumvention; ADR 0023 lists them as
  accepted limits.
- Gos with no go request before them: 1 here and 6 in production 1 (0 in the others). The one
  here is a publish go recorded on another stream of this repository, one row before the
  matching request on the work stream: a go bound to the wrong stream, not a forgery. Three
  legitimate paths write a go with no request: the shipgate-hud "Approve publishing" dialog
  (`source: dialog`, `shipgate-hud/hooks/publish.ts:1276`), the user's own `!` append
  (`source: shell`), and a request that falls before the window. Version 2 of the script prints
  the gate, the marker and the place of each such go.
- The two false refusals have a working way out: the refusal text says to write such a file
  with the Write tool. The review hit the first one once (an edit script for the report named
  the recorder file in its text) and passed on the first retry with the Write tool.
- #52 tried an exemption for the false refusal and dropped it after four review rounds, each
  with a bypass (#54's comment of 2026-11-22).

**3. What could flip it.** Settled, unless version 2 of the script shows a production go with no
request whose marker is `question` or `prompt` and that a hand check cannot explain.

**4. Recommendation: CLOSE.** ADR 0023's accepted-limits list stays the record.

**5. Cost of a build.** A lexer rewrite in `shipgate/hooks/pre_tool_use.py` (the `_Lexer`
class at `:336-643`, `stdin_texts`, `TEXT_ONLY` at `:170`). Hook-contract change: full
security review, separate merge question, release check. #52's history predicts several review
rounds. No eval; tests pin each shape.

**Decided:** closed now. The marker check became the reopen condition (see Decisions).

### #58: hold the push until the builtin security review is on record

**1. What it proposes.** The command gate holds `git push` and PR creation until a ready
`review-verdict` with `security_review.kind: builtin` is on record for the commit. Today a flow
that skips the builtin run, or gets a finding after the publish go, can still push.

**2. Evidence today** (script section `[#58]`).

- This repo, since 0.37.0: 23 PR streams; a builtin verdict before `mr-opened` in 22 (each with
  a `ref`); the 23rd is a docs-only change with no `security_review` key. Briefed pass before
  `mr-opened`: 9 (10 at any time). 13 of 23 record no briefed pass (the triage: 9 of 19).
- Production, since 2026-11-22: 18 PR streams (17 in production 1, 1 in production 3, 0 in
  production 2). A builtin verdict before `mr-opened`: 3 (17%). A briefed pass: 5. Both: 3.
  **A briefed pass and no builtin verdict: 2.** Only `kind: none`: 1. No `security_review` key
  at all: 12 (67%).
- The 2 streams each record a briefed pass and an `mr-opened` with no builtin verdict before it:
  the skip #58 names. A builtin run that nobody recorded would give the same count; a journal
  cannot tell the two apart.
- The order differs by project. Here the publish go comes before the builtin verdict in 22 of 22
  streams since 0.37.0 (the one-dialog practice for a change with no hook). In production it
  comes after, as step 4 of `security-review.md` says, in 3 of 3.
- Builtin not-ready verdicts: 0 in every journal in the window (1 of 48 ever, here).
- Code: the push hold is answered in the journal. `pre_tool_use.py:1726-1782` (`command_gate`)
  asks `journal.py authorize --gate publish`; `authorize` reads `user_go` (`reply.py:382`), and
  `publish_authorization` (`approval.py:117`) serves the `mr-opened` check and the HUD. A new
  condition needs no change to `pre_tool_use.py`.

**3. What could flip it.** Settled. The universal rule of revision 1 is out: replayed on
production, it holds 14 of 18 PR streams (all but the 3 with a builtin verdict and the 1 with
`kind: none`). The briefed-pass rule holds the 2 streams that skipped the step, and none here.

**4. Recommendation: BUILD, shrunk to the briefed-pass rule.** The command gate holds a push or
a PR creation when the stream records a `review-verdict` with `security_review.kind: briefed`,
and no ready verdict with `security_review.kind: builtin` is newer than the last `task-done`,
or the newest verdict since then is `not-ready`. Put the condition in one new helper in
`approval.py`, read by both `authorize`'s publish branch and `publish_authorization`, so the
command gate, the `mr-opened` check and the HUD agree (ADR 0009). It reads the verdicts, not the
order of the gates, so both practices stay valid and step 4 needs only one sentence: the gate
holds the push until the builtin verdict is on record. The limit, stated plainly: a stream that
records no briefed pass is never held. The 12 production PR streams with no key show that a
flow which skips both passes escapes the rule; whether they owed one is not in a journal. The
`ref` check against the pushed commit is left out of the smallest scope: the last `task-done`
bounds the verdict, and a `ref` check would need the hook to pass the commit. No-op path:
unchanged, because the condition is reached only for a gated command in a journaled project.

**5. Cost of a build.** `scripts/_journal/approval.py` (the new helper, `publish_authorization`),
`scripts/_journal/reply.py` (`authorize`'s publish branch and its hold text), one sentence in
`skills/review/references/security-review.md`, `skills/review/references/record.md` ("The user's
go"), a new ADR 0023 amendment, tests. shipgate-hud: `hooks/publish.ts:1107` (`MISSING` says "a
`review-verdict` with `verdict: ready`", out of date since 0.29.0 and silent on the builtin
condition) and its README, with a HUD bump. It is a hook-contract change: a full security
review, the separate merge question and the release check. User decision: the rule. No kept
eval case owes a security review (the review fixtures name no auth, secret, payment or
release); tests judge it, 0 USD.

**Decided:** the briefed-pass rule, built on 2026-12-22. The same shipgate-hud release adds a
`kind` to the veto prompt's deviation (see Decisions).

### #67: a planted journal can forge brief lines

**1. What it proposes.** Bound the `version`, event type, task id and verify outcome fields at
the read boundary, so a planted journal cannot inject lines into the status brief. A user
would see one clipped line instead of injected text.

**2. Evidence today** (script section `[#67]`, all time, four journals). 0 rows with a
non-integer `version`, 0 event types that are not a plain slug, 0 task ids over 80 characters or
with a control character, 0 stream names with a control character. A planted journal needs
write access to a checkout, which can already inject text through its own `CLAUDE.md`. Two
security reviews of #39 rated it below their reporting bar.

**3. What could flip it.** Settled.

**4. Recommendation: CLOSE.**

**5. Cost of a build.** `scripts/_journal/store.py` (`read_events`), the brief's clip helpers in
`scripts/_journal/status.py`, tests with a planted journal. The SessionStart hook prints the
brief, so a security review is advised. No eval.

**Decided:** closed.

### #79: shipgate-hud shows the observed share of verify runs

**1. What it proposes.** The HUD shows the share of observed `verify-run` rows per task, per
review or per stream, and marks a contradicted row. The user would see a number that no gate
reads today.

**2. Evidence today** (script section `[observed gate, #79]`). Observed share per release band:

- This repo: 75% (0.37.0 to 0.38.0), 81% (0.38.1 to 0.44.x), 90% (0.45.0 to 0.48.1), 94%
  (0.48.2 to 0.51.x), 85% (0.52.0 to 0.52.1, 13 rows), 1 of 1 on 0.52.2.
- Production 1: 13% (5 of 39, 0.38.1 to 0.44.x), 33% (23 of 69, 0.45.0 to 0.48.1), 1 of 3
  (0.48.2 to 0.51.x), 5 of 7 (0.52.0 to 0.52.1), 2 of 2 on 0.52.2.
- Production 2: 58% (7 of 12), 67% (10 of 15, 0.48.2 to 0.51.x). Production 3: 7 of 12, 0 of 1.
  The record names no band for production 2's 7 of 12 or for production 3's two figures.

The observed-share analysis in the comments of #42 traces the low production share to how the
runs are cited, not to the plugin. Shown alone, the share would tell the user little they can
act on.

**3. What could flip it.** It follows the observed gate. If a gate reads `observed`, the user
must see the rows it reads, and #79 joins that build.

**4. Recommendation: WAIT FOR THE DAY; CLOSE if no gate reads `observed`.** By #37's bar a
display with no gate gives no wrong result.

**5. Cost of a build.** shipgate-hud's Plan or Review tab; the source is `stats --json`
(`verify_observed_share`) or the rows through `position --json`, which do not carry them (a
HUD contract change, #79). A HUD release; its hook files stay untouched if the display only
reads. No eval.

**Decided:** on 2026-12-22, with the observed gate.

### #48: the command gate compiles on every Bash call

**1. What it proposes.** Move the lexer and the command gate out of `hooks/pre_tool_use.py`
into a module that is imported only after the fast path matches. Every Bash call in every
project would start a few ms faster.

**2. Evidence today.** Measured with a timing script kept outside the repository (a temporary
`HOME` and `CLAUDE_CONFIG_DIR`, a working directory with no project, the payload `ls -la`;
Python 3.15.2, 30 runs):

    bare python -c pass: median 21.9 ms, worst 24.4 ms
    hook no-op path:     median 35.8 ms, worst 39.1 ms
    compile of the hook source in process: median 7.4 ms

The hook has 1,867 lines (1,832 at #48's comment). The no-op path costs 13.9 ms over bare
Python; the compile is 7.4 ms of that, so a split saves at most about 7 ms per Bash call.
#48's case 3 (the recorder with an open request, 195.4 ms median against 200) was not
measured again.

**3. What could flip it.** Settled. A no-op path more than 25 ms over bare Python would reopen
it.

**4. Recommendation: CLOSE.** Even if another item changes `pre_tool_use.py`, do not bundle the
split: it moves about 1,400 lines, and the security review would have to read all of them again
beside the behaviour change.

**5. Cost of a build.** `hooks/pre_tool_use.py` plus a new hook module, the T017 cases measured
again. Hook-contract change: full security review, separate merge question, release check. No
eval.

**Decided:** closed.

### #30, shrunk: one rule for git restores during implement

**1. What it proposes.** During implement, the PreToolUse hook denies `git checkout`,
`git restore`, `git stash` and `git reset` on a path with uncommitted changes, for every caller,
and the denial says to stop and report. It would block a model's restore that would lose
uncommitted work.

**2. Evidence today** (script section `[#30]`). Rows that name one of the four verbs, all time:
3 here (1 with a loss word: the incident of 2026-10-19), 2 in production 1 (0 with a loss word),
0 in the others. In the window, here: 1 row, 0 with a loss word. Worker-actor rows: 0 here, 7 in
production 1 (6 in the window) and 11 in production 2. So production holds 18 worker-actor rows,
and 0 rows there name a restore verb with a loss word. A journal records an incident only when
someone writes it down, so this is a lower bound. The fast path today leaves only for `commit`,
`push`, `create` or `new` (`pre_tool_use.py:1721`).

**3. What could flip it.** Settled, unless the user reports a loss that no journal holds.

**4. Recommendation: CLOSE by the bar.** If the user builds it anyway: the four verbs, implement
only, every caller. No-op path: a command without one of the four words exits as today with no
file read; a non-journaled project, a stream not in implement, a clean path, a git or journal
failure or a timeout all pass.

**5. Cost of a build.** `hooks/pre_tool_use.py` (`GATED_COMMAND_HINTS` gains four words, so
more calls leave the fast path; `_git_gate` at `:1480` learns the four verbs and their paths),
a `git status --porcelain -- <path>` call and a read of the stream's phase, about 100 ms, on
those calls only; tests in `test_hooks.py`; an ADR. Hook-contract change: full security review,
separate merge question, release check. User decisions: which verbs, which phases, the denial
text. No eval.

**Decided:** closed unbuilt.

### #34, shrunk: a deviation needs a `kind`

**1. What it proposes.** `append` refuses or flags a `deviation` with no `kind`. A retro could
then group every deviation by kind.

**2. Evidence today** (script section `[#34]`). Deviations with no kind in the window: 35 of
134 here (26%), 11 of 66 in production 1 (17%), 26 of 39 in production 2 (67%), 0 of 5 in
production 3. All of them by the orchestrator role. On 0.52.2, production 1 has 2 of 2 with no
kind: the newest release did not change the habit. 5 kind-less rows carry `report_to` (3 here,
2 in production 2). Code: `kind` is an optional string (`vocab.py:257-265`). No hook writes a
kind-less deviation: `_auto_deviation` sets `signals-missing` (`append.py:137`), and the Stop
hook's waiver command carries `gate-waived`. Two skill lines prescribe a kind-less deviation:
`implement/SKILL.md:187` ("its own `deviation` {note}") and the `report_to` deviation of
`feature/SKILL.md:104`.

**3. What could flip it.** Settled: the user decided the build, and production 2 is far above
the 25% threshold.

**4. Recommendation: BUILD, smallest form:** `kind` joins the shape's `required` list as a free
string. The refusal writes nothing and names the common kinds (`scope`, `gate-waived`,
`style-missing`, `report-to`, or a free word). A warning would not reach the model reliably: 32
of 84 unobserved production appends piped their output, so the `not observed` notice never
reached the model (the observed-share analysis, habit H6).

**5. Cost of a build.** `scripts/_journal/vocab.py` (the shape), the refusal message, tests,
the two skill lines. Not a hook change: one routine review and one Publish dialog. A minor
version bump. No eval case reads the deviation shape, 0 USD.

**Decided:** the refusal, built now with #106's text rule.

### The observed gate, and the fix for the false pass of a compound cited call

**1. What it proposes.** A gate reads `observed` on `verify-run` rows. With it,
`_observe_one` (`runs.py:262-275`) stores a cited call with a top-level `|` and no `pipefail`,
or a top-level `;` or newline, as unmatched with its own cause. A `task-done` or a ready verdict
would then need an observed passing run, and a compound call cited whole would no longer pass
on its last stage's exit.

**2. Evidence today** (script section `[observed gate, #79]`).

- Not observed, latest bands: here 7 of 96 since 0.48.2 (7%; these bands also hold 1
  contradicted row); production 1 2 of 7 on 0.52.0 to 0.52.1 (29%); production 2 5 of 15 on
  0.48.2 to 0.51.x (33%).
- Rows on 0.52.2, where #131's text applies: 1 here, 2 in production 1, all observed. That is
  far below the 30 rows per journal that the trigger needs.
- Compound cited calls stored as observed: 9 of 269 observed rows here (all before 0.45.0), 6
  of 36 in production 1, 4 of 7 in production 3, 0 of 17 in production 2.
- #37's definition of done asks for "the share of observed verify runs". The script prints the
  compound count per band, so the retro can subtract those rows without a code fix.

**3. What could flip it.** Build the gate only if, on rows written on 0.52.2 or later,
not-observed rows (minus `commands: []` and contradicted rows) are 5% or less in every journal
with at least 30 such rows. Production 1 writes about 10 verify rows a day, so it can reach 30
by 12-22; the two smaller journals likely cannot, and the trigger leaves them out.

**4. Recommendation: WAIT FOR THE DAY; expect CLOSE** (`observed` stays advisory through
`journal.py stats`). Build the compound fix only with a gate.

**5. Cost of a build.** `runs.py` (`_observe_one`, `not_observed_lines` at `:219`), `vocab.py`
(`UnobservedCause` gains `compound`), the gate in `gates.py` (`_validate_task_done`, `:65`) or
in the Stop gate, the `verify` skill, an ADR 0033 amendment, #79 in the HUD. A gate that blocks
needs a security review. A `verify` text change runs cases 22, 23, 24 and 26 again: 2.70 USD on
Opus and 5.39 USD on Fable per batch, with arm (`evals/README.md` cost table), about 8 USD a
round.

**Decided:** on 2026-12-22, with its trigger.

### #106: one commit go per build (design on main), and the text rule

**1. What it proposes.** A setting `commit_go: task | build`, default `task`. With `build`, one
commit go given in implement covers every commit until the stream leaves implement. A build
that commits in four groups would ask once instead of four times. The publish go does not
change.

**2. Evidence today** (script section `[#106 and #58]`).

- Production: 96 commit gos in 20 streams (69 in production 1, 22 in production 2, 5 in
  production 3) from 123 commit-gate requests. 11 streams asked 3 or more commit gos.
- **55 of 96 commit gos (57%) were asked while an earlier go was still in force.** They are the
  55 consecutive pairs with 0 `task-done` between (46 of 57 in production 1, 8 of 16 in
  production 2, 1 of 3 in production 3; 1 of 1 here). A go lasts until the next `task-done`
  (`approval.py:37`, `_user_go_events`), so the command gate would have passed each of those
  commits with no new go.
- 21 commit gos (22%) came after a `task-done` had ended the earlier go: the case the design was
  built for (#106's text: "a build that commits in several groups therefore asks the user once
  per group").
- 20 commit gos (21%) are the first go of their stream.
- The source of the 55: `implement/SKILL.md:211-215` says to record a `go-requested` and ask
  before a commit, with no word on a go already in force. `review/references/record.md:128-131`
  states that a go lasts until the next `task-done`, but not that the flow then asks nothing.
- Cost signal: 33 witnessed replies at a go gate, against 163 go requests at both gates in
  production. What those replies said is not in the counts; some may
  have changed a commit group.

**What each change removes.**

| Change | Commit gos removed (of 96) | Streams still at 3 or more commit gos (of 11) | Contract change |
| --- | --- | --- | --- |
| Text rule: ask no new commit go while one is in force | 55 (57%) | 6 (24 gos left in them) | None: the gate already passes those commits |
| Build-scope go (the design), on top | at most 21 more (22%) | at most 0 | Yes: ADR 0023 amendment B, a hook-contract change |

The build-scope figure is an upper bound. A commit go given outside implement stays task-scoped
(B3, FR-005), and any review verdict ends a build-scope go (B2). The counts cannot tell where
each go fell.

**The text rule can ship now without the hook-contract change.** It changes only the two skill
passages above. For example: "A commit go lasts until the next `task-done`. While one is in
force (`go.commit` is `authorized` in `journal.py position --json`, or the command gate passes
the commit), commit the next group without a new go request." No journal code, hook or contract
changes: `_user_go_events` already counts every go after the last `task-done`. It removes asks
the contract does not need. What it costs: the user no longer sees each later group before it
lands within one `task-done` window. That is a choice for the user, not a safety change.

**Checked against #58.**

- *What #106 changes in #58.* ADR 0023 B2 ends a build-scope commit go at any
  `review-verdict`, `not-ready` included. #58's rule matches it for the push: a newer not-ready
  verdict holds.
- *What #58 changes in #106.* The briefed-pass rule adds a hold condition in a new helper that
  `authorize` and `publish_authorization` read. It moves the end of no go. Three texts of #106
  then change: FR-006 and ADR 0023 B3 must say that the push can also need the builtin verdict;
  B6 and FR-009's hold texts print that condition beside the go; and `commit-go-scope.md:61-62`
  plus the B Context ("#58, which changes when a publish go ends, in the same helper") are no
  longer true. The code then touches different functions: #106 `_user_go_events` and `user_go`
  (`approval.py:37`, `:90`); #58 the new helper, `publish_authorization` (`:117`) and the
  publish branch of `authorize` (`reply.py:382`). Both edit `reply.py`'s hold text, so one PR is
  simpler than two.
- *What the text rule changes in #106.* FR-002 ("with `task`, a commit go lasts as today") gains
  the text rule. FR-011 ("with `build`, the flow asks the commit go once") becomes its
  build-scope form.
- *The collision to avoid.* If #58 ended the publish go at a newer not-ready verdict (a change
  in `_user_go_events`), B3 and FR-006 would be wrong, and SC-002 ("every go test of today
  passes unchanged") would break for the publish tests.

**3. What could flip it.** The text rule: settled. The build-scope go: on the day, build it if
2 or more production streams still asked 3 or more commit gos in the two weeks after the text
rule shipped. Today's replay of the rule predicts 6. Close it if 1 or fewer.

**4. Recommendation.** The text rule: BUILD NOW, skill text only. The build-scope go: WAIT FOR
THE DAY, with the trigger above; today's numbers point to BUILD.

**5. Cost of a build.** The text rule: `implement/SKILL.md:211-215` and
`review/references/record.md:128-131`, one routine review, one Publish dialog, a patch bump. No
kept eval case names a go request (fixture grep), so real flows judge it on both session
models: the 0 entries of "task-done between consecutive commit gos" should drop toward none.
The build-scope go: `approval.py`, `append.py` (the `scope` key, ADR 0023 B4), `settings.py`
and the status brief's settings line, `reply.py` (hold text, B6), `review/references/record.md`,
ADR 0023 amendment B to accepted, tests (SC-001 to SC-006). Hook-contract change (an extra
escalation of this repository's config): full security review, separate merge question, release
check. 0 USD.

**Decided:** the text rule is built now with #34. The build-scope go is decided on 2026-12-22,
with its trigger.

### The experimental `journal.py links` commands (#113, #133)

**The decision rule (#37, #133).** `links uncovered` stays when it named at least one real gap
in a real flow that the design had missed. `links export` stays when the user used an export.
Else each is removed. Both stay experimental until then.

**Data on the day.** #133 is in design today. After its release, each design phase leaves one
worklog line with a fixed anchor phrase: count those lines and the ids they name, then confirm
each real gap by hand. The journal holds no call of `links`; it gives the design phases per
band. Here: 22 `design-committed` rows since 2026-11-26, about 2 a day. Production: 14 since
0.45.0 (10 in production 1, 4 in production 2, 0 in production 3). So the day may hold 10 to 25
design phases here and a few in production, depending on when #133 ships and when the production
projects update. `export` has no trace in a journal: only the user's word decides it.

**Decided:** on 2026-12-22, by the decision rule.

## Build order and grouping

1. **Now, PR 1: #34 and the #106 text rule.** Journal code and skill text, no hook: one routine
   review and one Publish dialog, one minor bump. It needs two answers: the #34 form and the
   text rule. They can split into two PRs if the user wants them judged apart.
2. **On the day, PR 2: #58's briefed-pass rule, with #106's build-scope go if it passes its
   trigger.** It touches shipgate's `approval.py`, `reply.py` and the review references, plus
   ADR 0023, and with #106 also `append.py` and `settings.py`. It also touches shipgate-hud's
   `hooks/publish.ts`, with a bump of both plugins. One full security review, the separate merge
   question, one release check, the shipgate tag. Its first task reads ADR 0023 B again against
   the #58 rule, as B says. If #106's build closes, PR 2 is #58 alone: it now passes the bar on
   its own.
3. **Only if the user builds #30: PR 3**, `pre_tool_use.py` alone, with its own full security
   review.
4. **Only if the observed gate passes its trigger: PR 4**: the gate, the compound fix and #79. A
   gate that blocks needs a security review; if it lands in the same week as PR 2, one review
   pass can read both diffs.

Do not bundle:

- the #48 module move with any behaviour change in `pre_tool_use.py`;
- a hook-contract change with PR 1, which is not one: it would widen the security review for
  nothing;
- #58 with #30 or #54: they change different files (`approval.py` against `pre_tool_use.py`),
  and #58 needs no change to `pre_tool_use.py`.

Fewest reviews with these recommendations: 2 PRs (PR 1, PR 2) and 1 full security review. With
#30 built: 3 PRs and 2 security reviews.

## The counts script's output on this repository

Output of version 2 of the counts script on this repository's journal, `--since 2026-11-22`.
The labels `s39` to `s83` are the script's own stream numbers:

```
journal opened mode=ro; 6245 events, 2026-08-20 to 2026-12-07; 85 streams
window: since 2026-11-22: 4197 events, 43 work streams, 79 sessions by actor label, 78 session-started rows
events per release band (all time): before 0.28.2 (no command gate) 2117; 0.28.2 to 0.36.x 1636; 0.37.0 to 0.38.0 285; 0.38.1 to 0.44.x 991; 0.45.0 to 0.48.1 474; 0.48.2 to 0.51.x 549; 0.52.0 to 0.52.1 162; 0.52.2 and later 31

[#42] Stop gate
  gate-blocked rows: 2; findings per block [3, 3]
  per band: 0.37.0 to 0.38.0 2
  block 1: then task-done 0, verify-run 2, gate-waived 1, second block in the same session no, first row of the session after it at +0.2 min
  block 2: then task-done 8, verify-run 8, gate-waived 0, second block in the same session no, first row of the session after it at +0.5 min
  gate-waived deviations: 1; by actor role {'orchestrator': 1}; task ids waived 3
  last check stored (one row, not a history): at 2026-12-07, findings 0, skipped 0
  skips by reason: not stored in a journal (only the last check is kept)

[#42 with #33] review rounds (builtin security verdicts left out)
  window: closed cycles 69 (open runs 1); ended at the first verdict 45; past two rounds 9; max 6; a third not-ready verdict (where a round budget refuses) 6
  since 0.45.0: closed cycles 26 (open runs 0); ended at the first verdict 20; past two rounds 0; max 2; a third not-ready verdict (where a round budget refuses) 0
  streams with review rows, finished: 37; with a fixing key left 0; with a review-disposition newer than the last verdict 0; with either 0
  streams with review rows, still open: 1; with a fixing key now 0; with a review-disposition newer than the last verdict 0
  review-cap decisions: 3

[#106 and #58] go gates per stream (window)
  s39: asks commit 0 publish 0; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 1; task-done between commit gos []
  s44: asks commit 0 publish 2; gos commit 0 publish 2; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s46: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s47: asks commit 0 publish 2; gos commit 0 publish 2; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s48: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s49: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s50: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s51: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s52: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s53: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s54: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s55: asks commit 0 publish 2; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 1; gos with no request before them 0; task-done between commit gos []
  s56: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s57: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s58: asks commit 0 publish 3; gos commit 0 publish 2; answers not the gate word commit 0 publish 0; witnesses 1; gos with no request before them 0; task-done between commit gos []
  s59: asks commit 0 publish 4; gos commit 0 publish 4; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s60: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s61: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s62: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s63: asks commit 0 publish 6; gos commit 0 publish 6; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s64: asks commit 2 publish 5; gos commit 2 publish 5; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos [0]
  s65: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s66: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s67: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s68: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s69: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s70: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s72: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s73: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s74: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s75: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s76: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s77: asks commit 0 publish 2; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 1; gos with no request before them 0; task-done between commit gos []
  s78: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s79: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s80: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s81: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  s83: asks commit 0 publish 1; gos commit 0 publish 1; answers not the gate word commit 0 publish 0; witnesses 0; gos with no request before them 0; task-done between commit gos []
  totals: {'streams': 38, 'ask_commit': 2, 'ask_publish': 55, 'go_commit': 2, 'go_publish': 53, 'notword_commit': 0, 'notword_publish': 0, 'witnesses': 3, 'unrequested_gos': 1}
  gos with no request before them, by gate, source marker and place: publish question first go of the stream in the window 1
  streams by count of commit gos (4 = 4 or more): {0: 37, 2: 1}
  task-done between consecutive commit gos: [0]
  commits per go: not in a journal (git holds the commits)

[#58] PR streams (a stream with mr-opened in the window)
  PR streams: 37
  with a builtin verdict before mr-opened: 34 of 37 (92%); of them with a ref 34
  with a briefed verdict before mr-opened: 19 of 37 (51%); both 19; only kind none 0; no security_review key at all 3
  publish go asked before the builtin verdict (same task-done window): 34
  builtin verdict only before the last task-done (stale for the push): 0
  builtin verdicts not ready: 0; of them after a publish go in the same window (the push would pass today): 0

[#34] deviations (window)
  deviations 134; with no kind 35 of 134 (26%); with cause 0
  shipgate kinds {'gate-waived': 1, 'screens-waived': 0, 'signals-missing': 14, 'style-missing': 0, 'scope': 7}; other kinds: 34 distinct, 77 rows
  no kind, by actor role: {'orchestrator': 35}; with report_to 3
  per band, no kind / all: before 0.28.2 (no command gate) 2/5; 0.28.2 to 0.36.x 22/55; 0.37.0 to 0.38.0 5/9; 0.38.1 to 0.44.x 4/20; 0.45.0 to 0.48.1 0/14; 0.48.2 to 0.51.x 2/26; 0.52.0 to 0.52.1 0/4; 0.52.2 and later 0/1

[observed gate, #79] verify-run rows per release band (all time)
  before 0.28.2 (no command gate): {'rows': 212, 'no field': 212}; observed share 0 of 0 (n/a)
  0.28.2 to 0.36.x: {'rows': 155, 'no field': 155}; observed share 0 of 0 (n/a)
  0.37.0 to 0.38.0: {'rows': 34, 'commands []': 3, 'not observed': 8, 'cause none stored': 8, 'no field': 2, 'observed': 24, 'observed, compound cited': 1}; observed share 24 of 32 (75%)
  0.38.1 to 0.44.x: {'rows': 113, 'not observed': 21, 'cause none stored': 21, 'observed': 92, 'observed, compound cited': 8, 'commands []': 3}; observed share 92 of 113 (81%)
  0.45.0 to 0.48.1: {'rows': 71, 'observed': 64, 'not observed': 7, 'cause none stored': 7}; observed share 64 of 71 (90%)
  0.48.2 to 0.51.x: {'rows': 82, 'observed': 77, 'not observed': 5, 'cause none stored': 1, 'contradicted': 1, 'cause unmatched': 4}; observed share 77 of 82 (94%)
  0.52.0 to 0.52.1: {'rows': 13, 'observed': 11, 'not observed': 2, 'cause unmatched': 2}; observed share 11 of 13 (85%)
  0.52.2 and later: {'rows': 1, 'observed': 1}; observed share 1 of 1 (100%)

[forced] forced events by type (window; all time in brackets)
  window 0; all time 0

[#67] rows a planted journal would use (all time)
  non-integer version 0; event type not a plain slug 0; rows with a task id over 80 characters or with a control character 0; streams with a control character or over 200 characters 0

[#30] rows whose text names git checkout, restore, stash or reset
  all time: 3 rows, 1 of them with a loss word; in the window: 1 rows, 0 with a loss word
  by type (all time, rows with a loss word): {'deviation': 1}
  worker-actor rows: all time 0, window 0
  work streams in the window 43; that reached implement 39

[#113, #133] design phases (the links uncovered check runs at design-committed)
  design-committed per band: before 0.28.2 (no command gate) 26; 0.28.2 to 0.36.x 11; 0.37.0 to 0.38.0 1; 0.38.1 to 0.44.x 7; 0.45.0 to 0.48.1 6; 0.48.2 to 0.51.x 6; 0.52.0 to 0.52.1 1; 0.52.2 and later 1
  calls of journal.py links and the ids they named: not in a journal (the worklog line that #133 adds holds them)
```

Run with `--since 2026-11-26`, the PR-stream lines read: 23 PR streams; builtin before
`mr-opened` 22 of 23 (96%), each with a ref; briefed before `mr-opened` 9 of 23 (10 at any
time); publish go before the builtin verdict 22; builtin not-ready 0. Deviations: 11 of 74 with
no kind (15%). Review: 47 closed cycles, 6 past two rounds; since 0.45.0, 26 closed, 0 past two.

The production outputs (version 1 of the script) are counts only and are not copied here. The
table "Production counts used" holds every number this note takes from them.

## What could not be determined

- The reasons of the 6 production waivers: they are text, outside a counts-only read. They
  decide #42's one open point.
- Whether the 2 production PR streams with a briefed pass and no builtin verdict skipped the
  builtin run, or ran it and recorded nothing.
- Whether the 12 production PR streams with no `security_review` key owed a security pass: the
  journal names neither a release nor a security-sensitive path.
- The gate, marker and place of the 6 production gos with no request: version 2 of the script
  prints them; the production runs used version 1.
- Whether production 1's finished stream with a `fixing` key left and its stream with a
  disposition newer than the last verdict are one stream: version 2 of the script prints the union.
- What the 33 witnessed production replies said, and whether any changed a commit group.
- Where each redundant or later commit go fell (in implement or not), which bounds what the
  build-scope go removes.
- Commits per go: commits are not in a journal.
- Stop-gate skips by reason: only the last check is stored.
- Git-restore incidents that nobody wrote down: the `[#30]` count is a lower bound.
- #48's case 3 (the recorder with an open go request, 195.4 ms median against 200 at #48's
  comment): not measured again.
- The false-block share of an observed gate on 0.52.2: 3 rows exist across all journals.
- Whether a `links uncovered` call finds a real gap: #133 is still in design.

## Sources

- Issues #30, #33, #34, #37, #42, #48, #52, #54, #58, #67, #79, #106, #113, #131 and #133, with
  their comments, read with `gh` on 2026-12-07.
- `shipgate/docs/research/2026-12-07-batch5-triage.md` (the window, the review-cycle definition,
  the 9 of 19 count).
- This repository's journal, read-only, through the counts script (version 2).
- The journals of three production projects, read-only and counts only, through the counts
  script (version 1).
- `shipgate/docs/prd/commit-go-scope.md` (#106's design: FR-002, FR-005, FR-006, FR-009, FR-011,
  SC-001 to SC-006, lines 61-62); ADR 0009, ADR 0015, ADR 0023 (the accepted lexer limits;
  amendment B: B2, B3, B4, B6), ADR 0033.
- `shipgate/hooks/pre_tool_use.py` (`:170`, `:336-643`, `:1480`, `:1721`, `:1726-1782`);
  `shipgate/scripts/_journal/approval.py` (`:37`, `:90`, `:117`), `reply.py:382`,
  `gates.py` (`:65`, `:229-254`, `:359`), `check.py:24`, `vocab.py:257-265`, `append.py:137`,
  `runs.py` (`:219`, `:262-275`), `store.py`, `status.py`.
- `shipgate/skills/implement/SKILL.md` (`:187`, `:211-215`), `skills/feature/SKILL.md:104`,
  `skills/review/references/record.md:128-131`,
  `skills/review/references/security-review.md` (step 4).
- `shipgate-hud/hooks/publish.ts` (`:1107`, `:1276`), `shipgate-hud/hooks/register.tsx`.
- `shipgate/evals/README.md` (the cost table: cases 22, 23, 24 and 26).
