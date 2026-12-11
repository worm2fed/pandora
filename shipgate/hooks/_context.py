"""The session's context, measured from its transcript: the per-record rule the handoff
nudge (ADR 0022) and the SessionEnd record (ADR 0051) share, and the SessionEnd scan.

A transcript is untrusted input. It is opened non-blocking, read only when it is a regular
file, and a line is parsed only when it can hold an assistant record's usage. Only numbers
leave this module.
"""

from __future__ import annotations

import os
from collections import namedtuple

CHUNK_BYTES = 1024 * 1024
# A line longer than this is no usage record in practice. The scan drops it, so memory
# stays bounded on any file.
MAX_CARRY_BYTES = 16 * 1024 * 1024
# A conservative parse rate: a parse starts only when its estimate fits before the
# deadline. The slowest line shape measured, many small objects in one 15 MB line, parsed
# at about 150 MB/s (Python 3.9 and 3.15, #85).
PARSE_BYTES_PER_SECOND = 50 * 1024 * 1024

# The largest context the scan read, and the last one (the first found from the end).
# Only `max_context` builds one, so `last <= maximum` holds.
Measure = namedtuple("Measure", ("maximum", "last"))
# `measure` is a Measure, or None when the scan read no usage record; `complete` is true
# only when the scan reached the start of the file.
ContextScan = namedtuple("ContextScan", ("measure", "complete"))
NO_MEASURE = ContextScan(None, False)


def usage_tokens(record):
    """Context tokens of one main-thread assistant record, or None."""
    if not isinstance(record, dict) or record.get("type") != "assistant":
        return None
    if record.get("isSidechain") is True:
        return None
    message = record.get("message")
    if not isinstance(message, dict) or message.get("model") == "<synthetic>":
        return None
    usage = message.get("usage")
    if not isinstance(usage, dict):
        return None
    total = 0
    for key in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"):
        value = usage.get(key, 0)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            return None
        total += value
    return total or None


def _scan(maximum, last, complete):
    return ContextScan(None if last is None else Measure(maximum, last), complete)


def max_context(path, deadline):
    """The session's maximum and last context in the transcript at `path`, scanned from
    the end backwards in CHUNK_BYTES reads until the start or `deadline` (a
    `time.monotonic()` value), as a ContextScan.

    The maximum takes in every record the scan read, the ones before a compaction too. A
    line is parsed only when its estimated parse time fits before the deadline. A cut scan
    keeps what it found and says it is not complete. A path that is not an absolute
    `str`, a file that is not regular, and any read error give NO_MEASURE.
    """
    import json
    import stat
    import time

    if not isinstance(path, str) or not os.path.isabs(path):
        return NO_MEASURE
    fd = None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            return NO_MEASURE
        maximum = last = None
        position = info.st_size
        carry = b""  # the end of a line whose start lies before `position`
        dropping = False  # the line in `carry` passed MAX_CARRY_BYTES
        while position > 0:
            if time.monotonic() >= deadline:
                return _scan(maximum, last, False)
            start = max(0, position - CHUNK_BYTES)
            chunk = os.pread(fd, position - start, start)
            if len(chunk) != position - start:
                return _scan(maximum, last, False)  # the file shrank
            position = start
            if dropping:
                newline = chunk.rfind(b"\n")
                if newline < 0:
                    continue
                chunk, dropping = chunk[:newline], False
            else:
                chunk += carry
            lines = chunk.split(b"\n")
            carry = lines.pop(0) if position > 0 else b""
            for line in reversed(lines):
                if b'"usage"' not in line or b'"assistant"' not in line:
                    continue
                if time.monotonic() + len(line) / PARSE_BYTES_PER_SECOND >= deadline:
                    return _scan(maximum, last, False)
                try:
                    tokens = usage_tokens(json.loads(line.decode("utf-8", "replace")))
                except (ValueError, RecursionError):
                    continue
                if tokens is None:
                    continue
                if last is None:
                    last = tokens
                if maximum is None or tokens > maximum:
                    maximum = tokens
            if len(carry) > MAX_CARRY_BYTES:
                carry, dropping = b"", True
        return _scan(maximum, last, True)
    except (OSError, ValueError, OverflowError):
        return NO_MEASURE
    finally:
        if fd is not None:
            os.close(fd)
