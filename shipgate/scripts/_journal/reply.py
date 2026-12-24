"""The recorder's reply plan and the command gate's `authorize` (ADR 0023)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional, Sequence, Set, Tuple, get_args

from .vocab import GoGate, UsageError
from .plugin import (
    _journal_command, _request_command, CONFIRMING_QUESTION_PLACEHOLDER, digest_step,
    GATE_QUESTION_PLACEHOLDER,
)
from .text import _in_backticks
from .project import commit_go_setting
from .store import Event, list_streams, read_events
from .sessions import request_session
from .approval import (
    closes_request, commit_authorization, commit_go_scope, ended_go_clause, has_role, GoKind,
    newest_ended_go, security_review_hold, STREAM_ENDS, user_go,
)
from .fold import branch_match, fold_stream, is_work_stream, session_stream
from .lead import _by_stream, _lead_children, _open_go_request
from .gates import _security_hold_message, _security_hold_sentence


# --------------------------------------------------------------------------
# The reply (ADR 0023): which rows a user's reply gives. `reply` plans, never writes.
# --------------------------------------------------------------------------

# The exact go of a typed reply (§6): a whole reply from these lists, after case folding,
# with outer space and one closing `.` or `!` removed. Built in: no config adds words.
GATE_WORDS: Dict[str, str] = {"commit": "commit", "publish": "publish", "push": "publish"}
GENERAL_WORDS = frozenset({"all", "yes", "y", "ok", "go", "approve"})


def reply_word(text: Any) -> Optional[str]:
    """The reply as the word lists read it, or None for no text (§6)."""
    if not isinstance(text, str):
        return None
    word = text.strip()
    if word[-1:] in (".", "!"):
        word = word[:-1].rstrip()
    return word.casefold() or None


def session_requests(
    with_events: Sequence[Tuple[Dict[str, Any], Sequence[Event]]], session: str
) -> List[Event]:
    """The session's open go requests on live streams, in seq order (§3, §4), lead
    streams included: the list of 0.59.0. A reply answers only the ones on work streams:
    a request on a lead stream, forced or from before the mark, gets no row (ADR 0053
    amendment A2, ``plan_reply``)."""
    found: List[Event] = []
    for entry, events in with_events:
        if entry["terminal"]:
            continue
        for request in events:
            if request.type != "go-requested" or request_session(request) != session:
                continue
            if request.data.get("gate") not in get_args(GoGate):
                continue
            if not any(closes_request(e, request) for e in events):
                found.append(request)
    return sorted(found, key=lambda event: event.seq)


def _lead_streams(
    with_events: Sequence[Tuple[Dict[str, Any], Sequence[Event]]],
) -> Set[str]:
    return {entry["stream"] for entry, _ in with_events if entry["kind"] == "lead"}


def _fold_work_streams(
    conn: sqlite3.Connection,
) -> List[Tuple[Dict[str, Any], List[Event]]]:
    folded = []
    for stream in list_streams(conn):
        if not is_work_stream(stream):
            continue
        events = read_events(conn, stream=stream)
        if events:
            folded.append((fold_stream(events), events))
    return folded


class ReplyInput(NamedTuple):
    via: str
    text: Optional[str]
    # (header, answer, multi_select) per question.
    answers: List[Tuple[Optional[str], Optional[str], bool]]
    prompt_id: Optional[str]
    tool_use_id: Optional[str]


def parse_reply_input(raw: str) -> ReplyInput:
    """The recorder's stdin for `reply` (the worklog's API section), or UsageError."""
    try:
        payload = json.loads(raw)
    except ValueError as error:
        raise UsageError(f"reply reads one JSON object on stdin: {error}")
    if not isinstance(payload, dict):
        raise UsageError("reply reads one JSON object on stdin")

    def text_of(key: str) -> Optional[str]:
        value = payload.get(key)
        return value if isinstance(value, str) and value else None

    via = payload.get("via")
    if via == "prompt":
        return ReplyInput("prompt", text_of("text"), [], text_of("prompt_id"), None)
    if via == "question":
        answers = payload.get("answers")
        if not isinstance(answers, list):
            raise UsageError("a question reply carries `answers`, a list")
        pairs: List[Tuple[Optional[str], Optional[str], bool]] = []
        for item in answers:
            if not isinstance(item, dict):
                raise UsageError("each answer is an object {header, answer}")
            header, answer = item.get("header"), item.get("answer")
            pairs.append((
                header if isinstance(header, str) else None,
                answer if isinstance(answer, str) else None,
                item.get("multi_select") is True,
            ))
        return ReplyInput(
            "question", None, pairs, text_of("prompt_id"), text_of("tool_use_id")
        )
    raise UsageError("reply's `via` is `prompt` or `question`")


def _exact_go_row(
    stream: str, gate: str, source: str, request: Optional[Event]
) -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "gate": gate,
        "question": (
            request.data.get("question") if request is not None
            else f"the user typed `{gate}` with no open go request"
        ),
        "decision": gate,
        "mode": "ask",
        "raised_by": "user",
        "source": source,
    }
    if request is not None:
        data["request"] = request.seq
    return {"stream": stream, "type": "gate-decision", "data": data, "actor": "user"}


def _matched_requests(
    reply: ReplyInput, requests: Sequence[Event], live: Set[str]
) -> List[Event]:
    """The open requests the reply states an exact go for (§5, §6)."""
    if reply.via == "prompt":
        word = reply_word(reply.text)
        if word in GENERAL_WORDS:
            return list(requests)
        gate = GATE_WORDS.get(word or "")
        return [r for r in requests if r.data.get("gate") == gate] if gate else []
    matched: List[Event] = []
    for header, answer, multi_select in reply.answers:
        gate = reply_word(header)
        if gate not in get_args(GoGate) or answer is None:
            continue
        if GATE_WORDS.get(reply_word(answer) or "") == gate:
            matched.extend(r for r in requests if r.data.get("gate") == gate)
            continue
        if not multi_select:
            continue  # a stream label is a go only in a multi-select (§5)
        labels = {label.strip() for label in answer.split(", ")} & live
        matched.extend(
            r for r in requests
            if r.data.get("gate") == gate and r.stream in labels
        )
    return [r for r in requests if r in matched]


def _confirm_line(db_path: Path, stream: str, gate: str) -> str:
    """What the flow does after a reply that is no exact go (ADR 0023 amendment A2)."""
    word = gate.capitalize()
    command = _request_command(db_path, stream, gate)
    return (
        f"record a new go-requested for the {gate} gate of {stream}"
        + _in_backticks(command)
        + f", then ask one confirming question with the header `{word}` and `{word}` as "
        "the first option; the recorder records the click"
    )


# The lead line's bounds (#149): at most this many child streams are named, and a name
# longer than this is counted, not named.
LEAD_LINE_NAMES = 5
LEAD_LINE_NAME_CHARS = 200


def _lead_reply_line(
    db_path: Path, lead: str, gate: GoGate,
    with_events: Sequence[Tuple[Dict[str, Any], Sequence[Event]]],
) -> str:
    """The recorder's line for a gate word that records nothing on a lead stream (ADR
    0053 amendment A2). It names the lead's live children with an open request at
    ``gate``, from any session: at most ``LEAD_LINE_NAMES``, each with its request's seq
    and the go request command for this session. A child whose name is longer than
    ``LEAD_LINE_NAME_CHARS`` or does not print on one line is counted, not named. With
    no child to name, it prints the lead's handoff command, which lists the children."""
    word = gate.capitalize()
    short = len(lead) <= LEAD_LINE_NAME_CHARS
    line = (
        f"no go recorded. {repr(lead) if short else 'This lead stream'} is a lead stream "
        "and takes no go (ADR 0053, amendment A). "
    )
    digest = " " + digest_step() if gate == "publish" else ""
    by_stream = _by_stream(with_events)
    named: List[str] = []
    more = 0
    for child in _lead_children(lead, by_stream):
        pair = by_stream.get(child)
        if pair is None or pair[0]["terminal"] or pair[0]["kind"] == "lead":
            continue
        request = _open_go_request(pair[1], gate)
        if request is None:
            continue
        command = (
            _request_command(db_path, child, gate, GATE_QUESTION_PLACEHOLDER)
            if len(named) < LEAD_LINE_NAMES and len(child) <= LEAD_LINE_NAME_CHARS
            else None
        )
        if command is None:
            more += 1
            continue
        named.append(f"{child!r} (seq {request['seq']}): `{command}`")
    if named:
        return (
            line + f"Child streams with an open {gate} request: " + "; ".join(named)
            + (f"; and {more} more" if more else "")
            + ". To ask the user about one, record its go request from this session as "
            f"printed.{digest} Then ask with the header `{word}` and `{word}` as the "
            "first option: the recorder records the click"
        )
    handoff = (_journal_command(db_path, "handoff", "--stream=" + lead) if short
               else None) or "journal.py handoff --stream <stream>"
    return (
        line + f"No child stream holds an open {gate} request"
        + (f" whose name prints on one line ({more} do not)" if more else "")
        + f". `{handoff}` lists the children: record a go request on the one whose work "
        f"the user approves.{digest} Then ask with the header `{word}` and `{word}` as "
        "the first option"
    )


def plan_reply(
    conn: sqlite3.Connection, session: str, reply: ReplyInput, db_path: Path
) -> Dict[str, Any]:
    """The rows a reply gives, and the context line (ADR 0023 §4-§9). Writes nothing.

    Every open request of the session gets one row: an exact go when the reply matches
    it, a witness otherwise. A witness's line asks for a new go request and one
    confirming question (amendment A2). With no open request, a gate word is a go for the
    stream the session drives, and any other reply plans nothing. No output holds the
    text.

    The lead mark only removes rows (ADR 0053 amendment A2, A3). A request on a lead
    stream gets no row. A gate word in a session that drives a lead stream plans no row,
    and its line names the lead's children (``_lead_reply_line``). When every open
    request of the session sits on a lead stream, a gate word plans no row either: it
    never falls through to the driven stream, so no reply records a go that 0.59.0
    would not record.
    """
    with_events = _fold_work_streams(conn)
    leads = _lead_streams(with_events)
    every = session_requests(with_events, session)
    requests = [request for request in every if request.stream not in leads]
    left_out = [request for request in every if request.stream in leads]
    live = {entry["stream"] for entry, _ in with_events if not entry["terminal"]}
    source = "prompt" if reply.via == "prompt" else "question"
    events: List[Dict[str, Any]] = []
    recorded: List[Dict[str, Any]] = []
    witnessed: List[Dict[str, Any]] = []
    lines: List[str] = []

    if not requests:
        gate = None
        if reply.via == "prompt":
            gate = GATE_WORDS.get(reply_word(reply.text) or "")
        else:
            for header, answer, _ in reply.answers:
                folded = reply_word(header)
                if folded in get_args(GoGate) and GATE_WORDS.get(
                    reply_word(answer) or ""
                ) == folded:
                    gate = folded
                    break
        driven = session_stream(with_events, session) if gate and not left_out else None
        lead = None
        if gate and left_out:
            at_gate = [r for r in left_out if r.data.get("gate") == gate]
            lead = (at_gate or left_out)[-1].stream
        elif driven in leads:
            lead = driven
        if gate and lead is not None:
            lines.append(_lead_reply_line(db_path, lead, gate, with_events))
        elif gate and driven:
            events.append(_exact_go_row(driven, gate, source, None))
            recorded.append({"stream": driven, "gate": gate, "request": None})
            lines.append(f"go recorded for {gate} on {driven}")
    else:
        matched = _matched_requests(reply, requests, live)
        for request in requests:
            gate = request.data["gate"]
            if request in matched:
                events.append(_exact_go_row(request.stream, gate, source, request))
                recorded.append(
                    {"stream": request.stream, "gate": gate, "request": request.seq}
                )
                lines.append(f"go recorded for {gate} on {request.stream}")
                continue
            data: Dict[str, Any] = {
                "request": request.seq, "gate": gate, "via": reply.via,
                "session": session,
            }
            if reply.prompt_id:
                data["prompt_id"] = reply.prompt_id
            if reply.tool_use_id:
                data["tool_use_id"] = reply.tool_use_id
            events.append({
                "stream": request.stream, "type": "reply-witnessed", "data": data,
                "actor": "hook",
            })
            witnessed.append(
                {"stream": request.stream, "gate": gate, "request": request.seq}
            )
            lines.append(
                f"the user's reply to the {gate} request (seq {request.seq}) on "
                f"{request.stream} is no exact go, so nothing is recorded. Unless the "
                "reply refuses, "
                + _confirm_line(db_path, request.stream, gate)
                + ". If the reply refuses, or it answered your confirming question, the "
                "user did not confirm: record nothing and ask no more"
            )

    return {
        "events": events,
        "recorded": recorded,
        "witnessed": witnessed,
        # Every open request the plan can answer got a row, so none of those is left
        # open. A request on a lead stream gets no row and is not counted: no reply can
        # record anything for it (ADR 0053 amendment A2), so the hook's marker may go.
        "open": 0,
        "context": ("shipgate: " + "; ".join(lines) + ".") if lines else None,
        **_reply_failure_lines(db_path, events),
    }


def _reply_failure_lines(
    db_path: Path, events: Sequence[Dict[str, Any]]
) -> Dict[str, Optional[str]]:
    """The recorder's context lines for a plan it could not write, or wrote in part (#55).

    ``unwritten`` asks for the go requests again, one printed command per gate of a
    stream the plan touched; ``status_command`` is the status command the line for a
    partial write prints. Both are None when the plan has no rows.
    """
    if not events:
        return {"unwritten": None, "status_command": None}
    pairs: List[Tuple[str, str]] = []
    for event in events:
        pair = (event["stream"], event["data"]["gate"])
        if pair not in pairs:
            pairs.append(pair)
    commands = [
        command for command in (
            _request_command(db_path, stream, gate, GATE_QUESTION_PLACEHOLDER)
            for stream, gate in pairs
        ) if command
    ]
    unwritten = (
        "shipgate: the recorder could not write the user's reply to the journal; "
        "nothing was recorded. Record a go-requested and ask again"
        + (": " + "; ".join(f"`{command}`" for command in commands) if commands else "")
        + "."
    )
    # `--all`: the brief prints only bound streams (ADR 0024), and a go row binds none.
    return {"unwritten": unwritten,
            "status_command": _journal_command(db_path, "status", "--all")}


def _waiting_witness(events: Sequence[Event], gate: GoGate) -> Optional[Event]:
    """The newest witness of a reply that was no exact go at ``gate``, or None (A5).

    It is written by the hook, at ``gate`` (or at the publish gate, whose go covers a
    commit). It is later than the last ``task-done`` or ``STREAM_ENDS`` row, and not older
    than the row that ended the newest go for ``gate`` (B6): it can be that row. An older
    witness belongs to an earlier life of the stream, or a later go has answered its
    question, or the go ended at a newer row, which the hold then names. The caller asks
    only when no go holds, so this changes the text of a hold and never its verdict.
    """
    last_end = max(
        (e.seq for e in events if e.type == "task-done" or e.type in STREAM_ENDS),
        default=0,
    )
    ended = newest_ended_go(events, gate)
    first = max(last_end + 1, ended.end.seq if ended is not None else 0)
    gates = ("commit", "publish") if gate == "commit" else (gate,)
    waiting = [
        e for e in events
        if e.type == "reply-witnessed" and e.seq >= first
        and has_role(e.actor, "hook") and e.data.get("gate") in gates
    ]
    return waiting[-1] if waiting else None


AUTHORIZE_SUBAGENT = (
    " You are a subagent: you cannot ask the user. Stop, and hand the question back "
    "to the session that started you; it records the go request and asks."
)


# What the no-go text gains on a commit in implement under `commit_go: build` (B6).
_BUILD_GO_SENTENCE = (
    " One commit go covers every commit of the build until the stream leaves implement or its "
    "scope changes: ask one question that names the plan's commit groups (\"Commit C1 to "
    "C7 as the plan lists them?\"), or the task ids of each commit when the plan names no "
    "groups."
)


def _wanted_go(gate: GoGate, phase: Optional[str], project_dir: Path) -> GoKind:
    """The kind of go that opens ``gate`` when the user gives it now. It reads the setting
    ``commit_go`` only where the setting can change the answer."""
    if gate == "publish":
        return "publish"
    if phase != "implement":
        return "commit"
    scope = commit_go_scope(commit_go_setting(project_dir), phase)
    return "build-scope commit" if scope == "build" else "commit"


def _witness_hold_message(db_path: Path, stream: str, gate: GoGate) -> str:
    """The text of a hold where the user's reply was no exact go and waits for its
    confirming question. The reply can itself have ended a go: "no go in force"."""
    # The digest step before the Publish question (#149), at the publish gate only.
    digest = " " + digest_step(db_path, stream) if gate == "publish" else ""
    return (
        f"shipgate held this {gate}: stream {stream!r} holds no go in force for the {gate} "
        "gate. The user's reply to the go request was no exact go. Unless it refused, "
        + _confirm_line(db_path, stream, gate)
        + "." + digest + " If the user refused or did not confirm, wait for the "
        "user. Never record the go on their behalf."
    )


def _no_go_hold_message(
    db_path: Path, stream: str, wanted: GoKind, ended: Optional[str]
) -> str:
    """The text of a hold for want of a go of the kind ``wanted``. ``ended`` names the go
    that ended (``ended_go_clause``)."""
    gate: GoGate = "publish" if wanted == "publish" else "commit"
    command = _request_command(db_path, stream, gate, GATE_QUESTION_PLACEHOLDER)
    request = (
        f"record a go request with `{command}`" if command else
        f"record a go-requested {{\"gate\": \"{gate}\", \"question\": \"...\"}} on the "
        "stream"
    )
    # The digest step before the Publish question (#149), at the publish gate only.
    then = f". {digest_step(db_path, stream)} Then" if gate == "publish" else ", then"
    why = (
        f"on stream {stream!r}, {ended}" if ended else
        f"stream {stream!r} holds no go for the {gate} gate since its last task-done"
    )
    return (
        f"shipgate held this {gate}: {why}. A ready verdict is no go. Ways forward: "
        f"{request}{then} ask with the header `{gate.capitalize()}` and "
        f"`{gate.capitalize()}` as the first option; or let the user type `{gate}`."
        f"{_BUILD_GO_SENTENCE if wanted == 'build-scope commit' else ''} The user may also "
        f"approve in the shipgate-hud publish dialog or with their own `!` command. Never "
        f"record the go on their behalf."
    )


def _lead_hold_message(stream: str, gate: GoGate) -> str:
    """The hold on a branch that names a live lead stream (ADR 0053, amendment A1). No go
    opens a command there, so it prints no go request and no Publish question."""
    return (
        f"shipgate held this {gate}: the branch names {stream!r}, a lead stream. A lead "
        f"stream takes no go request and no recorded go, so no go opens a {gate} here "
        "(ADR 0053, amendment A). A lead's commit, push or PR belongs to a work stream: "
        "run it in that stream's own checkout, where its go request works. Ask the user "
        "before this checkout moves to another branch. The user can also run the command "
        "with their own `!` command. Never record the go on their behalf."
    )


def authorize(
    conn: sqlite3.Connection, gate: GoGate, branch: str, db_path: Path,
    project_dir: Path, subagent: bool = False,
) -> Dict[str, Any]:
    """The command gate's answer for a branch (ADR 0023 §14-§16).

    The branch names its stream as ``status`` matches one, live streams first. No stream
    passes (``no-stream``), and so does a finished one (``not-live``). Otherwise the
    user's go for ``gate`` (``user_go``) passes, and its absence holds: ``witness-waits``
    when the user's reply was no exact go and a confirming question is due (#52), ``no-go``
    otherwise. A ready verdict is no go. A live lead stream holds before any go is read
    (``lead-stream``, ADR 0053 amendment A1): the mark only adds a hold.

    At the publish gate, a stream that records a briefed security pass can also hold for
    its built-in review (ADR 0023 C5): with the go, the hold's name is the reason; with
    no go, the no-go text gains one sentence. With no such hold the answer is 0.60.0's.

    The setting ``commit_go`` of ``project_dir`` changes only the text of a commit hold
    with the reason ``no-go``, and only that hold reads it. The hook passes the command
    when this raises (§15), so nothing here may raise on what a row or a settings file
    holds.
    """
    with_events = _fold_work_streams(conn)
    live = [entry["stream"] for entry, _ in with_events if not entry["terminal"]]
    stream = branch_match(branch, live)
    if stream is None:
        found = branch_match(branch, [entry["stream"] for entry, _ in with_events])
        return {"gate": gate, "stream": found, "verdict": "pass",
                "reason": "not-live" if found is not None else "no-stream",
                "message": ""}
    answer: Dict[str, Any] = {"gate": gate, "stream": stream}
    entry, events = next(
        (entry, e) for entry, e in with_events if entry["stream"] == stream
    )
    if entry["kind"] == "lead":
        message = _lead_hold_message(stream, gate)
        if subagent:
            message += AUTHORIZE_SUBAGENT
        answer.update({"verdict": "hold", "reason": "lead-stream", "message": message,
                       "request_command": None})
        return answer
    go = commit_authorization(events) if gate == "commit" else user_go(events, gate)
    hold = security_review_hold(events) if gate == "publish" else None
    if go["kind"] == "authorized" and hold is not None:
        message = _security_hold_message(db_path, stream, hold)
        if subagent:
            message += AUTHORIZE_SUBAGENT
        answer.update({"verdict": "hold", "reason": hold, "message": message,
                       "request_command": None})
        return answer
    if go["kind"] == "authorized":
        answer.update({
            "verdict": "pass", "reason": "authorized",
            "message": f"the user's go for {gate} on {stream} is seq {go['seq']}",
        })
        return answer
    if _waiting_witness(events, gate) is not None:
        reason, question = "witness-waits", CONFIRMING_QUESTION_PLACEHOLDER
        message = _witness_hold_message(db_path, stream, gate)
    else:
        reason, question = "no-go", GATE_QUESTION_PLACEHOLDER
        message = _no_go_hold_message(
            db_path, stream, _wanted_go(gate, entry["phase"], project_dir),
            ended_go_clause(events, gate),
        )
    if hold is not None:
        message += " " + _security_hold_sentence(hold)
    if subagent:
        message += AUTHORIZE_SUBAGENT
    answer.update({
        "verdict": "hold", "reason": reason, "message": message,
        # The go request the message prints, or None (#55).
        "request_command": _request_command(db_path, stream, gate, question),
    })
    return answer
