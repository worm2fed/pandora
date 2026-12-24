"""The user's go: commit and publish authorization read from rows."""

from __future__ import annotations

from typing import (
    Any, cast, Dict, List, Literal, NamedTuple, Optional, Sequence, Tuple, TypedDict,
    Union, get_args,
)

from .vocab import (
    CommitGo, DecisionSource, GO_SCOPE_BUILD, GO_SCOPE_KEY, GoGate, GoScope, PHASE_ORDER,
    PublishHoldReason, ReviewVerdict, SCOPE_CHANGE_KINDS, SECURITY_REVIEW_GATE,
    SecurityReviewKind, TERMINAL_TYPES, WAIVED_DECISION,
)
from .store import Event
from .sessions import _is_seq, USER_MARKERS


# The rows that end every go of a stream (ADR 0023 B12): it is parked, finished or
# started again. An `mr-opened` is none (B13).
STREAM_ENDS = ("flow-suspended", "flow-started", *TERMINAL_TYPES)
# Every type that can end a go (`go_end`).
_GO_END_TYPES = (
    "task-done", "phase-entered", "deviation", "reply-witnessed", *STREAM_ENDS,
)
# Every type that `publish_authorization` reads, `go_end` and `security_review_hold`
# included. `mr-opened` reads these rows only, so a type left out here opens it.
GO_ROW_TYPES = ("gate-decision", "review-verdict", *_GO_END_TYPES)

# A commit go covers the work up to the next `task-done`, or the build (ADR 0023 B2, B3).
# A publish go has no build scope, whatever its row says.
GoKind = Literal["commit", "build-scope commit", "publish"]
# The gates that a go of each kind opens.
_OPENS: Dict[GoKind, Tuple[GoGate, ...]] = {
    "commit": ("commit",), "build-scope commit": ("commit",),
    "publish": ("commit", "publish"),
}


class Go(NamedTuple):
    """A go of the user's (``_go_of``), ended or not."""

    event: Event
    kind: GoKind


class EndedGo(NamedTuple):
    """A go and the first row that ended it."""

    go: Go
    end: Event


def _go_gate(data: Dict[str, Any]) -> Optional[GoGate]:
    """The gate a ``gate-decision`` payload is a go for, or None (ADR 0023 §1).

    The gate is ``commit`` or ``publish``, the user raised it, the ``decision`` names
    the gate (trimmed, any case) and ``source`` is one of the four markers. Every
    condition matters: the orchestrator can raise a gate and answer it itself, so a row
    that only *sits at* the gate, or records "no" there, would otherwise let the flow
    authorize itself. A ``decision`` that is not a string (a row from before the
    ``strings`` rule) is no go (audit D6); an unmarked row, older rows included, is none
    either (ADR 0015), and neither is a read go of 0.28.0 (#52). The actor is
    ``_go_of``'s to check.
    """
    gate = data.get("gate")
    decision = data.get("decision")
    if gate not in get_args(GoGate) or data.get("raised_by") != "user":
        return None
    if not isinstance(decision, str) or decision.strip().lower() != gate:
        return None
    if data.get("source") not in get_args(DecisionSource):
        return None
    return cast(GoGate, gate)


def _go_of(event: Event) -> Optional[Go]:
    """The user's go that a row is, or None. A go is a row with a user marker and the
    actor role ``user``. A read go of 0.28.0 is none, whatever its witness (#52, ADR 0023
    amendment A4)."""
    if event.type != "gate-decision":
        return None
    gate = _go_gate(event.data)
    if gate is None or not _is_user_row(event):
        return None
    if gate == "publish":
        return Go(event, "publish")
    build = event.data.get(GO_SCOPE_KEY) == GO_SCOPE_BUILD
    return Go(event, "build-scope commit" if build else "commit")


def _gos(ordered: Sequence[Event], gate: GoGate) -> List[Go]:
    """Each go that satisfies ``gate``, ended or not, in the order of ``ordered``."""
    return [go for go in map(_go_of, ordered) if go is not None and gate in _OPENS[go.kind]]


def _end_rows(ordered: Sequence[Event]) -> List[Event]:
    """The rows that can end a go: a reader of many gos passes them to ``go_end``."""
    return [event for event in ordered if event.type in _GO_END_TYPES]


def go_end(go: Go, ordered: Sequence[Event]) -> Optional[Event]:
    """The first later row that ends ``go``, or None while it is in force: the one rule of
    ADR 0023 B15. ``ordered`` are the rows of the go's stream, or its ``_end_rows``, in
    seq order.

    A ``STREAM_ENDS`` row ends every go. So does a reply that is no go, when its question
    came after ``go`` (B14): at the commit gate it ends every go, at the publish gate a
    publish go. A build-scope go also ends where the stream leaves implement or its scope
    changes, and a ``task-done`` does not end it (B2). Any other go ends at a
    ``task-done``.

    So a row that ends a go ends every older go of its kind too: ``_first_in_force``
    relies on it.
    """
    build = go.kind == "build-scope commit"
    publish = go.kind == "publish"
    for event in ordered:
        if event.seq <= go.event.seq:
            continue
        if event.type in STREAM_ENDS:
            return event
        if event.type == "reply-witnessed":
            if _declined_after(event, go) and (
                    event.data.get("gate") == "commit"
                    or (publish and event.data.get("gate") == "publish")):
                return event
        elif not build:
            if event.type == "task-done":
                return event
        elif event.type == "phase-entered":
            if event.data.get("phase") != "implement":
                return event
        elif event.type == "deviation" and _scope_change(event) is not None:
            return event
    return None


def _declined_after(witness: Event, go: Go) -> bool:
    """The hook's witness of a reply to a go request that is newer than ``go``. A reply to
    an older question ends nothing: the approval is then the user's newer word."""
    request = witness.data.get("request")
    return (has_role(witness.actor, "hook") and _is_seq(request)
            and request > go.event.seq)


def _scope_change(event: Event) -> Optional[str]:
    """The kind of a ``deviation`` that changes the build's scope, or None (B2)."""
    kind = event.data.get("kind")
    folded = kind.strip().casefold() if isinstance(kind, str) else None
    return folded if folded in SCOPE_CHANGE_KINDS else None


def _first_in_force(gos: Sequence[Go], ends: Sequence[Event]) -> Optional[Go]:
    """The oldest go in force among ``gos``, which are of one kind and in seq order, or
    None. A row that ends one ends every older one, so the ones in force are the newest,
    and a binary search finds the first. A walk over each go would take ``authorize``
    past the hook's 5 s on a stream with thousands of gos."""
    low, high = 0, len(gos)
    while low < high:
        middle = (low + high) // 2
        if go_end(gos[middle], ends) is None:
            high = middle
        else:
            low = middle + 1
    return gos[low] if low < len(gos) else None


def commit_go_scope(setting: CommitGo, phase: Optional[str]) -> GoScope:
    """What a commit go covers when the user gives it now (ADR 0023 B2, B3). ``phase`` is
    ``fold_stream``'s, which is None on a lead stream."""
    return "build" if setting == "build" and phase == "implement" else "task"


def refusing_go(events: Sequence[Event], scope: GoScope) -> Optional[Go]:
    """The go that makes a new commit go request needless, or None (ADR 0023 B7, B8).

    It is the newest commit go in force that covers as much as a new one would: ``scope``
    is what the new go would get (``commit_go_scope``). A publish go never counts: the
    user answered another question. Such a go opens the commit gate by the same rule, so
    the refusal is never wider than the gate (B9).
    """
    kinds: Tuple[GoKind, ...] = (
        ("build-scope commit",) if scope == "build" else ("commit", "build-scope commit"))
    ordered = sorted(events, key=lambda event: event.seq)
    ends = _end_rows(ordered)
    # When the newest go of a kind has ended, so has every older one.
    newest = {go.kind: go for go in _gos(ordered, "commit") if go.kind in kinds}
    held = [go for go in newest.values() if go_end(go, ends) is None]
    return max(held, key=lambda go: go.event.seq, default=None)


def newest_ended_go(events: Sequence[Event], gate: GoGate) -> Optional[EndedGo]:
    """The newest go that satisfied ``gate`` and the row that ended it. None when there is
    no such go, and when that go is in force."""
    ordered = sorted(events, key=lambda event: event.seq)
    gos = _gos(ordered, gate)
    end = go_end(gos[-1], ordered) if gos else None
    return EndedGo(gos[-1], end) if end is not None else None


def ended_go_clause(events: Sequence[Event], gate: GoGate) -> Optional[str]:
    """``the user's publish go (seq 5) ended at seq 9 (flow-suspended)``: the
    ``newest_ended_go`` of ``gate`` (ADR 0023 B6). None with no such go, when a
    ``task-done`` ended it, and when one came after its end: the texts then say what they
    said before."""
    ended = newest_ended_go(events, gate)
    if ended is None or _last_task_done_seq(events) >= ended.end.seq:
        return None
    go, end = ended
    return (f"the user's {go.kind} go (seq {go.event.seq}) ended at seq {end.seq} "
            f"({_end_words(end)})")


def _end_words(end: Event) -> str:
    """The row that ended a go, as a text names it. It prints no text of the row: a phase
    outside the declared order is "another phase"."""
    if end.type == "phase-entered":
        phase = end.data.get("phase")
        return f"{end.type} {phase if phase in PHASE_ORDER else 'another phase'}"
    if end.type == "deviation":
        return f"deviation {_scope_change(end)}"
    if end.type == "reply-witnessed":
        return f"a reply to the {end.data.get('gate')} question that was no go"
    return end.type


def has_role(actor: Any, role: str) -> bool:
    """Whether ``actor`` (``role[@label]``) has ``role``. SQLite can keep a BLOB in the
    column: it has no role, and raises nothing. The go rule reads the actor of older rows
    than 0.62.0's did, and the command gate passes a command when ``authorize`` fails
    (ADR 0023 §15)."""
    return isinstance(actor, str) and actor.split("@", 1)[0] == role


def _is_user_payload(data: Dict[str, Any], actor: Optional[str]) -> bool:
    """A row of the user's (ADR 0023 §2): raised by the user, with a user marker and the
    actor role ``user``. A go and a waiver are each such a row."""
    return (
        data.get("raised_by") == "user"
        and data.get("source") in USER_MARKERS
        and has_role(actor, "user")
    )


def _is_user_row(event: Event) -> bool:
    return _is_user_payload(event.data, event.actor)


def _last_task_done_seq(ordered: Sequence[Event]) -> int:
    """The seq of the stream's last ``task-done``, or 0 when it has none."""
    return max((event.seq for event in ordered if event.type == "task-done"), default=0)


def _counted_verdicts(ordered: Sequence[Event]) -> List[Event]:
    """The ``review-verdict`` rows after the last ``task-done`` whose verdict is in
    ``ReviewVerdict``, a forced ready left out (ADR 0023 §17; a not-ready counts, forced
    or not), in the order of ``ordered`` (seq order)."""
    last_task_done_seq = _last_task_done_seq(ordered)
    return [
        event for event in ordered
        if event.seq > last_task_done_seq
        and event.type == "review-verdict"
        and event.data.get("verdict") in get_args(ReviewVerdict)
        and not (event.data.get("verdict") == "ready" and event.data.get("forced"))
    ]


PublishBy = Literal["review-verdict", "gate-decision"]


class GoHeld(TypedDict):
    """No go in force on the stream."""

    kind: Literal["held"]


class PublishHeld(GoHeld, total=False):
    """No ready verdict since the last ``task-done`` and no publish go in force, or the
    stream holds for its built-in security review (``reason``, ADR 0023 amendment C8).
    ``reason`` is set only by ``publish_authorization``, never on a go."""

    reason: PublishHoldReason


class PublishAuthorized(TypedDict):
    """The event that authorizes publishing: its type, ``seq`` and ``ts``."""

    kind: Literal["authorized"]
    by: PublishBy
    seq: int
    at: str


# May the stream publish? The `mr-opened` gate, `status --json` and `position` all read
# this one value, from one helper (ADR 0009).
PublishAuthorization = Union[PublishHeld, PublishAuthorized]
# The user's go for one gate: the shape of ``publish`` with no ``reason``.
GoAuthorization = Union[GoHeld, PublishAuthorized]


class GoAnswer(TypedDict):
    """``go`` in ``status --json`` and ``position --json`` (ADR 0023 §16): the user's
    go for each gate, in the shape of ``publish``. ``by`` is always ``gate-decision``."""

    commit: GoAuthorization
    publish: GoAuthorization


def user_go(events: Sequence[Event], gate: GoGate) -> GoAuthorization:
    """The user's go for ``gate`` on one stream, and the row that gives it (ADR 0023).

    ``events`` are one stream's, in any order. The first go at ``gate`` that is in force
    (``go_end``) gives ``{kind: authorized, by: gate-decision, seq, at}``; a publish go
    also satisfies the commit gate. A ready verdict is no go. None gives
    ``{kind: held}``. The command gate (``authorize``), ``status`` and ``position`` read
    this one helper, and ``publish_authorization`` reads it for its go branch.
    """
    ordered = sorted(events, key=lambda event: event.seq)
    gos = _gos(ordered, gate)
    ends = _end_rows(ordered)
    firsts = [_first_in_force([go for go in gos if go.kind == kind], ends)
              for kind in get_args(GoKind)]
    first = min((go.event for go in firsts if go is not None),
                key=lambda event: event.seq, default=None)
    if first is None:
        return {"kind": "held"}
    return {"kind": "authorized", "by": "gate-decision", "seq": first.seq, "at": first.ts}


def commit_authorization(events: Sequence[Event]) -> GoAuthorization:
    """May a model commit on this stream? Only with the user's go (ADR 0023 §14)."""
    return user_go(events, "commit")


def go_answer(events: Sequence[Event]) -> GoAnswer:
    return {"commit": user_go(events, "commit"), "publish": user_go(events, "publish")}


def security_review_hold(events: Sequence[Event]) -> Optional[PublishHoldReason]:
    """The briefed-pass hold of one stream (ADR 0023 amendment C2, C3), or None.

    ``events`` are one stream's, in any order. A stream that records no briefed pass
    holds nothing. Otherwise ``not-ready`` (the newest verdict since the last
    ``task-done`` says so), ``builtin-finding`` (a built-in ``not-ready`` with no later
    ready built-in verdict) or ``security-review`` (no ready built-in verdict since the
    last ``task-done`` and no waiver of the user's) names the hold. When two apply, one
    name wins, in this order: ``not-ready``, ``builtin-finding``, ``security-review``
    (ADR 0023 C4). The last two never apply together.
    """
    ordered = sorted(events, key=lambda event: event.seq)
    if not any(_security_kind(event) == "briefed" for event in ordered):
        return None
    last_task_done_seq = _last_task_done_seq(ordered)
    after = _counted_verdicts(ordered)
    if after and after[-1].data.get("verdict") == "not-ready":
        return "not-ready"
    # A ready built-in verdict lifts the owed hold only when it is newer than the last
    # task-done and the newest built-in not-ready verdict, forced or not: so the open
    # finding is read before the ready built-in verdicts after the last task-done.
    open_finding = False
    for event in ordered:
        if _security_kind(event) != "builtin":
            continue
        if event.data.get("verdict") == "not-ready":
            open_finding = True
        elif _is_builtin_ready(event):
            open_finding = False
    if open_finding:
        return "builtin-finding"
    if any(_is_builtin_ready(event) for event in after):
        return None
    if any(event.seq > last_task_done_seq and _is_waiver(event) for event in ordered):
        return None
    return "security-review"


def _security_kind(event: Event) -> Optional[SecurityReviewKind]:
    """The ``security_review.kind`` of a ``review-verdict``, or None. A ``security_review``
    that is not an object, or a kind outside ``SecurityReviewKind``, gives None (#124's
    rule)."""
    if event.type != "review-verdict":
        return None
    review = event.data.get("security_review")
    if not isinstance(review, dict):
        return None
    kind = review.get("kind")
    if isinstance(kind, str) and kind in get_args(SecurityReviewKind):
        return cast(SecurityReviewKind, kind)
    return None


def _is_builtin_ready(event: Event) -> bool:
    """A ready built-in verdict that is not forced (``forced`` read as truthy, §17)."""
    return (
        _security_kind(event) == "builtin"
        and event.data.get("verdict") == "ready"
        and not event.data.get("forced")
    )


def _is_waiver(event: Event) -> bool:
    """The user's waiver of a skipped built-in run (ADR 0023 C3): a row of the user's
    (``_is_user_row``, as a go is) at the gate ``security-review`` whose decision is
    ``waived``. A field of the wrong type is no waiver."""
    if event.type != "gate-decision":
        return False
    decision = event.data.get("decision")
    return (
        event.data.get("gate") == SECURITY_REVIEW_GATE
        and isinstance(decision, str)
        and decision.strip().lower() == WAIVED_DECISION
        and _is_user_row(event)
    )


def publish_authorization(events: Sequence[Event]) -> PublishAuthorization:
    """Whether one stream's events authorize publishing, and which event did.

    ``events`` are one stream's, in any order; the rule reads them in seq order. Two rows
    can authorize: the newest ``review-verdict`` after the last ``task-done`` that is not a
    forced ready (ADR 0023 §17 skips one), when it says ``verdict: ready``, and the user's
    publish go in force (``user_go``). The first of them gives ``{kind: authorized, by:
    <its type>, seq, at: <its ts>}``. No such event gives ``{kind: held}``.

    The newest verdict decides (#40): a ``not-ready`` verdict after a ready one takes
    the ready one back, as when the built-in ``/security-review`` finds something on
    the commit after the briefed pass said ready. It does not take back the user's
    publish go, which the command gate reads the same way.

    ``_validate_mr_opened`` raises when this is held, ``fold_stream`` prints it as
    ``publish`` and ``build_position`` copies it, so the gate and the HUD cannot
    disagree.

    Where that rule authorizes and ``security_review_hold`` names a hold, the answer is
    ``{kind: held, reason: <hold>}`` (ADR 0023 C8): the rule only adds holds.
    """
    base = _publish_base(events)
    if base["kind"] != "authorized":
        return base
    hold = security_review_hold(events)
    if hold is None:
        return base
    return {"kind": "held", "reason": hold}


def _publish_base(events: Sequence[Event]) -> PublishAuthorization:
    """0.60.0's publish rule: a ready verdict or the user's publish go (ADR 0023 §16)."""
    ordered = sorted(events, key=lambda event: event.seq)
    # A forced ready is skipped (ADR 0023 §17); a not-ready holds, forced or not.
    counted = _counted_verdicts(ordered)
    newest = counted[-1] if counted else None
    verdict = (
        newest if newest is not None and newest.data.get("verdict") == "ready" else None
    )
    go = user_go(ordered, "publish")
    if go["kind"] == "authorized" and (verdict is None or go["seq"] < verdict.seq):
        return go
    if verdict is not None:
        return {
            "kind": "authorized", "by": "review-verdict",
            "seq": verdict.seq, "at": verdict.ts,
        }
    return {"kind": "held"}


def closes_request(event: Event, request: Event) -> bool:
    """A later row that answers a go request: a marked go row at its gate, or a witness
    that names it (the worklog's "open request")."""
    if event.seq <= request.seq:
        return False
    if event.type == "reply-witnessed":
        return event.data.get("request") == request.seq
    return (
        event.type == "gate-decision"
        and event.data.get("gate") == request.data.get("gate")
        and event.data.get("source") in get_args(DecisionSource)
    )
