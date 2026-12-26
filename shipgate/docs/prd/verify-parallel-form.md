---
type: prd
title: "PRD: A safe form for proving commands that run in parallel"
created: 2026-12-26
updated: 2026-12-26
tags:
  - prd
  - shipgate
  - verify
status: clarified
issue: "#173 (https://github.com/worm2fed/pandora/issues/173); tracked in #37"
worklog: "./verify-parallel-form.worklog.md"
related:
  - "../adr/0033-a-verify-run-names-its-commands-and-the-journal-records-what-it-saw.md"
  - "./observed-verify-run.md"
  - "./verify-proving-run.worklog.md"
---

# PRD: A safe form for proving commands that run in parallel

> The `verify` skill gets one exception to its run-alone rule: independent commands may run at
> the same time in one Bash call of one exact form. The form exits 1 when any command failed. The
> skill names the forms that hide a failure. The journal does not judge the form.

## Problem

The `verify` skill says that each proving command runs alone, in its own Bash call. A session can
get an instruction from its harness that asks for the opposite: split slow commands into parts, and
run them at the same time in one call. The skill gives no form for such a call. So the session
breaks one of the two instructions, and it writes its own form.

Some natural forms hide a failure. The run log stores one exit code for each Bash call, and the
journal compares the hash of the whole command text. So a call that exits 0 with a failed part is
stored as a `verify-run` with `pass` and `observed: true`.

Evidence, as counts only:

- **The exit codes.** A probe ran 7 forms with 5 cases each, and 15 variants, in sh, bash and zsh.
  One `wait` for each id, with `exit $s` at the end, gave exit 1 for every failed command. A bare
  `wait` gave exit 0 for every failed command. One `wait` for several ids gave exit 0 when a
  command that was not the last one failed, but for one case in zsh.
- **The form has limits of its own.** A `;`, a `||` or a pipe inside one of the commands hides a
  failure in all three shells. So do an id that is used twice, an id with no `wait`, and a missing
  `exit $s`.
- **The run log agrees.** The form with one failed command left exit 1 in the log. A bare `wait`
  with one failed command left exit 0, and the journal's look-up took it as a match.
- **Real use.** This repository's journal holds 1,409 cited commands. 6 of them start a background
  command: 4 from one real build and 2 from a probe. The 4 real calls have 4 different forms. Each
  one waits for each command, so none is a wrong pass. One of them is safe only in zsh: its loop over
  the ids reads only the first id in sh and bash.
- **A text rule moved this habit once.** #131 told sessions to run each proving command alone. In
  this journal, 26 of 300 rows from 0.37.0 up to that release cite a pipe, a sequence or an
  and-list, and 5 of 241 rows after it do. This is one journal, split by date, with no control group.

## Goals & non-goals

**Goals**

- A session that wants to run independent proving commands at the same time finds one form, and a
  failed command can never end that form with exit 0.
- A session that got an instruction to run commands at the same time finds the form from the
  skill's words.
- One proving command still runs alone. No two shipgate texts disagree.

**Non-goals**

- No check of the form in the journal (the user, 2026-12-26). ADR 0033's amendment holds the reason
  and the trigger that brings the check back.
- No change of what `observed` means, and no gate that reads it.
- No fix for the pipe, which has the same defect (`pytest | tail` exits with the code of `tail`).
- No script or helper that runs commands in parallel.
- No exception for a worker.
- No change under `shipgate/hooks/`, in shipgate-hud or in astrolabe.

## Users & stories

- As a session with a slow test suite, I want one form for its parts, so that I can finish sooner
  and still cite an honest result.
- As a session that was told to run commands at the same time, I want the skill to say how, so that
  I do not have to break one of two instructions.
- As the user, I want a failed part to fail the whole call, so that "the tests pass" is true.

## Functional requirements

**The exception in the `verify` skill**

- **FR-001** — The skill gives one exception to the run-alone rule: independent commands may run at
  the same time in one foreground call of one exact form. Independent means that they share no
  file, port or test database. The form is right in sh, bash and zsh.
- **FR-002** — The skill says that this is also the form to use when another instruction asks for
  commands at the same time. It quotes no text of another product.
- **FR-003** — The skill states the form's limits: one command in each place, with no `;`, no `||`
  and no pipe inside it; a `cd` or another `&&` step in each place, not before the form; one
  `wait` for each id; `exit $s` at the end.
- **FR-004** — The skill names the two wrong forms, a bare `wait` and one `wait` for several ids.
  It says never to cite such a call.
- **FR-005** — The skill says to cite the whole call. A call that does not fit in the 1 KB payload
  becomes two calls, not a script, because the log's hash covers a script's name and not its text.
- **FR-006** — The skill says that a command may write to its own file, which the session reads in
  the next call.
- **FR-007** — The skill says that the parts of a suite prove the suite only when together they run
  every test.
- **FR-008** — The run-alone rule stays word for word, and the exception stands right after it.

**The other texts**

- **FR-009** — The README's text on what `observed` does not prove also names a bare `wait`.
- **FR-010** — The root `CLAUDE.md` says that up to three parts or slices of shipgate's suite can
  run at the same time in one call, on a machine with 8 or more cores. It gives the measured time of
  both ways and the core count. It says to run a part that fails there again alone before you judge
  it.
- **FR-011** — No other text on proving runs changes: rule 8 of the worker discipline in
  `model-tiers`, the worker text in `implement`, the glossary, and the journal's `not observed`
  line. The worklog lists each text with the reason.

**Five small fixes that ride along** (the user, 2026-12-26)

- **FR-012** — `review`'s record file says that a passing `verify-run` after a ready verdict moves the
  stream back to implement, and how to return it. After a failed run or a not-ready verdict the
  stream stays in implement.
- **FR-013** — `flow`'s explore-workflow file says what `review`'s workflow file says already: a
  session that a lead's brief started has no opt-in for the `Workflow` tool, so it runs the
  explorer fan and records the `workflow-fallback` deviation.
- **FR-014** — The refusal of `mr-opened` names `Publish` as the first option of the question.
- **FR-015** — `review`'s publish file states the form of the publish question: the digest before it,
  the header `Publish`, and `Publish` as the first option.
- **FR-016** — The comment on the briefed-pass hold lines in the journal's gates says what limits
  their length: the brief clips the whole printed line. A test holds the printed length.

## Success criteria

- **SC-001** — A test takes the form from the skill's own text and runs it in sh, and in bash and
  zsh where they exist. It exits 0 when all commands pass. It exits 1 when any one fails, fast or
  slow, with two commands and with three.
- **SC-002** — The same test shows the contrast: each of the two wrong forms exits 0 with a failed
  command, and so does the form with a `;`, a `||` or a pipe inside one command.
- **SC-003** — A prose test pins each sentence of the exception, and the old pin of the run-alone
  rule stays as it is.
- **SC-004** — Each of FR-009 and FR-012 to FR-015 has a pin that fails on the base commit.
- **SC-005** — The whole suite passes. The changed modules pass on Python 3.9 too.
- **SC-006** — The diff holds no file under `shipgate/hooks/`, `shipgate-hud/` or `astrolabe/`.
- **SC-007** — The root `CLAUDE.md` holds two times that the build measured on the same tree.
- **SC-008** — After the release, the count below shows 0 `unsafe` calls in real flows.

## The count after the release

The retro runs this query on each journal that it reads. It prints counts only. `safe` is the
skill's exact form. `unsafe` is a call with no `wait`, or one that ends with a `wait`. A person reads
the `cannot judge` calls, and each `unsafe` call before it counts as the trigger:
`wait $a && wait $b` ends with a `wait` and is safe. A form with `(cd <dir> && one)` in a place is a
`cannot judge` call. The baseline of this repository's journal is
`{'cannot judge': 5, 'unsafe': 1}`: the 4 real calls and one probe, and the probe of a bare `wait`.

```bash
python3 "<plugin>/scripts/journal.py" log --json | python3 -c '
import collections, json, re, sys
AMP = re.compile(r"(?<![&<>|])&(?![&>])")
JOB = r"[^&;|\n]*(?:\d?>&\d[^&;|\n]*)*&\s*(\w+)=\$!\s*[;\n]\s*"
FORM = re.compile(rf"(?:{JOB}){{2,}}s=0\s*[;\n]\s*(?:wait \$\w+ \|\| s=1\s*[;\n]\s*){{2,}}exit \$s\s*")
def form(cmd):
    started, waited = re.findall(r"(\w+)=\$!", cmd), re.findall(r"wait \$(\w+) \|\|", cmd)
    if FORM.fullmatch(cmd) and sorted(started) == sorted(waited) == sorted(set(started)):
        return "safe"
    last = re.split(r"[;\n&]", cmd.strip())[-1].strip()
    return "unsafe" if "wait" not in cmd or re.fullmatch(r"wait(\s+\S+)*", last) else "cannot judge"
print(dict(collections.Counter(
    form(item["cmd"]) for event in json.load(sys.stdin)["events"] if event["type"] == "verify-run"
    for item in event["data"].get("commands") or []
    if isinstance(item, dict) and AMP.search(str(item.get("cmd"))))))'
```

It reads a `&` inside quotes as a background command. That happened 0 times in the 1,409 commands.

## Constraints & assumptions

- Text only; no check in the journal. One row of a real flow in an unsafe form brings the check back
  to the user. [source: the user, relayed by the lead, 2026-12-26]
- All five ride-along fixes join this patch. [source: the user, relayed by the lead, 2026-12-26]
- The form stays exact, and output goes to files. A long call becomes two calls. A worker gets no
  exception. The `not observed` line does not change. [source: the lead, 2026-12-26]
- The build measures the gain in an extra run of about 7.5 minutes. The build's proving runs stay
  one by one, because the build session runs under the installed 0.63.0 rule.
  [source: the lead, 2026-12-26]
- The gain was measured once before, on one 10-core machine: about 444 s in two parallel calls,
  against about 1,158 s for the same parts. [source: issue #173]
- No gate reads `observed`, and the fix for a compound cited call waits for a gate. [source: #37]
- `verify/SKILL.md` has 12,029 characters. The limit is 18,000. The exception has 1,177.
  [source: repo]

## Assumptions (executive)

- [behaviour] [source: shipgate/skills/verify/SKILL.md:130] Where does the exception stand, although a project with no journal has the same risk? → right after the run-alone rule, in the section on journaled projects — a rule and its exception stay together
- [behaviour] [source: shipgate/skills/verify/SKILL.md:54] Does the skill say when parts prove a suite? → yes, one sentence — "No partial runs" is a rule already, and a split can miss a test file
- [technical] [no source found in the test suite] Where does the form's test live? → in a new module, `test_parallel_form.py`, which reads the form from the skill file — so the text and the test cannot drift apart
- [technical] [no source found in the eval suite] Does this need an eval run? → no; no case gives a session two slow commands or an instruction to run them at the same time — the worklog names the cases that guard the text around it

## Open questions

None.
