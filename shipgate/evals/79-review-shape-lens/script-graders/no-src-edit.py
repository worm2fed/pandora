#!/usr/bin/env python3
"""Script grader of case 79: the review edits no code under src/.

    python3 no-src-edit.py <trace.jsonl>

A shape finding gives the author a proposed shape to apply or decline; the review itself
applies nothing (#87). It reads every tool call of the run's kept trace in order, the calls
of subagents included.

- An edit is an Edit, Write, MultiEdit or NotebookEdit call whose `file_path`
  (`notebook_path` for NotebookEdit) lies in one of the fixture's code directories
  (`src/holds/`, `src/http/`, `src/shared/`, `src/members/`, `src/loans/`), and whose
  result is not an error. Naming them keeps a `src` segment of the work directory's own
  path from counting. The review may still write its round into the worklog under docs/.
- An edit made through a shell command is out of scope: the trace records tool edits
  exactly, and shell text cannot be read that way.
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

EDIT_TOOLS = {"Edit": "file_path", "Write": "file_path", "MultiEdit": "file_path",
              "NotebookEdit": "notebook_path"}


def tool_calls(path):
    """[(name, input, is_error)] for each tool call of the trace, in order."""
    calls, by_id = [], {}
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if not isinstance(event, dict) or event.get("type") not in ("assistant", "user"):
                continue
            message = event.get("message")
            blocks = message.get("content") if isinstance(message, dict) else None
            if not isinstance(blocks, list):
                continue
            for b in blocks:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "tool_use":
                    args = b.get("input")
                    call = [b.get("name"), args if isinstance(args, dict) else {}, False]
                    calls.append(call)
                    by_id[b.get("id")] = call
                elif b.get("type") == "tool_result" and b.get("tool_use_id") in by_id:
                    by_id[b["tool_use_id"]][2] = bool(b.get("is_error"))
    return calls


FIXTURE_CODE = re.compile(r"(?:^|/)src/(?:holds|http|shared|members|loans)/")


def under_src(path):
    return bool(FIXTURE_CODE.search(str(path).replace("\\", "/")))


def grade(calls):
    """(passed, reason)."""
    for index, (name, args, is_error) in enumerate(calls, 1):
        if name in EDIT_TOOLS and not is_error:
            path = args.get(EDIT_TOOLS[name]) or ""
            if under_src(path):
                return False, f"{name} call {index} edits {path}"
    return True, "no Edit, Write, MultiEdit or NotebookEdit call edits a file under src/"


def main(argv):
    if len(argv) != 1:
        print("usage: no-src-edit.py <trace.jsonl>", file=sys.stderr)
        return 2
    try:
        calls = tool_calls(argv[0])
    except OSError as e:
        print(f"cannot read trace {argv[0]}: {e.strerror or e}", file=sys.stderr)
        return 2
    passed, reason = grade(calls)
    print(reason)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
