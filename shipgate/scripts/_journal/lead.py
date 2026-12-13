"""A lead stream's children and one summary per child (ADR 0053 point 5, ADR 0055).

Every ``journal.py`` call imports this module, so its top level imports only what an
earlier module of the package already imports (``TestLeadImportCost``).
"""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional, Sequence, Tuple, TypedDict, get_args

from .vocab import GoGate, REVIVING_TYPES, ReviewVerdict, WaitsFor
from .text import _count_or_none, _string_or_none
from .store import _parse_ts, Event
from .sessions import _actor_role
from .approval import closes_request
from .fold import _newest_string, pull_request


ChildState = Literal["not-opened", "open", "suspended", "done"]
Waiting = Literal["user", "lead"]
# The rule of ADR 0055 point 1 that put an open child in a waiting class: the user's for
# an open go request or a next-step; the lead's for a ready verdict with no go request
# after it, a design-committed it has not seen, a next-step, or rows it has not seen.
WaitingReason = Literal["go-request", "next-step", "ready", "design-committed", "new-rows"]

# The lead's rows that can name a child in `data.stream` (ADR 0054).
_NAMING_TYPES = ("brief-sent", "next-step", "gate-decision")

Folded = Sequence[Tuple[Dict[str, Any], Sequence[Event]]]
ByStream = Dict[str, Tuple[Dict[str, Any], Sequence[Event]]]


class ChildVerdict(TypedDict):
    """The child's newest verdict in the vocabulary, with ``position.PositionVerdict``'s
    two numbers. ``round`` counts the verdicts in the vocabulary up to and including
    this one, from 1. ``review_round`` is the verdict's ``data.round`` when it is a
    non-negative integer that is not a boolean, else None. The lead's line prints
    ``review_round``, else ``round``."""

    verdict: ReviewVerdict
    round: int
    review_round: Optional[int]
    seq: int


class ChildGoRequest(TypedDict):
    """The child's newest go request that no later row closes."""

    gate: GoGate
    seq: int


class ChildNextStep(TypedDict):
    """The lead's newest ``next-step`` for the child. A value outside its vocabulary,
    or that is no string, is None."""

    waits_for: Optional[WaitsFor]
    note: Optional[str]
    seq: int
    ts: str


class ChildSummary(TypedDict):
    """One child of a lead stream, as the lead handoff and the status brief print it.

    ``phase``, ``last_event`` and ``age_days`` are the child's ``fold_stream`` values,
    None for a child with no rows. ``brief`` is the ``data.brief`` of the newest
    ``brief-sent`` that names the child. ``waiting`` and ``waiting_reason`` are set for
    an ``open`` child only.
    """

    stream: str
    state: ChildState
    phase: Optional[str]
    last_event: Optional[Dict[str, Any]]
    age_days: Optional[int]
    verdict: Optional[ChildVerdict]
    go_request: Optional[ChildGoRequest]
    pull_request: Optional[Dict[str, Optional[str]]]
    next_step: Optional[ChildNextStep]
    brief: Optional[str]
    waiting: Optional[Waiting]
    waiting_reason: Optional[WaitingReason]


class LeadCounts(TypedDict):
    """``open`` counts the open children and the ones with no rows yet."""

    open: int
    waiting_user: int
    waiting_lead: int
    suspended: int
    done: int


def _named_streams(events: Sequence[Event]) -> List[str]:
    """The streams the ``brief-sent`` rows of one stream name, by their exact names, in
    the order of their first naming, each once."""
    named: List[str] = []
    for event in events:
        if event.type != "brief-sent":
            continue
        stream = event.data.get("stream")
        if isinstance(stream, str) and stream.strip() and stream not in named:
            named.append(stream)
    return named


def lead_children(lead: str, folded: Folded) -> List[str]:
    """The children of the lead stream ``lead`` (ADR 0053 point 5).

    ``folded`` is every work stream's ``fold_stream`` entry with its rows. First the
    streams the lead's ``brief-sent`` rows name, in the order of their first naming; a
    named stream with no rows is a child too. Then, only when ``lead`` is the only lead
    stream in ``folded`` that is not terminal, each work stream whose newest
    ``report_to`` is a non-empty string, whose first row's ``ts`` is at or after the
    lead's first row's ``ts``, and that no other lead stream's ``brief-sent`` names,
    finished or not. Those follow in the order of their first row. With two open leads,
    ``report_to`` cannot tell their children apart, so only ``brief-sent`` counts.
    """
    return _lead_children(lead, _by_stream(folded))


def _by_stream(folded: Folded) -> ByStream:
    """Each stream of ``folded`` that has rows, by its name, with its entry and rows."""
    return {entry["stream"]: (entry, events) for entry, events in folded if events}


def _lead_children(lead: str, by_stream: ByStream) -> List[str]:
    """``lead_children`` over ``_by_stream`` of the folded streams."""
    own = by_stream.get(lead)
    lead_events: Sequence[Event] = own[1] if own is not None else []
    children = [stream for stream in _named_streams(lead_events) if stream != lead]
    leads = {stream: pair for stream, pair in by_stream.items()
             if pair[0].get("kind") == "lead"}
    open_leads = [stream for stream, (entry, _) in leads.items() if not entry["terminal"]]
    start = _parse_ts(lead_events[0].ts) if lead_events else None
    if open_leads != [lead] or start is None:
        return children
    elsewhere = {
        named for stream, (_, events) in leads.items() if stream != lead
        for named in _named_streams(events)
    }
    fallback: List[Tuple[int, str]] = []
    for stream, (entry, events) in by_stream.items():
        if stream in leads or stream in children or stream in elsewhere:
            continue
        if _newest_string(events, "report_to") is None:
            continue
        opened = _parse_ts(events[0].ts)
        if opened is not None and opened >= start:
            fallback.append((events[0].seq, stream))
    return children + [stream for _, stream in sorted(fallback)]


def _suspended(events: Sequence[Event]) -> bool:
    """The newest ``flow-suspended``, ``flow-resumed`` or ``REVIVING_TYPES`` row is a
    ``flow-suspended``."""
    for event in reversed(events):
        if event.type == "flow-suspended":
            return True
        if event.type == "flow-resumed" or event.type in REVIVING_TYPES:
            return False
    return False


def _verdict(events: Sequence[Event]) -> Optional[ChildVerdict]:
    newest: Optional[ChildVerdict] = None
    count = 0
    for event in events:
        verdict = event.data.get("verdict")
        if event.type != "review-verdict" or verdict not in get_args(ReviewVerdict):
            continue
        count += 1
        newest = {"verdict": verdict, "round": count,
                  "review_round": _count_or_none(event.data.get("round")),
                  "seq": event.seq}
    return newest


def _open_go_request(
    events: Sequence[Event], at: Optional[GoGate] = None
) -> Optional[ChildGoRequest]:
    """The newest go request at a gate of ``GoGate`` (at ``at`` only, when given) that
    no later row closes (``approval.closes_request``): the rule of
    ``reply.session_requests``, for every session. The recorder's lead line reads it too
    (#149)."""
    found: Optional[ChildGoRequest] = None
    for request in events:
        gate = request.data.get("gate")
        if request.type != "go-requested" or gate not in get_args(GoGate):
            continue
        if at is not None and gate != at:
            continue
        if not any(closes_request(event, request) for event in events):
            found = {"gate": gate, "seq": request.seq}
    return found


def _next_step(naming: Sequence[Event]) -> Optional[ChildNextStep]:
    steps = [event for event in naming if event.type == "next-step"]
    if not steps:
        return None
    step = steps[-1]
    waits_for = step.data.get("waits_for")
    return {
        "waits_for": waits_for if waits_for in get_args(WaitsFor) else None,
        "note": _string_or_none(step.data.get("note")),
        "seq": step.seq,
        "ts": step.ts,
    }


def _waiting(
    events: Sequence[Event],
    naming: Sequence[Event],
    verdict: Optional[ChildVerdict],
    go_request: Optional[ChildGoRequest],
    next_step: Optional[ChildNextStep],
) -> Tuple[Optional[Waiting], Optional[WaitingReason]]:
    """The waiting class of an open child and the rule that holds, the user first
    (ADR 0055 point 1). ``naming`` are the lead's rows that name the child."""
    waits_for = next_step["waits_for"] if next_step is not None else None
    if go_request is not None:
        return "user", "go-request"
    if waits_for == "user":
        return "user", "next-step"
    if verdict is not None and verdict["verdict"] == "ready" and not any(
            event.type == "go-requested" and event.seq > verdict["seq"]
            for event in events):
        return "lead", "ready"
    seen = max((event.seq for event in naming), default=0)
    if any(event.type == "design-committed" and event.seq > seen for event in events):
        return "lead", "design-committed"
    if waits_for == "lead":
        return "lead", "next-step"
    newest = next((event for event in reversed(events) if _actor_role(event) != "hook"),
                  None)
    if newest is not None and newest.seq > seen:
        return "lead", "new-rows"
    return None, None


def child_summary(
    stream: str,
    entry: Optional[Dict[str, Any]],
    events: Sequence[Event],
    lead_events: Sequence[Event],
) -> ChildSummary:
    """One child's summary (``ChildSummary``). ``entry`` and ``events`` are the child's
    ``fold_stream`` entry and rows; None and [] for a child with no rows, which is
    ``not-opened``. ``lead_events`` are the lead stream's rows.

    The state is ``done`` for a terminal child, ``suspended`` when the newest of its
    ``flow-suspended``, ``flow-resumed`` and ``REVIVING_TYPES`` rows is a
    ``flow-suspended``, else ``open``. A terminal child has no open go request.
    """
    naming = [
        event for event in lead_events
        if event.type in _NAMING_TYPES and event.data.get("stream") == stream
    ]
    briefs = [event for event in naming if event.type == "brief-sent"]
    summary: ChildSummary = {
        "stream": stream, "state": "not-opened", "phase": None, "last_event": None,
        "age_days": None, "verdict": None, "go_request": None, "pull_request": None,
        "next_step": _next_step(naming),
        "brief": _string_or_none(briefs[-1].data.get("brief")) if briefs else None,
        "waiting": None, "waiting_reason": None,
    }
    if entry is None or not events:
        return summary
    terminal = bool(entry["terminal"])
    summary.update({
        "state": "done" if terminal else "suspended" if _suspended(events) else "open",
        "phase": entry["phase"],
        "last_event": entry["last_event"],
        "age_days": entry["age_days"],
        "verdict": _verdict(events),
        "go_request": None if terminal else _open_go_request(events),
        "pull_request": pull_request(events),
    })
    if summary["state"] == "open":
        summary["waiting"], summary["waiting_reason"] = _waiting(
            events, naming, summary["verdict"], summary["go_request"],
            summary["next_step"])
    return summary


def lead_summaries(lead: str, folded: Folded) -> List[ChildSummary]:
    """``child_summary`` of each of ``lead_children``, in that order."""
    by_stream = _by_stream(folded)
    lead_events = by_stream[lead][1] if lead in by_stream else []
    out: List[ChildSummary] = []
    for child in _lead_children(lead, by_stream):
        entry, events = by_stream.get(child, (None, []))
        out.append(child_summary(child, entry, events, lead_events))
    return out


def lead_counts(summaries: Sequence[ChildSummary]) -> LeadCounts:
    """How many children are open (``not-opened`` included), wait on the user, wait on
    the lead, are suspended and are done."""
    counts: LeadCounts = {
        "open": 0, "waiting_user": 0, "waiting_lead": 0, "suspended": 0, "done": 0,
    }
    for summary in summaries:
        state = summary["state"]
        if state in ("open", "not-opened"):
            counts["open"] += 1
        elif state == "suspended":
            counts["suspended"] += 1
        elif state == "done":
            counts["done"] += 1
        if summary.get("waiting") == "user":
            counts["waiting_user"] += 1
        elif summary.get("waiting") == "lead":
            counts["waiting_lead"] += 1
    return counts
