#!/usr/bin/env python3
"""Tests of ``scripts/_journal/lead.py``: a lead stream's children, one summary per
child and the module's import cost (#138, ADR 0053 point 5, ADR 0055 points 1 and 7).

Each journal is imported through the CLI (``journal.py import``) into a temporary
directory, so every row keeps the time, the actor and the order the test gives it; the
functions then run in process on the folded streams.
"""

from __future__ import annotations
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import ast
import json
import shutil
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from test_journal import GATE, JOURNAL, JournalTestCase, load_journal_module, OK
from test_journal_layout import _layers
import test_journal
import test_journal_approval

J = load_journal_module()

BASE = datetime(2026, 1, 2, 10, 0, tzinfo=timezone.utc)
NOW = datetime(2026, 1, 3, 12, 0, tzinfo=timezone.utc)
LEAD = "chore/lead"
LEAD_ACTOR = "orchestrator@lead-session"
SUMMARY_KEYS = {
    "stream", "state", "phase", "last_event", "age_days", "verdict", "go_request",
    "pull_request", "next_step", "brief", "waiting", "waiting_reason",
}


class LeadCase(JournalTestCase):
    """A journal written row by row, imported once, then folded in process. Row n is
    ``base`` plus n minutes."""

    def setUp(self):
        super().setUp()
        self.init_db()
        self.base = BASE
        self.rows = []
        self.versions = {}
        self.loaded = False

    def add(self, stream, etype, data=None, actor="orchestrator@s1", minute=None):
        """One row. Its seq is its place in the import, which goes into an empty
        journal; ``minute`` sets its time apart from that order."""
        version = self.versions.get(stream, 0) + 1
        self.versions[stream] = version
        seq = len(self.rows) + 1
        ts = self.base + timedelta(minutes=seq if minute is None else minute)
        self.rows.append({"stream": stream, "version": version, "type": etype,
                          "data": data or {}, "ts": ts.isoformat(), "actor": actor})
        return seq

    def lead(self, stream=LEAD, minute=None, **data):
        data = dict({"request": "lead the batch", "kind": "lead"}, **data)
        return self.add(stream, "flow-started", data, actor=LEAD_ACTOR, minute=minute)

    def child(self, stream, minute=None, **data):
        data = dict({"request": f"build {stream}"}, **data)
        return self.add(stream, "flow-started", data, minute=minute)

    def brief(self, child, lead=LEAD, path=None):
        return self.add(lead, "brief-sent", {
            "stream": child, "brief": path or f"briefs/{child.split('/')[-1]}.md",
            "role": "build", "note": "one session, one issue"}, actor=LEAD_ACTOR)

    def next_step(self, child, waits_for, note="the next step", lead=LEAD):
        data = {"waits_for": waits_for, "note": note}
        if child is not None:
            data["stream"] = child
        return self.add(lead, "next-step", data, actor=LEAD_ACTOR)

    def load(self):
        if self.loaded:
            return
        self.loaded = True
        raw = self.root / "rows.jsonl"
        raw.write_text("".join(json.dumps(r) + "\n" for r in self.rows), encoding="utf-8")
        self.journal("--db", self.db, "import", raw, rc=OK)
        conn = J.connect(self.db)
        try:
            seqs = [event.seq for event in J.read_events(conn)]
        finally:
            conn.close()
        self.assertEqual(seqs, list(range(1, len(self.rows) + 1)))

    def folded(self):
        self.load()
        conn = J.connect(self.db)
        try:
            out = []
            for stream in J.list_streams(conn):
                if J.is_work_stream(stream):
                    events = J.read_events(conn, stream=stream)
                    out.append((J.fold_stream(events, now=NOW), events))
            return out
        finally:
            conn.close()

    def children(self, lead=LEAD):
        return J.lead_children(lead, self.folded())

    def summary(self, child, lead=LEAD):
        by_stream = {entry["stream"]: (entry, events) for entry, events in self.folded()}
        entry, events = by_stream.get(child, (None, []))
        return J.child_summary(child, entry, events, by_stream[lead][1])


# --------------------------------------------------------------------------
# T021: the children (ADR 0053 point 5, FR-009)
# --------------------------------------------------------------------------


class TestLeadChildren(LeadCase):

    def test_the_named_children_in_the_order_of_their_first_naming(self):
        self.lead()
        self.child("feature/b")
        self.child("feature/a")
        self.brief("feature/b")
        self.brief("feature/a")
        self.brief("feature/b")
        self.brief("feature/c")
        self.assertEqual(self.children(),
                         ["feature/b", "feature/a", "feature/c"])

    def test_a_named_stream_with_no_rows_is_a_child(self):
        self.lead()
        self.brief("feature/not-yet")
        self.assertEqual(self.children(), ["feature/not-yet"])

    def test_the_fallback_with_one_open_lead(self):
        """Each work stream with a report_to that opened at or after the lead's first
        row, after the named ones, in the order of its first row. The time decides,
        not the seq: a backdated stream that the import put after the lead is out."""
        self.child("feature/early", report_to="lead t2: send t2")
        self.lead(report_to="the user's terminal")
        self.child("feature/late", report_to="lead t2: send t2")
        self.child("feature/plain")
        self.child("feature/moved")
        self.add("feature/moved", "deviation",
                 {"kind": "report-to", "note": "the lead moved", "report_to": "lead t3"})
        self.child("feature/blank", report_to="   ")
        self.child("feature/same-time", minute=2, report_to="lead t2")
        self.child("feature/backdated", minute=1, report_to="lead t2")
        self.child("feature/named", report_to="lead t2")
        self.brief("feature/named")
        self.assertEqual(self.children(), [
            "feature/named", "feature/late", "feature/moved", "feature/same-time"])

    def test_no_fallback_with_two_open_leads(self):
        self.lead()
        self.lead("chore/other-lead")
        self.child("feature/a")
        self.child("feature/reports", report_to="lead t2")
        self.brief("feature/a")
        self.assertEqual(self.children(), ["feature/a"])
        self.assertEqual(self.children("chore/other-lead"), [])

    def test_a_stream_another_lead_names_is_no_fallback_child(self):
        """The other lead is finished, so this one is the only open lead; its
        brief-sent still keeps its child out of this lead's fallback."""
        self.lead()
        self.lead("chore/old-lead")
        self.child("feature/theirs", report_to="lead t1")
        self.child("feature/ours", report_to="lead t2")
        self.brief("feature/theirs", lead="chore/old-lead")
        self.add("chore/old-lead", "flow-completed", {}, actor=LEAD_ACTOR)
        self.assertEqual(self.children(), ["feature/ours"])
        self.assertEqual(self.children("chore/old-lead"), ["feature/theirs"])

    def test_no_fallback_for_a_finished_lead(self):
        self.lead()
        self.child("feature/reports", report_to="lead t2")
        self.brief("feature/named")
        self.add(LEAD, "flow-completed", {}, actor=LEAD_ACTOR)
        self.assertEqual(self.children(), ["feature/named"])

    def test_a_converted_lead_and_its_fallback(self):
        """A lead marked by a deviation: its first row is its flow-started."""
        self.add(LEAD, "flow-started", {"request": "audit the harness"}, actor=LEAD_ACTOR)
        self.add(LEAD, "deviation", {"kind": "lead-stream", "note": "it leads"},
                 actor=LEAD_ACTOR)
        self.child("feature/reports", report_to="lead t2")
        self.assertEqual(self.children(), ["feature/reports"])


# --------------------------------------------------------------------------
# T021: one summary per child (ADR 0055 point 1, FR-011)
# --------------------------------------------------------------------------


class TestChildSummary(LeadCase):

    def test_the_fields_of_an_open_child(self):
        self.lead()
        self.child("feature/x", report_to="lead t2")
        self.add("feature/x", "phase-entered", {"phase": "implement"})
        verdict = self.add("feature/x", "review-verdict", {"verdict": "ready", "round": 2})
        last = self.add("feature/x", "mr-opened",
                        {"ref": "#7", "url": "https://forge.invalid/o/r/pull/7"})
        self.brief("feature/x", path="briefs/x-build.md")
        step = self.next_step("feature/x", "merge", note="merge #7")
        summary = self.summary("feature/x")
        self.assertEqual(set(summary), SUMMARY_KEYS)
        ts = lambda seq: (BASE + timedelta(minutes=seq)).isoformat()
        self.assertEqual(summary["stream"], "feature/x")
        self.assertEqual(summary["state"], "open")
        self.assertEqual(summary["phase"], "implement")
        self.assertEqual(summary["last_event"],
                         {"seq": last, "type": "mr-opened", "ts": ts(last)})
        self.assertEqual(summary["age_days"], 1)
        self.assertEqual(summary["verdict"],
                         {"verdict": "ready", "round": 1, "review_round": 2, "seq": verdict})
        self.assertIsNone(summary["go_request"])
        self.assertEqual(summary["pull_request"], {
            "url": "https://forge.invalid/o/r/pull/7", "ref": "#7", "ts": ts(last)})
        self.assertEqual(summary["next_step"], {
            "waits_for": "merge", "note": "merge #7", "seq": step, "ts": ts(step)})
        self.assertEqual(summary["brief"], "briefs/x-build.md")

    def go_request(self, stream, gate="publish"):
        return self.add(stream, "go-requested",
                        {"gate": gate, "question": f"{gate} {stream}?"}, actor=LEAD_ACTOR)

    def test_the_open_go_request(self):
        self.lead()
        for child in ("feature/open", "feature/go-row", "feature/witness",
                      "feature/two", "feature/other-gate", "feature/done"):
            self.child(child)
            self.brief(child)
        open_seq = self.go_request("feature/open")
        answered = self.go_request("feature/go-row")
        self.add("feature/go-row", "gate-decision", {
            "gate": "publish", "question": "publish?", "decision": "publish",
            "mode": "ask", "raised_by": "user", "source": "question",
            "request": answered, "recorded_by": "lead-session"}, actor="user")
        witnessed = self.go_request("feature/witness")
        self.add("feature/witness", "reply-witnessed", {
            "request": witnessed, "gate": "publish", "via": "prompt",
            "session": "lead-session"}, actor="hook")
        commit = self.go_request("feature/two", gate="commit")
        publish = self.go_request("feature/two")
        self.add("feature/two", "reply-witnessed", {
            "request": publish, "gate": "publish", "via": "prompt",
            "session": "lead-session"}, actor="hook")
        self.add("feature/other-gate", "go-requested",
                 {"gate": "merge", "question": "merge?"}, actor=LEAD_ACTOR)
        self.go_request("feature/done")
        self.add("feature/done", "flow-completed", {})
        self.assertEqual(self.summary("feature/open")["go_request"],
                         {"gate": "publish", "seq": open_seq})
        self.assertIsNone(self.summary("feature/go-row")["go_request"])
        self.assertIsNone(self.summary("feature/witness")["go_request"])
        self.assertEqual(self.summary("feature/two")["go_request"],
                         {"gate": "commit", "seq": commit})
        self.assertIsNone(self.summary("feature/other-gate")["go_request"])
        self.assertIsNone(self.summary("feature/done")["go_request"])

    def test_round_counts_the_verdicts_and_review_round_is_the_rows_own(self):
        """As ``position``: ``round`` counts the verdicts in the vocabulary up to this one,
        and ``review_round`` is the row's own ``data.round`` when it is a non-negative
        integer, else None (review round 1, F3)."""
        self.lead()
        own = self.add("feature/own", "review-verdict", {"verdict": "not-ready", "round": 3})
        self.add("feature/count", "review-verdict", {"verdict": "not-ready"})
        self.add("feature/count", "review-verdict", {"verdict": "maybe"})
        counted = self.add("feature/count", "review-verdict", {"verdict": "ready"})
        self.add("feature/odd", "review-verdict", {"verdict": "ready", "round": -1})
        odd = self.add("feature/odd", "review-verdict", {"verdict": "ready", "round": True})
        kept = self.add("feature/kept", "review-verdict", {"verdict": "ready", "round": 0})
        self.add("feature/kept", "review-verdict", {"verdict": "unknown", "round": 9})
        self.add("feature/none", "flow-started", {"request": "x"})
        for child in ("feature/own", "feature/count", "feature/odd", "feature/kept",
                      "feature/none"):
            self.brief(child)
        self.assertEqual(self.summary("feature/own")["verdict"],
                         {"verdict": "not-ready", "round": 1, "review_round": 3, "seq": own})
        self.assertEqual(self.summary("feature/count")["verdict"],
                         {"verdict": "ready", "round": 2, "review_round": None,
                          "seq": counted})
        self.assertEqual(self.summary("feature/odd")["verdict"],
                         {"verdict": "ready", "round": 2, "review_round": None, "seq": odd})
        self.assertEqual(self.summary("feature/kept")["verdict"],
                         {"verdict": "ready", "round": 1, "review_round": 0, "seq": kept})
        self.assertIsNone(self.summary("feature/none")["verdict"])

    def test_the_newest_next_step_and_brief_win(self):
        self.lead()
        self.child("feature/x")
        self.brief("feature/x", path="briefs/x-design.md")
        self.next_step("feature/x", "user", note="first")
        self.next_step("feature/y", "lead", note="another child's")
        self.next_step(None, "session", note="the plan")
        newest = self.next_step("feature/x", "session", note="second")
        self.brief("feature/x", path="briefs/x-build.md")
        summary = self.summary("feature/x")
        self.assertEqual(summary["next_step"]["note"], "second")
        self.assertEqual(summary["next_step"]["waits_for"], "session")
        self.assertEqual(summary["next_step"]["seq"], newest)
        self.assertEqual(summary["brief"], "briefs/x-build.md")
        self.assertIsNone(self.summary("feature/y")["brief"])

    def test_the_states(self):
        self.lead()
        cases = {
            "feature/suspended": [("flow-suspended", {})],
            "feature/resumed": [("flow-suspended", {}), ("flow-resumed", {})],
            "feature/revived": [("flow-suspended", {}),
                                ("verify-run", {"outcome": "pass", "commands": []})],
            "feature/parked": [("flow-suspended", {}),
                               ("gate-decision", {"gate": "scope", "decision": "wait"})],
            "feature/completed": [("flow-completed", {})],
            "feature/abandoned": [("flow-abandoned", {})],
        }
        for child, rows in cases.items():
            self.child(child)
            for etype, data in rows:
                self.add(child, etype, data)
            self.brief(child)
        self.brief("feature/not-yet", path="briefs/not-yet.md")
        states = {child: self.summary(child)["state"] for child in cases}
        self.assertEqual(states, {
            "feature/suspended": "suspended", "feature/resumed": "open",
            "feature/revived": "open", "feature/parked": "suspended",
            "feature/completed": "done", "feature/abandoned": "done",
        })
        unopened = self.summary("feature/not-yet")
        self.assertEqual(unopened, {
            "stream": "feature/not-yet", "state": "not-opened", "phase": None,
            "last_event": None, "age_days": None, "verdict": None, "go_request": None,
            "pull_request": None, "next_step": None, "brief": "briefs/not-yet.md",
            "waiting": None, "waiting_reason": None,
        })


class TestWaiting(LeadCase):
    """The waiting class of an open child (ADR 0055 point 1): the user first, then the
    lead, and only for an open child. ``waiting_reason`` names the rule that held."""

    def waiting(self, child):
        summary = self.summary(child)
        return summary["waiting"], summary["waiting_reason"]

    def test_the_user_by_an_open_go_request(self):
        self.lead()
        self.brief("feature/x")
        self.child("feature/x")
        self.add("feature/x", "go-requested", {"gate": "publish", "question": "publish?"},
                 actor=LEAD_ACTOR)
        self.assertEqual(self.waiting("feature/x"), ("user", "go-request"))

    def test_the_user_by_a_next_step(self):
        self.lead()
        self.child("feature/x")
        self.brief("feature/x")
        self.next_step("feature/x", "user", note="the user picks the fork")
        self.assertEqual(self.waiting("feature/x"), ("user", "next-step"))

    def test_the_user_comes_before_the_lead(self):
        self.lead()
        self.brief("feature/x")
        self.child("feature/x")
        self.add("feature/x", "review-verdict", {"verdict": "ready", "round": 1})
        self.next_step("feature/x", "user", note="the user reads the digest")
        self.assertEqual(self.waiting("feature/x"), ("user", "next-step"))

    def test_the_lead_by_a_ready_verdict_with_no_go_request_after_it(self):
        self.lead()
        self.child("feature/x")
        self.add("feature/x", "review-verdict", {"verdict": "ready", "round": 1})
        self.brief("feature/x")
        self.assertEqual(self.waiting("feature/x"), ("lead", "ready"))

    def test_no_wait_after_a_go_request_that_follows_the_verdict(self):
        self.lead()
        self.child("feature/x")
        self.add("feature/x", "review-verdict", {"verdict": "ready", "round": 1})
        request = self.add("feature/x", "go-requested",
                           {"gate": "publish", "question": "publish?"}, actor=LEAD_ACTOR)
        self.add("feature/x", "gate-decision", {
            "gate": "publish", "question": "publish?", "decision": "publish",
            "mode": "ask", "raised_by": "user", "source": "question", "request": request,
            "recorded_by": "lead-session"}, actor="user")
        self.brief("feature/x")
        self.assertEqual(self.waiting("feature/x"), (None, None))

    def test_the_lead_by_a_design_committed_newer_than_its_rows(self):
        self.lead()
        self.brief("feature/x")
        self.child("feature/x")
        self.add("feature/x", "design-committed", {"worklog": "docs/prd/x.worklog.md"})
        self.assertEqual(self.waiting("feature/x"), ("lead", "design-committed"))

    def test_no_wait_for_a_design_committed_the_lead_saw(self):
        self.lead()
        self.child("feature/x")
        self.add("feature/x", "design-committed", {"worklog": "docs/prd/x.worklog.md"})
        self.brief("feature/x")
        self.assertEqual(self.waiting("feature/x"), (None, None))

    def test_the_lead_by_a_next_step(self):
        self.lead()
        self.child("feature/x")
        self.brief("feature/x")
        self.next_step("feature/x", "lead", note="the lead writes the build brief")
        self.assertEqual(self.waiting("feature/x"), ("lead", "next-step"))

    def test_no_wait_for_a_next_step_on_the_session_or_the_merge(self):
        self.lead()
        for child, waits_for in (("feature/s", "session"), ("feature/m", "merge")):
            self.child(child)
            self.brief(child)
            self.next_step(child, waits_for)
        self.assertEqual(self.waiting("feature/s"), (None, None))
        self.assertEqual(self.waiting("feature/m"), (None, None))

    def test_the_lead_by_new_rows(self):
        self.lead()
        self.brief("feature/x")
        self.child("feature/x")
        self.add("feature/x", "phase-entered", {"phase": "explore"})
        self.assertEqual(self.waiting("feature/x"), ("lead", "new-rows"))

    def test_a_gate_decision_that_names_the_child_is_a_lead_row(self):
        self.lead()
        self.child("feature/x")
        self.add("feature/x", "phase-entered", {"phase": "explore"})
        self.add(LEAD, "gate-decision", {
            "gate": "design", "question": "accept the design?", "decision": "accepted",
            "mode": "executive", "stream": "feature/x"}, actor=LEAD_ACTOR)
        self.assertEqual(self.waiting("feature/x"), (None, None))

    def test_a_row_that_names_another_child_is_not(self):
        self.lead()
        self.child("feature/x")
        self.add("feature/x", "phase-entered", {"phase": "explore"})
        self.brief("feature/y")
        self.assertEqual(self.waiting("feature/x"), ("lead", "new-rows"))

    def test_a_hook_row_is_no_new_row(self):
        self.lead()
        self.child("feature/x")
        self.brief("feature/x")
        self.add("feature/x", "artifact-written",
                 {"path": "docs/prd/x.md", "session": "child-session"}, actor="hook")
        self.assertEqual(self.waiting("feature/x"), (None, None))

    def test_no_wait_when_the_lead_wrote_last(self):
        self.lead()
        self.child("feature/x")
        self.brief("feature/x")
        self.assertEqual(self.waiting("feature/x"), (None, None))

    def test_only_an_open_child_waits(self):
        self.lead()
        for child, end in (("feature/suspended", "flow-suspended"),
                           ("feature/done", "flow-completed")):
            self.brief(child)
            self.child(child)
            self.add(child, "go-requested", {"gate": "publish", "question": "publish?"},
                     actor=LEAD_ACTOR)
            self.next_step(child, "user")
            self.add(child, end, {})
        self.brief("feature/not-yet")
        self.next_step("feature/not-yet", "user")
        for child in ("feature/suspended", "feature/done", "feature/not-yet"):
            with self.subTest(child=child):
                self.assertEqual(self.waiting(child), (None, None))


# --------------------------------------------------------------------------
# T023: the import cost (ADR 0055 point 7; root CLAUDE.md "Working here")
# --------------------------------------------------------------------------

PACKAGE = JOURNAL.parent / "_journal"


def top_level_imports(path):
    """The modules a file imports at its top level, relative imports left out."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            names.add(node.module.split(".")[0])
    return names


def import_cost_problems(package, name="lead"):
    """The modules ``name`` imports at its top level that no earlier layer of
    ``package`` imports at its top level. Every ``journal.py`` call imports every layer,
    the hooks' calls included, so any other import goes into the function that uses
    it."""
    layers = _layers(package)
    earlier = layers[:layers.index(name)]
    allowed = set().union(*(top_level_imports(package / f"{m}.py") for m in earlier))
    return sorted(top_level_imports(package / f"{name}.py") - allowed)


class TestLeadImportCost(unittest.TestCase):

    def test_top_level_imports_are_ones_an_earlier_layer_makes(self):
        self.assertEqual(import_cost_problems(PACKAGE), [])

    def test_a_new_top_level_import_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "_journal"
            shutil.copytree(str(PACKAGE), str(copy))
            with open(copy / "lead.py", "a", encoding="utf-8") as f:
                f.write("\nimport zipfile\nfrom difflib import unified_diff\n")
            self.assertEqual(import_cost_problems(copy), ["difflib", "zipfile"])


class TestLeadCounts(unittest.TestCase):

    def test_the_counts(self):
        summaries = [
            {"state": "open", "waiting": "user"},
            {"state": "open", "waiting": "user"},
            {"state": "open", "waiting": "lead"},
            {"state": "open", "waiting": None},
            {"state": "not-opened", "waiting": None},
            {"state": "suspended", "waiting": None},
            {"state": "done", "waiting": None},
            {"state": "done", "waiting": None},
        ]
        self.assertEqual(J.lead_counts(summaries), {
            "open": 5, "waiting_user": 2, "waiting_lead": 1, "suspended": 1, "done": 2,
        })

    def test_no_children(self):
        self.assertEqual(J.lead_counts([]), {
            "open": 0, "waiting_user": 0, "waiting_lead": 0, "suspended": 0, "done": 0,
        })


class TestReplyAfterACloseOut(JournalTestCase):
    """#58 T008 (FR-013, SC-006, ADR 0056 amendment A): a lead's close-out row on a child
    binds no session, so a typed ``publish`` with no open request in the lead session
    plans no row and prints the lead line."""

    CHILD = "feat/1-a"
    CLOSE_OUT = {"gate": "close-out", "question": "which close-out steps?",
                 "decision": "1, 2", "mode": "ask", "raised_by": "user"}

    reply = test_journal_approval.TestReplyPlan.reply
    prompt = test_journal_approval.TestReplyPlan.prompt

    def setUp(self):
        super().setUp()
        self.init_db()
        self.append_event(LEAD, "flow-started", {"request": "lead", "kind": "lead"},
                          "--actor", "orchestrator@A")
        self.append_event(self.CHILD, "flow-started", {"request": "x"}, "--actor",
                          "orchestrator@B")
        self.append_event(LEAD, "brief-sent", {"stream": self.CHILD, "brief": "b"},
                          "--actor", "orchestrator@A")

    def close_out(self):
        self.journal("--db", self.db, "append", "--stream", self.CHILD, "--type",
                     "gate-decision", "--actor", "user", "--data",
                     json.dumps(self.CLOSE_OUT), session_env="A", rc=OK)

    def assertLeadLine(self, plan):
        self.assertEqual(plan["events"], [])
        self.assertEqual((plan["recorded"], plan["witnessed"]), ([], []))
        self.assertIsNotNone(plan["context"])
        self.assertTrue(plan["context"].startswith("shipgate: no go recorded. "),
                        plan["context"])
        self.assertIn(f"{LEAD!r} is a lead stream and takes no go", plan["context"])

    def test_a_typed_publish_after_a_close_out_on_a_finished_child(self):
        self.append_event(self.CHILD, "flow-completed", {}, "--actor", "orchestrator@B")
        self.close_out()
        self.assertLeadLine(self.prompt("publish"))

    def test_a_typed_publish_after_a_close_out_on_a_live_child(self):
        self.close_out()
        self.assertLeadLine(self.prompt("publish"))

    def test_a_typed_publish_after_the_leads_flow_completed_on_the_child(self):
        self.close_out()
        self.append_event(self.CHILD, "flow-completed", {}, "--actor", "orchestrator@A")
        self.assertLeadLine(self.prompt("publish"))


class TestReadersAndTheAdvisedRow(LeadCase):
    """#167 T016 (ADR 0022 amendment B, FR-008, SC-004): the ``handoff-advised`` row of a
    lead's line changes no reader but the four that list or count raw rows. A type that no
    vocabulary names, which is what an older release sees, changes none either.

    One journal file is read at one path, with and without the row. It holds a live lead,
    a live child with a commit go in force and a finished child."""

    SESSION = "lead-session"
    LIVE = "feat/1-a"
    DONE = "feat/2-b"
    ROW = {"session": SESSION, "stream": LEAD, "tokens": 612_000, "threshold": 500_000}
    UNNAMED = "a-type-of-a-newer-release"

    def setUp(self):
        super().setUp()
        # Hours back: no stream is dormant, and no age in minutes is printed.
        self.base = datetime.now(timezone.utc) - timedelta(hours=5)
        (self.root / ".claude").mkdir()
        (self.root / ".claude" / "shipgate.json").write_text(
            json.dumps({"version": 2, "db": "shipgate.db"}), encoding="utf-8")
        self.add("shipgate", "session-started",
                 {"session": self.SESSION, "source": "startup"}, actor="hook")
        self.lead()
        for child in (self.LIVE, self.DONE):
            self.child(child)
            self.brief(child)
        self.add(self.LIVE, "phase-entered", {"phase": "implement", "skipped": [
            "workspace", "route-and-map", "explore", "clarify", "design"]})
        self.add(self.LIVE, "go-requested", {"gate": "commit", "question": "Commit?"})
        self.add(self.LIVE, "gate-decision", {
            "gate": "commit", "question": "Commit?", "decision": "commit", "mode": "ask",
            "raised_by": "user", "source": "prompt"}, actor="user")
        self.add(self.DONE, "flow-completed", {"reason": "merged"})
        self.next_step(self.LIVE, "user")
        self.next_step(None, "lead")
        self.load()
        self.without = self.snapshot()

    def snapshot(self):
        """The journal file's bytes, with every row in the file itself."""
        conn = sqlite3.connect(str(self.db))
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        conn.close()
        self.drop_side_files()
        return self.db.read_bytes()

    def drop_side_files(self):
        for side in self.root.glob("shipgate.db-*"):
            side.unlink()

    def restore(self, content):
        self.drop_side_files()
        self.db.write_bytes(content)

    def with_row(self, stream, etype, data, actor):
        """The snapshot with one row more, written past the append checks: an older
        release meets the row so, in a journal that a newer one wrote."""
        self.restore(self.without)
        test_journal.insert_legacy_row(self.db, stream, etype, data, actor)
        content = self.snapshot()
        self.restore(self.without)
        return content

    def readers(self):
        """Every reader that must not change, as {label: arguments}."""
        streams = (LEAD, self.LIVE, self.DONE)
        out = {}
        for json_form in ((), ("--json",)):
            for args in (("status", "--session", self.SESSION), ("status", "--all"),
                         ("status", "--session", "s1", "--branch", self.LIVE),
                         ("status", "--all", "--feature", self.DONE),
                         ("streams", "--open"), ("streams", "--dormant"),
                         ("check", "--session", self.SESSION), ("check", "--session", "s1"),
                         ("stats",), ("retro",)):
                out[" ".join((*args, *json_form))] = (*args, *json_form)
            for command in ("position", "handoff", "digest"):
                for stream in streams:
                    args = (command, "--stream", stream, *json_form)
                    out[" ".join(args)] = args
        for gate in ("commit", "publish"):
            for branch in streams:
                args = ("authorize", "--gate", gate, "--branch", branch, "--json")
                out[" ".join(args)] = args
        for args in (*(("closeout", "--stream", stream) for stream in streams), ("sweep",)):
            out[" ".join(args)] = args
        return out

    def read(self, content):
        """Each reader's exit code and output on CONTENT."""
        self.restore(content)
        out = {}
        for label, args in self.readers().items():
            command, *rest = args
            proc = self.journal(command, "--db", self.db, *rest)
            out[label] = (proc.returncode, proc.stdout, proc.stderr)
        return out

    def advised(self):
        return self.with_row("shipgate", "handoff-advised", self.ROW, "hook")

    def unnamed(self):
        return self.with_row("shipgate", self.UNNAMED, self.ROW, "hook")

    def assertSameReaders(self, content):
        before, after = self.read(self.without), self.read(content)
        for label, result in before.items():
            with self.subTest(reader=label):
                self.assertEqual(after[label], result)
        return after

    def test_no_reader_changes_with_the_row(self):
        after = self.assertSameReaders(self.advised())
        self.assertBindings(after)

    def test_no_reader_changes_with_a_type_no_vocabulary_names(self):
        after = self.assertSameReaders(self.unnamed())
        self.assertBindings(after)

    def assertBindings(self, after):
        """The facts behind the equal outputs, so an empty output cannot pass."""
        status = json.loads(after[f"status --session {self.SESSION} --json"][1])
        self.assertEqual(status["session_match"], LEAD)
        done = json.loads(after[f"position --stream {self.DONE} --json"][1])
        self.assertEqual(done["lifecycle"], "terminal")
        for gate, verdict in (("commit", "pass"), ("publish", "hold")):
            answer = json.loads(
                after[f"authorize --gate {gate} --branch {self.LIVE} --json"][1])
            self.assertEqual(answer["verdict"], verdict, answer)
        failed = {label: result for label, result in after.items() if result[0] != 0}
        self.assertEqual(failed, {})

    def test_the_row_on_a_work_stream_by_hand_is_seen(self):
        """The control: the same row on a child's stream changes that child's readers."""
        before = self.read(self.without)
        for stream in (self.LIVE, self.DONE):
            after = self.read(self.with_row(stream, "handoff-advised", self.ROW, "hook"))
            for label in ("status --all --json", f"position --stream {stream} --json",
                          "stats --json"):
                with self.subTest(stream=stream, reader=label):
                    self.assertNotEqual(after[label], before[label])

    def test_the_readers_that_list_or_count_raw_rows_show_it(self):
        self.restore(self.advised())
        for command in ("log", "export"):
            with self.subTest(command=command):
                out = self.journal(command, "--db", self.db, rc=OK).stdout
                self.assertEqual(out.count("handoff-advised"), 1)
        report = json.loads(self.journal("doctor", "--db", self.db, "--json").stdout)
        self.assertEqual(report["off_vocabulary"], [])
        self.restore(self.unnamed())
        report = json.loads(self.journal("doctor", "--db", self.db, "--json").stdout)
        self.assertEqual(report["off_vocabulary"], [{"type": self.UNNAMED, "count": 1}])

    def test_an_older_release_imports_the_row_and_refuses_to_append_it(self):
        self.restore(self.unnamed())
        dump = self.root / "dump.jsonl"
        dump.write_text(self.journal("export", "--db", self.db, rc=OK).stdout,
                        encoding="utf-8")
        copy = self.root / "copy.db"
        self.journal("--db", copy, "init", rc=OK)
        self.journal("--db", copy, "import", dump, rc=OK)
        self.assertIn(self.UNNAMED, self.journal("--db", copy, "log", rc=OK).stdout)
        proc = self.append_event("shipgate", self.UNNAMED, self.ROW, "--actor", "hook",
                                 rc=GATE)
        self.assertIn("is not in the event vocabulary", proc.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
