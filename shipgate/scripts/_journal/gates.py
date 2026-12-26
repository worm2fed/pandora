"""Each event type's precondition on the journal (rules v1)."""

from __future__ import annotations

import json
import os
import shlex
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, get_args

from .vocab import (
    BUILD_EVIDENCE_TYPES, CLOSEOUT_CHOSEN_PLACEHOLDER, CLOSEOUT_QUESTION_PLACEHOLDER,
    CommitGo, Disposition, GATE_WAIVED, GateViolation, GoGate, InfraError,
    NEEDS_CLARIFICATION, PHASE_ORDER, PublishHoldReason, ReviewVerdict, SCREENS_WAIVED,
    SESSION_ENV, TASK_ID_RE, UsageError,
)
from .plugin import (
    _db_file, _journal_command, _request_command, _suggest,
    CONFIRMING_QUESTION_PLACEHOLDER, digest_step, GATE_QUESTION_PLACEHOLDER, NO_COMMAND,
    waiver_command,
)
from .text import (
    _clip, _count_or_none, _in_backticks, _short_ts, _vocabulary_map, _waiver_reason,
)
from .store import Event, read_events
from .sessions import _actor_session, RETIRED_READ_MARKER
from .approval import (
    commit_go_scope, ended_go_clause, Go, GO_ROW_TYPES, publish_authorization, refusing_go,
)
from .fold import (
    _finding_key, _last_phase_spelling, _position_dispositions, fold_stream, folded_phase,
    is_lead_mark, is_lead_stream,
)
from .artifacts import _resolve_artifact, plan_paths
from .project import project_settings, require_setting
from .screens import evidence_root, project_key, stream_dir_name, task_screen_state


def _validate_clarify_passed(
    conn: sqlite3.Connection, stream: str, data: Dict[str, Any], project_dir: Path
) -> None:
    prd = data.get("prd")
    if not isinstance(prd, str) or not prd:
        raise GateViolation(
            "clarify-passed requires data.prd naming the PRD file that was cleared"
        )
    path = _resolve_artifact(project_dir, prd)
    if not path.is_file():
        raise GateViolation(f"clarify-passed: PRD not found at {path}")
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise InfraError(f"cannot read PRD {path}: {exc}") from exc
    count = text.count(NEEDS_CLARIFICATION)
    if count:
        raise GateViolation(
            f"clarify-passed: {path} still contains {count} "
            f"{NEEDS_CLARIFICATION} marker(s)"
        )


def _passing_verify_runs(conn: sqlite3.Connection, stream: str) -> List[Event]:
    return [
        event
        for event in read_events(conn, stream=stream, types=("verify-run",))
        if event.data.get("outcome") == "pass"
    ]


def _validate_task_done(
    conn: sqlite3.Connection, stream: str, data: Dict[str, Any], project_dir: Path
) -> None:
    task_id = data.get("task_id")
    if not isinstance(task_id, str) or not task_id:
        raise GateViolation("task-done requires data.task_id")
    if not any(
        isinstance(event.data.get("task_ids"), list) and task_id in event.data["task_ids"]
        for event in _passing_verify_runs(conn, stream)
    ):
        raise GateViolation(
            f"task-done {task_id}: no prior verify-run with outcome=pass in stream "
            f"{stream!r} names it in data.task_ids"
        )
    _validate_screens(conn, stream, task_id, project_dir)


SCREENS_NOTE_PLACEHOLDER = "<why no screenshot can be taken>"


def _validate_screens(
    conn: sqlite3.Connection, stream: str, task_id: str, project_dir: Path
) -> None:
    """ADR 0031: with ``ui.globs`` set, a UI task is done with a registered screenshot
    newer than the stream's ``design-committed`` at every set width, or with a
    ``screens-waived`` deviation that names it. A task that is not UI passes. A ``ui``
    value outside its set refuses the append (exit 2), whatever the task."""
    resolved = project_settings(project_dir)
    globs = require_setting(resolved, "ui.globs")
    if not globs:
        return
    widths = require_setting(resolved, "ui.widths")
    capture = require_setting(resolved, "ui.capture")
    entry = task_screen_state(conn, stream, task_id, project_dir, globs, widths)
    if entry is None or entry["waived"] is not None or not entry["missing"]:
        return
    raise GateViolation(_screens_refusal(conn, stream, task_id, entry["missing"],
                                         capture is not None))


def _screens_refusal(conn: sqlite3.Connection, stream: str, task_id: str,
                     missing: List[int], capture: bool) -> str:
    db = _db_file(conn)

    def command(*args: str) -> str:
        line = _journal_command(db, *args) if db is not None else None
        return line or NO_COMMAND

    head = (f"task-done {task_id}: {task_id} is a UI task (a path on its Build Plan "
            "line matches ui.globs) and ")
    if evidence_root() is None:
        lines = [head + "there is no evidence root (set CLAUDE_CONFIG_DIR or HOME)."]
    elif stream_dir_name(stream) is None:
        lines = [head + "no evidence directory can exist for this stream (the stream "
                 "name cannot name one)."]
    elif project_key(conn) is None:
        lines = [head + "no evidence directory can exist for this stream (the journal "
                 "has no file)."]
    else:
        lines = [
            head + "misses a screenshot newer than its design-committed at "
            + ", ".join(str(width) for width in missing) + ".",
            "Take each missing width with the browser tool you have, read the files and "
            "compare them with the PRD's reference, then register them:",
            "  " + command("screens", "--stream=" + stream, "--task", task_id,
                           "--file", "<png>"),
        ]
        if capture:
            lines.append("  " + command("screens", "--stream=" + stream, "--task",
                                        task_id, "--url", "<url>"))
    waiver = _suggest(db, stream, "deviation", {
        "kind": SCREENS_WAIVED, "task_ids": [task_id], "note": SCREENS_NOTE_PLACEHOLDER,
    }) if db is not None else None
    lines += ["If no screenshot can be taken, record why (the user reads the reason in "
              "the publish digest):", "  " + (waiver or NO_COMMAND)]
    return "\n".join(lines)


# How many Build Plan lines a design-committed refusal lists.
_PLAN_ERRORS_SHOWN = 10


def _validate_design_committed(
    conn: sqlite3.Connection, stream: str, data: Dict[str, Any], project_dir: Path
) -> None:
    """ADR 0031: with ``ui.globs`` set, each Build Plan task line names its paths in
    backticks after ``file(s):``, or says ``file(s): none``, because the task-done gate
    computes a UI task from them, and each task id is ``T`` and ASCII digits, the ids
    ``screens --task`` takes. A worklog that cannot be read passes with a warning: no
    task of it is UI. A ``ui.globs`` outside its set refuses the append (exit 2)."""
    if not require_setting(project_settings(project_dir), "ui.globs"):
        return
    ref = data.get("worklog")
    if not isinstance(ref, str) or not ref:
        return
    path = _resolve_artifact(project_dir, ref)
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except (OSError, ValueError):  # a NUL byte in the ref is a ValueError
        shown = str(path) if str(path).isprintable() else repr(str(path))
        print(f"warning: design-committed: {shown} cannot be read, so no task is UI",
              file=sys.stderr)
        return
    bad: List[str] = []
    for item in plan_paths(text):
        where = f"{ref}:{item['line']}: {item['id']}"
        if TASK_ID_RE.fullmatch(item["id"]) is None:
            bad.append(f"{where} is not T and ASCII digits")
        if item["error"]:
            bad.append(f"{where} {item['error']}")
    if not bad:
        return
    lines = ["design-committed: the Build Plan names each task's paths when ui.globs "
             "is set:"]
    lines += bad[:_PLAN_ERRORS_SHOWN]
    if len(bad) > _PLAN_ERRORS_SHOWN:
        lines.append(f"and {len(bad) - _PLAN_ERRORS_SHOWN} more")
    raise GateViolation("\n".join(lines))


def _validate_phase_entered(
    conn: sqlite3.Connection, stream: str, data: Dict[str, Any]
) -> None:
    phase = data.get("phase")
    if not isinstance(phase, str) or not phase:
        raise GateViolation("phase-entered requires data.phase")
    if phase not in PHASE_ORDER:
        raise GateViolation(
            f"phase-entered: unknown phase {phase!r}; declared order is "
            + ", ".join(PHASE_ORDER)
        )
    target = PHASE_ORDER.index(phase)

    recorded = folded_phase(conn, stream)
    previous = PHASE_ORDER.index(recorded) if recorded is not None else -1

    # Backward and same-phase transitions are always legal (review -> implement
    # is a normal loop). So is a single step forward.
    if target - previous <= 1:
        return

    intervening = PHASE_ORDER[previous + 1: target]
    declared = data.get("skipped")
    declared_set = set(declared) if isinstance(declared, list) else set()
    unnamed = [name for name in intervening if name not in declared_set]
    if unnamed:
        # A stream whose only recorded phase is unusable folds to None, which reads as
        # "nothing recorded" and turns any append into a jump from the start. Say which
        # spelling was ignored, or the refusal looks like a bug in the caller.
        spelled = _last_phase_spelling(conn, stream) if recorded is None else None
        raise GateViolation(
            "phase-entered {target}: forward jump skips {n} phase(s); list them in "
            "data.skipped. Missing: {missing}{hint}".format(
                target=phase,
                n=len(intervening),
                missing=", ".join(unnamed),
                hint=(
                    f" (the last recorded phase-entered spelled it {spelled!r}, "
                    "which is not in the declared order)"
                ) if spelled is not None else "",
            )
        )


def _validate_review_verdict(
    conn: sqlite3.Connection, stream: str, data: Dict[str, Any]
) -> None:
    """A ``ready`` verdict needs fresh verify evidence, then no open ``fixing`` key.

    The evidence check comes first: a verdict without it is refused whatever its
    findings. ``--force`` skips both; ``append_event`` asks a reason for skipping the
    second (``_require_closure_reason``).
    """
    if data.get("verdict") != "ready":
        return
    task_dones = read_events(conn, stream=stream, types=("task-done",))
    last_task_done_seq = max((e.seq for e in task_dones), default=0)
    if not any(
        event.seq > last_task_done_seq for event in _passing_verify_runs(conn, stream)
    ):
        raise GateViolation(
            "review-verdict=ready requires a verify-run with outcome=pass recorded "
            f"after the last task-done in stream {stream!r}"
        )
    open_keys, round_number = open_fixing_keys(conn, stream, data)
    if open_keys:
        raise GateViolation(
            _open_fixing_message(stream, open_keys, round_number)
            + " — or append the verdict with --force and a --force-reason"
        )


# How many open keys a refusal lists, and puts in its closing row.
_OPEN_KEYS_SHOWN = 10


def open_fixing_keys(
    conn: sqlite3.Connection, stream: str, data: Dict[str, Any]
) -> Tuple[List[str], int]:
    """The keys a verdict with payload ``data`` would leave at ``fixing``, and a round.

    The fold is ``position``'s (``_position_dispositions`` over the stream's events and
    its verdicts in the vocabulary); this verdict's own ``dispositions`` then apply on
    top, each key as ``_finding_key`` leaves it. The keys come in fold order. The round
    is the highest ``round`` of the ``review-disposition`` events that set the first
    ``_OPEN_KEYS_SHOWN`` of them to ``fixing``, or 1 when none of those carries a
    non-negative integer one.
    """
    events = read_events(conn, stream=stream)
    verdicts = [
        e for e in events
        if e.type == "review-verdict"
        and e.data.get("verdict") in get_args(ReviewVerdict)
    ]
    folded = _position_dispositions(events, verdicts)
    states = {key: entry["state"] for key, entry in folded.items()}
    own = _vocabulary_map(data.get("dispositions"), get_args(Disposition))
    for key, state in own.items():
        states[_finding_key(key)] = state
    open_keys = [key for key, state in states.items() if state == "fixing"]
    setters = {folded[key]["seq"] for key in open_keys[:_OPEN_KEYS_SHOWN]}
    # An older release could store any round; a read never fails on one (#124).
    rounds = [_count_or_none(e.data.get("round")) for e in events if e.seq in setters]
    return open_keys, max((r for r in rounds if r is not None), default=1)


def _open_fixing_message(stream: str, open_keys: List[str], round_number: int) -> str:
    """The refusal's body: the open keys and the ``review-disposition`` that closes them."""
    shown = open_keys[:_OPEN_KEYS_SHOWN]
    more = len(open_keys) - len(shown)
    closing = json.dumps(
        {"round": round_number, "dispositions": {key: "fixed" for key in shown}}
    )
    return (
        f"review-verdict=ready in stream {stream!r} leaves {len(open_keys)} finding(s) "
        "at fixing: " + ", ".join(shown) + (f" and {more} more" if more > 0 else "")
        + ". Close each one (fixed, rejected or deferred) before the verdict, or in the "
        "verdict's own dispositions map: `journal.py append --stream "
        f"{shlex.quote(stream)} --type review-disposition --data {shlex.quote(closing)}`"
        " (write rejected or deferred where that is the state)"
    )


def _require_closure_reason(
    conn: sqlite3.Connection,
    stream: str,
    event_type: str,
    data: Dict[str, Any],
    force_reason: Optional[str],
) -> None:
    """Refuse ``--force`` without a reason on a ``ready`` verdict over open ``fixing``.

    ``--force`` skips ``validate_gate``, so this is the one check left on that path
    (ADR 0014, amended 0.23.0), the same pattern as ``check_payload_size``.
    """
    if force_reason or event_type != "review-verdict" or data.get("verdict") != "ready":
        return
    open_keys, round_number = open_fixing_keys(conn, stream, data)
    if open_keys:
        raise UsageError(
            "--force on " + _open_fixing_message(stream, open_keys, round_number)
            + " — --force needs --force-reason saying why the verdict leaves them open"
        )


MR_OPENED_REFUSAL = (
    "mr-opened in stream {stream} needs, recorded after the last task-done, either the "
    "newest review-verdict, with verdict=ready and not forced, or the user's publish "
    "go: a gate-decision with gate=publish, raised_by=user and decision=publish, marked "
    "with source question|prompt|dialog|shell. The recorder writes `question` when the "
    "user answers the publish question and `prompt` when the user types `publish`; the "
    "HUD's publish dialog writes `dialog`; the user's own `!` command writes `shell`. "
    "{ended}"
    "Record the review's outcome, or record a go-requested{request} and ask the user. "
    "{digest} "
    "When the user's reply was no exact go, record a new go-requested the same way and "
    "ask one confirming question with the header `Publish` and `Publish` as the first "
    "option. --force does not waive this."
)


# The briefed-pass holds (ADR 0023 amendment C6): what each says about the stream, and
# the parts its texts share. `authorize`, `mr-opened`, `position` and `handoff` print them.
_SECURITY_HOLD_CONDITION: Dict[PublishHoldReason, str] = {
    "security-review": (
        "records a briefed security pass and no ready built-in /security-review verdict "
        "since its last task-done"),
    "not-ready": (
        "records a briefed security pass, and its newest review-verdict since its last "
        "task-done is not-ready"),
    "builtin-finding": (
        "records a briefed security pass, and a built-in /security-review run found "
        "something and no ready built-in verdict came after it"),
}
_BUILTIN_REVIEW = '"security_review": {"kind": "builtin", "ref": "<sha>", "files": <n>}'
_BUILTIN_RECORD = "record its verdict with " + _BUILTIN_REVIEW
# A ready verdict of another kind leaves a built-in finding open (`builtin-finding`).
_NOT_READY_STEPS = (
    "No waiver lifts this hold. Fix the finding in a fix round: the fix, its task-done, "
    "the re-review, and the built-in /security-review on the fix commit. If the finding "
    "is a false positive, record a new ready verdict that closes it as rejected. When the "
    "built-in /security-review found it, give that verdict the built-in run's "
    + _BUILTIN_REVIEW + "."
)
# Each follows "run" or "Run".
_FINDING_RUN = (
    " the built-in /security-review on the fix commit and " + _BUILTIN_RECORD
    + ". If its finding is a false positive, close it as rejected in that ready verdict."
)
_SKIPPED_RUN = (
    " the built-in /security-review on the commit and " + _BUILTIN_RECORD
    + "; a finding is a not-ready verdict and a fix round."
)
_OWN_COMMAND = "The user can still run the command with their own `!` command."
SECURITY_HOLD_NEVER = "Never record a go or a waiver on the user's behalf."
_SECURITY_HOLD_SENTENCE: Dict[PublishHoldReason, str] = {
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
# The one-line way forward of each hold, for `position` and `handoff` (FR-012). `handoff`
# clips the whole line, `publish ` and `security_hold_text`, to `BRIEF_LINE_CHARS`: a longer
# value would cut `SECURITY_HOLD_NEVER`.
SECURITY_HOLD_LINE: Dict[PublishHoldReason, str] = {
    "security-review": "a built-in /security-review on the commit, or the user's waiver",
    "builtin-finding": "a ready built-in /security-review on the fix commit; no waiver",
    "not-ready": "a fix round or a ready verdict that rejects the finding; no waiver",
}


def security_hold_text(reason: PublishHoldReason) -> str:
    """A held ``publish`` with a briefed-pass hold, on one line: its name, its way
    forward and the never clause. `position` prints it; `handoff` prints it after
    ``publish``."""
    return f"held ({reason}): waits for {SECURITY_HOLD_LINE[reason]}. {SECURITY_HOLD_NEVER}"


def _waiver_clause(db_path: Optional[Path], stream: str) -> str:
    """Who waives a skipped built-in run, and the user's own `!` command for it."""
    command = None if db_path is None else waiver_command(db_path, stream)
    shown = (
        f"their own `!` command: `{command}`." if command else
        'their own `!` command, an append of a gate-decision with "gate": '
        '"security-review", "decision": "waived", "raised_by": "user" and "source": '
        '"shell" by --actor user.'
    )
    return ('Only the user waives the built-in run: with "Publish without the built-in '
            'review" in the shipgate-hud publish dialog, or with ' + shown)


def _security_hold_message(
    db_path: Optional[Path], stream: str, hold: PublishHoldReason
) -> str:
    """`authorize`'s text for a stream with the user's publish go and a briefed-pass hold
    (ADR 0023 C6). Only the skipped-run text prints the waiver command."""
    condition = _SECURITY_HOLD_CONDITION[hold]
    head = f"shipgate held this publish: stream {stream!r} {condition}."
    if hold == "not-ready":
        body = f"{_NOT_READY_STEPS} {_OWN_COMMAND}"
    elif hold == "builtin-finding":
        body = ("No waiver lifts this hold. If this line also commits, run the commit on "
                f"its own first. Then run{_FINDING_RUN} {_OWN_COMMAND}")
    else:
        body = ("If this line also commits, run the commit on its own first: the user's "
                f"publish go covers it. Then run{_SKIPPED_RUN} "
                f"{_waiver_clause(db_path, stream)} If the user has just chosen that "
                "option in the dialog for this command, run the command once more.")
    return f"{head} {body} {SECURITY_HOLD_NEVER}"


def _security_hold_sentence(hold: PublishHoldReason) -> str:
    """The sentence a no-go text gains on a stream with a briefed-pass hold (C5)."""
    return _SECURITY_HOLD_SENTENCE[hold]


def _mr_opened_security_refusal(
    db_path: Optional[Path], stream: str, hold: PublishHoldReason
) -> str:
    """`mr-opened`'s refusal under a briefed-pass hold (ADR 0023 C7)."""
    condition = _SECURITY_HOLD_CONDITION[hold]
    head = f"mr-opened in stream {stream!r} is held: the stream {condition}."
    if hold == "not-ready":
        body = _NOT_READY_STEPS
    elif hold == "builtin-finding":
        body = f"No waiver lifts this hold. Run{_FINDING_RUN}"
    else:
        body = f"Run{_SKIPPED_RUN} {_waiver_clause(db_path, stream)}"
    return f"{head} {body} {SECURITY_HOLD_NEVER} --force does not waive this."


def _validate_mr_opened(
    conn: sqlite3.Connection, stream: str, data: Dict[str, Any]
) -> None:
    events = read_events(conn, stream=stream, types=GO_ROW_TYPES)
    publish = publish_authorization(events)
    if publish["kind"] == "authorized":
        return
    db_path = _go_db_path(conn, stream)
    if "reason" in publish:
        raise GateViolation(_mr_opened_security_refusal(db_path, stream, publish["reason"]))
    ended = ended_go_clause(events, "publish")
    raise GateViolation(MR_OPENED_REFUSAL.format(
        stream=repr(stream),
        ended=(f"On this stream {ended}. The go must be in force. " if ended else ""),
        request=_in_backticks(None if db_path is None else _request_command(
            db_path, stream, "publish", GATE_QUESTION_PLACEHOLDER
        )),
        # The stream's own digest command where a go request can follow (#149).
        digest=digest_step(db_path, stream),
    ))


def _validate_waiver(data: Dict[str, Any]) -> None:
    """A `deviation` of kind ``gate-waived`` clears Stop gate findings (ADR 0020), and
    one of kind ``screens-waived`` stands in for a UI task's screenshots (ADR 0031), so
    each names the tasks it waives and gives a reason. Any other deviation passes.
    `--force` does not skip this: a waiver with no reason is not a waiver, and its
    readers take it as none."""
    kind = data.get("kind")
    if kind not in (GATE_WAIVED, SCREENS_WAIVED):
        return
    task_ids = data.get("task_ids")
    if (not isinstance(task_ids, list) or not task_ids
            or not all(isinstance(t, str) and t for t in task_ids)):
        raise GateViolation(
            f"a {kind} deviation names the tasks it waives: data.task_ids is a "
            "non-empty list of task ids"
        )
    if _waiver_reason(data) is None:
        raise GateViolation(
            f"a {kind} deviation says why: write the reason in data.note, in place "
            "of an empty note or a <...> placeholder"
        )


# What `append` says to a read go: the flow asks one confirming question instead (#52).
READ_GO_REFUSAL = (
    "gate-decision: the marker `read` is retired (ADR 0023, amendment). The model records "
    "no go in any form. When the user's reply was no exact go, record a new go-requested "
    "for the gate{request}, then ask one confirming question with the header `Commit` or "
    "`Publish` and the gate word as the first option: the recorder hook records the "
    "click. {digest} --force does not waive this."
)


def _refuse_read_go(
    conn: sqlite3.Connection, stream: str, event_type: str, data: Dict[str, Any]
) -> None:
    """Refuse 0.28.0's read go, on the forced path too (#52, ADR 0023 amendment A3).

    It runs before the shape check, so the refusal names the confirming question and not
    only the closed list of markers. ``source`` is read trimmed and in any case. When the
    row names a commit or publish gate (``gate``, or its alias ``kind``), the refusal
    prints the go request for it (#55).
    """
    source = data.get("source")
    if (
        event_type == "gate-decision"
        and isinstance(source, str)
        and source.strip().casefold() == RETIRED_READ_MARKER
    ):
        gate = data.get("gate") or data.get("kind")
        gate = gate.strip().casefold() if isinstance(gate, str) else ""
        db_path = _go_db_path(conn, stream) if gate in get_args(GoGate) else None
        raise GateViolation(READ_GO_REFUSAL.format(
            request=_in_backticks(None if db_path is None else _request_command(
                db_path, stream, gate, CONFIRMING_QUESTION_PLACEHOLDER
            )),
            # The stream's own digest command where a go request can follow (#149).
            digest=digest_step(db_path, stream),
        ))


def _refuse_closeout_placeholders(event_type: str, data: Dict[str, Any]) -> None:
    """Refuse the close-out record as ``closeout`` printed it: a placeholder is no
    decision of the user's. On the forced path too."""
    if event_type != "gate-decision":
        return
    held = [key for key, placeholder in (("question", CLOSEOUT_QUESTION_PLACEHOLDER),
                                         ("decision", CLOSEOUT_CHOSEN_PLACEHOLDER))
            if isinstance(data.get(key), str) and data[key].strip() == placeholder]
    if held:
        raise GateViolation(
            f"gate-decision: {' and '.join(held)} still "
            f"{'holds' if len(held) == 1 else 'hold'} the close-out placeholder. "
            "Put the question you asked and the steps the user chose in their place"
        )


def _validate_own_session(
    conn: sqlite3.Connection, event_type: str, data: Dict[str, Any], actor: str,
    raw_actor: Optional[str] = None,
) -> None:
    """A go request counts for the session that appends it (§4).

    Its actor label says which session that is. When the shell names the appending
    session (``CLAUDE_CODE_SESSION_ID``), a label that names another session is refused,
    with or without ``--force``: it would let one session ask in another's name, and
    that session's next reply would answer it.
    """
    if event_type != "go-requested":
        return
    if "session" in data:
        raise GateViolation(
            f"{event_type}: data.session is not taken; the journal records the session "
            "that appends the row"
        )
    running = os.environ.get(SESSION_ENV, "").strip()
    if not running:
        if raw_actor and "@" in raw_actor and raw_actor.partition("@")[2]:
            raise GateViolation(
                f"{event_type}: the actor label names a session, but "
                f"{SESSION_ENV} is empty, so no one can check it. Append it from the "
                "session's own shell, with no label"
            )
        return
    named = _actor_session(conn, actor)
    if named is not None and named != running:
        raise GateViolation(
            f"{event_type}: the actor label names another session ({named}) than the "
            f"one appending ({running}); a session asks only in its own name — drop the "
            "label"
        )


# The in-force refusal (ADR 0023 B7). The question is a row's own text.
IN_FORCE_REFUSAL = (
    "go-requested: stream {stream} already holds the user's commit go, so nothing was "
    "written. The go is seq {seq} of {at}{question}. {ends} Commit now, and ask the user "
    "nothing. If another session works on this stream, tell it that its commit passes. "
    "--force does not waive this. A user who wants a go for each commit sets `commit_go: "
    "commit` in a settings file. Never set it on their behalf."
)
_EVERY_GO_ENDS = (
    "when the stream is suspended, finished or started again, or at a later reply that is "
    "no exact go."
)
_TASK_SCOPE_ENDS = f"It ends at the stream's next task-done, or {_EVERY_GO_ENDS}"
_BUILD_SCOPE_ENDS = (
    "It ends when the stream leaves implement, at a deviation of kind scope or "
    f"plan-change, {_EVERY_GO_ENDS}"
)


def _in_quotes(text: str) -> str:
    """A row's own TEXT for the refusal: one clipped line, with `?` for each character that
    does not print and `'` for each `"`, so it cannot end a quotation."""
    return "".join(c if c.isprintable() else "?" for c in _clip(text)).replace('"', "'")


def _in_force_refusal(stream: str, go: Go) -> str:
    event = go.event
    question = event.data.get("question")
    shown = _in_quotes(question) if isinstance(question, str) else ""
    return IN_FORCE_REFUSAL.format(
        stream=repr(stream), seq=event.seq, at=_in_quotes(_short_ts(event.ts)).replace("T", " ", 1),
        question=f', for "{shown}"' if shown else "",
        ends=_BUILD_SCOPE_ENDS if go.kind == "build-scope commit" else _TASK_SCOPE_ENDS,
    )


def _validate_go_request(
    conn: sqlite3.Connection, stream: str, data: Dict[str, Any], commit_go: CommitGo,
) -> None:
    """A go request puts a gate of a live stream to the user (ADR 0023 §3). A stream
    with no events, or a finished one, has nothing to commit or publish. A commit request
    is refused while a commit go is in force that covers as much (`refusing_go`, B7),
    unless the setting ``commit_go`` is ``commit`` (B10). `--force` skips neither: a
    request on no stream would wait for a reply that answers nothing, and a needless one
    asks the user again. A lead stream has no in-force refusal: the command gate holds
    there whatever go it has (ADR 0053 amendment A1)."""
    events = read_events(conn, stream=stream)
    if not events:
        raise GateViolation(
            f"go-requested needs a live stream: {stream!r} has no events. Record the "
            "request on the stream whose work the user approves"
        )
    entry = fold_stream(events)
    if entry["terminal"]:
        raise GateViolation(
            f"go-requested needs a live stream: {stream!r} is finished"
        )
    if data.get("gate") != "commit" or commit_go == "commit" or entry["kind"] == "lead":
        return
    go = refusing_go(events, commit_go_scope(commit_go, entry["phase"]))
    if go is not None:
        raise GateViolation(_in_force_refusal(stream, go))


# ADR 0053 and ADR 0054: what a lead stream refuses, and what only it takes.
_LEAD_REFUSED = (*BUILD_EVIDENCE_TYPES, "phase-entered", "go-requested")
_LEAD_RECORD = ("brief-sent", "next-step")

LEAD_MARK_REFUSAL = (
    "the lead mark is refused: stream {stream} holds build evidence ({event_type}, seq "
    "{seq}), and a stream that built something never becomes a lead stream. Open the "
    "lead's own stream with a flow-started that has kind: lead (ADR 0053)"
)
LEAD_STREAM_REFUSAL = (
    "{event_type} refused on lead stream {stream}: a lead stream has no phase, task or go "
    "of its own. A lead's own build opens a work stream, and a go request goes on the "
    "stream whose work the user approves (ADR 0053)"
)
LEAD_RECORD_REFUSAL = (
    "{event_type} refused on stream {stream}: only a lead stream takes {event_type}. Mark "
    "the lead's stream first, with a flow-started that has kind: lead, or a deviation "
    "with kind: lead-stream (ADR 0054)"
)


def _validate_lead_stream(
    conn: sqlite3.Connection, stream: str, event_type: str, data: Dict[str, Any]
) -> None:
    """The rules of a lead stream (ADR 0053, ADR 0054): the lead mark on a stream with
    build evidence; build evidence, ``phase-entered`` and ``go-requested`` on a lead
    stream; ``brief-sent`` and ``next-step`` on any other stream. `--force` skips them,
    as it skips every check of ``validate_gate``; the mark lifts no other gate."""
    if is_lead_mark(event_type, data):
        built = read_events(conn, stream=stream, types=BUILD_EVIDENCE_TYPES)
        if built:
            raise GateViolation(LEAD_MARK_REFUSAL.format(
                stream=repr(stream), event_type=built[0].type, seq=built[0].seq,
            ))
        return
    if event_type not in _LEAD_REFUSED and event_type not in _LEAD_RECORD:
        return
    lead = is_lead_stream(conn, stream)
    if lead and event_type in _LEAD_REFUSED:
        raise GateViolation(LEAD_STREAM_REFUSAL.format(
            event_type=event_type, stream=repr(stream),
        ))
    if not lead and event_type in _LEAD_RECORD:
        raise GateViolation(LEAD_RECORD_REFUSAL.format(
            event_type=event_type, stream=repr(stream),
        ))


def validate_gate(
    conn: sqlite3.Connection,
    stream: str,
    event_type: str,
    data: Dict[str, Any],
    project_dir: Path,
    commit_go: CommitGo,
) -> None:
    """Raise GateViolation when an append's precondition is unmet. ``commit_go`` is the
    setting, which `append` reads before its write transaction."""
    _validate_lead_stream(conn, stream, event_type, data)
    if event_type == "go-requested":
        _validate_go_request(conn, stream, data, commit_go)
    if event_type == "clarify-passed":
        _validate_clarify_passed(conn, stream, data, project_dir)
    elif event_type == "task-done":
        _validate_task_done(conn, stream, data, project_dir)
    elif event_type == "design-committed":
        _validate_design_committed(conn, stream, data, project_dir)
    elif event_type == "phase-entered":
        _validate_phase_entered(conn, stream, data)
    elif event_type == "review-verdict":
        _validate_review_verdict(conn, stream, data)
    elif event_type == "mr-opened":
        _validate_mr_opened(conn, stream, data)
    elif event_type == "deviation":
        _validate_waiver(data)


def _go_db_path(conn: sqlite3.Connection, stream: str) -> Optional[Path]:
    """The db path an `append` refusal prints a stream's own commands with: the file of
    the journal ``conn`` opened, as the refusal has the connection, not the path (#55).
    None for a stream with no rows or a finished one, where `append` refuses a go
    request (`_validate_go_request`), and for a lead stream, where `append` refuses a go
    request without `--force` and a forced one gets no reply row (ADR 0053 amendment
    A2, #149); None also for a database with no file."""
    events = read_events(conn, stream=stream)
    if not events:
        return None
    entry = fold_stream(events)
    if entry["terminal"] or entry["kind"] == "lead":
        return None
    return _db_file(conn)

