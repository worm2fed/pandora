"""Counts over the journal."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import (
    Any, Dict, Iterable, List, NamedTuple, Optional, Sequence, Set, get_args,
)

from .vocab import (
    CONTRADICTED_KEY, DecisionSource, META_STREAM, OBSERVED_KEY, UNOBSERVED_KEY,
    UnobservedCause, UsageError,
)
from .text import _count_or_none
from .store import _parse_ts, Event, read_events
from .sessions import _actor_role, event_session
from .approval import _go_gate
from .fold import fold_stream, is_work_stream
from .artifacts import artifact_authors
from .settings import status_settings
from .status import build_status, render_status
from .handoff import _tokens_label


# --------------------------------------------------------------------------
# stats
# --------------------------------------------------------------------------


def _merge_counts(dicts: Iterable[Dict[str, int]]) -> Dict[str, int]:
    merged: Dict[str, int] = {}
    for source in dicts:
        for key, value in source.items():
            merged[key] = merged.get(key, 0) + value
    return merged


def _counted_sessions(events: Iterable[Event]) -> Set[str]:
    """The sessions that touched these events.

    The label of an event actored `user@…` or `watcher@…` is not counted: it names a
    person or a watcher, not a session (ADR 0003 only defaults the label to
    the appending session for machine roles), so counting it would inflate "sessions" by
    one per human who ever appeared. `event_session` already skips those labels, and it
    counts the session that recorded a `user` row (`recorded_by`, ADR 0010).
    An artifact write counts only its author from the fold (ADR 0008): a session that
    merely saw the file change did not touch the stream.
    """
    events = list(events)
    counted = {
        author for author in artifact_authors(events).values() if author is not None
    }
    counted.update(
        session
        for session in (
            event_session(event)
            for event in events
            if event.type != "artifact-written"
        )
        if session
    )
    return counted


class SessionMeasure(NamedTuple):
    """A session's measure (ADR 0051 §8): its largest `context_max`, and whether the
    `session-ended` row that holds it was cut (`complete: false`)."""

    peak: int
    is_cut: bool


def _session_measures(conn: sqlite3.Connection) -> Dict[str, SessionMeasure]:
    """Per session, its measure from the meta stream's `session-ended` rows, whatever
    `--since` and `--stream` say: a session counted in the window keeps its end row.

    A resumed session has several rows: the largest `context_max` counts, and on a tie
    a complete row wins. A row with no `context_max` measures nothing, and so does a row
    that `append` would refuse (an old or an imported one)."""
    measures: Dict[str, SessionMeasure] = {}
    for event in read_events(conn, stream=META_STREAM, types=("session-ended",)):
        session = event.data.get("session")
        peak = _count_or_none(event.data.get("context_max"))
        if not isinstance(session, str) or not session or peak is None:
            continue
        known = measures.get(session)
        if (known is None or peak > known.peak
                or (peak == known.peak and known.is_cut)):
            measures[session] = SessionMeasure(
                peak=peak, is_cut=event.data.get("complete") is False)
    return measures


def _median(values: Sequence[int]) -> Optional[int]:
    """The median, rounded to the nearest integer; None for no value."""
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return round((ordered[middle - 1] + ordered[middle]) / 2)


def _context_stats(sessions: Set[str],
                   measures: Dict[str, SessionMeasure]) -> Dict[str, Any]:
    """The context keys of a stats row, over SESSIONS, the counted ones."""
    measured = [measures[session] for session in sessions if session in measures]
    return {
        "context_max_median": _median([measure.peak for measure in measured]),
        "context_measured": len(measured),
        "context_unmeasured": len(sessions) - len(measured),
        "context_cut": sum(1 for measure in measured if measure.is_cut),
    }


# The trace of #10 and #11: did the flow name the style skills, and which signals fed
# each phase? A state is null when the stream never reached the phase.
TRACE_STYLE_PHASES = ("implement", "review")
TRACE_GRAPH_PHASES = ("route", "design", "review")


def _style_state(events: Sequence[Event], phase: str) -> Optional[str]:
    """`named`, `none` (an empty list: the config names no style skill), `missing`
    (the phase was entered and no event said), or null (never entered)."""
    reached = False
    styles: List[Any] = []
    for event in events:
        own = (
            event.type == "phase-entered" and event.data.get("phase") == phase
        ) or (phase == "review" and event.type == "review-verdict")
        if not own:
            continue
        reached = True
        if "style" in event.data:
            styles.append(event.data["style"])
    if any(isinstance(style, list) and any(isinstance(i, str) and i for i in style)
           for style in styles):
        return "named"
    if any(style == [] for style in styles):
        return "none"
    return "missing" if reached else None


def _source_of(block: Any) -> str:
    if isinstance(block, dict) and isinstance(block.get("source"), str):
        return block["source"]
    return "missing"


def _graph_state(events: Sequence[Event], phase: str) -> Optional[str]:
    """The source the phase's last event WITH the block recorded: `graph`, `regex`,
    `none`; `missing` when none of its events carries one; null when it has no event.

    The last carrier, not the last event: a fix-round verdict that does not rerun the
    signals must not hide that the graph fed the first round. Style reads the same way:
    any phase event that named a skill counts."""
    if phase == "route":
        own = [
            e for e in events
            if e.type == "phase-entered" and e.data.get("phase") == "route-and-map"
        ]
        key = "signals"
    else:
        wanted = "design-committed" if phase == "design" else "review-verdict"
        own = [e for e in events if e.type == wanted]
        key = "ranking"
    if not own:
        return None
    carriers = [e for e in own if key in e.data]
    return _source_of(carriers[-1].data.get(key)) if carriers else "missing"


def _trace(events: Sequence[Event]) -> Dict[str, Dict[str, Optional[str]]]:
    return {
        "style": {phase: _style_state(events, phase) for phase in TRACE_STYLE_PHASES},
        "graph": {phase: _graph_state(events, phase) for phase in TRACE_GRAPH_PHASES},
    }


def _trace_totals(rows: Sequence[Dict[str, Any]]) -> Dict[str, Dict[str, Dict[str, int]]]:
    """Per phase, how many streams ended in each state; streams that never reached
    the phase are not counted."""
    totals: Dict[str, Dict[str, Dict[str, int]]] = {}
    for group, phases in (("style", TRACE_STYLE_PHASES), ("graph", TRACE_GRAPH_PHASES)):
        totals[group] = {}
        for phase in phases:
            counts: Dict[str, int] = {}
            for row in rows:
                state = row["trace"][group][phase]
                if state is not None:
                    counts[state] = counts.get(state, 0) + 1
            totals[group][phase] = counts
    return totals


def _stream_stats(
    stream: str, events: Sequence[Event], now: Optional[datetime] = None,
    measures: Optional[Dict[str, SessionMeasure]] = None,
) -> Dict[str, Any]:
    by_role: Dict[str, int] = {}
    decisions: Dict[str, int] = {}
    verified: Dict[str, int] = {}
    task_ids: Set[str] = set()
    tallies = {
        "deviation": 0, "verify-run": 0, "task-done": 0,
        "review-verdict": 0, "review-feedback": 0,
    }
    implied = 0
    # ADR 0033: what the journal stored at append. A row with no bool `observed` (before
    # 0.37.0, or from an older journal.py) is not recorded, never not observed (FR-014).
    observed = {"verify_observed": 0, "verify_unobserved": 0, "verify_contradicted": 0,
                "verify_unrecorded": 0}
    # #104: the rows stored not observed, by the cause they store. Each cause is a key, so
    # 0 and "no key" never say the same thing; a value outside the three is not counted.
    unobserved_by: Dict[str, int] = dict.fromkeys(get_args(UnobservedCause), 0)
    deviation_kinds: Dict[str, int] = {}
    # The go records by marker (ADR 0023 §19).
    go: Dict[str, int] = dict.fromkeys(get_args(DecisionSource), 0)

    for event in events:
        role = _actor_role(event)
        by_role[role] = by_role.get(role, 0) + 1
        if event.type in tallies:
            tallies[event.type] += 1
        if event.type == "deviation":
            kind = event.data.get("kind")
            kind = kind if isinstance(kind, str) and kind else "-"
            deviation_kinds[kind] = deviation_kinds.get(kind, 0) + 1
        if event.type == "gate-decision" and _go_gate(event.data) is not None:
            go[event.data["source"]] += 1
        if event.type == "gate-decision":
            key = "{}/{}".format(
                event.data.get("mode") or "-", event.data.get("raised_by") or "-"
            )
            decisions[key] = decisions.get(key, 0) + 1
        elif event.type == "verify-run":
            # Per verify-run, not per mention: one run naming a task twice verified
            # it once.
            for task in set(str(t) for t in event.data.get("task_ids") or []):
                verified[task] = verified.get(task, 0) + 1
            observed[_observed_key(event.data)] += 1
            if (event.data.get(OBSERVED_KEY) is False
                    and event.data.get(CONTRADICTED_KEY) is True):
                observed["verify_contradicted"] += 1
            cause = event.data.get(UNOBSERVED_KEY)
            if (event.data.get(OBSERVED_KEY) is False and isinstance(cause, str)
                    and cause in unobserved_by):
                unobserved_by[cause] += 1
        elif event.type == "task-done":
            task_id = event.data.get("task_id")
            if isinstance(task_id, str) and task_id:
                task_ids.add(task_id)
        elif event.type == "phase-entered" and event.data.get("implied"):
            implied += 1

    rendered = render_status({"features": [fold_stream(events, now=now)]}, full=True)
    sessions = _counted_sessions(events)
    return {
        "stream": stream,
        "events": len(events),
        "by_role": by_role,
        "decisions": decisions,
        "deviations": tallies["deviation"],
        "verify_runs": tallies["verify-run"],
        **observed,
        "verify_observed_share": _observed_share(observed),
        "verify_unobserved_by": unobserved_by,
        # Distinct ids, as the brief counts them — a task re-recorded after review
        # feedback is one task done, not two.
        "tasks_done": len(task_ids),
        "tasks_reverified": sum(1 for runs in verified.values() if runs > 1),
        "review_rounds": tallies["review-verdict"],
        "review_feedback": tallies["review-feedback"],
        "sessions": len(sessions),
        **_context_stats(sessions, measures or {}),
        "implied_phases": implied,
        "stream_render_bytes": len(rendered.encode()),
        "deviation_kinds": deviation_kinds,
        "go": go,
        "trace": _trace(events),
    }


def _observed_share(counts: Dict[str, int]) -> Optional[float]:
    """Observed over the rows that record it (observed and not observed), to two
    places as `signals.py` rounds its shares; None when no row records it (SC-006)."""
    recorded = counts["verify_observed"] + counts["verify_unobserved"]
    return round(counts["verify_observed"] / recorded, 2) if recorded else None


def _observed_key(data: Dict[str, Any]) -> str:
    """The count a `verify-run` row goes to by its `observed` value."""
    value = data.get(OBSERVED_KEY)
    if value is True:
        return "verify_observed"
    if value is False:
        return "verify_unobserved"
    return "verify_unrecorded"


STATS_SUMS = (
    "events", "deviations", "verify_runs", "tasks_done", "tasks_reverified",
    "review_rounds", "review_feedback", "implied_phases", "verify_observed",
    "verify_unobserved", "verify_contradicted", "verify_unrecorded",
)


def build_stats(
    conn: sqlite3.Connection,
    since: Optional[str] = None,
    stream: Optional[str] = None,
    now: Optional[datetime] = None,
    project_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Per-stream counts for the numbers the process is tuned on (FR-014). PROJECT_DIR,
    when given, adds the settings lines to the brief that `brief_bytes` measures."""
    cutoff = None
    if since:
        cutoff = _parse_ts(since)
        if cutoff is None:
            raise UsageError(
                f"--since {since!r} is not an ISO timestamp "
                "(2026-09-01, or 2026-09-01T12:00:00+00:00)"
            )

    grouped: Dict[str, List[Event]] = {}
    for event in read_events(conn, stream=stream):
        # An explicitly named stream is reported even when it is the tool's own.
        if stream is None and not is_work_stream(event.stream):
            continue
        if cutoff is not None:
            recorded = _parse_ts(event.ts)
            if recorded is None or recorded < cutoff:
                continue
        grouped.setdefault(event.stream, []).append(event)

    measures = _session_measures(conn)
    rows = [
        _stream_stats(name, events, now=now, measures=measures)
        for name, events in sorted(grouped.items())
    ]
    totals: Dict[str, Any] = {key: sum(row[key] for row in rows) for key in STATS_SUMS}
    # A share does not sum: the total's comes from the summed counts.
    totals["verify_observed_share"] = _observed_share(totals)
    totals["by_role"] = _merge_counts(row["by_role"] for row in rows)
    totals["decisions"] = _merge_counts(row["decisions"] for row in rows)
    totals["deviation_kinds"] = _merge_counts(row["deviation_kinds"] for row in rows)
    totals["verify_unobserved_by"] = {
        **dict.fromkeys(get_args(UnobservedCause), 0),
        **_merge_counts(row["verify_unobserved_by"] for row in rows),
    }
    totals["go"] = {
        **dict.fromkeys(get_args(DecisionSource), 0),
        **_merge_counts(row["go"] for row in rows),
    }
    totals["trace"] = _trace_totals(rows)
    sessions = _counted_sessions(e for events in grouped.values() for e in events)
    totals["sessions"] = len(sessions)
    # Over each flow session once, never a sum of the rows: one session can drive two
    # streams.
    totals.update(_context_stats(sessions, measures))
    # The brief is not the sum of its streams: it prints the bound streams in full and
    # counts the rest in one line (ADR 0024), so the only honest total is the brief
    # itself. With no stream named, it measures the brief of a session that drives
    # nothing on the integration branch: the count line alone. `--since` narrows the
    # counts, never this.
    brief = build_status(conn, feature=stream, now=now)
    if project_dir is not None:
        try:
            brief.update(status_settings(project_dir))
        except OSError:
            pass  # no readable schema (an incomplete install): count the brief without them
    totals["brief_bytes"] = len(render_status(brief, full=bool(stream)).encode())
    return {"since": since, "streams": rows, "totals": totals}


STATS_COLUMNS = (
    ("dec", lambda r: sum(r["decisions"].values())),
    ("dev", lambda r: r["deviations"]),
    ("vfy", lambda r: r["verify_runs"]),
    # Observed / recorded, so a stream's share reads off its row (SC-006).
    ("obs", lambda r: f"{r['verify_observed']}/"
                      f"{r['verify_observed'] + r['verify_unobserved']}"),
    ("ctr", lambda r: r["verify_contradicted"]),
    ("task", lambda r: r["tasks_done"]),
    ("rvfy", lambda r: r["tasks_reverified"]),
    ("rnd", lambda r: r["review_rounds"]),
    ("fb", lambda r: r["review_feedback"]),
    ("sess", lambda r: r["sessions"]),
    ("impl", lambda r: r["implied_phases"]),
    # Per stream this is that stream's own rendered block; on the TOTAL row it is the
    # whole brief, which is smaller than their sum.
    ("bytes", lambda r: r.get("stream_render_bytes", r.get("brief_bytes", 0))),
)


def render_stats(report: Dict[str, Any]) -> str:
    rows = report["streams"]
    since = report.get("since")
    scope = f" since {since}" if since else ""
    if not rows:
        return f"no work streams recorded{scope}"

    roles = sorted({role for row in rows for role in row["by_role"]})
    header = ["stream", "ev"] + [role[:4] for role in roles] + [
        name for name, _ in STATS_COLUMNS
    ]

    def cells(row: Dict[str, Any], label: str) -> List[str]:
        return (
            [label, str(row["events"])]
            + [str(row["by_role"].get(role, 0)) for role in roles]
            + [str(read(row)) for _, read in STATS_COLUMNS]
        )

    table = [header] + [cells(row, row["stream"]) for row in rows]
    table.append(cells(report["totals"], "TOTAL"))
    widths = [max(len(row[i]) for row in table) for i in range(len(header))]
    lines = [
        "  ".join(
            cell.ljust(widths[i]) if i == 0 else cell.rjust(widths[i])
            for i, cell in enumerate(row)
        ).rstrip()
        for row in table
    ]

    lines.append("")
    lines.append("gate decisions (mode/raised_by):")
    decisions = report["totals"]["decisions"]
    if decisions:
        width = max(len(key) for key in decisions)
        for key in sorted(decisions):
            lines.append(f"  {key.ljust(width)}  {decisions[key]}")
    else:
        lines.append("  none recorded")
    lines.append("")
    lines.extend(_render_trace(report))
    totals = report["totals"]
    marked = {"yes": totals["verify_observed"], "no": totals["verify_unobserved"]}
    lines.append(f"observed verify runs: {_share(marked, 'yes')} recorded · "
                 f"{totals['verify_contradicted']} contradicted · "
                 f"{totals['verify_unrecorded']} not recorded")
    lines.append(_context_line(totals))
    return "\n".join(lines)


def _context_line(totals: Dict[str, Any]) -> str:
    """The totals' median maximum context of the flow sessions (ADR 0051 §8)."""
    measured, unmeasured = totals["context_measured"], totals["context_unmeasured"]
    if not measured:
        return f"session max context: none measured · {unmeasured} unmeasured"
    noun = "session" if measured == 1 else "sessions"
    return (f"session max context: median {_tokens_label(totals['context_max_median'])} "
            f"over {measured} measured flow {noun} · {unmeasured} unmeasured · "
            f"{totals['context_cut']} cut")


def _share(counts: Dict[str, int], hit: str) -> str:
    return f"{counts.get(hit, 0)} of {sum(counts.values())}"


def _render_trace(report: Dict[str, Any]) -> List[str]:
    """The #10/#11 section: per stream, then how often across them."""
    rows = report["streams"]
    width = max(len(row["stream"]) for row in rows)

    def cell(state: Optional[str]) -> str:
        return state if state is not None else "-"

    lines = ["style and code graph per stream:"]
    for row in rows:
        style, graph = row["trace"]["style"], row["trace"]["graph"]
        lines.append(
            f"  {row['stream'].ljust(width)}  "
            f"style impl {cell(style['implement'])}, review {cell(style['review'])}  "
            f"· graph route {cell(graph['route'])}, design {cell(graph['design'])}, "
            f"review {cell(graph['review'])}"
        )

    totals = report["totals"]["trace"]
    graph, style = totals["graph"], totals["style"]
    lines.extend([
        f"  graph at route-and-map: {_share(graph['route'], 'graph')} mapped streams",
        f"  graph fed design: {_share(graph['design'], 'graph')} designed streams",
        f"  graph fed review: {_share(graph['review'], 'graph')} reviewed streams",
        f"  style named at implement: {_share(style['implement'], 'named')}",
        f"  style named at review: {_share(style['review'], 'named')}",
    ])
    kinds = report["totals"]["deviation_kinds"]
    named = [f"{kind} {kinds[kind]}" for kind in sorted(kinds) if kind != "-"]
    if "-" in kinds:
        named.append(f"no kind {kinds['-']}")
    lines.append("deviations by kind: " + (", ".join(named) or "none recorded"))
    return lines
