#!/usr/bin/env python3
"""Tests of ``scripts/journal.py``: the gates of rules v1.

Each event type's precondition, and the implied phases. Split out of ``test_journal.py``
(#61), which holds the helpers and fixtures.
"""

from __future__ import annotations
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import json
import os
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from typing import get_args

from test_journal import (
    CONFLICT, GATE, insert_legacy_row, JOURNAL, JournalTestCase, load_journal_module, OK,
    run_journal, SESSION_ENV, USAGE,
)
from test_journal_runs import end, start
from test_ui import png_bytes


# ---------------------------------------------------------------------------
# gate validation
# ---------------------------------------------------------------------------


class TestGateClarifyPassed(JournalTestCase):
    def setUp(self):
        super().setUp()
        self.init_db()

    def test_missing_prd_key_is_violation(self):
        proc = self.append_event("feature/x", "clarify-passed", {}, rc=GATE)
        self.assertIn("prd", (proc.stdout + proc.stderr).lower())
        self.assertEqual(self.events(), [])

    def test_missing_prd_file_is_violation(self):
        self.append_event(
            "feature/x", "clarify-passed", {"prd": "docs/prd/nope.md"}, rc=GATE
        )
        self.assertEqual(self.events(), [])

    def test_needs_clarification_marker_is_violation(self):
        """SC-008."""
        self.write("docs/prd/demo.md", "# PRD\n\n- FR-001 [NEEDS CLARIFICATION] which?\n")
        proc = self.append_event(
            "feature/x", "clarify-passed", {"prd": "docs/prd/demo.md"}, rc=GATE
        )
        self.assertIn("NEEDS CLARIFICATION", proc.stdout + proc.stderr)
        self.assertEqual(self.events(), [])

    def test_clean_prd_passes(self):
        self.write("docs/prd/demo.md", "# PRD\n\n- FR-001 all settled\n")
        self.append_event(
            "feature/x", "clarify-passed", {"prd": "docs/prd/demo.md", "fr_count": 1}
        )
        self.assertEqual(
            [e["type"] for e in self.events()], ["phase-entered", "clarify-passed"]
        )

    def test_json_gate_violation_payload(self):
        proc = self.append(
            "--stream", "feature/x", "--type", "clarify-passed", "--json", rc=GATE
        )
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["error"], "gate-violation")
        self.assertTrue(payload["reason"])


class TestGateTaskDone(JournalTestCase):
    def setUp(self):
        super().setUp()
        self.init_db()

    def test_missing_task_id_is_violation(self):
        self.append_event("feature/x", "task-done", {}, rc=GATE)
        self.assertEqual(self.events(), [])

    def test_without_verify_run_is_violation(self):
        proc = self.append_event("feature/x", "task-done", {"task_id": "T001"}, rc=GATE)
        self.assertIn("verify-run", (proc.stdout + proc.stderr).lower())
        self.assertEqual(self.events(), [])

    def test_failing_verify_run_is_violation(self):
        self.append_event(
            "feature/x", "verify-run", {"commands": [{"cmd": "make test", "exit": 1}],
                                        "outcome": "fail", "task_ids": ["T001"]}
        )
        self.append_event("feature/x", "task-done", {"task_id": "T001"}, rc=GATE)
        self.assertEqual(len(self.events()), 2)

    def test_verify_run_for_other_task_is_violation(self):
        self.append_event(
            "feature/x", "verify-run", {"commands": [{"cmd": "make test", "exit": 0}],
                                        "outcome": "pass", "task_ids": ["T002"]}
        )
        self.append_event("feature/x", "task-done", {"task_id": "T001"}, rc=GATE)
        self.assertEqual(len(self.events()), 2)

    def test_verify_run_in_other_stream_is_violation(self):
        self.append_event(
            "feature/y", "verify-run", {"commands": [{"cmd": "make test", "exit": 0}],
                                        "outcome": "pass", "task_ids": ["T001"]}
        )
        self.append_event("feature/x", "task-done", {"task_id": "T001"}, rc=GATE)
        self.assertEqual(self.events("feature/x"), [])

    def test_passing_verify_run_unblocks(self):
        self.append_event(
            "feature/x", "verify-run", {"commands": [{"cmd": "make test", "exit": 0}],
                                        "outcome": "pass", "task_ids": ["T001", "T002"]}
        )
        self.append_event("feature/x", "task-done", {"task_id": "T001"})
        self.assertEqual(len(self.events("feature/x")), 3)


class TestGatePhaseEntered(JournalTestCase):
    def setUp(self):
        super().setUp()
        self.init_db()

    def test_missing_phase_is_violation(self):
        self.append_event("feature/x", "phase-entered", {}, rc=GATE)
        self.assertEqual(self.events(), [])

    def test_unknown_phase_is_violation(self):
        self.append_event("feature/x", "phase-entered", {"phase": "vibes"}, rc=GATE)
        self.assertEqual(self.events(), [])

    def test_a_phase_outside_the_order_is_no_position_at_all(self):
        """An imported row can spell it `Implement`; brief and gate agree to ignore it."""
        raw = self.root / "raw.jsonl"
        raw.write_text(json.dumps({
            "stream": "feature/x", "version": 1, "type": "phase-entered",
            "data": {"phase": "Implement"}, "ts": "2026-08-20T10:00:00+00:00",
            "actor": "orchestrator",
        }) + "\n", encoding="utf-8")
        self.journal("--db", self.db, "import", raw, rc=OK)
        self.assertIsNone(self.status_json()["features"][0]["phase"])
        # …so the ordering gate still reads the stream as before workspace.
        self.append_event("feature/x", "phase-entered", {"phase": "review"}, rc=GATE)

    def test_first_phase_workspace_allowed(self):
        self.append_event("feature/x", "phase-entered", {"phase": "workspace"})

    def test_single_step_forward_allowed(self):
        self.append_event("feature/x", "phase-entered", {"phase": "workspace"})
        self.append_event("feature/x", "phase-entered", {"phase": "route-and-map"})

    def test_same_phase_reentry_allowed(self):
        self.append_event("feature/x", "phase-entered", {"phase": "workspace"})
        self.append_event("feature/x", "phase-entered", {"phase": "workspace"})

    def test_backward_transition_allowed(self):
        for phase in ("workspace", "route-and-map", "explore", "clarify",
                      "design", "implement", "review"):
            self.append_event("feature/x", "phase-entered", {"phase": phase})
        self.append_event("feature/x", "phase-entered", {"phase": "implement"})

    def test_forward_jump_without_skipped_is_violation(self):
        self.append_event("feature/x", "phase-entered", {"phase": "workspace"})
        proc = self.append_event(
            "feature/x", "phase-entered", {"phase": "design"}, rc=GATE
        )
        combined = proc.stdout + proc.stderr
        self.assertIn("skipped", combined.lower())
        self.assertIn("explore", combined)
        self.assertEqual(len(self.events("feature/x")), 1)

    def test_a_jump_from_an_unusable_phase_names_the_spelling(self):
        """Otherwise "skips 5 phases" on a stream that recorded one reads as a bug."""
        raw = self.root / "raw.jsonl"
        raw.write_text(json.dumps({
            "stream": "feature/x", "version": 1, "type": "phase-entered",
            "data": {"phase": "Implement"}, "ts": "2026-08-20T10:00:00+00:00",
            "actor": "orchestrator",
        }) + "\n", encoding="utf-8")
        self.journal("--db", self.db, "import", raw, rc=OK)
        proc = self.append_event(
            "feature/x", "phase-entered", {"phase": "review"}, rc=GATE
        )
        combined = proc.stdout + proc.stderr
        self.assertIn("spelled it 'Implement'", combined)
        self.assertIn("not in the declared order", combined)

    def test_a_jump_from_a_recorded_phase_names_no_spelling(self):
        self.append_event("feature/x", "phase-entered", {"phase": "workspace"})
        proc = self.append_event(
            "feature/x", "phase-entered", {"phase": "design"}, rc=GATE
        )
        self.assertNotIn("spelled it", proc.stdout + proc.stderr)

    def test_forward_jump_with_skipped_allowed(self):
        self.append_event("feature/x", "phase-entered", {"phase": "workspace"})
        self.append_event(
            "feature/x",
            "phase-entered",
            {"phase": "design", "skipped": ["route-and-map", "explore", "clarify"]},
        )
        self.assertEqual(len(self.events("feature/x")), 2)

    def test_incomplete_skipped_list_is_violation(self):
        self.append_event("feature/x", "phase-entered", {"phase": "workspace"})
        self.append_event(
            "feature/x",
            "phase-entered",
            {"phase": "design", "skipped": ["explore"]},
            rc=GATE,
        )
        self.assertEqual(len(self.events("feature/x")), 1)


class TestImpliedPhase(JournalTestCase):
    """ADR 0002: a phase-owning event enters its phase, and `append` records it."""

    PASSING_VERIFY = {"commands": [{"cmd": "make test", "exit": 0}],
                      "outcome": "pass", "task_ids": ["T001"]}

    def setUp(self):
        super().setUp()
        self.init_db()

    def walk_to(self, phase, stream="feature/x"):
        module = load_journal_module()
        for name in module.PHASE_ORDER:
            self.append_event(stream, "phase-entered", {"phase": name})
            if name == phase:
                return
        raise AssertionError(f"{phase!r} is not a declared phase")

    def phase_rows(self, stream="feature/x"):
        return [e for e in self.events(stream) if e["type"] == "phase-entered"]

    def test_a_phase_owning_event_writes_the_transition_before_itself(self):
        self.append_event("feature/x", "verify-run", self.PASSING_VERIFY)
        events = self.events("feature/x")
        self.assertEqual([e["type"] for e in events],
                         ["phase-entered", "verify-run"])
        self.assertEqual([e["version"] for e in events], [1, 2])
        implied = events[0]["data"]
        self.assertEqual(implied["phase"], "implement")
        self.assertTrue(implied["implied"])
        self.assertEqual(implied["implied_by"], "verify-run")

    def test_a_forward_jump_names_the_phases_it_skipped(self):
        self.append_event("feature/x", "verify-run", self.PASSING_VERIFY)
        self.assertEqual(
            self.phase_rows()[0]["data"]["skipped"],
            ["workspace", "route-and-map", "explore", "clarify", "design"],
        )

    def test_nothing_is_implied_when_the_phase_already_matches(self):
        self.walk_to("implement")
        before = len(self.events("feature/x"))
        self.append_event("feature/x", "verify-run", self.PASSING_VERIFY)
        events = self.events("feature/x")
        self.assertEqual(len(events), before + 1)
        self.assertEqual(events[-1]["type"], "verify-run")

    def test_a_backward_move_is_recorded_and_skips_nothing(self):
        self.walk_to("review")
        self.append_event("feature/x", "verify-run", self.PASSING_VERIFY)
        implied = self.phase_rows()[-1]["data"]
        self.assertEqual(implied["phase"], "implement")
        self.assertTrue(implied["implied"])
        self.assertNotIn("skipped", implied)

    def test_a_not_ready_verdict_enters_review(self):
        self.append_event("feature/x", "review-verdict", {"verdict": "not-ready"})
        self.assertEqual(self.phase_rows()[0]["data"]["phase"], "review")

    def test_capture_done_enters_capture(self):
        self.append_event("feature/x", "capture-done",
                          {"promoted": ["gotcha"], "dropped": []})
        self.assertEqual(self.phase_rows()[0]["data"]["phase"], "capture")

    def test_the_implied_row_inherits_the_events_actor(self):
        self.append_event("feature/x", "verify-run", self.PASSING_VERIFY,
                          "--actor", "worker@S1")
        self.assertEqual(self.phase_rows()[0]["actor"], "worker@S1")

    def test_mr_opened_implies_no_phase(self):
        self.append_event("feature/x", "gate-decision", {
            "gate": "publish", "question": "ship it?", "decision": "publish",
            "mode": "ask", "raised_by": "user", "source": "dialog",
        }, "--actor", "user")
        self.append_event("feature/x", "mr-opened", {"url": "https://host.invalid/1"})
        self.assertEqual(self.phase_rows(), [])

    def test_stdout_names_the_transition(self):
        proc = self.append_event("feature/x", "verify-run", self.PASSING_VERIFY)
        self.assertIn("entered implement, implied", proc.stdout)

    def test_json_reports_the_implied_phase(self):
        proc = self.append(
            "--stream", "feature/x", "--type", "verify-run",
            "--data", json.dumps(self.PASSING_VERIFY), "--json", rc=OK,
        )
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["implied_phase"], "implement")
        self.assertEqual(payload["version"], 2)
        self.assertEqual(payload["seq"], 2)

    def test_json_reports_null_when_nothing_was_implied(self):
        proc = self.append(
            "--stream", "feature/x", "--type", "flow-suspended", "--json", rc=OK
        )
        self.assertIsNone(json.loads(proc.stdout)["implied_phase"])

    def test_expect_still_reads_the_version_before_the_implied_row(self):
        self.append(
            "--stream", "feature/x", "--type", "verify-run",
            "--data", json.dumps(self.PASSING_VERIFY), "--expect", "0", rc=OK,
        )
        self.assertEqual([e["version"] for e in self.events("feature/x")], [1, 2])

    def test_a_refused_event_implies_nothing(self):
        self.append_event("feature/x", "task-done", {"task_id": "T001"}, rc=GATE)
        self.assertEqual(self.events("feature/x"), [])


class TestGateReviewVerdict(JournalTestCase):
    def setUp(self):
        super().setUp()
        self.init_db()
        self.append_event(
            "feature/x", "verify-run", {"commands": [{"cmd": "make test", "exit": 0}],
                                        "outcome": "pass", "task_ids": ["T001"]}
        )
        self.append_event("feature/x", "task-done", {"task_id": "T001"})

    def test_ready_without_verify_after_last_task_done_is_violation(self):
        proc = self.append_event(
            "feature/x", "review-verdict", {"verdict": "ready"}, rc=GATE
        )
        self.assertIn("verify-run", (proc.stdout + proc.stderr).lower())
        self.assertEqual(len(self.events("feature/x")), 3)

    def test_the_pass_alias_is_gated_like_ready(self):
        """The skills wrote `pass` for years; the gate must not go inert on it."""
        self.append_event("feature/x", "review-verdict", {"verdict": "pass"}, rc=GATE)
        self.assertEqual(len(self.events("feature/x")), 3)

    def test_not_ready_is_always_allowed(self):
        self.append_event("feature/x", "review-verdict", {"verdict": "not-ready"})

    def test_the_fail_alias_is_always_allowed(self):
        self.append_event("feature/x", "review-verdict", {"verdict": "fail"})

    def test_ready_after_fresh_verify_run_allowed(self):
        self.append_event(
            "feature/x", "verify-run", {"commands": [{"cmd": "make test", "exit": 0}],
                                        "outcome": "pass", "task_ids": ["T001"]}
        )
        self.append_event("feature/x", "review-verdict", {"verdict": "ready"})
        self.assertEqual(len(self.events("feature/x")), 6)

    # A ready verdict closes every `fixing` key first (ADR 0014, amended 0.23.0).
    def fresh_verify(self):
        self.append_event(
            "feature/x", "verify-run", {"commands": [{"cmd": "make test", "exit": 0}],
                                        "outcome": "pass", "task_ids": ["T001"]}
        )

    def disposition(self, dispositions, round_number=1):
        self.append_event("feature/x", "review-disposition",
                          {"dispositions": dispositions, "round": round_number})

    def ready(self, *args, rc=OK, **data):
        return self.append_event("feature/x", "review-verdict",
                                 dict(data, verdict="ready"), *args, rc=rc)

    def test_ready_over_an_open_fixing_is_refused(self):
        self.disposition({"src/a.ts:3": "fixing", "src/b.ts:?": "fixing"})
        self.disposition({"./src/b.ts:?": "fixed", "src/c.ts:9": "fixing"},
                         round_number=2)
        self.fresh_verify()
        before = len(self.events("feature/x"))
        proc = self.ready(rc=GATE)
        self.assertIn("leaves 2 finding(s) at fixing: src/a.ts:3, src/c.ts:9",
                      proc.stderr)
        self.assertIn(
            "journal.py append --stream feature/x --type review-disposition --data "
            '\'{"round": 2, "dispositions": {"src/a.ts:3": "fixed", '
            '"src/c.ts:9": "fixed"}}\'', proc.stderr)
        self.assertIn("--force and a --force-reason", proc.stderr)
        self.assertEqual(len(self.events("feature/x")), before)

    def test_the_pass_alias_is_refused_over_an_open_fixing_too(self):
        self.disposition({"src/a.ts:3": "fixing"})
        self.fresh_verify()
        self.append_event("feature/x", "review-verdict", {"verdict": "pass"}, rc=GATE)

    def test_the_closing_row_lists_ten_keys_and_counts_the_rest(self):
        keys = {f"src/f{n:02d}.ts:{n}": "fixing" for n in range(1, 13)}
        self.disposition(keys, round_number=4)
        self.fresh_verify()
        proc = self.ready(rc=GATE)
        self.assertIn("leaves 12 finding(s)", proc.stderr)
        self.assertIn("src/f10.ts:10 and 2 more", proc.stderr)
        self.assertNotIn("src/f11.ts:11", proc.stderr)
        self.assertIn('{"round": 4, "dispositions": {"src/f01.ts:1": "fixed"',
                      proc.stderr)

    def test_an_old_row_with_a_negative_round_never_names_it(self):
        """#124 F8: `append` refuses a round that is not a non-negative integer, but an
        older release could store one. The read never fails on it, and the closing row
        falls back to round 1; a stored 0 is a round and stays."""
        for stored, named in ((-2, 1), (True, 1), (1.5, 1), ("2", 1), (0, 0)):
            with self.subTest(round=stored):
                stream = f"feature/old-{stored}"
                insert_legacy_row(self.db, stream, "review-disposition",
                                  {"dispositions": {"src/a.ts:3": "fixing"},
                                   "round": stored}, "orchestrator")
                self.append_event(stream, "verify-run", {
                    "commands": [{"cmd": "make test", "exit": 0}],
                    "outcome": "pass", "task_ids": ["T001"]})
                proc = self.append_event(stream, "review-verdict", {"verdict": "ready"},
                                         rc=GATE)
                self.assertIn(f'{{"round": {named}, "dispositions": '
                              '{"src/a.ts:3": "fixed"}}', proc.stderr)

    def test_the_verify_refusal_comes_first(self):
        self.disposition({"src/a.ts:3": "fixing"})
        proc = self.ready(rc=GATE)
        self.assertIn("verify-run", proc.stderr)
        self.assertNotIn("at fixing", proc.stderr)

    def test_ready_is_accepted_when_its_own_map_closes_the_key(self):
        self.disposition({"src/a.ts:3": "fixing", "src/b.ts:?": "fixing"})
        self.fresh_verify()
        self.ready(dispositions={"./src/a.ts:3": "fixed", "src/b.ts:?": "deferred"})
        self.assertEqual(self.events("feature/x")[-1]["type"], "review-verdict")

    def test_ready_is_accepted_after_a_review_disposition_closes_the_key(self):
        self.disposition({"src/a.ts:3": "fixing"})
        self.disposition({"src/a.ts:3": "rejected"}, round_number=2)
        self.fresh_verify()
        self.ready()
        self.assertEqual(self.events("feature/x")[-1]["type"], "review-verdict")

    def test_a_key_an_earlier_verdict_closed_stays_closed(self):
        self.disposition({"src/a.ts:3": "fixing"})
        self.append_event("feature/x", "review-verdict", {
            "verdict": "not-ready", "dispositions": {"src/a.ts:3": "fixed"},
        })
        self.fresh_verify()
        self.ready()

    def test_a_not_ready_verdict_over_an_open_fixing_is_allowed(self):
        self.disposition({"src/a.ts:3": "fixing"})
        self.append_event("feature/x", "review-verdict", {"verdict": "not-ready"})
        self.assertEqual(self.events("feature/x")[-1]["type"], "review-verdict")

    def test_force_without_a_reason_is_refused_over_an_open_fixing(self):
        self.disposition({"src/a.ts:3": "fixing"})
        self.fresh_verify()
        before = len(self.events("feature/x"))
        proc = self.ready("--force", rc=USAGE)
        self.assertIn("--force-reason", proc.stderr)
        self.assertIn("src/a.ts:3", proc.stderr)
        self.assertIn("--type review-disposition", proc.stderr)
        self.assertEqual(len(self.events("feature/x")), before)

    def test_force_with_a_reason_overrides_an_open_fixing(self):
        self.disposition({"src/a.ts:3": "fixing"})
        self.ready("--force", "--force-reason", "the fix ships in a follow-up MR")
        data = self.events("feature/x")[-1]["data"]
        self.assertEqual((data["verdict"], data["forced"]), ("ready", True))

    def test_force_without_a_reason_is_fine_when_nothing_is_open(self):
        self.disposition({"src/a.ts:3": "fixed"})
        self.ready("--force")
        self.assertEqual(self.events("feature/x")[-1]["type"], "review-verdict")


class TestGateMrOpened(JournalTestCase):
    """FR-009: an MR is opened on the review's word, or on a deliberate publish call."""

    PASSING_VERIFY = {"commands": [{"cmd": "make test", "exit": 0}],
                      "outcome": "pass", "task_ids": ["T001"]}

    def setUp(self):
        super().setUp()
        self.init_db()
        self.append_event("feature/x", "verify-run", self.PASSING_VERIFY)
        self.append_event("feature/x", "task-done", {"task_id": "T001"})

    def mr_opened(self, *args, rc=OK):
        return self.append_event(
            "feature/x", "mr-opened", {"url": "https://host.invalid/1"}, *args, rc=rc
        )

    def last_type(self):
        return self.events("feature/x")[-1]["type"]

    def publish_decision(self, decision="publish", raised_by="user", source="dialog",
                         actor="user"):
        """A publish decision, marked as the HUD's dialog writes it unless told not to
        (ADR 0015). ``source=None`` leaves the marker out; ``actor=None`` the flag."""
        data = {
            "gate": "publish", "question": "open it before the second review?",
            "decision": decision, "mode": "ask", "raised_by": raised_by,
        }
        if source is not None:
            data["source"] = source
        args = ("--actor", actor) if actor is not None else ()
        self.append_event("feature/x", "gate-decision", data, *args)

    def test_without_a_verdict_or_a_publish_decision_is_a_violation(self):
        proc = self.mr_opened(rc=GATE)
        combined = proc.stdout + proc.stderr
        self.assertIn("review-verdict", combined)
        self.assertIn("publish", combined)
        self.assertEqual(self.last_type(), "task-done")

    def test_the_refusal_names_all_three_conditions_on_the_decision(self):
        proc = self.mr_opened(rc=GATE)
        combined = proc.stdout + proc.stderr
        self.assertIn("gate=publish", combined)
        self.assertIn("raised_by=user", combined)
        self.assertIn("decision=publish", combined)

    def test_a_ready_verdict_after_the_last_task_done_unblocks(self):
        self.append_event("feature/x", "verify-run", self.PASSING_VERIFY)
        self.append_event("feature/x", "review-verdict", {"verdict": "ready"})
        self.mr_opened()
        self.assertEqual(self.last_type(), "mr-opened")

    def test_a_not_ready_verdict_does_not_unblock(self):
        self.append_event("feature/x", "review-verdict", {"verdict": "not-ready"})
        self.mr_opened(rc=GATE)

    def test_a_later_not_ready_verdict_takes_back_the_ready_one(self):
        """#40: the built-in run on the commit found something after a ready verdict."""
        self.append_event("feature/x", "verify-run", self.PASSING_VERIFY)
        self.append_event("feature/x", "review-verdict", {"verdict": "ready"})
        self.append_event("feature/x", "review-verdict", {
            "verdict": "not-ready",
            "security_review": {"kind": "builtin", "files": 3, "ref": "0123abc"},
        })
        self.mr_opened(rc=GATE)
        self.assertEqual(self.last_type(), "review-verdict")

    def test_a_user_raised_publish_decision_unblocks(self):
        self.publish_decision()
        self.mr_opened()
        self.assertEqual(self.last_type(), "mr-opened")

    def test_the_decision_is_read_case_and_space_insensitively(self):
        self.publish_decision(decision="  Publish ")
        self.mr_opened()
        self.assertEqual(self.last_type(), "mr-opened")

    def test_a_publish_gate_answered_no_does_not_unblock(self):
        """Sitting at the gate is not passing it."""
        self.publish_decision(decision="no")
        self.mr_opened(rc=GATE)
        self.assertEqual(self.last_type(), "gate-decision")

    def test_an_orchestrator_raised_publish_decision_does_not_unblock(self):
        """Otherwise the flow authorizes its own MR by asking itself."""
        self.publish_decision(raised_by="orchestrator")
        self.mr_opened(rc=GATE)
        self.assertEqual(self.last_type(), "gate-decision")

    # ADR 0015: a user's publish decision authorizes only with its marker and actor.
    def test_a_decision_marked_by_the_dialog_unblocks(self):
        self.publish_decision(source="dialog")
        self.mr_opened()
        self.assertEqual(self.last_type(), "mr-opened")

    def test_a_decision_marked_by_the_users_shell_unblocks(self):
        self.publish_decision(source="shell", actor="user@alice")
        self.mr_opened()
        self.assertEqual(self.last_type(), "mr-opened")

    def test_an_unmarked_user_publish_decision_does_not_unblock(self):
        """An older row, or one the model wrote as the user's: the gate asks again."""
        self.publish_decision(source=None)
        self.mr_opened(rc=GATE)
        self.assertEqual(self.last_type(), "gate-decision")

    def test_a_marked_decision_by_the_orchestrator_does_not_unblock(self):
        for actor in ("orchestrator", None, "worker@w1"):
            with self.subTest(actor=actor):
                self.publish_decision(actor=actor)
                self.mr_opened(rc=GATE)
                self.assertEqual(self.last_type(), "gate-decision")

    def test_a_marked_decision_the_orchestrator_raised_does_not_unblock(self):
        self.publish_decision(raised_by="orchestrator", source="dialog", actor="user")
        self.mr_opened(rc=GATE)
        self.assertEqual(self.last_type(), "gate-decision")

    def test_the_refusal_sends_the_model_to_the_user(self):
        """ADR 0023 §17: the refusal names the four markers and offers no force (#52: the
        read go is gone)."""
        proc = self.mr_opened(rc=GATE)
        combined = proc.stdout + proc.stderr
        self.assertIn("publish dialog", combined)
        self.assertIn("`!`", combined)
        self.assertIn("source question|prompt|dialog|shell", combined)
        self.assertIn("confirming question", combined)
        self.assertNotRegex(combined, r"\bread\b")
        self.assertIn("go-requested", combined)
        self.assertIn("--force does not waive", combined)
        self.assertNotIn("--force and a reason", combined)
        self.assertNotIn("take the publish decision with the user", combined)
        # #149 T030: the digest step, with the stream's own command.
        self.assertIn("For `Publish`, first run the digest", combined)
        self.assertIn("digest --stream=feature/x`", combined)
        self.assertIn("and print its output, as printed, as a message right before the question", combined)

    def test_a_decision_at_another_gate_does_not_unblock(self):
        self.append_event("feature/x", "gate-decision", {
            "gate": "design", "question": "q", "decision": "d", "mode": "ask",
        })
        self.mr_opened(rc=GATE)

    def test_a_verdict_from_before_the_last_task_done_is_stale(self):
        self.append_event("feature/x", "verify-run", self.PASSING_VERIFY)
        self.append_event("feature/x", "review-verdict", {"verdict": "ready"})
        self.append_event("feature/x", "verify-run",
                          {"commands": [{"cmd": "make test", "exit": 0}],
                           "outcome": "pass", "task_ids": ["T002"]})
        self.append_event("feature/x", "task-done", {"task_id": "T002"})
        self.mr_opened(rc=GATE)

    def test_a_verdict_in_another_stream_does_not_unblock(self):
        self.append_event("feature/y", "review-verdict", {"verdict": "not-ready"})
        self.mr_opened(rc=GATE)

    # ADR 0023 §17: no forced event opens a publish.
    def test_force_does_not_waive_the_gate(self):
        """SC-006."""
        proc = self.append(
            "--stream", "feature/x", "--type", "mr-opened",
            "--data", json.dumps({"url": "https://host.invalid/1"}),
            "--force", "--force-reason", "x", rc=GATE,
        )
        self.assertIn("--force does not waive", proc.stderr)
        self.assertEqual(self.last_type(), "task-done")

    def test_a_forced_ready_verdict_does_not_authorize(self):
        """SC-016: the forced verdict lands, and authorizes nothing."""
        self.append_event("feature/x", "review-verdict", {"verdict": "ready"},
                          "--force", "--force-reason", "x")
        self.assertEqual(self.last_type(), "review-verdict")
        self.mr_opened(rc=GATE)
        self.assertEqual(self.publish_of(), {"kind": "held"})
        self.assertEqual(self.position_publish(), {"kind": "held"})

    def test_a_plain_ready_verdict_after_a_forced_one_authorizes(self):
        self.append_event("feature/x", "review-verdict", {"verdict": "ready"},
                          "--force", "--force-reason", "x")
        self.append_event("feature/x", "verify-run", self.PASSING_VERIFY)
        self.append_event("feature/x", "review-verdict", {"verdict": "ready"})
        verdict = self.events("feature/x")[-1]
        self.assertEqual(self.publish_of()["seq"], verdict["seq"])
        self.mr_opened()

    def test_a_publish_go_still_opens_with_force(self):
        self.publish_decision()
        self.mr_opened("--force", "--force-reason", "x")
        self.assertEqual(self.last_type(), "mr-opened")

    # `status --json` prints the same rule per stream, so the HUD reads the gate's own
    # answer instead of re-deriving it (ADR 0009).
    def publish_of(self):
        features = self.status_json()["features"]
        return next(f for f in features if f["stream"] == "feature/x")["publish"]

    def test_status_prints_held_until_something_authorizes(self):
        self.assertEqual(self.publish_of(), {"kind": "held"})

    def test_status_names_the_authorizing_decision(self):
        self.publish_decision()
        event = self.events("feature/x")[-1]
        self.assertEqual(self.publish_of(), {
            "kind": "authorized", "by": "gate-decision",
            "seq": event["seq"], "at": event["ts"],
        })

    def test_status_names_the_authorizing_verdict(self):
        self.append_event("feature/x", "verify-run", self.PASSING_VERIFY)
        self.append_event("feature/x", "review-verdict", {"verdict": "ready"})
        event = self.events("feature/x")[-1]
        self.assertEqual(self.publish_of(), {
            "kind": "authorized", "by": "review-verdict",
            "seq": event["seq"], "at": event["ts"],
        })

    def test_status_and_the_gate_agree_on_a_stale_verdict(self):
        self.test_a_verdict_from_before_the_last_task_done_is_stale()
        self.assertEqual(self.publish_of(), {"kind": "held"})

    def position_publish(self):
        proc = self.journal("--db", self.db, "position", "--stream", "feature/x",
                            "--json", rc=OK)
        return json.loads(proc.stdout)["publish"]

    def test_status_position_and_the_gate_agree_on_the_marker(self):
        """ADR 0015: the one rule, read by the gate, `status` and `position`."""
        self.publish_decision(source=None)
        self.publish_decision(actor="orchestrator")
        self.assertEqual(self.publish_of(), {"kind": "held"})
        self.assertEqual(self.position_publish(), {"kind": "held"})
        self.publish_decision()
        event = self.events("feature/x")[-1]
        expected = {"kind": "authorized", "by": "gate-decision",
                    "seq": event["seq"], "at": event["ts"]}
        self.assertEqual(self.publish_of(), expected)
        self.assertEqual(self.position_publish(), expected)
        self.mr_opened()

    def test_an_old_row_with_a_list_decision_never_authorizes(self):
        """A row from before the string rule (here imported) can still hold a list;
        neither the gate nor status reads it as a publish (audit D6)."""
        raw = self.root / "old.jsonl"
        raw.write_text(json.dumps({
            "stream": "feature/x", "version": len(self.events("feature/x")) + 1,
            "type": "gate-decision",
            "data": {"gate": "publish", "question": "q", "decision": ["publish"],
                     "mode": "ask", "raised_by": "user"},
            "ts": "2026-10-01T09:00:00+00:00", "actor": "user",
        }) + "\n", encoding="utf-8")
        self.journal("--db", self.db, "import", raw, rc=OK)
        self.assertEqual(self.publish_of(), {"kind": "held"})
        self.mr_opened(rc=GATE)


# #58: `mr-opened`'s refusal under each briefed-pass hold, written out. `{stream}` is the
# stream's repr, `{waiver}` its printed waiver command.
MR_OPENED_SKIPPED_RUN = (
    "mr-opened in stream {stream} is held: the stream records a briefed security pass and "
    "no ready built-in /security-review verdict since its last task-done. Run the built-in "
    "/security-review on the commit and record its verdict with \"security_review\": "
    "{{\"kind\": \"builtin\", \"ref\": \"<sha>\", \"files\": <n>}}; a finding is a "
    "not-ready verdict and a fix round. Only the user waives the built-in run: with "
    "\"Publish without the built-in review\" in the shipgate-hud publish dialog, or with "
    "their own `!` command: `{waiver}`. Never record a go or a waiver on the user's "
    "behalf. --force does not waive this."
)
MR_OPENED_NOT_READY = (
    "mr-opened in stream {stream} is held: the stream records a briefed security pass, "
    "and its newest review-verdict since its last task-done is not-ready. No waiver lifts "
    "this hold. Fix the finding in a fix round: the fix, its task-done, the re-review, "
    "and the built-in /security-review on the fix commit. If the finding is a false "
    "positive, record a new ready verdict that closes it as rejected. When the built-in "
    "/security-review found it, give that verdict the built-in run's \"security_review\": "
    "{{\"kind\": \"builtin\", \"ref\": \"<sha>\", \"files\": <n>}}. Never record a go "
    "or a waiver on the user's behalf. --force does not waive this."
)
MR_OPENED_FINDING = (
    "mr-opened in stream {stream} is held: the stream records a briefed security pass, "
    "and a built-in /security-review run found something and no ready built-in verdict "
    "came after it. No waiver lifts this hold. Run the built-in "
    "/security-review on the fix commit and record its verdict with \"security_review\": "
    "{{\"kind\": \"builtin\", \"ref\": \"<sha>\", \"files\": <n>}}. If its finding is a "
    "false positive, close it as rejected in that ready verdict. Never record a go or a "
    "waiver on the user's behalf. --force does not waive this."
)


class TestGateMrOpenedUnderTheBriefedPassHold(JournalTestCase):
    """#58 T012 (SC-003, FR-010; ADR 0023 C7): `mr-opened` is refused under each
    briefed-pass hold, with and without `--force`, and appends nothing. Its refusal names
    the hold's steps. It is accepted where `authorize` passes."""

    STREAM = "feature/x"
    BUILTIN = {"kind": "builtin", "ref": "abc1234", "files": 3}

    def setUp(self):
        super().setUp()
        self.init_db()
        self.tasks = 1
        self.verify()
        self.append_event(self.STREAM, "task-done", {"task_id": "T001"})

    def verify(self):
        self.append_event(self.STREAM, "verify-run", {
            "commands": [{"cmd": "make test", "exit": 0}], "outcome": "pass",
            "task_ids": [f"T{self.tasks:03d}"]})

    def verdict(self, verdict, kind):
        if verdict == "ready":
            self.verify()
        review = self.BUILTIN if kind == "builtin" else {"kind": kind, "files": 3}
        self.append_event(self.STREAM, "review-verdict",
                          {"verdict": verdict, "security_review": review})

    def go(self):
        self.append_event(self.STREAM, "gate-decision", {
            "gate": "publish", "question": "q", "decision": "publish", "mode": "ask",
            "raised_by": "user", "source": "dialog"}, "--actor", "user")

    def waiver(self):
        self.append_event(self.STREAM, "gate-decision", {
            "gate": "security-review", "question": "q", "decision": "waived",
            "mode": "ask", "raised_by": "user", "source": "dialog"}, "--actor", "user")

    def fix(self):
        self.tasks += 1
        self.verify()
        self.append_event(self.STREAM, "task-done", {"task_id": f"T{self.tasks:03d}"})

    def assertRefused(self, template):
        j = load_journal_module()
        expected = template.format(
            stream=repr(self.STREAM),
            waiver=j.waiver_command(self.db.resolve(), self.STREAM))
        before = len(self.events(self.STREAM))
        for force in ((), ("--force", "--force-reason", "x")):
            with self.subTest(force=bool(force)):
                proc = self.append_event(self.STREAM, "mr-opened",
                                         {"url": "https://host.invalid/1"}, *force,
                                         rc=GATE)
                self.assertIn(expected, proc.stderr)
                self.assertEqual(len(self.events(self.STREAM)), before)

    def assertAccepted(self):
        self.append_event(self.STREAM, "mr-opened", {"url": "https://host.invalid/1"})
        self.assertEqual(self.events(self.STREAM)[-1]["type"], "mr-opened")

    def test_the_skipped_run_hold_with_a_go(self):
        self.verdict("ready", "briefed")
        self.go()
        self.assertRefused(MR_OPENED_SKIPPED_RUN)

    def test_the_skipped_run_hold_on_a_ready_verdict_alone(self):
        self.verdict("ready", "briefed")
        self.assertRefused(MR_OPENED_SKIPPED_RUN)

    def test_a_ready_built_in_verdict_opens_it(self):
        self.verdict("ready", "briefed")
        self.go()
        self.verdict("ready", "builtin")
        self.assertAccepted()

    def test_a_waiver_on_a_skipped_run_hold_opens_it(self):
        self.verdict("ready", "briefed")
        self.go()
        self.waiver()
        self.assertAccepted()

    def test_the_not_ready_hold_also_after_a_waiver(self):
        self.verdict("ready", "briefed")
        self.verdict("ready", "builtin")
        self.go()
        self.verdict("not-ready", "builtin")
        self.assertRefused(MR_OPENED_NOT_READY)
        self.waiver()
        self.assertRefused(MR_OPENED_NOT_READY)

    def test_the_finding_hold_also_after_a_waiver(self):
        self.verdict("ready", "briefed")
        self.verdict("ready", "builtin")
        self.verdict("not-ready", "builtin")
        self.fix()
        self.go()
        self.assertRefused(MR_OPENED_FINDING)
        self.waiver()
        self.assertRefused(MR_OPENED_FINDING)
        self.verdict("ready", "builtin")
        self.assertAccepted()

    def test_a_stream_with_no_briefed_pass_gets_the_old_refusal(self):
        """FR-021: the same rows with no briefed pass refuse with ``MR_OPENED_REFUSAL``."""
        self.verdict("not-ready", "builtin")
        proc = self.append_event(self.STREAM, "mr-opened",
                                 {"url": "https://host.invalid/1"}, rc=GATE)
        self.assertIn("mr-opened in stream 'feature/x' needs, recorded after the last "
                      "task-done, either the newest review-verdict", proc.stderr)
        # #173 (FR-014): the recorder reads the first option's name word for word.
        self.assertIn("ask one confirming question with the header `Publish` and `Publish` as "
                      "the first option.", proc.stderr)
        self.assertNotIn("briefed security pass", proc.stderr)
        self.go()
        self.assertAccepted()


class TestGateMrOpenedReadsTheEndsOfAGo(JournalTestCase):
    """T022 (#106, FR-028; ADR 0023 B12, B14, B15): `mr-opened` reads every row that ends a
    go. Its refusal names the ended go and the row."""

    STREAM = "feature/x"
    HEAD = ("mr-opened in stream 'feature/x' needs, recorded after the last task-done, "
            "either the newest review-verdict")
    IN_FORCE = "The go must be in force"

    def setUp(self):
        super().setUp()
        self.init_db()
        for row in (("flow-started", {"request": "x"}), ("task-done", {"task_id": "T001"})):
            self.raw(*row)
        self.publish_go()

    def raw(self, etype, data=None, actor="orchestrator@A"):
        return insert_legacy_row(self.db, self.STREAM, etype, data or {}, actor)

    def publish_go(self):
        return self.raw("gate-decision", {
            "gate": "publish", "question": "q", "decision": "publish", "mode": "ask",
            "raised_by": "user", "source": "dialog"}, "user")

    def assertRefused(self):
        before = len(self.events(self.STREAM))
        for force in ((), ("--force", "--force-reason", "x")):
            with self.subTest(force=bool(force)):
                proc = self.append_event(self.STREAM, "mr-opened",
                                         {"url": "https://host.invalid/1"}, *force, rc=GATE)
                self.assertIn(self.HEAD, proc.stderr)
                self.assertIn("--force does not waive this", proc.stderr)
                self.assertEqual(len(self.events(self.STREAM)), before)
        return proc.stderr

    def assertAccepted(self):
        self.append_event(self.STREAM, "mr-opened", {"url": "https://host.invalid/1"})
        self.assertEqual(self.events(self.STREAM)[-1]["type"], "mr-opened")

    def ready(self):
        self.raw("verify-run", {"commands": [{"cmd": "make test", "exit": 0}],
                                "outcome": "pass"})
        self.append_event(self.STREAM, "review-verdict", {"verdict": "ready"})

    def test_a_go_that_ended_with_its_stream_is_refused_and_named(self):
        for end in ("flow-suspended", "flow-completed", "flow-abandoned", "flow-started"):
            with self.subTest(end=end):
                go = self.publish_go()
                seq = self.raw(end)
                self.raw("phase-entered", {"phase": "implement"})
                self.assertIn(
                    f"the user's publish go (seq {go}) ended at seq {seq} ({end}). "
                    + self.IN_FORCE, self.assertRefused())

    def test_a_go_that_ended_at_a_no_is_refused_and_named(self):
        for gate in ("commit", "publish"):
            with self.subTest(gate=gate):
                go = self.publish_go()
                request = self.raw("go-requested", {"gate": gate, "question": "q"})
                seq = self.raw("reply-witnessed", {
                    "request": request, "gate": gate, "via": "prompt", "session": "A",
                }, "hook")
                self.assertIn(
                    f"the user's publish go (seq {go}) ended at seq {seq} (a reply to the "
                    f"{gate} question that was no go). " + self.IN_FORCE,
                    self.assertRefused())

    def test_a_ready_verdict_opens_it_after_the_go_has_ended(self):
        self.raw("flow-suspended")
        self.raw("phase-entered", {"phase": "implement"})
        self.assertRefused()
        self.ready()
        self.assertAccepted()

    def test_pin_a_go_that_ended_at_a_task_done_keeps_the_text(self):
        self.raw("task-done", {"task_id": "T002"})
        self.assertNotIn(self.IN_FORCE, self.assertRefused())
        self.raw("flow-suspended")
        self.assertNotIn(self.IN_FORCE, self.assertRefused())

    def test_pin_a_task_done_after_the_end_keeps_the_text(self):
        self.raw("flow-suspended")
        self.raw("task-done", {"task_id": "T002"})
        refusal = self.assertRefused()
        self.assertNotIn(self.IN_FORCE, refusal)
        self.assertNotIn("ended at", refusal)

    def test_pin_an_mr_opened_ends_no_go(self):
        self.assertAccepted()
        self.assertAccepted()

    def test_pin_a_commit_go_opens_no_mr(self):
        self.raw("task-done", {"task_id": "T002"})
        self.raw("gate-decision", {
            "gate": "commit", "question": "q", "decision": "commit", "mode": "ask",
            "raised_by": "user", "source": "dialog", "scope": "build"}, "user")
        self.assertRefused()


class TestGateMisc(JournalTestCase):
    def setUp(self):
        super().setUp()
        self.init_db()

    def test_unknown_event_type_is_refused(self):
        """An unlisted type is inert — no gate or report would ever read it."""
        proc = self.append_event(
            "feature/x", "totally-new-thing", {"whatever": True}, rc=GATE
        )
        self.assertIn("vocabulary", proc.stderr)
        self.assertEqual(self.events(), [])

    def test_a_new_type_can_be_minted_deliberately(self):
        self.append_event(
            "feature/x", "totally-new-thing", {"whatever": True}, "--new-type", rc=OK
        )
        event = self.events()[0]
        self.assertEqual(event["type"], "totally-new-thing")
        self.assertTrue(event["data"]["new_type"], "extensions must be visible as such")

    def test_force_does_not_waive_the_vocabulary(self):
        """--force skips gate preconditions; it does not make an inert event readable."""
        self.append_event("feature/x", "decisionn", None, "--force", rc=GATE)
        self.assertEqual(self.events(), [])

    def test_a_near_miss_names_the_canonical_type(self):
        proc = self.append_event("feature/x", "decision", None, rc=GATE)
        self.assertIn("gate-decision", proc.stderr)

    def test_a_semantic_miss_still_points_at_the_vocabulary(self):
        """`workspace-ready` shares no substring with `flow-started` — the real case
        that string-similarity matching alone would have missed."""
        proc = self.append_event("feature/x", "workspace-ready", None, rc=GATE)
        self.assertIn("vocab", proc.stderr)

    def test_force_writes_despite_violation_and_stamps_audit(self):
        proc = self.append(
            "--stream", "feature/x", "--type", "task-done",
            "--data", json.dumps({"task_id": "T001"}),
            "--force", "--force-reason", "hotfix, verify ran offline",
            rc=OK,
        )
        self.assertIn("seq", proc.stdout.lower())
        data = self.events("feature/x")[-1]["data"]
        self.assertTrue(data["forced"])
        self.assertEqual(data["force_reason"], "hotfix, verify ran offline")
        self.assertEqual(data["task_id"], "T001")

    def test_force_without_reason_stamps_null(self):
        self.append(
            "--stream", "feature/x", "--type", "task-done",
            "--data", json.dumps({"task_id": "T001"}), "--force", rc=OK,
        )
        data = self.events("feature/x")[-1]["data"]
        self.assertTrue(data["forced"])
        self.assertIsNone(data["force_reason"])

    def test_force_does_not_bypass_expect(self):
        self.append_event("feature/x", "flow-suspended")
        self.append(
            "--stream", "feature/x", "--type", "task-done",
            "--data", json.dumps({"task_id": "T001"}),
            "--force", "--expect", "0", rc=CONFLICT,
        )
        self.assertEqual(len(self.events("feature/x")), 1)

    def test_force_reason_without_force_is_usage_error(self):
        self.append(
            "--stream", "feature/x", "--type", "flow-suspended",
            "--force-reason", "because", rc=USAGE,
        )
        self.assertEqual(self.events(), [])


class TestClarifyConfirmRecordingForms(JournalTestCase):
    """#24 FR-010 / SC-004: the journal accepts the three forms clarify records a confirm
    batch with: kept and changed as the user's, a dismissed dialog as the
    orchestrator's. A pin of today's behaviour: no new event type, no new shape."""

    def setUp(self):
        super().setUp()
        self.init_db()

    def test_kept_changed_and_dismissed_are_accepted(self):
        q = "Is the fee its own posting?"
        self.append_event("feature/x", "gate-decision", {
            "gate": "clarify", "question": q, "decision": "kept: yes, a fee posting",
            "mode": "ask", "raised_by": "orchestrator"}, "--actor", "user")
        self.append_event("feature/x", "gate-decision", {
            "gate": "clarify", "question": "Does the notice show the fee?",
            "decision": "yes, as its own line", "mode": "ask", "raised_by": "user"},
            "--actor", "user")
        self.append_event("feature/x", "gate-decision", {
            "gate": "clarify", "question": "confirm batch",
            "decision": "dismissed: 2 items unconfirmed", "mode": "executive",
            "raised_by": "orchestrator"})
        events = [e for e in self.events("feature/x") if e["type"] == "gate-decision"]
        self.assertEqual(len(events), 3)
        self.assertEqual([e["data"]["mode"] for e in events], ["ask", "ask", "executive"])
        self.assertEqual([e["data"]["raised_by"] for e in events],
                         ["orchestrator", "user", "orchestrator"])
        self.assertEqual([e["actor"].split("@")[0] for e in events],
                         ["user", "user", "orchestrator"])



class TestPinTaskDoneRefusal(JournalTestCase):
    """#26 T002: the task-done refusal as 0.35.0 prints it. A project with no `ui.globs`
    keeps it word for word."""

    def setUp(self):
        super().setUp()
        self.init_db()

    def test_the_refusal_text_of_a_task_done_with_no_verify_run(self):
        self.append_event("feature/x", "flow-started", {"request": "r"})
        proc = self.append_event("feature/x", "task-done", {"task_id": "T001"}, rc=GATE)
        self.assertEqual(proc.stdout, "")
        self.assertEqual(
            proc.stderr,
            "gate violation: task-done T001: no prior verify-run with outcome=pass in "
            "stream 'feature/x' names it in data.task_ids\n",
        )



UI_WORKLOG = """# Worklog: demo

# Build Plan

- [ ] T001 — the core — file(s): `lib/core.py` — done when: it runs
- [ ] T004 — the form — file(s): `web/form.html` — done when: it shows
"""


class TestGateUiTaskDone(JournalTestCase):
    """#26 T013 (ADR 0031): with `ui.globs` set, `task-done` of a UI task needs a
    registered screenshot newer than the stream's design-committed at every set width,
    or a `screens-waived` deviation that names it; `design-committed` needs each task
    line's paths; a project with no globs sees no change."""

    S = "feat/7-ui"
    WORKLOG = "docs/prd/demo.worklog.md"

    def setUp(self):
        super().setUp()
        self.config = self.root / "config"
        self.config.mkdir()
        self.settings({"globs": ["web/*"]})
        self.write(self.WORKLOG, UI_WORKLOG)
        (self.root / "shots").mkdir()
        self.init_db()
        self.append_event(self.S, "flow-started", {"request": "r"})
        self.append_event(self.S, "design-committed", {"worklog": self.WORKLOG})
        self.append_event(self.S, "verify-run",
                          {"commands": [{"cmd": "make test", "exit": 0}],
                           "outcome": "pass", "task_ids": ["T001", "T004"]})

    def settings(self, ui):
        data = {} if ui is None else {"ui": ui}
        self.write(".claude/shipgate.json", json.dumps(data))

    def env(self, root=True):
        env = {k: v for k, v in os.environ.items() if k != SESSION_ENV}
        env["CLAUDE_CONFIG_DIR"] = str(self.config)
        if not root:
            env.pop("CLAUDE_CONFIG_DIR")
            env.pop("HOME", None)
        return env

    def journal(self, *args, cwd=None, rc=None, session_env=None, env=None):
        proc = run_journal(args, cwd=cwd or self.root, env=env or self.env())
        if rc is not None:
            self.assertEqual(proc.returncode, rc,
                             f"args={args!r}\nstdout: {proc.stdout}\nstderr: {proc.stderr}")
        return proc

    def shot(self, name, width):
        path = self.root / "shots" / name
        path.write_bytes(png_bytes(width))
        return path

    def register(self, *files, task="T004"):
        args = []
        for path in files:
            args += ["--file", path]
        self.journal("--db", self.db, "screens", "--stream", self.S, "--task", task,
                     *args, rc=OK)

    def task_done(self, task="T004", rc=OK, env=None):
        return self.journal("--db", self.db, "append", "--stream", self.S,
                            "--type", "task-done", "--data",
                            json.dumps({"task_id": task}), rc=rc, env=env)

    def refusal(self, missing, capture=False, root=True):
        """The refusal as the gate prints it, the commands built here by hand."""
        j = load_journal_module()
        db = Path(os.path.realpath(self.db))
        lines = ["gate violation: task-done T004: T004 is a UI task (a path on its Build "
                 "Plan line matches ui.globs) and "
                 + (f"misses a screenshot newer than its design-committed at {missing}."
                    if root else
                    "there is no evidence root (set CLAUDE_CONFIG_DIR or HOME).")]
        if root:
            lines.append("Take each missing width with the browser tool you have, read "
                         "the files and compare them with the PRD's reference, then "
                         "register them:")
            lines.append("  " + j._journal_command(db, "screens", "--stream=" + self.S,
                                                   "--task", "T004", "--file", "<png>"))
            if capture:
                lines.append("  " + j._journal_command(
                    db, "screens", "--stream=" + self.S, "--task", "T004", "--url",
                    "<url>"))
        lines.append("If no screenshot can be taken, record why (the user reads the "
                     "reason in the publish digest):")
        lines.append("  " + j._suggest(db, self.S, "deviation", {
            "kind": "screens-waived", "task_ids": ["T004"],
            "note": "<why no screenshot can be taken>"}))
        return "\n".join(lines) + "\n"

    def test_refused_with_no_file(self):
        proc = self.task_done(rc=GATE)
        self.assertEqual(proc.stderr, self.refusal("390, 1280"))
        self.assertIn("screens --stream=feat/7-ui --task T004 --file '<png>'", proc.stderr)
        self.assertNotIn("task-done", [e["type"] for e in self.events(self.S)])

    def test_refused_with_one_width_only(self):
        self.register(self.shot("a.png", 780))
        self.assertEqual(self.task_done(rc=GATE).stderr, self.refusal("1280"))

    def test_refused_with_a_file_older_than_the_design(self):
        self.register(self.shot("a.png", 390), self.shot("b.png", 2560))
        design = next(e for e in self.events(self.S) if e["type"] == "design-committed")
        old = datetime.fromisoformat(design["ts"]).timestamp() - 60
        directory = next((self.config / "shipgate" / "evidence").iterdir()) / "feat%2F7-ui"
        os.utime(directory / "T004-1280.png", (old, old))
        self.assertEqual(self.task_done(rc=GATE).stderr, self.refusal("1280"))

    def test_accepted_with_1x_and_2x_files(self):
        self.register(self.shot("a.png", 390), self.shot("b.png", 2560))
        self.task_done()
        self.assertEqual(self.events(self.S)[-1]["type"], "task-done")

    def test_accepted_with_a_screens_waiver(self):
        self.append_event(self.S, "deviation", {
            "kind": "screens-waived", "task_ids": ["T004"],
            "note": "no browser tool in the worker session"})
        self.task_done()

    def test_the_printed_commands_run(self):
        """The register command with a file in place of <png>, and the waiver command
        with a reason in place of its note, each run as printed."""
        self.settings({"globs": ["web/*"], "widths": [390]})
        lines = self.task_done(rc=GATE).stderr.splitlines()
        register = lines[2].strip().replace("'<png>'", str(self.shot("a.png", 1170)))
        proc = subprocess.run(register, shell=True, cwd=str(self.root), env=self.env(),
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, OK, proc.stderr)
        self.task_done()
        self.append_event(self.S, "flow-started", {"request": "again"})
        self.append_event(self.S, "design-committed", {"worklog": self.WORKLOG})
        lines = self.task_done(rc=GATE).stderr.splitlines()
        waiver = lines[-1].strip().replace("<why no screenshot can be taken>",
                                           "no browser in this session")
        proc = subprocess.run(waiver, shell=True, cwd=str(self.root), env=self.env(),
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, OK, proc.stderr)
        self.task_done()

    def test_the_capture_command_shows_when_set(self):
        self.settings({"globs": ["web/*"], "capture": "shot {url} {width} {out}"})
        self.assertEqual(self.task_done(rc=GATE).stderr,
                         self.refusal("390, 1280", capture=True))

    def test_no_evidence_root(self):
        proc = self.task_done(rc=GATE, env=self.env(root=False))
        self.assertEqual(proc.stderr, self.refusal("390, 1280", root=False))

    def test_a_task_that_is_not_ui_passes(self):
        self.task_done("T001")

    def test_a_bad_ui_value_refuses_the_append_and_names_the_key(self):
        """The gates read `ui.*` strictly: a value outside its set refuses task-done of
        any task, and design-committed, with exit 2 and one line that names the file,
        the key, the value and what is allowed. Nothing is appended."""
        path = self.root.resolve() / ".claude" / "shipgate.json"
        before = self.events(self.S)
        cases = (
            ({"globs": "web/*"}, "ui.globs", '"web/*"', "a list of non-empty strings"),
            ({"globs": ["web/*"], "widths": [100]}, "ui.widths", "[100]",
             "a list of at least one integer from 200 to 4000"),
            ({"globs": ["web/*"], "capture": "shot {url} {width}"}, "ui.capture",
             '"shot {url} {width}"', "a command with {url}, {width} and {out} and no "
             "quote, backtick or backslash, or null"),
        )
        for ui, key, value, allowed in cases:
            self.settings(ui)
            line = f"error: {path}: {key} = {value} is not one of: {allowed}\n"
            for task in ("T001", "T004"):
                with self.subTest(key=key, task=task):
                    proc = self.task_done(task, rc=USAGE)
                    self.assertEqual((proc.stdout, proc.stderr), ("", line))
        self.settings({"globs": "web/*"})
        proc = self.append_event(self.S, "design-committed", {"worklog": self.WORKLOG},
                                 rc=USAGE)
        self.assertEqual(proc.stderr, f"error: {path}: ui.globs = \"web/*\" is not one "
                                      "of: a list of non-empty strings\n")
        self.assertEqual(self.events(self.S), before)

    def test_a_stream_name_that_names_no_directory(self):
        """No evidence directory can exist for a stream whose encoded name is longer
        than a file name, so the refusal prints no register command, only the
        waiver."""
        stream = "feature/" + chr(0xE9) * 50
        self.assertIsNone(load_journal_module().stream_dir_name(stream))
        self.append_event(stream, "flow-started", {"request": "r"})
        self.append_event(stream, "design-committed", {"worklog": self.WORKLOG})
        self.append_event(stream, "verify-run",
                          {"commands": [{"cmd": "make test", "exit": 0}],
                           "outcome": "pass", "task_ids": ["T004"]})
        proc = self.journal("--db", self.db, "append", "--stream", stream,
                            "--type", "task-done", "--data",
                            json.dumps({"task_id": "T004"}), rc=GATE)
        j = load_journal_module()
        self.assertEqual(proc.stderr.splitlines(), [
            "gate violation: task-done T004: T004 is a UI task (a path on its Build Plan "
            "line matches ui.globs) and no evidence directory can exist for this stream "
            "(the stream name cannot name one).",
            "If no screenshot can be taken, record why (the user reads the reason in the "
            "publish digest):",
            "  " + j._suggest(Path(os.path.realpath(self.db)), stream, "deviation", {
                "kind": "screens-waived", "task_ids": ["T004"],
                "note": "<why no screenshot can be taken>"}),
        ])

    def test_a_journal_with_no_file_names_no_directory(self):
        import sqlite3
        from unittest import mock
        gates = load_journal_module()._package.gates
        conn = sqlite3.connect(":memory:")
        self.addCleanup(conn.close)
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.config)}):
            text = gates._screens_refusal(conn, self.S, "T004", [390], False)
        self.assertEqual(text.splitlines(), [
            "task-done T004: T004 is a UI task (a path on its Build Plan line matches "
            "ui.globs) and no evidence directory can exist for this stream (the journal "
            "has no file).",
            "If no screenshot can be taken, record why (the user reads the reason in the "
            "publish digest):",
            "  " + gates.NO_COMMAND,
        ])

    def test_force_skips_it(self):
        self.journal("--db", self.db, "append", "--stream", self.S, "--type", "task-done",
                     "--data", json.dumps({"task_id": "T004"}), "--force",
                     "--force-reason", "the screen is checked by hand", rc=OK)

    def test_no_globs_keeps_the_pinned_refusal_and_asks_for_no_screen(self):
        self.settings(None)
        self.task_done()
        proc = self.journal("--db", self.db, "append", "--stream", "feat/8-x",
                            "--type", "task-done", "--data",
                            json.dumps({"task_id": "T001"}), rc=GATE)
        self.assertEqual(
            proc.stderr,
            "gate violation: task-done T001: no prior verify-run with outcome=pass in "
            "stream 'feat/8-x' names it in data.task_ids\n")

    def test_a_screens_waiver_needs_tasks_and_a_reason(self):
        for data, part in (
            ({"kind": "screens-waived", "task_ids": [], "note": "a reason"},
             "a screens-waived deviation names the tasks it waives: data.task_ids is a "
             "non-empty list of task ids"),
            ({"kind": "screens-waived", "note": "a reason"},
             "a screens-waived deviation names the tasks it waives"),
            ({"kind": "screens-waived", "task_ids": ["T004"],
              "note": "<why no screenshot can be taken>"},
             "a screens-waived deviation says why: write the reason in data.note, in "
             "place of an empty note or a <...> placeholder"),
            ({"kind": "screens-waived", "task_ids": ["T004"], "note": " "},
             "a screens-waived deviation says why"),
        ):
            for force in ((), ("--force",)):
                with self.subTest(data=data, force=force):
                    proc = self.append_event(self.S, "deviation", data, *force, rc=GATE)
                    self.assertIn(part, proc.stderr)
        self.task_done(rc=GATE)

    def test_the_gate_waived_text_stays(self):
        proc = self.append_event(self.S, "deviation", {"kind": "gate-waived",
                                                      "task_ids": [], "note": "n"},
                                 rc=GATE)
        self.assertEqual(proc.stderr, "gate violation: a gate-waived deviation names the "
                                      "tasks it waives: data.task_ids is a non-empty list "
                                      "of task ids\n")

    # -- design-committed ------------------------------------------------

    def test_design_committed_refuses_a_line_with_no_paths(self):
        self.write(self.WORKLOG, UI_WORKLOG.replace(
            "- [ ] T001 — the core — file(s): `lib/core.py` — done when: it runs",
            "- [ ] T001 — the core — done when: it runs\n"
            "- [ ] T002 — the docs — file(s): the README — done when: read"))
        proc = self.append_event(self.S, "design-committed", {"worklog": self.WORKLOG},
                                 rc=GATE)
        self.assertEqual(proc.stderr, (
            "gate violation: design-committed: the Build Plan names each task's paths "
            "when ui.globs is set:\n"
            f"{self.WORKLOG}:5: T001 no file(s): part\n"
            f"{self.WORKLOG}:6: T002 file(s): names no path in backticks and is not none\n"))

    def test_design_committed_lists_ten_and_counts_the_rest(self):
        lines = "\n".join(f"- [ ] T{n:03d} — task {n}" for n in range(1, 14))
        self.write(self.WORKLOG, f"# Build Plan\n\n{lines}\n")
        proc = self.append_event(self.S, "design-committed", {"worklog": self.WORKLOG},
                                 rc=GATE)
        shown = proc.stderr.splitlines()
        self.assertEqual(len(shown), 12)
        self.assertEqual(shown[-2], f"{self.WORKLOG}:12: T010 no file(s): part")
        self.assertEqual(shown[-1], "and 3 more")

    def test_design_committed_accepts_file_s_none(self):
        self.write(self.WORKLOG, UI_WORKLOG + "- [ ] T005 — the release — file(s): none\n")
        self.append_event(self.S, "design-committed", {"worklog": self.WORKLOG})

    def test_design_committed_warns_and_passes_on_an_unreadable_worklog(self):
        proc = self.append_event(self.S, "design-committed",
                                 {"worklog": "docs/prd/gone.worklog.md"})
        self.assertEqual(proc.stderr,
                         f"warning: design-committed: {self.root.resolve()}/docs/prd/"
                         "gone.worklog.md cannot be read, so no task is UI\n")

    def test_a_worklog_ref_with_a_nul_byte_reads_as_unreadable(self):
        """A ref that no file can have (a NUL byte) is a worklog that cannot be read:
        design-committed warns and passes, and then no task is UI."""
        ref = "docs/prd/a" + chr(0) + ".md"
        proc = self.append_event(self.S, "design-committed", {"worklog": ref}, rc=OK)
        self.assertIn("cannot be read, so no task is UI", proc.stderr)
        self.task_done("T004", rc=OK)
        listed = self.journal("--db", self.db, "screens", "--stream", self.S, "--list",
                              rc=OK)
        self.assertIn("no UI task:", listed.stdout)
        self.assertIn("cannot be read", listed.stdout)

    def test_design_committed_refuses_a_task_id_that_is_not_ascii_digits(self):
        """`screens --task` takes T and ASCII digits only, so a Build Plan id with other
        digits names a UI task no file can ever be registered for."""
        task = "T" + chr(0x0663)
        self.write(self.WORKLOG, UI_WORKLOG
                   + f"- [ ] {task} — a screen — file(s): `web/x.html`\n"
                   + f"- [ ] **{task}9** — notes\n")
        proc = self.append_event(self.S, "design-committed", {"worklog": self.WORKLOG},
                                 rc=GATE)
        self.assertEqual(proc.stderr, (
            "gate violation: design-committed: the Build Plan names each task's paths "
            "when ui.globs is set:\n"
            f"{self.WORKLOG}:7: {task} is not T and ASCII digits\n"
            f"{self.WORKLOG}:8: {task}9 is not T and ASCII digits\n"
            f"{self.WORKLOG}:8: {task}9 no file(s): part\n"))
        self.settings(None)
        self.append_event(self.S, "design-committed", {"worklog": self.WORKLOG})

    def test_design_committed_with_no_globs_reads_no_paths(self):
        self.settings(None)
        self.write(self.WORKLOG, "# Build Plan\n\n- [ ] T001 — no paths here\n")
        proc = self.append_event(self.S, "design-committed", {"worklog": self.WORKLOG})
        self.assertEqual(proc.stderr, "")


# ---------------------------------------------------------------------------
# #27 T021: the journal records what it saw (ADR 0033, SC-004)
# ---------------------------------------------------------------------------

TESTS = "python3 -m unittest discover -s tests"
# The causes the notice names (ADR 0033, amended by #81).
# #104: the plainer words for what "this exact command" is.
NO_RUN = ("no foreground Bash call in this session's log has exactly this text; run the "
          "command alone in one call, with no pipe and no chained command, and cite that "
          "call as typed; a call past the Bash time limit moves to the background and is "
          "never seen")
NO_SESSION = ("this shell has no valid CLAUDE_CODE_SESSION_ID, so no run can be tied to "
              "a session")


class TestVerifyRunObservation(JournalTestCase):
    """At append the journal looks each command up in the session's run log and stores
    `observed` and maybe `contradicted`, whatever the caller sent. A row that is not
    observed is stored, not refused, with one notice per command after the `appended`
    line; the exit code does not change, and no gate reads the marks."""

    S = "session-1"

    def setUp(self):
        super().setUp()
        # The run log lives under HOME (#81). CLAUDE_CONFIG_DIR names another directory,
        # as a shell profile may set it in the Bash shell, and the journal ignores it.
        self.home = self.root / "home"
        self.runs = self.home / ".claude" / "shipgate" / "runs"
        self.init_db()

    def env(self, session=S):
        env = {k: v for k, v in os.environ.items() if k != SESSION_ENV}
        env["HOME"], env["CLAUDE_CONFIG_DIR"] = str(self.home), str(self.root / "shell")
        if session:
            env[SESSION_ENV] = session
        return env

    def run_j(self, *args, rc=OK, session=S, stdin=None):
        proc = subprocess.run(
            [sys.executable, str(JOURNAL), "--db", str(self.db), *map(str, args)],
            cwd=str(self.root), env=self.env(session), input=stdin,
            capture_output=True, text=True)
        self.assertEqual(proc.returncode, rc, proc.stdout + proc.stderr)
        return proc

    def verify(self, data, *args, rc=OK, session=S):
        return self.run_j("append", "--stream", "feature/x", "--type", "verify-run",
                          "--data", json.dumps(data), *args, rc=rc, session=session)

    def ran(self, tool_use, command, code, session=S):
        self.runs.mkdir(parents=True, exist_ok=True)
        with open(self.runs / (session + ".jsonl"), "a", encoding="utf-8") as log:
            log.write(json.dumps(start(tool_use, command)) + "\n")
            log.write(json.dumps(end(tool_use, code)) + "\n")

    def stored(self):
        return self.events("feature/x")[-1]["data"]

    def lines(self, proc):
        return proc.stdout.splitlines()

    def no_log(self):
        """The cause when the session has no log: the root as `runs_root()` gives it."""
        return f"no run log for this session under {self.runs}"

    def test_an_observed_command_is_stored_observed(self):
        self.ran("a", TESTS, 0)
        proc = self.verify({"commands": [{"cmd": TESTS, "exit": 0}], "task_ids": ["T001"]})
        self.assertEqual(len(self.lines(proc)), 1)
        self.assertTrue(self.lines(proc)[0].startswith("appended verify-run to feature/x"))
        data = self.stored()
        self.assertIs(data["observed"], True)
        self.assertNotIn("contradicted", data)
        self.assertEqual(data["outcome"], "pass")

    def test_a_command_with_no_run_is_stored_not_observed_with_a_notice(self):
        self.ran("a", TESTS, 0)
        proc = self.verify({"commands": [{"cmd": TESTS, "exit": 0},
                                         {"cmd": "make lint", "exit": 0}],
                            "task_ids": ["T001"]})
        self.assertEqual(self.lines(proc)[1:],
                         [f"not observed: `make lint` — {NO_RUN}"])
        self.assertIs(self.stored()["observed"], False)
        self.assertNotIn("contradicted", self.stored())

    def test_a_contradicted_pass_is_stored_and_still_satisfies_task_done(self):
        """FR-010: stored, marked and counted, never refused; no gate reads the mark
        until the December review."""
        self.ran("a", TESTS, 0)
        self.ran("b", TESTS, 1)
        proc = self.verify({"commands": [{"cmd": TESTS, "exit": 0}], "task_ids": ["T001"]})
        self.assertEqual(self.lines(proc)[1:], [
            f"not observed: `{TESTS}` — its newest run in this session exited 1, not 0 "
            "(stored as contradicted)"])
        data = self.stored()
        self.assertIs(data["observed"], False)
        self.assertIs(data["contradicted"], True)
        self.assertEqual(data["outcome"], "pass")
        self.run_j("append", "--stream", "feature/x", "--type", "task-done",
                   "--data", json.dumps({"task_id": "T001"}))

    def test_the_callers_marks_never_survive(self):
        self.verify({"commands": [{"cmd": TESTS, "exit": 0}], "task_ids": ["T001"],
                     "observed": True, "contradicted": True})
        data = self.stored()
        self.assertIs(data["observed"], False)
        self.assertNotIn("contradicted", data)
        self.ran("a", TESTS, 0)
        self.verify({"commands": [{"cmd": TESTS, "exit": 0}], "task_ids": ["T001"],
                     "observed": "no"})
        self.assertIs(self.stored()["observed"], True)

    def test_an_empty_list_with_an_outcome_is_stored_not_observed(self):
        proc = self.verify({"commands": [], "outcome": "pass",
                            "scope": "the page checked by hand", "task_ids": ["T001"]})
        self.assertEqual(len(self.lines(proc)), 1)
        self.assertIs(self.stored()["observed"], False)
        self.assertNotIn("contradicted", self.stored())

    def test_no_session_id_is_not_observed(self):
        self.ran("a", TESTS, 0)
        proc = self.verify({"commands": [{"cmd": TESTS, "exit": 0}], "task_ids": ["T001"]},
                           session=None)
        self.assertEqual(self.lines(proc)[1:], [f"not observed: `{TESTS}` — {NO_SESSION}"])
        self.assertIs(self.stored()["observed"], False)

    def test_another_sessions_run_is_not_observed(self):
        self.ran("a", TESTS, 0, session="session-2")
        proc = self.verify({"commands": [{"cmd": TESTS, "exit": 0}], "task_ids": ["T001"]})
        self.assertEqual(self.lines(proc)[1:], [f"not observed: `{TESTS}` — {self.no_log()}"])
        self.assertIs(self.stored()["observed"], False)

    def test_no_absolute_home_names_no_root(self):
        """#81: the runs root is `$HOME/.claude/shipgate/runs`; with no absolute HOME the
        notice says there is no root, and the config directory never stands in."""
        self.ran("a", TESTS, 0)
        proc = subprocess.run(
            [sys.executable, str(JOURNAL), "--db", str(self.db), "append", "--stream",
             "feature/x", "--type", "verify-run", "--data",
             json.dumps({"commands": [{"cmd": TESTS, "exit": 0}], "task_ids": ["T001"]})],
            cwd=str(self.root), env=dict(self.env(), HOME="relative/home",
                                         CLAUDE_CONFIG_DIR=str(self.home / ".claude")),
            capture_output=True, text=True)
        self.assertEqual(proc.returncode, OK, proc.stdout + proc.stderr)
        self.assertEqual(self.lines(proc)[1:], [
            f"not observed: `{TESTS}` — no run log for this session: HOME is unset or "
            "not an absolute path"])
        self.assertIs(self.stored()["observed"], False)

    def test_a_forced_row_is_checked_the_same_way(self):
        self.ran("a", TESTS, 1)
        self.verify({"commands": [{"cmd": TESTS, "exit": 0}], "task_ids": ["T001"]},
                    "--force", "--force-reason", "a test of the force path")
        data = self.stored()
        self.assertIs(data["observed"], False)
        self.assertIs(data["contradicted"], True)
        self.assertIs(data["forced"], True)

    def test_the_command_in_a_notice_is_one_line_of_at_most_60_characters(self):
        long = "python3 -m unittest discover -s shipgate/tests -p test_journal_runs.py"
        odd = "printf 'a\\n'\n  && echo \x1b[31m done"
        proc = self.verify({"commands": [{"cmd": long, "exit": 0},
                                         {"cmd": odd, "exit": 0}], "task_ids": ["T001"]})
        notices = self.lines(proc)[1:]
        self.assertEqual(notices, [
            f"not observed: `{long[:59]}…` — {self.no_log()}",
            f"not observed: `printf 'a\\n' && echo ?[31m done` — {self.no_log()}",
        ])

    def test_a_batch_prints_each_rows_notices_after_its_line(self):
        self.ran("a", TESTS, 0)
        batch = "\n".join(json.dumps({"type": "verify-run", "data": data}) for data in (
            {"commands": [{"cmd": "make lint", "exit": 0}], "task_ids": ["T001"]},
            {"commands": [{"cmd": TESTS, "exit": 0}], "task_ids": ["T001"]},
            {"commands": [{"cmd": "make docs", "exit": 2}], "task_ids": ["T002"]},
        )) + "\n"
        proc = self.run_j("append", "--stream", "feature/x", "--batch", stdin=batch)
        lines = self.lines(proc)
        self.assertEqual(len(lines), 5, lines)
        self.assertTrue(lines[0].startswith("appended verify-run to feature/x: seq 2"))
        self.assertEqual(lines[1], f"not observed: `make lint` — {NO_RUN}")
        self.assertTrue(lines[2].startswith("appended verify-run to feature/x: seq 3"))
        self.assertTrue(lines[3].startswith("appended verify-run to feature/x: seq 4"))
        self.assertEqual(lines[4], f"not observed: `make docs` — {NO_RUN}")
        self.assertEqual([e["data"]["observed"] for e in self.events("feature/x")[1:]],
                         [False, True, False])

    def test_json_carries_the_notices(self):
        proc = self.verify({"commands": [{"cmd": "make lint", "exit": 0}],
                            "task_ids": ["T001"]}, "--json")
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["notices"], [f"not observed: `make lint` — {self.no_log()}"])
        self.ran("a", TESTS, 0)
        proc = self.verify({"commands": [{"cmd": TESTS, "exit": 0}], "task_ids": ["T001"]},
                           "--json")
        self.assertEqual(json.loads(proc.stdout)["notices"], [])

    def test_the_cap_measures_the_callers_payload_as_before(self):
        """The journal's own keys come after the cap check, as `recorded_by` does: a
        payload of exactly 1,024 bytes lands, one byte more is refused."""
        def payload(size):
            data = {"commands": [{"cmd": "", "exit": 0}], "outcome": "pass",
                    "task_ids": ["T001"]}
            pad = size - len(json.dumps(data, sort_keys=True))
            data["commands"][0]["cmd"] = "x" * pad
            self.assertEqual(len(json.dumps(data, sort_keys=True).encode()), size)
            return data

        self.verify(payload(1024))
        self.assertIs(self.stored()["observed"], False)
        self.assertEqual(self.stored()["unobserved"], "no-log")
        proc = self.verify(payload(1025), rc=GATE)
        self.assertIn("payload is 1025 bytes (cap 1024)", proc.stderr)

    # #104: the row stores why it was not observed (ADR 0033, amended by #104).

    def test_the_row_stores_why_it_was_not_observed(self):
        cmd = {"commands": [{"cmd": TESTS, "exit": 0}], "task_ids": ["T001"]}
        self.verify(cmd, session=None)
        self.assertEqual(self.stored()["unobserved"], "no-session")
        self.ran("a", TESTS, 0, session="session-2")
        self.verify(cmd)
        self.assertEqual(self.stored()["unobserved"], "no-log")
        self.ran("b", "make lint", 0)
        proc = self.verify(cmd)
        self.assertEqual(self.lines(proc)[1:], [f"not observed: `{TESTS}` — {NO_RUN}"])
        data = self.stored()
        self.assertIs(data["observed"], False)
        self.assertEqual(data["unobserved"], "unmatched")
        self.assertNotIn("contradicted", data)

    def test_an_observed_contradicted_or_empty_row_stores_no_cause(self):
        """`contradicted: true` and `commands: []` already state why; a matched row has
        nothing to explain."""
        self.ran("a", TESTS, 0)
        self.ran("b", "make lint", 1)
        self.verify({"commands": [{"cmd": TESTS, "exit": 0}], "task_ids": ["T001"]})
        self.assertNotIn("unobserved", self.stored())
        self.verify({"commands": [{"cmd": "make lint", "exit": 0}], "task_ids": ["T001"]})
        self.assertIs(self.stored()["contradicted"], True)
        self.assertNotIn("unobserved", self.stored())
        self.verify({"commands": [], "outcome": "pass", "scope": "a check by hand",
                     "task_ids": ["T001"]})
        self.assertNotIn("unobserved", self.stored())

    def test_an_unmatched_and_a_contradicted_command_store_both_keys(self):
        self.ran("a", "make lint", 1)
        self.verify({"commands": [{"cmd": "make lint", "exit": 0},
                                  {"cmd": "make docs", "exit": 0}], "task_ids": ["T001"]})
        data = self.stored()
        self.assertEqual((data["observed"], data["contradicted"], data["unobserved"]),
                         (False, True, "unmatched"))

    def test_the_callers_cause_never_survives(self):
        self.ran("a", TESTS, 0)
        self.verify({"commands": [{"cmd": TESTS, "exit": 0}], "task_ids": ["T001"],
                     "unobserved": "no-log"})
        self.assertNotIn("unobserved", self.stored())
        self.verify({"commands": [{"cmd": "make lint", "exit": 0}], "task_ids": ["T001"],
                     "unobserved": "no-session"})
        self.assertEqual(self.stored()["unobserved"], "unmatched")
        self.verify({"commands": [], "outcome": "pass", "scope": "a check by hand",
                     "task_ids": ["T001"], "unobserved": "unmatched"})
        self.assertNotIn("unobserved", self.stored())

    def test_the_owned_key_and_its_values(self):
        """The key the journal owns beside `observed` and `contradicted`, and its values,
        which are the causes `observe` computes."""
        journal = load_journal_module()
        vocab, runs = journal._package.vocab, journal._package.runs
        self.assertEqual(vocab.UNOBSERVED_KEY, "unobserved")
        # One list of the values, in `vocab.py` (review round 1, F1 and F5).
        self.assertEqual(get_args(vocab.UnobservedCause), ("no-session", "no-log", "unmatched"))
        self.assertEqual(get_args(vocab.NoMatchCause), ("no-session", "no-log"))
        self.assertEqual((runs.NO_SESSION, runs.NO_LOG, runs.UNMATCHED),
                         get_args(vocab.UnobservedCause))


# ---------------------------------------------------------------------------
# #138 T012 (ADR 0053, ADR 0054): the lead mark and what a lead stream refuses
# ---------------------------------------------------------------------------

# The two forms of the lead mark.
LEAD_MARKS = {
    "flow-started": {"request": "lead the batch", "kind": "lead"},
    "deviation": {"kind": "lead-stream", "note": "this stream leads the batch"},
}
# One row of each build-evidence type, in `BUILD_EVIDENCE_TYPES` order.
BUILD_EVIDENCE_ROWS = {
    "clarify-passed": {"prd": "docs/prd/demo.md"},
    "design-committed": {"worklog": "docs/prd/demo.worklog.md"},
    "design-queued": {"issue": "#1234", "assumes": "the parser lands"},
    "task-done": {"task_id": "T001"},
    "verify-run": {"commands": [{"cmd": "make test", "exit": 0}], "task_ids": ["T001"]},
    "review-verdict": {"verdict": "not-ready"},
    "review-disposition": {"dispositions": {"src/a.py:1": "fixing"}, "round": 1},
    "mr-opened": {"url": "https://forge.invalid/o/r/pull/7"},
    "capture-done": {"promoted": [], "dropped": []},
    "bug-reproduced": {"expected": "one row", "actual": "two rows"},
    "debug-root-cause": {"cause": "the retry appends twice"},
}
# What a lead stream refuses besides build evidence.
NO_PHASE_OR_GO = {
    "phase-entered": {"phase": "workspace"},
    "go-requested": {"gate": "commit", "question": "commit the lead's notes?"},
}
LEAD_RECORD = {
    "brief-sent": {"stream": "feature/x", "brief": "briefs/x.md", "role": "build"},
    "next-step": {"stream": "feature/x", "waits_for": "user", "note": "the publish go"},
}
MARK_REFUSED = "holds build evidence"
LEAD_REFUSES = "a lead stream has no phase, task or go of its own"
LEAD_ONLY = "only a lead stream takes"


class TestLeadStreamGates(JournalTestCase):
    FORCE = ("--force", "--force-reason", "a test of the force path")

    def setUp(self):
        super().setUp()
        self.init_db()
        self.write("docs/prd/demo.md", "# PRD\n\n- FR-001 all settled\n")

    def test_the_evidence_rows_are_the_build_evidence_types(self):
        self.assertEqual(tuple(BUILD_EVIDENCE_ROWS),
                         load_journal_module().BUILD_EVIDENCE_TYPES)

    def evidence(self, stream, event_type, *args):
        """One build-evidence row through the CLI. A task-done with no verify-run is
        forced; an mr-opened is inserted, because its gate holds under --force too."""
        data = BUILD_EVIDENCE_ROWS[event_type]
        if event_type == "mr-opened":
            insert_legacy_row(self.db, stream, event_type, data, "orchestrator")
        elif event_type == "task-done":
            self.append_event(stream, event_type, data, *self.FORCE)
        else:
            self.append_event(stream, event_type, data)

    def lead(self, form, stream="chore/lead"):
        """A lead stream, marked in FORM: at its open, or by a deviation after a phase."""
        if form == "flow-started":
            self.append_event(stream, "flow-started", LEAD_MARKS["flow-started"])
        else:
            self.append_event(stream, "flow-started", {"request": "audit the harness"})
            self.append_event(stream, "phase-entered", {"phase": "workspace"})
            self.append_event(stream, "deviation", LEAD_MARKS["deviation"])
        return stream

    def last(self, stream):
        return self.events(stream)[-1]

    def test_the_mark_is_refused_on_a_stream_with_build_evidence(self):
        for event_type in BUILD_EVIDENCE_ROWS:
            stream = f"feature/{event_type}"
            self.append_event(stream, "flow-started", {"request": "build it"})
            self.evidence(stream, event_type)
            before = len(self.events(stream))
            for form, mark in LEAD_MARKS.items():
                with self.subTest(event_type=event_type, form=form):
                    proc = self.append_event(stream, form, mark, rc=GATE)
                    self.assertIn(MARK_REFUSED, proc.stderr)
                    self.assertIn(f"({event_type}, seq ", proc.stderr)
                    self.assertIn("ADR 0053", proc.stderr)
            self.assertEqual(len(self.events(stream)), before)

    def test_the_mark_is_taken_on_a_stream_with_only_phases_decisions_and_deviations(self):
        for form, mark in LEAD_MARKS.items():
            with self.subTest(form=form):
                stream = f"chore/{form}"
                self.append_event(stream, "flow-started", {"request": "audit the harness"})
                self.append_event(stream, "phase-entered", {"phase": "workspace"})
                self.append_event(stream, "phase-entered",
                                  {"phase": "explore", "skipped": ["route-and-map"]})
                self.append_event(stream, "gate-decision", {
                    "gate": "scope", "question": "one batch or two?", "decision": "two",
                    "mode": "executive"})
                self.append_event(stream, "deviation",
                                  {"kind": "scope", "note": "the second batch waits"})
                self.append_event(stream, form, mark)
                self.assertEqual(self.last(stream)["type"], form)
                self.assertNotIn("forced", self.last(stream)["data"])

    def test_a_lead_stream_refuses_build_evidence_phases_and_go_requests(self):
        for form in LEAD_MARKS:
            stream = self.lead(form, f"chore/{form}")
            before = len(self.events(stream))
            for event_type, data in {**BUILD_EVIDENCE_ROWS, **NO_PHASE_OR_GO}.items():
                with self.subTest(form=form, event_type=event_type):
                    proc = self.append_event(stream, event_type, data, rc=GATE)
                    self.assertIn(f"{event_type} refused on lead stream", proc.stderr)
                    self.assertIn(LEAD_REFUSES, proc.stderr)
                    self.assertIn("opens a work stream", proc.stderr)
                    self.assertIn("ADR 0053", proc.stderr)
            self.assertEqual(len(self.events(stream)), before)

    def test_a_lead_stream_takes_decisions_deviations_and_the_end_of_a_flow(self):
        stream = self.lead("flow-started")
        self.append_event(stream, "gate-decision", {
            "gate": "design", "question": "accept the child's design?",
            "decision": "accepted", "mode": "executive", "stream": "feature/x"})
        self.append_event(stream, "deviation", {"kind": "scope", "note": "a batch moved"})
        self.append_event(stream, "flow-suspended", {})
        self.append_event(stream, "flow-resumed", {})
        self.append_event(stream, "flow-completed", {"reason": "the batch merged"})

    def test_the_lead_record_is_refused_off_a_lead_stream(self):
        self.append_event("feature/x", "flow-started", {"request": "build it"})
        for stream in ("feature/x", "feature/empty"):
            for event_type, data in LEAD_RECORD.items():
                with self.subTest(stream=stream, event_type=event_type):
                    proc = self.append_event(stream, event_type, data, rc=GATE)
                    self.assertIn(LEAD_ONLY, proc.stderr)
                    self.assertIn("ADR 0054", proc.stderr)
        self.assertEqual(len(self.events("feature/x")), 1)
        self.assertEqual(self.events("feature/empty"), [])

    def test_the_lead_record_is_taken_on_a_lead_stream(self):
        for form in LEAD_MARKS:
            stream = self.lead(form, f"chore/{form}")
            for event_type, data in LEAD_RECORD.items():
                with self.subTest(form=form, event_type=event_type):
                    self.append_event(stream, event_type, data)
                    self.assertEqual(self.last(stream)["data"], data)

    def forced_past(self, stream, event_type, data, words):
        """The append is refused with WORDS, and lands with --force, stamped forced."""
        proc = self.append_event(stream, event_type, data, rc=GATE)
        self.assertIn(words, proc.stderr)
        self.append_event(stream, event_type, data, *self.FORCE)
        row = self.last(stream)
        self.assertEqual(row["type"], event_type)
        self.assertIs(row["data"]["forced"], True)
        self.assertEqual(row["data"]["force_reason"], "a test of the force path")

    def test_force_passes_each_refusal_and_stamps_the_row(self):
        for form, mark in LEAD_MARKS.items():
            with self.subTest(rule="the mark", form=form):
                stream = f"feature/{form}"
                self.append_event(stream, "flow-started", {"request": "build it"})
                self.evidence(stream, "task-done")
                self.forced_past(stream, form, mark, MARK_REFUSED)
        lead = self.lead("flow-started")
        # mr-opened is left out: its own gate holds under --force (ADR 0023 §17).
        for event_type, data in {**BUILD_EVIDENCE_ROWS, **NO_PHASE_OR_GO}.items():
            if event_type == "mr-opened":
                continue
            with self.subTest(rule="the lead stream", event_type=event_type):
                self.forced_past(lead, event_type, data, LEAD_REFUSES)
        self.append_event("feature/x", "flow-started", {"request": "build it"})
        for event_type, data in LEAD_RECORD.items():
            with self.subTest(rule="the lead record", event_type=event_type):
                self.forced_past("feature/x", event_type, data, LEAD_ONLY)

    def test_a_forced_mark_makes_a_lead_stream(self):
        """A forced row counts: after it, the stream takes the lead's record and refuses
        a task."""
        self.append_event("feature/x", "flow-started", {"request": "build it"})
        self.evidence("feature/x", "task-done")
        self.append_event("feature/x", "deviation", LEAD_MARKS["deviation"], *self.FORCE)
        self.append_event("feature/x", "next-step", {"note": "convert the record"})
        proc = self.append_event("feature/x", "task-done", {"task_id": "T002"}, rc=GATE)
        self.assertIn(LEAD_REFUSES, proc.stderr)

    def test_the_waiver_rule_still_runs_on_a_lead_stream(self):
        stream = self.lead("flow-started")
        for args in ((), self.FORCE):
            with self.subTest(args=args):
                proc = self.append_event(stream, "deviation",
                                         {"kind": "gate-waived", "note": "n"}, *args,
                                         rc=GATE)
                self.assertIn("names the tasks it waives", proc.stderr)


class TestStreamKind(JournalTestCase):
    """#138 T013 (ADR 0053): `stream_kind` and the fold of a lead stream."""

    S = "chore/lead"

    def setUp(self):
        super().setUp()
        self.j = load_journal_module()
        self.seq = 0

    def event(self, event_type, data=None, actor="orchestrator@s1"):
        self.seq += 1
        return self.j.Event(self.seq, self.S, self.seq, event_type, data or {},
                            f"2026-12-01T10:{self.seq:02d}:00+00:00", actor)

    def history(self, mark=None):
        """A stream that entered two phases, then took decisions, a publish go and a
        deviation; MARK, when given, is the row that marks it, put after the phases."""
        rows = [
            self.event("flow-started", {"request": "audit the harness"}),
            self.event("phase-entered", {"phase": "workspace"}),
            self.event("phase-entered", {"phase": "explore", "implied": True}),
        ]
        if mark is not None:
            rows.append(mark)
        rows += [
            self.event("gate-decision", {"gate": "scope", "question": "q", "decision": "d",
                                         "mode": "executive"}),
            self.event("gate-decision", {"gate": "publish", "question": "q",
                                         "decision": "publish", "mode": "ask",
                                         "raised_by": "user", "source": "prompt"},
                       actor="user"),
            self.event("deviation", {"kind": "scope", "note": "n"}),
        ]
        return rows

    def test_a_stream_with_no_mark_is_a_work_stream(self):
        self.assertEqual(self.j.stream_kind([]), "work")
        self.assertEqual(self.j.stream_kind(self.history()), "work")
        for data in ({"request": "x", "kind": "work"}, {"request": "x", "kind": " lead"}):
            self.assertEqual(self.j.stream_kind([self.event("flow-started", data)]), "work")
        for kind in ("scope", "lead", None):
            self.assertEqual(self.j.stream_kind(
                [self.event("deviation", {"kind": kind, "note": "n"})]), "work")
        self.assertEqual(self.j.stream_kind(
            [self.event("phase-entered", {"phase": "workspace", "kind": "lead"})]), "work")

    def test_either_mark_makes_a_lead_stream_for_good(self):
        marks = (
            self.event("flow-started", {"request": "x", "kind": "lead"}),
            self.event("deviation", {"kind": "lead-stream", "note": "n"}),
            self.event("deviation", {"kind": " lead-stream ", "note": "an older row"}),
            self.event("deviation", {"kind": "lead-stream", "note": "n", "forced": True}),
        )
        for mark in marks:
            with self.subTest(mark=mark.data):
                events = self.history(mark)
                self.assertEqual(self.j.stream_kind(events), "lead")
                later = [self.event("flow-started", {"request": "again"}),
                         self.event("flow-resumed")]
                self.assertEqual(self.j.stream_kind(events + later), "lead")

    def test_a_lead_stream_folds_with_no_phase_and_keeps_every_other_key(self):
        mark = self.event("deviation", {"kind": "lead-stream", "note": "n"})
        lead = self.history(mark)
        work = [e for e in lead if e is not mark]
        now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
        folded_lead = self.j.fold_stream(lead, now=now)
        folded_work = self.j.fold_stream(work, now=now)
        self.assertEqual((folded_lead["kind"], folded_work["kind"]), ("lead", "work"))
        self.assertEqual(folded_work["phase"], "explore")
        self.assertEqual(
            {key: folded_lead[key] for key in
             ("phase", "phase_entered_at", "implied_phase", "current")},
            dict.fromkeys(("phase", "phase_entered_at", "implied_phase", "current")))
        self.assertEqual(folded_lead["publish"]["kind"], "authorized")
        changed = {"kind", "phase", "phase_entered_at", "implied_phase", "current"}
        for key in set(folded_work) - changed:
            with self.subTest(key=key):
                self.assertEqual(folded_lead[key], folded_work[key])
        self.assertEqual(set(folded_lead), set(folded_work))


if __name__ == "__main__":
    unittest.main(verbosity=2)
