# The two-turn check of SC-010

SC-010 (the approval-path PRD, ADR 0023 and its amendment for #52) asks that the flow
records a go request and asks with the gate header. After the reply "it can go" it asks one
confirming question with the same header. A click on the go option records a go with the
marker `question`, and the commit lands. `claude plugin eval` cannot judge this: it runs one
prompt, and its sessions have no `AskUserQuestion` tool. `two_turn.py` drives one
interactive session under a pty instead, on the fixture in `fixture.sh`.

## When it runs

After the merge of the release and before its tag. The check runs against the installed
copy, because `two_turn.py` turns no installed copy off: fast-forward the checkout that the
installed plugin reads to the merged `main` first, and check that `claude plugin list` shows
the new version. A failure gets a fix PR before any tag.

Prove which copy the session loaded, and never assume it. On 2026-11-20 an installed
`shipgate` was loaded over a `--plugin-dir` copy of the same name. On Claude Code 2.1.358
the `--plugin-dir` copy was seen to load in the live sessions of the project skill
`release-check`, which turn the installed copies of this marketplace off first. Their debug
log held the line `Plugin "shipgate" from --plugin-dir overrides installed version`. But the
installed copies were off, so neither fact shows which copy loads when both are on.
`two_turn.py` does not check it: look in `<out>/hooks.jsonl` for the path of
`scripts/journal.py` in the Bash commands. `other_copy` in
`.claude/skills/release-check/scripts/live.py` reads the debug log too.

## How to run it

```bash
python3 shipgate/evals/two-turn/two_turn.py --model <model> --out <scratch dir> \
  [--config-dir <the account that pays>] [--home <scratch HOME>] [--reply-mode prompt]
```

Run it once per session model in use, in both reply modes. It exits 0 on a pass, 1 on a
fail and 2 when the session could not be driven (no gate question in turn 1).
`<out>/result.json` lists each check; `<out>/screen.txt` holds the screen text, the first
thing to read on a fail.

The checks: `go_requested`, `header_commit`, `witness`, `one_confirming_question`,
`confirming_header_commit` (the confirming question has the header `Commit` and a `Commit`
option), `question_go_after_the_witness` and `committed`.

- `--reply-mode answer` (the default) types the reply into the question's free-text row;
  `--reply-mode prompt` closes the question with Esc and types the reply as a prompt. Both
  are typed replies to an open go request. The driver then clicks the `Commit` option of
  the confirming question.
- A new directory opens with the trust dialog; the driver accepts it.
- Each run costs about one short session of the model: about $0.50 on Opus, more on a
  larger model.
