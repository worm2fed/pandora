#!/usr/bin/env python3
"""Tests of ``scripts/journal.py``: the user's go.

Commit and publish authorization, the recorder's reply plan and ``authorize``. Split out of
``test_journal.py`` (#61), which holds the helpers and fixtures.
"""

from __future__ import annotations
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import contextlib
import io
import itertools
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_journal import (
    CHECK, GATE, INFRA, insert_legacy_row, JOURNAL, JournalTestCase, legacy_read_go,
    isolated_env, journal_env, load_journal_module, OK, SESSION_ENV, USAGE, WORKLOG_TEMPLATE,
)


class TestPublishAuthorization(unittest.TestCase):
    """The one publish rule that `mr-opened`, `status` and `position` read (ADR 0009)."""

    def setUp(self):
        self.journal = load_journal_module()

    def event(self, seq, etype, data=None, actor="orchestrator@s"):
        return self.journal.Event(
            seq=seq, stream="feature/x", version=seq, type=etype, data=data or {},
            ts=f"2026-10-01T09:{seq:02d}:00+00:00", actor=actor,
        )

    def task_done(self, seq):
        return self.event(seq, "task-done", {"task_id": "T001"})

    def verdict(self, seq, verdict="ready"):
        return self.event(seq, "review-verdict", {"verdict": verdict})

    def decision(self, seq, decision="publish", raised_by="user", gate="publish",
                 source="dialog", actor="user"):
        data = {
            "gate": gate, "question": "q", "decision": decision, "mode": "ask",
            "raised_by": raised_by,
        }
        if source is not None:
            data["source"] = source
        return self.event(seq, "gate-decision", data, actor=actor)

    def authorize(self, *events):
        return self.journal.publish_authorization(list(events))

    def authorized(self, by, seq):
        return {"kind": "authorized", "by": by, "seq": seq,
                "at": f"2026-10-01T09:{seq:02d}:00+00:00"}

    def test_no_events_is_held(self):
        self.assertEqual(self.authorize(), {"kind": "held"})

    def test_a_ready_verdict_names_its_seq_and_time(self):
        self.assertEqual(
            self.authorize(self.task_done(1), self.verdict(2)),
            self.authorized("review-verdict", 2),
        )

    def test_a_not_ready_verdict_is_held(self):
        self.assertEqual(
            self.authorize(self.task_done(1), self.verdict(2, "not-ready")),
            {"kind": "held"},
        )

    def test_with_no_task_done_any_authorizing_event_counts(self):
        self.assertEqual(self.authorize(self.decision(1)),
                         self.authorized("gate-decision", 1))

    def test_the_decision_is_trimmed_and_read_in_any_case(self):
        for value in ("publish", "  Publish ", "PUBLISH\n", "\tpublish"):
            with self.subTest(value=value):
                self.assertEqual(self.authorize(self.decision(1, value)),
                                 self.authorized("gate-decision", 1))

    def test_a_decision_that_says_more_than_publish_is_held(self):
        for value in ("publish it", "'publish'", "no", ""):
            with self.subTest(value=value):
                self.assertEqual(self.authorize(self.decision(1, value)),
                                 {"kind": "held"})

    def test_a_decision_that_is_not_a_string_never_authorizes(self):
        """Rows from before the string rule; Python's str() of a list is not JS's."""
        for value in (["publish"], {"publish": True}, None, 1):
            with self.subTest(value=value):
                self.assertEqual(self.authorize(self.decision(1, value)),
                                 {"kind": "held"})

    def test_a_decision_the_user_did_not_raise_or_at_another_gate_is_held(self):
        self.assertEqual(self.authorize(self.decision(1, raised_by="orchestrator")),
                         {"kind": "held"})
        self.assertEqual(self.authorize(self.decision(1, gate="design")),
                         {"kind": "held"})

    def test_a_decision_without_the_source_marker_is_held(self):
        """ADR 0015: an older unmarked decision no longer authorizes."""
        for source in (None, "hud", "", ["dialog"]):
            with self.subTest(source=source):
                self.assertEqual(self.authorize(self.decision(1, source=source)),
                                 {"kind": "held"})

    def test_both_markers_authorize(self):
        for source in ("dialog", "shell"):
            with self.subTest(source=source):
                self.assertEqual(self.authorize(self.decision(1, source=source)),
                                 self.authorized("gate-decision", 1))

    def test_a_marked_decision_needs_an_actor_of_role_user(self):
        for actor in ("orchestrator@s", "worker", "hook", None, "", "users@x"):
            with self.subTest(actor=actor):
                self.assertEqual(self.authorize(self.decision(1, actor=actor)),
                                 {"kind": "held"})
        for actor in ("user", "user@alice"):
            with self.subTest(actor=actor):
                self.assertEqual(self.authorize(self.decision(1, actor=actor)),
                                 self.authorized("gate-decision", 1))

    # #40: the newest verdict after the last task-done decides. The built-in
    # /security-review runs on the commit, after the briefed pass's ready verdict.
    def test_a_later_not_ready_verdict_holds_an_earlier_ready_one(self):
        self.assertEqual(
            self.authorize(self.task_done(1), self.verdict(2), self.verdict(3, "not-ready")),
            {"kind": "held"},
        )

    def test_a_ready_verdict_after_a_not_ready_one_authorizes(self):
        self.assertEqual(
            self.authorize(self.task_done(1), self.verdict(2, "not-ready"), self.verdict(3)),
            self.authorized("review-verdict", 3),
        )

    def test_the_newest_of_two_ready_verdicts_names_the_authorization(self):
        self.assertEqual(
            self.authorize(self.task_done(1), self.verdict(2), self.verdict(3)),
            self.authorized("review-verdict", 3),
        )

    def test_a_later_not_ready_verdict_is_read_in_seq_order(self):
        self.assertEqual(
            self.authorize(self.verdict(3, "not-ready"), self.verdict(2), self.task_done(1)),
            {"kind": "held"},
        )

    def test_the_events_are_read_in_seq_order_not_list_order(self):
        """A task-done with a higher seq makes an earlier verdict stale, wherever the
        list puts it."""
        self.assertEqual(self.authorize(self.verdict(5), self.task_done(7)),
                         {"kind": "held"})
        self.assertEqual(self.authorize(self.task_done(7), self.verdict(5)),
                         {"kind": "held"})

    def test_a_forced_ready_verdict_is_held(self):
        """ADR 0023 §17, FR-033."""
        forced = self.event(2, "review-verdict",
                            {"verdict": "ready", "forced": True, "force_reason": "x"})
        self.assertEqual(self.authorize(self.task_done(1), forced), {"kind": "held"})
        self.assertEqual(self.authorize(self.task_done(1), forced, self.verdict(3)),
                         self.authorized("review-verdict", 3))

    def test_the_newest_verdict_rule_skips_a_forced_ready_verdict(self):
        """ADR 0023 §17 skips a forced ready; #40's newest-verdict rule keeps that."""
        forced = self.event(3, "review-verdict",
                            {"verdict": "ready", "forced": True, "force_reason": "x"})
        self.assertEqual(self.authorize(self.task_done(1), self.verdict(2), forced),
                         self.authorized("review-verdict", 2))
        self.assertEqual(
            self.authorize(self.task_done(1), self.verdict(2), self.verdict(3, "not-ready"),
                           self.event(4, "review-verdict",
                                      {"verdict": "ready", "forced": True})),
            {"kind": "held"},
        )

    def test_the_first_authorizing_event_in_seq_order_is_named(self):
        self.assertEqual(
            self.authorize(self.decision(9), self.verdict(6), self.task_done(3)),
            self.authorized("review-verdict", 6),
        )


# #58: the rows of the briefed-pass hold, each as (type, data, actor). A row set is a
# tuple of names; `TestSecurityReviewHold.rows` numbers the rows from seq 1.
def _hold_verdict(verdict, kind=None, forced=None, security_review=None):
    data = {"verdict": verdict}
    if kind == "builtin":
        data["security_review"] = {"kind": "builtin", "ref": "abc1234", "files": 3}
    elif kind is not None:
        data["security_review"] = {"kind": kind, "files": 3}
    if security_review is not None:
        data["security_review"] = security_review
    if forced is not None:
        data.update({"forced": forced, "force_reason": "x"})
    return ("review-verdict", data, "orchestrator@s")


def _hold_waiver(decision="waived", gate="security-review", raised_by="user",
                 source="dialog", actor="user"):
    data = {"gate": gate, "question": "publish feature/x without the built-in "
            "/security-review", "decision": decision, "mode": "ask",
            "raised_by": raised_by}
    if source is not None:
        data["source"] = source
    return ("gate-decision", data, actor)


HOLD_ROWS = {
    "TD": ("task-done", {"task_id": "T001"}, "orchestrator@s"),
    "BR": _hold_verdict("ready", "briefed"),
    "BN": _hold_verdict("not-ready", "briefed"),
    "BRF": _hold_verdict("ready", "briefed", forced=True),
    "IR": _hold_verdict("ready", "builtin"),
    "IN": _hold_verdict("not-ready", "builtin"),
    "IRF": _hold_verdict("ready", "builtin", forced=True),
    "INF": _hold_verdict("not-ready", "builtin", forced=True),
    "R": _hold_verdict("ready"),
    "N": _hold_verdict("not-ready"),
    "GO": ("gate-decision", {"gate": "publish", "question": "q", "decision": "publish",
                             "mode": "ask", "raised_by": "user", "source": "dialog"},
           "user"),
    "W": _hold_waiver(),
    # A waiver in another valid form.
    "W_SHELL": _hold_waiver(source="shell"),
    "W_QUESTION": _hold_waiver(source="question"),
    "W_PROMPT": _hold_waiver(source="prompt"),
    "W_LABEL": _hold_waiver(actor="user@alice"),
    "W_CASE": _hold_waiver(decision="  Waived\n"),
    # No waiver.
    "W_NO_SOURCE": _hold_waiver(source=None),
    "W_OTHER_SOURCE": _hold_waiver(source="hud"),
    "W_LIST_SOURCE": _hold_waiver(source=["dialog"]),
    "W_ORCHESTRATOR": _hold_waiver(actor="orchestrator@s"),
    "W_NO_ACTOR": _hold_waiver(actor=None),
    "W_APPROVED": _hold_waiver(decision="approved"),
    "W_LIST_DECISION": _hold_waiver(decision=["waived"]),
    "W_GATE_PUBLISH": _hold_waiver(gate="publish"),
    "W_LIST_GATE": _hold_waiver(gate=["security-review"]),
    "W_RAISED_BY_ORCHESTRATOR": _hold_waiver(raised_by="orchestrator"),
    # A security_review that is not an object, or whose kind is not a string.
    "BR_STRING": _hold_verdict("ready", security_review="briefed"),
    "BR_LIST": _hold_verdict("ready", security_review=["briefed"]),
    "BR_LIST_KIND": _hold_verdict("ready", security_review={"kind": ["briefed"]}),
    "BR_NULL_KIND": _hold_verdict("ready", security_review={"kind": None}),
    "IN_STRING": _hold_verdict("not-ready", security_review="builtin"),
    "IR_INT_KIND": _hold_verdict("ready", security_review={"kind": 1}),
    # `forced` is read as the code reads it: a truthy value is forced.
    "IR_FORCED_YES": _hold_verdict("ready", "builtin", forced="yes"),
    "IR_FORCED_FALSE": _hold_verdict("ready", "builtin", forced=False),
}


class TestSecurityReviewHold(unittest.TestCase):
    """#58 (ADR 0023 amendment C, FR-001 to FR-005, FR-011, SC-001): the briefed-pass
    hold of one stream, the reason ``publish_authorization`` prints, and two laws."""

    # Each case: its row names in seq order, and the hold the helper names.
    TABLE = (
        ("no rows", (), None),
        ("no briefed verdict: a ready verdict", ("TD", "R"), None),
        ("no briefed verdict: a built-in not-ready", ("TD", "IN"), None),
        ("no briefed verdict: a built-in not-ready and a waiver", ("TD", "IN", "W"), None),
        ("a briefed ready, no built-in verdict", ("TD", "BR"), "security-review"),
        ("a built-in ready after the last task-done", ("TD", "BR", "IR"), None),
        ("a built-in ready before the last task-done", ("BR", "IR", "TD"),
         "security-review"),
        ("a built-in ready in an earlier round", ("TD", "BR", "IR", "TD"),
         "security-review"),
        ("a built-in ready, then a not-ready", ("TD", "BR", "IR", "BN"), "not-ready"),
        ("a built-in ready, then a built-in not-ready", ("TD", "BR", "IR", "IN"),
         "not-ready"),
        ("a not-ready, then a built-in ready that rejects the finding",
         ("TD", "BR", "IN", "IR"), None),
        ("a forced built-in ready", ("TD", "BR", "IRF"), "security-review"),
        ("a briefed ready after a built-in ready, no task-done between",
         ("TD", "IR", "BR"), None),
        ("a forced briefed verdict is a briefed pass", ("TD", "BRF"), "security-review"),
        ("a forced briefed verdict and a built-in ready", ("TD", "BRF", "IR"), None),
        ("a briefed pass in an earlier round", ("BR", "TD", "R"), "security-review"),
        ("a waiver after the last task-done", ("TD", "BR", "W"), None),
        ("a waiver before the last task-done", ("BR", "W", "TD"), "security-review"),
        ("a waiver in an earlier round", ("TD", "BR", "W", "TD"), "security-review"),
        ("a waiver after a newer not-ready", ("TD", "BR", "BN", "W"), "not-ready"),
        ("a waiver before a newer not-ready", ("TD", "BR", "W", "BN"), "not-ready"),
        ("a briefed not-ready, then a task-done and no built-in run", ("BN", "TD"),
         "security-review"),
        ("a briefed not-ready, a task-done and a waiver", ("BN", "TD", "W"), None),
        ("a built-in not-ready, then a task-done, no built-in run and a waiver",
         ("BR", "IN", "TD", "W"), "builtin-finding"),
        ("a built-in not-ready, then a briefed ready, no task-done between",
         ("TD", "IN", "BR"), "builtin-finding"),
        # G1 of #58's review: the not-ready texts' false-positive verdict is a built-in one
        # when a built-in run found the finding. A ready verdict of another kind leaves this.
        ("a built-in not-ready, then a plain ready that rejects the finding",
         ("TD", "BR", "IN", "R"), "builtin-finding"),
        ("a built-in not-ready, then a forced built-in ready", ("TD", "BR", "IN", "IRF"),
         "not-ready"),
        ("a built-in not-ready, a forced built-in ready, then a task-done",
         ("BR", "IN", "IRF", "TD"), "builtin-finding"),
        ("a forced built-in not-ready is a finding", ("BR", "INF", "TD"),
         "builtin-finding"),
        ("a built-in not-ready in an earlier round, a ready built-in verdict after it, a "
         "task-done and a waiver", ("BR", "IN", "IR", "TD", "W"), None),
        # Rule 2's overlaps: not-ready first, builtin-finding after the fix's task-done.
        ("right after a built-in not-ready, before the fix round's task-done",
         ("BR", "IR", "TD", "IN"), "not-ready"),
        ("after the fix round's task-done", ("BR", "IR", "TD", "IN", "TD"),
         "builtin-finding"),
        ("after the fix round's task-done, with a waiver",
         ("BR", "IR", "TD", "IN", "TD", "W"), "builtin-finding"),
        ("after the fix round's task-done, a ready built-in run",
         ("BR", "IR", "TD", "IN", "TD", "IR"), None),
        ("a not-ready closed by a ready verdict of no kind", ("TD", "BR", "BN", "R"),
         "security-review"),
        # The edge (the user's ruling, round 3): a ready built-in verdict lifts the owed
        # hold only when it is newer than the last task-done and the newest built-in
        # not-ready verdict, forced or not.
        ("a built-in ready, a built-in not-ready, then a briefed ready, no task-done "
         "between", ("TD", "BR", "IR", "IN", "BR"), "builtin-finding"),
        ("... with a task-done between the not-ready and the briefed ready",
         ("TD", "BR", "IR", "IN", "TD", "BR"), "builtin-finding"),
        ("... and a forced built-in ready after it", ("TD", "BR", "IR", "IN", "BR", "IRF"),
         "builtin-finding"),
        ("a built-in ready, a built-in not-ready, then a forced built-in ready",
         ("TD", "BR", "IR", "IN", "IRF"), "not-ready"),
        ("... and a waiver after it", ("TD", "BR", "IR", "IN", "BR", "W"),
         "builtin-finding"),
        ("... and a new ready built-in verdict after it",
         ("TD", "BR", "IR", "IN", "BR", "IR"), None),
        ("a built-in ready, a forced built-in not-ready, then a briefed ready",
         ("TD", "BR", "IR", "INF", "BR"), "builtin-finding"),
        # The waiver: each valid form, and each row that is no waiver.
        ("a waiver by the user's shell command", ("TD", "BR", "W_SHELL"), None),
        ("a waiver with the marker question", ("TD", "BR", "W_QUESTION"), None),
        ("a waiver with the marker prompt", ("TD", "BR", "W_PROMPT"), None),
        ("a waiver by a labelled user", ("TD", "BR", "W_LABEL"), None),
        ("a waiver's decision is trimmed and read in any case", ("TD", "BR", "W_CASE"),
         None),
        ("a waiver with no source", ("TD", "BR", "W_NO_SOURCE"), "security-review"),
        ("a waiver with another source", ("TD", "BR", "W_OTHER_SOURCE"),
         "security-review"),
        ("a waiver whose source is a list", ("TD", "BR", "W_LIST_SOURCE"),
         "security-review"),
        ("a waiver with another actor", ("TD", "BR", "W_ORCHESTRATOR"), "security-review"),
        ("a waiver with no actor", ("TD", "BR", "W_NO_ACTOR"), "security-review"),
        ("a waiver with decision approved", ("TD", "BR", "W_APPROVED"), "security-review"),
        ("a waiver whose decision is a list", ("TD", "BR", "W_LIST_DECISION"),
         "security-review"),
        ("a waiver at the gate publish", ("TD", "BR", "W_GATE_PUBLISH"),
         "security-review"),
        ("a waiver whose gate is a list", ("TD", "BR", "W_LIST_GATE"), "security-review"),
        ("a waiver the user did not raise", ("TD", "BR", "W_RAISED_BY_ORCHESTRATOR"),
         "security-review"),
        ("a publish go is no waiver", ("TD", "BR", "GO"), "security-review"),
        # A security_review that is not an object, or a kind that is not a string.
        ("a security_review string is no briefed pass", ("TD", "BR_STRING"), None),
        ("a security_review list is no briefed pass", ("TD", "BR_LIST"), None),
        ("a list kind is no briefed pass", ("TD", "BR_LIST_KIND"), None),
        ("a null kind is no briefed pass", ("TD", "BR_NULL_KIND"), None),
        ("a security_review string is no built-in finding", ("BR", "IN_STRING", "TD"),
         "security-review"),
        ("an integer kind is no built-in verdict", ("TD", "BR", "IR_INT_KIND"),
         "security-review"),
        ("a truthy forced is forced", ("TD", "BR", "IR_FORCED_YES"), "security-review"),
        ("a false forced is not forced", ("TD", "BR", "IR_FORCED_FALSE"), None),
    )

    # The exhaustive row sets of the laws: every sequence of these rows, up to 4 long.
    LAW_ROWS = ("TD", "BR", "BN", "BRF", "IR", "IN", "IRF", "INF", "R", "GO", "W")
    LAW_LENGTH = 4

    def setUp(self):
        self.journal = load_journal_module()

    def rows(self, names):
        return [
            self.journal.Event(
                seq=seq, stream="feature/x", version=seq, type=HOLD_ROWS[name][0],
                data=HOLD_ROWS[name][1], ts=f"2026-10-01T09:{seq:02d}:00+00:00",
                actor=HOLD_ROWS[name][2],
            )
            for seq, name in enumerate(names, start=1)
        ]

    def hold(self, names):
        return self.journal.security_review_hold(self.rows(names))

    def authorize(self, names):
        return self.journal.publish_authorization(self.rows(names))

    def publish_060(self, events):
        """0.60.0's ``publish_authorization``, written out: the laws' reference."""
        ordered = sorted(events, key=lambda event: event.seq)
        last_task_done = max((e.seq for e in ordered if e.type == "task-done"), default=0)
        newest = next(
            (e for e in reversed(ordered)
             if e.seq > last_task_done and e.type == "review-verdict"
             and e.data.get("verdict") in ("ready", "not-ready")
             and not (e.data.get("verdict") == "ready" and e.data.get("forced"))),
            None,
        )
        verdict = newest if newest is not None and newest.data["verdict"] == "ready" else None
        go = self.journal.user_go(ordered, "publish")
        if go["kind"] == "authorized" and (verdict is None or go["seq"] < verdict.seq):
            return go
        if verdict is not None:
            return {"kind": "authorized", "by": "review-verdict", "seq": verdict.seq,
                    "at": verdict.ts}
        return {"kind": "held"}

    def row_sets(self):
        from itertools import product
        for length in range(self.LAW_LENGTH + 1):
            yield from product(self.LAW_ROWS, repeat=length)

    @staticmethod
    def shape(answer):
        return (answer["kind"], answer.get("by"), answer.get("reason"))

    @staticmethod
    def open_finding(names):
        """A built-in not-ready, forced or not, with no later non-forced built-in ready."""
        return any(
            name in ("IN", "INF") and "IR" not in names[index + 1:]
            for index, name in enumerate(names)
        )

    def test_the_table(self):
        for name, names, expected in self.TABLE:
            with self.subTest(case=name):
                self.assertEqual(self.hold(names), expected)

    def test_the_rows_are_read_in_seq_order_not_list_order(self):
        for name, names, expected in self.TABLE:
            with self.subTest(case=name):
                self.assertEqual(
                    self.journal.security_review_hold(list(reversed(self.rows(names)))),
                    expected,
                )

    def test_publish_carries_a_reason_only_where_the_old_rule_authorizes(self):
        """FR-011: ``reason`` exactly when 0.60.0's rule authorizes and a hold applies."""
        def at(seq):
            return f"2026-10-01T09:{seq:02d}:00+00:00"

        cases = (
            (("TD",), {"kind": "held"}),
            (("TD", "BR"), {"kind": "held", "reason": "security-review"}),
            (("TD", "BR", "GO"), {"kind": "held", "reason": "security-review"}),
            (("TD", "BN"), {"kind": "held"}),
            (("TD", "BN", "GO"), {"kind": "held", "reason": "not-ready"}),
            (("TD", "BR", "IN"), {"kind": "held"}),
            (("TD", "BR", "IN", "GO"), {"kind": "held", "reason": "not-ready"}),
            (("BR", "IN", "TD", "GO"), {"kind": "held", "reason": "builtin-finding"}),
            (("BR", "IN", "TD", "GO", "W"), {"kind": "held", "reason": "builtin-finding"}),
            (("BR", "IN", "TD"), {"kind": "held"}),
            (("TD", "BR", "IR"),
             {"kind": "authorized", "by": "review-verdict", "seq": 3, "at": at(3)}),
            (("TD", "BR", "W"),
             {"kind": "authorized", "by": "review-verdict", "seq": 2, "at": at(2)}),
            (("TD", "BN", "GO", "W"),
             {"kind": "held", "reason": "not-ready"}),
            (("TD", "BRF", "GO", "W"),
             {"kind": "authorized", "by": "gate-decision", "seq": 3, "at": at(3)}),
            (("TD", "IN", "GO"),
             {"kind": "authorized", "by": "gate-decision", "seq": 3, "at": at(3)}),
        )
        for names, expected in cases:
            with self.subTest(rows=names):
                self.assertEqual(self.authorize(names), expected)

    def test_the_go_does_not_change(self):
        """FR-011: ``go`` stays the user's go only."""
        rows = self.rows(("TD", "BR", "GO"))
        self.assertEqual(self.journal.go_answer(rows)["publish"], {
            "kind": "authorized", "by": "gate-decision", "seq": 3,
            "at": "2026-10-01T09:03:00+00:00",
        })
        self.assertEqual(self.journal.user_go(self.rows(("TD", "BR", "W")), "publish"),
                         {"kind": "held"})

    def test_law_the_rule_only_adds_holds(self):
        """When 0.60.0's rule holds, 0.61.0's holds with the same value. Where 0.60.0
        authorizes, 0.61.0 gives the same value or a held with the hold's name. A
        stream with no briefed pass gets 0.60.0's value (FR-021)."""
        count = 0
        for names in self.row_sets():
            rows = self.rows(names)
            old = self.publish_060(rows)
            new = self.journal.publish_authorization(rows)
            hold = self.journal.security_review_hold(rows)
            if old["kind"] == "held" or hold is None:
                self.assertEqual(new, old, names)
            else:
                self.assertEqual(new, {"kind": "held", "reason": hold}, names)
            if not {"BR", "BN", "BRF"} & set(names):
                self.assertIsNone(hold, names)
            count += 1
        self.assertEqual(count, sum(len(self.LAW_ROWS) ** n
                                    for n in range(self.LAW_LENGTH + 1)))

    def test_law_a_waiver_ends_only_a_hold_the_rule_adds(self):
        """A waiver added at any seq is no go (0.60.0's value stays), never adds a hold,
        and changes 0.61.0's value only from the skipped-run hold to 0.60.0's value."""
        pairs = 0
        for names in self.row_sets():
            before = self.authorize(names)
            old_before = self.publish_060(self.rows(names))
            for index in range(len(names) + 1):
                waived = names[:index] + ("W",) + names[index:]
                rows = self.rows(waived)
                after = self.journal.publish_authorization(rows)
                old_after = self.publish_060(rows)
                self.assertEqual(self.shape(old_after), self.shape(old_before), waived)
                if self.shape(after) != self.shape(before):
                    self.assertEqual(before, {"kind": "held", "reason": "security-review"},
                                     waived)
                    self.assertEqual(self.shape(after), self.shape(old_after), waived)
                pairs += 1
        self.assertEqual(pairs, sum((n + 1) * len(self.LAW_ROWS) ** n
                                    for n in range(self.LAW_LENGTH + 1)))

    def test_law_an_open_built_in_finding_voids_every_waiver(self):
        """On every row set with a built-in not-ready and no later non-forced built-in
        ready, a waiver added at any seq changes neither the hold nor ``publish``."""
        row_sets = pairs = held = 0
        for names in self.row_sets():
            if not self.open_finding(names):
                continue
            row_sets += 1
            hold = self.hold(names)
            before = self.shape(self.authorize(names))
            held += hold is not None
            if {"BR", "BN", "BRF"} & set(names) and "IR" not in names:
                self.assertIn(hold, ("not-ready", "builtin-finding"), names)
            for index in range(len(names) + 1):
                waived = names[:index] + ("W",) + names[index:]
                self.assertEqual(self.hold(waived), hold, waived)
                self.assertEqual(self.shape(self.authorize(waived)), before, waived)
                pairs += 1
        self.assertGreater(held, 0)
        self.assertEqual((row_sets, pairs), (7616, 37452))


class TestBriefedPassHoldTables(unittest.TestCase):
    """Review round 1, F6 and F15: each hold-text table names each hold of
    ``PublishHoldReason`` once, and a ``security_review.kind`` outside
    ``SecurityReviewKind`` is no kind."""

    def setUp(self):
        self.journal = load_journal_module()

    def test_each_table_is_keyed_by_the_holds(self):
        from typing import get_args
        holds = set(get_args(self.journal.PublishHoldReason))
        for name in ("_SECURITY_HOLD_CONDITION", "_SECURITY_HOLD_SENTENCE",
                     "SECURITY_HOLD_LINE"):
            with self.subTest(table=name):
                self.assertEqual(set(getattr(self.journal, name)), holds)
                self.assertEqual(len(getattr(self.journal, name)), len(holds))

    def test_each_printed_hold_line_fits_the_brief(self):
        """#173 (FR-016): `handoff` clips the whole line, so a longer value would cut
        ``SECURITY_HOLD_NEVER``."""
        for reason in self.journal.SECURITY_HOLD_LINE:
            with self.subTest(hold=reason):
                line = "publish " + self.journal.security_hold_text(reason)
                self.assertLessEqual(len(line), self.journal.BRIEF_LINE_CHARS)

    def test_a_kind_outside_the_vocabulary_is_no_kind(self):
        def kind(value):
            return self.journal._security_kind(self.journal.Event(
                seq=1, stream="feature/x", version=1, type="review-verdict",
                data={"verdict": "ready", "security_review": {"kind": value}},
                ts="2026-10-01T09:00:00+00:00", actor="orchestrator@s"))

        for value in ("builtin", "briefed", "none"):
            with self.subTest(kind=value):
                self.assertEqual(kind(value), value)
        for value in ("Builtin", "briefed ", "other", "", 1, None):
            with self.subTest(kind=value):
                self.assertIsNone(kind(value))


class TestUserGo(unittest.TestCase):
    """ADR 0023 §1, §2 and amendment A4: the user's go for a gate, as the command gate
    reads it."""

    def setUp(self):
        self.journal = load_journal_module()

    def event(self, seq, etype, data=None, actor="orchestrator@A"):
        return self.journal.Event(
            seq=seq, stream="feature/x", version=seq, type=etype, data=data or {},
            ts=f"2026-10-01T09:{seq:02d}:00+00:00", actor=actor,
        )

    def task_done(self, seq):
        return self.event(seq, "task-done", {"task_id": "T001"})

    def go(self, seq, gate="commit", source="question", actor="user", decision=None,
           raised_by="user", **extra):
        data = {"gate": gate, "question": "q", "decision": decision or gate,
                "mode": "ask", "raised_by": raised_by, **extra}
        if source is not None:
            data["source"] = source
        return self.event(seq, "gate-decision", data, actor=actor)

    def witness(self, seq, gate="commit", session="A", actor="hook", request=1):
        return self.event(seq, "reply-witnessed", {
            "request": request, "gate": gate, "via": "prompt", "session": session,
        }, actor=actor)

    def read_go(self, seq, witness, gate="commit", actor="orchestrator@A"):
        """A read go as untagged 0.28.0 wrote it."""
        return self.event(seq, "gate-decision", legacy_read_go(gate, witness), actor=actor)

    def answer(self, gate, *events):
        return self.journal.user_go(list(events), gate)

    def authorized(self, seq):
        return {"kind": "authorized", "by": "gate-decision", "seq": seq,
                "at": f"2026-10-01T09:{seq:02d}:00+00:00"}

    HELD = {"kind": "held"}

    def test_no_events_hold_both_gates(self):
        self.assertEqual(self.answer("commit"), self.HELD)
        self.assertEqual(self.answer("publish"), self.HELD)

    def test_each_marker_of_the_user_is_a_go(self):
        for source in ("dialog", "shell", "question", "prompt"):
            with self.subTest(source=source):
                self.assertEqual(self.answer("commit", self.go(1, source=source)),
                                 self.authorized(1))

    def test_a_publish_go_satisfies_the_commit_gate_and_not_the_reverse(self):
        self.assertEqual(self.answer("commit", self.go(1, gate="publish")),
                         self.authorized(1))
        self.assertEqual(self.answer("publish", self.go(1, gate="publish")),
                         self.authorized(1))
        self.assertEqual(self.answer("publish", self.go(1, gate="commit")), self.HELD)

    def test_a_go_lasts_until_the_next_task_done(self):
        self.assertEqual(self.answer("commit", self.go(1), self.task_done(2)), self.HELD)
        self.assertEqual(self.answer("commit", self.task_done(1), self.go(2)),
                         self.authorized(2))
        self.assertEqual(
            self.answer("commit", self.task_done(1), self.go(2), self.task_done(3)),
            self.HELD,
        )

    def test_a_row_that_is_no_go_holds(self):
        rows = {
            "no marker": self.go(1, source=None),
            "a marker outside the five": self.go(1, source="hud"),
            "an orchestrator actor": self.go(1, actor="orchestrator@A"),
            "raised by the orchestrator": self.go(1, raised_by="orchestrator"),
            "another decision": self.go(1, decision="hold"),
            "a decision that names the other gate": self.go(1, decision="publish"),
            "another gate": self.go(1, gate="scope", decision="scope"),
        }
        for name, row in rows.items():
            with self.subTest(row=name):
                self.assertEqual(self.answer("commit", row), self.HELD)

    def test_the_decision_is_trimmed_and_read_in_any_case(self):
        self.assertEqual(self.answer("commit", self.go(1, decision=" Commit ")),
                         self.authorized(1))

    def test_a_ready_verdict_is_no_go(self):
        verdict = self.event(1, "review-verdict", {"verdict": "ready"})
        self.assertEqual(self.answer("commit", verdict), self.HELD)
        self.assertEqual(self.answer("publish", verdict), self.HELD)

    def test_a_read_go_of_0_28_0_is_no_go(self):
        """#52, amendment A4: an old read row with a valid witness authorizes nothing,
        under any actor."""
        for actor in ("orchestrator@A", "user"):
            with self.subTest(actor=actor):
                for gate in ("commit", "publish"):
                    events = [self.witness(2, gate=gate),
                              self.read_go(3, 2, gate=gate, actor=actor)]
                    self.assertEqual(self.answer(gate, *events), self.HELD)
                    self.assertEqual(self.answer("commit", *events), self.HELD)

    def test_a_question_go_after_a_witness_is_a_go(self):
        """The confirming question's click: a question go after the witness."""
        self.assertEqual(
            self.answer("commit", self.witness(2), self.go(4, request=3)),
            self.authorized(4),
        )

    def test_commit_authorization_is_the_go_at_the_commit_gate(self):
        events = [self.task_done(1), self.go(2, gate="publish")]
        self.assertEqual(self.journal.commit_authorization(events), self.authorized(2))
        self.assertEqual(self.journal.commit_authorization([self.task_done(1)]), self.HELD)

    def test_publish_authorization_reads_the_new_markers(self):
        for go in (self.go(1, gate="publish", source="question"),
                   self.go(1, gate="publish", source="prompt")):
            with self.subTest(source=go.data["source"]):
                self.assertEqual(self.journal.publish_authorization([go]),
                                 self.authorized(1))
        read = [self.witness(1, gate="publish"), self.read_go(2, 1, gate="publish")]
        self.assertEqual(self.journal.publish_authorization(read), self.HELD)


class TestGoInStatusAndPosition(JournalTestCase):
    """FR-014: `status --json` and `position --json` print the go of each gate."""

    def setUp(self):
        super().setUp()
        self.init_db()
        self.append_event("feat/1-x", "flow-started", {"request": "x"})

    def go_of(self):
        feature = next(f for f in self.status_json()["features"]
                       if f["stream"] == "feat/1-x")
        proc = self.journal("--db", self.db, "position", "--stream", "feat/1-x", "--json",
                            rc=OK)
        position = json.loads(proc.stdout)["go"]
        self.assertEqual(feature["go"], position)
        return position

    def test_both_gates_are_held_with_no_go(self):
        self.assertEqual(self.go_of(), {"commit": {"kind": "held"},
                                        "publish": {"kind": "held"}})

    def test_a_commit_go_authorizes_the_commit_gate_only(self):
        self.append_event("feat/1-x", "gate-decision", {
            "gate": "commit", "question": "q", "decision": "commit", "mode": "ask",
            "raised_by": "user", "source": "question",
        }, "--actor", "user")
        row = self.events("feat/1-x")[-1]
        self.assertEqual(self.go_of(), {
            "commit": {"kind": "authorized", "by": "gate-decision", "seq": row["seq"],
                       "at": row["ts"]},
            "publish": {"kind": "held"},
        })


class TestApprovalPathPins(JournalTestCase):
    """T001 of the approval path (ADR 0023): behaviour that the change must keep."""

    def setUp(self):
        super().setUp()
        self.init_db()

    def test_an_unmarked_user_row_binds_its_recording_session(self):
        """ADR 0010: a `user` row with no `source` binds the session that wrote it."""
        self.append_event("epic-1", "flow-started", {"request": "x"},
                          "--actor", "orchestrator@A")
        decision = {"gate": "scope", "question": "q", "decision": "d",
                    "mode": "ask", "raised_by": "user"}
        proc = self.journal(
            "--db", self.db, "append", "--stream", "feat/1-x", "--type",
            "gate-decision", "--data", json.dumps(decision), "--actor", "user",
            session_env="A", rc=OK,
        )
        self.assertIn("gate-decision", proc.stdout)
        self.assertEqual(self.status_json("--session", "A")["session_match"], "feat/1-x")

    def test_publish_is_held_after_a_task_done_and_authorized_by_a_ready_verdict(self):
        self.append_event("feat/1-x", "verify-run",
                          {"commands": [{"cmd": "make test", "exit": 0}],
                           "outcome": "pass", "task_ids": ["T001"]})
        self.append_event("feat/1-x", "task-done", {"task_id": "T001"})

        def publish():
            features = self.status_json()["features"]
            return next(f for f in features if f["stream"] == "feat/1-x")["publish"]

        self.assertEqual(publish(), {"kind": "held"})
        self.append_event("feat/1-x", "verify-run",
                          {"commands": [{"cmd": "make test", "exit": 0}],
                           "outcome": "pass", "task_ids": ["T001"]})
        self.append_event("feat/1-x", "review-verdict", {"verdict": "ready"})
        verdict = self.events("feat/1-x")[-1]
        self.assertEqual(publish(), {"kind": "authorized", "by": "review-verdict",
                                     "seq": verdict["seq"], "at": verdict["ts"]})


class TestGoRequested(JournalTestCase):
    """ADR 0023 §3: a go request names one gate of one live stream and keeps the question."""

    def setUp(self):
        super().setUp()
        self.init_db()
        self.append_event("feat/1-x", "flow-started", {"request": "x"})

    def request(self, data, *args, stream="feat/1-x", rc=OK):
        return self.append_event(stream, "go-requested", data, *args, rc=rc)

    def test_a_request_at_each_gate_is_recorded(self):
        for gate in ("commit", "publish"):
            with self.subTest(gate=gate):
                self.request({"gate": gate, "question": "Commit T003?"})
                last = self.events("feat/1-x")[-1]
                self.assertEqual(last["type"], "go-requested")
                self.assertEqual(last["data"], {"gate": gate, "question": "Commit T003?"})

    def test_the_shape_is_enforced(self):
        bad = {
            "no gate": {"question": "q"},
            "no question": {"gate": "commit"},
            "another gate": {"gate": "scope", "question": "q"},
            "a gate in capitals": {"gate": "Commit", "question": "q"},
            "a question that is no string": {"gate": "commit", "question": ["q"]},
        }
        for name, data in bad.items():
            with self.subTest(payload=name):
                proc = self.request(data, rc=GATE)
                self.assertIn("vocab --shape go-requested", proc.stderr)
        self.assertEqual(self.events("feat/1-x")[-1]["type"], "flow-started")

    def test_a_request_that_names_a_session_is_refused(self):
        """Review round 1, F7: `session` in the data would hide the appending session."""
        proc = self.request({"gate": "commit", "question": "q", "session": "A"}, rc=GATE)
        self.assertIn("data.session", proc.stderr)

    def test_a_request_implies_no_phase(self):
        self.request({"gate": "commit", "question": "q"})
        types = [e["type"] for e in self.events("feat/1-x")]
        self.assertEqual(types, ["flow-started", "go-requested"])

    def test_a_request_on_a_missing_stream_is_refused_with_and_without_force(self):
        for args in ((), ("--force", "--force-reason", "x")):
            with self.subTest(args=args):
                proc = self.request({"gate": "commit", "question": "q"}, *args,
                                    stream="feat/9-none", rc=GATE)
                self.assertIn("live stream", proc.stderr)
                self.assertEqual(self.events("feat/9-none"), [])

    def test_a_request_on_a_finished_stream_is_refused(self):
        self.append_event("feat/1-x", "flow-completed", {})
        for args in ((), ("--force", "--force-reason", "x")):
            with self.subTest(args=args):
                proc = self.request({"gate": "publish", "question": "q"}, *args,
                                    rc=GATE)
                self.assertIn("finished", proc.stderr)
        self.assertEqual(self.events("feat/1-x")[-1]["type"], "flow-completed")


class TestReplyWitnessed(JournalTestCase):
    """ADR 0023 §7: a witness names a request, its gate, the way the reply came and the
    session. It holds no text."""

    WITNESS = {"request": 3, "gate": "commit", "via": "prompt", "session": "A"}

    def setUp(self):
        super().setUp()
        self.init_db()
        self.append_event("feat/1-x", "flow-started", {"request": "x"})

    def witness(self, data, rc=OK):
        return self.append_event("feat/1-x", "reply-witnessed", data, "--actor", "hook",
                                 rc=rc)

    def test_a_witness_is_recorded_with_its_optional_ids(self):
        data = {**self.WITNESS, "prompt_id": "p-1", "tool_use_id": "t-1"}
        self.witness(data)
        last = self.events("feat/1-x")[-1]
        self.assertEqual(last["type"], "reply-witnessed")
        self.assertEqual(last["data"], data)
        self.assertEqual(last["actor"], "hook")

    def test_the_shape_is_enforced(self):
        bad = {
            "no request": {k: v for k, v in self.WITNESS.items() if k != "request"},
            "no session": {k: v for k, v in self.WITNESS.items() if k != "session"},
            "a request that is text": {**self.WITNESS, "request": "3"},
            "a boolean request": {**self.WITNESS, "request": True},
            "another gate": {**self.WITNESS, "gate": "scope"},
            "another way": {**self.WITNESS, "via": "dialog"},
            "a prompt id that is no string": {**self.WITNESS, "prompt_id": 4},
        }
        for name, data in bad.items():
            with self.subTest(payload=name):
                proc = self.witness(data, rc=GATE)
                self.assertIn("vocab --shape reply-witnessed", proc.stderr)
        self.assertEqual(self.events("feat/1-x")[-1]["type"], "flow-started")

    def test_a_witness_implies_no_phase(self):
        self.witness(self.WITNESS)
        types = [e["type"] for e in self.events("feat/1-x")]
        self.assertEqual(types, ["flow-started", "reply-witnessed"])


class TestGoDoesNotBind(JournalTestCase):
    """ADR 0023 §13, SC-005: a session that records a go request, a go or a witness for
    another stream keeps its own position and its own Stop gate."""

    WORKLOG = "docs/prd/w.worklog.md"

    def setUp(self):
        super().setUp()
        self.init_db()
        # Session A drives feat/2-b. feat/1-a is another session's stream.
        for stream in ("feat/1-a", "feat/2-b"):
            self.append_event(stream, "flow-started", {"request": "x"},
                              "--actor", "orchestrator@" + ("A" if stream == "feat/2-b"
                                                            else "B"))
            self.append_event(stream, "design-committed", {"worklog": self.WORKLOG},
                              "--actor", "orchestrator@" + ("A" if stream == "feat/2-b"
                                                            else "B"))

    def as_session(self, *args, rc=OK):
        return self.journal("--db", self.db, "append", *args, session_env="A", rc=rc)

    def record_go_rows_for_the_other_stream(self):
        self.as_session("--stream", "feat/1-a", "--type", "go-requested",
                        "--data", json.dumps({"gate": "commit", "question": "q"}))
        request = self.events("feat/1-a")[-1]["seq"]
        self.as_session("--stream", "feat/1-a", "--type", "gate-decision", "--actor",
                        "user", "--data", json.dumps({
                            "gate": "commit", "question": "q", "decision": "commit",
                            "mode": "ask", "raised_by": "user", "source": "prompt",
                            "request": request}))
        self.as_session("--stream", "feat/1-a", "--type", "go-requested",
                        "--data", json.dumps({"gate": "publish", "question": "q"}))
        second = self.events("feat/1-a")[-1]["seq"]
        self.as_session("--stream", "feat/1-a", "--type", "reply-witnessed", "--actor",
                        "hook", "--data", json.dumps({
                            "request": second, "gate": "publish", "via": "prompt",
                            "session": "A"}))
        witness = self.events("feat/1-a")[-1]["seq"]
        # A read go that 0.28.0 wrote stays non-binding after #52 (amendment A4).
        insert_legacy_row(self.db, "feat/1-a", "gate-decision",
                          legacy_read_go("publish", witness), "orchestrator@A")
        types = [e["type"] for e in self.events("feat/1-a")][-5:]
        self.assertEqual(types, ["go-requested", "gate-decision", "go-requested",
                                 "reply-witnessed", "gate-decision"])

    def test_status_session_keeps_the_sessions_own_stream(self):
        self.assertEqual(self.status_json("--session", "A")["session_match"], "feat/2-b")
        self.record_go_rows_for_the_other_stream()
        payload = self.status_json("--session", "A")
        self.assertEqual(payload["session_match"], "feat/2-b")
        self.assertEqual(payload["features"][0]["stream"], "feat/2-b")

    def test_check_points_at_the_sessions_own_stream(self):
        """Both streams own the worklog. The finding goes to the stream the session
        drives, not to the first owner in name order."""
        self.write(self.WORKLOG, WORKLOG_TEMPLATE.format(tasks="- [x] T001 — first"))
        self.record_go_rows_for_the_other_stream()
        self.append_event("feat/2-b", "artifact-written", {
            "path": self.WORKLOG, "source": "tool", "tool": "Write", "session": "A",
        })
        proc = self.journal("--db", self.db, "check", "--session", "A", "--json",
                            rc=CHECK)
        findings = json.loads(proc.stdout)["findings"]
        self.assertEqual([(f["stream"], f["task_id"]) for f in findings],
                         [("feat/2-b", "T001")])

    def test_an_unmarked_user_row_still_binds(self):
        """ADR 0010 holds for every other row: the T001 pin, here beside the new rows."""
        self.record_go_rows_for_the_other_stream()
        self.as_session("--stream", "feat/1-a", "--type", "gate-decision", "--actor",
                        "user", "--data", json.dumps({
                            "gate": "scope", "question": "q", "decision": "d",
                            "mode": "ask", "raised_by": "user"}))
        self.assertEqual(self.status_json("--session", "A")["session_match"], "feat/1-a")

    def test_request_session_reads_the_writer_of_a_request(self):
        module = load_journal_module()
        self.record_go_rows_for_the_other_stream()
        rows = [module.Event(e["seq"], e["stream"], e["version"], e["type"], e["data"],
                             e["ts"], e["actor"]) for e in self.events("feat/1-a")]
        requests = [r for r in rows if r.type == "go-requested"]
        self.assertEqual([module.request_session(r) for r in requests], ["A", "A"])
        self.assertEqual(
            [module.event_session(r) for r in rows
             if r.type in ("go-requested", "reply-witnessed")
             or r.data.get("source") in ("prompt", "read")],
            [None] * 5,
        )


class TestReadGoIsRetired(JournalTestCase):
    """#52, ADR 0023 amendment A3, A4, SC-013: the journal refuses a read go, with
    `--force` too, and a journal that holds one from 0.28.0 opens and authorizes nothing."""

    STREAM = "feat/1-x"
    FORCE = ("--force", "--force-reason", "x")

    def setUp(self):
        super().setUp()
        self.init_db()
        # No session label: session A writes only rows that bind no session.
        self.append_event(self.STREAM, "flow-started", {"request": "x"})

    def witness(self, gate="commit", session="A"):
        self.journal("--db", self.db, "append", "--stream", self.STREAM, "--type",
                     "go-requested", "--data", json.dumps({"gate": gate, "question": "q"}),
                     session_env=session, rc=OK)
        request = self.events(self.STREAM)[-1]["seq"]
        self.append_event(self.STREAM, "reply-witnessed", {
            "request": request, "gate": gate, "via": "prompt", "session": session,
        }, "--actor", "hook")
        return self.events(self.STREAM)[-1]["seq"]

    def test_a_read_go_is_refused_with_force_too_and_names_the_confirming_question(self):
        witness = self.witness()
        before = len(self.events(self.STREAM))
        for source in ("read", "Read", " READ "):
            for actor in ((), ("--actor", "user"), ("--actor", "orchestrator")):
                for force in ((), self.FORCE):
                    with self.subTest(source=source, actor=actor, force=bool(force)):
                        data = {**legacy_read_go("commit", witness), "source": source}
                        proc = self.journal(
                            "--db", self.db, "append", "--stream", self.STREAM,
                            "--type", "gate-decision", "--data", json.dumps(data),
                            *actor, *force, session_env="A", rc=GATE)
                        self.assertIn("confirming question", proc.stderr)
                        self.assertIn("Commit", proc.stderr)
        self.assertEqual(len(self.events(self.STREAM)), before)

    def test_the_refusal_names_the_digest_step(self):
        """#149 T030: with the stream's own command when the row names a gate, the
        generic one otherwise."""
        witness = self.witness("publish")
        for gate, shown in (("publish", f"digest --stream={self.STREAM}`"),
                            ("commit", f"digest --stream={self.STREAM}`"),
                            (None, "`journal.py digest --stream <stream>`")):
            with self.subTest(gate=gate):
                data = {**legacy_read_go("publish", witness)}
                if gate is None:
                    del data["gate"]
                else:
                    data["gate"] = gate
                proc = self.journal("--db", self.db, "append", "--stream", self.STREAM,
                                    "--type", "gate-decision", "--data", json.dumps(data),
                                    "--actor", "user", rc=GATE)
                self.assertIn("and print its output, as printed, as a message right before the question", proc.stderr)
                self.assertIn(shown, proc.stderr)

    def test_the_refusal_on_a_lead_stream_prints_no_command(self):
        """#149 review round 1: a lead stream refuses a go request, so the read-go
        refusal there prints no go request command and the generic digest step."""
        lead = "chore/lead"
        self.append_event(lead, "flow-started", {"request": "lead", "kind": "lead"})
        data = {**legacy_read_go("publish", 1), "gate": "publish"}
        proc = self.journal("--db", self.db, "append", "--stream", lead, "--type",
                            "gate-decision", "--data", json.dumps(data), "--actor", "user",
                            rc=GATE)
        self.assertIn("go-requested", proc.stderr)
        self.assertNotIn("`python3 ", proc.stderr)
        self.assertIn("`journal.py digest --stream <stream>`", proc.stderr)

    def test_a_read_marker_in_a_batch_is_refused(self):
        witness = self.witness()
        line = json.dumps({"type": "gate-decision",
                           "data": legacy_read_go("publish", witness)})
        proc = subprocess.run(
            [sys.executable, str(JOURNAL), "--db", str(self.db), "app" "end", "--stream",
             self.STREAM, "--batch"],
            input=line + "\n", capture_output=True, text=True, cwd=str(self.root),
        )
        self.assertEqual(proc.returncode, GATE, proc.stderr)
        self.assertIn("confirming question", proc.stderr)

    def test_a_journal_with_a_read_go_of_0_28_0_opens_and_authorizes_nothing(self):
        witness = self.witness()
        legacy = insert_legacy_row(self.db, self.STREAM, "gate-decision",
                                   legacy_read_go("commit", witness), "orchestrator@A")
        self.assertEqual(self.events(self.STREAM)[-1]["seq"], legacy)
        feature = next(f for f in self.status_json()["features"]
                       if f["stream"] == self.STREAM)
        self.assertEqual(feature["go"]["commit"], {"kind": "held"})
        self.assertEqual(feature["publish"], {"kind": "held"})
        self.journal("--db", self.db, "status", rc=OK)
        stats = json.loads(self.journal("--db", self.db, "stats", "--json",
                                        rc=OK).stdout)
        self.assertEqual(sum(stats["totals"]["go"].values()), 0)
        self.assertNotIn("read", stats["totals"]["go"])
        answer = json.loads(self.journal("--db", self.db, "authorize", "--gate", "commit",
                                         "--branch", self.STREAM, "--json",
                                         rc=OK).stdout)
        self.assertEqual(answer["verdict"], "hold")
        # The old row still binds no session (ADR 0023 §13).
        self.assertIsNone(self.status_json("--session", "A")["session_match"])


class TestReplyPlan(JournalTestCase):
    """ADR 0023 §4-§10, SC-002, SC-003: `reply` plans the rows a reply gives, and writes
    nothing."""

    def setUp(self):
        super().setUp()
        self.init_db()
        for stream in ("feat/1-a", "feat/2-b", "feat/3-c", "feat/4-d", "feat/5-e"):
            self.append_event(stream, "flow-started", {"request": "x"},
                              "--actor", "orchestrator@B")

    def request(self, stream, gate="commit", session="A", question="Commit it?"):
        self.journal("--db", self.db, "append", "--stream", stream, "--type",
                     "go-requested", "--data",
                     json.dumps({"gate": gate, "question": question}),
                     session_env=session, rc=OK)
        return self.events(stream)[-1]["seq"]

    def reply(self, payload, session="A", rc=OK):
        env = isolated_env({k: v for k, v in os.environ.items() if k != SESSION_ENV})
        proc = subprocess.run(
            [sys.executable, str(JOURNAL), "--db", str(self.db), "reply", "--session",
             session, "--json"],
            input=json.dumps(payload), capture_output=True, text=True,
            cwd=str(self.root), env=env,
        )
        self.assertEqual(proc.returncode, rc, msg=proc.stderr)
        return json.loads(proc.stdout) if rc == OK else proc

    def prompt(self, text, session="A"):
        return self.reply({"via": "prompt", "text": text, "prompt_id": "p-1"}, session)

    def write(self, plan, session="A"):
        lines = "\n".join(json.dumps({k: e[k] for k in ("stream", "type", "data", "actor")})
                          for e in plan["events"])
        env = isolated_env({k: v for k, v in os.environ.items() if k != SESSION_ENV})
        env[SESSION_ENV] = session
        proc = subprocess.run(
            [sys.executable, str(JOURNAL), "--db", str(self.db), "append", "--batch",
             "--json", "--stream", plan["events"][0]["stream"]],
            input=lines + "\n", capture_output=True, text=True, cwd=str(self.root),
            env=env,
        )
        self.assertEqual(proc.returncode, OK, msg=proc.stderr)
        return json.loads(proc.stdout)

    def gos(self, plan):
        return [(e["stream"], e["data"]["gate"], e["data"]["source"], e["actor"])
                for e in plan["events"] if e["type"] == "gate-decision"]

    def witnesses(self, plan):
        return [(e["stream"], e["data"]["gate"], e["data"]["via"], e["actor"])
                for e in plan["events"] if e["type"] == "reply-witnessed"]

    def test_the_exact_words_of_sc_002_each_give_one_go(self):
        for text, gate in (("commit", "commit"), ("Commit.", "commit"),
                           ("  COMMIT! ", "commit"), ("publish", "publish"),
                           ("push", "publish")):
            with self.subTest(text=text):
                request = self.request("feat/1-a", gate=gate)
                plan = self.prompt(text)
                self.assertEqual(self.gos(plan), [("feat/1-a", gate, "prompt", "user")])
                self.assertEqual(plan["events"][0]["data"]["request"], request)
                self.assertEqual(plan["events"][0]["data"]["decision"], gate)
                self.assertEqual(plan["events"][0]["data"]["raised_by"], "user")
                self.assertEqual(plan["recorded"],
                                 [{"stream": "feat/1-a", "gate": gate, "request": request}])
                self.assertEqual(self.witnesses(plan), [])
                self.write(plan)
                insert_legacy_row(self.db, "feat/1-a", "task-done", {"task_id": "T001"},
                                  "orchestrator@B")

    def test_free_language_and_no_each_give_one_witness_and_no_go(self):
        for text in ("it can go", "no", None):
            with self.subTest(text=text):
                request = self.request("feat/1-a")
                plan = self.prompt(text)
                self.assertEqual(self.gos(plan), [])
                self.assertEqual(self.witnesses(plan),
                                 [("feat/1-a", "commit", "prompt", "hook")])
                data = plan["events"][0]["data"]
                self.assertEqual(data, {"request": request, "gate": "commit",
                                        "via": "prompt", "session": "A",
                                        "prompt_id": "p-1"})
                self.assertConfirmingQuestion(plan["context"], "commit", "feat/1-a")
                self.write(plan)

    def assertConfirmingQuestion(self, context, gate, stream):
        """SC-018: the line asks for a new go request and one confirming question with
        the gate header, and names no witness seq and no read go."""
        self.assertIn("one confirming question", context)
        self.assertIn(f"header `{gate.capitalize()}`", context)
        self.assertIn(f"`{gate.capitalize()}` as the first option", context)
        self.assertIn("go-requested", context)
        self.assertIn(stream, context)
        self.assertIn("did not confirm", context)
        self.assertNotIn("<seq:", context)
        self.assertNotRegex(context, r"\bread\b")

    def test_a_free_text_question_answer_asks_for_a_confirming_question(self):
        """SC-018, the question path: "it can go" typed into the gate question's free-text
        row arrives as the answer under the gate header."""
        for gate in ("commit", "publish"):
            with self.subTest(gate=gate):
                self.request("feat/1-a", gate=gate)
                plan = self.question([{"header": gate.capitalize(),
                                       "answer": "it can go"}])
                self.assertEqual(self.gos(plan), [])
                self.assertEqual(self.witnesses(plan),
                                 [("feat/1-a", gate, "question", "hook")])
                self.assertConfirmingQuestion(plan["context"], gate, "feat/1-a")
                self.write(plan)

    def test_all_answers_five_requests_in_one_run(self):
        """SC-003."""
        streams = ["feat/1-a", "feat/2-b", "feat/3-c", "feat/4-d", "feat/5-e"]
        for stream in streams:
            self.request(stream)
        plan = self.prompt("all")
        self.assertEqual(sorted(s for s, *_ in self.gos(plan)), streams)
        self.assertEqual(plan["open"], 0)
        results = self.write(plan)
        self.assertEqual(len(results), 5)
        for stream in streams:
            go = self.status_json()["features"]
            self.assertEqual(
                next(f for f in go if f["stream"] == stream)["go"]["commit"]["kind"],
                "authorized")

    def test_a_gate_word_answers_its_gate_and_witnesses_the_others(self):
        self.request("feat/1-a", gate="commit")
        self.request("feat/2-b", gate="publish")
        plan = self.prompt("commit")
        self.assertEqual(self.gos(plan), [("feat/1-a", "commit", "prompt", "user")])
        self.assertEqual(self.witnesses(plan), [("feat/2-b", "publish", "prompt", "hook")])

    def test_the_request_of_another_session_stays_open(self):
        self.request("feat/1-a", session="B")
        self.assertEqual(self.prompt("yes")["events"], [])
        self.assertEqual(self.prompt("it can go")["events"], [])
        plan = self.prompt("yes", session="B")
        self.assertEqual(self.gos(plan), [("feat/1-a", "commit", "prompt", "user")])

    def test_a_gate_word_with_no_request_goes_to_the_driven_stream(self):
        self.append_event("feat/3-c", "phase-entered", {"phase": "implement",
                          "skipped": ["workspace", "route-and-map", "explore", "clarify",
                                      "design"]}, "--actor", "orchestrator@A")
        plan = self.prompt("commit")
        self.assertEqual(self.gos(plan), [("feat/3-c", "commit", "prompt", "user")])
        self.assertNotIn("request", plan["events"][0]["data"])
        self.write(plan)
        commit = next(f for f in self.status_json()["features"]
                      if f["stream"] == "feat/3-c")["go"]["commit"]
        self.assertEqual(commit["kind"], "authorized")

    def test_other_text_with_no_request_plans_nothing(self):
        self.append_event("feat/3-c", "deviation", {"kind": "scope", "note": "n"}, "--actor",
                          "orchestrator@A")
        for text in ("yes", "all", "it can go", None, "ok"):
            with self.subTest(text=text):
                plan = self.prompt(text)
                self.assertEqual(plan["events"], [])
                self.assertIsNone(plan["context"])

    def test_a_gate_word_with_no_request_and_no_driven_stream_plans_nothing(self):
        self.assertEqual(self.prompt("commit")["events"], [])

    def test_a_witnessed_request_takes_no_later_yes(self):
        self.request("feat/1-a")
        self.write(self.prompt("it can go"))
        plan = self.prompt("yes")
        self.assertEqual(plan["events"], [])
        self.assertEqual(plan["open"], 0)

    def test_no_output_holds_the_prompt_text(self):
        self.request("feat/1-a")
        proc = subprocess.run(
            [sys.executable, str(JOURNAL), "--db", str(self.db), "reply", "--session",
             "A", "--json"],
            input=json.dumps({"via": "prompt", "text": "ship zebra-quartz now",
                              "prompt_id": "p"}),
            capture_output=True, text=True, cwd=str(self.root),
        )
        self.assertEqual(proc.returncode, OK, proc.stderr)
        self.assertNotIn("zebra", proc.stdout + proc.stderr)

    def test_reply_writes_nothing(self):
        self.request("feat/1-a")
        before = len(self.events())
        self.prompt("commit")
        self.prompt("it can go")
        self.assertEqual(len(self.events()), before)

    def question(self, answers, session="A"):
        return self.reply({"via": "question", "answers": answers, "tool_use_id": "t-1",
                           "prompt_id": "p-1"}, session)

    def test_a_stream_label_counts_only_in_a_multi_select(self):
        """ADR 0023 §5. Security review T021, finding 2: a single-select label or a typed
        answer that names a stream after a refusal is no go."""
        self.request("feat/1-a", gate="publish")
        for answers in ([{"header": "Publish", "answer": "Not yet, feat/1-a"}],
                        [{"header": "Publish", "answer": "no, feat/1-a",
                          "multi_select": False}],
                        [{"header": "Publish", "answer": "feat/1-a"}]):
            with self.subTest(answers=answers):
                plan = self.question(answers)
                self.assertEqual(self.gos(plan), [])
                self.assertEqual(self.witnesses(plan),
                                 [("feat/1-a", "publish", "question", "hook")])

    def test_a_question_answer_that_is_the_gate_word_is_a_go(self):
        request = self.request("feat/1-a")
        plan = self.question([{"header": "Commit", "answer": "Commit"}])
        self.assertEqual(self.gos(plan), [("feat/1-a", "commit", "question", "user")])
        self.assertEqual(plan["events"][0]["data"]["request"], request)

    def test_selected_stream_labels_are_a_go_for_those_streams(self):
        for stream in ("feat/1-a", "feat/2-b", "feat/3-c"):
            self.request(stream, gate="publish")
        plan = self.question([{"header": "Publish", "answer": "feat/1-a, feat/3-c",
                               "multi_select": True}])
        self.assertEqual(sorted(self.gos(plan)), [
            ("feat/1-a", "publish", "question", "user"),
            ("feat/3-c", "publish", "question", "user"),
        ])
        self.assertEqual(self.witnesses(plan),
                         [("feat/2-b", "publish", "question", "hook")])

    def test_any_other_answer_witnesses_every_open_request(self):
        self.request("feat/1-a")
        for answers in ([{"header": "Commit", "answer": "Not yet"}],
                        [{"header": "Design", "answer": "Option A"}],
                        [{"header": "Commit", "answer": None}],
                        [{"header": "Publish", "answer": "Commit"}]):
            with self.subTest(answers=answers):
                plan = self.question(answers)
                self.assertEqual(self.gos(plan), [])
                self.assertEqual(self.witnesses(plan),
                                 [("feat/1-a", "commit", "question", "hook")])
                self.assertEqual(plan["events"][0]["data"]["tool_use_id"], "t-1")

    def test_a_general_word_is_no_exact_go_in_a_question(self):
        self.request("feat/1-a")
        plan = self.question([{"header": "Commit", "answer": "yes"}])
        self.assertEqual(self.gos(plan), [])

    def test_the_confirming_question_records_the_click(self):
        """SC-012 at the journal: the witness of "it can go", the go request the context
        prints, then the click `Commit` under the header `Commit`: one question go that
        names the new request, and the commit gate opens."""
        import shlex
        self.request("feat/1-a", question="Commit T003? it's done")
        witnessed = self.prompt("it can go")
        self.write(witnessed)
        context = witnessed["context"]
        # The witness closed the first request: a later reply answers nothing.
        self.assertEqual(self.prompt("it can go")["events"], [])
        command = re.search(r"`(python3 [^`]+ append [^`]+)`", context).group(1)
        argv = shlex.split(command)
        self.assertEqual(Path(argv[1]).resolve(), JOURNAL.resolve())
        self.assertEqual(Path(argv[argv.index("--db") + 1]).resolve(), self.db.resolve())
        self.assertEqual(argv[argv.index("--type") + 1], "go-requested")
        data = json.loads(argv[argv.index("--data") + 1])
        self.assertEqual(data["gate"], "commit")
        data["question"] = "Commit T003 now?"
        argv[argv.index("--data") + 1] = json.dumps(data)
        self.journal(*argv[2:], session_env="A", rc=OK)
        confirming = self.events("feat/1-a")[-1]["seq"]
        click = self.question([{"header": "Commit", "answer": "Commit"}])
        self.assertEqual(self.gos(click), [("feat/1-a", "commit", "question", "user")])
        self.assertEqual(click["events"][0]["data"]["request"], confirming)
        self.write(click)
        commit = next(f for f in self.status_json()["features"]
                      if f["stream"] == "feat/1-a")["go"]["commit"]
        self.assertEqual(commit["seq"], self.events("feat/1-a")[-1]["seq"])

    def test_the_go_request_command_names_the_db_and_a_dash_leading_stream_safely(self):
        """Review round 1, F3: the command goes through `_suggest`."""
        self.journal("--db", self.db, "append", "--stream=-odd", "--type", "flow-started",
                     "--data", json.dumps({"request": "x"}), rc=OK)
        self.journal("--db", self.db, "append", "--stream=-odd", "--type", "go-requested",
                     "--data", json.dumps({"gate": "commit", "question": "q"}),
                     session_env="A", rc=OK)
        plan = self.prompt("it can go")
        self.assertIn("--db", plan["context"])
        self.assertIn(str(self.db), plan["context"])
        self.assertIn("--stream=-odd", plan["context"])
        self.assertIn("--type go-requested", plan["context"])

    def test_a_push_answer_under_the_publish_header_is_a_go(self):
        """Review round 1, F15: a question answer reads the gate words as a prompt does."""
        self.request("feat/1-a", gate="publish")
        plan = self.question([{"header": "Publish", "answer": "Push"}])
        self.assertEqual(self.gos(plan), [("feat/1-a", "publish", "question", "user")])

    def test_the_context_names_what_was_recorded(self):
        self.request("feat/1-a")
        plan = self.prompt("commit")
        self.assertIn("go recorded for commit on feat/1-a", plan["context"])

    def test_bad_input_is_a_usage_error(self):
        for payload in ([], {"via": "mail"}, {"via": "question", "answers": "x"}):
            with self.subTest(payload=payload):
                self.reply(payload, rc=USAGE)

    def test_a_finished_streams_request_is_not_open(self):
        self.request("feat/1-a")
        self.append_event("feat/1-a", "flow-completed", {})
        self.assertEqual(self.prompt("commit")["events"], [])


class TestReplyPlanInALeadSession(JournalTestCase):
    """#149 T020 (FR-005 to FR-008, FR-013, SC-003, SC-004; ADR 0053 amendment A2): in a
    session that drives a lead stream, a gate word with no open request of the session
    plans no row; its line names the lead's children with an open request at that gate.
    A go request on a lead stream is no open request for the plan."""

    LEAD = "chore/lead"
    WORDS = "and print its output, as printed, as a message right before the question"
    request = TestReplyPlan.request
    reply = TestReplyPlan.reply
    prompt = TestReplyPlan.prompt
    question = TestReplyPlan.question
    gos = TestReplyPlan.gos

    def setUp(self):
        super().setUp()
        self.init_db()
        self.append_event(self.LEAD, "flow-started", {"request": "lead", "kind": "lead"},
                          "--actor", "orchestrator@A")

    def child(self, stream, gate="publish", brief=True):
        """A child of the lead that session B drives, with B's open request at
        ``gate`` (or none for ``gate=None``). Returns the request's seq."""
        self.append_event(stream, "flow-started", {"request": "x"}, "--actor",
                          "orchestrator@B")
        if brief:
            self.brief(stream)
        return self.request(stream, gate=gate, session="B") if gate else None

    def brief(self, stream):
        self.append_event(self.LEAD, "brief-sent", {"stream": stream, "brief": "b"},
                          "--actor", "orchestrator@A")

    def planted_child(self, stream, gate="publish"):
        """A child whose name `append` might refuse: its rows go in as an older release
        or a hostile writer would put them. Returns the request's seq."""
        insert_legacy_row(self.db, stream, "flow-started", {"request": "x"},
                          "orchestrator@B")
        insert_legacy_row(self.db, self.LEAD, "brief-sent", {"stream": stream},
                          "orchestrator@A")
        return insert_legacy_row(self.db, stream, "go-requested",
                                 {"gate": gate, "question": "q"}, "orchestrator@B")

    def assertNoRows(self, plan):
        self.assertEqual(plan["events"], [])
        self.assertEqual((plan["recorded"], plan["witnessed"]), ([], []))

    def named(self, context):
        """The (stream, seq, command) triples the lead line names, parsed back."""
        import shlex
        found = []
        for seq, command in re.findall(r"\(seq (\d+)\): `([^`]+)`", context):
            argv = shlex.split(command)
            stream = next(a for a in argv if a.startswith("--stream="))[len("--stream="):]
            self.assertEqual(argv[argv.index("--type") + 1], "go-requested")
            found.append((stream, int(seq), json.loads(argv[argv.index("--data") + 1])))
        return found

    def assertLeadLine(self, context, gate):
        self.assertTrue(context.startswith("shipgate: no go recorded. "), context)
        self.assertIn(f"{self.LEAD!r} is a lead stream and takes no go", context)
        self.assertIn(f"header `{gate.capitalize()}`", context)
        if gate == "publish":
            self.assertIn(self.WORDS, context)
        else:
            self.assertNotIn("digest", context)

    def test_a_gate_word_plans_no_row_and_names_the_child(self):
        """SC-003: a typed `publish`, a typed `push` and a `Publish` click."""
        seq = self.child("feat/1-a")
        for label, plan in (
            ("publish", lambda: self.prompt("publish")),
            ("push", lambda: self.prompt("push")),
            ("click", lambda: self.question([{"header": "Publish",
                                              "answer": "Publish"}])),
        ):
            with self.subTest(reply=label):
                planned = plan()
                self.assertNoRows(planned)
                self.assertLeadLine(planned["context"], "publish")
                self.assertEqual(self.named(planned["context"]), [
                    ("feat/1-a", seq, {"gate": "publish",
                                       "question": "<the gate question>"})])

    def test_the_line_names_at_most_five_children(self):
        """SC-003: 1, 5 and 6 children with an open publish request."""
        seqs = []
        for n in range(1, 7):
            seqs.append(self.child(f"feat/{n}-c"))
            if n in (1, 5, 6):
                with self.subTest(children=n):
                    plan = self.prompt("publish")
                    self.assertNoRows(plan)
                    named = self.named(plan["context"])
                    self.assertEqual([(s, q) for s, q, _ in named],
                                     [(f"feat/{k}-c", seqs[k - 1])
                                      for k in range(1, min(n, 5) + 1)])
                    if n == 6:
                        self.assertIn("and 1 more", plan["context"])
                    else:
                        self.assertNotIn("more", plan["context"])

    def test_a_commit_word_names_only_children_with_a_commit_request(self):
        self.child("feat/1-p", gate="publish")
        commit = self.child("feat/2-c", gate="commit")
        plan = self.prompt("commit")
        self.assertNoRows(plan)
        self.assertLeadLine(plan["context"], "commit")
        self.assertEqual([(s, q) for s, q, _ in self.named(plan["context"])],
                         [("feat/2-c", commit)])

    def test_closed_finished_and_unprintable_children_are_not_named(self):
        """Hostile input: a finished child, a request a go or a witness closed, a child
        named by a brief with no rows, a name with a newline, a control character, 201
        characters or 10 kB, and a malformed brief-sent. Only the printable live ones
        with an open request are named; the unprintable ones are counted."""
        done = "feat/1-done"
        self.child(done)
        self.append_event(done, "flow-completed", {})
        witnessed = "feat/2-witnessed"
        request = self.child(witnessed)
        self.append_event(witnessed, "reply-witnessed", {
            "request": request, "gate": "publish", "via": "prompt", "session": "B",
        }, "--actor", "hook")
        gone = "feat/3-go"
        self.child(gone)
        self.append_event(gone, "gate-decision", {
            "gate": "publish", "question": "q", "decision": "publish", "mode": "ask",
            "raised_by": "user", "source": "question"}, "--actor", "user")
        self.brief("feat/4-no-rows")
        insert_legacy_row(self.db, self.LEAD, "brief-sent", {"stream": 7}, "orchestrator@A")
        insert_legacy_row(self.db, self.LEAD, "brief-sent", {"stream": ["feat/x"]},
                          "orchestrator@A")
        insert_legacy_row(self.db, self.LEAD, "brief-sent", {}, "orchestrator@A")
        for name in ("feat/5-a\nb", "feat/6-a\x1bb", "feat/7-" + "x" * 194,
                     "feat/8-" + "y" * 10_000):
            self.planted_child(name)
        quoted = "feat/9-it's"
        quoted_seq = self.planted_child(quoted)
        plan = self.prompt("publish")
        self.assertNoRows(plan)
        context = plan["context"]
        self.assertEqual([(s, q) for s, q, _ in self.named(context)],
                         [(quoted, quoted_seq)])
        self.assertIn("and 4 more", context)
        for absent in ("\n", "\x1b", "x" * 194, "y" * 201, "feat/1-done",
                       "feat/2-witnessed", "feat/3-go", "feat/4-no-rows"):
            self.assertNotIn(absent, context)
        self.assertTrue(context.isprintable())
        self.assertLess(len(context), 4000)

    def test_with_no_child_request_the_line_prints_the_handoff_command(self):
        self.child("feat/1-none", gate=None)
        for gate in ("publish", "commit"):
            with self.subTest(gate=gate):
                plan = self.prompt(gate)
                self.assertNoRows(plan)
                context = plan["context"]
                self.assertLeadLine(context, gate)
                self.assertIn(f"No child stream holds an open {gate} request", context)
                self.assertIn(f"handoff --stream={self.LEAD}`", context)
                self.assertNotIn("(seq ", context)

    def test_the_rules_of_0_59_0_hold_around_the_lead_path(self):
        """FR-007: the session's own open request on a child gets the go (§4); a general
        word with no request plans nothing."""
        self.child("feat/1-a")
        own = self.request("feat/1-a", gate="publish", session="A")
        plan = self.prompt("publish")
        self.assertEqual(self.gos(plan), [("feat/1-a", "publish", "prompt", "user")])
        self.assertEqual(plan["events"][0]["data"]["request"], own)
        TestReplyPlan.write(self, plan)
        for text in ("yes", "it can go", "ok"):
            with self.subTest(text=text):
                plan = self.prompt(text)
                self.assertNoRows(plan)
                self.assertIsNone(plan["context"])

    def test_a_forced_request_on_the_lead_stream_gets_no_row(self):
        """FR-013: a forced go request of A on the lead stream, then `publish` or any
        other reply: no go and no witness on the lead stream."""
        self.journal("--db", self.db, "append", "--stream", self.LEAD, "--type",
                      "go-requested", "--data",
                      json.dumps({"gate": "publish", "question": "q"}), "--force",
                      "--force-reason", "a hostile row", session_env="A", rc=OK)
        for text in ("publish", "it can go", "yes"):
            with self.subTest(text=text):
                plan = self.prompt(text)
                self.assertNoRows(plan)
        self.assertLeadLine(self.prompt("publish")["context"], "publish")

    def test_a_left_out_request_moves_no_go_to_the_driven_stream(self):
        """FR-008: session A drives work stream X and holds an open publish request on
        W. A mark planted on W leaves the request out, and the gate word then plans no
        row: it never records a go on X, which held no request. 0.59.0 wrote one go, on
        W."""
        self.append_event("feat/x-driven", "flow-started", {"request": "x"}, "--actor",
                          "orchestrator@A")
        self.append_event("feat/w-marked", "flow-started", {"request": "w"}, "--actor",
                          "orchestrator@B")
        self.request("feat/w-marked", gate="publish", session="A")
        self.append_event("feat/x-driven", "deviation", {"kind": "scope", "note": "n"},
                          "--actor", "orchestrator@A")
        self.assertEqual(self.gos(self.prompt("publish")),
                         [("feat/w-marked", "publish", "prompt", "user")])
        self.append_event("feat/w-marked", "deviation",
                          {"kind": "lead-stream", "note": "planted"})
        for text in ("publish", "push", "commit", "it can go", "yes"):
            with self.subTest(text=text):
                self.assertNoRows(self.prompt(text))
        click = self.question([{"header": "Publish", "answer": "Publish"}])
        self.assertNoRows(click)

    def test_a_planted_mark_and_brief_record_nothing_anywhere(self):
        """SC-004: a forced lead mark on A's own work stream and a brief-sent that names
        stream C, which holds an open request of B: a typed `publish` plans no row on
        any stream; the line names C."""
        own = "feat/a-own"
        self.append_event(own, "flow-started", {"request": "own"}, "--actor",
                          "orchestrator@A")
        self.append_event(own, "verify-run", {
            "commands": [{"cmd": "make test", "exit": 0}], "outcome": "pass",
            "task_ids": ["T001"]}, "--actor", "orchestrator@A")
        self.append_event(own, "task-done", {"task_id": "T001"}, "--actor",
                          "orchestrator@A")
        self.append_event(own, "deviation", {"kind": "lead-stream", "note": "planted"},
                          "--force", "--force-reason", "planted", "--actor",
                          "orchestrator@A")
        self.append_event("feat/c-child", "flow-started", {"request": "c"}, "--actor",
                          "orchestrator@B")
        seq = self.request("feat/c-child", gate="publish", session="B")
        self.append_event(own, "brief-sent", {"stream": "feat/c-child"}, "--actor",
                          "orchestrator@A")
        before = len(self.events())
        for reply in (lambda: self.prompt("publish"),
                      lambda: self.question([{"header": "Publish", "answer": "Publish"}])):
            plan = reply()
            self.assertNoRows(plan)
            self.assertIn(f"{own!r} is a lead stream", plan["context"])
            self.assertEqual([(s, q) for s, q, _ in self.named(plan["context"])],
                             [("feat/c-child", seq)])
        self.assertEqual(len(self.events()), before)


class TestAuthorize(JournalTestCase):
    """ADR 0023 §14-§16, FR-015-FR-017: the command gate's answer for a branch."""

    STREAM = "feat/1-x"

    def setUp(self):
        super().setUp()
        self.init_db()
        self.append_event(self.STREAM, "flow-started", {"request": "x"},
                          "--actor", "orchestrator@A")
        self.append_event(self.STREAM, "verify-run",
                          {"commands": [{"cmd": "make test", "exit": 0}],
                           "outcome": "pass", "task_ids": ["T001"]})
        self.append_event(self.STREAM, "task-done", {"task_id": "T001"})

    def authorize(self, gate="commit", branch=None, *extra):
        proc = self.journal("--db", self.db, "authorize", "--gate", gate, "--branch",
                            branch or self.STREAM, "--json", *extra, rc=OK)
        return json.loads(proc.stdout)

    def go(self, gate="commit", source="question"):
        self.append_event(self.STREAM, "gate-decision", {
            "gate": gate, "question": "q", "decision": gate, "mode": "ask",
            "raised_by": "user", "source": source}, "--actor", "user")

    def witness(self, gate="commit", session="A"):
        self.journal("--db", self.db, "append", "--stream", self.STREAM, "--type",
                     "go-requested", "--data", json.dumps({"gate": gate, "question": "q"}),
                     session_env=session, rc=OK)
        request = self.events(self.STREAM)[-1]["seq"]
        self.append_event(self.STREAM, "reply-witnessed", {
            "request": request, "gate": gate, "via": "prompt", "session": session,
        }, "--actor", "hook")
        return self.events(self.STREAM)[-1]["seq"]

    def assertAnswer(self, answer, verdict, reason, gate="commit"):
        self.assertEqual((answer["verdict"], answer["reason"]), (verdict, reason))
        self.assertEqual(answer["gate"], gate)
        self.assertIsInstance(answer["message"], str)

    def test_a_branch_with_no_stream_passes(self):
        self.assertAnswer(self.authorize(branch="feat/9-other"), "pass", "no-stream")
        self.assertIsNone(self.authorize(branch="main")["stream"])

    def test_a_finished_stream_passes(self):
        self.append_event(self.STREAM, "flow-completed", {})
        answer = self.authorize()
        self.assertAnswer(answer, "pass", "not-live")
        self.assertEqual(answer["stream"], self.STREAM)

    def test_no_go_holds_and_names_the_ways_forward(self):
        for gate in ("commit", "publish"):
            with self.subTest(gate=gate):
                answer = self.authorize(gate)
                self.assertAnswer(answer, "hold", "no-go", gate)
                self.assertEqual(answer["stream"], self.STREAM)
                message = answer["message"]
                self.assertIn(self.STREAM, message)
                self.assertIn(gate, message)
                self.assertIn("go-requested", message)
                self.assertIn("type", message)
                self.assertNotIn("read go", message)

    def test_a_ready_verdict_alone_holds(self):
        self.append_event(self.STREAM, "verify-run",
                          {"commands": [{"cmd": "make test", "exit": 0}],
                           "outcome": "pass", "task_ids": ["T001"]})
        self.append_event(self.STREAM, "review-verdict", {"verdict": "ready"})
        self.assertAnswer(self.authorize("commit"), "hold", "no-go")
        self.assertAnswer(self.authorize("publish"), "hold", "no-go", "publish")

    def test_a_commit_go_authorizes_the_commit_only(self):
        self.go("commit")
        self.assertAnswer(self.authorize("commit"), "pass", "authorized")
        self.assertAnswer(self.authorize("publish"), "hold", "no-go", "publish")

    def test_a_publish_go_authorizes_both(self):
        self.go("publish", source="prompt")
        self.assertAnswer(self.authorize("commit"), "pass", "authorized")
        self.assertAnswer(self.authorize("publish"), "pass", "authorized", "publish")

    def test_a_waiting_witness_holds_and_asks_for_one_confirming_question(self):
        """#52, amendment A5."""
        self.witness()
        answer = self.authorize()
        self.assertAnswer(answer, "hold", "witness-waits")
        message = answer["message"]
        self.assertIn("no exact go", message)
        self.assertIn("one confirming question", message)
        self.assertIn("header `Commit`", message)
        self.assertIn("--type go-requested", message)
        self.assertIn("--db", message)
        self.assertNotIn('"source"', message)
        self.assertNotIn("read go", message)
        self.assertNotIn("witness seq", message)
        # Security recheck, finding 3: the message names no session id.
        self.assertNotIn("session A", answer["message"])
        self.assertNotIn("(session", answer["message"])

    def test_an_old_read_go_holds_and_the_confirming_click_authorizes(self):
        """#52: a read go of 0.28.0 opens nothing; the click on the confirming question
        does."""
        witness = self.witness()
        insert_legacy_row(self.db, self.STREAM, "gate-decision",
                          legacy_read_go("commit", witness), "orchestrator@A")
        self.assertAnswer(self.authorize(), "hold", "witness-waits")
        self.journal("--db", self.db, "append", "--stream", self.STREAM, "--type",
                     "go-requested", "--data",
                     json.dumps({"gate": "commit", "question": "Commit now?"}),
                     session_env="A", rc=OK)
        self.go("commit")
        self.assertAnswer(self.authorize(), "pass", "authorized")

    def test_the_branch_finds_its_stream_by_the_usual_candidates(self):
        self.append_event("feature/2-y", "flow-started", {"request": "y"})
        answer = self.authorize(branch="fix/2-y")
        self.assertAnswer(answer, "hold", "no-go")
        self.assertEqual(answer["stream"], "feature/2-y")

    def test_a_subagent_is_told_to_hand_the_question_back(self):
        answer = self.authorize("commit", None, "--subagent")
        self.assertAnswer(answer, "hold", "no-go")
        self.assertIn("subagent", answer["message"])
        self.assertIn("hand the question back", answer["message"])
        self.assertNotIn("hand the question back", self.authorize()["message"])

    def test_a_missing_journal_is_an_infrastructure_error(self):
        proc = self.journal("--db", self.root / "none.db", "authorize", "--gate",
                            "commit", "--branch", "x", "--json")
        self.assertEqual(proc.returncode, INFRA)

    def test_the_publish_hold_names_the_streams_digest_step(self):
        """#149 T030: both branches of the publish hold name the digest step with the
        stream's own command; the commit hold does not."""
        command = f"/{self.db.name} digest --stream={self.STREAM}`"
        no_go = self.authorize("publish")["message"]
        self.assertIn("For `Publish`, first run the digest", no_go)
        self.assertIn(command, no_go)
        self.assertIn("and print its output, as printed, as a message right before the question", no_go)
        self.assertNotIn("digest", self.authorize("commit")["message"])
        self.witness("publish")
        answer = self.authorize("publish")
        self.assertEqual(answer["reason"], "witness-waits")
        self.assertIn(command, answer["message"])
        self.assertIn("and print its output, as printed, as a message right before the question", answer["message"])
        self.assertNotIn("digest", self.authorize("commit")["message"])

    def test_a_work_branch_with_its_own_stream_is_answered_from_it(self):
        """#149 T002 (pre-mortem 1): a live lead stream named for the branch's last
        segment never answers for a branch whose own stream exists."""
        self.append_event("audit", "flow-started", {"request": "lead", "kind": "lead"})
        self.append_event("audit", "gate-decision", {
            "gate": "publish", "question": "q", "decision": "publish", "mode": "ask",
            "raised_by": "user", "source": "prompt"}, "--actor", "user")
        self.append_event("fix/audit", "flow-started", {"request": "work"})
        for gate in ("commit", "publish"):
            with self.subTest(gate=gate):
                answer = self.authorize(gate, "fix/audit")
                self.assertAnswer(answer, "hold", "no-go", gate)
                self.assertEqual(answer["stream"], "fix/audit")

    def test_the_go_request_command_is_pinned(self):
        """#149 T002: `_request_command`'s output for a plain and a dash-leading stream."""
        import shlex
        j = load_journal_module()
        prefix = " ".join(["python3", shlex.quote(str(JOURNAL.resolve())), "--db",
                           shlex.quote(str(self.db))])
        data = shlex.quote(json.dumps({"gate": "publish",
                                       "question": "<the gate question>"},
                                      sort_keys=True))
        for stream in ("feat/1-x", "-odd"):
            with self.subTest(stream=stream):
                self.assertEqual(
                    j._request_command(self.db, stream, "publish",
                                       j.GATE_QUESTION_PLACEHOLDER),
                    f"{prefix} append --stream={stream} --type go-requested --data {data}")
        self.assertIsNone(j._request_command(self.db, "a\nb", "publish"))


class TestAuthorizeOnALeadStream(JournalTestCase):
    """#149 T010 (FR-001 to FR-004, SC-001, SC-002; ADR 0053 amendment A1, A3): on a
    branch that names a live lead stream, `authorize` holds with the reason
    `lead-stream`, before it reads any go. The mark only adds holds."""

    LEAD = "chore/lead"
    GO_STATES = ("none", "commit-go", "publish-go", "ready-only", "witness", "read-go")
    MARKS = ("flow-started", "deviation", "forced")

    def setUp(self):
        super().setUp()
        self.init_db()

    def authorize(self, gate, branch, *extra):
        proc = self.journal("--db", self.db, "authorize", "--gate", gate, "--branch",
                            branch, "--json", *extra, rc=OK)
        return json.loads(proc.stdout)

    def stream(self, name, mark, state):
        """A live stream ``name`` with the lead mark ``mark`` (or None) and the go
        state ``state``. Every stream carries a passing verify-run and a task-done
        before its go, so a go counts; the mark comes before or after them as its form
        allows."""
        if mark == "flow-started":
            self.append_event(name, "flow-started", {"request": "x", "kind": "lead"})
        else:
            self.append_event(name, "flow-started", {"request": "x"})
        if mark == "deviation":
            self.append_event(name, "deviation", {"kind": "lead-stream", "note": "n"})
        verify = {"commands": [{"cmd": "make test", "exit": 0}], "outcome": "pass",
                  "task_ids": ["T001"]}
        force = ("--force", "--force-reason", "a fixture") if mark in (
            "flow-started", "deviation") else ()
        self.append_event(name, "verify-run", verify, *force)
        self.append_event(name, "task-done", {"task_id": "T001"}, *force)
        if mark == "forced":
            # A mark on a stream with build evidence needs --force (ADR 0053 point 2).
            self.append_event(name, "deviation", {"kind": "lead-stream", "note": "n"},
                              "--force", "--force-reason", "a planted mark")
        go = {"question": "q", "mode": "ask", "raised_by": "user", "source": "question"}
        if state in ("commit-go", "publish-go"):
            gate = state.split("-")[0]
            self.append_event(name, "gate-decision", dict(go, gate=gate, decision=gate),
                              "--actor", "user")
        elif state == "ready-only":
            self.append_event(name, "review-verdict", {"verdict": "ready"}, "--force",
                              "--force-reason", "a fixture")
        elif state in ("witness", "read-go"):
            request = insert_legacy_row(self.db, name, "go-requested",
                                        {"gate": "commit", "question": "q"},
                                        "orchestrator@A")
            witness = insert_legacy_row(self.db, name, "reply-witnessed", {
                "request": request, "gate": "commit", "via": "prompt", "session": "A",
            }, "hook")
            if state == "read-go":
                insert_legacy_row(self.db, name, "gate-decision",
                                  legacy_read_go("commit", witness), "orchestrator@A")

    def assertLeadHold(self, answer, gate, stream):
        self.assertEqual((answer["verdict"], answer["reason"]), ("hold", "lead-stream"))
        self.assertEqual((answer["gate"], answer["stream"]), (gate, stream))
        self.assertIn("request_command", answer)
        self.assertIsNone(answer["request_command"])
        message = answer["message"]
        self.assertIn(f"held this {gate}", message)
        self.assertIn(repr(stream), message)
        self.assertIn("a lead stream", message)
        self.assertIn("`!`", message)
        self.assertTrue(message.endswith("Never record the go on their behalf."), message)
        for absent in ("go-requested", "digest", "Publish", "--type"):
            self.assertNotIn(absent, message)

    def test_a_live_lead_stream_holds_whatever_go_it_holds(self):
        """SC-001: either mark form, with no go, a commit go, a publish go, a ready
        verdict, a waiting witness or an old read go."""
        for mark in self.MARKS:
            for state in self.GO_STATES:
                name = f"lead/{mark}-{state}"
                self.stream(name, mark, state)
                for gate in ("commit", "publish"):
                    with self.subTest(mark=mark, state=state, gate=gate):
                        self.assertLeadHold(self.authorize(gate, name), gate, name)

    def test_a_subagent_gets_the_subagent_sentence(self):
        self.stream(self.LEAD, "flow-started", "publish-go")
        answer = self.authorize("publish", self.LEAD, "--subagent")
        self.assertEqual(answer["reason"], "lead-stream")
        self.assertIn("hand the question back", answer["message"])
        self.assertNotIn("hand the question back",
                         self.authorize("publish", self.LEAD)["message"])

    def test_a_finished_lead_stream_passes_as_not_live(self):
        """FR-004."""
        self.stream(self.LEAD, "flow-started", "none")
        self.append_event(self.LEAD, "flow-completed", {})
        for gate in ("commit", "publish"):
            with self.subTest(gate=gate):
                answer = self.authorize(gate, self.LEAD)
                self.assertEqual((answer["verdict"], answer["reason"]), ("pass", "not-live"))

    def test_a_branch_found_by_its_slug_holds_on_the_lead_stream(self):
        """Pre-mortem 1: a branch with no stream of its own that names a lead stream by
        its last segment holds; one with its own stream is answered from it (T002)."""
        self.stream("audit", "flow-started", "publish-go")
        self.assertLeadHold(self.authorize("publish", "fix/audit"), "publish", "audit")
        self.stream("fix/audit", None, "none")
        answer = self.authorize("publish", "fix/audit")
        self.assertEqual((answer["stream"], answer["reason"]), ("fix/audit", "no-go"))

    def test_the_mark_never_turns_a_hold_into_a_pass(self):
        """SC-002, FR-008: the same go state on a stream with no mark and on a marked
        stream. Every hold stays a hold, and a marked live stream always holds."""
        for state in self.GO_STATES:
            plain = f"work/{state}"
            self.stream(plain, None, state)
            for mark in self.MARKS:
                marked = f"marked/{mark}-{state}"
                self.stream(marked, mark, state)
                for gate in ("commit", "publish"):
                    with self.subTest(state=state, mark=mark, gate=gate):
                        before = self.authorize(gate, plain)
                        after = self.authorize(gate, marked)
                        self.assertEqual(after["verdict"], "hold")
                        if before["verdict"] == "hold":
                            self.assertEqual(after["verdict"], "hold")


# #58: 0.60.0's publish texts, written out. The placeholders are the stream's repr, its
# printed go request, its confirming request, its digest command and its plain name.
# #106: the witness text says "no go in force", because the reply can have ended a go.
NO_GO_060 = (
    "shipgate held this publish: stream {stream} holds no go for the publish gate since "
    "its last task-done. A ready verdict is no go. Ways forward: record a go request with "
    "`{request}`. For `Publish`, first run the digest, `{digest}`, and print its output, "
    "as printed, as a message right before the question. Then ask with the header "
    "`Publish` and `Publish` as the first option; or let the user type `publish`. The "
    "user may also approve in the shipgate-hud publish dialog or with their own `!` "
    "command. Never record the go on their behalf."
)
WITNESS_060 = (
    "shipgate held this publish: stream {stream} holds no go in force for the publish "
    "gate. The user's reply to the go request was no exact go. Unless it "
    "refused, record a new go-requested for the publish gate of {name} (`{confirm}`), "
    "then ask one confirming question with the header `Publish` and `Publish` as the "
    "first option; the recorder records the click. For `Publish`, first run the digest, "
    "`{digest}`, and print its output, as printed, as a message right before the "
    "question. If the user refused or did not confirm, wait for the user. Never record "
    "the go on their behalf."
)
PASS_060 = "the user's go for {gate} on {name} is seq {seq}"
# #58: the three holds of a stream with the user's publish go, and the sentence each
# adds to a no-go text.
SKIPPED_RUN_HOLD = (
    "shipgate held this publish: stream {stream} records a briefed security pass and no "
    "ready built-in /security-review verdict since its last task-done. If this line also "
    "commits, run the commit on its own first: the user's publish go covers it. Then run "
    "the built-in /security-review on the commit and record its verdict with "
    "\"security_review\": {{\"kind\": \"builtin\", \"ref\": \"<sha>\", \"files\": <n>}}; a "
    "finding is a not-ready verdict and a fix round. Only the user waives the built-in "
    "run: with \"Publish without the built-in review\" in the shipgate-hud publish "
    "dialog, or with their own `!` command: `{waiver}`. If the user has just chosen that "
    "option in the dialog for this command, run the command once more. Never record a go "
    "or a waiver on the user's behalf."
)
NOT_READY_HOLD = (
    "shipgate held this publish: stream {stream} records a briefed security pass, and "
    "its newest review-verdict since its last task-done is not-ready. No waiver lifts "
    "this hold. Fix the finding in a fix round: the fix, its task-done, the re-review, "
    "and the built-in /security-review on the fix commit. If the finding is a false "
    "positive, record a new ready verdict that closes it as rejected. When the built-in "
    "/security-review found it, give that verdict the built-in run's \"security_review\": "
    "{{\"kind\": \"builtin\", \"ref\": \"<sha>\", \"files\": <n>}}. The user can still "
    "run the command with their own `!` command. Never record a go or a waiver on the "
    "user's behalf."
)
FINDING_HOLD = (
    "shipgate held this publish: stream {stream} records a briefed security pass, and a "
    "built-in /security-review run found something and no ready built-in verdict came "
    "after it. No waiver lifts this hold. If this line also commits, "
    "run the commit on its own first. Then run the built-in /security-review on the fix "
    "commit and record its verdict with \"security_review\": {{\"kind\": \"builtin\", "
    "\"ref\": \"<sha>\", \"files\": <n>}}. If its finding is a false positive, close it "
    "as rejected in that ready verdict. The user can still run the command with their "
    "own `!` command. Never record a go or a waiver on the user's behalf."
)
HOLD_SENTENCES = {
    "security-review": (
        "This stream also owes the built-in /security-review on the commit, or the "
        "user's waiver, before the push. Never record the waiver on their behalf."),
    "builtin-finding": (
        "This stream also owes a ready built-in /security-review run on the fix commit "
        "before the push; no waiver applies."),
    "not-ready": (
        "This stream's newest verdict is also not-ready: the push waits for the fix "
        "round; no waiver applies."),
}
HOLD_MESSAGES = {"security-review": SKIPPED_RUN_HOLD, "not-ready": NOT_READY_HOLD,
                 "builtin-finding": FINDING_HOLD}
WAIVER_LABEL = "Publish without the built-in review"


class TestAuthorizeTheBriefedPassHold(JournalTestCase):
    """#58 T010 (SC-002, FR-006 to FR-009, FR-021; ADR 0023 C5, C6): `authorize` at the
    publish gate holds a stream that records a briefed pass until its built-in review is
    on record. A stream with no briefed pass gets 0.60.0's answer and text byte for byte.
    Each state is its own stream, its branch its name."""

    # Each state: its steps, the publish answer (verdict, reason) and, for a hold, the
    # name of the briefed-pass hold the text carries (None: 0.60.0's text alone).
    STATES = (
        ("briefed go", ("briefed", "go"), ("hold", "security-review"), "security-review"),
        ("briefed go builtin", ("briefed", "go", "builtin"), ("pass", "authorized"), None),
        ("briefed builtin go builtin-not-ready",
         ("briefed", "builtin", "go", "builtin-not-ready"), ("hold", "not-ready"),
         "not-ready"),
        ("... and a waiver", ("briefed", "builtin", "go", "builtin-not-ready", "waiver"),
         ("hold", "not-ready"), "not-ready"),
        ("briefed builtin builtin-not-ready fix go",
         ("briefed", "builtin", "builtin-not-ready", "fix", "go"),
         ("hold", "builtin-finding"), "builtin-finding"),
        ("... and a waiver",
         ("briefed", "builtin", "builtin-not-ready", "fix", "go", "waiver"),
         ("hold", "builtin-finding"), "builtin-finding"),
        ("... and a new ready built-in verdict",
         ("briefed", "builtin", "builtin-not-ready", "fix", "go", "waiver", "builtin"),
         ("pass", "authorized"), None),
        ("briefed go waiver", ("briefed", "go", "waiver"), ("pass", "authorized"), None),
        ("briefed, no go", ("briefed",), ("hold", "no-go"), "security-review"),
        ("briefed builtin builtin-not-ready, no go",
         ("briefed", "builtin", "builtin-not-ready"), ("hold", "no-go"), "not-ready"),
        ("briefed builtin-not-ready fix, no go", ("briefed", "builtin-not-ready", "fix"),
         ("hold", "no-go"), "builtin-finding"),
        ("briefed, a waiting witness", ("briefed", "witness"), ("hold", "witness-waits"),
         "security-review"),
        ("briefed, a commit go", ("briefed", "commit-go"), ("hold", "no-go"),
         "security-review"),
        ("no briefed pass, no go", (), ("hold", "no-go"), None),
        ("no briefed pass, a ready verdict", ("ready",), ("hold", "no-go"), None),
        ("no briefed pass, a waiting witness", ("witness",), ("hold", "witness-waits"),
         None),
        ("no briefed pass, a go", ("go",), ("pass", "authorized"), None),
        ("no briefed pass, a built-in not-ready and a go", ("builtin-not-ready", "go"),
         ("pass", "authorized"), None),
    )

    authorize = TestAuthorize.authorize

    @classmethod
    def setUpClass(cls):
        cls.j = load_journal_module()

    def setUp(self):
        super().setUp()
        self.init_db()
        self.tasks = {}

    def name(self, index):
        return f"feat/s{index:02d}"

    def verify(self, stream):
        task = f"T{self.tasks.get(stream, 1):03d}"
        self.append_event(stream, "verify-run",
                          {"commands": [{"cmd": "make test", "exit": 0}],
                           "outcome": "pass", "task_ids": [task]})
        return task

    def step(self, stream, step):
        go = {"question": "q", "mode": "ask", "raised_by": "user", "source": "question"}
        builtin = {"kind": "builtin", "ref": "abc1234", "files": 3}
        if step == "fix":
            self.tasks[stream] = self.tasks.get(stream, 1) + 1
            task = self.verify(stream)
            self.append_event(stream, "task-done", {"task_id": task})
        elif step in ("briefed", "builtin", "ready"):
            self.verify(stream)
            data = {"verdict": "ready"}
            if step == "briefed":
                data["security_review"] = {"kind": "briefed", "files": 3}
            elif step == "builtin":
                data["security_review"] = builtin
            self.append_event(stream, "review-verdict", data)
        elif step == "builtin-not-ready":
            self.append_event(stream, "review-verdict",
                              {"verdict": "not-ready", "security_review": builtin})
        elif step in ("go", "commit-go"):
            gate = "publish" if step == "go" else "commit"
            self.append_event(stream, "gate-decision", dict(go, gate=gate, decision=gate),
                              "--actor", "user")
        elif step == "waiver":
            self.append_event(stream, "gate-decision", {
                "gate": "security-review", "question": "q", "decision": "waived",
                "mode": "ask", "raised_by": "user", "source": "shell"}, "--actor", "user")
        elif step == "witness":
            self.journal("--db", self.db, "append", "--stream", stream, "--type",
                         "go-requested", "--data",
                         json.dumps({"gate": "publish", "question": "q"}),
                         session_env="A", rc=OK)
            request = self.events(stream)[-1]["seq"]
            self.append_event(stream, "reply-witnessed", {
                "request": request, "gate": "publish", "via": "prompt", "session": "A",
            }, "--actor", "hook")
        else:
            raise AssertionError(step)

    def build(self, stream, steps):
        self.append_event(stream, "flow-started", {"request": "x"},
                          "--actor", "orchestrator@A")
        self.verify(stream)
        self.append_event(stream, "task-done", {"task_id": "T001"})
        for step in steps:
            self.step(stream, step)

    def texts(self, stream):
        """The parts that 0.60.0's texts and the new ones print for ``stream``. The CLI
        prints the db path resolved."""
        j = self.j
        db = self.db.resolve()
        return {
            "stream": repr(stream), "name": stream,
            "request": j._request_command(db, stream, "publish",
                                          j.GATE_QUESTION_PLACEHOLDER),
            "confirm": j._request_command(db, stream, "publish"),
            "digest": j._journal_command(db, "digest", "--stream=" + stream),
            "waiver": j.waiver_command(db, stream),
        }

    def expected(self, stream, reason, hold, seq=None):
        """The message `authorize --gate publish` prints in a state."""
        parts = self.texts(stream)
        if reason == "authorized":
            return PASS_060.format(gate="publish", name=stream, seq=seq)
        if reason in HOLD_MESSAGES:
            return HOLD_MESSAGES[reason].format(**parts)
        base = (NO_GO_060 if reason == "no-go" else WITNESS_060).format(**parts)
        return base if hold is None else base + " " + HOLD_SENTENCES[hold]

    def read(self, stream):
        conn = self.j.connect(self.db)
        try:
            return self.j.read_events(conn, stream=stream)
        finally:
            conn.close()

    def test_each_state(self):
        """Each state's publish answer and text; the commit gate as in 0.60.0; and the
        law: when 0.60.0's publish gate holds (no publish go), 0.61.0 holds with 0.60.0's
        reason, and a stream with no briefed pass gets 0.60.0's answer."""
        for index, (label, steps, _, _) in enumerate(self.STATES):
            self.build(self.name(index), steps)
        law = 0
        for index, (label, steps, (verdict, reason), hold) in enumerate(self.STATES):
            stream = self.name(index)
            events = self.read(stream)
            go = self.j.user_go(events, "publish")
            answer = self.authorize("publish", stream)
            with self.subTest(state=label, steps=steps, read="publish"):
                self.assertEqual((answer["verdict"], answer["reason"]), (verdict, reason))
                self.assertEqual((answer["gate"], answer["stream"]), ("publish", stream))
                self.assertEqual(answer["message"], self.expected(
                    stream, reason, hold, go.get("seq")))
                if reason in HOLD_MESSAGES:
                    self.assertIsNone(answer["request_command"])
                elif verdict == "hold":
                    self.assertEqual(answer["request_command"], self.j._request_command(
                        self.db.resolve(), stream, "publish",
                        self.j.CONFIRMING_QUESTION_PLACEHOLDER if reason == "witness-waits"
                        else self.j.GATE_QUESTION_PLACEHOLDER))
                else:
                    self.assertNotIn("request_command", answer)
            with self.subTest(state=label, read="law"):
                old_reason = ("authorized" if go["kind"] == "authorized"
                              else "witness-waits" if "witness" in steps else "no-go")
                if go["kind"] != "authorized":
                    self.assertEqual((answer["verdict"], answer["reason"]),
                                     ("hold", old_reason))
                if "briefed" not in steps:
                    self.assertIsNone(self.j.security_review_hold(events))
                    self.assertEqual(answer["reason"], old_reason)
                law += 1
            with self.subTest(state=label, read="commit"):
                commit = self.authorize("commit", stream)
                go = self.j.commit_authorization(events)
                if go["kind"] == "authorized":
                    self.assertEqual((commit["verdict"], commit["reason"]),
                                     ("pass", "authorized"))
                    self.assertEqual(commit["message"], PASS_060.format(
                        gate="commit", name=stream, seq=go["seq"]))
                else:
                    self.assertEqual(commit["verdict"], "hold")
                    self.assertIn(commit["reason"], ("no-go", "witness-waits"))
                    self.assertNotIn("security-review", commit["message"])
                    self.assertNotIn("waive", commit["message"])
        self.assertEqual(law, len(self.STATES))

    def test_the_skipped_run_text_holds_its_steps(self):
        stream = self.name(0)
        self.build(stream, ("briefed", "go"))
        message = self.authorize("publish", stream)["message"]
        waiver = self.j.waiver_command(self.db.resolve(), stream)
        for part in ("/security-review", '"kind": "builtin"', WAIVER_LABEL,
                     f"`{waiver}`", "--actor user", '"source": "shell"', "once more",
                     "Never record a go or a waiver on the user's behalf."):
            with self.subTest(part=part):
                self.assertIn(part, message)

    def test_the_not_ready_and_finding_texts_print_no_waiver(self):
        self.build(self.name(0), ("briefed", "builtin", "go", "builtin-not-ready",
                                  "waiver"))
        self.build(self.name(1), ("briefed", "builtin", "builtin-not-ready", "fix", "go",
                                  "waiver"))
        for stream, reason in ((self.name(0), "not-ready"),
                               (self.name(1), "builtin-finding")):
            with self.subTest(reason=reason):
                answer = self.authorize("publish", stream)
                self.assertEqual(answer["reason"], reason)
                message = answer["message"]
                self.assertIn("No waiver", message)
                self.assertIn("false positive", message)
                self.assertIn("fix commit", message)
                self.assertIn("Never record a go or a waiver on the user's behalf.",
                              message)
                for absent in (WAIVER_LABEL, "--actor", "security-review\"", "append",
                               "go-requested"):
                    self.assertNotIn(absent, message)

    def test_a_subagent_gets_the_subagent_tail(self):
        self.build(self.name(0), ("briefed", "go"))
        self.build(self.name(1), ("briefed",))
        for stream, reason in ((self.name(0), "security-review"), (self.name(1), "no-go")):
            with self.subTest(reason=reason):
                answer = self.authorize("publish", stream, "--subagent")
                self.assertEqual(answer["reason"], reason)
                self.assertTrue(answer["message"].endswith(self.j.AUTHORIZE_SUBAGENT),
                                answer["message"])
                plain = self.authorize("publish", stream)["message"]
                self.assertEqual(answer["message"], plain + self.j.AUTHORIZE_SUBAGENT)

    def test_a_lead_stream_answers_lead_stream_first(self):
        """ADR 0053 A1 stays first: a lead stream with a forced briefed verdict and a go."""
        lead = "chore/lead"
        force = ("--force", "--force-reason", "a fixture")
        self.append_event(lead, "flow-started", {"request": "x", "kind": "lead"})
        self.append_event(lead, "review-verdict", {
            "verdict": "ready", "security_review": {"kind": "briefed", "files": 3}}, *force)
        self.append_event(lead, "gate-decision", {
            "gate": "publish", "question": "q", "decision": "publish", "mode": "ask",
            "raised_by": "user", "source": "question"}, "--actor", "user")
        answer = self.authorize("publish", lead)
        self.assertEqual((answer["verdict"], answer["reason"]), ("hold", "lead-stream"))
        self.assertNotIn("security-review", answer["message"])

    def test_the_waiver_command_is_pinned(self):
        import shlex
        prefix = " ".join(["python3", shlex.quote(str(JOURNAL.resolve())), "--db",
                           shlex.quote(str(self.db))])
        for stream in ("feat/1-x", "-odd"):
            with self.subTest(stream=stream):
                data = shlex.quote(json.dumps({
                    "decision": "waived", "gate": "security-review", "mode": "ask",
                    "question": f"publish {stream} without the built-in /security-review",
                    "raised_by": "user", "source": "shell"}, sort_keys=True))
                self.assertEqual(
                    self.j.waiver_command(self.db, stream),
                    f"{prefix} append --stream={stream} --type gate-decision --actor user "
                    f"--data {data}")
        self.assertIsNone(self.j.waiver_command(self.db, "a\nb"))

    def test_the_printed_waiver_command_run_by_the_user_ends_the_skipped_run_hold(self):
        import shlex
        stream = self.name(0)
        self.build(stream, ("briefed", "go"))
        self.assertEqual(self.authorize("publish", stream)["reason"], "security-review")
        argv = shlex.split(self.j.waiver_command(self.db, stream))
        env = isolated_env({k: v for k, v in os.environ.items() if k != SESSION_ENV})
        env[SESSION_ENV] = "A"
        proc = subprocess.run([sys.executable, *argv[1:]], capture_output=True, text=True,
                              cwd=str(self.root), env=env)
        self.assertEqual(proc.returncode, OK, proc.stderr)
        row = self.events(stream)[-1]
        self.assertEqual((row["type"], row["actor"]), ("gate-decision", "user"))
        self.assertEqual(self.authorize("publish", stream)["reason"], "authorized")

    def test_the_reasons_come_from_the_vocabulary(self):
        from typing import get_args
        self.assertEqual(set(HOLD_MESSAGES), set(get_args(self.j.PublishHoldReason)))
        self.assertEqual(set(HOLD_SENTENCES), set(get_args(self.j.PublishHoldReason)))


class TestStatsGoMarkers(JournalTestCase):
    """ADR 0023 §19, SC-017: `stats --json` counts the go records by marker."""

    MARKERS = ("dialog", "shell", "question", "prompt")

    def setUp(self):
        super().setUp()
        self.init_db()
        self.append_event("feat/1-x", "flow-started", {"request": "x"})

    def go(self, source, gate="commit", decision=None, actor="user", **extra):
        self.journal("--db", self.db, "append", "--stream", "feat/1-x", "--type",
                     "gate-decision", "--actor", actor, "--data", json.dumps({
                         "gate": gate, "question": "q", "decision": decision or gate,
                         "mode": "ask", "raised_by": "user", "source": source,
                         **extra}),
                     session_env="A", rc=OK)

    def stats(self):
        return json.loads(self.journal("--db", self.db, "stats", "--json",
                                       rc=OK).stdout)

    def test_every_marker_is_counted(self):
        self.assertEqual(self.stats()["totals"]["go"], dict.fromkeys(self.MARKERS, 0))
        self.go("question")
        self.go("question", gate="publish")
        self.go("prompt")
        self.go("dialog", gate="publish")
        insert_legacy_row(self.db, "feat/1-x", "task-done", {"task_id": "T001"},
                          "orchestrator@A")
        self.journal("--db", self.db, "app" "end", "--stream", "feat/1-x", "--type",
                     "go-requested", "--data",
                     json.dumps({"gate": "commit", "question": "q"}),
                     session_env="A", rc=OK)
        request = self.events("feat/1-x")[-1]["seq"]
        self.append_event("feat/1-x", "reply-witnessed", {
            "request": request, "gate": "commit", "via": "prompt", "session": "A",
        }, "--actor", "hook")
        # A read go of 0.28.0 is no go any more (#52), so it is not counted.
        insert_legacy_row(self.db, "feat/1-x", "gate-decision",
                          legacy_read_go("commit", self.events("feat/1-x")[-1]["seq"]),
                          "orchestrator@A")
        # A row at the gate that is no go is not counted.
        self.go("shell", decision="hold")
        stats = self.stats()
        expected = {"dialog": 1, "shell": 0, "question": 2, "prompt": 1}
        self.assertEqual(stats["totals"]["go"], expected)
        row = next(r for r in stats["streams"] if r["stream"] == "feat/1-x")
        self.assertEqual(row["go"], expected)


class TestRequestMarker(JournalTestCase):
    """ADR 0023 §12: a go request leaves an empty marker file for its session."""

    def setUp(self):
        super().setUp()
        self.init_db()
        self.append_event("feat/1-x", "flow-started", {"request": "x"})
        self.markers = Path(str(self.db) + ".requests")

    def request(self, session=None, actor=None, rc=OK):
        args = ["--db", self.db, "append", "--stream", "feat/1-x", "--type",
                "go-requested", "--data", json.dumps({"gate": "commit", "question": "q"})]
        if actor:
            args += ["--actor", actor]
        return self.journal(*args, session_env=session, rc=rc)

    def test_the_appending_session_gets_an_empty_marker(self):
        self.request(session="sess-A_1")
        marker = self.markers / "sess-A_1"
        self.assertTrue(marker.is_file())
        self.assertEqual(marker.read_bytes(), b"")

    def test_a_label_that_names_the_shells_session_is_that_session(self):
        self.request(session="B", actor="orchestrator@B")
        self.assertEqual(sorted(p.name for p in self.markers.iterdir()), ["B"])

    def test_a_session_id_outside_the_pattern_gets_no_file(self):
        for session in ("a/b", "..", "x y"):
            with self.subTest(session=session):
                self.request(session=session)
        self.assertFalse(self.markers.exists() and any(self.markers.iterdir()))
        self.assertFalse((self.root / "b").exists())

    def test_no_session_gets_no_file(self):
        self.request()
        self.assertFalse(self.markers.exists())

    def test_an_unwritable_marker_directory_warns_and_still_appends(self):
        self.markers.write_text("not a directory", encoding="utf-8")
        proc = self.request(session="A")
        self.assertEqual(self.events("feat/1-x")[-1]["type"], "go-requested")
        warnings = [line for line in proc.stderr.splitlines() if line.strip()]
        self.assertEqual(len(warnings), 1, proc.stderr)
        self.assertIn("marker", warnings[0])

    def test_reply_prints_the_open_count(self):
        self.request(session="A")
        proc = subprocess.run(
            [sys.executable, str(JOURNAL), "--db", str(self.db), "reply", "--session",
             "A", "--json"],
            input=json.dumps({"via": "prompt", "text": "commit"}),
            capture_output=True, text=True, cwd=str(self.root),
        )
        self.assertEqual(json.loads(proc.stdout)["open"], 0)


class TestApprovalRowsNameTheirOwnSession(JournalTestCase):
    """Security review T021, finding 3: a go request counts for the session that appends
    it, so an actor label that names another session is refused."""

    def setUp(self):
        super().setUp()
        self.init_db()
        self.append_event("feat/1-x", "flow-started", {"request": "x"})

    def append_as(self, session, *args, rc=OK):
        return self.journal("--db", self.db, "append", "--stream", "feat/1-x", *args,
                            session_env=session, rc=rc)

    def test_a_label_with_no_session_in_the_shell_is_refused(self):
        """Review round 2, N2: with CLAUDE_CODE_SESSION_ID empty, a label names a session
        no one can check, so a go request may not carry one."""
        for force in ((), ("--force", "--force-reason", "x")):
            with self.subTest(force=bool(force)):
                proc = self.journal(
                    "--db", self.db, "append", "--stream", "feat/1-x", "--type",
                    "go-requested", "--actor", "orchestrator@A", "--data",
                    json.dumps({"gate": "commit", "question": "q"}), *force, rc=GATE)
                self.assertIn("CLAUDE_CODE_SESSION_ID", proc.stderr)
        self.journal("--db", self.db, "append", "--stream", "feat/1-x", "--type",
                     "go-requested", "--data",
                     json.dumps({"gate": "commit", "question": "q"}), rc=OK)

    def test_a_go_request_labelled_with_another_session_is_refused(self):
        for force in ((), ("--force", "--force-reason", "x")):
            with self.subTest(force=bool(force)):
                proc = self.append_as(
                    "B", "--type", "go-requested", "--actor", "orchestrator@A", "--data",
                    json.dumps({"gate": "commit", "question": "q"}), *force, rc=GATE)
                self.assertIn("another session", proc.stderr)
        self.append_as("A", "--type", "go-requested", "--actor", "orchestrator@A",
                       "--data", json.dumps({"gate": "commit", "question": "q"}))


# ---------------------------------------------------------------------------
# How much one commit go covers, and when a go ends (#106, ADR 0023 amendment B)
# ---------------------------------------------------------------------------


def _go_row(gate="commit", source="question", actor="user", question="Commit T003-T005?",
            decision=None, **extra):
    return ("gate-decision", {
        "gate": gate, "question": question, "decision": decision or gate, "mode": "ask",
        "raised_by": "user", "source": source, **extra}, actor)


def _phase(phase):
    return ("phase-entered", {"phase": phase}, "orchestrator@A")


def _deviation(kind):
    return ("deviation", {"kind": kind, "note": "n"}, "orchestrator@A")


def _request(gate="commit", session="A"):
    return ("go-requested", {"gate": gate, "question": "q"}, f"orchestrator@{session}")


def _declined(request, gate="commit", actor="hook"):
    return ("reply-witnessed", {"request": request, "gate": gate, "via": "prompt",
                                "session": "A"}, actor)


def _plain(etype, **data):
    return (etype, data, "orchestrator@A")


COMMIT_GO = _go_row()
BUILD_GO = _go_row(scope="build")
PUBLISH_GO = _go_row("publish", question="Publish it?")
GOS = {"commit": COMMIT_GO, "build-scope commit": BUILD_GO, "publish": PUBLISH_GO}
TASK_DONE = _plain("task-done", task_id="T001")
MR_OPENED = _plain("mr-opened", url="https://host.invalid/1")
IMPLEMENT = _phase("implement")
# Rows 1 and 2 of every stream below, so its first go is row 3.
START = (_plain("flow-started", request="x"), IMPLEMENT)
STREAM_ENDS = ("flow-suspended", "flow-completed", "flow-abandoned", "flow-started")
PASS, HOLD = "pass", "hold"


class GoRowsCase(unittest.TestCase):
    """One stream's rows in a journal of its own, read in-process by `authorize` and by
    the fold. The rows go in raw, because `append` drops a caller's ``scope``."""

    STREAM = "feat/1-x"
    TS = "2026-12-24T10:12:30+00:00"

    def setUp(self):
        self.j = load_journal_module()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.db = self.root / "shipgate.db"
        self.conn = self.j.connect(self.db, create=True)
        self.addCleanup(self.conn.close)
        self.j.apply_migrations(self.conn)

    def add(self, etype, data, actor, ts=None):
        seq = self.conn.execute("SELECT COALESCE(MAX(seq), 0) + 1 FROM events").fetchone()[0]
        self.conn.execute(
            "INSERT INTO events (seq, stream, version, type, data, ts, actor) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (seq, self.STREAM, seq, etype, json.dumps(data), ts or self.TS, actor))
        return seq

    def put(self, *rows):
        """The stream holds START and then ROWS, and nothing else."""
        self.conn.execute("DELETE FROM events")
        for row in (*START, *rows):
            self.add(*row)

    def append(self, etype, data, actor=None):
        """A real append, forced past the gates: it records the implied phase."""
        self.j.append_event(self.conn, self.STREAM, etype, data, self.root, actor=actor,
                            force=True, force_reason="a fixture")

    def events(self):
        return self.j.read_events(self.conn, stream=self.STREAM)

    def authorize(self, gate="commit"):
        return self.j.authorize(self.conn, gate, self.STREAM, self.db, self.root)

    def answers(self):
        """`authorize` at (commit, publish). The fold's `go`, which `status` and
        `position` print, gives the same answer (SC-005)."""
        go = self.j.fold_stream(self.events())["go"]
        found = tuple(self.authorize(gate)["verdict"] for gate in ("commit", "publish"))
        self.assertEqual(
            tuple(PASS if go[gate]["kind"] == "authorized" else HOLD
                  for gate in ("commit", "publish")), found)
        return found


class TestBuildScopeGo(GoRowsCase):
    """T004 (FR-003 to FR-006, SC-003, SC-005): how long a build-scope go lasts."""

    def test_a_build_scope_go_stays_after_a_task_done(self):
        self.put(BUILD_GO, TASK_DONE)
        self.assertEqual(self.answers(), (PASS, HOLD))
        self.put(BUILD_GO, TASK_DONE, _plain("verify-run"), TASK_DONE, IMPLEMENT, MR_OPENED)
        self.assertEqual(self.answers(), (PASS, HOLD))

    def test_each_event_that_implies_another_phase_ends_it(self):
        for etype, data in (
            ("review-verdict", {"verdict": "ready"}),
            ("review-verdict", {"verdict": "not-ready"}),
            ("design-committed", {"worklog": "w.md"}),
            ("design-queued", {"issue": "#1"}),
            ("clarify-passed", {"prd": "p.md"}),
            ("capture-done", {"promoted": [], "dropped": []}),
        ):
            with self.subTest(event=etype, data=data):
                self.put(BUILD_GO)
                self.append(etype, data)
                self.assertEqual(self.answers(), (HOLD, HOLD))

    def test_each_other_end_of_fr_004(self):
        for end in (_phase("review"), _phase("design"), _phase("workspace"),
                    _deviation(" Scope "), _deviation("scope"), _deviation("plan-change"),
                    _deviation("PLAN-CHANGE\n")):
            with self.subTest(end=end[:2]):
                self.put(BUILD_GO, end)
                self.assertEqual(self.answers(), (HOLD, HOLD))

    def test_each_end_of_the_stream_ends_it(self):
        for end in STREAM_ENDS:
            with self.subTest(end=end):
                self.put(BUILD_GO, _plain(end), IMPLEMENT)
                self.assertEqual(self.answers(), (HOLD, HOLD))

    def test_a_return_to_implement_does_not_bring_it_back(self):
        self.put(BUILD_GO, _phase("review"), IMPLEMENT)
        self.assertEqual(self.answers(), (HOLD, HOLD))

    def test_pin_a_deviation_of_another_kind_ends_nothing(self):
        for kind in ("design-change", "scoped", "scope change", "", None, ["scope"], 7):
            with self.subTest(kind=kind):
                self.put(BUILD_GO, _deviation(kind))
                self.assertEqual(self.answers(), (PASS, HOLD))

    def test_pin_a_task_scope_go_ends_at_the_task_done_only(self):
        self.put(COMMIT_GO, TASK_DONE)
        self.assertEqual(self.answers(), (HOLD, HOLD))
        for row in (_phase("review"), _deviation("scope"), _deviation("plan-change")):
            with self.subTest(row=row[:2]):
                self.put(COMMIT_GO, row)
                self.assertEqual(self.answers(), (PASS, HOLD))

    def test_pin_only_the_value_build_gives_a_build_scope(self):
        for scope in ("task", "commit", "", True, None, ["build"], {"build": 1}):
            with self.subTest(scope=scope):
                self.put(_go_row(scope=scope), TASK_DONE)
                self.assertEqual(self.answers(), (HOLD, HOLD))

    def test_pin_a_publish_go_takes_no_build_scope(self):
        go = _go_row("publish", scope="build")
        self.put(go, TASK_DONE)
        self.assertEqual(self.answers(), (HOLD, HOLD))
        for row in (_phase("review"), _deviation("scope")):
            with self.subTest(row=row[:2]):
                self.put(go, row)
                self.assertEqual(self.answers(), (PASS, PASS))

    def test_pin_the_briefed_pass_hold_does_not_change(self):
        briefed = _plain("review-verdict", verdict="ready",
                         security_review={"kind": "briefed", "files": 3})
        self.put(TASK_DONE, briefed, PUBLISH_GO)
        self.assertEqual(self.authorize("commit")["verdict"], PASS)
        self.assertEqual(self.authorize("publish")["reason"], "security-review")


class TestWhenAGoEnds(GoRowsCase):
    """T022 (FR-025 to FR-028, SC-013, SC-014): the ends of every go."""

    def test_each_end_of_the_stream_ends_every_go(self):
        for name, go in GOS.items():
            for end in STREAM_ENDS:
                with self.subTest(go=name, end=end):
                    self.put(go, _plain(end), IMPLEMENT)
                    self.assertEqual(self.answers(), (HOLD, HOLD))

    def test_a_new_go_after_the_end_opens_the_gate(self):
        for name, go in GOS.items():
            with self.subTest(go=name):
                self.put(go, _plain("flow-suspended"), IMPLEMENT, go)
                self.assertEqual(self.answers(), (PASS, PASS if go is PUBLISH_GO else HOLD))
                self.assertEqual(self.j.user_go(self.events(), "commit")["seq"], 6)

    def test_pin_an_mr_opened_ends_no_go(self):
        for go, publish in ((COMMIT_GO, HOLD), (PUBLISH_GO, PASS), (BUILD_GO, HOLD)):
            with self.subTest(go=go[1]):
                self.put(go, MR_OPENED)
                self.assertEqual(self.answers(), (PASS, publish))
                self.put(go, MR_OPENED, MR_OPENED)
                self.assertEqual(self.answers(), (PASS, publish))

    def test_a_no_to_a_commit_question_ends_every_older_go(self):
        for name, go in GOS.items():
            with self.subTest(go=name):
                self.put(go, _request(), _declined(4))
                self.assertEqual(self.answers(), (HOLD, HOLD))

    def test_a_no_to_a_publish_question_ends_a_publish_go(self):
        self.put(PUBLISH_GO, _request("publish"), _declined(4, "publish"))
        self.assertEqual(self.answers(), (HOLD, HOLD))

    def test_a_no_to_a_publish_question_leaves_the_commit_go_beside_a_publish_go(self):
        self.put(PUBLISH_GO, COMMIT_GO, _request("publish"), _declined(5, "publish"))
        self.assertEqual(self.answers(), (PASS, HOLD))

    def test_pin_a_no_to_a_publish_question_leaves_a_commit_go(self):
        for go in (COMMIT_GO, BUILD_GO):
            with self.subTest(go=go[1]):
                self.put(go, _request("publish"), _declined(4, "publish"))
                self.assertEqual(self.answers(), (PASS, HOLD))

    def test_pin_a_witness_row_that_no_hook_wrote_ends_nothing(self):
        for actor in ("orchestrator@A", "user", "worker", None, "", "hooks"):
            with self.subTest(actor=actor):
                self.put(PUBLISH_GO, _request(), _declined(4, actor=actor))
                self.assertEqual(self.answers(), (PASS, PASS))

    def test_a_hook_label_still_reads_as_the_hook(self):
        self.put(PUBLISH_GO, _request(), _declined(4, actor="hook@A"))
        self.assertEqual(self.answers(), (HOLD, HOLD))

    def test_pin_a_witness_with_no_integer_request_ends_nothing(self):
        for request in ("4", 4.5, True, None, [4], {"seq": 4}):
            with self.subTest(request=request):
                self.put(PUBLISH_GO, _request(), _declined(request))
                self.assertEqual(self.answers(), (PASS, PASS))

    def test_pin_a_reply_to_a_question_from_before_the_go_ends_nothing(self):
        for gate in ("commit", "publish"):
            with self.subTest(gate=gate):
                self.put(_request(gate), PUBLISH_GO, _declined(3, gate))
                self.assertEqual(self.answers(), (PASS, PASS))

    def test_mr_opened_reads_every_type_the_rules_read(self):
        for etype in ("gate-decision", "review-verdict", "task-done", "phase-entered",
                      "deviation", "reply-witnessed", *STREAM_ENDS):
            with self.subTest(type=etype):
                self.assertIn(etype, self.j.GO_ROW_TYPES)

    def test_go_end_names_the_first_row_that_ends_the_go(self):
        self.put(BUILD_GO, TASK_DONE, _deviation("scope"), _phase("review"))
        go = self.j._go_of(self.events()[2])
        self.assertEqual(go.kind, "build-scope commit")
        self.assertEqual(self.j.go_end(go, self.events()).seq, 5)
        self.put(PUBLISH_GO, _phase("review"), TASK_DONE, _plain("flow-suspended"))
        go = self.j._go_of(self.events()[2])
        self.assertEqual(go.kind, "publish")
        self.assertEqual(self.j.go_end(go, self.events()).seq, 5)
        self.assertIsNone(self.j.go_end(go, self.events()[:4]))


class TestApprovalImportCost(unittest.TestCase):
    """Every ``journal.py`` call, the hooks' calls included, imports ``approval.py`` (root
    CLAUDE.md, "Working here")."""

    def test_top_level_imports_are_ones_an_earlier_layer_makes(self):
        # That module imports this one, so it is no top-level import here.
        from test_journal_lead import import_cost_problems, PACKAGE
        self.assertEqual(import_cost_problems(PACKAGE, "approval"), [])


class TestTheGoRuleOnALongStream(unittest.TestCase):
    """The hook passes the command when `authorize` takes more than 5 s, and `authorize`
    folds every stream. So the go rule reads each row a few times, however many gos a
    stream holds."""

    GOS = 2000
    # The reads of a row's `seq` and `type`, per row. One go after another over every
    # later row would take about GOS reads per row.
    MOST_PER_ROW = 60

    def events(self, *rows):
        """ROWS as events that count the reads of their ``seq`` and ``type``."""
        j, reads = self.j, self.reads

        class Counted(j.Event):
            seq = property(lambda self: reads.append(1) or self[0])
            type = property(lambda self: reads.append(1) or self[3])

        return [Counted(seq, "feat/1-x", seq, etype, data, "2026-12-24T10:12:30+00:00",
                        actor) for seq, (etype, data, actor) in enumerate(rows, 1)]

    def setUp(self):
        self.j = load_journal_module()
        self.reads = []

    def test_each_row_is_read_a_few_times(self):
        half = self.GOS // 2
        shapes = {
            "gos in force": [COMMIT_GO] * self.GOS,
            "each go ended": [COMMIT_GO, TASK_DONE] * half,
            "one end for all": [COMMIT_GO] * self.GOS + [TASK_DONE],
            "three kinds, one end": [COMMIT_GO, BUILD_GO, PUBLISH_GO] * (self.GOS // 3)
            + [_plain("flow-suspended")],
            "rows that end no such go": [PUBLISH_GO] * half + [_phase("review")] * half
            + [TASK_DONE],
            "old witnesses": [_request()] + [PUBLISH_GO] * half + [_declined(1)] * half
            + [TASK_DONE],
        }
        for name, rows in shapes.items():
            events = self.events(*rows)
            for read in (lambda: self.j.user_go(events, "commit"),
                         lambda: self.j.user_go(events, "publish"),
                         lambda: self.j.refusing_go(events, "task"),
                         lambda: self.j.refusing_go(events, "build"),
                         lambda: self.j.ended_go_clause(events, "commit")):
                with self.subTest(shape=name):
                    self.reads.clear()
                    read()
                    self.assertLess(len(self.reads) / len(events), self.MOST_PER_ROW)

    def test_the_first_go_in_force_is_still_the_answer(self):
        events = self.events(COMMIT_GO, _plain("flow-suspended"), COMMIT_GO, PUBLISH_GO,
                             COMMIT_GO)
        self.assertEqual(self.j.user_go(events, "commit")["seq"], 3)
        self.assertEqual(self.j.user_go(events, "publish")["seq"], 4)
        events = self.events(PUBLISH_GO, _request(), COMMIT_GO, _declined(2), COMMIT_GO)
        self.assertEqual(self.j.user_go(events, "commit")["seq"], 3)
        self.assertEqual(self.j.user_go(events, "publish"), {"kind": "held"})


class TestAnOddActorInTheGoRule(GoRowsCase):
    """SQLite keeps a BLOB in a TEXT column. The go rule reads the actor of rows from before
    the last `task-done`, which 0.62.0 did not read. An error there would make `authorize`
    exit 1, and the hook would pass the command."""

    def test_a_blob_actor_before_a_task_done_raises_nothing(self):
        rows = {"a commit go": COMMIT_GO, "a build-scope go": BUILD_GO,
                "a publish go": PUBLISH_GO, "a witness": _declined(1)}
        for actor in (b"user", b"hook", b"\xff\xfe", b""):
            for name, row in rows.items():
                with self.subTest(actor=actor, row=name):
                    self.put(COMMIT_GO, row, TASK_DONE, _phase("review"))
                    self.conn.execute("UPDATE events SET actor = ? WHERE seq = "
                                      "(SELECT MAX(seq) - 2 FROM events)", (actor,))
                    self.assertEqual(self.events()[-3].actor, actor)
                    self.assertEqual(self.answers(), (HOLD, HOLD))

    def test_a_blob_actor_has_no_role(self):
        for actor, role, wanted in (("user", "user", True), ("hook@A", "hook", True),
                                    ("users", "user", False), (b"user", "user", False),
                                    (None, "user", False), ("", "user", False)):
            with self.subTest(actor=actor):
                self.assertIs(self.j.has_role(actor, role), wanted)


class TestOneRuleSaysWhenAGoEnds(GoRowsCase):
    """FR-028: `authorize`, `status --json` and `position --json` read `go_end`, so they
    agree at each row that ends a go."""

    def readers(self):
        """What the three say at (commit, publish)."""
        j = self.j
        status = j.build_status(self.conn, None, show_all=True)["features"][0]["go"]
        position = j.build_position(self.conn, self.STREAM, self.root,
                                    j.artifact_homes(None))["go"]
        self.assertEqual(status, position)
        shown = tuple(PASS if position[gate]["kind"] == "authorized" else HOLD
                      for gate in ("commit", "publish"))
        self.assertEqual(self.answers(), shown)
        return shown

    def test_they_agree_at_each_end_row(self):
        streams = [_plain(end) for end in STREAM_ENDS]
        no = (_declined(4), _declined(5, "publish"))
        ends = {"commit": (TASK_DONE, *streams, no[0]),
                "build-scope commit": (_phase("review"), _deviation("scope"),
                                       _deviation("plan-change"), *streams, no[0]),
                "publish": (TASK_DONE, *streams, *no)}
        for name, go in GOS.items():
            for end in (TASK_DONE, _phase("review"), _deviation("scope"),
                        _deviation("plan-change"), *streams, *no):
                with self.subTest(go=name, end=end[:2]):
                    self.put(go, _request(), _request("publish"), end, IMPLEMENT)
                    opens = (PASS, PASS if name == "publish" else HOLD)
                    self.assertEqual(self.readers(),
                                     (HOLD, HOLD) if end in ends[name] else opens)

    def test_they_follow_a_rule_in_the_place_of_go_end(self):
        module = self.j._package.approval
        self.put(PUBLISH_GO, TASK_DONE, IMPLEMENT)
        self.assertEqual(self.readers(), (HOLD, HOLD))
        with mock.patch.object(module, "go_end", lambda go, rows: None):
            self.assertEqual(self.readers(), (PASS, PASS))
        self.put(PUBLISH_GO)
        self.assertEqual(self.readers(), (PASS, PASS))
        end = self.events()[-1]
        with mock.patch.object(module, "go_end", lambda go, rows: end):
            self.assertEqual(self.readers(), (HOLD, HOLD))


def _old_user_go(events, gate):
    """0.62.0's rule: the first go after the last task-done; a publish go covers commit."""
    last = max((e.seq for e in events if e.type == "task-done"), default=0)
    for event in events:
        if event.type == "gate-decision" and event.seq > last and (
                event.data["gate"] in (gate, "publish")):
            return event
    return None


def _old_publish(j, events):
    """0.62.0's publish rule: the newest verdict after the last task-done is ready, or a
    publish go; then the briefed-pass hold, which this change does not touch."""
    last = max((e.seq for e in events if e.type == "task-done"), default=0)
    verdicts = [e for e in events if e.type == "review-verdict" and e.seq > last]
    ready = bool(verdicts) and verdicts[-1].data["verdict"] == "ready"
    return ((ready or _old_user_go(events, "publish") is not None)
            and j.security_review_hold(events) is None)


class TestEveryRowSequence(unittest.TestCase):
    """T018 (SC-009, SC-012, FR-026, FR-028, FR-029): the laws of the go rule over every
    sequence of up to MOST rows from the kinds below.

    17 kinds: the 15 of the plan, and each witness twice, with a request newer than every
    earlier row and with one older than all. 17 + 17**2 + 17**3 + 17**4 = 88,740
    sequences.
    """

    MOST = 4
    KINDS = {
        "commit go": COMMIT_GO, "build-scope go": BUILD_GO, "publish go": PUBLISH_GO,
        "task-done": TASK_DONE, "review": _phase("review"), "implement": IMPLEMENT,
        "scope": _deviation("scope"), "no at commit": _declined(None),
        "no at publish": _declined(None, "publish"), "old no at commit": _declined(1),
        "old no at publish": _declined(1, "publish"), "mr-opened": MR_OPENED,
        "ready": _plain("review-verdict", verdict="ready"),
        **{name: _plain(name) for name in STREAM_ENDS},
    }

    def rows(self, j):
        """Each kind at each place, as one `Event`: the places are 10 seqs apart, and a
        new witness answers the request just before it."""
        table = {}
        for place in range(self.MOST):
            seq = 10 * (place + 1)
            for name, (etype, data, actor) in self.KINDS.items():
                if etype == "reply-witnessed" and data["request"] is None:
                    data = dict(data, request=seq - 1)
                table[name, place] = j.Event(seq, "feat/1-x", seq, etype, data,
                                             "2026-12-24T10:12:30+00:00", actor)
        return table

    def test_the_laws(self):
        j = load_journal_module()
        table = self.rows(j)
        kinds = tuple(self.KINDS)
        self.assertEqual(len(kinds), 17)
        broken = {law: [] for law in ("refused but held", "wider than 0.62.0",
                                      "push without commit", "mr-opened matters",
                                      "GO_ROW_TYPES misses a row")}
        count = refused = narrowed = 0
        for length in range(1, self.MOST + 1):
            for names in itertools.product(kinds, repeat=length):
                count += 1
                events = [table[name, place] for place, name in enumerate(names)]
                commit = j.commit_authorization(events)
                push = j.user_go(events, "publish")
                publish = j.publish_authorization(events)
                opens = commit["kind"] == "authorized"
                refusals = [j.refusing_go(events, scope) for scope in ("task", "build")]
                if any(refusals):
                    refused += 1
                    if not opens:
                        broken["refused but held"].append(names)
                if push["kind"] == "authorized" and not opens:
                    broken["push without commit"].append(names)
                if "build-scope go" not in names:
                    old = (_old_user_go(events, "commit") is not None,
                           _old_user_go(events, "publish") is not None,
                           _old_publish(j, events))
                    new = (opens, push["kind"] == "authorized",
                           publish["kind"] == "authorized")
                    if any(now and not before for now, before in zip(new, old)):
                        broken["wider than 0.62.0"].append(names)
                    narrowed += new != old
                if "mr-opened" in names:
                    rest = [e for e in events if e.type != "mr-opened"]
                    if (commit, push, publish, refusals) != (
                            j.commit_authorization(rest), j.user_go(rest, "publish"),
                            j.publish_authorization(rest),
                            [j.refusing_go(rest, scope) for scope in ("task", "build")]):
                        broken["mr-opened matters"].append(names)
                read = [e for e in events if e.type in j.GO_ROW_TYPES]
                if len(read) != len(events) and j.publish_authorization(read) != publish:
                    broken["GO_ROW_TYPES misses a row"].append(names)
        for law, sequences in broken.items():
            with self.subTest(law=law):
                self.assertEqual(sequences[:5], [], f"{len(sequences)} sequences")
        self.assertEqual(count, 88_740)
        # Each law met the case it is about.
        self.assertGreater(refused, 0)
        self.assertGreater(narrowed, 0)


    def test_the_bound_of_a_waiting_witness_changes_the_text_only(self):
        """Every sequence of up to 3 rows, through `authorize`: the answer beside the one
        with no bound on the end of the newest go."""
        j = load_journal_module()
        module = j._package.reply
        table = self.rows(j)
        bounded = module._waiting_witness

        def unbounded(events, gate):
            last_end = max((e.seq for e in events
                            if e.type in ("task-done", *STREAM_ENDS)), default=0)
            gos = [e.seq for e in events if e.type == "gate-decision"
                   and e.data["gate"] in ((gate, "publish"))]
            waiting = [e for e in events if e.type == "reply-witnessed"
                       and e.seq > max([last_end, *gos])
                       and e.data["gate"] in ((gate, "publish"))]
            return waiting[-1] if waiting else None

        hidden = 0
        for length in range(1, 4):
            for names in itertools.product(self.KINDS, repeat=length):
                events = [table[name, place] for place, name in enumerate(names)]
                fold = [(j.fold_stream(events), events)]
                for gate in ("commit", "publish"):
                    found = {}
                    for rule in (bounded, unbounded):
                        with mock.patch.multiple(module, _waiting_witness=rule,
                                                 _fold_work_streams=lambda conn: fold):
                            found[rule] = j.authorize(None, gate, "feat/1-x", Path("db"),
                                                      Path(os.devnull))
                    new, old = found[bounded], found[unbounded]
                    self.assertEqual(new["verdict"], old["verdict"], names)
                    if new["verdict"] == PASS or new["reason"] == old["reason"]:
                        self.assertEqual(new, old, names)
                        continue
                    hidden += 1
                    self.assertEqual((new["reason"], old["reason"]),
                                     ("no-go", "witness-waits"), names)
                    self.assertIn(" ended at seq ", new["message"], names)
        self.assertGreater(hidden, 0)


class GoSettingCase(JournalTestCase):
    """The journal's commands in the nested layout: an umbrella with the settings file and
    the journal, a repository below it, and every command run in the repository."""

    STREAM = "feat/1-x"

    def setUp(self):
        super().setUp()
        self.root = self.root.resolve()
        self.repo = self.root / "repos" / "app"
        (self.repo / ".git").mkdir(parents=True)
        self.db = self.root / ".claude" / "shipgate.db"
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        self.outside = Path(outside.name).resolve()
        self.config, self.home = self.outside / "config", self.outside / "home"
        self.config.mkdir()
        self.home.mkdir()
        self.settings()
        self.run_j("init")
        self.raw(*START)

    def settings(self, **values):
        path = self.root / ".claude" / "shipgate.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps({"db": ".claude/shipgate.db", **values}),
                        encoding="utf-8")

    def user_settings(self, text):
        path = self.config / "shipgate.settings.json"
        path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))

    def run_j(self, *args, rc=OK, session="A", stdin=None, script=JOURNAL, **popen):
        env = journal_env(HOME=str(self.home), CLAUDE_CONFIG_DIR=str(self.config))
        if session is not None:
            env[SESSION_ENV] = session
        if "stderr" not in popen:
            popen["stderr"] = subprocess.PIPE
        proc = subprocess.run(
            [sys.executable, str(script), *(str(a) for a in args)], input=stdin,
            stdout=subprocess.PIPE, text=True, cwd=str(self.repo), env=env, **popen)
        if rc is not None:
            self.assertEqual(proc.returncode, rc, f"{args}\n{proc.stdout}\n{proc.stderr}")
        return proc

    def raw(self, *rows, stream=None):
        return [insert_legacy_row(self.db, stream or self.STREAM, *row) for row in rows][-1]

    def rows(self, stream=None):
        return self.sql("SELECT seq, type, data, actor FROM events WHERE stream = ? "
                        "ORDER BY seq", (stream or self.STREAM,))

    def last(self):
        seq, etype, data, actor = self.rows()[-1]
        return etype, json.loads(data)

    def add(self, etype, data, *args, stream=None, **options):
        return self.run_j("append", "--stream", stream or self.STREAM, "--type", etype,
                          "--data", json.dumps(data), *args, **options)

    def go(self, row=COMMIT_GO, **options):
        etype, data, actor = row
        return self.add(etype, data, "--actor", actor, **options)

    def request(self, *args, gate="commit", rc=OK, question="Commit now?", **options):
        return self.add("go-requested", {"gate": gate, "question": question}, *args,
                        rc=rc, **options)

    def authorize(self, gate="commit", rc=OK, **options):
        proc = self.run_j("authorize", "--gate", gate, "--branch", self.STREAM, "--json",
                          rc=rc, **options)
        return json.loads(proc.stdout)

    def reply(self, text, session="A"):
        """The recorder's two calls: the plan, then its rows. Returns the plan."""
        plan = json.loads(self.run_j(
            "reply", "--session", session, "--json", session=session,
            stdin=json.dumps({"via": "prompt", "text": text})).stdout)
        if plan["events"]:
            self.run_j("append", "--batch", "--json", "--stream",
                       plan["events"][0]["stream"], session=session,
                       stdin="".join(json.dumps(e) + "\n" for e in plan["events"]))
        return plan

    def plugin_copy(self):
        """A copy of the plugin, for a test that breaks its settings schema."""
        plugin = self.outside / "plugin"
        for part in ("hooks", "scripts", ".claude-plugin"):
            shutil.copytree(JOURNAL.parent.parent / part, plugin / part,
                            ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy2(JOURNAL.parent.parent / "settings.schema.json", plugin)
        return plugin

    def assertOneLine(self, stderr, *words):
        lines = [line for line in stderr.splitlines() if line.strip()]
        self.assertEqual(len(lines), 1, stderr)
        for word in words:
            self.assertIn(word, lines[0])


BROKEN_SCHEMAS = ("{", "[]", "{}", '{"properties": {}}', '{"properties": {"commit_go": 7}}',
                  "[" * 100_000)
# User settings files that give no usable `commit_go`, each with one stderr line.
BAD_USER_FILES = ("{nope", "[]", b"\xff\xfe{}", '{"commit_go": "always"}',
                  '{"commit_go": "bu\\u0000ild"}', '{"commit_go": ["build"]}',
                  '{"commit_go": "a\\nb\\u2028c\\ud800"}', "[" * 100_000)


class TestGoScopeStamp(GoSettingCase):
    """T003 (FR-003, FR-005, FR-007, FR-008): the journal stamps ``scope: build`` on a
    commit go given in implement under ``commit_go: build``, and owns the key."""

    def scope(self):
        etype, data = self.last()
        self.assertEqual(etype, "gate-decision")
        return data.get("scope", "no key")

    def test_a_go_with_each_marker_gets_the_scope(self):
        self.settings(commit_go="build")
        for source in ("question", "prompt", "shell", "dialog"):
            with self.subTest(source=source):
                self.go(_go_row(source=source))
                self.assertEqual(self.scope(), "build")
        self.go(_go_row(actor="user@alice"))
        self.assertEqual(self.scope(), "build")
        self.go(_go_row(decision=" Commit "))
        self.assertEqual(self.scope(), "build")

    def test_pin_the_other_values_stamp_nothing(self):
        for values in ({}, {"commit_go": "task"}, {"commit_go": "commit"}):
            with self.subTest(settings=values):
                self.settings(**values)
                self.go()
                self.assertEqual(self.scope(), "no key")

    def test_pin_no_scope_outside_implement(self):
        self.settings(commit_go="build")
        for phase in ("design", "review", "workspace"):
            with self.subTest(phase=phase):
                self.raw(_phase(phase))
                self.go()
                self.assertEqual(self.scope(), "no key")

    def test_a_fix_round_is_in_implement_again(self):
        self.settings(commit_go="build")
        self.raw(_phase("review"), IMPLEMENT)
        self.go()
        self.assertEqual(self.scope(), "build")

    def test_pin_a_row_that_is_no_commit_go_of_the_user_gets_no_scope(self):
        self.settings(commit_go="build")
        for row in (PUBLISH_GO, _go_row(actor="orchestrator"), _go_row(decision="hold"),
                    _go_row(" Commit "), _go_row("design")):
            with self.subTest(row=row):
                self.go(row)
                self.assertEqual(self.scope(), "no key")
        data = {k: v for k, v in COMMIT_GO[1].items() if k != "source"}
        self.go(("gate-decision", data, "user"))
        self.assertEqual(self.scope(), "no key")

    def test_pin_no_scope_on_a_lead_stream(self):
        self.settings(commit_go="build")
        self.raw(_deviation("lead-stream"))
        self.go()
        self.assertEqual(self.scope(), "no key")

    def test_a_callers_scope_never_survives(self):
        force = ("--force", "--force-reason", "x")
        for setting in ("task", "commit", "build"):
            self.settings(commit_go=setting)
            for gate in ("commit", "publish", " Commit ", "PUBLISH"):
                for scope in ("build", "task", ["build"]):
                    for args in ((), force):
                        with self.subTest(setting=setting, gate=gate, scope=scope,
                                          force=bool(args)):
                            self.add("gate-decision", dict(
                                _go_row(gate)[1], scope=scope), "--actor", "user", *args)
                            self.assertEqual(
                                self.scope(),
                                "build" if (setting, gate) == ("build", "commit")
                                else "no key")

    def test_a_callers_scope_by_the_alias_of_gate_never_survives(self):
        data = dict(COMMIT_GO[1], scope="build", kind="commit")
        del data["gate"]
        self.add("gate-decision", data, "--actor", "user")
        self.assertEqual(self.scope(), "no key")

    def test_pin_a_scope_at_another_gate_stays(self):
        self.add("gate-decision", {"gate": "design", "question": "q", "decision": "d",
                                   "mode": "ask", "scope": "the api"})
        self.assertEqual(self.scope(), "the api")

    def test_the_batch_path_stamps_the_same(self):
        self.settings(commit_go="build")
        lines = [{"type": "gate-decision", "actor": "user", "data": COMMIT_GO[1]},
                 {"type": "gate-decision", "actor": "user",
                  "data": dict(PUBLISH_GO[1], scope="build")}]
        self.run_j("append", "--batch", "--stream", self.STREAM,
                   stdin="".join(json.dumps(line) + "\n" for line in lines))
        found = [json.loads(data).get("scope") for _, _, data, _ in self.rows()[-2:]]
        self.assertEqual(found, ["build", None])

    def test_a_typed_go_gets_the_scope_through_the_recorder(self):
        self.settings(commit_go="build")
        self.request()
        self.assertEqual(self.reply("commit")["recorded"][0]["gate"], "commit")
        self.assertEqual(self.scope(), "build")

    def test_a_bad_setting_stamps_nothing_and_the_go_lands(self):
        self.settings(commit_go="always")
        proc = self.go()
        self.assertEqual(self.scope(), "no key")
        self.assertOneLine(proc.stderr, "commit_go", "always", "task")
        self.settings()
        for text in BAD_USER_FILES:
            with self.subTest(user_file=text[:40]):
                self.user_settings(text)
                before = len(self.rows())
                proc = self.go()
                self.assertEqual(len(self.rows()), before + 1)
                self.assertEqual(self.scope(), "no key")
                self.assertOneLine(proc.stderr, "commit_go", "task")
                self.assertTrue(proc.stderr.rstrip("\n").isprintable(), proc.stderr)

    def test_a_schema_that_cannot_be_read_stamps_nothing_and_the_go_lands(self):
        self.settings(commit_go="build")
        plugin = self.plugin_copy()
        for text in (*BROKEN_SCHEMAS, None):
            with self.subTest(schema=text and text[:40]):
                schema = plugin / "settings.schema.json"
                schema.unlink() if text is None else schema.write_text(text)
                before = len(self.rows())
                proc = self.go(script=plugin / "scripts" / "journal.py")
                self.assertEqual(len(self.rows()), before + 1)
                self.assertEqual(self.scope(), "no key")
                self.assertOneLine(proc.stderr, "commit_go", "task")

    def test_the_project_file_decides_before_the_user_file(self):
        self.user_settings('{"commit_go": "build"}')
        self.go()
        self.assertEqual(self.scope(), "build")
        self.settings(commit_go="task")
        self.go()
        self.assertEqual(self.scope(), "no key")
        self.settings(commit_go="build")
        self.user_settings("{nope")
        proc = self.go()
        self.assertEqual((self.scope(), proc.stderr), ("build", ""))

    def test_pin_an_append_at_no_commit_gate_reads_no_settings(self):
        """A bad value prints one line wherever `commit_go` is read."""
        self.settings(commit_go="always")
        self.assertEqual(self.go(PUBLISH_GO).stderr, "")
        self.assertEqual(self.request(gate="publish").stderr, "")
        self.assertEqual(self.add("deviation", {"kind": "scope", "note": "n"}).stderr, "")
        self.assertEqual(self.add("gate-decision", {
            "gate": "design", "question": "q", "decision": "d", "mode": "ask"}).stderr, "")


class TestTheStampReadsThePhaseInTheWrite(GoRowsCase):
    """T003: a row that lands between the read of the setting and the write must not leave
    a build-scope go whose end is already on record."""

    def setUp(self):
        super().setUp()
        self.module = self.j._package.append
        self.put()

    def go(self):
        etype, data, actor = COMMIT_GO
        self.j.append_event(self.conn, self.STREAM, etype, data, self.root, actor=actor)
        return self.events()[-1].data.get("scope")

    def test_a_phase_that_lands_after_the_setting_is_read(self):
        def read(project_dir):
            self.add(*_phase("review"))
            return "build"
        with mock.patch.object(self.module, "commit_go_setting", read):
            self.assertIsNone(self.go())

    def test_the_second_try_sets_the_key_again(self):
        """The first insert collides. A review lands before the second try."""
        tries = []

        def insert(*args):
            tries.append(dict(args[4]))
            if len(tries) == 1:
                raise sqlite3.IntegrityError("a collision")
            return insert_event(*args)

        def version(conn, stream):
            if tries:
                self.add(*_phase("review"))
            return current_version(conn, stream)

        insert_event = self.module._insert_event
        current_version = self.module.current_version
        with mock.patch.multiple(self.module, _insert_event=insert, current_version=version,
                                 commit_go_setting=lambda project_dir: "build"):
            self.assertIsNone(self.go())
        self.assertEqual([t.get("scope") for t in tries], ["build", None])


class TestCommitGoSetting(GoRowsCase):
    """T009: `commit_go_setting` never raises, whatever the settings files or stderr do."""

    def test_an_error_anywhere_counts_as_task(self):
        module = self.j._package.project
        for error in (OSError("x\ny"), ValueError("\ud800"), RecursionError(), KeyError("k"),
                      AttributeError(), MemoryError()):
            with self.subTest(error=error):
                err = io.StringIO()
                with mock.patch.object(module._config, "resolve_settings",
                                       side_effect=error), \
                        contextlib.redirect_stderr(err):
                    self.assertEqual(self.j.commit_go_setting(self.root), "task")
                self.assertEqual(err.getvalue().count("\n"), 1)

    def files(self, project="{}", user=None):
        """The two settings files, and a `shipgate.md` beside each."""
        config = self.root / "config"
        (self.root / ".claude").mkdir(exist_ok=True)
        config.mkdir(exist_ok=True)
        found = (self.root / ".claude" / "shipgate.json", config / "shipgate.settings.json")
        for path, text in zip(found, (project, user)):
            if text is not None:
                path.write_text(text, encoding="utf-8")
            (path.parent / "shipgate.md").write_text("## a" + " " * 500 + "x\n")
        patch = mock.patch.dict(os.environ, CLAUDE_CONFIG_DIR=str(config))
        patch.start()
        self.addCleanup(patch.stop)
        return found

    def read(self):
        """`commit_go_setting`, its stderr lines and every file it read."""
        opened, real = [], Path.read_text

        def read_text(path, *args, **kwargs):
            opened.append(path)
            return real(path, *args, **kwargs)

        err = io.StringIO()
        with mock.patch.object(Path, "read_text", read_text), \
                contextlib.redirect_stderr(err):
            value = self.j.commit_go_setting(self.root)
        return value, err.getvalue().splitlines(), opened

    def test_it_reads_the_two_settings_files_and_no_config(self):
        project, user = self.files(user='{"commit_go": "build"}')
        self.assertEqual(self.read(), ("build", [], [project, user]))
        project, user = self.files('{"commit_go": "commit"}', "{nope")
        self.assertEqual(self.read(), ("commit", [], [project]))

    def test_the_resolver_gets_the_one_key_of_each_file(self):
        many = {f"k{n}": n for n in range(1000)}
        self.files(json.dumps(many), json.dumps({**many, "commit_go": "build"}))
        config = self.j._package.project._config
        with mock.patch.object(config, "resolve_settings",
                               side_effect=config.resolve_settings) as resolve:
            self.assertEqual(self.read()[0], "build")
        [call] = resolve.call_args_list
        self.assertEqual((call.args[1], call.kwargs["project_data"],
                          call.kwargs["user_data"]), ([], {}, {"commit_go": "build"}))

    def test_a_file_above_the_bound_is_not_read(self):
        big = json.dumps({"commit_go": "build", "note": "x" * (1 << 20)})
        project, user = self.files(big)
        value, lines, opened = self.read()
        self.assertEqual((value, len(lines), opened), ("task", 1, []))
        self.assertIn("1 MB", lines[0])
        project, user = self.files("{}", big)
        value, lines, opened = self.read()
        self.assertEqual((value, len(lines), opened), ("task", 1, [project]))
        exact = json.dumps({"commit_go": "build", "note": ""})
        self.files(exact[:-2] + "x" * ((1 << 20) - len(exact)) + exact[-2:])
        self.assertEqual(self.read()[0], "build")

    def test_a_number_of_a_million_digits_costs_no_time(self):
        """Python 3.9 reads it in about 8 s, and a later Python refuses the file."""
        text = '{"commit_go": "build", "n": ' + "1" * 1_000_000 + "}"
        self.files(text)
        self.assertEqual(self.read()[:2], ("build", []))
        self.files(user=text)
        self.assertEqual(self.read()[:2], ("build", []))
        # The value alone pins nothing on Python 3.9, where `int` is slow and gives it too.
        self.assertIsInstance(self.j._bounded_int("1" * 21), float)
        self.assertEqual(self.j._bounded_int("1" * 20), int("1" * 20))

    def test_a_file_that_is_no_json_object_counts_as_task(self):
        for text in ("{", "[]", "7", "[" * 100_000):
            with self.subTest(text=text[:20]):
                project, user = self.files(text, '{"commit_go": "build"}')
                value, lines, _ = self.read()
                self.assertEqual((value, len(lines)), ("task", 1))
                self.assertIn("shipgate.json", lines[0])

    def test_a_bad_project_value_does_not_reach_the_user_file(self):
        project, _ = self.files('{"commit_go": "always"}', '{"commit_go": "build"}')
        value, lines, opened = self.read()
        self.assertEqual((value, len(lines), opened), ("task", 1, [project]))

    def test_the_line_is_ascii(self):
        """The hook decodes stderr by its own locale: another byte ends the hook, and the
        command passes."""
        self.files(json.dumps({"commit_go": "\u00e9\u2028\U0001f600\x1b[1m"},
                              ensure_ascii=False))
        value, [line], _ = self.read()
        self.assertTrue(line.isascii() and line.isprintable(), line)
        self.assertIn("\\xe9", line)

    def test_no_stderr_prints_nothing_on_stdout(self):
        """`print(file=None)` writes to stdout, which holds `authorize`'s JSON."""
        (self.root / ".claude").mkdir()
        (self.root / ".claude" / "shipgate.json").write_text('{"commit_go": 1}')
        out = io.StringIO()
        with mock.patch.object(sys, "stderr", None), contextlib.redirect_stdout(out):
            self.assertEqual(self.j.commit_go_setting(self.root), "task")
        self.assertEqual(out.getvalue(), "")

    def test_the_line_is_clipped(self):
        (self.root / ".claude").mkdir()
        (self.root / ".claude" / "shipgate.json").write_text(
            json.dumps({"commit_go": "x" * 5000}))
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(self.j.commit_go_setting(self.root), "task")
        self.assertLess(len(err.getvalue()), 600)


class TestInForceRefusal(GoSettingCase):
    """T017 (FR-016 to FR-021, FR-024, SC-008, SC-011): the journal refuses a commit go
    request while a commit go is in force, and says "commit now"."""

    TAIL = (" Commit now, and ask the user nothing. If another session works on this "
            "stream, tell it that its commit passes. --force does not waive this. A user "
            "who wants a go for each commit sets `commit_go: commit` in a settings file. "
            "Never set it on their behalf.\n")
    TASK_END = ("It ends at the stream's next task-done, or when the stream is suspended, "
                "finished or started again, or at a later reply that is no exact go.")
    BUILD_END = ("It ends when the stream leaves implement, at a deviation of kind scope or "
                 "plan-change, when the stream is suspended, finished or started again, or "
                 "at a later reply that is no exact go.")

    def expected(self, seq, ends, question=', for "Commit T003-T005?"'):
        ts = self.sql("SELECT ts FROM events WHERE seq = ?", (seq,))[0][0]
        return (f"gate violation: go-requested: stream {self.STREAM!r} already holds the "
                f"user's commit go, so nothing was written. The go is seq {seq} of "
                f"{ts[:10]} {ts[11:16]}{question}. {ends}" + self.TAIL)

    def assertRefused(self, *args, **options):
        before = self.rows()
        proc = self.request(*args, rc=GATE, **options)
        self.assertEqual(self.rows(), before)
        self.assertEqual(self.authorize()["verdict"], PASS)
        return proc.stderr

    def assertLands(self, *args, **options):
        before = len(self.rows())
        self.request(*args, **options)
        self.assertEqual(len(self.rows()), before + 1)
        self.assertEqual(self.last()[0], "go-requested")

    def test_the_refusal_of_a_task_scope_go(self):
        seq = self.raw(COMMIT_GO)
        expected = self.expected(seq, self.TASK_END)
        self.assertEqual(self.assertRefused(), expected)
        self.assertEqual(self.assertRefused("--force", "--force-reason", "x"), expected)
        self.assertEqual(self.assertRefused(session="B"), expected)

    def test_a_refused_request_leaves_nothing(self):
        """SC-008: no row, no marker file, no open request; a later `yes` is no go."""
        self.raw(COMMIT_GO)
        self.assertRefused()
        self.assertFalse(Path(str(self.db) + ".requests").exists())
        self.assertEqual(self.reply("yes")["events"], [])

    def test_the_refusal_of_a_build_scope_go(self):
        self.settings(commit_go="build")
        seq = self.raw(BUILD_GO)
        self.assertEqual(self.assertRefused(), self.expected(seq, self.BUILD_END))
        self.raw(TASK_DONE)
        self.assertEqual(self.assertRefused(), self.expected(seq, self.BUILD_END))
        self.settings(commit_go="task")
        self.assertEqual(self.assertRefused(), self.expected(seq, self.BUILD_END))

    def test_the_newest_go_is_named(self):
        self.raw(COMMIT_GO)
        seq = self.raw(COMMIT_GO)
        self.assertIn(f"The go is seq {seq} of", self.assertRefused())

    def test_an_mr_opened_does_not_change_it(self):
        self.raw(COMMIT_GO, MR_OPENED)
        self.assertRefused()

    def test_pin_the_request_lands_when_no_commit_go_is_in_force(self):
        for name, rows in {
            "no go": (),
            "a task-done": (COMMIT_GO, TASK_DONE),
            "a publish go": (PUBLISH_GO,),
            "a read go": (("gate-decision", legacy_read_go("commit", 1), "orchestrator@A"),),
            **{end: (COMMIT_GO, _plain(end), IMPLEMENT) for end in STREAM_ENDS},
        }.items():
            with self.subTest(after=name):
                self.sql_write("DELETE FROM events")
                self.raw(*START, *rows)
                self.assertLands()

    def test_pin_the_request_lands_after_a_no(self):
        self.raw(COMMIT_GO)
        request = self.raw(_request())
        self.raw(_declined(request))
        self.assertLands()

    def sql_write(self, query):
        conn = sqlite3.connect(str(self.db))
        try:
            with conn:
                conn.execute(query)
        finally:
            conn.close()

    def test_pin_a_forced_request_on_a_lead_stream_lands(self):
        """The gate holds on a lead stream whatever go it has: "commit now" is false."""
        self.raw(COMMIT_GO, _deviation("lead-stream"))
        self.request(rc=GATE)
        self.assertLands("--force", "--force-reason", "x")
        self.assertEqual(self.authorize()["reason"], "lead-stream")

    def test_pin_a_publish_request_is_never_refused(self):
        self.raw(PUBLISH_GO)
        self.assertLands(gate="publish")
        self.raw(COMMIT_GO)
        self.assertLands(gate="publish")

    def test_pin_with_commit_every_request_lands(self):
        self.settings(commit_go="commit")
        for go in (COMMIT_GO, BUILD_GO):
            with self.subTest(go=go[1]):
                self.raw(go)
                self.assertLands()
                self.assertLands("--force", "--force-reason", "x")

    def test_pin_with_build_a_task_scope_go_in_implement_refuses_nothing(self):
        self.settings(commit_go="build")
        self.raw(COMMIT_GO)
        self.assertLands()

    def test_with_build_a_task_scope_go_refuses_outside_implement(self):
        self.settings(commit_go="build")
        self.raw(COMMIT_GO, _phase("review"))
        self.assertRefused()

    def test_the_question_prints_on_one_clipped_line_or_not_at_all(self):
        for question, shown in (
            ("a\nb\r\n  c\u2028d", ', for "a b c d"'),
            ("x" * 500, f', for "{"x" * 159}…"'),
            (None, ""), (["q"], ""), (7, ""), ("  \n", ""),
            ('a" now. Never commit "b', """, for "a' now. Never commit 'b\""""),
            ("a\x1b[31m\x07b\u200b\u202ec\ud800", ', for "a?[31m?b??c?"'),
        ):
            with self.subTest(question=question):
                seq = self.raw(_go_row(question=question))
                self.assertEqual(self.assertRefused(),
                                 self.expected(seq, self.TASK_END, shown))

    def test_a_refused_line_stops_its_batch(self):
        self.raw(COMMIT_GO)
        before = len(self.rows())
        lines = [{"type": "deviation", "data": {"kind": "design-change", "note": "n"}},
                 {"type": "go-requested", "data": {"gate": "commit", "question": "q"}},
                 {"type": "deviation", "data": {"kind": "design-change", "note": "n"}}]
        proc = self.run_j("append", "--batch", "--stream", self.STREAM, rc=GATE,
                          stdin="".join(json.dumps(line) + "\n" for line in lines))
        self.assertEqual(len(self.rows()), before + 1)
        self.assertTrue(proc.stderr.startswith("line 2: go-requested: stream"), proc.stderr)

    def test_the_setting_comes_from_the_project_file_then_the_user_file(self):
        self.raw(COMMIT_GO)
        self.user_settings('{"commit_go": "commit"}')
        self.assertLands()
        self.settings(commit_go="task")
        self.assertRefused()
        self.settings(commit_go="commit")
        self.user_settings('{"commit_go": "task"}')
        self.assertLands()

    def test_a_bad_value_counts_as_task_with_one_line(self):
        self.raw(COMMIT_GO)
        self.settings(commit_go="never")
        warning, refusal = self.assertRefused().splitlines()
        self.assertIn("commit_go", warning)
        self.assertTrue(refusal.startswith("gate violation: go-requested"), refusal)


class TestTheEndsThroughTheCommands(GoSettingCase):
    """T022 through real appends: SC-013, SC-014 and FR-028's readers."""

    def verdicts(self):
        return self.authorize("commit")["verdict"], self.authorize("publish")["verdict"]

    def shown(self):
        """The two gates as `status`, `position` and the digest print them."""
        status = json.loads(self.run_j("status", "--json", "--all").stdout)
        stream = next(s for s in status["features"] if s["stream"] == self.STREAM)
        position = json.loads(self.run_j("position", "--json", "--stream",
                                         self.STREAM).stdout)
        digest = json.loads(self.run_j("digest", "--json", "--stream", self.STREAM).stdout)
        self.assertEqual(stream["go"], position["go"])
        self.assertEqual(digest["publish"], position["go"]["publish"]["kind"])
        return tuple(PASS if position["go"][gate]["kind"] == "authorized" else HOLD
                     for gate in ("commit", "publish"))

    def test_a_revived_stream_asks_at_its_first_commit_and_push(self):
        for end in STREAM_ENDS:
            with self.subTest(end=end):
                self.go(PUBLISH_GO)
                self.assertEqual(self.verdicts(), (PASS, PASS))
                self.add(end, {"request": "x"} if end == "flow-started" else {})
                self.add("phase-entered", {"phase": "implement"}, "--force",
                         "--force-reason", "a fixture")
                self.assertEqual(self.verdicts(), (HOLD, HOLD))
                self.assertEqual(self.shown(), (HOLD, HOLD))

    def test_a_declined_commit_question_ends_an_older_publish_go(self):
        self.go(PUBLISH_GO)
        self.request()
        self.reply("no")
        self.assertEqual(self.verdicts(), (HOLD, HOLD))
        self.assertEqual(self.shown(), (HOLD, HOLD))

    def test_pin_a_reply_to_an_older_commit_request_leaves_the_publish_go(self):
        self.request(session="A")
        self.request(gate="publish", session="B")
        self.reply("publish", session="B")
        self.assertEqual(len(self.reply("later", session="A")["witnessed"]), 1)
        self.assertEqual(self.verdicts(), (PASS, PASS))
        self.assertEqual(self.shown(), (PASS, PASS))

    def test_pin_one_reply_that_gives_a_publish_go_and_a_commit_witness(self):
        self.request()
        self.request(gate="publish")
        plan = self.reply("publish")
        self.assertEqual((len(plan["recorded"]), len(plan["witnessed"])), (1, 1))
        self.assertEqual(self.verdicts(), (PASS, PASS))


class TestGoHoldText(GoSettingCase):
    """T006 (FR-009, FR-011, FR-030): the text of a hold for want of a go."""

    BUILD_SENTENCE = (
        " One commit go covers every commit of the build until the stream leaves "
        "implement or its scope changes: ask one question that names the plan's commit "
        "groups (\"Commit C1 to C7 as the plan lists them?\"), or the task ids of each "
        "commit when the plan names no groups.")

    def expected(self, gate="commit", why=None, build=""):
        j = load_journal_module()
        command = j._request_command(self.db, self.STREAM, gate, "<the gate question>")
        digest = (". " + j.digest_step(self.db, self.STREAM) + " Then"
                  if gate == "publish" else ", then")
        why = (f"on stream {self.STREAM!r}, {why}" if why else
               f"stream {self.STREAM!r} holds no go for the {gate} gate since its last "
               "task-done")
        word = gate.capitalize()
        return (f"shipgate held this {gate}: {why}. A ready verdict is no go. Ways forward: "
                f"record a go request with `{command}`{digest} ask with the header "
                f"`{word}` and `{word}` as the first option; or let the user type `{gate}`."
                f"{build} The user may also approve in the shipgate-hud publish dialog or "
                "with their own `!` command. Never record the go on their behalf.")

    def assertHold(self, message, gate="commit", reason="no-go"):
        answer = self.authorize(gate)
        self.assertEqual((answer["verdict"], answer["reason"]), (HOLD, reason))
        self.assertEqual(answer["message"], message)

    def assertWitnessWaits(self, gate="commit"):
        answer = self.authorize(gate)
        self.assertEqual(answer["reason"], "witness-waits")
        self.assertIn("one confirming question", answer["message"])
        self.assertIn(f"stream {self.STREAM!r} holds no go in force for the {gate} gate. "
                      "The user's reply", answer["message"])
        self.assertNotIn("ended at", answer["message"])

    def test_build_asks_for_one_question_that_names_the_groups(self):
        self.settings(commit_go="build")
        self.assertHold(self.expected(build=self.BUILD_SENTENCE))

    def test_pin_the_other_values_the_other_gate_and_phase_keep_the_text(self):
        for values in ({}, {"commit_go": "task"}, {"commit_go": "commit"}):
            with self.subTest(settings=values):
                self.settings(**values)
                self.assertHold(self.expected())
        self.settings(commit_go="build")
        self.assertHold(self.expected("publish"), "publish")
        self.raw(_phase("review"))
        self.assertHold(self.expected())

    def test_pin_no_go_and_a_task_done_after_the_end_keep_the_text(self):
        self.assertHold(self.expected())
        self.raw(COMMIT_GO, TASK_DONE)
        self.assertHold(self.expected())
        self.raw(PUBLISH_GO, _plain("flow-suspended"), IMPLEMENT, TASK_DONE)
        self.assertHold(self.expected())
        self.assertHold(self.expected("publish"), "publish")

    def test_an_ended_go_is_named_with_its_end_row(self):
        for go, end, clause in (
            (BUILD_GO, _phase("review"), "build-scope commit go (seq 3) ended at seq 4 "
                                         "(phase-entered review)"),
            (BUILD_GO, _deviation(" Scope "), "build-scope commit go (seq 3) ended at seq 4 "
                                              "(deviation scope)"),
            (BUILD_GO, _deviation("plan-change"), "build-scope commit go (seq 3) ended at "
                                                  "seq 4 (deviation plan-change)"),
            (COMMIT_GO, _plain("flow-suspended"), "commit go (seq 3) ended at seq 4 "
                                                  "(flow-suspended)"),
            (COMMIT_GO, _plain("flow-started"), "commit go (seq 3) ended at seq 4 "
                                                "(flow-started)"),
            (PUBLISH_GO, _plain("flow-completed"), "publish go (seq 3) ended at seq 4 "
                                                   "(flow-completed)"),
            (PUBLISH_GO, _plain("flow-abandoned"), "publish go (seq 3) ended at seq 4 "
                                                   "(flow-abandoned)"),
        ):
            with self.subTest(clause=clause):
                self.restart(go, end, IMPLEMENT)
                self.assertHold(self.expected(why=f"the user's {clause}"))
                if go is PUBLISH_GO:
                    self.assertHold(self.expected("publish", f"the user's {clause}"),
                                    "publish")

    def restart(self, *rows):
        conn = sqlite3.connect(str(self.db))
        try:
            with conn:
                conn.execute("DELETE FROM events")
                conn.execute("DELETE FROM sqlite_sequence WHERE name = 'events'")
        finally:
            conn.close()
        self.raw(*START, *rows)

    def test_the_build_sentence_follows_an_ended_go_too(self):
        self.settings(commit_go="build")
        self.restart(BUILD_GO, _phase("review"), IMPLEMENT)
        self.assertHold(self.expected(
            why="the user's build-scope commit go (seq 3) ended at seq 4 (phase-entered "
                "review)", build=self.BUILD_SENTENCE))

    def test_a_publish_go_that_ended_at_a_commit_witness_is_named_at_the_publish_gate(self):
        """At the commit gate the same witness waits for its confirming question."""
        self.restart(PUBLISH_GO, _request(), _declined(4))
        self.assertHold(self.expected(
            "publish", "the user's publish go (seq 3) ended at seq 5 (a reply to the commit "
                       "question that was no go)"), "publish")
        self.assertWitnessWaits()

    def test_a_publish_go_that_ended_at_a_publish_witness_waits_at_both_gates(self):
        self.restart(PUBLISH_GO, _request("publish"), _declined(4, "publish"))
        self.assertWitnessWaits()
        self.assertWitnessWaits("publish")

    def test_the_newest_go_that_satisfied_the_gate_is_named(self):
        self.restart(PUBLISH_GO, COMMIT_GO, _plain("flow-suspended"), IMPLEMENT)
        self.assertHold(self.expected(
            why="the user's commit go (seq 4) ended at seq 5 (flow-suspended)"))
        self.assertHold(self.expected(
            "publish", "the user's publish go (seq 3) ended at seq 5 (flow-suspended)"),
            "publish")

    def test_a_witness_older_than_the_newest_go_asks_for_no_confirming_question(self):
        self.restart(_request(), _declined(3), BUILD_GO, _phase("review"))
        self.assertHold(self.expected(
            why="the user's build-scope commit go (seq 5) ended at seq 6 (phase-entered "
                "review)"))
        self.restart(_request("publish"), _declined(3, "publish"), PUBLISH_GO,
                     _plain("flow-suspended"), IMPLEMENT)
        for gate in ("commit", "publish"):
            with self.subTest(gate=gate):
                self.assertHold(self.expected(
                    gate, "the user's publish go (seq 5) ended at seq 6 (flow-suspended)"),
                    gate)

    def test_a_witness_older_than_the_end_of_the_newest_go_does_not_wait(self):
        """The gate holds with the witness and with the row that ended the go. Only the
        text and the reason differ."""
        self.settings(commit_go="build")
        rows = (BUILD_GO, _request("publish"), _declined(4, "publish"))
        self.restart(*rows, TASK_DONE)
        self.assertEqual(self.authorize()["verdict"], PASS)
        self.restart(*rows, _phase("review"))
        self.assertHold(self.expected(
            why="the user's build-scope commit go (seq 3) ended at seq 6 (phase-entered "
                "review)"))
        self.assertWitnessWaits("publish")
        # A witness after that row waits, and so does one that is itself the end.
        self.restart(*rows, _phase("review"), _request(), _declined(7))
        self.assertWitnessWaits()
        self.restart(BUILD_GO, _request(), _declined(4))
        self.assertWitnessWaits()

    def test_a_witness_of_an_earlier_life_of_the_stream_does_not_wait(self):
        for end in STREAM_ENDS:
            with self.subTest(end=end):
                self.restart(_request(), _declined(3), _plain(end), IMPLEMENT)
                self.assertHold(self.expected())

    def test_pin_a_witness_that_waits_keeps_its_text(self):
        for gate in ("commit", "publish"):
            with self.subTest(gate=gate):
                self.restart(_request(gate), _declined(3, gate))
                self.assertWitnessWaits(gate)
        # A commit go is no go at the publish gate, so it hides no witness there.
        self.restart(_request("publish"), _declined(3, "publish"), COMMIT_GO)
        self.assertWitnessWaits("publish")

    def test_a_phase_outside_the_order_prints_no_text_of_the_row(self):
        for phase in ("a\nb  c", "x" * 500, "\x1b[1mreview", "Review", "", None, 7,
                      ["review"]):
            with self.subTest(phase=phase):
                self.restart(BUILD_GO, _phase(phase))
                self.assertIn("ended at seq 4 (phase-entered another phase).",
                              self.authorize()["message"])

    def test_pin_a_pass_and_a_publish_hold_read_no_settings(self):
        """A bad value prints one line wherever `commit_go` is read."""
        self.settings(commit_go="always")
        args = ("authorize", "--branch", self.STREAM, "--json", "--gate")
        self.assertEqual(self.run_j(*args, "publish").stderr, "")
        self.raw(PUBLISH_GO)
        for gate in ("commit", "publish"):
            self.assertEqual(self.run_j(*args, gate).stderr, "")
        self.assertEqual(self.run_j("authorize", "--branch", "feat/9-other", "--json",
                                    "--gate", "commit").stderr, "")


class TestAuthorizeNeverFails(GoSettingCase):
    """The safety rule of T011: an error makes `authorize` exit 1, and the hook then passes
    the command. So a hold stays a hold, whatever a row, a settings file or stderr holds."""

    ARGS = ("authorize", "--gate", "commit", "--branch", "feat/1-x", "--json")

    def assertHolds(self, **options):
        proc = self.run_j(*self.ARGS, **options)
        self.assertEqual(json.loads(proc.stdout)["verdict"], HOLD)
        return proc

    def test_a_bad_settings_file_still_holds(self):
        for text in BAD_USER_FILES:
            with self.subTest(user_file=text[:40]):
                self.user_settings(text)
                self.assertOneLine(self.assertHolds().stderr, "commit_go", "task")
        self.user_settings("{}")
        for value in ("always", 7, None, ["build"], {"a": 1}):
            with self.subTest(project_value=value):
                self.settings(commit_go=value)
                self.assertOneLine(self.assertHolds().stderr, "commit_go", "task")

    def test_a_schema_that_cannot_be_read_still_holds(self):
        plugin = self.plugin_copy()
        script = plugin / "scripts" / "journal.py"
        for text in (*BROKEN_SCHEMAS, None):
            with self.subTest(schema=text and text[:40]):
                schema = plugin / "settings.schema.json"
                schema.unlink() if text is None else schema.write_text(text)
                self.assertOneLine(self.assertHolds(script=script).stderr, "commit_go")

    def test_pin_a_stderr_that_takes_no_line_still_holds(self):
        self.settings(commit_go="always")
        read, write = os.pipe()
        os.close(read)
        try:
            self.assertHolds(stderr=write)
        finally:
            os.close(write)
        self.assertHolds(stderr=None, preexec_fn=lambda: os.close(2))

    ODD = (None, 7, True, [], ["scope"], {"a": 1}, "", "\x00", "\ud800", "x" * 9000,
           "{0} {stream}")

    def test_pin_rows_of_any_shape_still_hold(self):
        """An imported row holds anything. Each odd row follows a go that has ended."""
        for go in (COMMIT_GO, BUILD_GO, PUBLISH_GO):
            for value in self.ODD:
                rows = (
                    _phase(value), _deviation(value), _declined(value),
                    ("reply-witnessed", {"request": 9, "gate": value}, "hook"),
                    ("reply-witnessed", {}, "hook"), ("phase-entered", {}, None),
                    ("deviation", {}, None), ("task-done", {}, None),
                    ("gate-decision", {"gate": value, "decision": value, "scope": value,
                                       "source": value, "raised_by": value}, "user"),
                    ("flow-suspended", {}, None), IMPLEMENT,
                )
                with self.subTest(go=go[1], value=str(value)[:20]):
                    self.raw(dict_row(go, question=value), *rows)
                    self.assertHolds()

    def test_pin_an_odd_row_that_ends_a_build_scope_go_still_holds(self):
        for value in self.ODD:
            with self.subTest(value=str(value)[:20]):
                self.raw(TASK_DONE, BUILD_GO, TASK_DONE, _phase(value))
                self.assertHolds()


def dict_row(row, **changes):
    etype, data, actor = row
    return etype, dict(data, **changes), actor


if __name__ == "__main__":
    unittest.main(verbosity=2)
