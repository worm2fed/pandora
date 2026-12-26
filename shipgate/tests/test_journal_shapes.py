#!/usr/bin/env python3
"""Tests of ``scripts/journal.py``: payload shapes.

Validation, location keys and terminal payloads. Split out of ``test_journal.py`` (#61),
which holds the helpers and fixtures.
"""

from __future__ import annotations
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import json
import subprocess
import sys
import unittest

from test_journal import (
    GATE, JOURNAL, JournalTestCase, journal_env, load_journal_module, OK,
)
from test_journal_lead import import_cost_problems, PACKAGE


class TestShapeValidation(JournalTestCase):
    """Payloads are normalized before any gate runs, so gates read canonical keys."""

    def setUp(self):
        super().setUp()
        self.init_db()

    def data_of(self, stream="feature/x"):
        return self.events(stream)[-1]["data"]

    def test_a_missing_required_key_is_a_gate_violation(self):
        proc = self.append_event("feature/x", "gate-decision", {
            "gate": "design", "question": "q", "decision": "d",
        }, rc=GATE)
        self.assertIn("mode", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_the_violation_prints_the_canonical_shape(self):
        proc = self.append_event("feature/x", "deviation", {}, rc=GATE)
        self.assertIn("vocab --shape deviation", proc.stderr)
        self.assertIn("note", proc.stderr)

    def test_a_value_outside_the_enum_is_a_gate_violation(self):
        proc = self.append_event("feature/x", "verify-run", {
            "commands": [{"cmd": "make test", "exit": 0}],
            "outcome": "green", "task_ids": ["T001"],
        }, rc=GATE)
        self.assertIn("outcome", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_a_list_key_must_hold_a_list(self):
        proc = self.append_event(
            "feature/x", "verify-run", {"commands": [{"cmd": "make test", "exit": 0}],
                                        "outcome": "pass", "task_ids": "T001"}, rc=GATE
        )
        self.assertIn("task_ids", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_key_aliases_are_stored_canonically(self):
        self.append_event(
            "feature/x", "verify-run", {"commands": [{"cmd": "make test", "exit": 0}],
                                        "result": "pass", "tasks": ["T001"]}
        )
        data = self.data_of()
        self.assertEqual(data["outcome"], "pass")
        self.assertEqual(data["task_ids"], ["T001"])
        self.assertNotIn("result", data)
        self.assertNotIn("tasks", data)

    def test_a_canonical_key_alone_is_left_untouched(self):
        self.append_event(
            "feature/x", "verify-run", {"commands": [{"cmd": "make test", "exit": 0}],
                                        "outcome": "pass", "task_ids": ["T001"]}
        )
        data = self.data_of()
        self.assertEqual(data["outcome"], "pass")
        self.assertEqual(data["task_ids"], ["T001"])

    def test_a_key_and_its_alias_together_are_refused(self):
        """Which one did the caller mean? Resolving it would drop a real value."""
        proc = self.append_event(
            "feature/x", "verify-run",
            {"commands": [{"cmd": "make test", "exit": 0}],
             "outcome": "pass", "result": "fail", "task_ids": ["T001"]},
            rc=GATE,
        )
        combined = proc.stdout + proc.stderr
        self.assertIn("outcome", combined)
        self.assertIn("result", combined)
        self.assertEqual(self.events(), [])

    def test_two_aliases_of_one_key_are_refused(self):
        proc = self.append_event(
            "feature/x", "deviation", {"correction": "a", "what": "b"}, rc=GATE
        )
        combined = proc.stdout + proc.stderr
        self.assertIn("correction", combined)
        self.assertIn("what", combined)
        self.assertEqual(self.events(), [])

    def test_gate_decision_aliases_are_stored_canonically(self):
        self.append_event("feature/x", "gate-decision", {
            "kind": "design", "question": "q", "chosen": "sqlite", "mode": "ask",
        })
        data = self.data_of()
        self.assertEqual(data["gate"], "design")
        self.assertEqual(data["decision"], "sqlite")
        self.assertNotIn("kind", data)
        self.assertNotIn("chosen", data)

    def test_value_aliases_are_stored_canonically(self):
        self.append_event("feature/x", "review-verdict", {"verdict": "fail"})
        self.assertEqual(self.data_of()["verdict"], "not-ready")

    def test_defaults_are_filled_in(self):
        self.append_event("feature/x", "gate-decision", {
            "gate": "design", "question": "q", "decision": "d", "mode": "executive",
        })
        self.assertEqual(self.data_of()["raised_by"], "orchestrator")

    def test_an_explicitly_given_default_is_kept(self):
        self.append_event("feature/x", "gate-decision", {
            "gate": "design", "question": "q", "decision": "d", "mode": "ask",
            "raised_by": "user",
        })
        self.assertEqual(self.data_of()["raised_by"], "user")

    def test_force_does_not_waive_the_shape(self):
        """--force skips gate preconditions; it does not make a payload readable."""
        self.append_event("feature/x", "deviation", {}, "--force", rc=GATE)
        self.assertEqual(self.events(), [])

    def test_a_list_valued_decision_is_refused(self):
        """Each reader stringified a list its own way, so one authorized a publish the
        other refused (audit D6)."""
        proc = self.append_event("feature/x", "gate-decision", {
            "gate": "publish", "question": "q", "decision": ["publish"],
            "mode": "ask", "raised_by": "user",
        }, rc=GATE)
        self.assertIn("data.decision must be a string", proc.stderr)
        self.assertIn("vocab --shape gate-decision", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_an_object_valued_decision_is_refused(self):
        self.append_event("feature/x", "gate-decision", {
            "gate": "design", "question": "q", "decision": {"pick": "a"}, "mode": "ask",
        }, rc=GATE)
        self.assertEqual(self.events(), [])

    def test_a_decision_given_under_its_alias_must_be_a_string_too(self):
        self.append_event("feature/x", "gate-decision", {
            "gate": "design", "question": "q", "chosen": ["a"], "mode": "ask",
        }, rc=GATE)
        self.assertEqual(self.events(), [])

    # `review-verdict` closes its two maps' vocabularies (ADR 0009, T016).
    def verdict(self, rc=OK, **maps):
        return self.append_event("feature/x", "review-verdict",
                                 dict(maps, verdict="not-ready"), rc=rc)

    def test_the_verdict_maps_accept_their_vocabularies(self):
        self.verdict(
            criteria={"SC-001": "met", "SC-002": "unmet"},
            dispositions={"a.py:1": "fixed", "b.py:?": "rejected", "c.py:3": "deferred"},
        )
        self.assertEqual(self.data_of()["criteria"]["SC-002"], "unmet")

    def test_a_criterion_status_outside_the_vocabulary_is_refused(self):
        for status in ("Met", "partial", "", None, ["met"]):
            with self.subTest(status=status):
                proc = self.verdict(criteria={"SC-001": status}, rc=GATE)
                self.assertIn("data.criteria", proc.stderr)
                self.assertIn("met, unmet", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_a_disposition_outside_the_vocabulary_is_refused(self):
        proc = self.verdict(dispositions={"a.py:1": "fixed", "b.py:2": "wontfix"},
                            rc=GATE)
        self.assertIn("data.dispositions", proc.stderr)
        self.assertIn("fixed, rejected, deferred", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_a_verdict_map_must_be_an_object(self):
        self.verdict(criteria=["SC-001"], rc=GATE)
        self.verdict(dispositions="fixed", rc=GATE)
        self.assertEqual(self.events(), [])

    # `security_review` says which security review ran and what it read (#40).
    def test_a_verdict_records_the_security_review_that_ran(self):
        for review in (
            {"kind": "briefed", "files": 8},
            {"kind": "builtin", "files": 8, "ref": "0123abc"},
            {"kind": "none"},
            {"kind": "none", "files": 0},
        ):
            with self.subTest(review=review):
                self.verdict(security_review=review)
                self.assertEqual(self.data_of()["security_review"], review)

    def test_a_security_review_kind_outside_the_vocabulary_is_refused(self):
        for review in ({"kind": "full", "files": 3}, {"files": 3}, {"kind": ""}):
            with self.subTest(review=review):
                proc = self.verdict(security_review=review, rc=GATE)
                self.assertIn("data.security_review", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_a_security_review_must_be_an_object_with_an_integer_count(self):
        self.verdict(security_review="builtin", rc=GATE)
        for files in (-1, "8", True, 2.5):
            with self.subTest(files=files):
                proc = self.verdict(
                    security_review={"kind": "briefed", "files": files}, rc=GATE)
                self.assertIn("data.security_review.files", proc.stderr)
        self.verdict(security_review={"kind": "builtin", "files": 1, "ref": 7}, rc=GATE)
        self.assertEqual(self.events(), [])

    def test_a_security_review_that_read_no_file_is_refused(self):
        """An empty diff reviews nothing; its "no finding" is no review (#40)."""
        for review in (
            {"kind": "builtin", "files": 0},
            {"kind": "briefed", "files": 0},
            {"kind": "briefed"},
        ):
            with self.subTest(review=review):
                proc = self.verdict(security_review=review, rc=GATE)
                self.assertIn("read no file", proc.stderr)
                self.assertIn('"kind": "none"', proc.stderr)
        self.assertEqual(self.events(), [])

    def test_a_builtin_security_review_names_its_commit(self):
        for review in (
            {"kind": "builtin", "files": 8},
            {"kind": "builtin", "files": 8, "ref": "  "},
        ):
            with self.subTest(review=review):
                proc = self.verdict(security_review=review, rc=GATE)
                self.assertIn("data.security_review.ref", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_force_does_not_waive_the_security_review_count(self):
        self.append_event("feature/x", "review-verdict", {
            "verdict": "ready", "security_review": {"kind": "builtin", "files": 0},
        }, "--force", "--force-reason", "test", rc=GATE)
        self.assertEqual(self.events(), [])

    def test_vocab_prints_the_security_review_shape(self):
        shape = json.loads(self.journal(
            "--db", self.db, "vocab", "--shape", "review-verdict", rc=OK).stdout)
        sub = shape["objects"]["security_review"]
        self.assertEqual(sub["required"], ["kind"])
        self.assertEqual(sub["enums"]["kind"], ["builtin", "briefed", "none"])
        self.assertEqual(sub["integers"], ["files"])
        self.assertEqual(sub["strings"], ["ref"])

    # #117, FR-009: a verdict may carry the round it closes, as a non-negative integer.
    def test_a_review_verdict_takes_an_integer_round_or_none(self):
        self.verdict(round=2)
        self.assertEqual(self.data_of()["round"], 2)
        self.verdict()
        self.assertNotIn("round", self.data_of())

    def test_a_review_verdict_round_must_be_a_non_negative_integer(self):
        before = len(self.events())
        for value in ("1", 1.5, 1.0, True, False, -1, [1], {"n": 1}):
            with self.subTest(round=value):
                proc = self.verdict(round=value, rc=GATE)
                self.assertIn("data.round must be a non-negative integer", proc.stderr)
                self.assertIn("vocab --shape review-verdict", proc.stderr)
        self.assertEqual(len(self.events()), before)

    def test_vocab_lists_the_verdict_round_as_an_integer(self):
        shape = json.loads(self.journal(
            "--db", self.db, "vocab", "--shape", "review-verdict", rc=OK).stdout)
        self.assertEqual(shape["integers"], ["round"])
        self.assertNotIn("round", shape["required"])

    # `review-disposition` records a finding's state when it is decided (ADR 0014).
    def disposition(self, rc=OK, **data):
        data.setdefault("dispositions", {"src/a.py:12": "fixing"})
        data.setdefault("round", 1)
        return self.append_event("feature/x", "review-disposition", data, rc=rc)

    def test_a_review_disposition_accepts_its_four_states(self):
        self.disposition(dispositions={
            "src/a.py:12": "fixing", "src/b.py:?": "fixed", "c.py:3": "rejected",
            "d.py:4": "deferred",
        }, round=2)
        data = self.data_of()
        self.assertEqual(data["dispositions"]["src/a.py:12"], "fixing")
        self.assertEqual(data["round"], 2)
        self.assertNotIn("note", data)

    def test_a_review_disposition_takes_an_optional_note(self):
        self.disposition(note="the fix is dispatched", round=0)
        self.assertEqual(self.data_of()["note"], "the fix is dispatched")

    def test_a_review_disposition_state_outside_the_vocabulary_is_refused(self):
        for state in ("wontfix", "Fixing", "", None, ["fixed"]):
            with self.subTest(state=state):
                proc = self.disposition(dispositions={"a.py:1": state}, rc=GATE)
                self.assertIn("data.dispositions", proc.stderr)
                self.assertIn("fixing, fixed, rejected, deferred", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_a_review_disposition_without_a_round_is_refused(self):
        proc = self.append_event("feature/x", "review-disposition",
                                 {"dispositions": {"a.py:1": "fixing"}}, rc=GATE)
        self.assertIn("round", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_a_review_disposition_round_must_be_a_non_negative_integer(self):
        for value in ("1", 1.5, 1.0, True, False, -1, [1], {"n": 1}):
            with self.subTest(round=value):
                proc = self.disposition(round=value, rc=GATE)
                self.assertIn("data.round must be a non-negative integer",
                              proc.stderr)
                self.assertIn("vocab --shape review-disposition", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_a_review_disposition_map_must_be_an_object(self):
        self.disposition(dispositions="fixing", rc=GATE)
        self.disposition(dispositions=None, rc=GATE)
        self.assertEqual(self.events(), [])

    def test_a_review_disposition_note_must_be_a_string(self):
        self.disposition(note=["a"], rc=GATE)
        self.assertEqual(self.events(), [])

    # `labels` carries a human name beside a finding key (ADR 0014, amended 0.22.0).
    def test_a_review_disposition_takes_optional_labels(self):
        self.disposition(labels={"src/a.py:12": "null-guard"})
        self.assertEqual(self.data_of()["labels"], {"src/a.py:12": "null-guard"})
        self.disposition()
        self.assertNotIn("labels", self.data_of())

    def test_review_disposition_labels_must_be_an_object(self):
        for value in (["null-guard"], "null-guard", 3, None):
            with self.subTest(labels=value):
                proc = self.disposition(labels=value, rc=GATE)
                self.assertIn("data.labels must be a JSON object", proc.stderr)
                self.assertIn("vocab --shape review-disposition", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_each_review_disposition_label_must_be_a_non_empty_string(self):
        for value in (3, None, ["x"], {"x": 1}, True, "", "   "):
            with self.subTest(label=value):
                proc = self.disposition(labels={"src/a.py:12": value}, rc=GATE)
                self.assertIn(
                    "each value of data.labels must be a non-empty string", proc.stderr)
                self.assertIn("vocab --shape review-disposition", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_vocab_prints_the_labels_rule(self):
        proc = self.journal("--db", self.db, "vocab", "--shape", "review-disposition",
                            rc=OK)
        self.assertEqual(json.loads(proc.stdout)["string_maps"], ["labels"])

    # `source` marks a decision written outside the model's tools (ADR 0015).
    def test_a_gate_decision_takes_a_source_marker(self):
        for source in ("dialog", "shell"):
            with self.subTest(source=source):
                self.append_event("feature/x", "gate-decision", {
                    "gate": "publish", "question": "q", "decision": "publish",
                    "mode": "ask", "raised_by": "user", "source": source,
                }, "--actor", "user")
                self.assertEqual(self.data_of()["source"], source)

    def test_a_source_outside_the_enum_is_refused(self):
        # `read` in any case has its own refusal (#52, TestReadGoIsRetired).
        for source in ("hud", "Dialog", "", None, ["dialog"], True):
            with self.subTest(source=source):
                proc = self.append_event("feature/x", "gate-decision", {
                    "gate": "publish", "question": "q", "decision": "publish",
                    "mode": "ask", "raised_by": "user", "source": source,
                }, "--actor", "user", rc=GATE)
                self.assertIn(
                    "data.source must be one of dialog, shell, question, prompt,",
                    proc.stderr,
                )
        self.assertEqual(self.events(), [])

    # ADR 0023: the recorder's two markers and their key.
    def test_the_recorders_markers_and_the_request_key_are_accepted(self):
        for source in ("question", "prompt"):
            with self.subTest(source=source):
                self.append_event("feature/x", "gate-decision", {
                    "gate": "commit", "question": "q", "decision": "commit",
                    "mode": "ask", "raised_by": "user", "source": source,
                    "request": 7,
                }, "--actor", "user")
                self.assertEqual(self.data_of()["source"], source)
                self.assertEqual(self.data_of()["request"], 7)

    def test_the_read_marker_is_not_in_the_shape(self):
        """#52, ADR 0023 amendment A3: `read` is no marker any more."""
        module = load_journal_module()
        self.assertEqual(module.get_args(module.DecisionSource),
                         ("dialog", "shell", "question", "prompt"))
        self.assertNotIn("witness", module.EVENT_SHAPES["gate-decision"]["integers"])
        self.assertNotIn("words", module.EVENT_SHAPES["gate-decision"]["strings"])

    def test_request_must_be_a_non_negative_integer(self):
        for value in ("3", -1, True, 1.5, None):
            with self.subTest(value=value):
                proc = self.append_event("feature/x", "gate-decision", {
                    "gate": "scope", "question": "q", "decision": "d",
                    "mode": "ask", "request": value,
                }, rc=GATE)
                self.assertIn("data.request must be a non-negative integer",
                              proc.stderr)
        self.assertEqual(self.events(), [])

    # `route-and-map` records the computed UI flag of the touched files (ADR 0031).
    def map_entry(self, ui, stream="feature/x", rc=OK):
        return self.append_event(stream, "phase-entered", {
            "phase": "route-and-map", "skipped": ["workspace"],
            "signals": {"source": "regex"}, "ui": ui}, rc=rc)

    def test_a_phase_entered_takes_a_ui_flag_of_true_or_false(self):
        for flag in (True, False):
            with self.subTest(ui=flag):
                stream = f"feature/ui-{str(flag).lower()}"
                self.map_entry(flag, stream)
                self.assertIs(self.data_of(stream)["ui"], flag)

    def test_a_ui_flag_that_is_not_a_json_boolean_is_refused(self):
        """An enum of the two JSON values would take `1` and `0`: Python counts them
        equal to `True` and `False`."""
        for value in (1, 0, "true", None):
            with self.subTest(ui=value):
                proc = self.map_entry(value, rc=GATE)
                self.assertIn("phase-entered: data.ui must be true or false, got "
                              + json.dumps(value), proc.stderr)
                self.assertIn("vocab --shape phase-entered", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_vocab_prints_the_ui_rule(self):
        proc = self.journal("--db", self.db, "vocab", "--shape", "phase-entered",
                            rc=OK)
        self.assertEqual(json.loads(proc.stdout)["booleans"], ["ui"])

    # Every key of a finding map is a location (ADR 0014, amended 0.23.0).
    FREE_LABELS = ("F21", "flush-older-sync")

    def finding_map_appends(self, key):
        """One append per map that is keyed by a finding, each naming ``key``."""
        return [
            ("review-disposition.dispositions", "review-disposition",
             {"dispositions": {key: "fixing"}, "round": 1}),
            ("review-disposition.labels", "review-disposition",
             {"dispositions": {"src/a.ts:3": "fixing"}, "round": 1,
              "labels": {key: "a name"}}),
            ("review-verdict.dispositions", "review-verdict",
             {"verdict": "not-ready", "dispositions": {key: "fixed"}}),
        ]

    def test_a_free_label_key_is_refused_in_every_finding_map(self):
        for label in self.FREE_LABELS:
            for where, etype, data in self.finding_map_appends(label):
                with self.subTest(map=where, key=label):
                    proc = self.append_event("feature/x", etype, data, rc=GATE)
                    field = where.split(".", 1)[1]
                    self.assertIn(f"data.{field} has 1 key(s) that are not a finding "
                                  f"location: \"{label}\"", proc.stderr)
                    self.assertIn("`<path>:<line|?>`", proc.stderr)
                    self.assertIn("labels", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_location_keys_are_accepted_in_every_finding_map(self):
        for key in ("./src/a.ts:3", "src/a.ts:?", "src/a.ts:12"):
            for where, etype, data in self.finding_map_appends(key):
                with self.subTest(map=where, key=key):
                    self.append_event("feature/x", etype, data)
                    self.assertEqual(self.events()[-1]["type"], etype)

    def test_force_does_not_waive_the_location_key(self):
        for where, etype, data in self.finding_map_appends("F21"):
            with self.subTest(map=where):
                self.append_event("feature/x", etype, data, "--force",
                                  "--force-reason", "testing", rc=GATE)
        self.assertEqual(self.events(), [])

    def test_the_refusal_names_five_bad_keys_and_counts_the_rest(self):
        bad = {f"F{n}": "fixing" for n in range(1, 8)}
        bad["src/a.ts:3"] = "fixing"
        proc = self.disposition(dispositions=bad, rc=GATE)
        self.assertIn("data.dispositions has 7 key(s)", proc.stderr)
        self.assertIn('"F5" and 2 more', proc.stderr)
        self.assertNotIn('"F6"', proc.stderr)
        self.assertNotIn("src/a.ts:3", proc.stderr.split("`<path>")[0])

    def test_an_imported_free_label_key_is_not_checked_again(self):
        raw = self.root / "old.jsonl"
        raw.write_text(json.dumps({
            "stream": "feature/x", "version": 1, "type": "review-disposition",
            "data": {"dispositions": {"F21": "fixing"}, "round": 1},
            "ts": "2026-10-01T09:00:00+00:00", "actor": "orchestrator",
        }) + "\n", encoding="utf-8")
        self.journal("--db", self.db, "import", raw, rc=OK)
        self.assertEqual(self.data_of()["dispositions"], {"F21": "fixing"})

    def test_a_review_disposition_implies_no_phase(self):
        """`fixing` is appended in the fix round, back in implement: an implied review
        would move the phase on every dispatch (ADR 0014)."""
        self.append_event("feature/x", "flow-started", {"request": "build it"})
        self.disposition()
        self.assertIsNone(self.status_json()["features"][0]["current"])
        self.append_event("feature/x", "verify-run",
                          {"commands": [{"cmd": "make test", "exit": 0}],
                           "outcome": "pass", "task_ids": ["T001"]})
        self.disposition(dispositions={"src/a.py:12": "fixed"})
        current = self.status_json()["features"][0]["current"]
        self.assertEqual(current["phase"], "implement")
        self.assertEqual([e["type"] for e in self.events("feature/x")], [
            "flow-started", "review-disposition", "phase-entered", "verify-run",
            "review-disposition",
        ])

    def test_force_does_not_waive_the_string_rule(self):
        self.append_event("feature/x", "gate-decision", {
            "gate": "publish", "question": "q", "decision": ["publish"], "mode": "ask",
        }, "--force", "--force-reason", "testing", rc=GATE)
        self.assertEqual(self.events(), [])

    def test_a_shapeless_type_accepts_any_payload(self):
        self.append_event("watch/group-project!42", "baseline", {"iid": 42})
        self.assertEqual(len(self.events("watch/group-project!42")), 1)

    def test_import_bypasses_the_shape(self):
        """History replay must not be re-judged by today's shapes."""
        raw = self.root / "raw.jsonl"
        raw.write_text(json.dumps({
            "stream": "feature/z", "version": 1, "type": "gate-decision",
            "data": {"chosen": "sqlite"}, "ts": "2026-08-20T10:00:00+00:00",
            "actor": "sess-9",
        }) + "\n", encoding="utf-8")
        self.journal("--db", self.db, "import", raw, rc=OK)
        events = self.events("feature/z")
        self.assertEqual(events[0]["data"], {"chosen": "sqlite"})
        self.assertEqual(events[0]["actor"], "sess-9")


class TestIsLocationKey(unittest.TestCase):
    """The HUD's `parseLocation` grammar (shipgate-hud hooks/review.ts), in Python."""

    def setUp(self):
        self.journal = load_journal_module()

    def test_locations(self):
        for key in ("src/a.ts:3", "src/a.ts:?", "./src/a.ts:3", "././a.py:0",
                    "a:1", "C:/x/a.ts:12", "src/a b.ts:7", "a.ts:3:4", "/abs/a.ts:?"):
            with self.subTest(key=key):
                self.assertTrue(self.journal.is_location_key(key))

    def test_not_locations(self):
        for key in ("F21", "flush-older-sync", "", ":3", "./:3", "././:?",
                    "src/a.ts", "src/a.ts:", "src/a.ts:3a", "src/a.ts:-1",
                    "src/a.ts:??", "src/a.ts: 3", "src/a.ts:3 ", "src/a.ts:3\n",
                    "src/a.ts:\u0663", "src/a.ts:3:x", None, 3):
            with self.subTest(key=key):
                self.assertFalse(self.journal.is_location_key(key))


class TestTerminalPayloads(JournalTestCase):
    """T003, FR-021: `flow-completed` and `flow-abandoned` take `reason`, `evidence` and
    `url`, none required, so an old append still works."""

    def setUp(self):
        super().setUp()
        self.init_db()
        self.append_event("feature/x", "flow-started", {"request": "x"})

    def test_an_empty_payload_still_closes_a_stream(self):
        for etype in ("flow-completed", "flow-abandoned"):
            with self.subTest(etype=etype):
                self.append_event("feature/x", etype, {})

    def test_the_three_string_keys_are_kept(self):
        data = {"reason": "merged", "evidence": "forge gh: MERGED 1a2b3c4",
                "url": "https://forge.invalid/o/r/pull/7"}
        self.append_event("feature/x", "flow-completed", data)
        self.assertEqual(self.events("feature/x")[-1]["data"], data)

    def test_a_list_reason_is_refused(self):
        for etype in ("flow-completed", "flow-abandoned"):
            with self.subTest(etype=etype):
                proc = self.append_event("feature/x", etype, {"reason": ["merged"]},
                                         rc=GATE)
                self.assertIn("data.reason must be a string", proc.stderr)

    def test_vocab_prints_the_shape(self):
        out = self.journal("vocab", "--shape", "flow-completed", rc=OK).stdout
        self.assertEqual(json.loads(out)["strings"], ["reason", "evidence", "url"])


class TestSessionEndedShape(JournalTestCase):
    """#85 T034 (shipgate ADR 0051 §6): the SessionEnd hook's row on the meta stream.
    `session` and `complete` are required; `reason` is one of Claude Code's five words;
    `context_max` and `context_last` are integers of 0 or more; `complete` is a JSON
    boolean."""

    VALID = {"session": "session-a", "reason": "other", "context_max": 612345,
             "context_last": 98765, "complete": True}

    def setUp(self):
        super().setUp()
        self.init_db()

    def end(self, data, rc=OK):
        return self.append_event("shipgate", "session-ended", data, "--actor", "hook",
                                 rc=rc)

    def test_a_valid_row_is_stored_as_written(self):
        for reason in ("clear", "resume", "logout", "prompt_input_exit", "other"):
            with self.subTest(reason=reason):
                self.end(dict(self.VALID, reason=reason))
                self.assertEqual(self.events("shipgate")[-1]["data"],
                                 dict(self.VALID, reason=reason))

    def test_a_row_with_no_measure_is_valid(self):
        """No usage record found, or a transcript that cannot be read."""
        data = {"session": "session-a", "reason": "clear", "complete": False}
        self.end(data)
        self.assertEqual(self.events("shipgate")[-1]["data"], data)

    def test_a_missing_session_or_complete_is_refused(self):
        for key in ("session", "complete"):
            with self.subTest(missing=key):
                data = {k: v for k, v in self.VALID.items() if k != key}
                proc = self.end(data, rc=GATE)
                self.assertIn("session-ended is missing required data key(s): " + key,
                              proc.stderr)
        self.assertEqual(self.events(), [])

    def test_a_reason_outside_the_five_is_refused(self):
        for reason in ("exit", "", "Other", ["clear"]):
            with self.subTest(reason=reason):
                proc = self.end(dict(self.VALID, reason=reason), rc=GATE)
                self.assertIn("session-ended: data.reason must be one of", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_a_context_that_is_no_count_is_refused(self):
        for key in ("context_max", "context_last"):
            for value in (-1, "612345", 1.5, True, None):
                with self.subTest(key=key, value=value):
                    proc = self.end(dict(self.VALID, **{key: value}), rc=GATE)
                    self.assertIn(f"session-ended: data.{key} must be a non-negative "
                                  "integer", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_complete_must_be_a_json_boolean(self):
        for value in (1, 0, "true"):
            with self.subTest(complete=value):
                proc = self.end(dict(self.VALID, complete=value), rc=GATE)
                self.assertIn("session-ended: data.complete must be true or false, got "
                              + json.dumps(value), proc.stderr)
        self.assertEqual(self.events(), [])

    def test_a_session_that_is_no_string_is_refused(self):
        proc = self.end(dict(self.VALID, session=7), rc=GATE)
        self.assertIn("session-ended: data.session must be a string", proc.stderr)

    def test_a_row_of_0_58_0_is_stored_as_written(self):
        """#142 T007: a row written before 0.59.0 holds no `models` and no `plugin`."""
        data = {"session": "session-a", "reason": "prompt_input_exit",
                "context_max": 612345, "context_last": 98765, "complete": True}
        self.end(data)
        self.assertEqual(self.events("shipgate")[-1]["data"], data)

    def test_a_row_with_models_and_plugin_is_stored_as_written(self):
        """#142 T007 (ADR 0051 amendment §5)."""
        data = dict(self.VALID, plugin="0.59.0", models=[
            {"id": "claude-opus-5-5", "responses": 212},
            {"id": "other", "responses": 0},
        ])
        self.end(data)
        self.assertEqual(self.events("shipgate")[-1]["data"], data)
        self.end(dict(self.VALID, models=[], plugin="x" * 40))
        self.assertEqual(self.events("shipgate")[-1]["data"]["plugin"], "x" * 40)

    def test_models_that_is_no_list_is_refused(self):
        for value in ({"id": "other", "responses": 1}, "claude-opus-5-5", 3, None):
            with self.subTest(models=value):
                proc = self.end(dict(self.VALID, models=value), rc=GATE)
                self.assertIn("session-ended: data.models must be a list", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_an_entry_that_is_no_object_is_refused(self):
        for value in ("claude-opus-5-5", ["claude-opus-5-5", 3], 3, None):
            with self.subTest(entry=value):
                proc = self.end(dict(self.VALID, models=[value]), rc=GATE)
                self.assertIn("session-ended: data.models[0] must be a JSON object",
                              proc.stderr)
        self.assertEqual(self.events(), [])

    def test_an_entry_with_no_id_or_no_responses_is_refused(self):
        for key in ("id", "responses"):
            with self.subTest(missing=key):
                entry = {k: v for k, v in {"id": "other", "responses": 1}.items()
                         if k != key}
                proc = self.end(dict(self.VALID, models=[entry]), rc=GATE)
                self.assertIn("session-ended: data.models[0] is missing required "
                              "key(s): " + key, proc.stderr)
        self.assertEqual(self.events(), [])

    def test_an_id_that_is_no_short_string_is_refused(self):
        good = {"id": "other", "responses": 1}
        proc = self.end(dict(self.VALID, models=[good, {"id": "x" * 41,
                                                        "responses": 1}]), rc=GATE)
        self.assertIn("session-ended: data.models[1].id must be at most 40 characters, "
                      "got 41", proc.stderr)
        for value in (7, ["claude-opus-5-5"], {"id": "other"}):
            with self.subTest(id=value):
                proc = self.end(dict(self.VALID, models=[{"id": value,
                                                          "responses": 1}]), rc=GATE)
                self.assertIn("session-ended: data.models[0].id must be a string",
                              proc.stderr)
        self.assertEqual(self.events(), [])

    def test_responses_that_is_no_count_is_refused(self):
        for value in (-1, True, False, 1.5, "3"):
            with self.subTest(responses=value):
                proc = self.end(dict(self.VALID, models=[{"id": "other",
                                                          "responses": value}]),
                                rc=GATE)
                self.assertIn("session-ended: data.models[0].responses must be a "
                              "non-negative integer", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_a_plugin_that_is_no_short_string_is_refused(self):
        proc = self.end(dict(self.VALID, plugin="x" * 41), rc=GATE)
        self.assertIn("session-ended: data.plugin must be at most 40 characters, got 41",
                      proc.stderr)
        for value in (59, ["0.59.0"], {"version": "0.59.0"}, True):
            with self.subTest(plugin=value):
                proc = self.end(dict(self.VALID, plugin=value), rc=GATE)
                self.assertIn("session-ended: data.plugin must be a string", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_vocab_prints_the_shape(self):
        out = self.journal("--db", self.db, "vocab", "--shape", "session-ended",
                           rc=OK).stdout
        self.assertEqual(json.loads(out), {
            "required": ["session", "complete"],
            "enums": {"reason": ["clear", "resume", "logout", "prompt_input_exit",
                                 "other"]},
            "strings": ["session", "plugin"],
            "max_chars": {"plugin": 40},
            "integers": ["context_max", "context_last"],
            "booleans": ["complete"],
            "list_objects": {"models": {
                "required": ["id", "responses"],
                "strings": ["id"],
                "max_chars": {"id": 40},
                "integers": ["responses"],
            }},
        })


class TestHandoffAdvisedShape(JournalTestCase):
    """#167 T010 (ADR 0022 amendment B, FR-007): the row of a lead's context line, on the
    meta stream: the session, the stream, the tokens and the threshold."""

    VALID = {"session": "session-a", "stream": "chore/lead", "tokens": 612345,
             "threshold": 500000}

    def setUp(self):
        super().setUp()
        self.init_db()

    def advise(self, data, rc=OK):
        return self.append_event("shipgate", "handoff-advised", data, "--actor", "hook",
                                 rc=rc)

    def test_a_valid_row_is_stored_as_written(self):
        self.advise(self.VALID)
        row = self.events("shipgate")[-1]
        self.assertEqual((row["data"], row["actor"]), (self.VALID, "hook"))

    def test_each_missing_key_is_refused(self):
        for key in self.VALID:
            absent = {k: v for k, v in self.VALID.items() if k != key}
            for data in (absent, dict(self.VALID, **{key: None})):
                with self.subTest(missing=key, data=data):
                    proc = self.advise(data, rc=GATE)
                    self.assertIn("handoff-advised is missing required data key(s): "
                                  + key, proc.stderr)
        self.assertEqual(self.events(), [])

    def test_a_name_that_is_no_string_is_refused(self):
        for key in ("session", "stream"):
            for value in (7, ["session-a"], True):
                with self.subTest(key=key, value=value):
                    proc = self.advise(dict(self.VALID, **{key: value}), rc=GATE)
                    self.assertIn(f"handoff-advised: data.{key} must be a string",
                                  proc.stderr)
        self.assertEqual(self.events(), [])

    def test_a_number_that_is_no_count_is_refused(self):
        for key in ("tokens", "threshold"):
            for value in (-1, "612345", 1.5, True):
                with self.subTest(key=key, value=value):
                    proc = self.advise(dict(self.VALID, **{key: value}), rc=GATE)
                    self.assertIn(f"handoff-advised: data.{key} must be a non-negative "
                                  "integer", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_vocab_lists_the_type_and_prints_the_shape(self):
        listed = self.journal("--db", self.db, "vocab", rc=OK).stdout
        self.assertIn("handoff-advised", listed)
        out = self.journal("--db", self.db, "vocab", "--shape", "handoff-advised",
                           rc=OK).stdout
        self.assertEqual(json.loads(out), {
            "required": ["session", "stream", "tokens", "threshold"],
            "strings": ["session", "stream"],
            "integers": ["tokens", "threshold"],
        })


class TestVerifyRunShape(JournalTestCase):
    """#27 T021 (SC-004, ADR 0033): a `verify-run` names its commands, each with `cmd`
    and `exit`; the journal derives `outcome` from the exits and refuses one that
    disagrees. `--force` waives none of it: these rules decide whether the row can be
    read at all."""

    FORCE = ("--force", "--force-reason", "a test of the force path")

    def setUp(self):
        super().setUp()
        self.init_db()

    def verify(self, data, *args, rc=OK):
        return self.append_event("feature/x", "verify-run", data, *args, rc=rc)

    def test_no_commands_key_is_refused(self):
        for args in ((), self.FORCE):
            with self.subTest(args=args):
                proc = self.verify({"outcome": "pass", "task_ids": ["T001"]}, *args,
                                   rc=GATE)
                self.assertIn("missing required data key(s): commands", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_an_item_that_names_no_run_is_refused(self):
        for item, word in (({"cmd": "", "exit": 0}, "cmd"),
                           ({"exit": 0}, "cmd"),
                           ({"cmd": "make test"}, "exit"),
                           ({"cmd": 5, "exit": 0}, "must be a string"),
                           ({"cmd": "make test", "exit": -1}, "non-negative integer"),
                           ({"cmd": "make test", "exit": True}, "non-negative integer"),
                           ({"cmd": "make test", "exit": "0"}, "non-negative integer"),
                           ({"cmd": "make test", "exit": 1.0}, "non-negative integer"),
                           ("make test", "must be a JSON object")):
            with self.subTest(item=item):
                proc = self.verify({"commands": [item], "task_ids": ["T001"]}, rc=GATE)
                self.assertIn(word, proc.stderr)
                self.assertIn("data.commands[0]", proc.stderr)
        proc = self.verify({"commands": {"cmd": "make test", "exit": 0},
                            "task_ids": ["T001"]}, rc=GATE)
        self.assertIn("data.commands must be a list", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_an_absent_outcome_is_derived_from_the_exits(self):
        self.verify({"commands": [{"cmd": "make test", "exit": 0},
                                  {"cmd": "make lint", "exit": 0}], "task_ids": ["T001"]})
        self.assertEqual(self.events()[-1]["data"]["outcome"], "pass")
        self.verify({"commands": [{"cmd": "make test", "exit": 0},
                                  {"cmd": "make lint", "exit": 2}], "task_ids": ["T001"]})
        self.assertEqual(self.events()[-1]["data"]["outcome"], "fail")

    def test_an_outcome_that_agrees_with_the_exits_is_kept(self):
        self.verify({"commands": [{"cmd": "make test", "exit": 1}], "outcome": "fail",
                     "task_ids": ["T001"]})
        self.assertEqual(self.events()[-1]["data"]["outcome"], "fail")

    def test_an_outcome_that_disagrees_with_the_exits_is_refused(self):
        for args in ((), self.FORCE):
            with self.subTest(args=args):
                proc = self.verify({"commands": [{"cmd": "make test", "exit": 0},
                                                 {"cmd": "make lint", "exit": 1}],
                                    "outcome": "pass", "task_ids": ["T001"]}, *args,
                                   rc=GATE)
                message = proc.stderr.strip()
                self.assertEqual(len(message.splitlines()), 1, message)
                self.assertIn("data.outcome is 'pass'", message)
                self.assertIn("exit 0, 1", message)
                proc = self.verify({"commands": [{"cmd": "make test", "exit": 0}],
                                    "outcome": "fail", "task_ids": ["T001"]}, *args,
                                   rc=GATE)
                self.assertIn("data.outcome is 'fail'", proc.stderr)
                self.assertIn("exit 0", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_an_alias_of_outcome_is_checked_too(self):
        proc = self.verify({"commands": [{"cmd": "make test", "exit": 3}],
                            "result": "pass", "tasks": ["T001"]}, rc=GATE)
        self.assertIn("exit 3", proc.stderr)

    def test_an_empty_list_needs_an_outcome(self):
        """The way out for a check that is no Bash command (FR-006)."""
        for args in ((), self.FORCE):
            with self.subTest(args=args):
                proc = self.verify({"commands": [], "task_ids": ["T001"]}, *args,
                                   rc=GATE)
                message = proc.stderr.strip()
                self.assertEqual(len(message.splitlines()), 1, message)
                self.assertIn("data.commands is empty", message)
                self.assertIn("data.outcome", message)
        self.assertEqual(self.events(), [])
        self.verify({"commands": [], "outcome": "pass", "scope": "the page by hand",
                     "task_ids": ["T001"]})
        self.assertEqual(self.events()[-1]["data"]["outcome"], "pass")

    def test_the_other_keys_of_an_item_are_kept(self):
        self.verify({"commands": [{"cmd": "make test", "exit": 0, "tail": "9 passed",
                                   "ran": "2026-11-25T10:00:00Z"}],
                     "task_ids": ["T001"]})
        self.assertEqual(self.events()[-1]["data"]["commands"], [
            {"cmd": "make test", "exit": 0, "tail": "9 passed",
             "ran": "2026-11-25T10:00:00Z"}])

    def test_vocab_prints_the_new_shape(self):
        proc = self.journal("--db", self.db, "vocab", "--shape", "verify-run", rc=OK)
        self.assertEqual(json.loads(proc.stdout), {
            "required": ["task_ids", "commands"],
            "enums": {"outcome": ["pass", "fail"]},
            "lists": ["task_ids", "commands"],
            "aliases": {"result": "outcome", "tasks": "task_ids"},
            "list_objects": {
                "commands": {"required": ["cmd", "exit"], "strings": ["cmd"],
                             "integers": ["exit"]},
            },
        })



# #34 (shrunk), ADR 0047: a deviation names its kind. The plugin's own kinds, as
# `vocab --shape deviation` prints them; the set stays open. #138 (ADR 0053) adds
# `lead-stream`, the mark that converts an existing stream into a lead stream.
PLUGIN_KINDS = (
    "scope", "plan-change", "design-change", "record-correction", "report-to",
    "branch-moved", "workflow-fallback", "workflow-script-inline", "style-missing",
    "gate-waived", "screens-waived", "signals-missing", "lead-stream",
)


class TestDeviationKind(JournalTestCase):
    """`append` refuses a `deviation` with no `kind`, writes nothing, and names the kinds."""

    def setUp(self):
        super().setUp()
        self.init_db()

    def assert_refusal(self, proc):
        self.assertIn("data.kind", proc.stderr)
        for kind in ("scope", "plan-change", "report-to", "gate-waived"):
            self.assertIn(kind, proc.stderr)
        self.assertIn("any other short slug is accepted", proc.stderr)
        self.assertIn("This event was not written", proc.stderr)
        self.assertIn("vocab --shape deviation", proc.stderr)

    def test_a_deviation_with_no_kind_is_refused_and_writes_nothing(self):
        proc = self.append_event("feature/x", "deviation", {"note": "n"}, rc=GATE)
        self.assert_refusal(proc)
        self.assertEqual(self.events(), [])

    def test_a_blank_or_non_string_kind_is_refused(self):
        for kind in ("", "   ", 7, None, ["scope"]):
            with self.subTest(kind=kind):
                proc = self.append_event(
                    "feature/x", "deviation", {"note": "n", "kind": kind}, rc=GATE
                )
                self.assert_refusal(proc)
        self.assertEqual(self.events(), [])

    def test_one_refusal_names_every_missing_key(self):
        """Review round 1: a deviation with neither note nor kind recovers in one retry."""
        proc = self.append_event("feature/x", "deviation", {}, rc=GATE)
        self.assert_refusal(proc)
        self.assertIn("data.note is missing too", proc.stderr)

    def test_every_open_values_key_is_required_and_a_string(self):
        """Review round 1: `open_values` implies a required string key, in every shape."""
        shapes = load_journal_module().EVENT_SHAPES
        for event_type, shape in shapes.items():
            for key in shape.get("open_values", {}):
                with self.subTest(event_type=event_type, key=key):
                    self.assertIn(key, shape.get("required", []))
                    self.assertIn(key, shape.get("strings", []))
                    self.assertIsInstance(shape["open_values"][key], tuple)
                    self.assertTrue(shape["open_values"][key])

    def test_an_open_values_key_is_checked_even_when_not_listed_as_required(self):
        j = load_journal_module()
        shape = {"open_values": {"kind": ("a",)}, "strings": ["kind"]}
        with self.assertRaises(j.GateViolation):
            j.check_open_values("deviation", {"note": "n"}, shape)

    def test_the_plugin_kinds_reuse_the_named_constants(self):
        j = load_journal_module()
        for name in ("GATE_WAIVED", "SCREENS_WAIVED", "SIGNALS_MISSING_KIND",
                     "STYLE_MISSING_KIND", "LEAD_STREAM_KIND"):
            with self.subTest(name=name):
                self.assertIn(getattr(j, name), j.DEVIATION_KINDS)

    def test_force_does_not_waive_the_kind(self):
        proc = self.append_event("feature/x", "deviation", {"note": "n"}, "--force",
                                 "--force-reason", "testing", rc=GATE)
        self.assert_refusal(proc)
        self.assertEqual(self.events(), [])

    def test_any_short_slug_is_accepted_and_stored_trimmed(self):
        self.append_event("feature/x", "deviation", {"note": "n", "kind": " my-own-kind "})
        self.assertEqual(self.events()[-1]["data"]["kind"], "my-own-kind")

    def test_each_plugin_kind_is_accepted(self):
        for kind in PLUGIN_KINDS:
            with self.subTest(kind=kind):
                data = {"note": "a reason", "kind": kind}
                if kind in ("gate-waived", "screens-waived"):
                    data["task_ids"] = ["T001"]
                self.append_event("feature/x", "deviation", data)

    def test_vocab_names_kind_as_required_and_lists_the_plugin_kinds(self):
        proc = self.journal("--db", self.db, "vocab", "--shape", "deviation", rc=OK)
        shape = json.loads(proc.stdout)
        self.assertIn("kind", shape["required"])
        self.assertEqual(tuple(shape["open_values"]["kind"]), PLUGIN_KINDS)

    def test_a_refused_batch_line_stops_the_batch_and_names_the_line(self):
        lines = [
            json.dumps({"type": "deviation", "data": {"note": "one", "kind": "scope"}}),
            json.dumps({"type": "deviation", "data": {"note": "two"}}),
            json.dumps({"type": "deviation", "data": {"note": "three", "kind": "scope"}}),
        ]
        proc = subprocess.run(
            [sys.executable, str(JOURNAL), "--db", str(self.db), "append",
             "--stream", "feature/x", "--batch"],
            input="".join(line + "\n" for line in lines),
            capture_output=True, text=True, cwd=str(self.root), env=journal_env(),
        )
        self.assertEqual(proc.returncode, GATE, proc.stderr)
        self.assertIn("line 2: deviation: data.kind", proc.stderr)
        self.assertIn("This event was not written", proc.stderr)
        self.assertNotIn("Nothing was written", proc.stderr)
        self.assertEqual([e["data"]["note"] for e in self.events()], ["one"])


class TestLegacyDeviationWithNoKind(JournalTestCase):
    """A row written before ADR 0047 with no kind stays readable everywhere."""

    S = "feature/x"

    def setUp(self):
        super().setUp()
        self.init_db()
        self.append_event(self.S, "flow-started", {"request": "build it"})
        self.append_event(self.S, "design-committed", {"worklog": "docs/prd/x.worklog.md"})
        from test_journal import insert_legacy_row
        insert_legacy_row(self.db, self.S, "deviation", {"note": "an old row"},
                          "orchestrator")

    def test_every_read_path_reads_the_row(self):
        for argv in (
            ("status",), ("status", "--json"), ("status", "--all"),
            ("position", "--stream", self.S, "--json"), ("position", "--stream", self.S),
            ("digest", "--stream", self.S), ("digest", "--stream", self.S, "--json"),
            ("handoff", "--stream", self.S), ("stats",), ("stats", "--json"),
            ("log", "--json"), ("streams", "--open"),
        ):
            with self.subTest(argv=argv):
                self.journal("--db", self.db, *argv, rc=OK)

    def test_the_digest_and_stats_show_the_row(self):
        digest = json.loads(self.journal("--db", self.db, "digest", "--stream", self.S,
                                         "--json", rc=OK).stdout)
        self.assertIn("an old row", [i["text"] for i in digest["deviations"]["items"]])
        stats = json.loads(self.journal("--db", self.db, "stats", "--json", rc=OK).stdout)
        self.assertEqual(stats["totals"]["deviation_kinds"], {"-": 1})

    def test_the_hud_trace_leaves_the_row_out(self):
        position = json.loads(self.journal("--db", self.db, "position", "--stream", self.S,
                                           "--json", rc=OK).stdout)
        self.assertEqual(position["trace"]["signals_missing"], [])

    def test_a_new_row_on_the_same_stream_still_needs_a_kind(self):
        self.append_event(self.S, "deviation", {"note": "new"}, rc=GATE)
        self.append_event(self.S, "deviation", {"note": "new", "kind": "scope"})


# #138 T010 (ADR 0053, ADR 0054): the lead's contract.
LEAD_STREAM = "chore/lead"
BUILD_EVIDENCE = (
    "clarify-passed", "design-committed", "design-queued", "task-done", "verify-run",
    "review-verdict", "review-disposition", "mr-opened", "capture-done", "bug-reproduced",
    "debug-root-cause",
)


class TestLeadShapes(JournalTestCase):
    """`flow-started.kind`, the `lead-stream` kind, `brief-sent`, `next-step` and
    `gate-decision.stream`. A shape refuses on any stream, with or without `--force`; the
    rows that pass land on a lead stream, the only stream that takes the two new types."""

    def setUp(self):
        super().setUp()
        self.init_db()
        self.append_event(LEAD_STREAM, "flow-started",
                          {"request": "run the child streams", "kind": "lead"})

    def data_of(self, stream=LEAD_STREAM):
        return self.events(stream)[-1]["data"]

    def refused(self, event_type, data, words):
        for args in ((), ("--force", "--force-reason", "a test of the force path")):
            with self.subTest(event_type=event_type, data=data, args=args):
                proc = self.append_event(LEAD_STREAM, event_type, data, *args, rc=GATE)
                self.assertIn(words, proc.stderr)

    def test_the_constants(self):
        j = load_journal_module()
        self.assertEqual((j.LEAD_KIND, j.LEAD_STREAM_KIND), ("lead", "lead-stream"))
        self.assertEqual(j.BUILD_EVIDENCE_TYPES, BUILD_EVIDENCE)
        self.assertIn(j.LEAD_STREAM_KIND, j.DEVIATION_KINDS)
        for event_type in (*BUILD_EVIDENCE, "brief-sent", "next-step"):
            with self.subTest(event_type=event_type):
                self.assertIn(event_type, j.EVENT_VOCABULARY)

    def test_flow_started_takes_kind_lead_only(self):
        self.assertEqual(self.events(LEAD_STREAM)[0]["data"]["kind"], "lead")
        for kind in ("work", "Lead", " lead", "", 1, ["lead"]):
            self.refused("flow-started", {"request": "x", "kind": kind},
                         "data.kind must be one of lead")
        self.assertEqual(len(self.events(LEAD_STREAM)), 1)

    def test_brief_sent_requires_stream(self):
        for data in ({}, {"brief": "briefs/x.md", "role": "build"}, {"stream": ""}):
            self.refused("brief-sent", data,
                         "brief-sent is missing required data key(s): stream")
        self.append_event(LEAD_STREAM, "brief-sent", {"stream": "feature/x"})
        self.assertEqual(self.data_of(), {"stream": "feature/x"})

    def test_brief_sent_takes_strings_and_a_closed_role(self):
        for key in ("stream", "brief", "note"):
            self.refused("brief-sent", {"stream": "feature/x", key: 7},
                         f"data.{key} must be a string")
        self.refused("brief-sent", {"stream": "feature/x", "role": "review"},
                     "data.role must be one of analysis, design, build")
        for role in ("analysis", "design", "build"):
            with self.subTest(role=role):
                data = {"stream": "feature/x", "brief": "briefs/x.md", "role": role,
                        "note": "the child's whole context"}
                self.append_event(LEAD_STREAM, "brief-sent", data)
                self.assertEqual(self.data_of(), data)

    def test_next_step_requires_note(self):
        for data in ({}, {"stream": "feature/x", "waits_for": "user"}, {"note": ""}):
            self.refused("next-step", data,
                         "next-step is missing required data key(s): note")
        self.append_event(LEAD_STREAM, "next-step", {"note": "plan the next batch"})
        self.assertEqual(self.data_of(), {"note": "plan the next batch"})

    def test_next_step_takes_strings_a_list_of_refs_and_a_closed_waits_for(self):
        for key in ("stream", "note"):
            self.refused("next-step", {"note": "n", key: 7}, f"data.{key} must be a string")
        self.refused("next-step", {"note": "n", "refs": "docs/plan.md"},
                     "data.refs must be a list")
        self.refused("next-step", {"note": "n", "waits_for": "nobody"},
                     "data.waits_for must be one of user, lead, session, merge")
        for waits_for in ("user", "lead", "session", "merge"):
            with self.subTest(waits_for=waits_for):
                data = {"stream": "feature/x", "waits_for": waits_for,
                        "note": "the next step", "refs": ["docs/plan.md"]}
                self.append_event(LEAD_STREAM, "next-step", data)
                self.assertEqual(self.data_of(), data)

    def test_gate_decision_takes_a_stream_string(self):
        decision = {"gate": "design", "question": "accept the child's design?",
                    "decision": "accepted", "mode": "executive"}
        self.refused("gate-decision", {**decision, "stream": 7},
                     "data.stream must be a string")
        self.append_event(LEAD_STREAM, "gate-decision", {**decision, "stream": "feature/x"})
        self.assertEqual(self.data_of()["stream"], "feature/x")

    DECISION = {"gate": "design", "question": "accept the child's design?",
                "decision": "accepted", "mode": "executive"}

    def test_a_padded_stream_is_stored_trimmed(self):
        """Review round 1, F4: a padded child name would make a ghost child beside the
        real one, so each of the three types stores it trimmed."""
        for event_type, data in (
                ("brief-sent", {"stream": " feature/x\t"}),
                ("next-step", {"stream": "  feature/x ", "note": "n"}),
                ("gate-decision", {**self.DECISION, "stream": "\nfeature/x  "})):
            with self.subTest(event_type=event_type):
                self.append_event(LEAD_STREAM, event_type, data)
                self.assertEqual(self.data_of()["stream"], "feature/x")

    def test_a_padded_next_step_note_is_stored_trimmed(self):
        self.append_event(LEAD_STREAM, "next-step", {"note": "  plan the next batch \n"})
        self.assertEqual(self.data_of(), {"note": "plan the next batch"})

    def test_a_blank_child_name_or_note_is_refused(self):
        """Review round 1, F4: the refusal names the key, and `--force` does not waive
        it. A `stream` of `next-step` and `gate-decision` is optional, but one that is
        present is not blank."""
        for event_type, data, key in (
                ("brief-sent", {"stream": "   "}, "stream"),
                ("next-step", {"note": " \t "}, "note"),
                ("next-step", {"note": "n", "stream": ""}, "stream"),
                ("next-step", {"note": "n", "stream": "  "}, "stream"),
                ("gate-decision", {**self.DECISION, "stream": ""}, "stream"),
                ("gate-decision", {**self.DECISION, "stream": " \n "}, "stream")):
            self.refused(event_type, data, f"{event_type}: data.{key} is blank")
        self.assertEqual(len(self.events(LEAD_STREAM)), 1)

    def test_vocab_prints_the_trimmed_keys(self):
        for event_type, keys in (("brief-sent", ["stream"]),
                                 ("next-step", ["stream", "note"]),
                                 ("gate-decision", ["stream"])):
            with self.subTest(event_type=event_type):
                proc = self.journal("--db", self.db, "vocab", "--shape", event_type, rc=OK)
                self.assertEqual(json.loads(proc.stdout)["trimmed"], keys)

    def test_the_payload_cap_holds_for_both_types(self):
        note = "a sentence that grew into a document " * 30
        for event_type, data in (("brief-sent", {"stream": "feature/x", "note": note}),
                                 ("next-step", {"note": note})):
            with self.subTest(event_type=event_type):
                proc = self.append_event(LEAD_STREAM, event_type, data, rc=GATE)
                self.assertIn("(cap 1024)", proc.stderr)
        self.assertEqual(len(self.events(LEAD_STREAM)), 1)


class TestShapesImportCost(unittest.TestCase):
    """Every ``journal.py`` call, the hooks' calls included, imports ``shapes.py``. It loads
    ``difflib`` on first use, for the hint on an unknown event type (root CLAUDE.md,
    "Working here")."""

    def test_top_level_imports_are_ones_an_earlier_layer_makes(self):
        self.assertEqual(import_cost_problems(PACKAGE, "shapes"), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
