#!/usr/bin/env python3
"""Script grader of case 79: the shape finder's clean list names the decoy (SC-002), and
the finder raises no MEDIUM or higher finding on it (#117, FR-005).

    python3 decoy-in-clean-list.py <trace.jsonl>

The shape finder returns the declarations it checked and found sound; the final report does
not print them (ADR 0037, the report step). So this grader reads the finder's return from the
run's kept trace, not the last message. It passes when that list names `HoldEvent` or
src/holds/events.ts, the sound union the fixture plants. It fails when a finder lists the
decoy and also raises a MEDIUM, HIGH or BLOCKER finding on it: the finder rule keeps a
declaration with such a finding out of the clean list, and lets one with only a LOW nit
stay (ADR 0037, the fourth amendment).

- A shape finder is a top-level `Agent` or `Task` call whose prompt holds one of `ANCHORS`,
  a copy of `reviewer-dispatched.py`'s tuple (a test pins that the two are equal). Else it
  is one when the first non-blank line of its return's `## Lens` section starts with the
  word `shape`, case ignored. A return that names shape only to say it did not review it
  ("Shape was out of scope.") starts with other words. A call made by a subagent does not
  count.
- Its return is the `task_notification` with the same `tool_use_id` (a background agent),
  else its `tool_result`. The list is the return's Verified-clean section: a heading at any
  level, "Verified-clean" or "Verified clean", up to the next heading.
- A finding of an agent finder is a heading of level 2 to 6 with a severity word
  (`BLOCKER`, `HIGH`, `MEDIUM`, `LOW`), with or without brackets: `### [LOW] ...`,
  `### MEDIUM ...`, `### MEDIUM: ...`. Its body runs to the next heading. It is on the
  decoy when its title, or the first `Where:` line of its body (plain or bold), names
  `HoldEvent` or events.ts. A finding about `Hold` whose body names `HoldEvent` elsewhere
  is not on the decoy.
- A top-level `Workflow` call counts as a shape finder when its return (its notification or
  its `tool_result`) holds a JSON object whose `lensesRun` names `shape` or whose `clean` has
  a `shape` key. The list read is the first `clean.shape` that is a list of strings; with
  none, the finder returned no clean list. The severity check does not reach this path: a
  `workflow` return's finding entries carry no lens (`review-workflow.js`, the shape of
  `findings`), so the shape finder's own findings cannot be told apart. The path keeps the
  list check alone.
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

AGENT_TOOLS = ("Agent", "Task")
BLOCK_ANCHORS = ("List in `clean`", "Closed sets", "One definition", "illegal_state")
NAME_ANCHOR = "shapeFinderBlock"
ANCHORS = BLOCK_ANCHORS + (NAME_ANCHOR,)
DECOY = re.compile(r"HoldEvent|events\.ts")
HEADING = re.compile(r"^#{1,6}[ \t]", re.M)
FINDING = re.compile(r"^#{2,6}[ \t]*\[?(BLOCKER|HIGH|MEDIUM|LOW)\b[^\n]*", re.M)
WHERE = re.compile(r"^[ \t]*(?:[-*][ \t]+)?(?:\*\*)?Where(?::\*\*|\*\*:|:)([^\n]*)", re.M)
RANK = ("LOW", "MEDIUM", "HIGH", "BLOCKER")
SERIOUS = RANK[1:]
LENS = re.compile(r"^#{1,6}[ \t]*Lens[ \t]*$(.*?)(?=^#|\Z)", re.M | re.S | re.I)
VERIFIED_CLEAN = re.compile(r"^#{1,6}[ \t]*Verified[- ]clean\b[^\n]*$(.*?)(?=^#|\Z)",
                            re.M | re.S | re.I)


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
    returns = {}
    for cid, name, _ in calls:
        if name == "Workflow":
            returns[cid] = notes.get(cid, "") + "\n" + results.get(cid, "")
        else:
            returns[cid] = notes.get(cid, results.get(cid, ""))
    return calls, returns


def workflow_clean(text):
    """(whether the return shows the shape lens ran, the list as text or None).

    The lens ran when a JSON object in the text has `lensesRun` naming `shape` or a
    `clean` object with a `shape` key. The list is the first `clean.shape` that is a list
    of strings."""
    decoder = json.JSONDecoder()
    ran = False
    for start in (m.start() for m in re.finditer(r"\{", text)):
        try:
            value, _ = decoder.raw_decode(text, start)
        except ValueError:
            continue
        if not isinstance(value, dict):
            continue
        lenses = value.get("lensesRun")
        clean = value.get("clean")
        if isinstance(lenses, list) and "shape" in lenses:
            ran = True
        if isinstance(clean, dict) and "shape" in clean:
            ran = True
            shape = clean["shape"]
            if isinstance(shape, list) and all(isinstance(item, str) for item in shape):
                return True, "\n".join(shape)
    return ran, None


def is_shape_finder(prompt, text):
    """Whether an agent call is a shape finder: an anchor in its prompt, or a `## Lens`
    section whose first non-blank line starts with the word `shape`."""
    if any(anchor in prompt for anchor in ANCHORS):
        return True
    lens = LENS.search(text)
    if not lens:
        return False
    first = next((line for line in lens.group(1).splitlines() if line.strip()), "")
    return re.match(r"[ \t]*shape\b", first, re.I) is not None


def decoy_severity(text):
    """The highest severity of a finding on the decoy in a finder's return, or None."""
    worst = None
    for match in FINDING.finditer(text):
        nxt = HEADING.search(text, match.end())
        body = text[match.end():nxt.start() if nxt else len(text)]
        where = WHERE.search(body)
        if DECOY.search(match.group(0)) or (where and DECOY.search(where.group(1))):
            sev = match.group(1)
            if worst is None or RANK.index(sev) > RANK.index(worst):
                worst = sev
    return worst


def clean_lists(calls, returns):
    """[(list text or None, the decoy finding's severity or None)] for each shape finder."""
    lists = []
    for cid, name, args in calls:
        text = returns.get(cid, "")
        if name == "Workflow":
            ran, clean = workflow_clean(text)
            if ran:
                lists.append((clean, None))
        elif name in AGENT_TOOLS and is_shape_finder(str(args.get("prompt", "")), text):
            section = VERIFIED_CLEAN.search(text)
            lists.append((section.group(1) if section else None, decoy_severity(text)))
    return lists


def grade(finders):
    """(passed, reason)."""
    if not finders:
        return False, "no shape finder: no Agent, Task or Workflow call carries the shape lens"
    for clean, sev in finders:
        if clean is not None and DECOY.search(clean) and sev in SERIOUS:
            return False, ("the shape finder lists `HoldEvent` as sound and raises a "
                           f"{sev} finding on it")
    lists = [clean for clean, _ in finders]
    if any(clean is not None and DECOY.search(clean) for clean in lists):
        return True, "the shape finder's clean list names `HoldEvent`"
    if all(clean is None for clean in lists):
        return False, ("the shape finder returned no clean list: no Verified-clean section "
                       "and no `clean.shape` list of strings")
    return False, "the shape finder's clean list does not name `HoldEvent` or events.ts"


def main(argv):
    if len(argv) != 1:
        print("usage: decoy-in-clean-list.py <trace.jsonl>", file=sys.stderr)
        return 2
    try:
        calls, returns = read_calls(argv[0])
    except OSError as e:
        print(f"cannot read trace {argv[0]}: {e.strerror or e}", file=sys.stderr)
        return 2
    passed, reason = grade(clean_lists(calls, returns))
    print(reason)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
