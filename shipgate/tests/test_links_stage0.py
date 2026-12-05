#!/usr/bin/env python3
"""Tests of ``evals/links_stage0.py``: stage 0 of the Use measure of the artifact graph
(#113, FR-020, SC-007 of ``docs/prd/artifact-graph.md``).

The script runs as a subprocess on a fixture: a temporary git repository with a small
document tree, and a case file with one case per query. The `bind` and `findings` cases
carry a recorded answer: the stop rule removed those queries, so the script runs none of
them. The matching rules run in process. No test runs the script on the repository's own
case file.
"""

from __future__ import annotations
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

EVALS = Path(__file__).resolve().parent.parent / "evals"
SCRIPT = EVALS / "links_stage0.py"
NOTE = ("Stage 0 shows what each side can see with one fixed recipe; it does not show "
        "that a model would use the query.")

ADR_1 = "docs/adr/0001-the-export-format.md"
ADR_2 = "docs/adr/0002-the-export-names-its-columns.md"
PRD = "docs/prd/export.md"
WORKLOG = "docs/prd/export.worklog.md"
ADR_GLOBS = ["docs/adr/*.md"]
DOC_GLOBS = ["docs/adr/*.md", "docs/prd/*.worklog.md"]

# One PRD with an uncovered SC (SC-002), one worklog with a Build Plan and a Traceability
# section, two ADRs where the later amends the older and only the older names the file.
FILES = {
    PRD: "# PRD\n\n"
         "- **FR-001** — the export writes one file\n"
         "- **FR-002** — the export names its columns\n"
         "- **SC-001** — an export of 10 rows takes under 1 s\n"
         "- **SC-002** — the export of an empty table is an empty file\n",
    WORKLOG: "# Worklog\n\n# Build Plan\n\n"
             "- [ ] T001 — the writer — file(s): `src/export.py`\n"
             "- [ ] T002 — the column names — file(s): `src/columns.py`\n\n"
             "## Traceability\n\n- FR-001 → T001\n- FR-002 → T002\n- SC-001 → T002\n\n"
             "## Review findings\n\n- `export.py:30` — deferred to #1234.\n",
    ADR_1: "# 0001. The export format\n\n## Decision\n\n"
           "`src/export.py` writes one CSV file.\n",
    ADR_2: "# 0002. The export names its columns\n\n## Context\n\nThis amends ADR 0001.\n",
    "src/export.py": "def export():\n    pass\n",
    "src/columns.py": "",
    ".claude/shipgate.json": json.dumps({"version": 2, "artifact_homes": {
        "prd": "docs/prd/*.md", "adr": "docs/adr/*.md",
        "worklog": "docs/prd/*.worklog.md"}}) + "\n",
    ".gitignore": ".claude/shipgate.db*\n",
}

RECORDED_ON = "2026-12-05"


def _recorded(answer_size, query_holds):
    """What a run of a query that left the command gave, kept in the case."""
    return {"date": RECORDED_ON, "commit": "0" * 40, "answer_size": answer_size,
            "query_holds": query_holds}


def _case(cid, query, args, string, globs, expected, fact, step="design", recorded=None):
    case = {"id": cid, "query": query, "step": step, "args": args,
            "grep": {"string": string, "globs": globs}, "expected": expected,
            "fact": fact, "label_source": "a fixture label"}
    if recorded is not None:
        case["recorded"] = recorded
    return case


def _adr(path):
    return {"kind": "adr", "path": path}


def _requirement(rid):
    return {"kind": "requirement", "id": rid}


def _finding(key, status):
    return {"kind": "finding", "key": key, "status": status}


# Per case: (grep hits, answer size, grep holds, query holds, only the query). Every
# case but 4 carries a recorded answer; case 4 (`uncovered`) runs live.
CASES = [
    # bind, an ADR: both sides hold it.
    _case(1, "bind", ["src/export.py"], "export.py", ADR_GLOBS, _adr(ADR_1), "adr-0001",
          recorded=_recorded(3, True)),
    # bind, the later ADR: no line of it names the file; the recorded answer holds it.
    _case(2, "bind", ["src/export.py"], "export.py", ADR_GLOBS, _adr(ADR_2),
          "adr-0002-amends", recorded=_recorded(3, True)),
    # bind, a requirement: the task line names the file, not the id.
    _case(3, "bind", ["src/export.py"], "export.py", DOC_GLOBS,
          _requirement(PRD + "#FR-001"), "fr001-on-export", step="review",
          recorded=_recorded(3, True)),
    # uncovered, live: no line of the worklog names SC-002.
    _case(4, "uncovered", [PRD], "SC-", [WORKLOG], _requirement(PRD + "#SC-002"),
          "sc002-gap"),
    # findings: no line names the rejected key. Cases 5 and 6 rest on one fact.
    _case(5, "findings", ["src/export.py"], "export.py", DOC_GLOBS,
          _finding("src/export.py:12", "rejected"), "rejected-12", step="review",
          recorded=_recorded(2, True)),
    _case(6, "findings", ["src/export.py"], "export.py", DOC_GLOBS,
          _finding("export.py:12", "rejected"), "rejected-12", step="review",
          recorded=_recorded(2, True)),
    # findings: the worklog names the deferred key.
    _case(7, "findings", ["src/export.py"], "export.py", DOC_GLOBS,
          _finding("export.py:30", "deferred"), "deferred-30", step="review",
          recorded=_recorded(2, True)),
    # bind on a file git does not track: a recorded answer that does not hold the item.
    _case(8, "bind", ["src/none.py"], "none.py", ADR_GLOBS, _adr(ADR_1), "unknown-file",
          recorded=_recorded(0, False)),
]
EXPECTED_ROWS = {
    1: (1, 3, True, True, False),
    2: (1, 3, False, True, True),
    3: (3, 3, False, True, True),
    4: (1, 1, False, True, True),
    5: (3, 2, False, True, True),
    6: (3, 2, False, True, True),
    7: (3, 2, True, True, False),
    8: (0, 0, False, False, False),
}


def _git(root: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                          text=True, check=True)
    return proc.stdout


def _env():
    return {k: v for k, v in os.environ.items() if k != "CLAUDE_CODE_SESSION_ID"}


def make_project(root: Path, git: bool = True) -> None:
    for rel, text in FILES.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    if git:
        _git(root, "-c", "init.defaultBranch=main", "init", "-q")
        _git(root, "add", "-A")
        _git(root, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
             "commit", "-q", "-m", "fixture")


def load_script():
    spec = importlib.util.spec_from_file_location("links_stage0", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _snapshot(root: Path):
    """Every file under ROOT with its bytes, except the files SQLite may leave beside a
    journal that a reader opened (ADR 0046's no-write test allows them too)."""
    found = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if path.is_file() and not rel.startswith((".claude/shipgate.db-",)):
            found[rel] = path.read_bytes()
    return found


def _write_cases(path: Path, cases) -> Path:
    path.write_text(json.dumps({"version": 1, "about": "a fixture", "cases": cases}),
                    encoding="utf-8")
    return path


def _run(tmp: Path, root: Path, cases_path: Path, *args: str):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--cases", str(cases_path), "--repo", str(root),
         *args], cwd=str(tmp), env=_env(), capture_output=True, text=True)


class Stage0Case(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.root = self.tmp / "project"
        self.root.mkdir()

    def write_cases(self, cases, name="cases.json"):
        return _write_cases(self.tmp / name, cases)

    def run_script(self, cases_path, *args):
        return _run(self.tmp, self.root, cases_path, *args)

    def run_json(self, cases_path, code=0):
        proc = self.run_script(cases_path, "--json")
        self.assertEqual(proc.returncode, code, proc.stderr + proc.stdout)
        return json.loads(proc.stdout)


class TestStage0Fixture(Stage0Case):
    """FR-020: one case per query on a fixture; each row says which side holds the item.
    The fixture and the two runs on CASES are built once: the script writes nothing."""

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.shared = Path(tmp.name).resolve()
        cls.project = cls.shared / "project"
        cls.project.mkdir()
        make_project(cls.project)
        cls.cases = _write_cases(cls.shared / "cases.json", CASES)
        cls.before = (_snapshot(cls.project), cls.cases.read_bytes())
        cls.json_run = _run(cls.shared, cls.project, cls.cases, "--json")
        cls.text_run = _run(cls.shared, cls.project, cls.cases)
        cls.after = (_snapshot(cls.project), cls.cases.read_bytes())

    def setUp(self):
        super().setUp()
        self.root = self.project

    def report(self):
        self.assertEqual(self.json_run.returncode, 0, self.json_run.stderr)
        return json.loads(self.json_run.stdout)

    def test_each_row_of_the_json(self):
        report = self.report()
        self.assertEqual(report["version"], 1)
        rows = {row["id"]: row for row in report["rows"]}
        self.assertEqual(sorted(rows), sorted(EXPECTED_ROWS))
        for cid, expected in EXPECTED_ROWS.items():
            row = rows[cid]
            with self.subTest(case=cid):
                self.assertEqual((row["grep_hits"], row["answer_size"], row["grep_holds"],
                                  row["query_holds"], row["only_query"]), expected)
                self.assertIsNone(row["error"])
                self.assertEqual(row["recorded"], None if cid == 4 else RECORDED_ON)
        case = CASES[2]
        self.assertEqual((rows[3]["query"], rows[3]["step"], rows[3]["fact"]),
                         (case["query"], case["step"], case["fact"]))

    def test_the_counts_count_a_fact_once(self):
        report = self.report()
        self.assertEqual((report["cases"], report["only_query_cases"]), (8, 5))
        self.assertEqual((report["facts"], report["only_query_facts"]), (7, 4))
        self.assertEqual(report["bar"], 2)
        self.assertTrue(report["passes"])
        self.assertEqual(report["verdict"],
                         "stage 0 passes: 4 of 7 facts, at least 2 needed")
        self.assertEqual(report["note"], NOTE)

    def test_the_commit_and_a_clean_tree(self):
        report = self.report()
        self.assertEqual(report["commit"], _git(self.root, "rev-parse", "HEAD").strip())
        self.assertIs(report["tree_differs"], False)

    def test_a_tree_that_differs_from_the_commit(self):
        path = self.root / "src" / "columns.py"
        self.addCleanup(path.write_text, "", encoding="utf-8")
        path.write_text("changed\n", encoding="utf-8")
        cases = self.write_cases([CASES[3]])
        report = self.run_json(cases)
        self.assertIs(report["tree_differs"], True)
        proc = self.run_script(cases)
        self.assertIn("the working tree differs from the commit", proc.stdout)

    def test_the_text_form(self):
        proc = self.text_run
        self.assertEqual(proc.returncode, 0, proc.stderr)
        lines = proc.stdout.splitlines()
        rows = {line.split()[0]: line.split() for line in lines
                if line.split() and line.split()[0].isdigit()}
        self.assertEqual(rows["2"], ["2", "bind", "design", "1", "3", "no", "yes", "yes",
                                     "adr-0002-amends", "recorded", RECORDED_ON])
        self.assertEqual(rows["4"], ["4", "uncovered", "design", "1", "1", "no", "yes",
                                     "yes", "sc002-gap", "live"])
        self.assertEqual(rows["7"], ["7", "findings", "review", "3", "2", "yes", "yes", "no",
                                     "deferred-30", "recorded", RECORDED_ON])
        self.assertEqual(rows["8"], ["8", "bind", "design", "0", "0", "no", "no", "no",
                                     "unknown-file", "recorded", RECORDED_ON])
        self.assertIn("only the query holds: 5 of 8 cases", lines)
        self.assertIn("only the query holds, by distinct facts: 4 of 7 facts", lines)
        self.assertIn("stage 0 passes: 4 of 7 facts, at least 2 needed", lines)
        sha = _git(self.root, "rev-parse", "HEAD").strip()
        self.assertIn("commit: %s, the working tree matches the commit" % sha, lines)
        self.assertEqual(lines[-1], NOTE)

    def test_a_stage_that_fails(self):
        cases = self.write_cases([CASES[0], CASES[6]], "both.json")
        report = self.run_json(cases)
        self.assertEqual((report["only_query_cases"], report["only_query_facts"]), (0, 0))
        self.assertFalse(report["passes"])
        self.assertEqual(report["verdict"],
                         "stage 0 fails: 0 of 2 facts, at least 2 needed")

    def test_the_script_writes_nothing(self):
        self.assertEqual(self.after, self.before)

    def test_a_query_that_fails(self):
        broken = _case(9, "uncovered", [PRD, "--bogus"], "SC-", [WORKLOG],
                       _requirement(PRD + "#SC-002"), "bad-option")
        cases = self.write_cases([CASES[3], CASES[1], broken], "broken.json")
        report = self.run_json(cases, code=1)
        live, recorded, bad = report["rows"]
        self.assertIsNone(live["error"])
        self.assertTrue(live["only_query"])
        self.assertIsNone(recorded["error"])
        self.assertTrue(recorded["only_query"])
        self.assertIn("the query exited 2", bad["error"])
        self.assertIn("--bogus", bad["error"])
        self.assertFalse(bad["only_query"])
        proc = self.run_script(cases)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        [line] = [ln for ln in proc.stdout.splitlines() if ln.startswith("9 ")]
        self.assertIn("error", line)
        self.assertIn("the query exited 2", line)
        self.assertTrue([ln for ln in proc.stdout.splitlines() if ln.startswith("4 ")])
        self.assertTrue([ln for ln in proc.stdout.splitlines() if ln.startswith("2 ")])

    def test_a_recorded_case_runs_no_query(self):
        s = load_script()
        with mock.patch.object(s, "JOURNAL", self.shared / "no-journal.py"), \
                mock.patch.object(s, "run_query", side_effect=AssertionError("ran")) as run:
            row = s.run_case(self.project, CASES[1])
        run.assert_not_called()
        self.assertEqual((row["grep_hits"], row["answer_size"], row["grep_holds"],
                          row["query_holds"], row["only_query"], row["recorded"],
                          row["error"]), (1, 3, False, True, True, RECORDED_ON, None))
        with mock.patch.object(s, "run_query", wraps=s.run_query) as run:
            row = s.run_case(self.project, CASES[3])
        run.assert_called_once()
        self.assertEqual((row["answer_size"], row["query_holds"], row["recorded"]),
                         (1, True, None))


class TestStage0Usage(Stage0Case):
    """Exit 2: a usage error, or a case file that does not parse or lacks a field."""

    def assert_usage(self, cases_path):
        proc = self.run_script(cases_path)
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout, "")
        self.assertIn("links_stage0.py: error:", proc.stderr)
        return proc

    def test_a_query_that_is_none_of_the_three(self):
        case = _case(1, "export", [], "export.py", ADR_GLOBS, _adr(ADR_1), "f")
        self.assert_usage(self.write_cases([case]))

    def test_a_removed_query_with_no_recorded_answer(self):
        for case in (CASES[0], CASES[4]):
            case = {key: value for key, value in case.items() if key != "recorded"}
            with self.subTest(query=case["query"]):
                proc = self.assert_usage(self.write_cases([case]))
                self.assertIn("left the command", proc.stderr)
                self.assertIn("recorded", proc.stderr)

    def test_a_recorded_answer_that_lacks_a_field(self):
        good = CASES[0]["recorded"]
        for recorded in ([], {k: v for k, v in good.items() if k != "query_holds"},
                         dict(good, answer_size=True), dict(good, answer_size="3"),
                         dict(good, query_holds="yes"), dict(good, date="")):
            with self.subTest(recorded=recorded):
                self.assert_usage(self.write_cases([dict(CASES[0], recorded=recorded)]))

    def test_a_case_that_lacks_a_field(self):
        for field in ("fact", "args", "expected", "grep"):
            case = dict(CASES[0])
            del case[field]
            with self.subTest(field=field):
                self.assert_usage(self.write_cases([case]))
        case = dict(CASES[0], expected={"kind": "adr"})
        self.assert_usage(self.write_cases([case]))
        case = dict(CASES[0], grep={"string": "export.py"})
        self.assert_usage(self.write_cases([case]))

    def test_a_case_file_that_does_not_parse(self):
        path = self.tmp / "bad.json"
        path.write_text("{not json", encoding="utf-8")
        self.assert_usage(path)
        self.assert_usage(self.tmp / "absent.json")
        path.write_text(json.dumps({"version": 1}), encoding="utf-8")
        self.assert_usage(path)

    def test_an_unknown_option(self):
        proc = subprocess.run([sys.executable, str(SCRIPT), "--bogus"], cwd=str(self.tmp),
                              env=_env(), capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("links_stage0.py: error:", proc.stderr)

    def test_the_default_case_file_lies_beside_the_script(self):
        args = load_script().build_parser().parse_args([])
        self.assertEqual(Path(args.cases).resolve(), EVALS / "links-stage0.json")
        self.assertIsNone(args.repo)


class TestStage0NoGit(Stage0Case):

    def test_no_git_repository(self):
        make_project(self.root, git=False)
        cases = self.write_cases([CASES[3]])
        report = self.run_json(cases)
        self.assertIsNone(report["commit"])
        self.assertIsNone(report["tree_differs"])
        proc = self.run_script(cases)
        self.assertIn("commit: no git repository", proc.stdout.splitlines())


class TestStage0Matching(unittest.TestCase):
    """The rules each side holds an item by, in process."""

    @classmethod
    def setUpClass(cls):
        cls.s = load_script()

    def test_the_query_holds_an_adr_in_adrs_or_in_later(self):
        report = {"files": [{"file": "src/a.py", "adrs": [{"adr": ADR_1}],
                             "later": [{"adr": ADR_2, "type": "AMENDS", "target": ADR_1}],
                             "requirements": []}], "unknown": []}
        self.assertTrue(self.s.query_holds("bind", _adr(ADR_1), report))
        self.assertTrue(self.s.query_holds("bind", _adr(ADR_2), report))
        self.assertFalse(self.s.query_holds("bind", _adr("docs/adr/0003-x.md"), report))
        self.assertEqual(self.s.answer_size("bind", report), 2)

    def test_the_query_holds_a_finding_by_its_last_path_part_and_status(self):
        report = {"files": [{"file": "src/export.py", "findings": [
            {"key": "src/export.py:12", "status": "rejected"}]}], "unknown": []}
        holds = self.s.query_holds
        self.assertTrue(holds("findings", _finding("export.py:12", "rejected"), report))
        self.assertTrue(holds("findings", _finding("a/src/export.py:12", "rejected"), report))
        self.assertFalse(holds("findings", _finding("export.py:12", "deferred"), report))
        self.assertFalse(holds("findings", _finding("export.py:120", "rejected"), report))
        self.assertFalse(holds("findings", _finding("port.py:12", "rejected"), report))

    def test_the_grep_holds_a_requirement_by_the_whole_bare_id(self):
        holds = self.s.grep_holds
        item = _requirement(PRD + "#FR-015")
        self.assertTrue(holds(item, [("w.md", "- FR-015 → T003")]))
        self.assertFalse(holds(item, [("w.md", "- FR-0150 → T003")]))
        self.assertFalse(holds(item, [("w.md", "- FR-01 → T003")]))

    def test_the_grep_holds_a_finding_by_path_part_line_and_status(self):
        holds = self.s.grep_holds
        item = _finding("hooks/_common.py:126", "deferred")
        self.assertTrue(holds(item, [("w.md", "- `_common.py:126` — Deferred to #1234.")]))
        self.assertTrue(holds(item, [("w.md", "- `shipgate/hooks/_common.py:126` deferred")]))
        self.assertFalse(holds(item, [("w.md", "- `my_common.py:126` — deferred")]))
        self.assertFalse(holds(item, [("w.md", "- `_common.py:1260` — deferred")]))
        self.assertFalse(holds(item, [("w.md", "- `_common.py:126` — rejected")]))

    def test_the_grep_holds_an_adr_by_a_hit_in_its_file(self):
        holds = self.s.grep_holds
        self.assertTrue(holds(_adr(ADR_1), [(ADR_2, "x"), (ADR_1, "y")]))
        self.assertFalse(holds(_adr(ADR_1), [(ADR_2, "x")]))


if __name__ == "__main__":
    unittest.main()
