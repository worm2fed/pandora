#!/usr/bin/env python3
"""Stage 0 of the Use measure of the artifact graph (#113, FR-020, SC-007 of
docs/prd/artifact-graph.md).

    python3 shipgate/evals/links_stage0.py [--cases PATH] [--repo DIR] [--json]

For each case of the case file (default: links-stage0.json beside this script) the script
compares what a fixed grep recipe can see with what the named `journal.py links` query can
see, against one expected item that a person labelled.

- The query side runs `journal.py links <query> <args> --json` in the repository and holds
  the item when its JSON names it: an ADR path in a file's `adrs` or `later`; a scoped
  requirement id in a file's `requirements` (bind) or in `ids` (uncovered); a finding with
  the same last path part and line as the expected key and the same status (findings).
  The answer size is the count of those items.
- A case with a `recorded` object runs no query: its query side is the recorded answer
  size and whether the query held the item, from the run the object names (`date`,
  `commit`). The stop rule removed `bind` and `findings` from the command, so their cases
  carry the answers of the run of 2026-12-05, and their rows say `recorded <date>`.
- The grep side reads the files the case's globs match under the repository and keeps
  every line that holds the fixed string (`grep -rnF`, one hop). It holds the item when
  one hit line lies in the expected ADR's file; names the bare requirement id as a whole
  word; or names the key's last path part with its line and the status word on one line.

The output: one row per case, the count of cases where only the query holds the item, that
count by distinct facts (a fact counts once however many cases rest on it), the verdict of
SC-007 by the fact count, and the commit. No model call, no network, no write.

Exit codes:

    0  every case ran, whatever the result
    1  a query exited non-zero or printed no JSON (its row says why; the others print)
    2  usage error, or a case file that does not parse or lacks a field, or a `bind` or
       `findings` case with no `recorded` object
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
JOURNAL = HERE.parent / "scripts" / "journal.py"
DEFAULT_CASES = HERE / "links-stage0.json"
PROG = "links_stage0.py"

EXIT_OK = 0
EXIT_QUERY = 1
EXIT_USAGE = 2

BAR = 2  # SC-007: the stage passes when only the query holds the item for 2 facts
QUERIES = ("bind", "uncovered", "findings")
REMOVED = ("bind", "findings")  # the queries the stop rule removed from the command
RECORDED_FIELDS = (("date", str), ("commit", str), ("answer_size", int),
                   ("query_holds", bool))
KINDS = {"bind": ("adr", "requirement"), "uncovered": ("requirement",),
         "findings": ("finding",)}
ITEM_FIELDS = {"adr": ("path",), "requirement": ("id",), "finding": ("key", "status")}
CASE_FIELDS = (("id", int), ("query", str), ("step", str), ("args", list),
               ("grep", dict), ("expected", dict), ("fact", str), ("label_source", str))
NOTE = ("Stage 0 shows what each side can see with one fixed recipe; it does not show "
        "that a model would use the query.")
COLUMNS = ("id", "query", "step", "grep hits", "answer size", "grep holds", "query holds",
           "only the query", "fact", "query side")


class CaseError(Exception):
    """A case file the script cannot use; exits with EXIT_USAGE."""


def build_parser():
    parser = argparse.ArgumentParser(
        prog=PROG, description="Stage 0 of the Use measure of the artifact graph (SC-007).")
    parser.add_argument("--cases", default=str(DEFAULT_CASES),
                        help="the case file (default: links-stage0.json beside the script)")
    parser.add_argument("--repo", default=None,
                        help="the repository to run on (default: the working directory)")
    parser.add_argument("--json", action="store_true",
                        help="one JSON object with a version number")
    return parser


# --------------------------------------------------------------------------
# The case file


def _check_strings(value, where):
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise CaseError("%s is not a list of strings" % where)


def check_case(case, index):
    where = "case %d" % index
    if not isinstance(case, dict):
        raise CaseError("%s is not an object" % where)
    for field, kind in CASE_FIELDS:
        value = case.get(field)
        if value is None:
            raise CaseError("%s lacks the field %r" % (where, field))
        if not isinstance(value, kind) or (kind is int and isinstance(value, bool)):
            raise CaseError("%s: the field %r is not a %s" % (where, field, kind.__name__))
    where = "case %s" % case["id"]
    if case["query"] not in QUERIES:
        raise CaseError("%s: the query %r is not one of %s"
                        % (where, case["query"], ", ".join(QUERIES)))
    _check_strings(case["args"], "%s: args" % where)
    grep = case["grep"]
    if not isinstance(grep.get("string"), str) or not grep["string"]:
        raise CaseError("%s: grep lacks the field 'string'" % where)
    if "globs" not in grep:
        raise CaseError("%s: grep lacks the field 'globs'" % where)
    _check_strings(grep["globs"], "%s: grep globs" % where)
    expected = case["expected"]
    kind = expected.get("kind")
    if kind not in KINDS[case["query"]]:
        raise CaseError("%s: the expected kind %r does not fit the query %s"
                        % (where, kind, case["query"]))
    for field in ITEM_FIELDS[kind]:
        if not isinstance(expected.get(field), str) or not expected[field]:
            raise CaseError("%s: expected lacks the field %r" % (where, field))
    if "recorded" in case:
        check_recorded(case["recorded"], where)
    elif case["query"] in REMOVED:
        raise CaseError("%s: the query %s left the command; the case needs a recorded "
                        "answer (the field 'recorded')" % (where, case["query"]))


def check_recorded(recorded, where):
    if not isinstance(recorded, dict):
        raise CaseError("%s: recorded is not an object" % where)
    for field, kind in RECORDED_FIELDS:
        value = recorded.get(field)
        if (not isinstance(value, kind) or (kind is int and isinstance(value, bool))
                or (kind is str and not value) or (kind is int and value < 0)):
            raise CaseError("%s: recorded lacks the field %r or it is not a %s"
                            % (where, field, kind.__name__))


def read_cases(path):
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except OSError as e:
        raise CaseError("cannot read the case file %s: %s" % (path, e.strerror or e))
    except ValueError as e:
        raise CaseError("the case file %s is not JSON: %s" % (path, e))
    if not isinstance(data, dict) or not isinstance(data.get("cases"), list):
        raise CaseError("the case file %s lacks the field 'cases'" % path)
    if data.get("version") != 1:
        raise CaseError("the case file %s is not version 1" % path)
    for index, case in enumerate(data["cases"], 1):
        check_case(case, index)
    return data["cases"]


# --------------------------------------------------------------------------
# The query side


def _last_part(key):
    return key.rsplit("/", 1)[-1]


def _items(query, report, name):
    if query == "uncovered":
        return report.get("ids") or []
    found = []
    for row in report.get("files") or []:
        found.extend(row.get(name) or [])
    return found


def answer_size(query, report):
    if query == "bind":
        return sum(len(_items(query, report, name))
                   for name in ("adrs", "later", "requirements"))
    if query == "uncovered":
        return len(_items(query, report, "ids"))
    return len(_items(query, report, "findings"))


def query_holds(query, expected, report):
    kind = expected["kind"]
    if kind == "adr":
        return any(item.get("adr") == expected["path"]
                   for name in ("adrs", "later") for item in _items(query, report, name))
    if kind == "requirement":
        name = "ids" if query == "uncovered" else "requirements"
        return any(item.get("id") == expected["id"] for item in _items(query, report, name))
    part = _last_part(expected["key"])
    return any(_last_part(str(item.get("key", ""))) == part
               and item.get("status") == expected["status"]
               for item in _items(query, report, "findings"))


def run_query(repo, case):
    """The query's JSON, or (None, the reason it failed)."""
    command = [sys.executable, str(JOURNAL), "links", case["query"], *case["args"], "--json"]
    proc = subprocess.run(command, cwd=str(repo), capture_output=True, text=True)
    if proc.returncode != 0:
        lines = proc.stderr.strip().splitlines()
        return None, "the query exited %d: %s" % (
            proc.returncode, lines[-1] if lines else "no message")
    try:
        report = json.loads(proc.stdout)
    except ValueError:
        report = None
    if not isinstance(report, dict):
        return None, "the query printed no JSON"
    return report, None


# --------------------------------------------------------------------------
# The grep side


def grep(repo, string, globs):
    """Every (path, line) under REPO, in the files the globs match, that holds STRING."""
    paths = set()
    for pattern in globs:
        paths.update(p for p in repo.glob(pattern) if p.is_file())
    hits = []
    for path in sorted(paths):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        rel = path.relative_to(repo).as_posix()
        hits.extend((rel, line) for line in text.splitlines() if string in line)
    return hits


def grep_holds(expected, hits):
    kind = expected["kind"]
    if kind == "adr":
        return any(path == expected["path"] for path, _ in hits)
    if kind == "requirement":
        bare = expected["id"].rsplit("#", 1)[-1]
        word = re.compile(r"(?<![\w-])%s(?![\w-])" % re.escape(bare))
        return any(word.search(line) for _, line in hits)
    part = re.compile(r"(?<![\w.-])%s(?!\d)" % re.escape(_last_part(expected["key"])))
    status = re.compile(r"\b%s\b" % re.escape(expected["status"]), re.IGNORECASE)
    return any(part.search(line) and status.search(line) for _, line in hits)


# --------------------------------------------------------------------------
# The run


def run_case(repo, case):
    hits = grep(repo, case["grep"]["string"], case["grep"]["globs"])
    recorded = case.get("recorded")
    row = {"id": case["id"], "query": case["query"], "step": case["step"],
           "fact": case["fact"], "grep_hits": len(hits),
           "grep_holds": grep_holds(case["expected"], hits), "answer_size": None,
           "query_holds": None, "only_query": False, "error": None,
           "recorded": recorded["date"] if recorded is not None else None}
    if recorded is not None:
        row["answer_size"] = recorded["answer_size"]
        row["query_holds"] = recorded["query_holds"]
        row["only_query"] = row["query_holds"] and not row["grep_holds"]
        return row
    report, error = run_query(repo, case)
    if report is None:
        row["error"] = error
        return row
    row["answer_size"] = answer_size(case["query"], report)
    row["query_holds"] = query_holds(case["query"], case["expected"], report)
    row["only_query"] = row["query_holds"] and not row["grep_holds"]
    return row


def commit_of(repo):
    """The HEAD commit and whether the working tree differs from it; (None, None) when
    REPO is in no git repository."""
    base = ["git", "--no-optional-locks", "-C", str(repo)]
    try:
        head = subprocess.run(base + ["rev-parse", "HEAD"], capture_output=True, text=True)
        if head.returncode != 0:
            return None, None
        status = subprocess.run(base + ["status", "--porcelain"], capture_output=True,
                                text=True)
    except OSError:
        return None, None
    differs = None if status.returncode != 0 else bool(status.stdout.strip())
    return head.stdout.strip(), differs


def summarize(cases_path, repo, cases, rows):
    facts = []
    for case in cases:
        if case["fact"] not in facts:
            facts.append(case["fact"])
    only_facts = {row["fact"] for row in rows if row["only_query"]}
    passes = len(only_facts) >= BAR
    verdict = "stage 0 %s: %d of %d facts, at least %d needed" % (
        "passes" if passes else "fails", len(only_facts), len(facts), BAR)
    commit, differs = commit_of(repo)
    return {
        "version": 1, "cases_file": str(cases_path), "repo": str(repo), "rows": rows,
        "cases": len(rows), "only_query_cases": sum(1 for row in rows if row["only_query"]),
        "facts": len(facts), "only_query_facts": len(only_facts), "bar": BAR,
        "passes": passes, "verdict": verdict, "commit": commit, "tree_differs": differs,
        "note": NOTE,
    }


def _yes(value):
    return "yes" if value else "no"


def render(report):
    cells = []
    for row in report["rows"]:
        if row["error"] is not None:
            cells.append(None)
            continue
        side = "live" if row["recorded"] is None else "recorded %s" % row["recorded"]
        cells.append((str(row["id"]), row["query"], row["step"], str(row["grep_hits"]),
                      str(row["answer_size"]), _yes(row["grep_holds"]),
                      _yes(row["query_holds"]), _yes(row["only_query"]), row["fact"], side))
    table = [COLUMNS] + [line for line in cells if line is not None]
    widths = [max(len(line[i]) for line in table) for i in range(len(COLUMNS))]

    def join(line):
        return "  ".join(cell.ljust(w) for cell, w in zip(line, widths)).rstrip()

    out = ["links stage 0: %d cases from %s" % (report["cases"], report["cases_file"]),
           join(COLUMNS)]
    for row, line in zip(report["rows"], cells):
        if line is None:
            head = "  ".join(cell.ljust(w) for cell, w in
                             zip((str(row["id"]), row["query"], row["step"]), widths))
            out.append("%s  error: %s  %s" % (head, row["error"], row["fact"]))
        else:
            out.append(join(line))
    out.append("")
    out.append("only the query holds: %d of %d cases"
               % (report["only_query_cases"], report["cases"]))
    out.append("only the query holds, by distinct facts: %d of %d facts"
               % (report["only_query_facts"], report["facts"]))
    out.append(report["verdict"])
    if report["commit"] is None:
        out.append("commit: no git repository")
    else:
        state = {True: "the working tree differs from the commit",
                 False: "the working tree matches the commit",
                 None: "the working tree state is unknown"}[report["tree_differs"]]
        out.append("commit: %s, %s" % (report["commit"], state))
    out.append(NOTE)
    return "\n".join(out)


def main(argv=None):
    args = build_parser().parse_args(argv)
    repo = Path(args.repo or ".").resolve()
    if not repo.is_dir():
        print("%s: error: no directory at %s" % (PROG, repo), file=sys.stderr)
        return EXIT_USAGE
    try:
        cases = read_cases(args.cases)
    except CaseError as e:
        print("%s: error: %s" % (PROG, e), file=sys.stderr)
        return EXIT_USAGE
    rows = [run_case(repo, case) for case in cases]
    report = summarize(args.cases, repo, cases, rows)
    print(json.dumps(report, ensure_ascii=False) if args.json else render(report))
    return EXIT_QUERY if any(row["error"] is not None for row in rows) else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
