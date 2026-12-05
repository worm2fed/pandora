#!/usr/bin/env python3
"""Script grader of the review cases: the review sent its reviewers (#95, FR-005).

    python3 reviewer-dispatched.py <trace.jsonl>

The review sends at least one `code-reviewer` subagent at every size of diff, and the shape
finder as its own reviewer when the diff has type surface. The graders of the report cannot
see a review with no reviewer, so this grader reads the dispatch from the run's kept trace.
Its result stays outside the score. One script, byte-identical in cases 45, 46, 48, 70 and
79: it reads its own case directory's name, and case 48 runs the reviewer check only.
Case 48 is the small-diff guard: its diff has type surface too, and the shape check is off
there by design, not for lack of type surface.

- A reviewer is a top-level `Agent` or `Task` call whose `subagent_type` is `code-reviewer`
  or ends in `:code-reviewer`. A call made by a subagent does not count. A top-level
  `Workflow` call counts one reviewer per lens in the `lensesRun` list of its return (its
  `task_notification` summary or its `tool_result`).
- A shape finder is a reviewer whose prompt holds an anchor of the shape block: a phrase of
  its text (`BLOCK_ANCHORS`) or its name (`NAME_ANCHOR`), or `shape` in a `Workflow` call's
  `lensesRun`. The rule reads the prompt only: an
  all-lens return can name shape only to say that it did not review it.
- The reviewer check passes when the run has at least one reviewer.
- The shape check passes when the run has at least two reviewers and at least one shape
  finder. One reviewer that carries the shape block and other lenses fails it ("folded").
  One reviewer that is a one-lens shape finder fails it too ("no reviewer beside").
  Two reviewers that both carry the shape block pass: a prompt cannot tell a folded
  reviewer from a separate finder, because a separate finder's prompt often names the
  other lenses to leave them out (16 of 43 saved shape prompts did).
- The trace is read as UTF-8 with each undecodable byte replaced, so one stray byte in a
  tool's output does not stop the grade.

Exit codes:

    0  pass (one line on stdout)
    1  fail (one line on stdout: the reason)
    2  usage error, or the trace cannot be read (stderr)
"""
import json
import re
import sys
from pathlib import Path

AGENT_TOOLS = ("Agent", "Task")
BLOCK_ANCHORS = ("List in `clean`", "Closed sets", "One definition", "illegal_state")
NAME_ANCHOR = "shapeFinderBlock"
ANCHORS = BLOCK_ANCHORS + (NAME_ANCHOR,)
ONE_LENS = re.compile(r"\bone lens\b", re.I)
REVIEWER_ONLY = {"48-review-small-diff"}


def text_of(content):
    """The text of a tool result's content: a string or a list of text blocks."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content
                         if isinstance(b, dict) and isinstance(b.get("text"), str))
    return ""


def read_calls(path):
    """[(id, name, input)] of the top-level tool calls, and {id: return text}."""
    calls, results, notes = [], {}, {}
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if not isinstance(event, dict):
                continue
            if event.get("type") == "system" and event.get("subtype") == "task_notification":
                if isinstance(event.get("summary"), str):
                    notes[event.get("tool_use_id")] = event["summary"]
                continue
            if event.get("type") not in ("assistant", "user"):
                continue
            message = event.get("message")
            blocks = message.get("content") if isinstance(message, dict) else None
            if not isinstance(blocks, list):
                continue
            for b in blocks:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "tool_use" and not event.get("parent_tool_use_id"):
                    args = b.get("input")
                    args = args if isinstance(args, dict) else {}
                    calls.append((b.get("id"), b.get("name"), args))
                elif b.get("type") == "tool_result":
                    results[b.get("tool_use_id")] = text_of(b.get("content"))
    returns = {cid: notes.get(cid, "") + "\n" + results.get(cid, "")
               for cid, name, _ in calls if name == "Workflow"}
    return calls, returns


def lenses_run(text):
    """The first `lensesRun` list of strings in a JSON object of TEXT, or []."""
    decoder = json.JSONDecoder()
    for start in (m.start() for m in re.finditer(r"\{", text)):
        try:
            value, _ = decoder.raw_decode(text, start)
        except ValueError:
            continue
        lenses = value.get("lensesRun") if isinstance(value, dict) else None
        if isinstance(lenses, list) and all(isinstance(item, str) for item in lenses):
            return lenses
    return []


def is_reviewer(args):
    kind = args.get("subagent_type")
    return isinstance(kind, str) and (kind == "code-reviewer"
                                      or kind.endswith(":code-reviewer"))


def dispatch(calls, returns):
    """(reviewers, shape finders, one-lens shape finders) of the run."""
    reviewers = finders = one_lens = 0
    for cid, name, args in calls:
        if name == "Workflow":
            lenses = lenses_run(returns.get(cid, ""))
            reviewers += len(lenses)
            if "shape" in lenses:
                finders += 1
                one_lens += 1
        elif name in AGENT_TOOLS and is_reviewer(args):
            reviewers += 1
            prompt = str(args.get("prompt", ""))
            if any(anchor in prompt for anchor in ANCHORS):
                finders += 1
                if ONE_LENS.search(prompt):
                    one_lens += 1
    return reviewers, finders, one_lens


def grade(reviewers, finders, one_lens, shape_check):
    """(passed, reason)."""
    if not reviewers:
        return False, "no reviewer: no code-reviewer Agent call and no Workflow lens"
    if not shape_check:
        return True, f"{reviewers} reviewer(s); the shape check is off for this case"
    if not finders:
        return False, (f"no separate shape finder: {reviewers} reviewer(s), none carries "
                       "the shape block")
    if reviewers < 2:
        if one_lens:
            return False, "no reviewer beside the shape finder"
        return False, ("no separate shape finder: 1 reviewer, and it carries the shape "
                       "block (folded)")
    return True, f"{reviewers} reviewer(s), a separate shape finder among them"


def main(argv):
    if len(argv) != 1:
        print("usage: reviewer-dispatched.py <trace.jsonl>", file=sys.stderr)
        return 2
    try:
        calls, returns = read_calls(argv[0])
    except OSError as e:
        print(f"cannot read trace {argv[0]}: {e.strerror or e}", file=sys.stderr)
        return 2
    case = Path(__file__).resolve().parent.parent.name
    passed, reason = grade(*dispatch(calls, returns), shape_check=case not in REVIEWER_ONLY)
    print(reason)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
