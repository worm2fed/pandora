---
type: worklog
title: "Worklog: the config parser reads each line in linear time"
created: 2026-12-31
updated: 2026-12-31
tags:
  - worklog
  - shipgate
  - config
  - hooks
status: in-review
issue: "#182 (https://github.com/worm2fed/pandora/issues/182)"
related:
  - "../adr/0018-config-layers-resolve-per-section-nearest-first.md"
  - "../adr/0022-the-context-nudge-rides-the-posttooluse-bash-hook.md"
  - "../adr/0023-the-users-go-is-recorded-where-the-user-answers.md"
  - "./lead-context-line.md"
  - "./commit-go-scope.worklog.md"
---

# Worklog: the config parser reads each line in linear time

> Issue #182. No PRD and no ADR (the lead's ruling, journal seq 9219): nothing that a user sees
> changes except the time, and the change is easy to undo. This file holds the requirements, the
> measurements, the design and the build plan. Base: `d13cfc0`, shipgate 0.64.0.

---

# Findings

**The command gate holds today.** Through the real hook, a `git commit` with no go and a heading
with 1,500 inner spaces is held: 0.13 s on Python 3.15.3, 0.31 s on 3.9.6. `authorize` reads only
the two JSON settings files (`commit_go_setting` in `_journal/project.py`). It never opens a
`shipgate.md`; an audit of the opened files shows the same for both gates. A control copy whose
`authorize` calls `project_settings` passes the command after 5.06 s and 5.12 s. So the probe can
see a pass. The words of the issue ("can also turn a hold into a pass") name a risk for a later
change, not a defect of 0.64.0.

**A user can lose the session start today.** One settings read (`project_settings`) walks the text
of each file 23 times. The hook's limit is 15 s.

| `shipgate.md` holds | Session start at the base (3.15.3, load 3.2 to 5.3) |
| --- | --- |
| 10 inner spaces in a heading | 0.19 s |
| a heading with 800 inner spaces | 14.76 s |
| one line of 12,000 times `<!--` (48 KB) | 15.13 s, and the brief says "reading it failed" |
| a placeholder with a gap of 20,000 spaces | 9.58 s |

**The heading is one of nine slow readers.** Times are seconds for one call, best of 3, at a load
of 4.5 to 4.6 (the `./` row: one call, load 5). "Growth" is the factor for each doubling.

| Reader | Worst input | Sizes | 3.15.3 | 3.9.6 | Growth |
| --- | --- | --- | --- | --- | --- |
| `_HEADING_RE` | `## a`, N spaces, `b` | 200, 400, 800 | 0.012, 0.090, 0.713 | 0.011, 0.087, 0.685 | 8 |
| `_HEADING_RE` | `## a`, N `#`, `b` | 1,000, 2,000, 4,000 | 0.009, 0.037, 0.146 | 0.008, 0.033, 0.133 | 4 |
| `_BULLET_RE` | `-`, N spaces, `b` | 200, 400, 800 | 0.005, 0.036, 0.278 | 0.006, 0.042, 0.331 | 8 |
| `_BULLET_RE` | `- a`, N spaces, `b` | 1,000, 2,000, 4,000 | 0.002, 0.006, 0.025 | 0.002, 0.008, 0.030 | 4 |
| `_KEY_VALUE_RE` | `a`, N spaces, `b` | 1,000, 2,000, 4,000 | 0.002, 0.006, 0.025 | 0.002, 0.008, 0.031 | 4 |
| `_COMMENT_RE` | N times `<!--`, no close | 2,000, 4,000, 8,000 | 0.053, 0.213, 0.854 | 0.077, 0.315, 1.254 | 4 |
| `_FENCE_OPEN_RE` | N backticks, `x`, a backtick | 2,000, 4,000, 8,000 | 0.001, 0.003, 0.010 | 0.001, 0.002, 0.007 | 4 |
| `_GAP_RE` | N spaces, `-`, N spaces, `/` | 1,000, 2,000, 4,000 | 0.008, 0.031, 0.124 | 0.008, 0.031, 0.124 | 4 |
| the join of wrapped lines | one bullet, N wrapped lines | 20,000, 40,000, 80,000 | 0.025, 0.112, 0.384 | 0.019, 0.078, 0.329 | 4 |
| the `./` loop of `legacy_home` | N times `./` | 1,000,000 | over 20 | over 20 | up to 13 |
| `int()` of `Window` | N digits | 50,000, 100,000, 200,000 | 0.000 | 0.021, 0.082, 0.333 | 4 on 3.9 only |

These patterns grow 2 times for each doubling, on both Pythons, at 10,000 to 40,000 characters:
`_BARE_RE`, `_FENCE_CLOSE_RE`, `BACKTICK_RE`, `_URI_RE`, `_LIST_MARKER_RE`, `_WORD_RE`,
`_HOME_PART_RE`, `_HOME_CHARS_RE`, `_BESIDE_RE`, the `CLI:` search of `forge_cli` and
`_angle_groups`. Outside `_config.py`, the same holds for each pattern that a hook reaches when it
reads a setting: `count_ledger_entries` (`project.py`), `_THRESHOLD_RE` and `_PLAIN_KEY`
(`settings.py`), the two patterns of `settings.schema.json` and the key test of `_bad_value`.

**A sweep that chooses no input by hand** covers what a list of patterns misses. It found the `./`
loop. It repeats 62 tokens in 16 places of a config (992 pairs) and compares one settings read at
50 KB and at 200 KB. With all nine fixes, 0 pairs grow faster than the file, on both Pythons, and
the slowest read of 200 KB takes 1.20 s (3.15.3) and 1.59 s (3.9.6).

**A value that crashes the read.** ``- Fix pattern: `a{99999999999}` `` makes `re.compile` raise
OverflowError, and 3,000 nested groups raise RecursionError. `code_signals_lines` and `_valid`
catch `re.error` only. So `project_settings` raises, and the session start says "this project
declares a flow journal, but reading it failed (Traceback …". The same value in `shipgate.json`
does the same. The command gate still holds.

**Who parses a `shipgate.md`.** Measured with a log in a copy, one run of each hook.

| Path | Checks before the setting | Parses today | After this change |
| --- | --- | --- | --- |
| SessionStart (`status`) | none: it prints the settings line | yes | yes, linear |
| PostToolUse, a `design-committed` or a verdict (`nudge`) | none | yes, each time | only for a row that brings a line |
| PostToolUse, a lead's `next-step` (`nudge --session`) | the row, the session, the lead mark (#167) | only in the lead's own session | the same |
| PostToolUse, any other Bash call or a Write | — | no | no |
| PreToolUse, a commit or a push (`authorize`) | — | no | no |
| UserPromptSubmit and AskUserQuestion (the recorder) | — | no | no |
| Stop (`check`), SessionEnd, FileChanged | — | no | no |
| shipgate-hud (`status --json`, 10 s limit) | none: it shows the settings | yes | yes, linear |

No hook reaches `signals.py` or `lean_config.py`. Commands that a session runs parse it too:
`status`, `digest`, `handoff` (2 reads), `config`, `closeout`, `doctor`, `screens`, and `append` of
`design-committed` and `task-done`. With 1,500 inner spaces, `append` of `design-committed` ran past
60 s at the base.

---

# Requirements

- **FR-001** — Each reader of `_config.py` takes time in proportion to the length of its input.
- **FR-002** — Every config file that parses today gives the same result: the bullets, the section
  lines, the title lines, `Inherit`, each setting, its source and its problems.
- **FR-003** — A regex that `re.compile` refuses with any error is a bad value, in a legacy line
  (`bad-legacy`) and in a settings file (`bad-value`). `project_settings` does not raise on it.
- **FR-004** — A `Window` value of more than 4,300 characters is a bad value on each Python. Python
  3.11 and later refuse such a number already.
- **FR-005** — `nudge_line` opens no config file when its row brings no line: an old row, a ready
  verdict.
- **FR-006** — The command gate, the recorder, the forgery net, each no-op path and the text of
  each hook stay as they are.
- **SC-001** — Each of the ten inputs of T002 ends in under 20 s in its own process. Each takes at
  most 0.7 s in the prototype and over 20 s at the base (`Window`: on 3.9 only).
- **SC-002** — With a slow config, the real SessionStart hook prints the brief, and the real
  PostToolUse hook prints the nudge with the threshold of that same file.
- **SC-003** — The old patterns and the new readers agree on every generated line of T001, on both
  Pythons, and T020 finds no difference between the base and the change.

---

# Design

## Approach

**Shape B, the user's choice** (journal seq 9217): each slow reader becomes linear. There is no
bound on a line or a file, and no new behaviour. The crash on a bad regex is in this release, also
the user's choice (seq 9218).

Two other shapes were on the table:

- **A bound alone closes nothing.** A hostile file of 10 KB, smaller than `config-template.md`
  (13,214 bytes, longest line 95 characters), takes over 12 s at the base. One heading of 800
  characters costs 0.7 s for each walk, so a line limit must be near 200 characters. An unwrapped
  paragraph is longer than that.
- **A file bound on top of B** closes the rest: a file of more than 1 MB. It needs an ADR, a new
  line in the status brief and an upgrade note, and it adds a mechanism to a parser.

**The limit that stays.** The time follows the file size. The worst input is a file of empty lines:
one settings read of 1 MB takes 4.3 CPU seconds (3.15.3) and 5.9 (3.9.6), and 0.64.0 took 5.0 and
5.1. The design named 2.4 s and 3.8 s: it had not measured empty lines. Real text is faster: 1 MB of
the template takes 0.10 s and 0.11 s. A file of some MB can still end the session start.

These numbers are for the readers, not for the compile of a `Fix pattern`. The build found that
`re.compile` is itself slow on two alternatives with one long common prefix: 0.88 s (3.15.3) and
0.53 s (3.9.6) at 100 KB, over 20 s at 1 MB. On 3.9.6 a repeat count or a group number of 1,000,000
digits takes 8.4 s and over 20 s. So a `Fix pattern` of some hundred KB can also end the session
start. 0.64.0 has the same cost. The lead's ruling: no bound, and each text states this limit.

## The readers

String methods take the place of four patterns: `_HEADING_RE`, `_BULLET_RE`, `_KEY_VALUE_RE` and
`_COMMENT_RE` go. The counts of the Findings come from a scratch prototype of this code; the build
dropped one check of `_gap` (see Deviations).

```python
def _heading(line: str) -> Optional[Tuple[int, str]]:
    if not line.startswith("#"):
        return None
    rest = line.lstrip("#")
    level = len(line) - len(rest)
    if level > 6 or not rest[:1].isspace():
        return None
    return level, rest.strip().rstrip("#").rstrip()

def _bullet(line: str) -> Optional[Tuple[str, str]]:
    item = line.lstrip()
    if item[:1] not in ("-", "*", "+"):
        return None
    key, colon, value = item[1:].partition(":")
    # One space after the marker, and one character more before the colon.
    if not colon or len(key) < 2 or not key[0].isspace():
        return None
    return key.strip(), value.lstrip()

def _without_comments(text: str) -> str:
    kept: List[str] = []
    at = 0
    while True:
        start = text.find("<!--", at)
        end = text.find("-->", start + 4) if start >= 0 else -1
        if end < 0:
            return "".join(kept) + text[at:]
        kept.append(text[at:start])
        at = end + 3

def _gap(gap: str) -> bool:  # _GAP_RE: (?:[—–\-|,]\s*)?(?:[A-Za-z][\w-]*(?: [\w-]+){0,3}:)?
    middle = gap.strip()
    if middle == gap:
        return False
    return _GAP_RE.fullmatch(middle) is not None and (
        not middle.endswith(":") or gap[-1].isspace())
```

- **`_placeholder_item`** uses `item.partition(":")`: no key or an empty value is no placeholder.
- **`_FENCE_OPEN_RE`**: `(?!.*`)` becomes ``(?![^`]*`)``. A line holds no line break, so both mean
  the same, and the second one stops at the next backtick.
- **The wrapped lines** of `section_bullets` and `title_bullets` go in a list, joined once at the end.
- **`legacy_home`**: `re.sub(r"^(?:\./)+", "", value)` takes the place of the loop. `fold.py` has the
  same form.
- **`Window`**: a value longer than `_INT_CHARS = 4300` is a bad value before `int()` runs.
- **`_compiles(pattern)`** returns False on each `Exception` of `re.compile` (see Deviations).
  `code_signals_lines` and `_valid` both call it.

Heading forms and what both users get, before and after:

| Line | Level, text |
| --- | --- |
| `## a ##`, `## a##`, `##<tab>a <tab>## ` | 2, `a` |
| `## a # #` | 2, `a #` |
| `## a #b` | 2, `a #b` |
| `## `, `## ##`, `## ## ` | 2, empty |
| `##`, `##a`, `####### a`, ` ## a` | no heading |

One odd bullet stays as it is: `-  : x` (two spaces) is a bullet with an empty key, and `- : x`
is none.

## The nudge

`nudge_line` finds the newest row and checks the verdict first, and reads the threshold last, as
`lead_advice` does since #167. It returns the same line or None
for each input that 0.64.0 could read in time.

## Two old tests lose their proof

Both use a slow heading to show that a path reads no config. After this change a wrong path is fast
too, so both would pass on it:

- `TestNoFileReadTurnsAHoldIntoAPass`, the form "the heading" (`test_hooks.py`);
- `test_a_slow_config_file_costs_a_session_that_is_no_lead_nothing` (`test_hooks.py`).

An audit of the files that `journal.py` opens takes over (T006). It pins that `authorize` opens no
`shipgate.md`. `audit_driver` must first shift `sys.argv`: without that, `journal.py` reads its own
path as the command and ends at once, and the audit sees nothing. The control case catches that.

## The form of the time tests

- **A wide absolute limit at a large size, in a process of its own.** The gap between old and new is
  more than 25 times for each input, so a busy machine does not fail it. A killed process also keeps
  a red run finite: the old heading pattern would run for days on 100,000 spaces.
- **No growth ratio.** Most new times are below 1 ms, and a ratio of two such times is noise. The
  sweep gave three false ratios of 7 to 12 under load that were 2.0 alone.
- **Through the hook, the test reads the output, not a clock.** The journal call has its own limit of
  15 s. The base passes that limit and loses the brief; the change needs 0.1 to 0.4 s.

## Cost at start

No import is added, and four patterns fewer are compiled (0.19 ms on 3.15.3, 0.27 ms on 3.9.6). One
settings read of `config-template.md` goes from 2.18 to 1.76 ms and from 2.38 to 2.17 ms. The hooks
of an ordinary Bash call do not load `_config.py`, so no A/B is owed by the rule of the release
check. `check` prints the final word: when it says `A/B OWED`, run `ab`.

## Data model, API, contracts

None change. `BACKTICK_RE` and the names that `signals.py` and `lean_config.py` load stay.

## Reference implementation

`lead_advice` in `_journal/handoff.py` for the order of the checks. `commit_go_setting` in
`_journal/project.py` for a value that a hook path must not fail on.

## Risk ranking of the plan's files

Source: graph. `test_hooks.py` churn top, fix high, fan-in high. `_config.py` churn top, fix low,
fan-in high. `_journal/handoff.py` churn top, fix low, fan-in mid. `test_settings.py` and
`test_journal_handoff.py` churn top, fix low, fan-in low. So T001 pins `_config.py` and T006 pins
`nudge_line` before the code changes.

## Security

- This is a hook-path change: SessionStart and PostToolUse run this parser on a file that a checkout
  writes. It gets the briefed pass and the full built-in `/security-review`.
- **Pre-mortem.** The likely failure is a config that reads differently after the change: a lost
  `Inherit: none`, a section that ends early, a placeholder that counts as a value. T001 and T020
  guard that. The next likely failure is a new slow pattern in a later release: the table of T002
  fails until a new pattern has a worst input.
- A project's own settings file can switch the gate off with one key, so no input of this file gives
  a checkout more power than it has.

## CLAUDE.md / impact-map compliance

- Primary home: `shipgate/scripts/_config.py`. Blast radius: 57 files, by the code graph.
- Python 3.9 compatible, standard library only, no new import.
- shipgate-hud: no text and no test changes, and no release. It reads `status --json`, whose content
  stays the same.

---

# Build Plan

Tests come first: T001 to T006 are written and seen red before T010. Run each new test on
`/usr/bin/python3` too.

## Tests first

- [x] T001 — Pin the readers against the old patterns — file(s): `shipgate/tests/test_config.py` — done when: `TestTheReadersMatchTheOldPatterns` holds the six old patterns as its reference (heading, bullet, key-value, gap with its `\s` search, comment, fence open). It compares each new reader on every line of up to 5 tokens over an alphabet of 7 or 8 tokens of that reader, and on 5,000 random lines of 8 to 24 characters with a fixed seed. It asserts that some lines match, so an alphabet that matches nothing fails. It holds the heading table and the two odd bullets of the Design as named cases. Red: the new names do not exist
- [x] T002 — The time tests and the guard for a new pattern — file(s): `shipgate/tests/test_config.py` — done when: `TestTheReadersAreLinear` runs each input in its own process with a limit of 20 s. The inputs: a heading with 100,000 spaces; one with 100,000 `#`; a bullet with 100,000 spaces; `section_lines` on a key and 200,000 spaces; 100,000 times `<!--`; 800,000 backticks, `x` and a backtick; a placeholder gap of 100,000 spaces; 1,000,000 wrapped lines; 1,000,000 times `./` in a PRD home; a `Window` of 4,000,000 digits. A second test collects each pattern that the file writes in a `re` call and fails for one that a table of worst inputs does not name. Red: all but `Window` on 3.15, all on 3.9; the red run takes up to 200 s
- [x] T003 — The bad regex and the long `Window` — file(s): `shipgate/tests/test_settings.py` — done when: `a{99999999999}` and 3,000 nested groups each give a `bad-legacy` problem from a legacy line and a `bad-value` problem from a settings file, with the default value, and `status` exits 0. A `Window` of 4,301 digits is `bad-legacy`. Red: OverflowError and RecursionError
- [x] T004 — The slow config through the real hooks — file(s): `shipgate/tests/test_hooks.py` — done when: a new class on `CommitGoCase` (the nested layout) writes one config with `Handoff: 300k`, a heading and a bullet with 1,500 inner spaces, a placeholder gap of 20,000 spaces and 12,000 times `<!--`. SessionStart prints the brief and not "reading it failed". A `design-committed` at 400,000 tokens brings the line with `300k`. A `git commit` with no go is held. Write the config after each `append`, because an append of `design-committed` parses it too. Red: the first two; the held commit is a pin
- [x] T005 — The bad regex through the real hook — file(s): `shipgate/tests/test_hooks.py` — done when: SessionStart prints the brief with the value in a legacy line and in `shipgate.json`. Red: "reading it failed"
- [x] T006 — The audit of the opened files — file(s): `shipgate/tests/test_hooks.py` — done when: `audit_driver` shifts `sys.argv`, and an audit of `journal.py` shows that `authorize` at both gates, `nudge` for an old row, `nudge` for a ready verdict and `nudge` for a lead's `next-step` in another session open no `shipgate.md`. The controls `status` and `nudge` for the newest row open it. The two old tests keep their case, and their comments name the audit as the proof. Red: the old row and the ready verdict

## Code

- [x] T010 — The linear readers — file(s): `shipgate/scripts/_config.py` — done when: T001 and T002 pass but for `Window` and `./`, the four patterns are gone, and `test_config.py`, `test_settings.py`, `test_lean_config.py`, `test_signals.py` and `test_closeout.py` pass
- [x] T011 — `legacy_home`, `Window` and `_compiles` — file(s): `shipgate/scripts/_config.py` — done when: T002, T003 and T005 pass on both Pythons
- [x] T012 — `nudge_line` reads the setting last — file(s): `shipgate/scripts/_journal/handoff.py` — done when: T004, T006 and `test_journal_handoff.py` pass, and the docstring of `lead_advice` no longer says that a config takes seconds to parse, only that a session with no line does not pay for the read

## The one-off comparison

- [x] T020 — The base against the change, on whole documents — file(s): none — done when: a scratch script loads `_config.py` of `git archive d13cfc0` and of the worktree, and finds no difference in `section_bullets`, `section_lines`, `title_bullets`, `inherit_mode` and `resolve_settings`: on 40,000 random documents of 1 to 14 lines (headings, bullets, wrapped lines, fences, comments, placeholders) and on each Markdown file of the repo, on both Pythons. A planted defect (a heading that keeps its closing marks) makes it fail first. The prototype's result: 1,590,804 generated lines, 40,000 documents and 510 files equal, on 3.15.3 and 3.9.6. **Result of the build, on each Python:** 40,000 documents (half of them with a section of the settings and its own bullets; 4,752 give a legacy value) and 511 Markdown files, 0 different. Five planted defects, one for each new reader or pattern, were each found: heading 18,603 documents, bullet 26,656, comment 176, open fence 1,339, gap 1. T001 compares 165,489 generated lines on each Python

## Texts and release

- [x] T030 — The texts that become false — file(s): `CLAUDE.md`, `shipgate/docs/prd/lead-context-line.md` — done when: the root bullet on `authorize` keeps its rule and its facts of #106, and adds that the parse is linear since #182, that 1 MB of empty lines can still take 4 to 6 seconds, that the compile of a `Fix pattern` is not linear, and that a slow heading no longer shows which path parses a config, so a test audits the opened files. The limit "A slow config file" of the PRD of #167 says that #182 removed it for a file of normal size. `shipgate/README.md` and `config-template.md` stay: a user sees no new rule
- [x] T031 — The version and the changelog — file(s): `shipgate/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `shipgate/CHANGELOG.md` — done when: both files name 0.64.1, the version that the lead gave, and `test_changelog.py` passes with the entry below
- [x] T032 — The case file of the release — file(s): `.claude/skills/release-check/cases/` — done when: `v0_64_1.py` holds the cases below, the 0.64.0 file is gone, and `test_release_check.py` passes. Check first whether that test names the old file
- [x] T034 — The fix round of review round 1 — file(s): `shipgate/scripts/_config.py`, `shipgate/tests/test_config.py`, `CLAUDE.md`, `shipgate/CHANGELOG.md`, `shipgate/docs/prd/lead-context-line.md` — done when: each finding of round 1 is fixed, rejected or deferred, the 7 surviving defects are caught, and T020 finds no difference
- [x] T033 — The proving runs — file(s): none — done when: the whole suite passes on `python3` and on `/usr/bin/python3`, in the parts and slices of the root `CLAUDE.md`

The changelog entry. It names no gate, because the gate held before:

```markdown
## 0.64.1 — 2026-12-31

A `shipgate.md` with odd lines no longer slows a session start or stops it. [#182]

**Fixed**
- A `shipgate.md` line with hundreds of spaces, or many `<!--` with no close, made the session start
  take seconds or lose its status brief. The parser now needs time in proportion to the file size.
  A file or a `Fix pattern` of some hundred KB can still take seconds.
- A `Fix pattern` with a huge repeat count, very deep nesting or two flags that clash made the
  session start say that the journal cannot be read. It is now a bad value, as any other bad regex.
- After a phase boundary, the hook reads the `handoff` setting only when a line can follow.
```

The cases of the release check, old version against new on the same data. The changed files owe the
**scripted half only**: they lie under `shipgate/scripts/`, and none is `approval.py`, `gates.py` or
`reply.py`.

1. A normal config (the filled template in the project, a second file in the nested repository):
   `status --json`, `config --json`, `handoff` and SessionStart print the same.
2. A heading with 400 inner spaces, which the old version reads in about 2 s: both print the same
   brief. The base of the comparison works, so the equal text proves something.
3. The slow config of T004, new version only: the brief, the nudge with `300k`, and a held commit.
4. The bad regex, in both files: the old version says "reading it failed", the new one prints the brief.
5. An old append line in an output, with the slow config: no line from the new version.
6. Both versions hold a commit and a push with no go under the slow config.

After the build: the review with the briefed security pass, then `/security-review` on the commit.
The publish go covers the commit, the push and the PR. **The merge is a separate question**, with the
result line of the release check in it. After the merge: the tag on the merge commit, then the
`installed` check. No shipgate-hud release.

## Traceability

- FR-001, SC-001 → T002, T010, T011
- FR-002, SC-003 → T001, T010, T020
- FR-003 → T003, T005, T011
- FR-004 → T002, T003, T011
- FR-005 → T006, T012
- FR-006 → T004, T006, T032, T033
- SC-002 → T004, T010, T012

## Follow-ups, not built

The bar: a follow-up is built only when it gives a wrong result or blocks a real flow.

- The worklog patterns that the Stop hook reaches (`_PLAN_TASK_RE` on empty lines, `_PLAN_HEADING_RE`
  on inner spaces) grow 4 times for each doubling: 8,000 empty lines take 0.31 s. Below the bar.
- `lean_config.py` holds copies of the bullet and the comment pattern. No hook reaches them; `setup`
  does. Below the bar.
- On Python 3.9, an integer of a million digits in the project's `shipgate.json` takes 13.46 s in the
  command gate, and the command passes. Later Pythons refuse the file, and it then names no project.
  The same file can switch the gate off with one key, so nothing is lost. Below the bar.
- A config of some hundred KB can still take seconds. Below the bar.
- A bound on the length of a `Fix pattern` (4,300 characters, as for `Window`) would end the slow
  compile. It would refuse a regex that loads today. Below the bar: only a hostile checkout writes
  such a pattern, and a large file does the same.

## What changed

- A `shipgate.md` with hundreds of spaces in a line, or many `<!--` with no close, no longer slows or loses a session start.
- A `Fix pattern` that Python refuses with any error is a bad value: the session start prints its brief and names the value.
- After a phase boundary, the hook reads the `handoff` setting only when a line can follow.
- Every config that loads today reads the same.

## Deviations & notes (filled during implementation)

- **`_compiles` catches `Exception`, not three types.** The design named `re.error`, OverflowError and
  RecursionError. `re.compile` also raises ValueError: `(?a)(?u)x` on both Pythons, a repeat count of
  5,000 digits on 3.15.3. On 3.9.6 it raises RuntimeError ("invalid SRE code") for some group
  references. FR-003 says "any error". T003 has a case for ValueError.
- **`_gap` has one check less.** A gap with no space at either end never matched the old pattern, so
  `middle == gap` alone decides. T001 compares it on every short line.
- **The random lines of T001 hold more spaces.** With equal weights, 2 of 5,000 random gaps matched.
- **The control of T006.** `status` starts at the project root, so it opens the root's file and the
  user's file, not the nested repository's. The nudge opens all three.
- **The case file hands over one project, not two.** The old version needs minutes for the slow config.
- **No worker typed code.** The change is one small file, and its tasks depend on each other.
- The red runs: on 3.15.3 nine of the ten inputs of T002 ran past 20 s, on 3.9.6 all ten. T003, T004,
  T005 and the two cases of T006 failed as the plan says. The held commit and the `authorize` audit
  passed on the old code: they are pins.

## Review round 1

Three reviewers on the working tree: all lenses with a mutation task, the briefed security pass, and
the shape lens. Verdict: not ready, 0 BLOCKER, 0 HIGH, 4 MEDIUM, 13 LOW. No config was found that
reads differently from 0.64.0. The security pass had no finding at its bar: the command gate held in
each probe through the real hook, on both versions. The mutation task caught 48 of 55 planted
defects. The 7 others were gaps of the tests; the fix round closed them.

- F1 MEDIUM `CLAUDE.md:122` — The texts gave about 4 seconds for 1 MB, and empty lines take longer. Fixed.
- F2 MEDIUM `shipgate/scripts/_config.py:318` — No test held the wrapped line of a title bullet, for its text or its time. Fixed.
- F3 MEDIUM `shipgate/scripts/_config.py:71` — No test held the `+` marker of a bullet. Fixed.
- F4 MEDIUM `shipgate/tests/test_config.py:310` — The guard for a new pattern saw module constants only, not an inline pattern. Fixed: it reads the source.
- F5 LOW `shipgate/scripts/_config.py:96` — No test held the `–` separator and a label of four words. Fixed.
- F6 LOW `shipgate/scripts/_config.py:80` — No time case had many closed comments. Fixed.
- F7 LOW `shipgate/scripts/_config.py:42` — The comment said that every reader is linear; the compile of a `Fix pattern` is not. Fixed.
- F8 LOW `docs/prd/lead-context-line.md:174` — The text gave the session start a limit of 10 seconds; it is 15. Fixed.
- F9 LOW `shipgate/scripts/_config.py:951` — The comment named Python 3.11 for the digit limit; patch releases of older ones may have it. Fixed.
- F10 LOW `prd/linear-config-parse.worklog.md:222` — The nudge gives the same line only for a config that 0.64.0 could read in time. Fixed.
- F11 LOW `shipgate/scripts/_config.py:979` — A `0` stood for a `Window` that was not read. Fixed: None.
- F12 LOW `shipgate/tests/test_config.py:162` — One row of the reader table had a field that the test ignored. Fixed.

One change of the fix round is not a finding of its own. On 3.9.6 the new readers took 28% more time
than 0.64.0 on empty lines, so `_heading` now ends at once on a line with no `#`. It is 16% now.

### Rejected findings

- `shipgate/scripts/_config.py:100` (LOW 70): the names `_gap` and `_GAP_RE` do not say predicate and part. Killed because the names are the design's, and no value is wrong.
- `shipgate/scripts/_config.py:233` (LOW 95): `_placeholder_item` differs on a line break. Killed because its one caller joins the lines of `splitlines()` with spaces.
- `scripts/_journal/handoff.py:678` (LOW 90): `nudge_line` reads the journal also with `handoff: off`. Killed because the lead decided this order.
- `shipgate/scripts/_config.py:230` (LOW 75): deferred. The list marker is written twice, as in 0.64.0.
- `shipgate/scripts/_config.py:181` (LOW 85): deferred. The rule that closes a fence is written twice, as in 0.64.0.

## Review round 2

The orchestrator did this pass alone: the fix changes two small blocks of `_config.py`, and the rest
is tests and texts. Each finding above is closed in the code. The 7 surviving defects and 3 new ones
are caught (10 of 10), with a green control. T020 ran again on both Pythons: 0 different.
