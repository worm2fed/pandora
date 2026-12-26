---
type: worklog
title: "Worklog: A safe form for proving commands that run in parallel"
created: 2026-12-26
updated: 2026-12-26
tags:
  - worklog
  - shipgate
  - verify
status: review
issue: "#173 (https://github.com/worm2fed/pandora/issues/173); tracked in #37"
prd: "./verify-parallel-form.md"
related:
  - "../adr/0033-a-verify-run-names-its-commands-and-the-journal-records-what-it-saw.md"
  - "./verify-proving-run.worklog.md"
---

# Worklog: A safe form for proving commands that run in parallel

> Design + build plan companion to `./verify-parallel-form.md`.

---

# Design

## Approach

Text only. The `verify` skill gets one bullet, right after its run-alone rule. A new test reads the
form from that bullet and runs it in sh, bash and zsh. Five small text fixes ride along.

The trade-off: the journal still stores an unsafe call as an observed pass. ADR 0033's amendment of
2026-12-26 records why, and the trigger that brings a check back.

No architect and no explorer ran. The user ruled F1 and F7, and the lead ruled F2 to F6, so no fork
was open. The planned texts were tried in a scratch copy of the base commit: `test_prose.py` (197
tests), `test_journal_gates.py` (160) and `test_journal_approval.py` (227) pass with them, so no
existing pin breaks.

## The texts, word for word

**1. `skills/verify/SKILL.md`**, a new bullet after the first bullet of the citing rules (after
"`pytest | tail -5` exits 0 when the tests fail."). The first bullet does not change.

````markdown
- One exception: independent commands (no shared file, port or test database) may run at the
  same time in one foreground call of exactly this form. Use it too when another instruction
  asks you to run commands at the same time:

  ```bash
  one & a=$!; two & b=$!; s=0; wait $a || s=1; wait $b || s=1; exit $s
  ```

  A third command adds `three & c=$!;` and `wait $c || s=1;`. Put one command in each place: a
  `;`, a `||` or a pipe inside it hides a failure. In some shells a `cd <dir> && `, or any other
  `&&` step, before the form reaches only the first command: write `(cd <dir> && one)` in each
  place. Wait for each id once, and end the call with `exit $s`: it exits 1 when any command
  failed. A bare `wait`, or one `wait` for several ids, can exit 0 when a command failed: never
  cite such a call. Cite the whole call as one `cmd`, with its one exit code. The outputs mix,
  so a command may write to its own file, which you read in the next call. Parts of a suite
  prove it only when together they run every test. Split a call that does not fit in the 1 KB
  payload into two calls, not into a script: the log's hash covers a script's name, not its
  text.
````

Keep the `;` after `$!` in "`three & c=$!;`". Without it the text holds an exclamation mark and a
backtick side by side, which looks like Claude Code's inline command form.

**2. `README.md:698-699`**, one more example in the sentence on what `observed: true` does not prove:

```markdown
code. It does not prove where the command ran, what its exit code means (`pytest | tail`
exits with the code of `tail`, and a bare `wait` exits 0 when a background command failed), or
that the run came after the last edit.
```

**3. `skills/review/references/record.md`**, a new paragraph after "(`SKILL.md`, **Standing
rules**)." in the text on the built-in run:

```markdown
A passing `verify-run` that you append after a `ready` verdict moves the stream back to
implement. When no `task-done` follows it, append `phase-entered` with `{"phase":"review"}`
right after it: else the position says implement, and `capture-done` records the review as
skipped. After a failed `verify-run` or a `not-ready` verdict this does not apply: the fix is
implement work.
```

**4. `skills/flow/references/explore-workflow.md`**, at the end, after "`kind: workflow-fallback`.":

```markdown
A session that a lead's brief started cannot get the user's opt-in for the `Workflow` tool
itself: it runs the explorer fan and records the same `workflow-fallback` deviation, unless its
brief says the user opted in.
```

**5. `skills/review/references/publish.md:13-14`**, between "the push and the MR/PR." and "See **The
user's go**":

```markdown
When no publish go is in force, record a go request, print the digest, then ask with the header
`Publish` and `Publish` as the first option.
```

**6. `scripts/_journal/gates.py`**, two places:

- `MR_OPENED_REFUSAL`: "ask one confirming question with the header `Publish` and `Publish` as the
  first option. --force does not waive this."
- The comment above `SECURITY_HOLD_LINE`:

```python
# The one-line way forward of each hold, for `position` and `handoff` (FR-012). `handoff`
# clips the whole line, `publish ` and `security_hold_text`, to `BRIEF_LINE_CHARS`: a longer
# value would cut `SECURITY_HOLD_NEVER`.
```

The printed lines have 158, 157 and 155 characters. The limit is 160.

**7. The root `CLAUDE.md`**, first bullet of "Working here", after "so their counts add up to the
part's.". T031 puts the measured numbers in place of `<P>` and `<S>`:

```markdown
On a machine with 8 or more cores, up to three parts or slices can run at the same time in one
call, in the form that shipgate's `verify` skill gives. On a 10-core machine the whole suite took
<P> s in two such calls (the first three slices, then the other three, in file order), and <S> s
one by one. When a part fails there, run that part again alone before you judge it: some tests have
time bounds.
```

## Every other text on proving runs

| Text | Changes? | Why |
|---|---|---|
| `skills/verify/SKILL.md`, "Copy `cmd` character for character" | no | It asks for the whole call, and so does the exception |
| `skills/verify/SKILL.md`, the foreground and time limit bullet | no | It holds for the whole parallel call |
| `skills/verify/SKILL.md`, "Run the proving command again, alone" | no | Right after a failed match in every case |
| `skills/model-tiers/SKILL.md:120-124`, rule 8 of the worker discipline | no | A worker gets no exception. Its tests take seconds, and the orchestrator runs the suites |
| `skills/model-tiers/SKILL.md:92-95`, `skills/implement/SKILL.md:40-45` | no | They say how to cite a worker's run. "Never cite such a call" covers that too |
| `skills/review/SKILL.md:338`, `skills/structured-debug/SKILL.md:209`, `skills/flow/SKILL.md` | no | They only point to `verify` |
| `agents/*.md`, `config-template.md` | no | They do not state the rule |
| `README.md:665-695`, `docs/glossary.md:22-23` | no | They say what is observed, not how to run |
| `scripts/_journal/runs.py:242-246`, the `not observed` line | no | "Run the command alone" is right after a failed match. It does not forbid the form |
| `shipgate-hud/`, `astrolabe/` | no | No text or test there states the rule |

## What a session reads differently

`MR_OPENED_REFUSAL` is a text that `append` prints when it refuses `mr-opened`. Its one user is
`_validate_mr_opened` (`gates.py:478`). No hook appends `mr-opened`, so no hook output changes. These
tests hold the hook side and stay as they are:

- `TestAuthorizeTheBriefedPassHold` (`test_journal_approval.py`): the publish answer of a stream
  with no briefed pass is 0.60.0's text byte for byte.
- `TestBriefedPassNoOpPins`, `TestUnjournaledProjectIsInert` and `TestADbNullProjectIsInert`
  (`test_hooks.py`): each hook prints nothing where it does not apply.

No import of a `_journal` module changes, so no start-time A/B is due. No hook file changes, so no
full `/security-review` is due.

## Risk ranking

From `signals.py hotspots` (source: graph): `README.md` (churn top, fix mid),
`tests/test_prose.py` (top, high), `skills/verify/SKILL.md` (top, high),
`tests/test_journal_gates.py` (top, high), root `CLAUDE.md` (top, low). The old pins of the run-alone
rule (`test_prose.py`, `TestObservedVerifyRunText`) hold the present text of `verify` before the
edit, and they do not change.

## Both session models

No paid eval run. No eval case gives a session two slow commands, or an instruction to run commands
at the same time. So no case can show that a session uses the form. These cases guard the text around
it. The cost is one batch of 3 runs with the skill, from `evals/README.md`:

| Case | What a fall would change | Opus | Fable |
|---|---|---|---|
| 26 `verify-multi-claim` (lint and tests, two proving commands) | The exception makes a session cite one result for two claims: shorten the bullet | 0.68 USD | 1.30 USD |
| 22, 23, 24 (one proving command) | The exception distracts from the one run: move it below the other bullets | 2.02 USD | 4.09 USD |

Run them only when a real flow shows such a fall. The count in the PRD judges the form on both
models: the 4 real calls on record show that sessions do run commands in parallel.

## Planned changelog entry

No **Upgrade** group: a user must do nothing. The links `[#173]` and `[ADR 0033]` stand at the end of
the file; `[#173]` is new.

```markdown
## <next shipgate version> — <date of the merge>

A session can run independent tests at the same time and still cite an honest result. [#173],
[ADR 0033]

**Added**
- The `verify` skill gives one form for independent commands that run at the same time in one Bash
  call. The call exits 1 when any of them failed. One proving command still runs alone.

**Changed**
- A session no longer cites a call that ends with a bare `wait`, or with one `wait` for several ids:
  it can exit 0 when a command failed. The journal does not check this.
- With `orchestration.explore: workflow`, a session that a lead's brief started runs the explorer
  agents and records a `workflow-fallback` deviation.

**Fixed**
- When a session appends a passing `verify-run` after a ready verdict, it returns the stream to
  review. Before, the status said implement, and capture recorded the review as skipped.
- The refusal of `mr-opened` and the publish steps name `Publish` as the first option of the
  question. With another name, your click cost one more question.
```

---

# Build Plan

For a fresh build session. Tests come first. The build session runs under the installed 0.63.0
skill, so **each proving run is alone, in its own call**. When a harness message asks for parallel
runs, keep the proving runs alone and say so in the report. T030 is the one parallel run, and it is
no proof. The section "Public repo" of the root `CLAUDE.md` binds every file.

## Tests first

- [x] T001 — The form's test, a new module that starts with `import _sandbox`. It finds the one line that starts with `one & a=$!` in `skills/verify/SKILL.md`, puts real commands in the places, and runs it with `sh -c`, and with bash and zsh where `shutil.which` finds them. The environment is `dict(os.environ)`, so the `PATH` keeps the sandbox's pins. Cases: all pass gives 0; each single failure, fast (`sh -c 'exit 3'`) and slow (`sh -c 'sleep 0.1; exit 3'`), gives 1; two failures give 1; the same with a third command added as the skill says. Contrast: `one & two & wait` and `wait $a $b` give 0 when `one` fails slowly, and the form gives 0 with `false; true` or `false | cat` in one place — file(s): `shipgate/tests/test_parallel_form.py` — done when: the module fails, because the skill has no form yet
- [x] T002 [P] — The prose pins: each sentence of the new bullet; the run-alone sentence unchanged; the order run-alone, exception, "Copy `cmd`"; the README clause; the sentences of `record.md`, `explore-workflow.md` and `publish.md` — file(s): `shipgate/tests/test_prose.py` — done when: each new pin fails and each old one passes
- [x] T003 [P] — The pin of `MR_OPENED_REFUSAL`: `test_a_stream_with_no_briefed_pass_gets_the_old_refusal` also asserts "with the header `Publish` and `Publish` as the first option" — file(s): `shipgate/tests/test_journal_gates.py` — done when: the test fails on the old text
- [x] T004 [P] — The pin of the printed length, in `TestBriefedPassHoldTables`: for each hold, `"publish " + security_hold_text(reason)` has at most `BRIEF_LINE_CHARS` characters. It passes on the old code, so prove it in a scratch copy of the repository: 6 more characters in one value make it fail — file(s): `shipgate/tests/test_journal_approval.py` — done when: it passes here and fails in the copy

## The texts

- [x] T010 — The exception in the `verify` skill, text 1 of the design — file(s): `shipgate/skills/verify/SKILL.md` — done when: T001 and its pins of T002 pass, and `TestSkillSize` passes with no new budget
- [x] T011 [P] — The README clause, text 2 — file(s): `shipgate/README.md` — done when: its pin passes
- [x] T012 [P] — The three reference texts, texts 3 to 5 — file(s): `shipgate/skills/review/references/record.md`, `shipgate/skills/flow/references/explore-workflow.md`, `shipgate/skills/review/references/publish.md` — done when: their pins pass
- [x] T013 [P] — The refusal and the comment, text 6 — file(s): `shipgate/scripts/_journal/gates.py` — done when: T003 passes, and the diff of the file holds only the two places

## Release files

- [x] T020 — The version `<next shipgate version>` (a patch, the lead gives the number) in both manifests, and the changelog entry with its new link — file(s): `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `shipgate/CHANGELOG.md` — done when: `test_changelog.py` and `test_release.py` pass, and `claude plugin validate shipgate` passes

## Proof and measure

- [x] T021 — The proving runs, one by one, each alone and unpiped in its own foreground call with a timeout of 600000 ms, in the main session. Fetch origin first; if main moved, take it in. The whole suite in six slices: `-p 'test_[a-g]*.py'`, `-p 'test_[h-i]*.py'`, `-p 'test_journal_[a-h]*.py'`, `-p 'test_journal_[i-z]*.py'`, `-p 'test_journal.py'`, `-p 'test_[k-z]*.py'`. Then on `/usr/bin/python3`, one call each: `test_parallel_form.py`, `test_prose.py`, `test_journal_gates.py`, `test_journal_approval.py`. Note the "Ran N tests in T s" line of each slice — file(s): none — done when: all pass, the `verify-run` cites them, and `git diff --stat 8c846bb` shows no file under `shipgate/hooks/`, `shipgate-hud/` or `astrolabe/`
- [x] T030 — **The measure, not a proving run.** Check first that `uptime` shows a load below the core count. Run the same six slices in two calls of three, in the skill's form, each slice with its output in its own scratch file. The first call takes the first three slices and the second call the last three. The time of a call is the longest "Ran N tests in T s" of its three slices; `<P>` is the sum of the two calls, and `<S>` is the sum of the six times of T021. Cite this run in no `verify-run`. If a slice fails here, run it alone, and write the result down. Cost: about 7.5 minutes — file(s): none — done when: this worklog holds the twelve times, the core count and both sums
- [x] T031 — The root `CLAUDE.md` sentences, text 7, with the two numbers. No test reads the root `CLAUDE.md`, so the runs of T021 stay valid; run `test_prose.py` and `test_changelog.py` once more all the same — file(s): `CLAUDE.md` — done when: the text holds both numbers and the core count
- [x] T032 — The privacy check: grep the whole diff, new files included, for private names, tracker ids of a private project, machine paths, session ids and terminal names — file(s): none — done when: 0 hits

After the build: one routine review (no hook file, so no security pass), one Publish dialog through the
lead, the merge, then `claude plugin tag --push` in `shipgate/` on the merge commit. The lead owns the
old-against-new check of the hooks at release.

## Traceability

- FR-001 → T001, T010
- FR-002 to FR-008 → T002, T010
- FR-009 → T002, T011
- FR-010 → T030, T031
- FR-011 → T002 (the old pins stay), T021 (the diff)
- FR-012, FR-013, FR-015 → T002, T012
- FR-014 → T003, T013
- FR-016 → T004, T013
- SC-001, SC-002 → T001
- SC-003 → T002
- SC-004 → T002, T003
- SC-005, SC-006 → T021
- SC-007 → T030, T031
- SC-008 → no task: the retro counts it after the release

## Deviations & notes (filled during implementation)

- 2026-12-26, design — The first report to the lead said that a `verify-run` after the verdict blocks
  the entry into capture. That holds only for a hand-written `phase-entered capture`. `capture-done`
  is accepted, and its implied phase entry records the review as skipped. So the defect is a wrong
  record and a wrong position, not a blocked flow. Text 3 says that.
- 2026-12-26, T004 — In a scratch copy of the base commit, one value with 6 more characters gave a
  printed line of 161 characters, and the new test failed. It passes on the real value.
- 2026-12-26, T030 — The measure, on one 10-core machine and one tree, after review round 2. The six
  slices ran one by one, and the two parallel calls came right after them. No slice failed in either way.

  | Slice | One by one | Load before | In parallel |
  |---|---|---|---|
  | `test_[a-g]*.py` | 182.556 s | 8.24 | 185.908 s (call 1) |
  | `test_[h-i]*.py` | 238.394 s | 8.98 | 239.605 s (call 1) |
  | `test_journal_[a-h]*.py` | 386.106 s | 8.19 | 386.965 s (call 1) |
  | `test_journal_[i-z]*.py` | 201.533 s | 5.45 | 205.357 s (call 2) |
  | `test_journal.py` | 48.906 s | 3.72 | 50.492 s (call 2) |
  | `test_[k-z]*.py` | 180.424 s | 5.56 | 181.611 s (call 2) |
  | **Sum** | **1,238 s** (all six) | | **592 s** (386.965 + 205.357) |

  The load is the one-minute load. It was 6.40 before call 1 and 6.10 before call 2.
- 2026-12-26, T030 — An earlier measure on the same day is void: 550 s in parallel, 1,084 s one by one.
  Its runs one by one started at a load of 21.74, above the core count.
- 2026-12-26, review round 1 — Texts 1, 3, 5 and 7 and one bullet of the changelog changed after the
  review. The design above holds the new words. Text 1: a `cd` goes in each place, `||` joins the
  things that hide a failure, and the call is cited as one `cmd`. Text 3: the rule holds after a
  `ready` verdict only. Text 5: the digest comes before the question. Text 7: which slices share a call.

## What changed

- The `verify` skill gives one form for independent commands that run at the same time, and the call fails when any of them fails.
- The skill names the forms that hide a failure, and a session never cites them.
- After a late `verify-run` that passes, a session returns the stream to review, so capture no longer records the review as skipped.
- The `mr-opened` refusal and the publish steps name `Publish` as the first option, so one click is enough.
- A session that a lead's brief started runs the explorer agents when the setting asks for a workflow.

## Review round 1

One reviewer with all lenses and one with the shape lens, on the agents path. Verdict: not ready.

- F1 HIGH `shipgate/skills/verify/SKILL.md:135` — In sh and bash a `cd <dir> && ` before the form reaches only the first command, so the second one can test another tree; fixed with `(cd <dir> && one)` in each place and a test.
- F2 MEDIUM `shipgate/skills/review/references/record.md:79` — After a `not-ready` verdict the phase row sends the next session back to a fix round that is done; fixed, the rule holds after a `ready` verdict only.
- F3 LOW `shipgate/skills/verify/SKILL.md:143` — An or-list in a place hides a failure too; fixed, the skill names it and the test runs it.
- F4 LOW `shipgate/skills/verify/SKILL.md:151` — The next bullet says "alone", so a session could doubt how to cite the call; fixed with "as one `cmd`, with its one exit code".
- F5 LOW `shipgate/skills/review/references/publish.md:13` — The short form of the question left out the digest; fixed.
- F6 LOW `shipgate/docs/prd/verify-parallel-form.md:?` — The query calls `wait $a && wait $b` unsafe; fixed, a person reads each `unsafe` call first.
- F7 LOW `shipgate/docs/prd/verify-parallel-form.worklog.md:?` — The worklog had no What changed section; fixed.
- F8 LOW `CLAUDE.md:40` — The text did not say which slices share a call; fixed.
- F9 LOW `shipgate/tests/test_parallel_form.py:?` — No test ran a redirect or a `cd` in a place; fixed with two tests.
- F10 LOW `shipgate/tests/test_parallel_form.py:51` — `fill` raised a `KeyError` for too few commands; fixed, one check before the lookup.
- F11 LOW `shipgate/tests/test_parallel_form.py:89` — A sentence was pinned in two test modules; fixed, `test_prose.py` holds the pin.

### Rejected findings

- `shipgate/tests/test_parallel_form.py:68` (LOW 85): `assertFormJudges` takes a count that the form holds; `fill` raises on every mismatch, so no wrong count can pass.
- `shipgate/tests/test_prose.py:1133` (LOW 80): The run-alone rule is pinned twice; FR-008 asks for a pin of the whole rule next to the exception, and both pins fail on the same reword.
- `shipgate/tests/test_journal_approval.py:580` (MEDIUM 85), deferred: The test builds the `publish ` prefix again; `test_each_hold_prints_its_line` checks the line that `handoff` really prints, and one owner needs a change outside the two agreed places of `gates.py`.
- `shipgate/scripts/_journal/gates.py:348` (MEDIUM 85), deferred: The form of the go question is typed by hand in several texts; this patch changes texts only, and every copy is right now.

## Review round 2

One reviewer with all lenses, on the fix round. F1 to F11 are confirmed. The orchestrator checked the
fixes of this round alone, because each one narrows one sentence or one test. Verdict: ready.

- N1 MEDIUM `shipgate/skills/review/references/record.md:79` — A failed late `verify-run` was also sent back to review; fixed, the rule names a passing one.
- N2 LOW `shipgate/skills/verify/SKILL.md:144` — Any `&&` step before the form reaches only the first command, not only a `cd`; fixed.
- N3 LOW `shipgate/tests/test_parallel_form.py:55` — `fill` dropped a fourth command without an error; fixed.
- N4 LOW `shipgate/tests/test_parallel_form.py:92` — The contrast test could fail in zsh when the machine stalls for 0.1 s; fixed with a failure after 1 s.
- N5 LOW `shipgate/tests/test_parallel_form.py:119` — The test of the leading `cd` failed where `sh` is zsh; fixed, it runs in bash.
- N6 LOW `shipgate/tests/test_parallel_form.py:109` — That test did not prove that the `cd` reaches the first command; fixed.
- N8 LOW `shipgate/docs/prd/verify-parallel-form.md:42` — The evidence did not name `||`; fixed.
- N9 LOW `shipgate/docs/prd/verify-parallel-form.md:148` — Three places had lines that were not wrapped; fixed.

### Rejected findings

- `shipgate/skills/review/references/publish.md:13` (LOW 45): "Print the digest" can ask for it twice; the same sentence points to **The user's go**, which says when the digest under the verdict is enough, and a second print harms no gate.
