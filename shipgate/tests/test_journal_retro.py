#!/usr/bin/env python3
"""Tests of ``scripts/journal.py retro`` and of the read-only open in ``store.py``
(#35, the PRD ``docs/prd/retro.md``, ADR 0049 and ADR 0050).

The fixtures are journals in temporary directories. Each row is inserted with its own
``ts`` and ``actor``, past every append check, so a test fixes the window a row falls in.
No test reads a journal it did not build.
"""

from __future__ import annotations
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import ast
import json
import os
import sqlite3
import subprocess
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from test_journal import INFRA, JOURNAL, load_journal_module, OK, run_journal, USAGE

J = load_journal_module()
STORE_MODULE = J._package.store
RETRO_SOURCE = JOURNAL.parent / "_journal" / "retro.py"

SINCE, UNTIL = "2026-11-01", "2026-11-10"
WINDOW_ARGS = ("--since", SINCE, "--until", UNTIL)


def init_journal(db: Path) -> None:
    db.parent.mkdir(parents=True, exist_ok=True)
    proc = run_journal(["--db", str(db), "init"])
    if proc.returncode != OK:
        raise AssertionError(proc.stderr)


def insert_rows(db: Path, rows) -> list:
    """Insert (stream, type, data, actor, ts) rows in order, as ``insert_legacy_row``
    does but with the row's own ``ts``. Returns their seqs."""
    conn = sqlite3.connect(str(db))
    seqs = []
    try:
        for stream, etype, data, actor, ts in rows:
            version = conn.execute(
                "SELECT COALESCE(MAX(version), 0) + 1 FROM events WHERE stream = ?",
                (stream,)).fetchone()[0]
            cursor = conn.execute(
                "INSERT INTO events (stream, version, type, data, ts, actor) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (stream, version, etype, json.dumps(data, sort_keys=True), ts, actor))
            seqs.append(cursor.lastrowid)
        conn.commit()
    finally:
        conn.close()
    return seqs


def drop_side_files(db: Path) -> None:
    for suffix in ("-wal", "-shm"):
        side = Path(str(db) + suffix)
        if side.exists():
            side.unlink()


# Every run names its journal with --db and starts outside any project, so no run can
# reach a journal the test did not build.
NEUTRAL_CWD = tempfile.gettempdir()


def retro(db, *args):
    return run_journal(["--db", str(db), "retro", *args], cwd=NEUTRAL_CWD)


def kinds(**counts):
    out = dict.fromkeys(J.DEVIATION_KINDS, 0)
    out.update({k.replace("_", "-"): v for k, v in counts.items()})
    return out


def causes(**counts):
    out = {"no-session": 0, "no-log": 0, "unmatched": 0}
    out.update({k.replace("_", "-"): v for k, v in counts.items()})
    return out


# --------------------------------------------------------------------------
# The fixture of T004: one journal, rows in both windows and after the window's end
# --------------------------------------------------------------------------

A, B, C, D = "feature/a", "feature/b", "feature/c", "feature/d"
ORCH1, ORCH2, WORKER, USER = "orchestrator@s1", "orchestrator@s2", "worker@w1", "user@alice"


def _ts(day: str, clock: str = "09:00:00") -> str:
    return f"{day}T{clock}+00:00"


def _decision(gate, raised_by="user", decision="d", source=None):
    data = {"gate": gate, "question": "q", "decision": decision, "mode": "ask",
            "raised_by": raised_by}
    if source:
        data["source"] = source
    return data


def _go(gate):
    return _decision(gate, decision=gate, source="dialog")


def _verdict(verdict, **extra):
    return dict({"verdict": verdict}, **extra)


BUILTIN = {"security_review": {"kind": "builtin", "ref": "abc"}}
BRIEFED = {"security_review": {"kind": "briefed"}}

FIXTURE_ROWS = [
    # The previous window: 2026-10-22 to 2026-10-31.
    (A, "flow-started", {"request": "#1"}, ORCH1, _ts("2026-10-25", "10:00:00")),
    (A, "phase-entered", {"phase": "implement"}, ORCH1, _ts("2026-10-25", "11:00:00")),
    (A, "deviation", {"kind": "scope", "note": "n"}, ORCH1, _ts("2026-10-25", "12:00:00")),
    (A, "gate-decision", _decision("q-early"), ORCH1, _ts("2026-10-26", "09:00:00")),
    (A, "verify-run", {"outcome": "pass", "observed": True}, ORCH1,
     _ts("2026-10-26", "10:00:00")),
    (A, "review-verdict", _verdict("ready"), ORCH1, _ts("2026-10-26", "11:00:00")),
    (D, "flow-started", {"request": "#4"}, ORCH2, _ts("2026-10-23", "08:00:00")),
    ("shipgate", "gate-blocked", {"session": "s9", "findings": 1}, "hook",
     _ts("2026-10-28", "00:00:00")),
    # The window: 2026-11-01 to 2026-11-10. Stream A: gos and decisions.
    (A, "go-requested", {"gate": "commit", "question": "q"},
     ORCH1, _ts("2026-11-02", "09:00:00")),
    (A, "gate-decision", _go("commit"), USER, _ts("2026-11-02", "10:00:00")),
    (A, "task-done", {"task_id": "T001"}, ORCH1, _ts("2026-11-02", "11:00:00")),
    (A, "go-requested", {"gate": "commit", "question": "q"},
     ORCH1, _ts("2026-11-03", "09:00:00")),
    (A, "gate-decision", _go("commit"), USER, _ts("2026-11-03", "10:00:00")),
    (A, "gate-decision", _go("commit"), USER, _ts("2026-11-03", "11:00:00")),
    # A go's payload by an actor that is not the user: no go, but a user decision.
    (A, "gate-decision", _go("publish"), ORCH1, _ts("2026-11-03", "12:00:00")),
    (A, "go-requested", {"gate": "publish", "question": "q"}, ORCH1,
     _ts("2026-11-03", "13:00:00")),
    (A, "gate-decision", _go("publish"), USER, _ts("2026-11-03", "14:00:00")),
    (A, "gate-decision", _decision("spend", raised_by="orchestrator"), USER,
     _ts("2026-11-04", "09:00:00")),
    (A, "gate-decision", _decision("close-out"), ORCH1, _ts("2026-11-04", "10:00:00")),
    (A, "gate-decision",
     dict(_decision("review-cap", raised_by="orchestrator"), mode="auto"),
     ORCH1, _ts("2026-11-04", "11:00:00")),
    (A, "gate-decision", _decision("q-late"), ORCH1, _ts("2026-11-04", "12:00:00")),
    # Stream A: deviations.
    (A, "deviation", {"kind": " plan-change ", "note": "n"},
     ORCH1, _ts("2026-11-05", "09:00:00")),
    (A, "deviation", {"kind": "custom-x", "note": "n"},
     ORCH1, _ts("2026-11-05", "09:01:00")),
    (A, "deviation", {"kind": "custom-x", "note": "n"},
     ORCH1, _ts("2026-11-05", "09:02:00")),
    (A, "deviation", {"kind": "custom-y", "note": "n"},
     ORCH1, _ts("2026-11-05", "09:03:00")),
    (A, "deviation", {"note": "n"}, ORCH1, _ts("2026-11-05", "09:04:00")),
    (A, "deviation", {"kind": "   ", "note": "n"}, ORCH1, _ts("2026-11-05", "09:05:00")),
    (A, "deviation", {"kind": 5, "note": "n"}, ORCH1, _ts("2026-11-05", "09:06:00")),
    (A, "deviation", {"kind": "gate-waived", "note": "n", "task_ids": ["T001"]}, ORCH1,
     _ts("2026-11-05", "09:07:00")),
    # Stream A: verify runs.
    (A, "verify-run", {"outcome": "pass", "observed": True},
     ORCH1, _ts("2026-11-05", "10:00:00")),
    (A, "verify-run", {"outcome": "pass", "observed": False, "contradicted": True,
                       "unobserved": "no-log"}, ORCH1, _ts("2026-11-05", "10:01:00")),
    (A, "verify-run", {"outcome": "pass", "observed": False, "unobserved": "unmatched"},
     ORCH1,
     _ts("2026-11-05", "10:02:00")),
    (A, "verify-run", {"outcome": "pass"}, ORCH1, _ts("2026-11-05", "10:03:00")),
    # Stream A: review. The builtin ready verdict sits inside a cycle and does not cut it.
    (A, "review-verdict",
     _verdict("not-ready", dispositions={"k1": "fixed", "k2": "rejected"}),
     ORCH1, _ts("2026-11-06", "09:00:00")),
    (A, "review-verdict", _verdict("ready", **BUILTIN),
     ORCH1, _ts("2026-11-06", "09:01:00")),
    (A, "review-verdict", _verdict("not-ready"), ORCH1, _ts("2026-11-06", "09:02:00")),
    (A, "review-verdict", _verdict("not-ready"), ORCH1, _ts("2026-11-06", "09:03:00")),
    (A, "review-verdict", _verdict("ready", **BRIEFED),
     ORCH1, _ts("2026-11-06", "09:04:00")),
    (A, "review-disposition",
     {"dispositions": {"k2": "fixed", "k3": "deferred", "k4": "fixing", "k5": "rejected"},
      "round": 2},
     ORCH1, _ts("2026-11-06", "09:05:00")),
    (A, "review-verdict", _verdict("ready"), ORCH1, _ts("2026-11-06", "09:06:00")),
    (A, "review-feedback", {"note": "n"}, ORCH1, _ts("2026-11-06", "09:07:00")),
    (A, "mr-opened", {"url": "https://example.invalid/pr/1", "forced": True,
                      "force_reason": "r"}, ORCH1, _ts("2026-11-07")),
    (A, "review-verdict", _verdict("not-ready"), ORCH1, _ts("2026-11-08")),
    (A, "custom-event", {"forced": True, "new_type": True},
     ORCH1, _ts("2026-11-08", "10:00:00")),
    (A, "reply-witnessed", {"gate": "commit"}, "hook", _ts("2026-11-08", "11:00:00")),
    # Stream B: a decision before implement and one after it; briefed only; completed.
    (B, "flow-started", {"request": "#2", "report_to": "r"},
     ORCH2, _ts("2026-11-02", "08:00:00")),
    (B, "gate-decision", _decision("design-q"), ORCH2, _ts("2026-11-02", "09:00:00")),
    (B, "task-done", {"task_id": "T001"}, WORKER, _ts("2026-11-03", "09:00:00")),
    (B, "gate-decision", _decision("test-q"), ORCH2, _ts("2026-11-03", "10:00:00")),
    (B, "review-verdict", _verdict("ready", **BRIEFED),
     ORCH2, _ts("2026-11-04", "09:00:00")),
    (B, "mr-opened", {"url": "https://example.invalid/pr/2"},
     ORCH2, _ts("2026-11-04", "10:00:00")),
    (B, "flow-completed", {}, ORCH2, _ts("2026-11-09", "10:00:00")),
    # Stream C: implement only after the window's end; a PR with no verdict.
    (C, "flow-started", {"request": "#3"}, ORCH1, _ts("2026-11-10", "09:00:00")),
    (C, "gate-decision", _decision("c-q"), ORCH1, _ts("2026-11-10", "10:00:00")),
    (C, "mr-opened", {"url": "https://example.invalid/pr/3"},
     ORCH1, _ts("2026-11-10", "11:00:00")),
    (C, "deviation", {"kind": "scope", "note": "n"}, ORCH1, _ts("2026-11-10", "23:59:59")),
    # Stream D: a row on the window's first instant, and a naive ts (UTC).
    (D, "deviation", {"kind": "record-correction", "note": "n"}, ORCH2,
     "2026-11-01T00:00:00+00:00"),
    (D, "deviation", {"kind": "scope", "note": "n"}, ORCH2, "2026-11-02T12:00:00"),
    # The tool's own stream and a watcher stream in the window.
    ("shipgate", "gate-blocked", {"session": "s1", "findings": 2},
     "hook", _ts("2026-11-05", "00:00:00")),
    ("watch/1", "baseline", {}, "watcher@w", _ts("2026-11-05")),
    ("shipgate", "deviation", {"kind": "scope", "note": "n"}, ORCH1, _ts("2026-11-05")),
    # After the window's end: none of these counts.
    (C, "phase-entered", {"phase": "implement"}, ORCH1, "2026-11-11T00:00:00+00:00"),
    (A, "deviation", {"kind": "scope", "note": "n"}, ORCH1, _ts("2026-11-12")),
    (A, "gate-decision", _go("commit"), USER, _ts("2026-11-12", "10:00:00")),
    (B, "mr-opened", {"url": "https://example.invalid/pr/4", "forced": True}, ORCH2,
     _ts("2026-11-12", "11:00:00")),
    (A, "flow-completed", {}, ORCH1, _ts("2026-11-12", "12:00:00")),
    (C, "review-verdict", _verdict("ready"), ORCH1, _ts("2026-11-12", "13:00:00")),
]

EXPECTED_NOW = {
    "events": 50, "work_streams": 4, "sessions": 3,
    "forced": {"total": 2, "mr_opened": 1, "by_type": {"mr-opened": 1, "other": 1}},
    "deviations": {"total": 11, "no_kind": 3,
                   "by_kind": kinds(scope=2, plan_change=1, record_correction=1,
                                    gate_waived=1),
                   "other_kinds": 2, "other_rows": 3},
    "verify": {"rows": 4, "recorded": 3, "observed": 1, "observed_share": 0.33,
               "contradicted": 1, "unobserved_by": causes(no_log=1, unmatched=1),
               "no_field": 1},
    "decisions": {"all": {"before": 1, "after": 9}, "no_go": {"before": 1, "after": 4},
                  "no_go_spend_close_out": {"before": 1, "after": 2}},
    "review": {"verdict_rows": 8, "cycles": 3, "first_verdict": 2, "past_two": 1,
               "longest": 4, "third_not_ready": 1, "open_runs": 1,
               "findings": {"fixed": 2, "rejected": 1, "deferred": 1, "fixing": 1},
               "precision": 0.67, "feedback": 1},
    "gates": {"stop_blocks": 1, "gate_waived": 1, "review_cap": 1,
              "go_requests": {"commit": 2, "publish": 1}, "witnessed": 1,
              "contradicted": 1},
    "go": {"gos": {"commit": 3, "publish": 1},
           "streams_by_commit_gos": {"0": 3, "1": 0, "2": 0, "3+": 1},
           "commit_go_pairs": 2, "pairs_no_task_done": 1, "unrequested": 1},
    "pr": {"streams": 3, "builtin": 1, "briefed": 2, "briefed_no_builtin": 1, "no_key": 1},
    "streams": {"terminal": 1, "dormant": 1, "live": 2},
    # #142 (SC-009): no row of this fixture names a model.
    "by_model": {},
}

EXPECTED_PREVIOUS = {
    "events": 7, "work_streams": 2, "sessions": 2,
    "forced": {"total": 0, "mr_opened": 0, "by_type": {}},
    "deviations": {"total": 1, "no_kind": 0, "by_kind": kinds(scope=1),
                   "other_kinds": 0, "other_rows": 0},
    "verify": {"rows": 1, "recorded": 1, "observed": 1, "observed_share": 1.0,
               "contradicted": 0, "unobserved_by": causes(), "no_field": 0},
    "decisions": {"all": {"before": 0, "after": 1}, "no_go": {"before": 0, "after": 1},
                  "no_go_spend_close_out": {"before": 0, "after": 1}},
    "review": {"verdict_rows": 1, "cycles": 1, "first_verdict": 1, "past_two": 0,
               "longest": 1, "third_not_ready": 0, "open_runs": 0,
               "findings": {"fixed": 0, "rejected": 0, "deferred": 0, "fixing": 0},
               "precision": None, "feedback": 0},
    "gates": {"stop_blocks": 1, "gate_waived": 0, "review_cap": 0,
              "go_requests": {"commit": 0, "publish": 0}, "witnessed": 0,
              "contradicted": 0},
    "go": {"gos": {"commit": 0, "publish": 0},
           "streams_by_commit_gos": {"0": 2, "1": 0, "2": 0, "3+": 0},
           "commit_go_pairs": 0, "pairs_no_task_done": 0, "unrequested": 0},
    "pr": {"streams": 0, "builtin": 0, "briefed": 0, "briefed_no_builtin": 0, "no_key": 0},
    "streams": {"terminal": 0, "dormant": 1, "live": 1},
    "by_model": {},
}

EXPECTED_TEXT = """\
J1 · 2026-11-01 to 2026-11-10 · previous 2026-10-22 to 2026-10-31
  events 50 (7) · work streams 4 (2) · sessions 3 (2)
  forced 2 (0) · forced mr-opened 1 (0) · by type: mr-opened 1 (0), other 1 (0)
  deviations 11 (1) · no kind 3 of 11, 27% (0 of 1, 0%) · scope 2 (1) · plan-change 1 (0) · record-correction 1 (0) · gate-waived 1 (0) · other kinds 2 in 3 rows (0 in 0 rows)
  verify runs 4 (1) · observed 1 of 3, 33% (1 of 1, 100%) · contradicted 1 (0) · not observed: no-session 0 (0), no-log 1 (0), unmatched 1 (0) · no observed field 1 (0)
  user decisions, all gates: before implement 1 (0) · after 9 of 10, 90% (1 of 1, 100%)
  user decisions, go gates out: before implement 1 (0) · after 4 of 5, 80% (1 of 1, 100%)
  user decisions, go, spend and close-out gates out: before implement 1 (0) · after 2 of 3, 67% (1 of 1, 100%)
  review verdict rows 8 (1) · closed cycles 3 (1) · at the first verdict 2 (1) · past two verdicts 1 (0) · longest 4 (1) · a third not-ready 1 (0) · open runs 1 (0)
  findings fixed 2 (0) · rejected 1 (0) · deferred 1 (0) · fixing 1 (0) · precision 2 of 3, 67% (0 of 0) · review feedback 1 (0)
  gates fired: Stop-gate blocks 1 (1) · gate-waived 1 (0) · review-cap 1 (0) · go requests commit 2 (0), publish 1 (0) · witnessed replies 1 (0) · contradicted verify runs 1 (0)
  gos commit 3 (0) · publish 1 (0) · streams by commit gos 0: 3 (2), 1: 0 (0), 2: 0 (0), 3+: 1 (0) · commit go pairs 2 (0) · with no task-done between 1 (0) · gos with no request 1 (0)
  PR streams 3 (0) · builtin verdict before mr-opened 1 (0) · briefed 2 (0) · briefed, no builtin 1 (0) · no security_review key 1 (0)
  streams at the window's end: terminal 1 (0) · dormant 1 (1) · live 2 (1)
"""


class RetroCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def fixture(self, name="shipgate.db", rows=FIXTURE_ROWS) -> Path:
        db = self.root / name
        init_journal(db)
        insert_rows(db, rows)
        drop_side_files(db)
        return db


# --------------------------------------------------------------------------
# T001: the read-only open in store.py
# --------------------------------------------------------------------------


class TestStoreReadOnlyOpen(RetroCase):

    def one_row(self, wal=False) -> tuple:
        db = self.root / "shipgate.db"
        if wal:
            conn = sqlite3.connect(str(db))
            conn.execute("PRAGMA journal_mode=WAL")
            conn.close()
        init_journal(db)
        seq, = insert_rows(db, [(A, "flow-started", {"request": "#1"}, ORCH1,
                                 _ts("2026-11-02"))])
        drop_side_files(db)
        return db, seq

    def test_a_wal_journal_with_no_side_files_is_read(self):
        db, seq = self.one_row(wal=True)
        self.assertFalse(Path(str(db) + "-wal").exists())
        self.assertFalse(Path(str(db) + "-shm").exists())
        before = db.read_bytes()
        events, top = J.read_events_read_only(db)
        self.assertEqual(([e.seq for e in events], top), ([seq], seq))
        self.assertIsInstance(events[0], J.Event)
        self.assertEqual(db.read_bytes(), before)

    def test_the_types_filter_and_the_top_seq(self):
        db, seq = self.one_row()
        events, top = J.read_events_read_only(db, ("deviation",))
        self.assertEqual((events, top), ([], seq))

    def test_open_read_only_opens_mode_ro(self):
        db, _ = self.one_row()
        with mock.patch.object(STORE_MODULE.sqlite3, "connect",
                               wraps=sqlite3.connect) as connect:
            conn = J.open_read_only(db)
            conn.close()
        # The SQLite that macOS ships fails the `mode=ro` read of a WAL journal with no
        # `-shm` file, so a second, `immutable=1` open may follow.
        calls = connect.call_args_list
        self.assertIn(len(calls), (1, 2))
        self.assertEqual(calls[0].args[0], db.resolve().as_uri() + "?mode=ro")
        self.assertEqual(calls[1:] and calls[1].args[0],
                         calls[1:] and db.resolve().as_uri() + "?mode=ro&immutable=1")
        for call in calls:
            self.assertTrue(call.kwargs.get("uri"))

    def test_the_fallback_to_immutable_when_the_open_fails(self):
        db, seq = self.one_row()
        real = sqlite3.connect
        uris = []

        def connect(database, *args, **kwargs):
            uris.append(database)
            if "immutable=1" not in database:
                raise sqlite3.OperationalError("unable to open database file")
            return real(database, *args, **kwargs)

        with mock.patch.object(STORE_MODULE.sqlite3, "connect", side_effect=connect):
            events, top = J.read_events_read_only(db)
        self.assertEqual(([e.seq for e in events], top), ([seq], seq))
        self.assertEqual(len(uris), 2)
        self.assert_read_only_uris(db, uris)

    def test_the_fallback_to_immutable_when_the_first_read_fails(self):
        db, seq = self.one_row()
        real = sqlite3.connect
        uris = []
        closed = []

        class FailingRead:
            def execute(self, *args, **kwargs):
                raise sqlite3.OperationalError("unable to open database file")

            def close(self):
                closed.append(True)

        def connect(database, *args, **kwargs):
            uris.append(database)
            if "immutable=1" not in database:
                return FailingRead()
            return real(database, *args, **kwargs)

        with mock.patch.object(STORE_MODULE.sqlite3, "connect", side_effect=connect):
            events, top = J.read_events_read_only(db)
        self.assertEqual(([e.seq for e in events], top), ([seq], seq))
        self.assertEqual(closed, [True])
        self.assertEqual(len(uris), 2)
        self.assert_read_only_uris(db, uris)

    def assert_read_only_uris(self, db, uris):
        for uri in uris:
            self.assertTrue(uri.startswith(db.resolve().as_uri() + "?"), uri)
            query = uri.split("?", 1)[1].split("&")
            self.assertTrue("mode=ro" in query or "immutable=1" in query, uri)
            self.assertNotIn("mode=rw", query)
            self.assertNotIn("mode=rwc", query)

    def test_both_opens_failing_is_an_infra_error(self):
        db = self.root / "shipgate.db"
        db.write_bytes(b"x")
        with mock.patch.object(STORE_MODULE.sqlite3, "connect",
                               side_effect=sqlite3.OperationalError("nope")):
            with self.assertRaises(J.InfraError):
                J.read_events_read_only(db)

    def test_a_missing_file_is_an_infra_error(self):
        missing = self.root / "nowhere" / "shipgate.db"
        with self.assertRaises(J.InfraError):
            J.read_events_read_only(missing)
        self.assertFalse(missing.parent.exists())


# --------------------------------------------------------------------------
# T003: the windows
# --------------------------------------------------------------------------


class TestRetroWindows(unittest.TestCase):

    def test_the_default_is_the_30_days_that_end_today(self):
        windows = J.retro_windows(None, None, date(2026, 12, 8))
        self.assertEqual(windows, {
            "window": {"since": "2026-11-09", "until": "2026-12-08", "days": 30},
            "previous": {"since": "2026-10-10", "until": "2026-11-08", "days": 30},
        })

    def test_both_days_are_in_the_window(self):
        windows = J.retro_windows(SINCE, UNTIL, date(2026, 12, 8))
        self.assertEqual(windows, {
            "window": {"since": SINCE, "until": UNTIL, "days": 10},
            "previous": {"since": "2026-10-22", "until": "2026-10-31", "days": 10},
        })

    def test_one_bound_only(self):
        self.assertEqual(J.retro_windows("2026-11-05", None, date(2026, 11, 10))["window"],
                         {"since": "2026-11-05", "until": "2026-11-10", "days": 6})
        self.assertEqual(J.retro_windows(None, "2026-11-30", date(2026, 12, 8))["window"],
                         {"since": "2026-11-01", "until": "2026-11-30", "days": 30})

    def test_one_day(self):
        self.assertEqual(J.retro_windows(SINCE, SINCE, date(2026, 12, 8)), {
            "window": {"since": SINCE, "until": SINCE, "days": 1},
            "previous": {"since": "2026-10-31", "until": "2026-10-31", "days": 1},
        })

    def test_a_bad_date_is_a_usage_error(self):
        for bad in ("2026-13-01", "2026/11/01", "26-11-01", "2026-11-1", "",
                    "2026-11-01T00:00", "2026-02-30", "２０２６-11-01"):
            for args in ((bad, UNTIL), (SINCE, bad)):
                with self.subTest(args=args):
                    with self.assertRaises(J.UsageError):
                        J.retro_windows(*args, today=date(2026, 12, 8))

    def test_since_after_until_is_a_usage_error(self):
        with self.assertRaises(J.UsageError):
            J.retro_windows("2026-11-11", "2026-11-10", date(2026, 12, 8))
        with self.assertRaises(J.UsageError):
            J.retro_windows("2026-12-09", None, date(2026, 12, 8))

    def test_the_bounds_of_a_row(self):
        """A row on the first instant counts; a row on the day after the last day does
        not; a naive ts is UTC; an offset is honoured; a ts that does not parse is out."""
        def event(seq, ts):
            return J.Event(seq, A, seq, "deviation", {"kind": "scope", "note": "n"}, ts,
                           ORCH1)

        rows = [
            event(1, "2026-10-31T23:59:59+00:00"),   # previous window
            event(2, "2026-11-01T00:00:00+00:00"),   # first instant: in
            event(3, "2026-11-01T00:30:00+01:00"),   # 2026-10-31T23:30Z: previous window
            event(4, "2026-11-10T23:59:59"),         # naive, UTC: in
            event(5, "2026-11-10T23:30:00-01:00"),   # 2026-11-11T00:30Z: out
            event(6, "2026-11-11T00:00:00+00:00"),   # the day after the last day: out
            event(7, "not a time"),
        ]
        windows = J.retro_windows(SINCE, UNTIL, date(2026, 12, 8))
        for name in ("window", "previous"):
            counts = J.retro_counts(rows, windows[name])
            self.assertEqual(counts["deviations"]["total"], 2, name)


class TestRetroWindowsCommand(RetroCase):

    def test_a_bad_date_exits_2(self):
        db = self.fixture()
        for args in (("--since", "2026-11-1"), ("--until", "yesterday"),
                     ("--since", "2026-11-11", "--until", "2026-11-10")):
            with self.subTest(args=args):
                proc = retro(db, *args)
                self.assertEqual(proc.returncode, USAGE, proc.stderr)
                self.assertEqual(proc.stdout, "")
                self.assertIn("YYYY-MM-DD", proc.stderr)

    def test_the_default_window_ends_today(self):
        db = self.fixture()
        before = datetime.now(timezone.utc).date()
        proc = retro(db, "--json")
        after = datetime.now(timezone.utc).date()
        self.assertEqual(proc.returncode, OK, proc.stderr)
        window = json.loads(proc.stdout)["window"]
        self.assertIn(window["until"], {before.isoformat(), after.isoformat()})
        until = date.fromisoformat(window["until"])
        self.assertEqual(window, {"since": (until - timedelta(days=29)).isoformat(),
                                  "until": until.isoformat(), "days": 30})


# --------------------------------------------------------------------------
# T004: every count of every section, in both windows
# --------------------------------------------------------------------------


class TestRetroCounts(RetroCase):

    def test_the_json_counts_of_both_windows(self):
        db = self.fixture()
        proc = retro(db, *WINDOW_ARGS, "--json")
        self.assertEqual(proc.returncode, OK, proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["window"], {"since": SINCE, "until": UNTIL, "days": 10})
        self.assertEqual(report["previous"],
                         {"since": "2026-10-22", "until": "2026-10-31", "days": 10})
        self.assertEqual([j["label"] for j in report["journals"]], ["J1"])
        journal = report["journals"][0]
        for section in EXPECTED_NOW:
            with self.subTest(section=section):
                self.assertEqual(journal["now"][section], EXPECTED_NOW[section])
                self.assertEqual(journal["previous"][section], EXPECTED_PREVIOUS[section])
        self.assertEqual(journal["now"], EXPECTED_NOW)
        self.assertEqual(journal["previous"], EXPECTED_PREVIOUS)

    def test_the_text_counts_of_both_windows(self):
        db = self.fixture()
        proc = retro(db, *WINDOW_ARGS)
        self.assertEqual(proc.returncode, OK, proc.stderr)
        self.assertEqual(proc.stderr, "")
        expected = EXPECTED_TEXT.splitlines()
        actual = proc.stdout.splitlines()
        for want, got in zip(expected, actual):
            self.assertEqual(got, want)
        self.assertEqual(proc.stdout, EXPECTED_TEXT)

    def test_counts_in_process_match_the_command(self):
        db = self.fixture()
        events, _ = J.read_events_read_only(db)
        windows = J.retro_windows(SINCE, UNTIL, date(2026, 12, 8))
        self.assertEqual(J.retro_counts(events, windows["window"]), EXPECTED_NOW)
        self.assertEqual(J.retro_counts(events, windows["previous"]), EXPECTED_PREVIOUS)

    def test_an_empty_journal(self):
        db = self.fixture(rows=[])
        proc = retro(db, *WINDOW_ARGS, "--json")
        self.assertEqual(proc.returncode, OK, proc.stderr)
        now = json.loads(proc.stdout)["journals"][0]["now"]
        self.assertEqual(now["events"], 0)
        self.assertIsNone(now["verify"]["observed_share"])
        self.assertIsNone(now["review"]["precision"])
        self.assertEqual(now["review"]["longest"], 0)
        self.assertEqual(now["streams"], {"terminal": 0, "dormant": 0, "live": 0})
        text = retro(db, *WINDOW_ARGS)
        self.assertEqual(text.returncode, OK, text.stderr)
        self.assertIn("observed 0 of 0 (0 of 0)", text.stdout)


# --------------------------------------------------------------------------
# T005: several journals, and nothing of a journal leaks
# --------------------------------------------------------------------------

MARK = "MARKER"


def marker_rows(n: int, count: int):
    """COUNT copies of a stream whose every free-text value holds a marker of journal N:
    stream names, actor labels, session ids, kinds, notes, questions, decisions, gates,
    finding keys, refs, requests, report targets and a minted type."""
    rows = []
    for i in range(count):
        m = f"{MARK}_{n}_{i}"
        stream = f"feature/{MARK}_stream_{n}_{i}"
        orch = f"orchestrator@{MARK}_session_{n}_{i}"
        user = f"user@{MARK}_user_{n}_{i}"
        worker = f"worker@{MARK}_worker_{n}_{i}"
        day = "2026-11-0%d" % (2 + i % 7)
        rows += [
            (stream, "flow-started", {"request": f"{m}_request",
                                      "report_to": f"{m}_report_to",
                                      "branch": f"{m}_branch"}, orch, _ts(day, "08:00:00")),
            (stream, "phase-entered", {"phase": "implement", "note": f"{m}_note"}, orch,
             _ts(day, "08:01:00")),
            (stream, "task-done", {"task_id": f"{m}_task", "note": f"{m}_note"}, worker,
             _ts(day, "08:02:00")),
            (stream, "deviation", {"kind": f"{m}_kind", "note": f"{m}_note",
                                   "refs": [f"{m}_ref"]}, orch, _ts(day, "08:03:00")),
            (stream, "deviation", {"kind": "scope", "note": f"{m}_note",
                                   "report_to": f"{m}_report_to"}, orch,
             _ts(day, "08:04:00")),
            (stream, "gate-decision", {"gate": f"{m}_gate", "question": f"{m}_question",
                                       "decision": f"{m}_decision", "mode": "ask",
                                       "raised_by": "user", "rationale": f"{m}_rationale",
                                       "recorded_by": f"{m}_recorded_by"}, user,
             _ts(day, "08:05:00")),
            (stream, "go-requested", {"gate": "commit", "question": f"{m}_question"}, orch,
             _ts(day, "08:06:00")),
            (stream, "gate-decision", {"gate": "commit", "question": f"{m}_question",
                                       "decision": "commit", "mode": "ask",
                                       "raised_by": "user", "source": "dialog",
                                       "words": f"{m}_words",
                                       "recorded_by": f"{m}_recorded_by"}, user,
             _ts(day, "08:07:00")),
            (stream, "verify-run", {"outcome": "pass", "observed": False,
                                    "unobserved": f"{m}_cause", "command": f"{m}_command",
                                    "scope": f"{m}_scope", "session": f"{m}_session"}, orch,
             _ts(day, "08:08:00")),
            (stream, "review-verdict", {"verdict": "not-ready", "note": f"{m}_note",
                                        "dispositions": {f"{m}_finding:1": "fixed"},
                                        "security_review": {"kind": "briefed",
                                                            "ref": f"{m}_ref"}}, orch,
             _ts(day, "08:09:00")),
            (stream, "review-disposition", {"dispositions": {f"{m}_finding:2": "rejected"},
                                            "labels": {f"{m}_finding:2": f"{m}_label"},
                                            "round": 1}, orch, _ts(day, "08:10:00")),
            (stream, "review-feedback", {"note": f"{m}_note", "url": f"{m}_url"}, orch,
             _ts(day, "08:11:00")),
            (stream, "mr-opened", {"url": f"https://{m}.invalid/pr", "ref": f"{m}_ref",
                                   "forced": True, "force_reason": f"{m}_force_reason"},
             orch, _ts(day, "08:12:00")),
            (stream, f"{m}_type", {"forced": True, f"{m}_key": f"{m}_value"}, orch,
             _ts(day, "08:13:00")),
            (stream, "artifact-written", {"path": f"{m}/doc.md", "session": f"{m}_session",
                                          "mtime": 1.0, "via": "tool"}, "hook",
             _ts(day, "08:14:00")),
        ]
    return rows


class TestRetroSeveralJournalsNoLeak(RetroCase):

    def journals(self):
        dbs = []
        for n, count in ((1, 1), (2, 2), (3, 3)):
            directory = self.root / f"{MARK}_path_{n}"
            db = directory / f"{MARK}_db_{n}.db"
            init_journal(db)
            insert_rows(db, marker_rows(n, count))
            drop_side_files(db)
            dbs.append(db)
        return dbs

    def assert_no_leak(self, proc):
        for stream in (proc.stdout, proc.stderr):
            self.assertNotIn(MARK.lower(), stream.lower())
            self.assertNotIn(str(self.root), stream)
            self.assertNotIn(self.root.name, stream)

    def run_three(self, *args):
        j1, j2, j3 = self.journals()
        return retro(j1, *WINDOW_ARGS, "--journal", str(j2), "--journal", str(j3), *args)

    def test_three_journals_in_order_with_no_sum_and_no_leak(self):
        proc = self.run_three("--json")
        self.assertEqual(proc.returncode, OK, proc.stderr)
        self.assert_no_leak(proc)
        self.assertEqual(proc.stdout.count("\n"), 1)
        report = json.loads(proc.stdout)
        self.assertEqual(set(report), {"window", "previous", "journals"})
        journals = report["journals"]
        self.assertEqual([j["label"] for j in journals], ["J1", "J2", "J3"])
        self.assertEqual([j["now"]["events"] for j in journals], [15, 30, 45])
        self.assertEqual([j["now"]["work_streams"] for j in journals], [1, 2, 3])
        # Per copy: the orchestrator's label, the worker's, the user rows' recorded_by
        # and the session a hook row names.
        self.assertEqual([j["now"]["sessions"] for j in journals], [4, 8, 12])
        for journal, count in zip(journals, (1, 2, 3)):
            now = journal["now"]
            self.assertEqual(now["deviations"]["other_kinds"], count)
            self.assertEqual(now["deviations"]["by_kind"]["scope"], count)
            self.assertEqual(now["forced"], {
                "total": 2 * count, "mr_opened": count,
                "by_type": {"mr-opened": count, "other": count}})
            self.assertEqual(now["go"]["gos"]["commit"], count)
            self.assertEqual(now["verify"]["unobserved_by"], causes())
            self.assertEqual(now["review"]["findings"]["fixed"], count)
            self.assertEqual(now["review"]["findings"]["rejected"], count)
            self.assertEqual(now["decisions"]["all"], {"before": 0, "after": 2 * count})

    def test_the_text_has_one_block_per_journal_and_no_leak(self):
        proc = self.run_three()
        self.assertEqual(proc.returncode, OK, proc.stderr)
        self.assert_no_leak(proc)
        heads = [line.split(" · ")[0] for line in proc.stdout.splitlines()
                 if line and not line.startswith(" ")]
        self.assertEqual(heads, ["J1", "J2", "J3"])
        self.assertNotIn("total", proc.stdout.lower())

    def test_an_unreadable_journal_exits_1_with_its_label_and_no_path(self):
        j1, j2, _ = self.journals()
        missing = self.root / f"{MARK}_path_9" / f"{MARK}_missing.db"
        garbage = self.root / f"{MARK}_path_8" / f"{MARK}_garbage.db"
        garbage.parent.mkdir()
        garbage.write_bytes(b"%s not a database" % MARK.encode() * 100)
        foreign = self.root / f"{MARK}_path_7" / f"{MARK}_foreign.db"
        foreign.parent.mkdir()
        conn = sqlite3.connect(str(foreign))
        conn.execute("CREATE TABLE notes (body TEXT)")
        conn.execute("INSERT INTO notes VALUES (?)", (f"{MARK}_body",))
        conn.commit()
        conn.close()
        cases = (
            ([str(j1)], missing, "J2: no journal file"),
            ([str(j1)], garbage, "J2: not a shipgate journal"),
            ([str(j1), "--journal", str(j2)], foreign, "J3: not a shipgate journal"),
        )
        for db_args, bad, message in cases:
            for form in ((), ("--json",)):
                with self.subTest(bad=bad.name, form=form):
                    proc = run_journal(["--db", *db_args[:1], "retro", *WINDOW_ARGS,
                                        *db_args[1:], "--journal", str(bad), *form],
                                       cwd=NEUTRAL_CWD)
                    self.assertEqual(proc.returncode, INFRA, proc.stderr)
                    self.assertEqual(proc.stdout, "")
                    self.assertIn(message, proc.stderr)
                    self.assert_no_leak(proc)

    def test_a_missing_project_journal_is_j1(self):
        missing = self.root / f"{MARK}_path_6" / "shipgate.db"
        proc = retro(missing, *WINDOW_ARGS)
        self.assertEqual(proc.returncode, INFRA, proc.stderr)
        self.assertIn("J1: no journal file", proc.stderr)
        self.assert_no_leak(proc)
        self.assertFalse(missing.parent.exists())

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root reads any file")
    def test_a_journal_with_no_read_permission(self):
        j1, j2, _ = self.journals()
        os.chmod(str(j2), 0)
        self.addCleanup(os.chmod, str(j2), 0o600)
        proc = retro(j1, *WINDOW_ARGS, "--journal", str(j2))
        self.assertEqual(proc.returncode, INFRA, proc.stderr)
        self.assertIn("J2: cannot be read read-only", proc.stderr)
        self.assert_no_leak(proc)


# --------------------------------------------------------------------------
# Review round 1: a crafted file, the labels, the read result, `~` in --journal
# --------------------------------------------------------------------------

_ODD_SCHEMA = ("CREATE TABLE events (seq {seq}, stream {stream}, version INTEGER, "
               "type TEXT, data {data}, ts TEXT, actor {actor})")


def odd_journal(path: Path, row, seq="INTEGER PRIMARY KEY", stream="TEXT", data="TEXT",
                actor="TEXT") -> Path:
    """A SQLite file with an `events` table of loose column types, and one ROW
    (seq, stream, version, type, data, ts, actor)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    try:
        conn.execute(_ODD_SCHEMA.format(seq=seq, stream=stream, data=data, actor=actor))
        conn.execute("INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?)", row)
        conn.commit()
    finally:
        conn.close()
    return path


class TestRetroCraftedJournal(RetroCase):
    """A file a journal's reader cannot trust: wrongly typed cells or a payload that is
    no shape the plugin writes. The command exits 1 with the label and a fixed reason,
    and prints no traceback, no cell and no path (F1 of review round 1)."""

    def crafted(self):
        ts = _ts("2026-11-05")
        note = json.dumps({"note": f"{MARK}_note"})
        home = self.root / f"{MARK}_path_c"
        real = home / f"{MARK}_real.db"
        init_journal(real)
        insert_rows(real, [(A, "gate-decision",
                            {"gate": f"{MARK}_gate", "question": "q", "decision": "d",
                             "mode": "ask", "raised_by": "user",
                             "source": [f"{MARK}_source"]}, ORCH1, ts)])
        drop_side_files(real)
        blob = self.root / f"{MARK}_path_b" / f"{MARK}_blob.db"
        init_journal(blob)
        conn = sqlite3.connect(str(blob))
        conn.execute("INSERT INTO events (stream, version, type, data, ts, actor) "
                     "VALUES (?, 1, 'deviation', ?, ?, ?)",
                     (f"{MARK}_stream".encode(), note, ts, ORCH1))
        conn.commit()
        conn.close()
        drop_side_files(blob)
        return {
            "text seq": odd_journal(
                self.root / f"{MARK}_path_s" / f"{MARK}_seq.db",
                (f"{MARK}_SECRET_ROW_TEXT", A, 1, "deviation", note, ts, ORCH1),
                seq="TEXT"),
            "blob stream": blob,
            "integer actor": odd_journal(
                self.root / f"{MARK}_path_a" / f"{MARK}_actor.db",
                (1, f"feature/{MARK}_stream", 1, "deviation", note, ts, 5),
                actor="INTEGER"),
            "integer data": odd_journal(
                self.root / f"{MARK}_path_d" / f"{MARK}_data.db",
                (1, f"feature/{MARK}_stream", 1, "deviation", 5, ts,
                 f"orchestrator@{MARK}"),
                data="INTEGER"),
            "list source": real,
        }

    def test_a_crafted_journal_exits_1_with_a_fixed_reason(self):
        good = self.fixture()
        for case, bad in self.crafted().items():
            for form in ((), ("--json",)):
                with self.subTest(case=case, form=form):
                    proc = retro(good, *WINDOW_ARGS, "--journal", str(bad), *form)
                    self.assertEqual(proc.returncode, INFRA, proc.stderr)
                    self.assertEqual(proc.stdout, "")
                    self.assertIn("J2: not a shipgate journal", proc.stderr)
                    self.assertNotIn("Traceback", proc.stderr)
                    self.assertNotIn(MARK.lower(), proc.stderr.lower())
                    self.assertNotIn(str(self.root), proc.stderr)
                    self.assertNotIn(str(JOURNAL.parent), proc.stderr)

    def test_a_crafted_project_journal_is_j1(self):
        bad = self.crafted()["list source"]
        proc = retro(bad, *WINDOW_ARGS)
        self.assertEqual(proc.returncode, INFRA, proc.stderr)
        self.assertIn("J1: not a shipgate journal", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertNotIn(MARK.lower(), proc.stderr.lower())

    def test_a_symlink_loop_as_the_project_journal(self):
        loop = self.root / f"{MARK}_loop.db"
        os.symlink(str(loop), str(loop))
        proc = retro(loop, *WINDOW_ARGS)
        self.assertEqual(proc.returncode, INFRA, proc.stderr)
        self.assertIn("J1: no journal file", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertNotIn(MARK.lower(), proc.stderr.lower())

    def test_store_maps_a_text_top_seq_to_an_infra_error(self):
        bad = self.crafted()["text seq"]
        with self.assertRaises(J.InfraError):
            J.read_events_read_only(bad)


class TestRetroLabelsAndRead(RetroCase):

    def test_build_retro_numbers_the_labels(self):
        j1 = self.fixture()
        report = J.build_retro(j1, [j1, j1], SINCE, UNTIL, date(2026, 12, 8))
        self.assertEqual([j["label"] for j in report["journals"]], ["J1", "J2", "J3"])

    def test_a_project_journal_that_cannot_be_found_is_j1(self):
        j2 = self.fixture()
        with self.assertRaises(J.InfraError) as caught:
            J.build_retro(None, [j2], SINCE, UNTIL, date(2026, 12, 8))
        self.assertEqual(str(caught.exception), "J1: no journal file")

    def test_the_read_gives_the_events_or_one_fixed_reason(self):
        j1 = self.fixture()
        events = J._retro_read(j1)
        self.assertIsInstance(events, list)
        self.assertTrue(all(isinstance(e, J.Event) for e in events))
        unread = J._retro_read(self.root / "nowhere.db")
        self.assertIsInstance(unread, J.RetroUnread)
        self.assertEqual(unread.reason, "no journal file")
        self.assertEqual(set(J.get_args(J.RetroReason)),
                         {"no journal file", "cannot be read read-only",
                          "not a shipgate journal"})

    def test_a_journal_path_with_a_tilde(self):
        home = self.root / "home"
        db = home / "fixtures" / "j.db"
        init_journal(db)
        insert_rows(db, FIXTURE_ROWS)
        drop_side_files(db)
        j1 = self.fixture()
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CODE_SESSION_ID"}
        env["HOME"] = str(home)
        proc = run_journal(["--db", str(j1), "retro", *WINDOW_ARGS,
                            "--journal", "~/fixtures/j.db", "--json"],
                           cwd=NEUTRAL_CWD, env=env)
        self.assertEqual(proc.returncode, OK, proc.stderr)
        journals = json.loads(proc.stdout)["journals"]
        self.assertEqual([j["now"] for j in journals], [EXPECTED_NOW] * 2)


# --------------------------------------------------------------------------
# T006: read-only, and no trace
# --------------------------------------------------------------------------


class TestRetroReadOnly(RetroCase):

    def state(self, db):
        return db.read_bytes(), db.stat().st_size, set(os.listdir(str(db.parent)))

    def assert_untouched(self, db, before):
        data, size, listing = before
        self.assertEqual(db.read_bytes(), data)
        self.assertEqual(db.stat().st_size, size)
        added = set(os.listdir(str(db.parent))) - listing
        self.assertLessEqual(added, {db.name + "-wal", db.name + "-shm"})
        wal = Path(str(db) + "-wal")
        if db.name + "-wal" in added:
            self.assertEqual(wal.stat().st_size, 0)

    def wal_journal(self, name):
        db = self.root / name / "j.db"
        db.parent.mkdir()
        conn = sqlite3.connect(str(db))
        conn.execute("PRAGMA journal_mode=WAL")
        conn.close()
        init_journal(db)
        insert_rows(db, FIXTURE_ROWS)
        drop_side_files(db)
        return db

    def test_no_journal_changes_and_no_side_file_but_an_empty_wal_and_a_shm(self):
        j1 = self.fixture()
        j2 = self.wal_journal("two")
        j3 = self.wal_journal("three")
        for db in (j2, j3):
            self.assertFalse(Path(str(db) + "-wal").exists())
            self.assertFalse(Path(str(db) + "-shm").exists())
        before = {db: self.state(db) for db in (j1, j2, j3)}
        for form in ((), ("--json",)):
            with self.subTest(form=form):
                proc = retro(j1, *WINDOW_ARGS, "--journal", str(j2), "--journal", str(j3),
                             *form)
                self.assertEqual(proc.returncode, OK, proc.stderr)
                for db, state in before.items():
                    self.assert_untouched(db, state)
        report = json.loads(retro(j1, *WINDOW_ARGS, "--journal", str(j2), "--json").stdout)
        self.assertEqual([j["now"] for j in report["journals"]], [EXPECTED_NOW] * 2)

    def test_every_connection_is_read_only(self):
        j1 = self.fixture()
        j2 = self.wal_journal("two")
        with mock.patch.object(STORE_MODULE.sqlite3, "connect",
                               wraps=sqlite3.connect) as connect:
            report = J.build_retro(j1, [j2], SINCE, UNTIL, date(2026, 12, 8))
        self.assertEqual([j["label"] for j in report["journals"]], ["J1", "J2"])
        self.assertGreaterEqual(connect.call_count, 2)
        for call in connect.call_args_list:
            uri = call.args[0]
            self.assertTrue(call.kwargs.get("uri"), uri)
            query = uri.split("?", 1)[1].split("&")
            self.assertTrue("mode=ro" in query or "immutable=1" in query, uri)
            self.assertNotIn("mode=rw", query)
            self.assertNotIn("mode=rwc", query)


# --------------------------------------------------------------------------
# T007: the JSON contract
# --------------------------------------------------------------------------

COUNT_KEYS = {
    "events", "work_streams", "sessions", "forced", "deviations", "verify", "decisions",
    "review", "gates", "go", "pr", "streams", "by_model",
}
SECTION_KEYS = {
    "forced": {"total", "mr_opened", "by_type"},
    "deviations": {"total", "no_kind", "by_kind", "other_kinds", "other_rows"},
    "verify": {"rows", "recorded", "observed", "observed_share", "contradicted",
               "unobserved_by", "no_field"},
    "decisions": {"all", "no_go", "no_go_spend_close_out"},
    "review": {"verdict_rows", "cycles", "first_verdict", "past_two", "longest",
               "third_not_ready", "open_runs", "findings", "precision", "feedback"},
    "gates": {"stop_blocks", "gate_waived", "review_cap", "go_requests", "witnessed",
              "contradicted"},
    "go": {"gos", "streams_by_commit_gos", "commit_go_pairs", "pairs_no_task_done",
           "unrequested"},
    "pr": {"streams", "builtin", "briefed", "briefed_no_builtin", "no_key"},
    "streams": {"terminal", "dormant", "live"},
}


class TestRetroJsonContract(RetroCase):

    def test_one_line_with_stable_keys(self):
        db = self.fixture()
        proc = retro(db, *WINDOW_ARGS, "--json")
        self.assertEqual(proc.returncode, OK, proc.stderr)
        self.assertEqual(proc.stdout.count("\n"), 1)
        self.assertTrue(proc.stdout.endswith("\n"))
        report = json.loads(proc.stdout)
        self.assertEqual(proc.stdout.strip(), json.dumps(report, sort_keys=True))
        self.assertEqual(set(report), {"window", "previous", "journals"})
        for key in ("window", "previous"):
            self.assertEqual(set(report[key]), {"since", "until", "days"})
        journal, = report["journals"]
        self.assertEqual(set(journal), {"label", "now", "previous"})
        for counts in (journal["now"], journal["previous"]):
            self.assertEqual(set(counts), COUNT_KEYS)
            for section, keys in SECTION_KEYS.items():
                self.assertEqual(set(counts[section]), keys, section)
            for name in ("all", "no_go", "no_go_spend_close_out"):
                self.assertEqual(set(counts["decisions"][name]), {"before", "after"})
            self.assertEqual(set(counts["deviations"]["by_kind"]), set(J.DEVIATION_KINDS))
            self.assertEqual(set(counts["go"]["streams_by_commit_gos"]),
                             {"0", "1", "2", "3+"})

    def test_a_share_with_no_denominator_is_null(self):
        db = self.fixture()
        report = json.loads(retro(db, *WINDOW_ARGS, "--json").stdout)
        self.assertIsNone(report["journals"][0]["previous"]["review"]["precision"])
        report = json.loads(retro(db, "--since", "2026-09-01", "--until", "2026-09-02",
                                  "--json").stdout)
        now = report["journals"][0]["now"]
        self.assertIsNone(now["verify"]["observed_share"])
        self.assertIsNone(now["review"]["precision"])


# --------------------------------------------------------------------------
# #142 T009: the counts split by session model (ADR 0051 amendment §6 to §8)
# --------------------------------------------------------------------------

OPUS, SONNET = "claude-opus-5-5", "claude-sonnet-4-5"
SONNET_PROFILE = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
META = "shipgate"


def _ended(session, models=None, complete=True, plugin="0.59.0"):
    data = {"session": session, "reason": "other", "complete": complete, "plugin": plugin}
    if models is not None:
        data["models"] = [{"id": i, "responses": n} for i, n in models]
    return data


def _event(seq, data, stream=META, etype="session-ended", actor="hook"):
    return J.Event(seq, stream, seq, etype, data, _ts("2026-11-05"), actor)


# Sessions: sa opus; sb sonnet with an opus entry (more than one model); sc resumed, its
# second row has the most responses and is cut (sonnet); sd has no row; se has a 0.58.0
# row with no `models`; sf's only id fails the rule (`other`). The previous window: sp
# opus, sq with no row. A user decision from the recorder and a hook row bind no session.
MODEL_ROWS = [
    # The previous window.
    ("feature/p", "flow-started", {"request": "#1"}, "orchestrator@sp",
     _ts("2026-10-25", "08:00:00")),
    ("feature/p", "phase-entered", {"phase": "implement"}, "orchestrator@sp",
     _ts("2026-10-25", "09:00:00")),
    ("feature/p", "verify-run", {"outcome": "pass", "observed": True}, "orchestrator@sp",
     _ts("2026-10-25", "10:00:00")),
    ("feature/p", "review-verdict", _verdict("ready"), "orchestrator@sp",
     _ts("2026-10-25", "11:00:00")),
    ("feature/p", "deviation", {"kind": "scope", "note": "n"}, "orchestrator@sp",
     _ts("2026-10-25", "12:00:00")),
    ("feature/p", "deviation", {"note": "n"}, "orchestrator@sq",
     _ts("2026-10-25", "13:00:00")),
    ("feature/p", "gate-decision", _decision("p-q"), "orchestrator@sp",
     _ts("2026-10-25", "14:00:00")),
    (META, "session-ended", _ended("sp", [(OPUS, 10)]), "hook",
     _ts("2026-10-30", "10:00:00")),
    # The window, stream A.
    (A, "flow-started", {"request": "#2"}, "orchestrator@sa", _ts("2026-11-02", "08:00:00")),
    (A, "gate-decision", _decision("a-q1"), "orchestrator@sa", _ts("2026-11-02", "09:00:00")),
    (A, "gate-decision", _decision("a-qb"), "orchestrator@sb", _ts("2026-11-02", "09:30:00")),
    (A, "phase-entered", {"phase": "implement"}, "orchestrator@sa",
     _ts("2026-11-02", "10:00:00")),
    (A, "gate-decision", _decision("a-q2"), "orchestrator@sa", _ts("2026-11-02", "11:00:00")),
    (A, "gate-decision", _decision("spend"), "orchestrator@sa",
     _ts("2026-11-02", "12:00:00")),
    (A, "gate-decision", _decision("a-q3", source="question"), "user",
     _ts("2026-11-02", "13:00:00")),
    (A, "verify-run", {"outcome": "pass", "observed": True}, "orchestrator@sa",
     _ts("2026-11-03", "09:00:00")),
    (A, "verify-run", {"outcome": "pass", "observed": False, "unobserved": "no-log"},
     "orchestrator@sa", _ts("2026-11-03", "09:01:00")),
    (A, "verify-run", {"outcome": "pass"}, "orchestrator@sb", _ts("2026-11-03", "09:02:00")),
    (A, "deviation", {"kind": "scope", "note": "n"}, "orchestrator@sa",
     _ts("2026-11-03", "10:00:00")),
    (A, "deviation", {"note": "n"}, "orchestrator@sa", _ts("2026-11-03", "10:01:00")),
    (A, "deviation", {"kind": "plan-change", "note": "n"}, "orchestrator@sb",
     _ts("2026-11-03", "10:02:00")),
    # A cycle whose first verdict is sb's and whose ready verdict is sa's.
    (A, "review-verdict", _verdict("not-ready"), "orchestrator@sb",
     _ts("2026-11-04", "09:00:00")),
    (A, "review-verdict", _verdict("ready"), "orchestrator@sa",
     _ts("2026-11-04", "09:01:00")),
    (A, "review-verdict", _verdict("ready"), "orchestrator@sa",
     _ts("2026-11-04", "09:02:00")),
    # The window, stream B.
    (B, "flow-started", {"request": "#3"}, "orchestrator@sc", _ts("2026-11-03", "08:00:00")),
    (META, "session-ended", _ended("sc", [(OPUS, 5)]), "hook",
     _ts("2026-11-03", "08:30:00")),
    (B, "task-done", {"task_id": "T001"}, "worker@sc", _ts("2026-11-05", "09:00:00")),
    (B, "verify-run", {"outcome": "pass", "observed": True}, "orchestrator@sc",
     _ts("2026-11-05", "09:01:00")),
    (B, "review-verdict", _verdict("ready"), "orchestrator@sc",
     _ts("2026-11-05", "09:02:00")),
    (B, "deviation", {"note": "n"}, "orchestrator@sd", _ts("2026-11-05", "10:00:00")),
    (B, "verify-run", {"outcome": "pass", "observed": True}, "orchestrator@sd",
     _ts("2026-11-05", "10:01:00")),
    (B, "gate-decision", _decision("b-q"), "orchestrator@se", _ts("2026-11-05", "10:02:00")),
    (B, "deviation", {"kind": "scope", "note": "n"}, "hook", _ts("2026-11-05", "10:03:00")),
    (B, "deviation", {"kind": "scope", "note": "n"}, "orchestrator@sf",
     _ts("2026-11-05", "10:04:00")),
    (META, "session-ended", _ended("sc", [(SONNET, 20)], complete=False), "hook",
     _ts("2026-11-08", "10:00:00")),
    (META, "session-ended", _ended("sb", [(SONNET_PROFILE, 30), (OPUS, 2)]), "hook",
     _ts("2026-11-09", "10:00:00")),
    (META, "session-ended", {"session": "se", "reason": "other", "complete": True},
     "hook", _ts("2026-11-09", "11:00:00")),
    (META, "session-ended", _ended("sf", [("acme-claude-opus-5-5", 3)]), "hook",
     _ts("2026-11-09", "12:00:00")),
    # After the window's end: sa's row still names its model.
    (META, "session-ended", _ended("sa", [(OPUS, 50)]), "hook",
     _ts("2026-11-12", "10:00:00")),
]


def _model(sessions, rows=0, recorded=0, observed=0, cycles=0, first=0, total=0,
           no_kind=0, before=0, after=0, **by_kind):
    return {"sessions": sessions,
            "verify": {"rows": rows, "recorded": recorded, "observed": observed,
                       "observed_share": round(observed / recorded, 2) if recorded
                       else None},
            "review": {"cycles": cycles, "first_verdict": first},
            "deviations": {"total": total, "no_kind": no_kind, "by_kind": kinds(**by_kind)},
            "decisions": {"before": before, "after": after}}


MODEL_NOW = {
    "models": {
        SONNET: _model(2, rows=2, recorded=1, observed=1, cycles=2, first=1, total=1,
                       before=1, plan_change=1),
        OPUS: _model(1, rows=2, recorded=2, observed=1, cycles=1, first=1, total=2,
                     no_kind=1, before=1, after=1, scope=1),
        "other": _model(1, total=1, scope=1),
        "unknown": _model(2, rows=1, recorded=1, observed=1, total=2, no_kind=1, after=2,
                          scope=1),
    },
    "multi_model_sessions": 1,
    "cut_sessions": 1,
}
MODEL_PREVIOUS = {
    "models": {
        OPUS: _model(1, rows=1, recorded=1, observed=1, cycles=1, first=1, total=1,
                     after=1, scope=1),
        "unknown": _model(1, total=1, no_kind=1),
    },
    "multi_model_sessions": 0,
    "cut_sessions": 0,
}
GATES_OUT = "user decisions, go, spend and close-out gates out"
MODEL_TEXT = [
    "  by model: sessions with more than one model 1 (0) · cut rows 1 (0)",
    f"    {SONNET} · sessions 2 (0) · verify runs 2 (0), observed 1 of 1, 100% (0 of 0) · "
    "review cycles 2 (0), at the first verdict 1 (0) · deviations 1 (0), no kind 0 of 1, "
    f"0% (0 of 0) · {GATES_OUT}: before implement 1 (0), after 0 of 1, 0% (0 of 0)",
    f"    {OPUS} · sessions 1 (1) · verify runs 2 (1), observed 1 of 2, 50% "
    "(1 of 1, 100%) · review cycles 1 (1), at the first verdict 1 (1) · deviations 2 "
    f"(1), no kind 1 of 2, 50% (0 of 1, 0%) · {GATES_OUT}: before implement 1 (0), "
    "after 1 of 2, 50% (1 of 1, 100%)",
    "    other · sessions 1 (0) · verify runs 0 (0), observed 0 of 0 (0 of 0) · review "
    "cycles 0 (0), at the first verdict 0 (0) · deviations 1 (0), no kind 0 of 1, 0% "
    f"(0 of 0) · {GATES_OUT}: before implement 0 (0), after 0 of 0 (0 of 0)",
    "    unknown · sessions 2 (1) · verify runs 1 (0), observed 1 of 1, 100% (0 of 0) · "
    "review cycles 0 (0), at the first verdict 0 (0) · deviations 2 (1), no kind 1 of 2, "
    f"50% (1 of 1, 100%) · {GATES_OUT}: before implement 0 (0), after 2 of 2, 100% "
    "(0 of 0)",
]

# Ids a row can hold when it was written past the shape, as an import would.
PRIVATE_IDS = (
    "arn:aws:bedrock:us-east-1:123456789012:application-inference-profile/example-profile",
    "acme-claude-opus-5-5",
    "claude-opus-5-5-acme",
    "claude-opus-5-5\nacme",
    "claude-opus-5-5\x00acme",
    "x" * 10240,
)


class TestRetroSessionModels(unittest.TestCase):
    """The session-to-model map (FR-010, FR-011)."""

    def models(self, *events):
        return J._retro_session_models(list(events))

    def test_a_resumed_session_takes_the_row_with_the_most_responses(self):
        got = self.models(
            _event(1, _ended("s1", [(SONNET, 20)], complete=False)),
            _event(2, _ended("s1", [(OPUS, 5), (SONNET, 4)])),
        )["s1"]
        self.assertEqual((got.model, got.multi, got.cut), (SONNET, False, True))

    def test_the_newest_row_wins_a_tie(self):
        got = self.models(
            _event(2, _ended("s1", [(SONNET, 3), (OPUS, 3)], complete=False)),
            _event(1, _ended("s1", [(OPUS, 6)])),
        )["s1"]
        self.assertEqual((got.model, got.multi, got.cut), (SONNET, True, True))

    def test_the_first_entry_wins_a_tie_inside_a_row(self):
        got = self.models(_event(1, _ended("s1", [(OPUS, 3), (SONNET, 3)])))["s1"]
        self.assertEqual(got.model, OPUS)
        self.assertTrue(got.multi)

    def test_a_row_with_no_valid_entry_is_unknown(self):
        cases = {
            "no models": {"session": "s1", "reason": "other", "complete": True},
            "an empty list": _ended("s1", []),
            "no list": dict(_ended("s1"), models={"id": OPUS, "responses": 3}),
            "only bad entries": dict(_ended("s1"), models=[
                OPUS, {"id": OPUS}, {"responses": 3}, {"id": OPUS, "responses": -1},
                {"id": OPUS, "responses": True}, {"id": OPUS, "responses": 2.0},
                {"id": OPUS, "responses": "3"}, {"id": 7, "responses": 3}]),
        }
        for case, data in cases.items():
            with self.subTest(case=case):
                self.assertEqual(self.models(_event(1, data))["s1"].model, "unknown")

    def test_a_bad_responses_value_is_skipped(self):
        got = self.models(_event(1, dict(_ended("s1"), models=[
            {"id": OPUS, "responses": True}, {"id": OPUS, "responses": -9},
            {"id": SONNET, "responses": 1}])))["s1"]
        self.assertEqual((got.model, got.multi), (SONNET, False))

    def test_a_stored_id_passes_the_rule_again(self):
        for stored, model in ((SONNET_PROFILE, SONNET), ("claude-haiku-4-5@20251001",
                                                         "claude-haiku-4-5"),
                              *((private, "other") for private in PRIVATE_IDS)):
            with self.subTest(stored=stored[:60]):
                got = self.models(_event(1, _ended("s1", [(stored, 4)])))["s1"]
                self.assertEqual(got.model, model)

    def test_only_the_meta_streams_rows_with_a_session_count(self):
        got = self.models(
            _event(1, _ended("s1", [(OPUS, 4)]), stream=A),
            _event(2, _ended("", [(OPUS, 4)])),
            _event(3, dict(_ended("s1", [(OPUS, 4)]), session=7)),
            _event(4, _ended("s2", [(OPUS, 4)]), etype="session-started"),
        )
        self.assertEqual(got, {})


class TestRetroByModel(RetroCase):
    """The split (FR-012 to FR-017, SC-008 to SC-010)."""

    def test_the_json_counts_of_both_windows(self):
        db = self.fixture(rows=MODEL_ROWS)
        proc = retro(db, *WINDOW_ARGS, "--json")
        self.assertEqual(proc.returncode, OK, proc.stderr)
        journal, = json.loads(proc.stdout)["journals"]
        for window, want in (("now", MODEL_NOW), ("previous", MODEL_PREVIOUS)):
            got = journal[window]["by_model"]
            for model, counts in want["models"].items():
                with self.subTest(window=window, model=model):
                    self.assertEqual(got["models"].get(model), counts)
            self.assertEqual(got, want)
        self.assertEqual(journal["now"]["sessions"], 6)
        self.assertEqual(journal["previous"]["sessions"], 2)

    def test_the_counts_in_process_match_the_command(self):
        db = self.fixture(rows=MODEL_ROWS)
        events, _ = J.read_events_read_only(db)
        windows = J.retro_windows(SINCE, UNTIL, date(2026, 12, 8))
        self.assertEqual(J.retro_counts(events, windows["window"])["by_model"], MODEL_NOW)
        self.assertEqual(J.retro_counts(events, windows["previous"])["by_model"],
                         MODEL_PREVIOUS)

    def test_the_text_block_follows_the_existing_lines(self):
        db = self.fixture(rows=MODEL_ROWS)
        proc = retro(db, *WINDOW_ARGS)
        self.assertEqual(proc.returncode, OK, proc.stderr)
        lines = proc.stdout.splitlines()
        self.assertEqual(lines[-len(MODEL_TEXT):], MODEL_TEXT)
        self.assertTrue(lines[-len(MODEL_TEXT) - 1].startswith(
            "  streams at the window's end: "), lines[-len(MODEL_TEXT) - 1])
        self.assertEqual(len(lines), len(EXPECTED_TEXT.splitlines()) + len(MODEL_TEXT))

    def test_a_cycle_counts_under_the_session_of_its_first_verdict(self):
        rows = [
            (A, "review-verdict", _verdict("not-ready"), "orchestrator@s1",
             _ts("2026-11-02")),
            (A, "review-verdict", _verdict("not-ready"), "orchestrator@s2",
             _ts("2026-11-03")),
            (A, "review-verdict", _verdict("ready"), "orchestrator@s2", _ts("2026-11-04")),
            (META, "session-ended", _ended("s1", [(OPUS, 9)]), "hook", _ts("2026-11-05")),
            (META, "session-ended", _ended("s2", [(SONNET, 9)]), "hook", _ts("2026-11-05")),
        ]
        events, _ = J.read_events_read_only(self.fixture(rows=rows))
        window = J.retro_windows(SINCE, UNTIL, date(2026, 12, 8))["window"]
        models = J.retro_counts(events, window)["by_model"]["models"]
        self.assertEqual(models[OPUS]["review"], {"cycles": 1, "first_verdict": 0})
        self.assertEqual(models[SONNET]["review"], {"cycles": 0, "first_verdict": 0})

    def test_a_journal_with_no_model_row_is_unchanged(self):
        """SC-009: the text of 0.58.0 byte for byte, and `by_model` empty."""
        rows = FIXTURE_ROWS + [
            (META, "session-ended", {"session": "s1", "reason": "other",
                                     "context_max": 5, "complete": True}, "hook",
             _ts("2026-11-05")),
            # A model row of a session with no work row.
            (META, "session-ended", _ended("s-none", [(OPUS, 9)]), "hook",
             _ts("2026-11-05")),
        ]
        for name, fixture_rows in (("plain", FIXTURE_ROWS), ("old rows", rows)):
            with self.subTest(fixture=name):
                db = self.fixture(name=f"{name}.db", rows=fixture_rows)
                self.assertEqual(retro(db, *WINDOW_ARGS).stdout, EXPECTED_TEXT)
                report = json.loads(retro(db, *WINDOW_ARGS, "--json").stdout)
                journal, = report["journals"]
                self.assertEqual(journal["now"], EXPECTED_NOW)
                self.assertEqual(journal["previous"], EXPECTED_PREVIOUS)
        empty = json.loads(retro(self.fixture(name="empty.db", rows=[]), *WINDOW_ARGS,
                                 "--json").stdout)["journals"][0]
        self.assertEqual((empty["now"]["by_model"], empty["previous"]["by_model"]),
                         ({}, {}))
        db = self.root / "marker.db"
        init_journal(db)
        insert_rows(db, marker_rows(1, 2))
        drop_side_files(db)
        marker = json.loads(retro(db, *WINDOW_ARGS, "--json").stdout)["journals"][0]
        self.assertEqual(marker["now"]["by_model"], {})

    def test_the_block_shows_when_only_the_previous_window_has_a_model(self):
        rows = [(A, "deviation", {"note": "n"}, "orchestrator@s1", _ts("2026-10-25")),
                (META, "session-ended", _ended("s1", [(OPUS, 9)]), "hook",
                 _ts("2026-10-26"))]
        db = self.fixture(rows=rows)
        journal, = json.loads(retro(db, *WINDOW_ARGS, "--json").stdout)["journals"]
        self.assertEqual(journal["now"]["by_model"], {})
        self.assertEqual(set(journal["previous"]["by_model"]["models"]), {OPUS})
        lines = retro(db, *WINDOW_ARGS).stdout.splitlines()
        self.assertEqual(lines[-2], "  by model: sessions with more than one model 0 (0) · "
                                    "cut rows 0 (0)")
        self.assertTrue(lines[-1].startswith(f"    {OPUS} · sessions 0 (1) · "), lines[-1])

    def test_no_private_id_and_no_plugin_value_is_printed(self):
        """SC-010 and FR-017: rows written past the shape print only `other`."""
        rows = []
        for n, private in enumerate(PRIVATE_IDS):
            session = f"{MARK}_session_{n}"
            rows += [
                (f"feature/{MARK}_{n}", "deviation", {"note": "n"},
                 f"orchestrator@{session}", _ts("2026-11-05")),
                (META, "session-ended",
                 _ended(session, [(private, 9)], plugin=f"{MARK}_plugin_{n}"), "hook",
                 _ts("2026-11-06")),
            ]
        db = self.fixture(rows=rows)
        for form in ((), ("--json",)):
            with self.subTest(form=form):
                proc = retro(db, *WINDOW_ARGS, *form)
                self.assertEqual(proc.returncode, OK, proc.stderr)
                for leak in ("123456789012", "example-profile", "acme", "arn:", "x" * 41,
                             "\x00", MARK.lower()):
                    self.assertNotIn(leak, proc.stdout.lower())
                    self.assertNotIn(leak, proc.stderr.lower())
                self.assertIn("other", proc.stdout)
        journal, = json.loads(retro(db, *WINDOW_ARGS, "--json").stdout)["journals"]
        self.assertEqual(set(journal["now"]["by_model"]["models"]), {"other"})
        self.assertEqual(journal["now"]["by_model"]["models"]["other"]["sessions"],
                         len(PRIVATE_IDS))


# --------------------------------------------------------------------------
# T008: the import cost and the names
# --------------------------------------------------------------------------

# The modules retro.py may import at its top: each one an earlier layer of the journal
# package already imports at its top on every call (store.py: datetime, pathlib, sqlite3,
# typing; fold.py: re). Any other import goes into the function that uses it, because
# every journal.py call, the hooks' calls included, imports retro.py.
RETRO_TOP_IMPORTS = {"__future__", "datetime", "pathlib", "re", "sqlite3", "typing"}
# The names the design gives the two entry points, beside the `retro_` prefix.
RETRO_ENTRY_NAMES = {"build_retro", "render_retro"}


def _defined_names(tree):
    names = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                names.update(n.id for n in ast.walk(target) if isinstance(n, ast.Name))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
    return names


class TestRetroImportCost(unittest.TestCase):

    def tree(self):
        return ast.parse(RETRO_SOURCE.read_text(encoding="utf-8"))

    def test_top_level_imports_are_on_the_allow_list(self):
        names = set()
        for node in self.tree().body:
            if isinstance(node, ast.Import):
                names.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names.add(node.module.split(".")[0])
        self.assertEqual(names - RETRO_TOP_IMPORTS, set())

    def test_every_name_carries_the_prefix_and_no_other_module_has_it(self):
        """journal.py copies every module's top-level names, imported ones included,
        into one namespace, and a later module wins: no name of retro.py may stand for
        another object in any other module."""
        defined = _defined_names(self.tree())
        self.assertTrue(defined)
        stray = {name for name in defined - RETRO_ENTRY_NAMES
                 if not name.startswith(("retro_", "_retro_", "RETRO_", "Retro"))}
        self.assertEqual(stray, set())
        retro = J._package.retro
        own = {name for name in vars(retro)
               if not (name.startswith("__") and name.endswith("__"))}
        clashes = {name for module in J._package._LAYERS if module is not retro
                   for name, value in vars(module).items()
                   if name in own and value is not getattr(retro, name)}
        self.assertEqual(clashes, set())


if __name__ == "__main__":
    unittest.main()
