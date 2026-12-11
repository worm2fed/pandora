#!/usr/bin/env python3
"""SessionEnd hook — record the session's maximum context as one journal row (ADR 0051).

Claude Code waits for this hook at exit, at `/clear` and at an interactive `/resume`, and
SessionEnd hooks share a 1.5 s budget (`core.json` sets no `timeout`, so the default stays).
A project with no journal pays one stat walk: no stdin read, no transcript read, no
manifest read, no process. In a journaled project the hook scans the transcript from the
end backwards for at most SCAN_SECONDS and appends one `session-ended` row to the meta
stream: the session id, the end reason, the maximum and the last context in tokens,
whether the whole transcript was read, the responses per public model id, and the
version in the plugin's own manifest (#142). Beside numbers, only model ids that pass
`public_model_id` and that version leave the hook: no text, path, message id or other
model id of the transcript. It prints nothing and never blocks.
"""

from __future__ import annotations

import time

START = time.monotonic()

import os  # noqa: E402
import sys  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _common import (  # noqa: E402
    append_event,
    likely_journaled,
    plugin_version,
    read_hook_input,
    resolve_project,
    safe_main,
)

META_STREAM = "shipgate"
# `SessionEndReason` in scripts/_journal/vocab.py (a test holds the two equal).
REASONS = ("clear", "resume", "logout", "prompt_input_exit", "other")
SCAN_SECONDS = 0.8
# The end of the hook's share of the 1.5 s budget: the rest covers the process start and
# exit, which START does not see.
BUDGET_SECONDS = 1.3
MIN_APPEND_SECONDS = 0.05


def main() -> None:
    if likely_journaled() is None:
        sys.exit(0)

    payload = read_hook_input()
    project = resolve_project(payload)
    if project is None:
        sys.exit(0)

    from _common import SESSION_ID_RE

    session = payload.get("session_id")
    if not isinstance(session, str) or not SESSION_ID_RE.match(session):
        sys.exit(0)
    reason = payload.get("reason")
    if not isinstance(reason, str) or reason not in REASONS:
        reason = "other"

    plugin = plugin_version()

    from _context import max_context

    scan = max_context(payload.get("transcript_path"), START + SCAN_SECONDS)
    data = {"session": session, "reason": reason}
    if scan.measure is not None:
        data["context_max"] = scan.measure.maximum
        data["context_last"] = scan.measure.last
    data["complete"] = scan.complete
    if scan.models:
        data["models"] = [{"id": model, "responses": count}
                          for model, count in scan.models]
    data["plugin"] = plugin

    left = START + BUDGET_SECONDS - time.monotonic()
    if left < MIN_APPEND_SECONDS:
        sys.exit(0)
    append_event(project, META_STREAM, "session-ended", data, timeout=left)


if __name__ == "__main__":
    safe_main(main)
