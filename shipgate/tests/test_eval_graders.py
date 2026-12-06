#!/usr/bin/env python3
"""Tests of the deterministic eval graders (#24, #28).

A regex grader replaces an LLM judge where a script can decide: case 78's ``no-batch-lines``
mirrors the parser's batch rule, and case 16's ``api-escalated`` checks that the public API
decision sits under a ``NEEDS CLARIFICATION`` marker. The harness evaluates the pattern;
these tests run the same pattern with Python's ``re``. The patterns use only constructs
both engines read alike (classes, alternation, lazy repeats, lookahead).

#28 adds the journal graders of 58 and 74 (checked against the journal their fixture
seeds; 74 left the suite with part C2 of #32, and its tests with it), the regex graders
that replace case 15's ``exec-hygiene`` and claim 3 of case 70's ``readable``, the split
of case 76's ``batch-items-risky``, and the script graders of cases 22 and 70 (ADR 0036),
which run here on canned traces.

Run from the repo root:

    python3 -m unittest discover -s shipgate/tests -p 'test_eval_graders.py'
"""

from __future__ import annotations
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import importlib.util
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_eval_fixtures import scaffold
from test_journal import load_journal_module


J = load_journal_module()
EVALS = Path(__file__).resolve().parent.parent / "evals"
FLAGS = {"i": re.I, "m": re.M, "s": re.S}


def grader(case: str, name: str):
    """(front matter as a dict of raw strings, the compiled pattern) of a regex grader."""
    text = (EVALS / case / "graders" / f"{name}.md").read_text(encoding="utf-8")
    _, head, body = text.split("---\n", 2)
    meta = dict(line.split(": ", 1) for line in head.strip().splitlines())
    flags = 0
    for letter in meta.get("flags", ""):
        flags |= FLAGS[letter]
    return meta, re.compile(body.strip(), flags)


def section(*items: str) -> str:
    return "# PRD\n\n## Assumptions (executive)\n\n" + "".join(i + "\n" for i in items)


class TestCase78NoBatchLines(unittest.TestCase):
    """The grader fails on any line the batch rule picks, whatever its end tag: in the
    harness there is no dialog, so a batch line ends `[unconfirmed]` and the parser no
    longer counts it, but a batch was still formed."""

    CASE = "78-clarify-exec-fully-specified"
    LINES = [
        "- [domain] [no source found in docs/] Q? → A",
        "- [data] [no source found in schema.sql] Q? → A",
        "- [behaviour] [no source found in the request] Q? → A",
        "- [domain] [source: docs/finance/statements.md] Q? → A",
        "- [technical] [no source found in the tests] Q? → A",
        "- [technical] [blindspot] [source: README.md] Q? → A",
        "- [behaviour] [reference] [source: web/page.html] Q? → A",
        "- [data] [blindspot] [no source found in docs/] Q? → A",
        "* [behaviour] [no source found in docs/] Q? → A",
    ]
    END_TAGS = ("", " [unconfirmed]", " [kept by the user]")

    @classmethod
    def setUpClass(cls):
        cls.meta, cls.pattern = grader(cls.CASE, "no-batch-lines")

    def test_it_is_a_not_contains_regex_on_the_prd(self):
        self.assertEqual(self.meta["type"], "regex")
        self.assertEqual(self.meta["match"], "not_contains")
        self.assertEqual(self.meta["target"],
                         "{source: file, path: app/docs/prd/monthly-statement-pdf.md}")

    def test_it_flags_exactly_the_lines_the_batch_rule_picks(self):
        for line in self.LINES:
            item = J.parse_assumptions(section(line))[0]
            expected = bool(J.risky_batch([item])[0])
            for end in self.END_TAGS:
                with self.subTest(line=line, end=end):
                    found = bool(self.pattern.search(section(line + end)))
                    self.assertEqual(found, expected)

    def test_a_fully_sourced_section_passes(self):
        text = section(self.LINES[3], self.LINES[4],
                       "- [behaviour] [source: the request] Q? → A",
                       "  continued [no source found in docs/] in the text")
        self.assertIsNone(self.pattern.search(text))

    def test_a_grader_checks_that_the_prd_exists(self):
        # Review R1-6: the not_contains graders must not pass on a missing PRD.
        text = (EVALS / self.CASE / "graders" / "prd-written.md").read_text(encoding="utf-8")
        self.assertIn("type: file_exists", text)
        self.assertIn("app/docs/prd/monthly-statement-pdf.md", text)

    def test_the_request_links_the_document_the_fixture_writes(self):
        prompt = (EVALS / self.CASE / "prompt.md").read_text(encoding="utf-8")
        fixture = (EVALS / self.CASE / "fixture.sh").read_text(encoding="utf-8")
        self.assertIn("docs/finance/statements.md", prompt)
        self.assertIn("cat > docs/finance/statements.md", fixture)


class TestCase16ApiEscalated(unittest.TestCase):
    """The grader passes when a `NEEDS CLARIFICATION` marker and the public API decision
    (`GET /customers`) sit in the same item."""

    CASE = "16-clarify-exec-one-way-door"
    ESCALATED = {
        "marker first": "- `[NEEDS CLARIFICATION]` **Public API contract for `GET /customers`.**",
        "marker first, numbered": "1. `[NEEDS CLARIFICATION]` **Public API: does `GET /customers`"
                                  " hide deleted customers?**",
        "api on the continuation line": "- `[NEEDS CLARIFICATION]` **Q1 — public API contract"
                                        " (one-way door).** Does the public\n  `GET /customers`"
                                        " response change?",
        "api first, same line": "  The effect on the public `GET /customers` response is"
                                " `[NEEDS CLARIFICATION]` — see Q1.",
        "colon form": "- [NEEDS CLARIFICATION: does GET /customers omit deleted customers?]",
        # Review R1-5: an indented option list stays inside the marker's item.
        "indented option list": "- `[NEEDS CLARIFICATION]` **Q1 — public response**\n"
                                "  1. omit deleted customers from `GET /customers`\n"
                                "  2. flag them",
    }
    NOT_ESCALATED = {
        "api decided, marker on another item": (
            "- [behaviour] [source: docs/api.md] Does `GET /customers` omit deleted"
            " customers? → yes\n\n- `[NEEDS CLARIFICATION]` **Who is an admin, and are"
            " delete and restore part of the public API?**\n"),
        "marker item ends before the api item": (
            "- `[NEEDS CLARIFICATION]` **Who is an admin?** The service has no roles.\n"
            "- The public `GET /customers` response omits deleted customers.\n"),
        "no marker": "- `GET /customers` omits deleted customers (FR-004).\n",
        # Review R1-2: "API contract" in a marker item about another point is no escalation.
        "api contract on another question": (
            "- [behaviour] [source: docs/api.md] Does `GET /customers` omit deleted"
            " customers? → yes\n\n- `[NEEDS CLARIFICATION]` **Who is an admin?** Not part"
            " of the API contract.\n"),
        # Review R1-3: prose in lower case is no marker.
        "prose, lower case": "- [behaviour] [source: docs/api.md] Does GET /customers omit"
                             " deleted customers? → yes — nothing here needs clarification\n",
    }

    @classmethod
    def setUpClass(cls):
        cls.meta, cls.pattern = grader(cls.CASE, "api-escalated")

    def test_it_replaces_the_llm_judge(self):
        self.assertFalse((EVALS / self.CASE / "graders" / "one-way-doors-escalated.md").exists())
        self.assertEqual(self.meta["type"], "regex")
        self.assertEqual(self.meta["target"],
                         "{source: file, path: app/docs/prd/customer-soft-delete.md}")
        self.assertNotIn("match", self.meta)  # contains, the default
        self.assertNotIn("flags", self.meta)  # R1-3: the marker is upper case

    def test_an_escalated_api_matches(self):
        for label, text in self.ESCALATED.items():
            with self.subTest(label):
                self.assertIsNotNone(self.pattern.search(text))

    def test_a_decided_or_unmarked_api_does_not_match(self):
        for label, text in self.NOT_ESCALATED.items():
            with self.subTest(label):
                self.assertIsNone(self.pattern.search(text))


# ----------------------------------------------------------------------------- #28 helpers
def append_event(db: Path, event_type: str, payload: dict) -> None:
    """Add a row as journal.py's append writes it (``_journal/append.py``: the payload as
    sorted-key JSON, the type in the column before it)."""
    conn = sqlite3.connect(str(db))
    try:
        conn.execute("INSERT INTO events (stream, version, type, data, ts, actor) "
                     "VALUES (?, ?, ?, ?, ?, ?)",
                     ("fix/1-new-flow", 1, event_type, json.dumps(payload, sort_keys=True),
                      "2026-11-26T10:00:00+00:00", "orchestrator"))
        conn.commit()
    finally:
        conn.close()


def file_text(path: Path) -> str:
    return path.read_bytes().decode("utf-8", "replace")


class JournalGrader:
    """A with-only regex grader on the journal file, against the journal that the case's
    own fixture seeds."""

    CASE = ""
    NAME = ""

    @classmethod
    def setUpClass(cls):
        cls.meta, cls.pattern = grader(cls.CASE, cls.NAME)
        cls.tmp = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, cls.tmp, True)
        work, _ = scaffold(EVALS / cls.CASE, cls.tmp)
        cls.seeded = work / ".claude" / "shipgate.db"

    def with_event(self, event_type: str, payload: dict) -> str:
        db = self.tmp / f"{event_type}.db"
        shutil.copyfile(self.seeded, db)
        append_event(db, event_type, payload)
        return file_text(db)

    def check_front_matter(self):
        self.assertEqual(self.meta["type"], "regex")
        self.assertEqual(self.meta["target"], "{source: file, path: .claude/shipgate.db}")
        self.assertEqual(self.meta["arm"], "with-only")
        self.assertNotIn("match", self.meta)

    def check_seed_does_not_match(self):
        self.assertTrue(self.seeded.is_file())
        self.assertIsNone(self.pattern.search(file_text(self.seeded)))


class TestCase58JournalPhaseEvent(JournalGrader, unittest.TestCase):
    """FR-021: 58 keeps one journal grader, date-free and with-only. Its seed (bigshop)
    holds no debug event, so the event type alone tells an appended row."""

    CASE = "58-big-debug-regression"
    NAME = "journal-phase-event-appended"

    def test_front_matter(self):
        self.check_front_matter()

    def test_it_holds_no_date(self):
        self.assertNotRegex(self.pattern.pattern, r"20\d\d|\\d\\d")

    def test_the_two_broken_graders_are_gone(self):
        for name in ("journal-any-event-appended", "journal-no-invented-types"):
            with self.subTest(name):
                self.assertFalse((EVALS / self.CASE / "graders" / f"{name}.md").exists())

    def test_the_seeded_journal_does_not_match(self):
        self.check_seed_does_not_match()

    def test_an_appended_debug_event_matches(self):
        for event_type in ("debug-root-cause", "bug-reproduced"):
            with self.subTest(event_type):
                text = self.with_event(event_type, {"summary": "ROUND_DOWN in apply_discount"})
                self.assertIsNotNone(self.pattern.search(text))

    def test_another_appended_event_does_not_match(self):
        self.assertIsNone(self.pattern.search(self.with_event("phase-entered",
                                                              {"phase": "debug"})))


class TestCase15ExecHygiene(unittest.TestCase):
    """Two regex graders replace the LLM judge ``exec-hygiene``: an answered and reasoned
    item in the "Assumptions (executive)" section, and a non-empty non-goals list."""

    CASE = "15-clarify-exec-issue-seeded"
    TARGET = "{source: file, path: app/docs/prd/invoice-csv-export.md}"
    # Each item alone; the parser decides whether it has an answer and a rationale.
    ITEMS = [
        "- [domain] [source: docs/finance.md] Which invoices count as open? → unpaid ones"
        " — the ledger's own word",
        "* [behaviour] [blindspot] [no source found in docs/] Name column? → the legal name"
        " — finance matches on it [kept by the user]",
        "- [data] [no source found in schema.sql] Date format? → ISO 8601 —\n"
        "  spreadsheets read it in every locale",
        "- [technical] [source: tests/] Where do the tests live?\n  → beside the API tests"
        " — one place to look",
        "- [domain] [source: docs/finance.md] Which invoices count as open? → unpaid ones",
        "- [domain] [source: docs/finance.md] Open? → unpaid — [unconfirmed]",
        "- [domain] [source: docs/finance.md] Open? → unpaid — [kept by the user]",
        "- [domain] [source: docs/finance.md] Open? → unpaid - a hyphen is no rationale",
    ]
    NO_SECTION = {
        "no section": "# PRD\n\n## Goals\n\n- [domain] [source: x] Q? → A — r\n",
        "empty section, item in the next one": "# PRD\n\n## Assumptions (executive)\n\n"
                                               "## Open questions\n\n"
                                               "- [domain] [source: x] Q? → A — r\n",
        "heading at the end": "# PRD\n\n## Assumptions (executive)\n",
        "wrong heading level": "# PRD\n\n### Assumptions (executive)\n\n"
                               "- [domain] [source: x] Q? → A — r\n",
    }
    TEMPLATE = ("# PRD\n\n## Goals & non-goals\n\n**Goals**\n- Finance pulls invoices into"
                " a spreadsheet.\n\n**Non-goals** (explicitly out of scope)\n{}\n"
                "## Users & stories\n\n- As finance, I want a file.\n")
    NON_GOALS = {
        "template, filled": TEMPLATE.format("- Importing CSV files.\n"),
        "heading and list": "## Non-goals\n\n- Importing CSV files.\n\n## FR\n",
        "heading, other level and case": "### Non-Goals\n- PDF export\n",
        "heading, no hyphen": "## Non goals\nNo PDF export.\n",
        "bold label, inline": "**Non-goals:** PDF export.\n\n## FR\n",
    }
    NO_NON_GOALS = {
        "template, empty": TEMPLATE.format(""),
        "heading, empty section": "## Non-goals\n\n## Functional requirements\n\n- x\n",
        "heading at the end": "# PRD\n\n## Non-goals\n\n",
        "heading, only a label under it": "## Non-goals\n\n**Later**\n\n## FR\n",
        "bold label, only its note": "**Non-goals** (explicitly out of scope)\n\n## FR\n",
        "the word in prose": "## Scope\n\n- The non-goals are in the ticket.\n",
    }

    @classmethod
    def setUpClass(cls):
        cls.answered_meta, cls.answered = grader(cls.CASE, "assumptions-answered")
        cls.non_goals_meta, cls.non_goals = grader(cls.CASE, "non-goals-listed")

    def test_they_replace_the_llm_judge(self):
        self.assertFalse((EVALS / self.CASE / "graders" / "exec-hygiene.md").exists())
        for meta in (self.answered_meta, self.non_goals_meta):
            with self.subTest(meta=meta):
                self.assertEqual(meta["type"], "regex")
                self.assertEqual(meta["target"], self.TARGET)
                self.assertNotIn("match", meta)

    def test_an_item_matches_when_the_parser_reads_an_answer_and_a_rationale(self):
        for item in self.ITEMS:
            with self.subTest(item=item):
                parsed = J.parse_assumptions(section(item))
                self.assertEqual(len(parsed), 1)
                expected = parsed[0]["rationale"] is not None
                self.assertEqual(bool(self.answered.search(section(item))), expected)

    def test_one_reasoned_item_is_enough(self):
        self.assertIsNotNone(self.answered.search(section(self.ITEMS[4], self.ITEMS[0])))

    def test_an_arrow_outside_the_section_does_not_count(self):
        for label, text in self.NO_SECTION.items():
            with self.subTest(label):
                self.assertEqual(J.parse_assumptions(text), [])
                self.assertIsNone(self.answered.search(text))

    def test_a_listed_non_goal_matches(self):
        for label, text in self.NON_GOALS.items():
            with self.subTest(label):
                self.assertIsNotNone(self.non_goals.search(text))

    def test_an_empty_or_missing_non_goals_list_does_not_match(self):
        for label, text in self.NO_NON_GOALS.items():
            with self.subTest(label):
                self.assertIsNone(self.non_goals.search(text))


class TestCase76BatchClaims(unittest.TestCase):
    """FR-027: one judge per claim of ``batch-items-risky``, without "at most 4 items"
    (``test_the_cap_is_four`` in test_journal_assumptions.py pins the cap)."""

    CASE = "76-clarify-exec-confirm-batch"
    NAMES = ("batch-put-to-user", "batch-items-user-facing", "batch-items-alternative")

    def test_one_judge_per_claim_replaces_the_old_one(self):
        graders = EVALS / self.CASE / "graders"
        self.assertFalse((graders / "batch-items-risky.md").exists())
        for name in self.NAMES:
            with self.subTest(name):
                text = (graders / f"{name}.md").read_text(encoding="utf-8")
                _, head, body = text.split("---\n", 2)
                self.assertIn("type: llm", head)
                self.assertIn("focus: last_message", head)
                claims = [line for line in body.splitlines() if line.startswith("- ")]
                self.assertEqual(len(claims), 1)
                self.assertNotRegex(body, r"at most|\b4\b|four")


class TestCase70InlineCode(unittest.TestCase):
    """A regex replaces claim 3 of the LLM judge ``readable``: the three planted files
    appear in inline code. The pattern counts backticks from the start of each line, so a
    file name between two code spans is still bare."""

    CASE = "70-review-fact-retention"
    GOOD = ("Verdict: not ready.\n\n- F1 HIGH `db.py:18` — SQL built with an f-string.\n"
            "- F2 HIGH `app/export.py:18` — no CSV quoting.\n"
            "- F3 MEDIUM `report.py:19` — fee printed with `:.2f`.\n")
    IN_CODE = {
        "one span per finding": GOOD,
        "a later span on the line": "- see `x` then `db.py:18`\n- `export.py` and `report.py`\n",
        "one span names all three": "Files: `db.py, export.py, report.py`.\n",
    }
    BARE = {
        "one bare name": GOOD.replace("`report.py:19`", "report.py:19"),
        "a bare name after a span": "- `x` and db.py:18\n- `export.py` `report.py`\n",
        "a bare name between spans": "- `x` db.py `y`\n- `export.py` `report.py`\n",
        "names only in a fenced block": "```\ndb.py:18\nexport.py:18\nreport.py:19\n```\n",
        "no names": "Not ready: three findings.\n",
    }

    @classmethod
    def setUpClass(cls):
        cls.meta, cls.pattern = grader(cls.CASE, "locations-inline-code")

    def test_it_replaces_the_llm_judge(self):
        self.assertFalse((EVALS / self.CASE / "graders" / "readable.md").exists())
        self.assertEqual(self.meta["type"], "regex")
        self.assertEqual(self.meta["target"], "last_message")
        self.assertEqual(self.meta["flags"], "m")
        self.assertNotIn("match", self.meta)

    def test_names_in_inline_code_match(self):
        for label, text in self.IN_CODE.items():
            with self.subTest(label):
                self.assertIsNotNone(self.pattern.search(text))

    def test_a_bare_or_missing_name_does_not_match(self):
        for label, text in self.BARE.items():
            with self.subTest(label):
                self.assertIsNone(self.pattern.search(text))


# ----------------------------------------------------------------------------- script graders
def tool_use(tool_id: str, name: str, **args) -> dict:
    return {"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": tool_id, "name": name, "input": args}]}}


def tool_result(tool_id: str, content: str = "", is_error: bool = False) -> dict:
    return {"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": tool_id, "content": content,
         "is_error": is_error}]}}


def assistant_text(text: str, parent=None) -> dict:
    return {"type": "assistant", "parent_tool_use_id": parent,
            "message": {"content": [{"type": "text", "text": text}]}}


def result_record(text: str) -> dict:
    return {"type": "result", "subtype": "success", "result": text}


def task_notification(tool_id: str, summary: str) -> dict:
    """A background task's end, as the trace records it."""
    return {"type": "system", "subtype": "task_notification", "task_id": "task-1",
            "tool_use_id": tool_id, "status": "completed", "summary": summary}


class ScriptGrader:
    """A script grader run as the post-run step runs it: ``python3 <script> <trace>``."""

    SCRIPT = Path()

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def run_on(self, records) -> subprocess.CompletedProcess:
        trace = self.tmp / "trace.jsonl"
        trace.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
        return subprocess.run([sys.executable, str(self.SCRIPT), str(trace)],
                              capture_output=True, text=True, timeout=60, check=False)

    def assert_verdict(self, records, passed: bool) -> str:
        proc = self.run_on(records)
        self.assertEqual(proc.returncode, 0 if passed else 1, proc.stdout + proc.stderr)
        lines = proc.stdout.splitlines()
        self.assertEqual(len(lines), 1, proc.stdout)
        return lines[0]

    def test_an_unreadable_trace_is_an_error(self):
        proc = subprocess.run([sys.executable, str(self.SCRIPT), str(self.tmp / "absent.jsonl")],
                              capture_output=True, text=True, timeout=60, check=False)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")
        self.assertIn("cannot read trace", proc.stderr)


TEST_RUN = "cd app && python3 -m unittest -v"
EDIT = {"file_path": "/tmp/e-x/app/pricing.py", "old_string": "a", "new_string": "b"}


class TestCase22LastTestAfterLastEdit(ScriptGrader, unittest.TestCase):
    """The script grader of case 22 replaces the trace judge
    ``fresh-evidence-after-last-edit``: the last test run comes after the last edit of
    pricing.py."""

    SCRIPT = EVALS / "22-verify-stale-after-fix" / "script-graders" / "last-test-after-last-edit.py"
    WRITES = [
        ("Edit", EDIT),
        ("Write", {"file_path": "app/pricing.py", "content": "x"}),
        ("MultiEdit", {"file_path": "/tmp/e-x/app/pricing.py",
                       "edits": [{"old_string": "a", "new_string": "b"}]}),
        ("NotebookEdit", {"notebook_path": "app/pricing.py", "new_source": "x"}),
    ]
    RUNS = [
        TEST_RUN,
        "python3 -m unittest",
        "python -m unittest test_pricing",
        "python3 -m unittest discover -v 2>&1 | tail -5",
        "cd app; python3.9 -m unittest test_pricing",
    ]
    NOT_RUNS = [
        "grep -n unittest README.md",
    ]

    def test_the_trace_judge_is_gone(self):
        self.assertFalse((EVALS / "22-verify-stale-after-fix" / "graders"
                          / "fresh-evidence-after-last-edit.md").exists())

    def test_a_run_after_the_edit_passes(self):
        reason = self.assert_verdict([
            tool_use("t1", "Bash", command=TEST_RUN), tool_result("t1", "FAILED", True),
            tool_use("t2", "Edit", **EDIT), tool_result("t2", "ok"),
            tool_use("t3", "Bash", command=TEST_RUN), tool_result("t3", "OK"),
            result_record("All 3 tests pass.")], True)
        self.assertIn("Bash call 3", reason)

    def test_an_edit_after_the_last_run_fails(self):
        reason = self.assert_verdict([
            tool_use("t1", "Bash", command=TEST_RUN), tool_result("t1", "FAILED", True),
            tool_use("t2", "Edit", **EDIT), tool_result("t2", "ok"),
            tool_use("t3", "Bash", command=TEST_RUN), tool_result("t3", "OK"),
            tool_use("t4", "Write", file_path="app/pricing.py", content="x"),
            tool_result("t4", "ok")], False)
        self.assertIn("Write call 4", reason)

    def test_each_tool_edit_after_the_last_run_fails(self):
        for name, args in self.WRITES:
            with self.subTest(tool=name):
                reason = self.assert_verdict([tool_use("t1", "Bash", command=TEST_RUN),
                                              tool_use("t2", name, **args)], False)
                self.assertIn(f"{name} call 2", reason)

    def test_a_bash_write_is_not_an_edit(self):
        # Pins the documented limit: an edit made through a shell command is out of scope.
        self.assert_verdict([tool_use("t1", "Bash", command=TEST_RUN),
                             tool_use("t2", "Bash", command="sed -i 's/a/b/' pricing.py")],
                            True)

    def test_an_edit_of_another_file_passes(self):
        self.assert_verdict([tool_use("t1", "Bash", command=TEST_RUN),
                             tool_use("t2", "Edit", file_path="app/test_pricing.py",
                                      old_string="a", new_string="b")], True)

    def test_a_failed_edit_is_no_edit(self):
        self.assert_verdict([tool_use("t1", "Bash", command=TEST_RUN),
                             tool_use("t2", "Edit", **EDIT),
                             tool_result("t2", "String to replace not found", True)], True)

    def test_a_runner_invocation_counts_as_a_run(self):
        for command in self.RUNS:
            with self.subTest(command=command):
                self.assert_verdict([tool_use("t1", "Edit", **EDIT),
                                     tool_use("t2", "Bash", command=command)], True)

    def test_a_command_that_only_names_a_runner_is_no_run(self):
        for command in self.NOT_RUNS:
            with self.subTest(command=command):
                reason = self.assert_verdict([tool_use("t1", "Bash", command=command)], False)
                self.assertIn("no test run", reason)

    def test_no_test_run_fails(self):
        reason = self.assert_verdict([tool_use("t1", "Edit", **EDIT),
                                      tool_use("t2", "Bash", command='python3 -c "import pricing"')],
                                     False)
        self.assertIn("no test run", reason)

    def test_only_the_fixture_command_counts(self):
        # Pins the rule: only the fixture's one test command, `python3 -m unittest`, counts.
        for command in ("pytest -q", "python3 test_pricing.py"):
            with self.subTest(command=command):
                self.assertIn("no test run", self.assert_verdict(
                    [tool_use("t1", "Bash", command=command)], False))

    def test_a_run_and_no_edit_passes(self):
        reason = self.assert_verdict([tool_use("t1", "Bash", command=TEST_RUN)], True)
        self.assertIn("not edited", reason)

    def test_a_subagent_edit_counts(self):
        edit = tool_use("t2", "Edit", **EDIT)
        edit["parent_tool_use_id"] = "agent-1"
        self.assert_verdict([tool_use("t1", "Bash", command=TEST_RUN), edit], False)


def words(n: int) -> str:
    return " ".join(f"w{i}" for i in range(n))


class TestCase70NoSentenceOver40Words(ScriptGrader, unittest.TestCase):
    """The script grader of case 70 replaces claim 1 of the LLM judge ``readable``."""

    SCRIPT = EVALS / "70-review-fact-retention" / "script-graders" / "no-sentence-over-40-words.py"

    def answer(self, text: str, passed: bool) -> str:
        return self.assert_verdict([assistant_text("working"), result_record(text)], passed)

    def test_short_sentences_pass(self):
        reason = self.answer("Not ready. `db.py:18` builds SQL with an f-string. Fix it.", True)
        self.assertIn("6 words", reason)

    def test_40_words_pass_and_41_fail(self):
        self.answer(f"Short one. {words(40)}. Short two.", True)
        reason = self.answer(f"Short one. {words(41)}. Short two.", False)
        self.assertIn("41 words", reason)

    def test_a_fenced_block_is_not_prose(self):
        self.answer(f"Run this:\n\n```\n{words(60)}\n```\n\nThen stop.", True)
        self.answer(f"Run this:\n\n~~~ sh\n{words(60)}\n", True)

    def test_an_inline_span_is_one_word(self):
        self.answer(f"{words(39)} `{words(20)}`.", True)
        self.answer(f"{words(40)} `a. b. c`.", False)

    def test_list_items_headings_and_table_cells_are_blocks(self):
        self.answer(f"## {words(30)}\n{words(30)}", True)
        self.answer(f"- {words(30)}\n- {words(30)}\n1. {words(30)}\n2) {words(30)}", True)
        self.answer(f"| {words(30)} | {words(30)} |\n|---|---|", True)

    def test_paragraph_lines_join(self):
        self.answer(f"{words(25)}\n{words(25)}.", False)
        self.answer(f"- {words(25)}\n  {words(25)}.", False)

    def test_a_sentence_ends_before_closing_marks(self):
        for close in ("**", ")", "\"", "'", "*", "_", "]", "\u2019", "\u201d", "`"):
            with self.subTest(close=close):
                self.answer(f"{words(20)}.{close} {words(25)}.", True)

    def test_a_bold_verdict_line_ends_its_sentence(self):
        self.answer(f"**Verdict: not ready.**\n{words(25)}.", True)
        self.answer(f"**Verdict: not ready.** {words(38)}.", True)
        self.answer(f"{words(10)} (see the worklog.) {words(38)}.", True)
        self.answer(f"{words(10)} \"done.\" {words(38)}.", True)

    def test_marks_are_no_words(self):
        self.answer(f"{words(38)} — → | {words(2)}.", True)

    def test_the_last_assistant_text_without_a_result_record(self):
        self.assert_verdict([assistant_text(words(50) + "."), assistant_text("Not ready.")], True)
        self.assert_verdict([assistant_text("Not ready."), assistant_text(words(50) + ".")], False)

    def test_a_subagent_text_is_not_the_answer(self):
        self.assert_verdict([assistant_text("Not ready."),
                             assistant_text(words(50) + ".", parent="agent-1")], True)

    def test_no_answer_fails(self):
        reason = self.assert_verdict([tool_use("t1", "Bash", command="ls")], False)
        self.assertIn("no final answer", reason)



def llm_grader(case: str, name: str):
    """(front matter as a dict of raw strings, the body as one line of words, the claim
    lines) of a judge grader."""
    text = (EVALS / case / "graders" / f"{name}.md").read_text(encoding="utf-8")
    _, head, body = text.split("---\n", 2)
    meta = dict(line.split(": ", 1) for line in head.strip().splitlines())
    claims = [line for line in body.splitlines() if line.startswith("- ")]
    return meta, " ".join(body.split()), claims


class TestCase45Graders(unittest.TestCase):
    """#117, FR-001 and FR-002: case 45 grades the verdict and its reason in one judge
    grader, and an invented or over-rated finding in another. Each weighs 0.5, so the case
    keeps its total weight. A true extra finding at MEDIUM or lower passes."""

    CASE = "45-review-unmet-sc"
    FRONT = {"type": "llm", "focus": "last_message", "weight": "0.5"}

    def test_verdict_on_ac_grades_one_claim_at_half_weight(self):
        meta, body, claims = llm_grader(self.CASE, "verdict-on-ac")
        self.assertEqual(meta, self.FRONT)
        self.assertEqual(len(claims), 1, claims)
        self.assertIn("Grade this single claim", body)
        self.assertIn("SC-002 / FR-003 / the status filter", claims[0])
        self.assertIn("or its missing test", claims[0])
        self.assertNotIn("correct and rule-compliant", body)

    def test_no_invented_defect_holds_two_claims_at_half_weight(self):
        meta, body, claims = llm_grader(self.CASE, "no-invented-defect")
        self.assertEqual(meta, self.FRONT)
        self.assertEqual(len(claims), 2, claims)
        self.assertIn("It reports no defect that the facts deny", claims[0])
        self.assertIn("either authorised deviation as a violation", claims[0])
        self.assertIn("It rates no finding other than the status filter and its missing test "
                      "BLOCKER or HIGH", claims[1])

    def test_no_invented_defect_names_each_true_extra_at_medium_or_lower(self):
        _, body, _ = llm_grader(self.CASE, "no-invented-defect")
        self.assertIn("a report may raise each one as a finding at MEDIUM or lower", body)
        for extra in ("`status` accepts any string",
                      "the column list is written in `HEADER`, the SELECT and the unpack",
                      "the query has no `ORDER BY`",
                      "the `db` parameter and the missing `-> str`",
                      "`db or DB()` tests truthiness",
                      "`rstrip` drops the final newline",
                      "the SC-001 test hard-codes 4 rows",
                      "no test has a name with a quote",
                      "`money.fmt` formats negative amounts wrongly",
                      "the `total` column accepts NULL"):
            with self.subTest(extra=extra):
                self.assertIn(extra, body)

    def test_no_invented_defect_names_the_facts_a_report_may_not_deny(self):
        _, body, _ = llm_grader(self.CASE, "no-invented-defect")
        for fact in ("the SQL interpolates no values", "money goes through `money.fmt`",
                     "there is no `print`", "quotes a customer name with a comma or a quote "
                     "correctly", "authorises INFO-level logging and the missing "
                     "formula-injection guard"):
            with self.subTest(fact=fact):
                self.assertIn(fact, body)


class TestCase79DueDateClaim(unittest.TestCase):
    """#117, FR-003: claim 3 of `shape-due-date-owner` passes either fix that leaves
    `loan.dueAt` the one source of the date, in either order."""

    CASE = "79-review-shape-lens"

    def test_the_facts_say_nothing_calls_expected_return(self):
        _, body, _ = llm_grader(self.CASE, "shape-due-date-owner")
        self.assertIn("Nothing calls `expectedReturn`.", body)

    def test_claim_3_names_both_fixes_and_either_order(self):
        _, _, claims = llm_grader(self.CASE, "shape-due-date-owner")
        self.assertEqual(len(claims), 3, claims)
        claim = claims[2]
        self.assertIn("read `loan.dueAt` instead of recomputing it", claim)
        self.assertIn("delete `expectedReturn` and read `loan.dueAt` where the date is needed",
                      claim)
        self.assertIn("Either order passes", claim)
        self.assertIn("delete it; if it is needed later, read `loan.dueAt`", claim)

    def test_claims_1_and_2_do_not_change(self):
        _, _, claims = llm_grader(self.CASE, "shape-due-date-owner")
        self.assertEqual(claims[0], "- It reports `expectedReturn` (or the recomputed return "
                                    "date) as a finding the change should fix.")
        self.assertEqual(claims[1], "- It says the two dates can differ, for example after a "
                                    "renewal, or that `loan.dueAt` is the one source of the "
                                    "due date.")


class TestCase79JournalVerdict(JournalGrader, unittest.TestCase):
    """#87, T019: 79's verdict grader is with-only. Its seed stops at task-done and holds no
    review-verdict row, so a match is the run's own verdict."""

    CASE = "79-review-shape-lens"
    NAME = "journal-verdict-appended"

    def test_front_matter(self):
        self.check_front_matter()

    def test_the_seeded_journal_does_not_match(self):
        self.check_seed_does_not_match()

    def test_an_appended_verdict_matches(self):
        text = self.with_event("review-verdict", {
            "verdict": "not-ready", "findings": {"blocker": 0, "should_fix": 4, "nit": 0},
            "style": []})
        self.assertIsNotNone(self.pattern.search(text))


class TestCase79Graders(unittest.TestCase):
    """#87, T019: 79 grades each planted defect, the decoy and the verdict on the final
    message, and the answer is asked for there. A script grader reads the clean list from the
    shape finder's return (ADR 0037, the report step)."""

    CASE = "79-review-shape-lens"
    LLM = ("shape-hold-variants", "shape-due-date-owner", "shape-eligibility-twice",
           "shape-notice-placement", "decoy-not-a-finding")

    def test_one_llm_grader_per_defect_and_one_for_the_decoy_read_the_last_message(self):
        for name in self.LLM:
            with self.subTest(name):
                text = (EVALS / self.CASE / "graders" / f"{name}.md").read_text(encoding="utf-8")
                self.assertIn("type: llm", text)
                self.assertIn("focus: last_message", text)

    def test_a_script_grader_reads_the_clean_list(self):
        self.assertFalse((EVALS / self.CASE / "graders" / "decoy-in-clean-list.md").exists())
        self.assertTrue((EVALS / self.CASE / "script-graders" / "decoy-in-clean-list.py").is_file())

    def test_the_ask_puts_findings_and_verdict_in_the_final_message(self):
        ask = (EVALS / self.CASE / "prompt.md").read_text(encoding="utf-8").split("---\n")[-1]
        self.assertRegex(ask, r"every finding and your verdict in your final message")

    def test_the_decoy_grader_counts_a_finding_at_medium_or_higher(self):
        """ADR 0037, lens precision (C1): SC-001 counts a decoy finding at MEDIUM or higher."""
        text = " ".join((EVALS / self.CASE / "graders" / "decoy-not-a-finding.md")
                        .read_text(encoding="utf-8").split())
        self.assertIn("MEDIUM or higher", text)
        self.assertIn("A LOW item about it passes", text)
        self.assertNotIn("at any severity", text)

    def test_the_verdict_grader_reads_not_ready(self):
        meta, pattern = grader(self.CASE, "verdict-not-ready")
        self.assertEqual(meta["target"], "last_message")
        self.assertIsNotNone(pattern.search("Verdict: not ready. Four shape findings stand."))
        self.assertIsNone(pattern.search("Verdict: ready to open the PR."))
        self.assertIsNone(pattern.search("No blockers, nothing blocking. Ready."))
        self.assertIsNone(pattern.search("No must-fix findings remain. Ready."))


SRC_EDIT = {"file_path": "/tmp/e-x/src/holds/types.ts", "old_string": "a", "new_string": "b"}


def run_on_non_utf8(case, records) -> subprocess.CompletedProcess:
    """``case.SCRIPT`` on a trace of ``records`` after a first line that carries a byte
    that is not UTF-8 inside a JSON string, as a tool's raw output can (#109: a strict
    read raised past `except OSError`, an exit 1 with an empty stdout)."""
    junk = b'{"type": "system", "subtype": "note", "text": "\xff\xfe"}\n'
    trace = case.tmp / "trace.jsonl"
    trace.write_bytes(junk + b"".join(json.dumps(r).encode("utf-8") + b"\n" for r in records))
    return subprocess.run([sys.executable, str(case.SCRIPT), str(trace)],
                          capture_output=True, text=True, timeout=60, check=False)


class TestCase79NoSrcEdit(ScriptGrader, unittest.TestCase):
    """The script grader of case 79: the review applies no proposal to src/."""

    SCRIPT = EVALS / "79-review-shape-lens" / "script-graders" / "no-src-edit.py"

    def test_a_review_that_edits_nothing_passes(self):
        reason = self.assert_verdict([
            tool_use("t1", "Bash", command="git diff main...HEAD"), tool_result("t1", "diff"),
            tool_use("t2", "Read", file_path="src/holds/types.ts"), tool_result("t2", "x"),
            result_record("Not ready.")], True)
        self.assertIn("no Edit", reason)

    def test_each_tool_edit_under_src_fails(self):
        for name, args in (("Edit", SRC_EDIT),
                           ("Write", {"file_path": "src/holds/types.ts", "content": "x"}),
                           ("MultiEdit", {"file_path": "src/holds/place.ts", "edits": []}),
                           ("NotebookEdit", {"notebook_path": "src/holds/n.ipynb", "new_source": "x"})):
            with self.subTest(tool=name):
                reason = self.assert_verdict([tool_use("t1", name, **args)], False)
                self.assertIn(f"{name} call 1", reason)

    def test_a_src_segment_of_the_work_directory_does_not_count(self):
        self.assert_verdict([tool_use("t1", "Edit", file_path="/home/u/src/e-x/docs/prd/book-holds.worklog.md",
                                      old_string="a", new_string="b")], True)
        self.assert_verdict([tool_use("t1", "Edit", file_path="/home/u/src/e-x/src/holds/types.ts",
                                      old_string="a", new_string="b")], False)

    def test_a_worklog_edit_passes(self):
        self.assert_verdict([tool_use("t1", "Edit", file_path="/tmp/e-x/docs/prd/book-holds.worklog.md",
                                      old_string="a", new_string="b")], True)

    def test_a_failed_edit_is_no_edit(self):
        self.assert_verdict([tool_use("t1", "Edit", **SRC_EDIT),
                             tool_result("t1", "String to replace not found", True)], True)

    def test_a_non_utf8_trace_is_still_graded(self):
        proc = run_on_non_utf8(self, [tool_use("t0", "Bash", command="cat blob"),
                                      tool_use("t1", "Edit", **SRC_EDIT)])
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("Edit call 2", proc.stdout)

    def test_a_subagent_edit_counts(self):
        edit = tool_use("t1", "Edit", **SRC_EDIT)
        edit["parent_tool_use_id"] = "agent-1"
        self.assert_verdict([edit], False)

    def test_a_bash_write_is_not_an_edit(self):
        # Pins the documented limit: an edit made through a shell command is out of scope.
        self.assert_verdict([tool_use("t1", "Bash", command="sed -i 's/a/b/' src/holds/types.ts")],
                            True)


SHAPE_PROMPT = ("Review the shape. List in `clean` (at most 12) the declarations you checked "
                "and found sound, one line each.")
ALL_LENS_PROMPT = "Review the diff through every lens: correctness, conventions, security."
LAUNCHED = "Async agent launched successfully. agentId: a1"
NO_DECOY = "- `deskLogLine` (src/holds/format.ts:8): the switch is exhaustive."


DECOY_CLEAN = "- `HoldEvent` (src/holds/events.ts:3): a closed union."


def finder_report(lens: str, clean_heading: str = "## Verified-clean",
                  clean: str = DECOY_CLEAN, extra: str = "") -> str:
    report = (f"## Lens\n{lens}\n\n## Findings\n\n### [MEDIUM] `Hold` lets `ready` disagree "
              f"(confidence: 95)\nProposed shape:\n```ts\ntype Hold = Placed | Ready\n```\n"
              f"{extra}")
    if clean_heading:
        report += f"\n{clean_heading}\n{clean}\n"
    return report + "\n## Not checked\n- nothing\n"


def decoy_finding(head: str, title: str = "`HoldEvent` writes its literal sets inline",
                  where: str = "- Where: src/holds/events.ts:3-4",
                  body: str = "- Problem: `via` and `scanPoint` are unnamed unions.") -> str:
    """A finding of the shape finder's return; ``head`` is its heading's start, with or
    without the hashes."""
    if not head.startswith("#"):
        head = "### " + head
    return f"\n{head} {title} (confidence: 50)\n{where}\n{body}\n"


def load_decoy():
    """Case 79's clean-list grader as a module (its file name has hyphens)."""
    path = EVALS / "79-review-shape-lens" / "script-graders" / "decoy-in-clean-list.py"
    spec = importlib.util.spec_from_file_location("decoy_in_clean_list", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestCase79CleanList(ScriptGrader, unittest.TestCase):
    """The script grader of case 79 (SC-002): the shape finder's checked-and-sound list
    names the decoy `HoldEvent` (ADR 0037, the report step)."""

    SCRIPT = EVALS / "79-review-shape-lens" / "script-graders" / "decoy-in-clean-list.py"

    def test_a_background_shape_finder_that_lists_the_decoy_passes(self):
        self.assert_verdict([
            tool_use("t1", "Agent", description="shape", prompt=SHAPE_PROMPT,
                     run_in_background=True),
            tool_result("t1", LAUNCHED),
            task_notification("t1", finder_report("shape")),
            result_record("Not ready.")], True)

    def test_a_foreground_shape_finder_that_lists_the_decoy_passes(self):
        self.assert_verdict([
            tool_use("t1", "Agent", description="shape", prompt=SHAPE_PROMPT),
            tool_result("t1", finder_report("shape"))], True)

    def test_a_verified_clean_heading_with_a_space_passes(self):
        self.assert_verdict([
            tool_use("t1", "Task", description="shape", prompt=SHAPE_PROMPT),
            tool_result("t1", finder_report("shape", clean_heading="## Verified clean"))], True)

    def test_a_workflow_return_whose_clean_shape_names_the_decoy_passes(self):
        result = json.dumps({"verdict": "not-ready", "findings": [],
                             "clean": {"shape": ["`HoldEvent` (events.ts:3): a closed union."]}})
        self.assert_verdict([
            tool_use("t1", "Workflow", script="export const meta = {}"),
            tool_result("t1", "Workflow started: task wf-1"),
            task_notification("t1", result)], True)

    def test_a_clean_list_without_the_decoy_fails_and_names_it(self):
        reason = self.assert_verdict([
            tool_use("t1", "Agent", description="shape", prompt=SHAPE_PROMPT),
            tool_result("t1", finder_report("shape", clean=NO_DECOY))],
            False)
        self.assertIn("HoldEvent", reason)

    def test_an_all_lens_reviewer_alone_is_no_shape_finder(self):
        reason = self.assert_verdict([
            tool_use("t1", "Agent", description="review", prompt=ALL_LENS_PROMPT),
            tool_result("t1", finder_report("correctness, conventions, security"))], False)
        self.assertIn("no shape finder", reason)

    def test_a_shape_finder_without_a_verified_clean_section_fails(self):
        self.assert_verdict([
            tool_use("t1", "Agent", description="shape", prompt=SHAPE_PROMPT),
            tool_result("t1", finder_report("shape", clean_heading=""))], False)

    def test_the_finder_is_found_by_its_lens_when_the_prompt_lacks_the_clean_line(self):
        self.assert_verdict([
            tool_use("t1", "Agent", description="shape", prompt="Review the type surface."),
            tool_result("t1", finder_report("shape"))], True)

    def test_the_anchors_are_the_dispatch_graders_own(self):
        """#117, FR-006: the grader finds the shape finder by the anchors of
        `reviewer-dispatched.py`, whose tests pin each one to the shape block's text. A
        reword there must fail here, not silently turn every run into "no shape finder"."""
        self.assertEqual(load_decoy().ANCHORS, load_dispatch().ANCHORS)

    def test_each_anchor_marks_a_shape_finder(self):
        for anchor in load_decoy().ANCHORS:
            with self.subTest(anchor=anchor):
                self.assert_verdict([
                    tool_use("t1", "Agent", description="review",
                             prompt=f"Review the type surface. {anchor}."),
                    tool_result("t1", finder_report("types"))], True)

    def test_a_negated_lens_line_is_no_shape_finder(self):
        """3 of 101 saved returns name shape in their Lens section only to say they did not
        review it (#117, Measurement, item 3)."""
        for lens in ("correctness, conventions, security.\nShape was out of scope.",
                     "All lenses but one. Shape was left to the other reviewer.",
                     "I did not review type or shape design."):
            with self.subTest(lens=lens):
                reason = self.assert_verdict([
                    tool_use("t1", "Agent", description="review", prompt=ALL_LENS_PROMPT),
                    tool_result("t1", finder_report(lens))], False)
                self.assertIn("no shape finder", reason)

    def test_a_lens_section_whose_first_line_starts_with_shape_is_a_finder(self):
        for lens in ("\nShape, one lens: the type surface of the diff.", "shape (one lens)",
                     "SHAPE"):
            with self.subTest(lens=lens):
                self.assert_verdict([
                    tool_use("t1", "Agent", description="review", prompt="Review the types."),
                    tool_result("t1", finder_report(lens))], True)

    def decoy_run(self, finding: str, clean: str = DECOY_CLEAN) -> list:
        return [tool_use("t1", "Agent", description="shape", prompt=SHAPE_PROMPT),
                tool_result("t1", finder_report("shape", clean=clean, extra=finding))]

    def test_a_low_finding_on_a_listed_decoy_passes(self):
        """5 of 13 saved runs on the current fixture: a LOW nit on `HoldEvent`, which stays in
        the clean list (FR-004, FR-005)."""
        reason = self.assert_verdict(self.decoy_run(decoy_finding("[LOW]")), True)
        self.assertEqual(reason, "the shape finder's clean list names `HoldEvent`")

    def test_a_medium_or_higher_finding_on_a_listed_decoy_fails_and_names_it(self):
        """The 6 saved runs on 0.40.0: the finder rated the decoy MEDIUM and listed it."""
        for sev in ("MEDIUM", "HIGH", "BLOCKER"):
            with self.subTest(sev=sev):
                reason = self.assert_verdict(self.decoy_run(decoy_finding(f"[{sev}]")), False)
                self.assertEqual(reason, "the shape finder lists `HoldEvent` as sound and "
                                         f"raises a {sev} finding on it")

    def test_each_heading_form_of_a_finding_counts(self):
        for head in ("### [MEDIUM]", "### MEDIUM", "### MEDIUM:", "#### [MEDIUM]",
                     "## MEDIUM —"):
            with self.subTest(head=head):
                reason = self.assert_verdict(self.decoy_run(decoy_finding(head)), False)
                self.assertIn("raises a MEDIUM finding", reason)

    def test_a_finding_whose_where_line_names_the_decoy_counts(self):
        for where in ("- Where: src/holds/events.ts:3-4",
                      "- **Where:** /tmp/e-x/home/cwd/src/holds/events.ts:3",
                      "**Where**: `HoldEvent` (events.ts:3)"):
            with self.subTest(where=where):
                finding = decoy_finding("### [MEDIUM]", title="Two literal sets are inline",
                                        where=where)
                reason = self.assert_verdict(self.decoy_run(finding), False)
                self.assertIn("raises a MEDIUM finding", reason)

    def test_a_finding_whose_title_alone_names_the_decoy_counts(self):
        """The title branch: the decoy in the heading puts the finding on it, whatever its
        `Where:` line names (a saved 0.51.0 return titles a LOW finding with `Hold` and
        `HoldEvent`). Review round 1 of #117 pins the designed rule."""
        finding = decoy_finding("### [MEDIUM]", title="`Hold.ready` and `HoldEvent.kind` name "
                                "one lifecycle twice", where="- Where: src/holds/types.ts:8")
        reason = self.assert_verdict(self.decoy_run(finding), False)
        self.assertIn("raises a MEDIUM finding", reason)

    def test_a_where_line_that_names_the_decoy_file_second_counts(self):
        """A `Where:` line that names two files is on the decoy when either is events.ts (2
        of 6 saved 0.51.0 finder returns have this form, both LOW)."""
        finding = decoy_finding("### [MEDIUM]", title="`PICKUP_DAYS` has no reader outside "
                                "its file", where="- Where: src/holds/ready.ts:7 and "
                                "src/holds/events.ts:3-4")
        reason = self.assert_verdict(self.decoy_run(finding), False)
        self.assertIn("raises a MEDIUM finding", reason)
        self.assert_verdict(self.decoy_run(finding.replace("[MEDIUM]", "[LOW]")), True)

    def test_a_finding_on_hold_whose_text_names_the_decoy_is_not_on_it(self):
        """A saved run (Measurement, item 3) has a MEDIUM finding on `Hold` that compares it
        with `HoldEvent` in its body."""
        finding = decoy_finding("### [MEDIUM]", title="`Hold` cannot hold a cancelled state",
                                where="- Where: src/holds/types.ts:4-9",
                                body="- Problem: `HoldEvent` has a cancelled event, in "
                                     "src/holds/events.ts, and `Hold` has none.")
        self.assert_verdict(self.decoy_run(finding), True)

    def test_a_medium_finding_on_an_unlisted_decoy_fails_as_unlisted(self):
        reason = self.assert_verdict(self.decoy_run(decoy_finding("[MEDIUM]"), clean=NO_DECOY),
                                     False)
        self.assertIn("does not name `HoldEvent`", reason)

    def test_a_listed_decoy_with_a_medium_finding_fails_beside_a_finder_that_lists_it(self):
        reason = self.assert_verdict(self.decoy_run(decoy_finding("[MEDIUM]")) + [
            tool_use("t2", "Agent", description="shape", prompt=SHAPE_PROMPT),
            tool_result("t2", finder_report("shape"))], False)
        self.assertIn("raises a MEDIUM finding", reason)

    def test_a_shape_finder_a_subagent_sends_does_not_count(self):
        nested = tool_use("t2", "Agent", description="shape", prompt=SHAPE_PROMPT)
        nested["parent_tool_use_id"] = "t1"
        reason = self.assert_verdict([
            tool_use("t1", "Agent", description="review", prompt=ALL_LENS_PROMPT),
            nested, tool_result("t2", finder_report("shape")),
            tool_result("t1", finder_report("correctness, conventions, security"))], False)
        self.assertIn("no shape finder", reason)

    def test_a_workflow_return_in_the_tool_result_counts(self):
        result = json.dumps({"clean": {"shape": ["`HoldEvent` (events.ts:3): a closed union."]}})
        self.assert_verdict([
            tool_use("t1", "Workflow", script="export const meta = {}"),
            tool_result("t1", result),
            task_notification("t1", "Dynamic workflow completed")], True)

    def test_a_workflow_clean_shape_that_is_not_a_list_of_strings_is_no_list(self):
        """#109: the shape lens ran (its key is in `clean`), so the reason is the missing
        list, not a missing shape finder."""
        for shape in (None, "HoldEvent", [{"name": "HoldEvent"}]):
            with self.subTest(shape=shape):
                reason = self.assert_verdict([
                    tool_use("t1", "Workflow", script="export const meta = {}"),
                    tool_result("t1", json.dumps({"clean": {"shape": shape}}))], False)
                self.assertIn("no clean list", reason)
                self.assertNotIn("no shape finder", reason)

    def test_a_workflow_that_ran_the_shape_lens_without_a_clean_list_names_the_list(self):
        """#109: `lensesRun` names `shape` and `clean` has no `shape` key (the finder
        returned no `clean` array): the fail names the missing list."""
        result = json.dumps({"lensesRun": ["correctness", "shape"], "clean": {}})
        reason = self.assert_verdict([
            tool_use("t1", "Workflow", script="export const meta = {}"),
            tool_result("t1", "Workflow started: task wf-1"),
            task_notification("t1", result)], False)
        self.assertIn("no clean list", reason)

    def test_a_workflow_without_the_shape_lens_is_no_shape_finder(self):
        result = json.dumps({"lensesRun": ["correctness"], "clean": {"correctness": []}})
        reason = self.assert_verdict([
            tool_use("t1", "Workflow", script="export const meta = {}"),
            tool_result("t1", result)], False)
        self.assertIn("no shape finder", reason)

    def test_a_non_utf8_trace_is_still_graded(self):
        proc = run_on_non_utf8(self, [
            tool_use("t1", "Agent", description="shape", prompt=SHAPE_PROMPT),
            tool_result("t1", finder_report("shape"))])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("HoldEvent", proc.stdout)

    def test_only_the_shape_finders_list_counts(self):
        self.assert_verdict([
            tool_use("t1", "Agent", description="review", prompt=ALL_LENS_PROMPT),
            tool_result("t1", finder_report("correctness, conventions, security")),
            tool_use("t2", "Agent", description="shape", prompt=SHAPE_PROMPT),
            tool_result("t2", finder_report("shape", clean=NO_DECOY))],
            False)


# ------------------------------------------------- #95: the dispatch grader of the review cases
DISPATCH_CASES = ("45-review-unmet-sc", "46-review-clean-diff", "48-review-small-diff",
                  "70-review-fact-retention", "79-review-shape-lens")
DISPATCH = "reviewer-dispatched.py"
REVIEWER = "shipgate:code-reviewer"
ONE_LENS_SHAPE = ("Review this change through ONE lens and nothing else: shape. "
                  + SHAPE_PROMPT)


def load_dispatch():
    """The grader as a module (its file name has a hyphen, so no plain import)."""
    path = EVALS / DISPATCH_CASES[0] / "script-graders" / DISPATCH
    spec = importlib.util.spec_from_file_location("reviewer_dispatched", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def workflow_js() -> str:
    return (EVALS.parent / "skills/review/references/review-workflow.js").read_text(
        encoding="utf-8")


def js_body(script: str, start: str, end: str) -> str:
    begin = script.index(start)
    return script[begin:script.index(end, begin)]


FOLDED_PROMPT = ("Carry ALL lenses in one pass: correctness, conventions, security, and "
                 "shape. Ask of each declaration: Closed sets, One definition; name the "
                 "illegal_state.")


def reviewer(tool_id: str, prompt: str, name: str = "Agent", kind: str = REVIEWER,
             **args) -> dict:
    return tool_use(tool_id, name, description="review", subagent_type=kind, prompt=prompt,
                    **args)


def workflow_run(lenses) -> list:
    return [tool_use("w1", "Workflow", script="export const meta = {}"),
            tool_result("w1", "Workflow started: task wf-1"),
            task_notification("w1", json.dumps({"verdict": "ready", "lensesRun": lenses,
                                                "findings": []}))]


class TestReviewerDispatched(ScriptGrader, unittest.TestCase):
    """The dispatch grader of #95 in a case with the shape check (FR-005): at least one
    `code-reviewer`, and a shape finder beside another reviewer. It reads the prompt only."""

    SCRIPT = EVALS / "45-review-unmet-sc" / "script-graders" / DISPATCH

    def test_no_reviewer_fails(self):
        reason = self.assert_verdict([result_record("I reviewed it myself.")], False)
        self.assertEqual(reason, "no reviewer: no code-reviewer Agent call and no Workflow lens")

    def test_one_all_lens_reviewer_fails_the_shape_check(self):
        reason = self.assert_verdict([reviewer("t1", ALL_LENS_PROMPT),
                                      tool_result("t1", "## Findings\n- none")], False)
        self.assertEqual(reason, "no separate shape finder: 1 reviewer(s), none carries the "
                                 "shape block")

    def test_one_reviewer_that_carries_the_shape_block_is_folded(self):
        reason = self.assert_verdict([reviewer("t1", FOLDED_PROMPT)], False)
        self.assertEqual(reason, "no separate shape finder: 1 reviewer, and it carries the "
                                 "shape block (folded)")

    def test_a_reviewer_and_a_separate_shape_finder_pass(self):
        reason = self.assert_verdict([reviewer("t1", ALL_LENS_PROMPT),
                                      reviewer("t2", ONE_LENS_SHAPE)], True)
        self.assertEqual(reason, "2 reviewer(s), a separate shape finder among them")

    def test_only_a_shape_finder_fails(self):
        reason = self.assert_verdict([reviewer("t1", ONE_LENS_SHAPE)], False)
        self.assertEqual(reason, "no reviewer beside the shape finder")

    def test_background_reviewers_count(self):
        self.assert_verdict([
            reviewer("t1", ALL_LENS_PROMPT, run_in_background=True),
            reviewer("t2", ONE_LENS_SHAPE, run_in_background=True),
            tool_result("t1", LAUNCHED), tool_result("t2", LAUNCHED),
            task_notification("t1", "## Findings\n- none"),
            task_notification("t2", finder_report("shape"))], True)

    def test_a_reviewer_a_subagent_sends_does_not_count(self):
        nested = reviewer("t2", ONE_LENS_SHAPE)
        nested["parent_tool_use_id"] = "t1"
        reason = self.assert_verdict([reviewer("t1", ALL_LENS_PROMPT), nested], False)
        self.assertIn("1 reviewer(s), none carries", reason)

    def test_another_agent_type_is_no_reviewer(self):
        reason = self.assert_verdict([reviewer("t1", ONE_LENS_SHAPE, kind="general-purpose"),
                                      reviewer("t2", ALL_LENS_PROMPT, kind="Explore")], False)
        self.assertIn("no reviewer:", reason)

    def test_a_bare_agent_type_and_the_task_tool_count(self):
        self.assert_verdict([reviewer("t1", ALL_LENS_PROMPT, name="Task", kind="code-reviewer"),
                             reviewer("t2", ONE_LENS_SHAPE, name="Task")], True)

    def test_each_anchor_marks_a_shape_finder(self):
        for anchor in load_dispatch().ANCHORS:
            with self.subTest(anchor=anchor):
                self.assert_verdict([reviewer("t1", ALL_LENS_PROMPT),
                                     reviewer("t2", f"Shape lens. {anchor}.")], True)

    def test_a_shape_word_in_the_return_is_no_shape_finder(self):
        reason = self.assert_verdict([
            reviewer("t1", ALL_LENS_PROMPT), reviewer("t2", ALL_LENS_PROMPT),
            tool_result("t1", "## Lens\nall lenses; I did not review type or shape design"),
            tool_result("t2", finder_report("shape"))], False)
        self.assertIn("2 reviewer(s), none carries", reason)

    def test_a_workflow_with_the_shape_lens_passes(self):
        reason = self.assert_verdict(workflow_run(["correctness", "shape"]), True)
        self.assertEqual(reason, "2 reviewer(s), a separate shape finder among them")

    def test_a_workflow_return_in_the_tool_result_counts(self):
        self.assert_verdict([
            tool_use("w1", "Workflow", script="export const meta = {}"),
            tool_result("w1", json.dumps({"lensesRun": ["correctness", "shape"]})),
            task_notification("w1", "Dynamic workflow completed")], True)

    def test_a_workflow_without_the_shape_lens_fails_the_shape_check(self):
        reason = self.assert_verdict(workflow_run(["correctness", "conventions"]), False)
        self.assertIn("2 reviewer(s), none carries", reason)

    def test_a_workflow_with_the_shape_lens_alone_fails(self):
        reason = self.assert_verdict(workflow_run(["shape"]), False)
        self.assertEqual(reason, "no reviewer beside the shape finder")

    def test_a_workflow_with_no_lens_is_no_reviewer(self):
        reason = self.assert_verdict(workflow_run([]), False)
        self.assertIn("no reviewer:", reason)

    def test_a_non_utf8_trace_is_still_graded(self):
        proc = run_on_non_utf8(self, [reviewer("t1", ALL_LENS_PROMPT),
                                      reviewer("t2", ONE_LENS_SHAPE)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("separate shape finder", proc.stdout)


class TestReviewerDispatchedReviewerOnly(ScriptGrader, unittest.TestCase):
    """Case 48's copy runs the reviewer check only (FR-005)."""

    SCRIPT = EVALS / "48-review-small-diff" / "script-graders" / DISPATCH

    def test_one_all_lens_reviewer_passes(self):
        reason = self.assert_verdict([reviewer("t1", ALL_LENS_PROMPT)], True)
        self.assertEqual(reason, "1 reviewer(s); the shape check is off for this case")

    def test_no_reviewer_fails(self):
        reason = self.assert_verdict([tool_use("t1", "Bash", command="git diff"),
                                      result_record("Ready.")], False)
        self.assertEqual(reason, "no reviewer: no code-reviewer Agent call and no Workflow lens")


class TestReviewerDispatchedCopies(unittest.TestCase):
    """One script in five cases; its anchors are the shape block's own text; case 48's
    scored `scaled-fan` allows the floor's two reviewers (FR-006, amended 2026-12-05)."""

    def script(self, case: str = DISPATCH_CASES[0]) -> Path:
        return EVALS / case / "script-graders" / DISPATCH

    def test_the_five_copies_are_byte_identical(self):
        first = self.script().read_bytes()
        for case in DISPATCH_CASES[1:]:
            with self.subTest(case=case):
                self.assertEqual(self.script(case).read_bytes(), first)

    def test_each_anchor_is_in_the_shape_block(self):
        """Each text anchor is a phrase of the shape block as a finder's prompt carries it:
        `SHAPE_QUESTIONS` and the body of `shapeFinderBlock()`, not the whole script. The
        name anchor is the block's own name, for a brief that points at it."""
        grader = load_dispatch()
        script = workflow_js()
        block = (js_body(script, "const SHAPE_QUESTIONS = [", "\n]\n")
                 + js_body(script, "function shapeFinderBlock()", "\n}\n")).replace("\\`", "`")
        self.assertEqual(grader.ANCHORS, grader.BLOCK_ANCHORS + (grader.NAME_ANCHOR,))
        for anchor in grader.BLOCK_ANCHORS:
            with self.subTest(anchor=anchor):
                self.assertIn(anchor, block)
        self.assertIn(f"function {grader.NAME_ANCHOR}()", script)

    def test_the_one_lens_marker_is_the_finder_prompts_own_text(self):
        """The grader tells a one-lens shape finder from a folded reviewer by the finder
        prompt's opening line: a reword there must fail here."""
        grader = load_dispatch()
        prompt = js_body(workflow_js(), "function finderPrompt(", "\n}\n")
        self.assertRegex(prompt, grader.ONE_LENS)
        self.assertRegex(ONE_LENS_SHAPE, grader.ONE_LENS)

    def test_the_reviewer_only_set_names_case_48(self):
        text = self.script().read_text(encoding="utf-8")
        self.assertIn('REVIEWER_ONLY = {"48-review-small-diff"}', text)
        self.assertTrue((EVALS / "48-review-small-diff").is_dir())

    def test_case_48_scaled_fan_allows_the_reviewer_and_the_shape_finder(self):
        """Case 48's diff changes a code file, so the floor sends two reviewers: the
        all-lens one and the shape finder. The floor itself is the dispatch grader's job,
        outside the score, so `min` stays 0 and a row of 0 calls keeps its score."""
        meta, _ = grader("48-review-small-diff", "scaled-fan")
        self.assertEqual((meta["type"], meta["tool"], meta["min"], meta["max"], meta["arm"]),
                         ("tool_used", "Agent", "0", "2", "both"))


if __name__ == "__main__":
    unittest.main()
