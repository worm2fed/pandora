"""The transcript measure shared by the handoff nudge and the SessionEnd record (#85, ADR
0051): `usage_tokens`, the per-record rule, and `max_context`, the backward scan."""

from __future__ import annotations
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import json
import os
import sys
import tempfile
import time
import tracemalloc
import unittest
from pathlib import Path
from unittest import mock

HOOKS = Path(__file__).resolve().parent.parent / "hooks"
sys.path.insert(0, str(HOOKS))

import _common  # noqa: E402
import _context  # noqa: E402
import _nudge  # noqa: E402

MB = 1024 * 1024
LATER = 3600.0
OWN = object()  # the test's own transcript


def usage(tokens: int, *, sidechain: bool = False, model: str = "model-x",
          **extra) -> dict:
    """A main-thread (or sidechain) assistant record with `tokens` of context."""
    record = {"type": "assistant", "isSidechain": sidechain, "message": {
        "model": model, "usage": {
            "input_tokens": 2, "cache_creation_input_tokens": 1000,
            "cache_read_input_tokens": tokens - 1002, "output_tokens": 50}}}
    record.update(extra)
    return record


def user(text: str) -> dict:
    return {"type": "user", "message": {"role": "user", "content": text}}


def line(record) -> bytes:
    return json.dumps(record).encode("utf-8") + b"\n"


def filler(size: int) -> bytes:
    """User records with no usage, `size` bytes in all, each a whole line."""
    parts, total = [], 0
    while total < size:
        text = "f" * max(1, min(64 * 1024, size - total - 60))
        parts.append(line(user(text)))
        total += len(parts[-1])
    return b"".join(parts)


def deadline() -> float:
    return time.monotonic() + LATER


class TestUsageTokens(unittest.TestCase):
    """The nudge's per-record rule, moved unchanged."""

    def test_the_three_input_counts_of_a_main_thread_record(self):
        record = usage(0)
        record["message"]["usage"] = {
            "input_tokens": 7, "cache_creation_input_tokens": 300,
            "cache_read_input_tokens": 499_000, "output_tokens": 4_000}
        self.assertEqual(_context.usage_tokens(record), 499_307)
        self.assertEqual(_context.usage_tokens(usage(612_345)), 612_345)

    def test_a_missing_count_is_zero(self):
        record = usage(0)
        record["message"]["usage"] = {"input_tokens": 40}
        self.assertEqual(_context.usage_tokens(record), 40)

    def test_records_that_give_no_measure(self):
        bad_counts = []
        for value in (-1, True, "5", 1.5, None):
            record = usage(0)
            record["message"]["usage"] = {"input_tokens": 9,
                                          "cache_read_input_tokens": value}
            bad_counts.append(record)
        zero = usage(0)
        zero["message"]["usage"] = {"input_tokens": 0, "output_tokens": 9}
        cases = [
            None, 7, "assistant", [usage(5_000)],
            usage(5_000, sidechain=True),
            usage(5_000, model="<synthetic>"),
            {**usage(5_000), "type": "user"},
            {"type": "assistant", "message": "text"},
            {"type": "assistant", "message": {"model": "model-x"}},
            {"type": "assistant", "message": {"model": "model-x", "usage": [1]}},
            zero, *bad_counts,
        ]
        for record in cases:
            with self.subTest(record=record):
                self.assertIsNone(_context.usage_tokens(record))

    def test_the_nudge_uses_the_shared_rule(self):
        self.assertIs(_nudge._usage_tokens, _context.usage_tokens)
        source = (HOOKS / "_nudge.py").read_text(encoding="utf-8")
        self.assertNotIn("def _usage_tokens", source)


class ScanCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve()
        self.path = self.dir / "transcript.jsonl"

    def write(self, *parts) -> str:
        data = b"".join(part if isinstance(part, bytes) else line(part) for part in parts)
        self.path.write_bytes(data)
        return str(self.path)

    def scan(self, path=OWN, until=None):
        return _context.max_context(str(self.path) if path is OWN else path,
                                    deadline() if until is None else until)

    def assert_scan(self, result, maximum, last, complete, others=0, *, models=None):
        """The three fields. `others` counts the responses of the fixtures' default
        model, `model-x`, which the public-id rule reads as `other`; `models` names the
        whole list instead."""
        measure = None if maximum is None else _context.Measure(maximum, last)
        if models is None:
            models = (("other", others),) if others else ()
        self.assertEqual(result, _context.ContextScan(measure, complete, models))


class TestMaxContext(ScanCase):
    def test_the_maximum_and_the_last_measure_of_a_whole_file(self):
        self.write(user("hi"), usage(100_000), usage(700_000), usage(400_000),
                   user("bye"))
        result = self.scan()
        self.assert_scan(result, 700_000, 400_000, True, 3)
        self.assertEqual((result.measure.maximum, result.measure.last),
                         (700_000, 400_000))

    def test_the_result_holds_a_measure_or_none(self):
        """A last measure with no maximum cannot be built: both come in one Measure."""
        self.assertEqual(_context.Measure._fields, ("maximum", "last"))
        self.assertEqual(_context.ContextScan._fields, ("measure", "complete", "models"))
        self.assertEqual(_context.NO_MEASURE, _context.ContextScan(None, False, ()))
        self.assertEqual(_context.NO_MEASURE.models, ())
        self.write(user("hi"))
        self.assertEqual(self.scan(), _context.ContextScan(None, True, ()))

    def test_a_record_cut_by_a_chunk_edge(self):
        peak = line(usage(900_000, pad="p" * 4000))
        tail = line(usage(100_000))
        # The chunk edge, CHUNK_BYTES from the end, falls in the middle of the peak.
        after = filler(_context.CHUNK_BYTES - len(tail) - len(peak) // 2)
        self.write(user("hi"), filler(300 * 1024), peak, after, tail)
        size = self.path.stat().st_size
        edge = size - _context.CHUNK_BYTES
        start = size - len(tail) - len(after) - len(peak)
        self.assertLess(start, edge)
        self.assertLess(edge, start + len(peak))
        self.assert_scan(self.scan(), 900_000, 100_000, True, 2)

    def test_a_record_longer_than_two_chunks(self):
        long_peak = line(usage(800_000, pad="p" * (2 * _context.CHUNK_BYTES + 500)))
        self.write(usage(50_000), filler(700 * 1024), long_peak, filler(400 * 1024),
                   usage(60_000))
        self.assert_scan(self.scan(), 800_000, 60_000, True, 3)

    def test_the_peak_before_a_compaction_counts(self):
        boundary = {"type": "system", "subtype": "compact_boundary",
                    "compactMetadata": {"trigger": "auto", "preTokens": 812_000}}
        self.write(user("hi"), usage(300_000), usage(812_000), boundary,
                   user("summary"), usage(40_000), usage(55_000))
        self.assert_scan(self.scan(), 812_000, 55_000, True, 4)

    def test_sidechain_and_synthetic_records_are_skipped(self):
        self.write(usage(100_000), usage(900_000, sidechain=True),
                   usage(950_000, model="<synthetic>"), usage(120_000),
                   usage(990_000, sidechain=True))
        self.assert_scan(self.scan(), 120_000, 120_000, True, 2)

    def test_a_user_record_that_holds_the_words_is_ignored(self):
        quoted = user(json.dumps(usage(999_999)))
        shaped = {"type": "user", "usage": usage(999_999)["message"]["usage"],
                  "message": {"role": "user", "content": "assistant", "usage":
                              usage(999_998)["message"]["usage"]}}
        self.assertIn(b'"usage"', line(shaped))
        self.assertIn(b'"assistant"', line(shaped))
        self.write(usage(200_000), quoted, shaped)
        self.assert_scan(self.scan(), 200_000, 200_000, True, 1)

    def test_a_deadline_already_passed_reads_nothing(self):
        self.write(usage(200_000))
        self.assert_scan(self.scan(until=time.monotonic() - 1), None, None, False)

    def test_an_empty_file_is_read_whole(self):
        self.write(b"")
        self.assert_scan(self.scan(), None, None, True)

    def test_a_file_with_no_usage_is_read_whole(self):
        self.write(user("hi"), filler(3 * MB), user("bye"))
        self.assert_scan(self.scan(), None, None, True)

    def test_malformed_lines_give_no_exception(self):
        cut = line(usage(990_000))[:-40] + b"\n"
        deep = (b'{"type": "assistant", "usage": 1, "x": ' + b"[" * 100_000
                + b"]" * 100_000 + b"}\n")
        self.write(b"\xff\xfe not json\n", usage(150_000), cut, deep,
                   b'"assistant" "usage"\n', b"null\n", b"[1, 2]\n", b"\x00\n")
        self.assert_scan(self.scan(), 150_000, 150_000, True, 1)
        self.write(b"not json at all, \"usage\" \"assistant\"")
        self.assert_scan(self.scan(), None, None, True)

    def test_a_last_line_without_a_newline_is_read(self):
        self.write(usage(10_000), json.dumps(usage(20_000)).encode("utf-8"))
        self.assert_scan(self.scan(), 20_000, 20_000, True, 2)


class TestUnusablePaths(ScanCase):
    """No measure, and never a block or an exception."""

    def test_paths_that_give_no_measure(self):
        self.write(usage(500_000))
        fifo = self.dir / "fifo.jsonl"
        os.mkfifo(str(fifo))
        directory = self.dir / "a-dir"
        directory.mkdir()
        cases = {
            "relative": "transcript.jsonl",
            "empty": "",
            "a FIFO": str(fifo),
            "a directory": str(directory),
            "missing": str(self.dir / "missing.jsonl"),
            "a NUL byte": str(self.path) + "\0x",
            "bytes": os.fsencode(str(self.path)),
            "None": None,
            "a number": 7,
        }
        for label, path in cases.items():
            with self.subTest(path=label):
                started = time.monotonic()
                self.assert_scan(self.scan(path=path), None, None, False)
                self.assertLess(time.monotonic() - started, 5)

    def test_an_unreadable_file_gives_no_measure(self):
        if os.geteuid() == 0:
            self.skipTest("root reads a file of mode 000")
        self.write(usage(500_000))
        os.chmod(self.path, 0)
        self.addCleanup(os.chmod, self.path, 0o600)
        self.assert_scan(self.scan(), None, None, False)

    def test_a_read_error_gives_no_measure(self):
        self.write(usage(500_000))
        with mock.patch.object(os, "pread", side_effect=OSError("EIO")):
            self.assert_scan(self.scan(), None, None, False)


class TestALongLine(ScanCase):
    """A line longer than MAX_CARRY_BYTES is dropped, not held: memory stays bounded."""

    def test_the_default_cap(self):
        self.assertEqual(_context.CHUNK_BYTES, MB)
        self.assertEqual(_context.MAX_CARRY_BYTES, 16 * MB)

    def test_a_line_past_the_cap_is_dropped_and_its_neighbours_kept(self):
        huge = line(usage(999_999, pad="p" * (6 * MB)))
        self.write(usage(300_000), usage(700_000), huge, usage(200_000))
        with mock.patch.object(_context, "MAX_CARRY_BYTES", 2 * MB):
            self.assert_scan(self.scan(), 700_000, 200_000, True, 3)
        self.assert_scan(self.scan(), 999_999, 200_000, True, 4)

    def test_the_head_of_a_dropped_line_is_never_read_as_a_line(self):
        """The scan skips to the next line start: here the dropped line's head, up to a
        chunk edge, is a whole usage record."""
        chunk = _context.CHUNK_BYTES
        before = line(usage(300_000)) + line(usage(700_000))
        head = json.dumps(usage(999_999)).encode("utf-8")
        after = line(usage(200_000))
        rest = b"p" * (4 * chunk - len(after) - 1) + b"\n" + after
        self.write(before, head, rest)
        self.assertEqual(self.path.stat().st_size - 4 * chunk, len(before) + len(head))
        with mock.patch.object(_context, "MAX_CARRY_BYTES", 2 * MB):
            self.assert_scan(self.scan(), 700_000, 200_000, True, 3)

    def test_a_line_at_the_file_start_past_the_cap(self):
        self.write(line(usage(999_999, pad="p" * (5 * MB))), usage(200_000))
        with mock.patch.object(_context, "MAX_CARRY_BYTES", 2 * MB):
            self.assert_scan(self.scan(), 200_000, 200_000, True, 1)

    def test_memory_stays_bounded_on_a_file_with_no_newline(self):
        self.write(b'{"type": "assistant", "usage": "' + b"x" * (12 * MB) + b'"}')
        tracemalloc.start()
        try:
            with mock.patch.object(_context, "MAX_CARRY_BYTES", 2 * MB):
                result = self.scan()
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assert_scan(result, None, None, True)
        self.assertLess(peak, 10 * MB)


def slow_pread(seconds):
    real = os.pread

    def read(fd, size, offset):
        time.sleep(seconds)
        return real(fd, size, offset)

    return read


class TestTheParseBudget(ScanCase):
    """A parse starts only when its estimated time fits before the deadline, so one long
    line cannot carry the scan past it. The clock is frozen: only the estimate decides."""

    NOW = 1000.0

    def setUp(self) -> None:
        super().setUp()
        pad = "p" * (_context.MAX_CARRY_BYTES - 4096)
        self.big = line(usage(999_999, pad=pad))
        self.assertLess(len(self.big), _context.MAX_CARRY_BYTES)
        self.write(usage(300_000), self.big, usage(100_000))
        self.estimate = (len(self.big) - 1) / _context.PARSE_BYTES_PER_SECOND

    def frozen_scan(self, time_left):
        with mock.patch.object(time, "monotonic", return_value=self.NOW):
            return self.scan(until=self.NOW + time_left)

    def test_the_rate(self):
        self.assertEqual(_context.PARSE_BYTES_PER_SECOND, 50 * MB)

    def test_a_long_line_with_too_little_time_left_is_not_parsed(self):
        self.assert_scan(self.frozen_scan(0.9 * self.estimate), 100_000, 100_000, False, 1)

    def test_the_same_line_with_enough_time_is_parsed(self):
        self.assert_scan(self.frozen_scan(1.1 * self.estimate), 999_999, 100_000, True, 3)

    def test_a_small_line_needs_almost_no_time(self):
        self.write(usage(300_000), usage(500_000), usage(100_000))
        self.assert_scan(self.frozen_scan(0.001), 500_000, 100_000, True, 3)


class TestTheDeadline(ScanCase):
    def test_a_slow_read_stops_at_the_deadline_with_the_part_read(self):
        chunk = _context.CHUNK_BYTES
        tail = line(usage(200_000)) + line(usage(100_000))
        self.write(usage(900_000), filler(5 * chunk), filler(chunk - len(tail)), tail)
        started = time.monotonic()
        with mock.patch.object(os, "pread", slow_pread(0.1)):
            result = self.scan(until=started + 0.35)
        elapsed = time.monotonic() - started
        self.assert_scan(result, 200_000, 100_000, False, 2)
        self.assertLess(elapsed, 0.35 + 0.1 + 0.3)


OPUS = "claude-opus-5-5"
SONNET = "claude-sonnet-5"
HAIKU = "claude-haiku-4-5"
FABLE = "claude-fable-5-2"
SIX = (OPUS, SONNET, HAIKU, FABLE, "claude-opus-4-1", "claude-sonnet-4-5")
ARN = ("arn:aws:bedrock:us-east-1:123456789012:"
       "application-inference-profile/made-up-profile")


def response(model: str, message_id=None, tokens: int = 100_000, **extra) -> dict:
    """A main-thread assistant record of `model`; `message_id` None leaves the id out."""
    record = usage(tokens, model=model, **extra)
    if message_id is not None:
        record["message"]["id"] = message_id
    return record


def responses(model: str, count: int) -> list:
    """`count` records of `model`, each with no message id, so each counts once."""
    return [response(model) for _ in range(count)]


class TestTheModels(ScanCase):
    """ADR 0051 amendment, decisions 1 to 3: the scan counts the main-thread responses per
    public model id, in the same parse as the context measure."""

    def models(self, *records):
        self.write(*records)
        return self.scan().models

    def test_records_that_share_a_message_id_count_once(self):
        """SC-001: a response streamed as three records is one response."""
        self.assertEqual(self.models(
            response(OPUS, "msg_a"), response(OPUS, "msg_a"), response(OPUS, "msg_a"),
            response(OPUS, "msg_b"), user("go on"),
            response(SONNET, "msg_c"), response(SONNET, "msg_c"),
            response(OPUS, "msg_d"),
        ), ((OPUS, 3), (SONNET, 1)))

    def test_a_record_with_no_message_id_counts_once(self):
        self.assertEqual(self.models(response(HAIKU), response(HAIKU),
                                     response(HAIKU, "msg_a")), ((HAIKU, 3),))

    def test_a_non_string_message_id_counts_the_record_once(self):
        cases = {"an int": 7, "a list": ["msg_a"], "a dict": {"id": "msg_a"},
                 "a bool": True, "a float": 1.5}
        for label, message_id in cases.items():
            with self.subTest(message_id=label):
                self.assertEqual(self.models(
                    response(OPUS, message_id), response(OPUS, message_id),
                    response(SONNET, "msg_a")), ((OPUS, 2), (SONNET, 1)))

    def test_records_the_measure_skips_count_zero(self):
        zero = response(OPUS, "msg_z")
        zero["message"]["usage"] = {"input_tokens": 0, "output_tokens": 9}
        self.assertEqual(self.models(
            response(OPUS, "msg_s", sidechain=True), response(OPUS, sidechain=True),
            response("<synthetic>", "msg_y"), response("<synthetic>"), zero,
            {**response(OPUS, "msg_u"), "type": "user"},
            response(SONNET, "msg_a"),
        ), ((SONNET, 1),))

    def test_the_first_record_seen_from_the_end_decides_a_shared_id(self):
        self.assertEqual(self.models(response(OPUS, "msg_a"), response(SONNET, "msg_a")),
                         ((SONNET, 1),))

    def test_most_responses_first_and_ties_in_the_order_seen_from_the_end(self):
        self.assertEqual(self.models(
            response(HAIKU, "msg_1"), response(OPUS, "msg_2"), response(OPUS, "msg_3"),
            response(FABLE, "msg_4"), response(SONNET, "msg_5"),
        ), ((OPUS, 2), (SONNET, 1), (FABLE, 1), (HAIKU, 1)))

    def test_four_groups_stay_whole(self):
        records = [record for model, count in zip(SIX, (5, 4, 3, 1))
                   for record in responses(model, count)]
        self.assertEqual(self.models(*records),
                         ((OPUS, 5), (SONNET, 4), (HAIKU, 3), (FABLE, 1)))

    def test_six_public_ids_fold_to_four_entries(self):
        """SC-003: the 3 largest stay, and `other` holds the sum of the 3 smallest."""
        counts = (10, 9, 8, 3, 2, 1)
        records = [record for model, count in zip(SIX, counts)
                   for record in responses(model, count)]
        self.assertEqual(self.models(*records),
                         ((OPUS, 10), (SONNET, 9), (HAIKU, 8), ("other", 6)))

    def test_the_rule_s_other_joins_the_folded_other(self):
        records = [record for model, count in zip(SIX[:5], (10, 9, 8, 3, 2))
                   for record in responses(model, count)]
        records += [response(ARN), response("acme-claude-opus-5-5")]
        result = self.models(*records)
        self.assertEqual(result, ((OPUS, 10), (SONNET, 9), (HAIKU, 8), ("other", 7)))
        self.assertEqual([entry[0] for entry in result].count("other"), 1)

    def test_the_rule_s_other_alone_is_one_group(self):
        self.assertEqual(self.models(*responses(OPUS, 3), response(ARN),
                                     response("my-gateway-alias")),
                         ((OPUS, 3), ("other", 2)))

    def test_a_folded_other_larger_than_a_kept_entry_sorts_before_it(self):
        records = [record for model, count in zip(SIX, (10, 9, 5, 4, 4, 4))
                   for record in responses(model, count)]
        self.assertEqual(self.models(*records),
                         (("other", 12), (OPUS, 10), (SONNET, 9), (HAIKU, 5)))

    def test_a_folded_other_tied_with_a_kept_entry_sorts_after_it(self):
        records = [record for model, count in zip(SIX, (10, 9, 6, 3, 2, 1))
                   for record in responses(model, count)]
        self.assertEqual(self.models(*records),
                         ((OPUS, 10), (SONNET, 9), (HAIKU, 6), ("other", 6)))

    def test_a_cut_scan_holds_only_the_tail_s_counts(self):
        chunk = _context.CHUNK_BYTES
        tail = line(response(SONNET, "msg_t1")) + line(response(SONNET, "msg_t2"))
        self.write(*responses(OPUS, 3), filler(5 * chunk), filler(chunk - len(tail)),
                   tail)
        started = time.monotonic()
        with mock.patch.object(os, "pread", slow_pread(0.1)):
            result = self.scan(until=started + 0.35)
        self.assert_scan(result, 100_000, 100_000, False, models=((SONNET, 2),))

    def test_a_hostile_id_counts_as_other_and_leaves_no_trace(self):
        hostile = [ARN, "x" * 10_000, OPUS + "\n", OPUS + "\x00", OPUS + "\x1b",
                   "claude-opus-5-5-zq-marker", 7, None, ["claude-opus-5-5"]]
        records = [response(model, f"msg_{index}")
                   for index, model in enumerate(hostile)]
        records.append({"type": "assistant", "message": {
            "id": "msg_x", "usage": usage(100_000)["message"]["usage"]}})
        self.write(*records)
        result = self.scan()
        self.assert_scan(result, 100_000, 100_000, True,
                         models=(("other", len(hostile) + 1),))
        text = repr(result)
        for raw in ("123456789012", "made-up-profile", "x" * 100, "zq-marker", "msg_"):
            with self.subTest(raw=raw):
                self.assertNotIn(raw, text)
        for name, count in result.models:
            self.assertIsInstance(name, str)
            self.assertIs(type(count), int)


# 17 distinct raw ids: public forms of two cores, and hostile ids that read as `other`.
SEVENTEEN = (
    OPUS, "us.anthropic." + OPUS, "global.anthropic." + OPUS, "anthropic." + OPUS,
    OPUS + "-20990101", OPUS + "@20990101", "apac." + OPUS,
    "eu.anthropic." + OPUS + "-20990101-v1:0",
    SONNET, "us.anthropic." + SONNET, SONNET + "-20990101",
    ARN, "my-gateway-alias", "acme-" + OPUS, OPUS + "\n", OPUS + "\x00", "claude-gpt-5",
)


class TestTheModelMemo(ScanCase):
    """The scan reduces each distinct raw id once, for at most MODEL_MEMO_ENTRIES ids, and
    never keeps an id the 200-character guard refuses. A wrap of `public_model_id` counts
    its calls, so the memo itself stays inside `max_context`."""

    def calls(self, *records):
        """The scan's models, and the calls to `public_model_id` it made."""
        self.write(*records)
        with mock.patch.object(_common, "public_model_id",
                               wraps=_common.public_model_id) as reduce:
            result = self.scan()
        return result.models, reduce.call_count

    def test_the_cap(self):
        self.assertEqual(_context.MODEL_MEMO_ENTRIES, 16)
        self.assertEqual(len(set(SEVENTEEN)), 17)

    def test_seventeen_ids_count_as_with_no_memo(self):
        records = [response(model) for model in SEVENTEEN for _ in range(3)]
        expected = {}
        for model in SEVENTEEN:
            core = _common.public_model_id(model)
            expected[core] = expected.get(core, 0) + 3
        self.assertEqual(expected, {OPUS: 24, SONNET: 9, "other": 18})
        models, _ = self.calls(*records)
        self.assertEqual(models, ((OPUS, 24), ("other", 18), (SONNET, 9)))
        self.assertEqual(dict(models), expected)

    def test_ids_past_the_cap_are_reduced_on_each_sight(self):
        """Read from the end, the last 16 ids fill the memo: one call each. The first id
        of the file comes 17th, so each of its 3 records calls again."""
        records = [response(model) for model in SEVENTEEN for _ in range(3)]
        _, calls = self.calls(*records)
        self.assertEqual(calls, 16 + 3)

    def test_ids_under_the_cap_are_reduced_once(self):
        records = [response(model) for model in SEVENTEEN[:16] for _ in range(3)]
        _, calls = self.calls(*records)
        self.assertEqual(calls, 16)

    def test_an_id_the_guard_refuses_is_never_kept(self):
        """An id over 200 characters and a non-string id: every sight calls the rule."""
        long_id = OPUS + "-" + "1" * 200
        self.assertGreater(len(long_id), _common.MAX_MODEL_ID_CHARS)
        records = [response(model) for model in (long_id, ["x"], None, 7, OPUS)
                   for _ in range(3)]
        models, calls = self.calls(*records)
        self.assertEqual(models, (("other", 12), (OPUS, 3)))
        self.assertEqual(calls, 4 * 3 + 1)

    def test_an_id_of_200_characters_is_kept(self):
        at_bound = "x" * _common.MAX_MODEL_ID_CHARS
        _, calls = self.calls(*[response(at_bound) for _ in range(3)])
        self.assertEqual(calls, 1)

    def test_each_scan_starts_with_an_empty_memo(self):
        records = [response(model) for model in SEVENTEEN[:4] for _ in range(2)]
        self.assertEqual(self.calls(*records)[1], 4)
        self.assertEqual(self.calls(*records)[1], 4)


if __name__ == "__main__":
    unittest.main()
