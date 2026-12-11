"""``journal.py retro``: counts over a window of whole UTC days and over the window
before it, for the project's journal (J1) and for other journals named by path (J2, J3).
#35, the PRD ``docs/prd/retro.md``, ADR 0049 and ADR 0050.

Counts only. The output holds counts, the labels J1, J2, the dates, the command's own
words and the names the plugin itself defines (``DEVIATION_KINDS``, the vocabulary's
types, the go gates, the ``UnobservedCause`` values, the lifecycles), and the session
models: a model id that passed ``public_model_id`` on read, ``other`` and ``unknown``
(ADR 0051 amendment). It never holds a path, a stream name, a session id, an actor
label, a plugin version or any other text from a row. An error names the journal's label
and a fixed reason, never the path or the text of an exception.

Read-only. Each journal opens through ``store.read_events_read_only`` (``mode=ro``, then
``immutable=1``). Nothing is written and no event is recorded (ADR 0050): the previous
window is a recount of the same rows.

Every count reads work streams only (``fold.is_work_stream``), with one exception: the
Stop hook writes ``gate-blocked`` on the tool's own stream, so ``stop_blocks`` counts
that type on every stream. A count that needs history (a lifecycle, implement reached,
the verdicts before a PR) reads the stream's rows written before the window's end.

Names: ``journal.py`` copies every top-level name of every module of the package into
one namespace, and a later module wins. So every name this module defines starts with
``retro_``, ``_retro_`` or ``RETRO_``, beside the two entry points ``build_retro`` and
``render_retro``. Its top-level imports are only modules an earlier layer imports.
"""

from __future__ import annotations

import re
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import (
    Any, Dict, List, Literal, NamedTuple, Optional, Sequence, Set, Tuple, Union, cast,
    get_args,
)

from .vocab import (
    DEVIATION_KINDS, EVENT_VOCABULARY, FindingState, GATE_WAIVED, GoGate, InfraError,
    META_STREAM, OBSERVED_KEY, CONTRADICTED_KEY, SecurityReviewKind, UNOBSERVED_KEY,
    UnobservedCause, UsageError,
)
from .plugin import OTHER_MODEL, public_model_id
from .text import _count_or_none
from .store import _parse_ts, Event, read_events_read_only
from .sessions import _actor_role, event_session
from .approval import _go_gate
from .fold import fold_stream, is_work_stream, Lifecycle
from .stats import _counted_sessions, _observed_key


RETRO_DEFAULT_DAYS = 30


class RetroGateSet(NamedTuple):
    """One gate set of the user decisions (FR-007): its JSON key, its words in the text,
    and the gates it leaves out. The `gate` field is free text: only the set counts
    print, never a gate."""

    key: str
    words: str
    left_out: Tuple[str, ...]


RETRO_NO_GO_SPEND_CLOSE_OUT = RetroGateSet(
    "no_go_spend_close_out", "go, spend and close-out gates out",
    get_args(GoGate) + ("spend", "close-out"))
RETRO_GATE_SETS: Tuple[RetroGateSet, ...] = (
    RetroGateSet("all", "all gates", ()),
    RetroGateSet("no_go", "go gates out", get_args(GoGate)),
    RETRO_NO_GO_SPEND_CLOSE_OUT,
)
RETRO_COMMIT_GO_BUCKETS = ("0", "1", "2", "3+")
# `Lifecycle` is live, dormant, terminal; the text prints it the other way round.
RETRO_LIFECYCLES: Tuple[str, ...] = tuple(reversed(get_args(Lifecycle)))
# The fixed reasons of an unreadable journal: the command's own words, never a path.
RetroReason = Literal["no journal file", "cannot be read read-only",
                      "not a shipgate journal"]
RETRO_NO_FILE, RETRO_UNREADABLE, RETRO_NOT_A_JOURNAL = cast(
    Tuple[RetroReason, RetroReason, RetroReason], get_args(RetroReason))


class RetroUnread(NamedTuple):
    """A journal that gave no events, and why."""

    reason: RetroReason


# The model of a session with no usable `session-ended` row, and of an event with no
# session. `other` is what `public_model_id` gives an id that fails the rule.
RETRO_UNKNOWN_MODEL = "unknown"
RETRO_OTHER_MODEL = OTHER_MODEL
# The gate set the per-model split counts (the set the `retro` skill reads).
RETRO_MODEL_GATE_SET = RETRO_NO_GO_SPEND_CLOSE_OUT


class RetroSessionModel(NamedTuple):
    """A session's model from its chosen `session-ended` row: the top entry's id after
    the public-id rule, whether the row has more than one valid entry, whether it is
    cut, and its counted responses (the sum of its valid entries)."""

    model: str
    multi: bool
    cut: bool
    responses: int


class RetroCycle(NamedTuple):
    """A closed review cycle: the row of its first verdict, and its verdicts in order."""

    first: Event
    verdicts: List[Any]


class RetroCycles(NamedTuple):
    closed: List[RetroCycle]
    open_runs: int


# --------------------------------------------------------------------------
# Windows
# --------------------------------------------------------------------------


def _retro_date(value: str, flag: str) -> date:
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise UsageError(f"retro: {flag} takes a date as YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise UsageError(f"retro: {flag} takes a date as YYYY-MM-DD") from None


def _retro_window(first: date, last: date) -> Dict[str, Any]:
    return {"since": first.isoformat(), "until": last.isoformat(),
            "days": (last - first).days + 1}


def retro_windows(since: Optional[str], until: Optional[str],
                  today: date) -> Dict[str, Dict[str, Any]]:
    """The window of whole UTC days, both days included, and the previous window of the
    same length that ends the day before it (FR-001, FR-002). No ``until``: TODAY. No
    ``since``: 29 days before ``until``. A bad date, or ``since`` after ``until``, is a
    ``UsageError`` (FR-017)."""
    last = _retro_date(until, "--until") if until is not None else today
    out_of_range = UsageError("retro: the dates are out of range (YYYY-MM-DD)")
    if last == date.max:
        raise out_of_range
    try:
        first = (_retro_date(since, "--since") if since is not None
                 else last - timedelta(days=RETRO_DEFAULT_DAYS - 1))
        if first > last:
            raise UsageError("retro: --since is after --until (dates as YYYY-MM-DD)")
        days = (last - first).days + 1
        previous_last = first - timedelta(days=1)
        previous_first = previous_last - timedelta(days=days - 1)
    except OverflowError:
        raise out_of_range from None
    return {"window": _retro_window(first, last),
            "previous": _retro_window(previous_first, previous_last)}


def _retro_bounds(window: Dict[str, Any]) -> Tuple[datetime, datetime]:
    """The window's first instant and the first instant after it, both UTC."""
    first = date.fromisoformat(window["since"])
    after = date.fromisoformat(window["until"]) + timedelta(days=1)
    return (datetime(first.year, first.month, first.day, tzinfo=timezone.utc),
            datetime(after.year, after.month, after.day, tzinfo=timezone.utc))


# --------------------------------------------------------------------------
# Counts of one window
# --------------------------------------------------------------------------


def _retro_share(part: int, whole: int) -> Optional[float]:
    return round(part / whole, 2) if whole else None


def _retro_kind(data: Dict[str, Any]) -> Optional[str]:
    kind = data.get("kind")
    if isinstance(kind, str) and kind.strip():
        return kind.strip()
    return None


def _retro_security_kind(data: Dict[str, Any]) -> Optional[SecurityReviewKind]:
    block = data.get("security_review")
    kind = block.get("kind") if isinstance(block, dict) else None
    if isinstance(kind, str) and kind in get_args(SecurityReviewKind):
        return cast(SecurityReviewKind, kind)
    return None


def _retro_forced(rows: Sequence[Event]) -> Dict[str, Any]:
    forced = [e for e in rows if e.data.get("forced") is True]
    by_type: Dict[str, int] = {}
    for event in forced:
        key = event.type if event.type in EVENT_VOCABULARY else "other"
        by_type[key] = by_type.get(key, 0) + 1
    return {"total": len(forced),
            "mr_opened": sum(1 for e in forced if e.type == "mr-opened"),
            "by_type": by_type}


def _retro_deviations(rows: Sequence[Event]) -> Dict[str, Any]:
    by_kind = dict.fromkeys(DEVIATION_KINDS, 0)
    other: Set[str] = set()
    total = no_kind = other_rows = 0
    for event in rows:
        if event.type != "deviation":
            continue
        total += 1
        kind = _retro_kind(event.data)
        if kind is None:
            no_kind += 1
        elif kind in by_kind:
            by_kind[kind] += 1
        else:
            other_rows += 1
            other.add(kind)
    return {"total": total, "no_kind": no_kind, "by_kind": by_kind,
            "other_kinds": len(other), "other_rows": other_rows}


def _retro_verify(rows: Sequence[Event]) -> Dict[str, Any]:
    keys = {"verify_observed": 0, "verify_unobserved": 0, "verify_unrecorded": 0}
    unobserved_by = dict.fromkeys(get_args(UnobservedCause), 0)
    runs = contradicted = 0
    for event in rows:
        if event.type != "verify-run":
            continue
        runs += 1
        keys[_observed_key(event.data)] += 1
        if event.data.get(OBSERVED_KEY) is False:
            if event.data.get(CONTRADICTED_KEY) is True:
                contradicted += 1
            cause = event.data.get(UNOBSERVED_KEY)
            if isinstance(cause, str) and cause in unobserved_by:
                unobserved_by[cause] += 1
    recorded = keys["verify_observed"] + keys["verify_unobserved"]
    return {"rows": runs, "recorded": recorded, "observed": keys["verify_observed"],
            "observed_share": _retro_share(keys["verify_observed"], recorded),
            "contradicted": contradicted, "unobserved_by": unobserved_by,
            "no_field": keys["verify_unrecorded"]}


def _retro_implement_seq(rows: Sequence[Event]) -> Optional[int]:
    """The seq of the stream's first row that shows implement reached."""
    for event in rows:
        if event.type == "task-done" or (
                event.type == "phase-entered" and event.data.get("phase") == "implement"):
            return event.seq
    return None


def _retro_decisions(history: Dict[str, List[Event]], inside: Set[int]) -> Dict[str, Any]:
    counts = {gate_set.key: {"before": 0, "after": 0} for gate_set in RETRO_GATE_SETS}
    for rows in history.values():
        implement = _retro_implement_seq(rows)
        if implement is None:
            continue
        for event in rows:
            if event.seq not in inside or event.type != "gate-decision":
                continue
            if event.data.get("raised_by") != "user" and _actor_role(event) != "user":
                continue
            side = "before" if event.seq < implement else "after"
            gate = event.data.get("gate")
            for gate_set in RETRO_GATE_SETS:
                if gate not in gate_set.left_out:
                    counts[gate_set.key][side] += 1
    return counts


def _retro_closed_cycles(window_streams: Dict[str, List[Event]]) -> RetroCycles:
    """The closed review cycles of the window's streams, each with its first verdict
    row, and the runs left open at a stream's end. A cycle is a run of verdicts that a
    `ready` closes; a verdict on the built-in security review is no part of it."""
    closed: List[RetroCycle] = []
    open_runs = 0
    for rows in window_streams.values():
        run: List[Any] = []
        first: Optional[Event] = None
        for event in rows:
            if (event.type != "review-verdict"
                    or _retro_security_kind(event.data) == "builtin"):
                continue
            verdict = event.data.get("verdict")
            if first is None:
                first = event
            run.append(verdict)
            if verdict == "ready":
                closed.append(RetroCycle(first, run))
                run, first = [], None
        if run:
            open_runs += 1
    return RetroCycles(closed, open_runs)


def _retro_review(window_streams: Dict[str, List[Event]]) -> Dict[str, Any]:
    cycles = _retro_closed_cycles(window_streams)
    closed = [cycle.verdicts for cycle in cycles.closed]
    verdict_rows = feedback = 0
    findings = dict.fromkeys(get_args(FindingState), 0)
    for rows in window_streams.values():
        last: Dict[str, str] = {}
        for event in rows:
            if event.type == "review-feedback":
                feedback += 1
            if event.type in ("review-verdict", "review-disposition"):
                dispositions = event.data.get("dispositions")
                if isinstance(dispositions, dict):
                    for key, state in dispositions.items():
                        if isinstance(state, str) and state in findings:
                            last[key] = state
            if event.type == "review-verdict":
                verdict_rows += 1
        for state in last.values():
            findings[state] += 1
    return {
        "verdict_rows": verdict_rows,
        "cycles": len(closed),
        "first_verdict": sum(1 for cycle in closed if len(cycle) == 1),
        "past_two": sum(1 for cycle in closed if len(cycle) > 2),
        "longest": max((len(cycle) for cycle in closed), default=0),
        "third_not_ready": sum(1 for cycle in closed if cycle.count("not-ready") >= 3),
        "open_runs": cycles.open_runs,
        "findings": findings,
        "precision": _retro_share(findings["fixed"],
                                  findings["fixed"] + findings["rejected"]),
        "feedback": feedback,
    }


def _retro_gates(rows: Sequence[Event], stop_blocks: int,
                 deviations: Dict[str, Any], verify: Dict[str, Any]) -> Dict[str, Any]:
    go_requests = dict.fromkeys(get_args(GoGate), 0)
    review_cap = witnessed = 0
    for event in rows:
        if event.type == "go-requested":
            gate = event.data.get("gate")
            if isinstance(gate, str) and gate in go_requests:
                go_requests[gate] += 1
        elif event.type == "gate-decision" and event.data.get("gate") == "review-cap":
            review_cap += 1
        elif event.type == "reply-witnessed":
            witnessed += 1
    return {"stop_blocks": stop_blocks, "gate_waived": deviations["by_kind"][GATE_WAIVED],
            "review_cap": review_cap, "go_requests": go_requests, "witnessed": witnessed,
            "contradicted": verify["contradicted"]}


def _retro_go(history: Dict[str, List[Event]], window_streams: Dict[str, List[Event]],
              inside: Set[int]) -> Dict[str, Any]:
    gates = get_args(GoGate)
    gos = dict.fromkeys(gates, 0)
    buckets = dict.fromkeys(RETRO_COMMIT_GO_BUCKETS, 0)
    pairs = pairs_no_task_done = unrequested = 0
    for stream in window_streams:
        requested = dict.fromkeys(gates, False)
        commit_gos = 0
        task_done_since = False
        for event in history[stream]:
            if event.type == "go-requested":
                gate = event.data.get("gate")
                if isinstance(gate, str) and gate in requested:
                    requested[gate] = True
                continue
            if event.type == "task-done":
                task_done_since = True
                continue
            if event.type != "gate-decision" or _actor_role(event) != "user":
                continue
            gate = _go_gate(event.data)
            if gate is None:
                continue
            if event.seq in inside:
                gos[gate] += 1
                if not requested[gate]:
                    unrequested += 1
                if gate == "commit":
                    commit_gos += 1
                    if commit_gos > 1:
                        pairs += 1
                        if not task_done_since:
                            pairs_no_task_done += 1
                    task_done_since = False
            requested[gate] = False
        buckets[RETRO_COMMIT_GO_BUCKETS[min(commit_gos, 3)]] += 1
    return {"gos": gos, "streams_by_commit_gos": buckets, "commit_go_pairs": pairs,
            "pairs_no_task_done": pairs_no_task_done, "unrequested": unrequested}


def _retro_pr(history: Dict[str, List[Event]], window_streams: Dict[str, List[Event]],
              ) -> Dict[str, int]:
    counts = dict.fromkeys(("streams", "builtin", "briefed", "briefed_no_builtin",
                            "no_key"), 0)
    for stream, rows in window_streams.items():
        opened = next((e for e in rows if e.type == "mr-opened"), None)
        if opened is None:
            continue
        verdicts = [e for e in history[stream]
                    if e.type == "review-verdict" and e.seq < opened.seq]
        kinds = [_retro_security_kind(e.data) for e in verdicts]
        builtin, briefed = "builtin" in kinds, "briefed" in kinds
        counts["streams"] += 1
        counts["builtin"] += builtin
        counts["briefed"] += briefed
        counts["briefed_no_builtin"] += briefed and not builtin
        counts["no_key"] += not any("security_review" in e.data for e in verdicts)
    return counts


def _retro_lifecycles(history: Dict[str, List[Event]], end: datetime) -> Dict[str, int]:
    counts = dict.fromkeys(RETRO_LIFECYCLES, 0)
    for rows in history.values():
        counts[fold_stream(rows, now=end)["lifecycle"]] += 1
    return counts


# --------------------------------------------------------------------------
# The split by session model (ADR 0051 amendment, #142)
# --------------------------------------------------------------------------


def _retro_model_entries(data: Dict[str, Any]) -> List[Tuple[str, int]]:
    """A row's valid `models` entries: an object whose `id` is a string and whose
    `responses` is a count. Any other entry is skipped."""
    models = data.get("models")
    if not isinstance(models, list):
        return []
    entries: List[Tuple[str, int]] = []
    for entry in models:
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
            continue
        responses = _count_or_none(entry.get("responses"))
        if responses is not None:
            entries.append((entry["id"], responses))
    return entries


def _retro_session_models(events: Sequence[Event]) -> Dict[str, RetroSessionModel]:
    """Per session, its model from the meta stream's `session-ended` rows among EVENTS,
    whatever the window: the end row comes after the session's events, so a recount
    stays stable. A resumed session takes the row with the most counted responses, the
    newest on a tie. The model is the entry with the most responses, the first on a tie,
    after the public-id rule again; a row with no valid entry gives `unknown`."""
    chosen: Dict[str, RetroSessionModel] = {}
    ended = [e for e in events if e.stream == META_STREAM and e.type == "session-ended"]
    for event in sorted(ended, key=lambda e: e.seq):
        session = event.data.get("session")
        if not isinstance(session, str) or not session:
            continue
        entries = _retro_model_entries(event.data)
        responses = sum(count for _, count in entries)
        known = chosen.get(session)
        if known is not None and responses < known.responses:
            continue
        model = RETRO_UNKNOWN_MODEL
        if entries:
            model = public_model_id(max(entries, key=lambda entry: entry[1])[0])
        chosen[session] = RetroSessionModel(
            model=model, multi=len(entries) > 1,
            cut=event.data.get("complete") is False, responses=responses)
    return chosen


def _retro_model_of(session: Optional[str],
                    models: Dict[str, RetroSessionModel]) -> str:
    known = models.get(session) if session else None
    return known.model if known is not None else RETRO_UNKNOWN_MODEL


def _retro_model_counts(own: Sequence[Event], cycles: Sequence[RetroCycle],
                        sessions: int, history: Dict[str, List[Event]]) -> Dict[str, Any]:
    """One model's counts: from its rows OWN, its closed review CYCLES and its counted
    SESSIONS. With no rows, no cycles and 0 sessions, the zero entry of a model that
    a window does not hold."""
    verify = _retro_verify(own)
    deviations = _retro_deviations(own)
    return {
        "sessions": sessions,
        "verify": {key: verify[key]
                   for key in ("rows", "recorded", "observed", "observed_share")},
        "review": {"cycles": len(cycles),
                   "first_verdict": sum(1 for c in cycles if len(c.verdicts) == 1)},
        "deviations": {key: deviations[key] for key in ("total", "no_kind", "by_kind")},
        "decisions": _retro_decisions(
            history, {event.seq for event in own})[RETRO_MODEL_GATE_SET.key],
    }


def _retro_by_model(events: Sequence[Event], history: Dict[str, List[Event]],
                    window_streams: Dict[str, List[Event]],
                    rows: Sequence[Event]) -> Dict[str, Any]:
    """The window's counts per session model (FR-013, FR-014); empty when no row of the
    window has a model other than `unknown`."""
    models = _retro_session_models(events)
    rows_of: Dict[str, List[Event]] = {}
    for event in rows:
        model = _retro_model_of(event_session(event), models)
        rows_of.setdefault(model, []).append(event)
    if set(rows_of) <= {RETRO_UNKNOWN_MODEL}:
        return {}
    sessions_of: Dict[str, int] = {}
    counted = _counted_sessions(rows)
    for session in counted:
        model = _retro_model_of(session, models)
        sessions_of[model] = sessions_of.get(model, 0) + 1
    cycles_of: Dict[str, List[RetroCycle]] = {}
    for cycle in _retro_closed_cycles(window_streams).closed:
        model = _retro_model_of(event_session(cycle.first), models)
        cycles_of.setdefault(model, []).append(cycle)
    split = {
        model: _retro_model_counts(rows_of.get(model, []), cycles_of.get(model, []),
                                   sessions_of.get(model, 0), history)
        for model in sorted(set(rows_of) | set(sessions_of))
    }
    return {
        "models": split,
        "multi_model_sessions": sum(1 for s in counted
                                    if s in models and models[s].multi),
        "cut_sessions": sum(1 for s in counted if s in models and models[s].cut),
    }


def retro_counts(events: Sequence[Event], window: Dict[str, Any]) -> Dict[str, Any]:
    """Every count of one window (FR-003 to FR-012), from the rows written before the
    window's end. Pure: no I/O. EVENTS are a journal's rows, any order, any stream."""
    start, end = _retro_bounds(window)
    history: Dict[str, List[Event]] = {}
    window_streams: Dict[str, List[Event]] = {}
    rows: List[Event] = []
    stop_blocks = 0
    for event in sorted(events, key=lambda e: e.seq):
        recorded = _parse_ts(event.ts)
        if recorded is None or recorded >= end:
            continue
        in_window = recorded >= start
        if not is_work_stream(event.stream):
            if in_window and event.type == "gate-blocked":
                stop_blocks += 1
            continue
        history.setdefault(event.stream, []).append(event)
        if in_window:
            rows.append(event)
            window_streams.setdefault(event.stream, []).append(event)
    inside = {event.seq for event in rows}
    stop_blocks += sum(1 for event in rows if event.type == "gate-blocked")
    deviations = _retro_deviations(rows)
    verify = _retro_verify(rows)
    return {
        "events": len(rows),
        "work_streams": len(window_streams),
        "sessions": len(_counted_sessions(rows)),
        "forced": _retro_forced(rows),
        "deviations": deviations,
        "verify": verify,
        "decisions": _retro_decisions(history, inside),
        "review": _retro_review(window_streams),
        "gates": _retro_gates(rows, stop_blocks, deviations, verify),
        "go": _retro_go(history, window_streams, inside),
        "pr": _retro_pr(history, window_streams),
        "streams": _retro_lifecycles(history, end),
        "by_model": _retro_by_model(events, history, window_streams, rows),
    }


# --------------------------------------------------------------------------
# Journals
# --------------------------------------------------------------------------


def _retro_read(path: Optional[Path]) -> Union[List[Event], RetroUnread]:
    """The journal's events, or the fixed reason it gave none. The reason never carries
    the path or an exception's text: ``store``'s ``InfraError`` messages name the path,
    and a crafted file's cells can reach an exception's text."""
    try:
        if path is None or not Path(path).is_file():
            return RetroUnread(RETRO_NO_FILE)
    except (OSError, ValueError):
        return RetroUnread(RETRO_NO_FILE)
    try:
        events, _ = read_events_read_only(Path(path))
    except InfraError as exc:
        cause = exc.__cause__
        if isinstance(cause, sqlite3.OperationalError):
            text = str(cause)
            if "no such table" in text or "no such column" in text:
                return RetroUnread(RETRO_NOT_A_JOURNAL)
            return RetroUnread(RETRO_UNREADABLE)
        if isinstance(cause, (sqlite3.DatabaseError, ValueError, TypeError)):
            return RetroUnread(RETRO_NOT_A_JOURNAL)
        return RetroUnread(RETRO_UNREADABLE)
    except (sqlite3.Error, OSError):
        return RetroUnread(RETRO_UNREADABLE)
    except Exception:
        return RetroUnread(RETRO_NOT_A_JOURNAL)
    return events


def build_retro(project: Optional[Path], others: Sequence[Path], since: Optional[str],
                until: Optional[str], today: Optional[date] = None) -> Dict[str, Any]:
    """Per journal, the counts of the window and of the previous window. PROJECT is the
    project's journal, J1, or None when no journal could be resolved; OTHERS are J2, J3
    in order. The labels are built here only, so no caller's text reaches the output.
    Each journal is read once, read-only. A journal that cannot be read, or whose rows
    the counts cannot read, raises ``InfraError`` with its label and a fixed reason;
    every such journal is named."""
    windows = retro_windows(since, until, today or datetime.now(timezone.utc).date())
    journals: List[Dict[str, Any]] = []
    failures: List[str] = []
    for index, path in enumerate([project, *others], start=1):
        label = f"J{index}"
        read = _retro_read(path)
        if isinstance(read, RetroUnread):
            failures.append(f"{label}: {read.reason}")
            continue
        try:
            journals.append({"label": label,
                             "now": retro_counts(read, windows["window"]),
                             "previous": retro_counts(read, windows["previous"])})
        except Exception:
            failures.append(f"{label}: {RETRO_NOT_A_JOURNAL}")
    if failures:
        raise InfraError("; ".join(failures))
    return {"window": windows["window"], "previous": windows["previous"],
            "journals": journals}


# --------------------------------------------------------------------------
# Text
# --------------------------------------------------------------------------


def _retro_percent(part: int, whole: int) -> str:
    if not whole:
        return f"{part} of {whole}"
    return f"{part} of {whole}, {round(100 * part / whole)}%"


def _retro_block(journal: Dict[str, Any], window: Dict[str, Any],
                 previous: Dict[str, Any]) -> List[str]:
    now, before = journal["now"], journal["previous"]

    def pair(*keys: str) -> str:
        a, b = now, before
        for key in keys:
            a, b = a[key], b[key]
        return f"{a} ({b})"

    def share(part: Tuple[str, ...], whole: Tuple[str, ...]) -> str:
        def read(counts: Dict[str, Any], keys: Tuple[str, ...]) -> int:
            for key in keys:
                counts = counts[key]
            return counts  # type: ignore[return-value]

        return (f"{_retro_percent(read(now, part), read(now, whole))} "
                f"({_retro_percent(read(before, part), read(before, whole))})")

    def decision_share(name: str) -> str:
        texts = []
        for counts in (now, before):
            entry = counts["decisions"][name]
            texts.append(_retro_percent(entry["after"], entry["before"] + entry["after"]))
        return f"{texts[0]} ({texts[1]})"

    def findings_share() -> str:
        texts = []
        for counts in (now, before):
            found = counts["review"]["findings"]
            texts.append(_retro_percent(found["fixed"], found["fixed"] + found["rejected"]))
        return f"{texts[0]} ({texts[1]})"

    types = sorted(set(now["forced"]["by_type"]) | set(before["forced"]["by_type"]),
                   key=lambda t: (t == "other", t))
    forced = (f"  forced {pair('forced', 'total')} · "
              f"forced mr-opened {pair('forced', 'mr_opened')}")
    if types:
        forced += " · by type: " + ", ".join(
            f"{t} {now['forced']['by_type'].get(t, 0)} "
            f"({before['forced']['by_type'].get(t, 0)})" for t in types)

    kinds = [kind for kind in DEVIATION_KINDS
             if now["deviations"]["by_kind"][kind] or before["deviations"]["by_kind"][kind]]
    deviations = (f"  deviations {pair('deviations', 'total')} · no kind "
                  f"{share(('deviations', 'no_kind'), ('deviations', 'total'))}")
    for kind in kinds:
        deviations += f" · {kind} {pair('deviations', 'by_kind', kind)}"
    deviations += (f" · other kinds {now['deviations']['other_kinds']} in "
                   f"{now['deviations']['other_rows']} rows "
                   f"({before['deviations']['other_kinds']} in "
                   f"{before['deviations']['other_rows']} rows)")

    causes = ", ".join(f"{cause} {pair('verify', 'unobserved_by', cause)}"
                       for cause in get_args(UnobservedCause))
    lines = [
        f"{journal['label']} · {window['since']} to {window['until']} · "
        f"previous {previous['since']} to {previous['until']}",
        f"  events {pair('events')} · work streams {pair('work_streams')} · "
        f"sessions {pair('sessions')}",
        forced,
        deviations,
        f"  verify runs {pair('verify', 'rows')} · observed "
        f"{share(('verify', 'observed'), ('verify', 'recorded'))} · "
        f"contradicted {pair('verify', 'contradicted')} · not observed: {causes} · "
        f"no observed field {pair('verify', 'no_field')}",
    ]
    for gate_set in RETRO_GATE_SETS:
        lines.append(f"  user decisions, {gate_set.words}: before implement "
                     f"{pair('decisions', gate_set.key, 'before')} · "
                     f"after {decision_share(gate_set.key)}")
    lines += [
        f"  review verdict rows {pair('review', 'verdict_rows')} · "
        f"closed cycles {pair('review', 'cycles')} · "
        f"at the first verdict {pair('review', 'first_verdict')} · "
        f"past two verdicts {pair('review', 'past_two')} · "
        f"longest {pair('review', 'longest')} · "
        f"a third not-ready {pair('review', 'third_not_ready')} · "
        f"open runs {pair('review', 'open_runs')}",
        f"  findings fixed {pair('review', 'findings', 'fixed')} · "
        f"rejected {pair('review', 'findings', 'rejected')} · "
        f"deferred {pair('review', 'findings', 'deferred')} · "
        f"fixing {pair('review', 'findings', 'fixing')} · "
        f"precision {findings_share()} · review feedback {pair('review', 'feedback')}",
        f"  gates fired: Stop-gate blocks {pair('gates', 'stop_blocks')} · "
        f"gate-waived {pair('gates', 'gate_waived')} · "
        f"review-cap {pair('gates', 'review_cap')} · "
        f"go requests commit {pair('gates', 'go_requests', 'commit')}, "
        f"publish {pair('gates', 'go_requests', 'publish')} · "
        f"witnessed replies {pair('gates', 'witnessed')} · "
        f"contradicted verify runs {pair('gates', 'contradicted')}",
        f"  gos commit {pair('go', 'gos', 'commit')} · "
        f"publish {pair('go', 'gos', 'publish')} · streams by commit gos "
        + ", ".join(f"{bucket}: {pair('go', 'streams_by_commit_gos', bucket)}"
                    for bucket in RETRO_COMMIT_GO_BUCKETS)
        + f" · commit go pairs {pair('go', 'commit_go_pairs')} · "
        f"with no task-done between {pair('go', 'pairs_no_task_done')} · "
        f"gos with no request {pair('go', 'unrequested')}",
        f"  PR streams {pair('pr', 'streams')} · "
        f"builtin verdict before mr-opened {pair('pr', 'builtin')} · "
        f"briefed {pair('pr', 'briefed')} · "
        f"briefed, no builtin {pair('pr', 'briefed_no_builtin')} · "
        f"no security_review key {pair('pr', 'no_key')}",
        "  streams at the window's end: "
        + " · ".join(f"{name} {pair('streams', name)}" for name in RETRO_LIFECYCLES),
    ]
    return lines + _retro_model_block(now["by_model"], before["by_model"])


def _retro_model_block(now: Dict[str, Any], before: Dict[str, Any]) -> List[str]:
    """The `by model` lines (FR-016): none when neither window has a model other than
    `unknown`. A model missing from a window counts 0 in it. Known ids first, by the
    window's sessions, most first, then by name; then `other`; then `unknown`."""
    if not now and not before:
        return []
    empty = _retro_model_counts([], [], 0, {})
    now_models = now.get("models", {})
    before_models = before.get("models", {})
    tail = (RETRO_OTHER_MODEL, RETRO_UNKNOWN_MODEL)
    names = sorted(
        set(now_models) | set(before_models),
        key=lambda name: (tail.index(name) + 1 if name in tail else 0,
                          -now_models.get(name, empty)["sessions"], name))
    lines = [f"  by model: sessions with more than one model "
             f"{now.get('multi_model_sessions', 0)} "
             f"({before.get('multi_model_sessions', 0)}) · cut rows "
             f"{now.get('cut_sessions', 0)} ({before.get('cut_sessions', 0)})"]
    for name in names:
        a, b = now_models.get(name, empty), before_models.get(name, empty)

        def pair(section: str, key: str) -> str:
            return f"{a[section][key]} ({b[section][key]})"

        def share(section: str, part: str, whole: str) -> str:
            return (f"{_retro_percent(a[section][part], a[section][whole])} "
                    f"({_retro_percent(b[section][part], b[section][whole])})")

        decided = [_retro_percent(c["decisions"]["after"],
                                  c["decisions"]["before"] + c["decisions"]["after"])
                   for c in (a, b)]
        lines.append(
            f"    {name} · sessions {a['sessions']} ({b['sessions']}) · "
            f"verify runs {pair('verify', 'rows')}, "
            f"observed {share('verify', 'observed', 'recorded')} · "
            f"review cycles {pair('review', 'cycles')}, "
            f"at the first verdict {pair('review', 'first_verdict')} · "
            f"deviations {pair('deviations', 'total')}, "
            f"no kind {share('deviations', 'no_kind', 'total')} · "
            f"user decisions, {RETRO_MODEL_GATE_SET.words}: before implement "
            f"{pair('decisions', 'before')}, after {decided[0]} ({decided[1]})")
    return lines


def render_retro(report: Dict[str, Any]) -> str:
    """One block per journal, each count followed by the previous window's in
    brackets. No sum across journals (FR-013)."""
    return "\n\n".join(
        "\n".join(_retro_block(journal, report["window"], report["previous"]))
        for journal in report["journals"]
    )
