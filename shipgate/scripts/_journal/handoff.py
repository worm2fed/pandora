"""The handoff brief (ADR 0021) and the context nudge."""

from __future__ import annotations

import os
import re
import shlex
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Literal, NamedTuple, Optional, Sequence, TypedDict, Union

from .vocab import (
    BRIEF_DECISION_LIMIT, BRIEF_LINE_CHARS, HandoffAdvisedPayload, InfraError,
    META_STREAM, PHASE_ORDER,
)
from .plugin import _config, closeout_command, handoff_command, NO_COMMAND
from .text import (
    _bounded, _clip, _count_or_none, _one_line, _round_label, _short_ts, _string_list,
    _string_or_none,
)
from .project import (
    _config_files, _config_label, project_settings, require_setting, setting_source,
)
from .settings import handoff_tokens
from .store import Event, read_events
from .sessions import _actor_role, event_session
from .fold import _newest_string, fold_stream, is_lead_stream, Lifecycle, pull_request
from .artifacts import _safe_ref
from .lead import ChildSummary, lead_counts, lead_summaries, LeadCounts, WaitingReason
from .screens import task_screen_state
from .status import _every_work_stream, _render_decision
from .position import build_position, PositionDoc, PositionTask
from .gates import security_hold_text


# --------------------------------------------------------------------------
# handoff — the brief a fresh session continues from (ADR 0021)
# --------------------------------------------------------------------------

# The config sections whose rules still bind the next session, in print order.
HANDOFF_SECTIONS = ("Autonomy", "Security-sensitive areas")
HANDOFF_SECTION_LINES = 10
HANDOFF_FINDINGS_SHOWN = 5
# An ADR's status: a `status:` line (front matter or body, any case), or a `Status`
# heading followed by its value on the next non-blank line (the Nygard and MADR forms).
_ADR_STATUS_RE = re.compile(
    # Blank space is `[ \t]`, never `\s`, and every line break is explicit: a `\s` that
    # can cross a line lets the blank-line run split many ways, and a miss then takes
    # exponential time.
    r"^[ \t]*(?:[-*+][ \t]+)?\**status\**[ \t]*:[ \t]*(?:\*+[ \t]*)?['\"]?([A-Za-z][A-Za-z-]*)"
    r"|^#{1,6}[ \t]*status[ \t]*:[ \t]*\**['\"]?([A-Za-z][A-Za-z-]*)"
    r"|^#{1,6}[ \t]*status[ \t]*(?:#+[ \t]*)?\r?\n(?:[ \t]*\r?\n)*[ \t]*(?:[-*+][ \t]+)?\**"
    r"['\"]?([A-Za-z][A-Za-z-]*)",
    re.IGNORECASE | re.MULTILINE,
)
ADR_STATUS_BYTES = 4096
ADR_CLOSED = ("accepted", "superseded", "rejected", "deprecated")


class HandoffRule(TypedDict):
    """One config section as the brief quotes it: its lines, the file that supplied
    it (``source``, None when no file holds it) and the lines cut by the cap."""

    section: str
    source: Optional[str]
    lines: List[str]
    more: int


class HandoffSetting(TypedDict):
    """One resolved setting as the brief prints it: its value and where it came from
    (``setting_source``)."""

    value: str
    source: str


class HandoffDoc(TypedDict):
    """What ``handoff`` prints: the position plus what a fresh session needs. ``kind``
    tells it from a lead stream's ``LeadHandoffDoc``."""

    kind: Literal["work"]
    position: PositionDoc
    request: Optional[str]
    report_to: Optional[str]
    next_phase: Optional[str]
    next_task: Optional[PositionTask]
    # ADR 0031: the task-done gate takes the next task for UI, so it needs screenshots at
    # `ui_widths` (the `ui.widths` setting, each width once).
    next_ui: bool
    ui_widths: List[int]
    open_gates: List[str]
    decisions: List[str]
    decisions_earlier: int
    rules: List[HandoffRule]
    # The resolved `autonomy` setting (ADR 0028), printed above the Autonomy section.
    autonomy: HandoffSetting
    # FR-017: the newest `mr-opened`, which makes `render_handoff` name the close-out.
    pull_request: Optional[Dict[str, Optional[str]]]


# The lead handoff (ADR 0055 point 1): its decisions and its done and suspended children
# are capped; every open child prints (point 2).
LEAD_DECISION_LIMIT = 10
LEAD_CLOSED_SHOWN = 5
# The short reason of each waiting class of ADR 0055 point 1 on the lead's line.
LEAD_WAIT_REASONS: Dict[WaitingReason, str] = {
    "go-request": "go request", "next-step": "next-step", "ready": "ready, no go asked",
    "design-committed": "design committed", "new-rows": "new rows",
}


class LeadPlan(TypedDict):
    """The lead's newest ``next-step`` that names no stream."""

    note: Optional[str]
    refs: List[str]
    seq: int
    ts: str


class LeadDecision(TypedDict):
    """A gate decision on the lead stream: ``stream`` is the child it governs, and
    ``by_user`` is true for a row whose actor role is ``user`` (a relay)."""

    seq: int
    stream: Optional[str]
    by_user: bool
    text: str


class LeadHandoffDoc(TypedDict):
    """What ``handoff`` prints for a lead stream (ADR 0055 point 1); ``--json`` prints
    it as it is. ``children`` are ``lead_summaries``, in ``lead_children`` order."""

    kind: Literal["lead"]
    stream: str
    version: int
    lifecycle: Lifecycle
    request: Optional[str]
    report_to: Optional[str]
    children: List[ChildSummary]
    counts: LeadCounts
    plan: Optional[LeadPlan]
    decisions: List[LeadDecision]
    decisions_earlier: int
    rules: List[HandoffRule]
    autonomy: HandoffSetting


def _next_phase(position: PositionDoc) -> Optional[str]:
    """The phase the next session works in.

    In ``implement`` with a task left, the work stays there (``implement (the next
    task)``); in ``review`` after a ``not-ready`` verdict it returns to ``implement (fix
    round)``. Otherwise the phase after the current
    one in ``PHASE_ORDER``; None after ``capture`` or on a terminal stream.
    """
    if position["lifecycle"] == "terminal":
        return None
    current = position["current"]
    if current is None:
        return PHASE_ORDER[0]
    phase = current["phase"]
    tasks = position["tasks"] or []
    verdict = position["verdict"]
    if phase == "implement" and any(not task["done"] for task in tasks):
        return "implement (the next task)"
    if phase == "review" and verdict is not None and verdict["verdict"] == "not-ready":
        return "implement (fix round)"
    index = PHASE_ORDER.index(phase)
    return PHASE_ORDER[index + 1] if index + 1 < len(PHASE_ORDER) else None


def _adr_status(project_dir: Path, ref: str) -> Optional[str]:
    """The status an ADR file declares, lower-cased; None when it cannot be read or names
    none. Only the first ``ADR_STATUS_BYTES`` of a regular file are read, opened
    non-blocking: a ref is checkout content, and a FIFO must not hang the command."""
    import stat

    fd = None
    try:
        fd = os.open(str(project_dir / ref), os.O_RDONLY | os.O_NONBLOCK)
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        text = os.read(fd, ADR_STATUS_BYTES).decode("utf-8", "replace")
    except (OSError, ValueError):
        return None
    finally:
        if fd is not None:
            os.close(fd)
    match = _ADR_STATUS_RE.search(text)
    if match is None:
        return None
    return next(group for group in match.groups() if group).lower()


def _open_gates(events: Sequence[Event], position: PositionDoc,
                project_dir: Path) -> List[str]:
    """What still stands between the stream and its next gate, each from a fact."""
    gates: List[str] = []
    committed = [e for e in events if e.type == "design-committed"]
    open_adrs = _string_list(committed[-1].data.get("open")) if committed else []
    for ref in dict.fromkeys(filter(None, map(_safe_ref, open_adrs))):
        status = _adr_status(project_dir, ref)
        if status in ADR_CLOSED:
            continue
        gates.append(
            f"ADR {ref} is still {status}: the tasks it governs wait for the user's answer"
            if status else
            f"ADR {ref} was left open at design; its status could not be read, so check "
            "it before the tasks it governs"
        )
    verdict = position["verdict"]
    if verdict is not None and verdict["verdict"] == "not-ready":
        label = _round_label(verdict["review_round"])
        round_part = f" ({label})" if label else ""
        gates.append(
            f"the last review verdict is not-ready{round_part}: fix the "
            "blockers, then review again"
        )
    fixing = sorted(
        key for key, entry in position["dispositions"].items()
        if entry["state"] == "fixing"
    )
    if fixing:
        shown = ", ".join(fixing[:HANDOFF_FINDINGS_SHOWN])
        more = len(fixing) - HANDOFF_FINDINGS_SHOWN
        gates.append(
            f"{len(fixing)} review finding(s) still fixing: {shown}"
            + (f" and {more} more" if more > 0 else "")
        )
    ticked = [t["id"] for t in position["tasks"] or [] if t["ticked"] and not t["done"]]
    if ticked:
        gates.append(
            f"ticked in the worklog with no task-done: {', '.join(ticked)} — run the "
            "verify, then append the verify-run and the task-done in one batch, or the "
            "Stop gate blocks"
        )
    verify = position["last_verify"]
    if verify is not None and verify["outcome"] == "fail":
        gates.append(f"last verify failed ({_short_ts(verify['at'])})")
    publish = position["publish"]
    reason = publish.get("reason") if publish["kind"] == "held" else None
    if publish["kind"] == "authorized":
        gates.append(f"publish authorized by {publish['by']} (seq {publish['seq']})")
    elif reason is not None:
        gates.append("publish " + security_hold_text(reason))
    else:
        gates.append(
            "publish held: an MR/PR needs a ready review-verdict or the user's own "
            "approval"
        )
    return gates


def handoff_rules(project_dir: Path, start: Optional[Path] = None) -> List[HandoffRule]:
    """The ``HANDOFF_SECTIONS`` from the nearest config file that holds each, through the
    layers of ``config_candidates`` and the user file (ADR 0018).

    A section is present when it holds a line that is not a placeholder
    (``_config.section_lines``). That is looser than ``section_present``, which counts
    only ``Key: value`` bullets, because a prose section (Security-sensitive areas)
    holds none.
    """
    files = _config_files(project_dir, start)
    rules: List[HandoffRule] = []
    for section in HANDOFF_SECTIONS:
        name = section.lower()
        owner = _config.section_owner(
            files, name, present=lambda text, n=name: bool(_config.section_lines(text, n))
        )
        lines = _config.section_lines(owner.text, name) if owner is not None else []
        rules.append({
            "section": section,
            "source": _config_label(owner, project_dir) if owner is not None else None,
            "lines": lines[:HANDOFF_SECTION_LINES],
            "more": max(0, len(lines) - HANDOFF_SECTION_LINES),
        })
    return rules


def build_handoff(
    conn: sqlite3.Connection,
    stream: str,
    project_dir: Path,
    homes: Dict[str, str],
    now: Optional[datetime] = None,
    start: Optional[Path] = None,
) -> Union[HandoffDoc, LeadHandoffDoc]:
    """The handoff brief for ``stream`` (ADR 0021): ``build_position`` plus the request,
    the reporting target, the next phase and task, the open gates, the latest decisions
    and the config rules. It reads the journal, the files the events name, the config
    files and the settings files; nothing from the session that runs it. A stream with
    no events raises ``InfraError``, as ``position`` does. An ``autonomy`` value outside
    its set in a settings file raises ``UsageError`` (``require_setting``). A lead
    stream gets ``build_lead_handoff`` instead (ADR 0055).
    """
    if is_lead_stream(conn, stream):
        return build_lead_handoff(conn, stream, project_dir, homes, now=now, start=start)
    position = build_position(conn, stream, project_dir, homes, now=now)
    resolved = project_settings(project_dir, start)
    autonomy = require_setting(resolved, "autonomy")
    events = read_events(conn, stream=stream)
    tasks = position["tasks"] or []
    next_task = next((t for t in tasks if not t["done"]), None)
    globs = resolved.value("ui.globs")
    widths = list(dict.fromkeys(resolved.value("ui.widths")))
    next_ui = bool(globs) and next_task is not None and task_screen_state(
        conn, stream, next_task["id"], project_dir, globs, widths) is not None
    decisions = [
        _render_decision(e.data) for e in events if e.type == "gate-decision"
    ]
    shown = decisions[-BRIEF_DECISION_LIMIT:]
    started = [e for e in events if e.type == "flow-started"]
    return {
        "kind": "work",
        "position": position,
        "request": _string_or_none(started[0].data.get("request")) if started else None,
        "report_to": _newest_string(events, "report_to"),
        "next_phase": _next_phase(position),
        "next_task": next_task,
        "next_ui": next_ui,
        "ui_widths": widths,
        "open_gates": _open_gates(events, position, project_dir),
        "decisions": shown,
        "decisions_earlier": len(decisions) - len(shown),
        "rules": handoff_rules(project_dir, start),
        "autonomy": {
            "value": str(autonomy),
            "source": setting_source(resolved.get("autonomy"), project_dir),
        },
        "pull_request": pull_request(events),
    }


def build_lead_handoff(
    conn: sqlite3.Connection,
    stream: str,
    project_dir: Path,
    homes: Dict[str, str],
    now: Optional[datetime] = None,
    start: Optional[Path] = None,
) -> LeadHandoffDoc:
    """The handoff of a lead stream (ADR 0055 point 1), from its rows and its children's
    (``lead_summaries``) and the config rules, as ``build_handoff`` reads them. It
    builds no position: a lead stream has no phase, task or worklog. ``plan`` is the
    newest ``next-step`` that names no stream; ``decisions`` are the last
    ``LEAD_DECISION_LIMIT`` gate decisions. A stream with no events raises
    ``InfraError``. ``homes`` is unused: a lead's own rows name no artifact of its own.
    """
    events = read_events(conn, stream=stream)
    if not events:
        raise InfraError(
            f"stream {stream!r} has no events — `journal.py streams` lists the streams"
        )
    entry = fold_stream(events, now=now)
    folded = list(_every_work_stream(conn, [(entry, events)], now))
    if not any(other["stream"] == stream for other, _ in folded):
        folded.append((entry, events))
    children = lead_summaries(stream, folded)
    resolved = project_settings(project_dir, start)
    autonomy = require_setting(resolved, "autonomy")
    steps = [
        e for e in events if e.type == "next-step"
        and not (isinstance(e.data.get("stream"), str) and e.data["stream"].strip())
    ]
    plan: Optional[LeadPlan] = None
    if steps:
        plan = {"note": _string_or_none(steps[-1].data.get("note")),
                "refs": _string_list(steps[-1].data.get("refs")),
                "seq": steps[-1].seq, "ts": steps[-1].ts}
    decisions = [e for e in events if e.type == "gate-decision"]
    shown = decisions[-LEAD_DECISION_LIMIT:]
    started = [e for e in events if e.type == "flow-started"]
    return {
        "kind": "lead",
        "stream": stream,
        "version": entry["version"],
        "lifecycle": entry["lifecycle"],
        "request": _string_or_none(started[0].data.get("request")) if started else None,
        "report_to": _newest_string(events, "report_to"),
        "children": children,
        "counts": lead_counts(children),
        "plan": plan,
        "decisions": [{
            "seq": e.seq, "stream": _string_or_none(e.data.get("stream")),
            "by_user": _actor_role(e) == "user", "text": _render_decision(e.data),
        } for e in shown],
        "decisions_earlier": len(decisions) - len(shown),
        "rules": handoff_rules(project_dir, start),
        "autonomy": {
            "value": str(autonomy),
            "source": setting_source(resolved.get("autonomy"), project_dir),
        },
    }


def _indented(line: str, base: int) -> str:
    """``line`` clipped to one line, at ``base`` spaces plus its own indent (at most 4)."""
    indent = min(len(line) - len(line.lstrip(" ")), 4)
    return " " * (base + indent) + _clip(line)


def _ui_rule(stream: str, task_id: str, widths: Sequence[int]) -> List[str]:
    """The rule of a UI next task: one rule over three lines, so a stream name of up to
    about 100 characters keeps each line within ``BRIEF_LINE_CHARS``; the command is
    never clipped. A name that does not print on one line gets no command
    (``closeout_command``'s rule)."""
    command = (f"journal.py screens --stream={shlex.quote(stream)} "
               f"--task {shlex.quote(task_id)} --file <png>")
    return [
        "  - UI task: register a screenshot at each width "
        f"({', '.join(str(width) for width in widths)}) before task-done:",
        "    " + (command if command.isprintable() else NO_COMMAND),
        "    — or record a screens-waived deviation with the reason",
    ]


def render_handoff(doc: Union[HandoffDoc, LeadHandoffDoc]) -> str:
    """The brief as text for a model. Every value is collapsed to one line, so a payload
    cannot add a line, a heading or a section of its own. A lead's document goes to
    ``render_lead_handoff``."""
    if doc["kind"] == "lead":
        return render_lead_handoff(doc)
    position = doc["position"]
    stream = _one_line(position["stream"])
    current = position["current"]
    artifacts = position["artifacts"]
    tasks = position["tasks"]
    lines = [
        f"shipgate handoff — {stream}  (v{position['version']})",
        "Built from the flow journal, the artifacts its events name and the project "
        "config; nothing comes from the session that printed it.",
        f"Print it again with: journal.py handoff --stream={shlex.quote(position['stream'])}",
        "",
        "role         : the orchestrator of this shipgate flow. Run /shipgate to resume; "
        "it reads the journal and routes to the next phase.",
        "request      : " + (_clip(doc["request"]) if doc["request"] else "—"),
        "phase        : "
        + (_one_line(current["phase"]) + f" (entered {_short_ts(current['entered_at'])})"
           if current else "—")
        + (f" → next: {doc['next_phase']}" if doc["next_phase"] else ""),
        "report to    : " + (
            _clip(doc["report_to"]) if doc["report_to"] else "the user"
        ),
    ]
    if doc.get("pull_request") and position["lifecycle"] != "terminal":
        lines.append(
            "close-out    : after the merge, run " + closeout_command(position["stream"])
        )
    reading = [("PRD", artifacts["prd"]), ("worklog", artifacts["worklog"])]
    reading += [("ADR", ref) for ref in artifacts["adrs"]]
    reading = [(kind, ref) for kind, ref in reading if ref]
    lines.append("open first   :" + ("" if reading else " —"))
    for index, (kind, ref) in enumerate(reading, 1):
        lines.append(f"  {index}. {kind:<8} " + _clip(ref))
    if tasks is None:
        lines.append("tasks        : — (no worklog, or it cannot be read)")
    else:
        done = sum(1 for task in tasks if task["done"])
        task = doc["next_task"]
        lines.append(
            f"tasks        : {done}/{len(tasks)} done · next: "
            + (_clip(f"{task['id']}{' [UI]' if doc['next_ui'] else ''} — "
                     f"{task['title'] or ''}".rstrip(" —"))
               if task else "none, the Build Plan is done")
        )
    verify = position["last_verify"]
    lines.append(
        "last verify  : "
        + (f"{verify['outcome']} ({_short_ts(verify['at'])})" if verify else "—")
    )
    lines.append("open gates   :")
    lines.extend("  - " + _clip(gate) for gate in doc["open_gates"])
    lines.append("decisions    :" + ("" if doc["decisions"] else " —"))
    lines.extend("  - " + _clip(decision) for decision in doc["decisions"])
    if doc["decisions_earlier"] > 0:
        lines.append(f"  … +{doc['decisions_earlier']} earlier")
    lines.append("rules that bind:")
    lines.append(
        "  - The repo's CLAUDE.md files load at session start and stay binding; this "
        "brief does not copy them."
    )
    lines.append(
        "  - Commit only when the user asks, and stage only the files you changed "
        "(implement: Committing)."
    )
    if doc["next_ui"] and doc["next_task"] is not None:
        lines.extend(_ui_rule(position["stream"], doc["next_task"]["id"],
                              doc["ui_widths"]))
    lines.extend(_config_rule_lines(doc["rules"], doc["autonomy"]))
    return "\n".join(lines)


def _config_rule_lines(rules: Sequence[HandoffRule], autonomy: HandoffSetting) -> List[str]:
    """The config sections under "rules that bind", the Autonomy mode first."""
    lines: List[str] = []
    for rule in rules:
        if rule["section"] == "Autonomy":
            lines.append(f"  Autonomy mode: {_one_line(autonomy['value'])} "
                         f"({_one_line(autonomy['source'])})")
        if rule["source"] is None:
            lines.append(f"  {rule['section']}: none configured")
            continue
        lines.append(f"  {rule['section']} ({_one_line(rule['source'])}):")
        lines.extend(_indented(line, 4) for line in rule["lines"])
        if rule["more"]:
            lines.append(
                f"    … {rule['more']} more lines in {_one_line(rule['source'])}"
            )
    return lines


def _packed(label: str, entries: Sequence[str]) -> str:
    """``<label>: <count> — <entry>; <entry> … +<k> more``: the entries that fit in
    ``BRIEF_LINE_CHARS`` with the count of the rest; ``<label>: 0`` with none."""
    head = f"{label}: {len(entries)}"
    if not entries:
        return head
    shown: List[str] = []
    for entry in entries:
        rest = len(entries) - len(shown) - 1
        line = f"{head} — " + "; ".join(shown + [entry]) + (
            f" … +{rest} more" if rest else "")
        if len(line) > BRIEF_LINE_CHARS:
            break
        shown.append(entry)
    rest = len(entries) - len(shown)
    if not shown:
        return f"{head} — … +{rest} more"
    return f"{head} — " + "; ".join(shown) + (f" … +{rest} more" if rest else "")


def _age(child: ChildSummary) -> str:
    last = child["last_event"] or {}
    age = "?" if child["age_days"] is None else child["age_days"]
    return f"{last.get('type', '—')} {age}d"


def _open_child_line(child: ChildSummary) -> str:
    """One open child (FR-011); a field with no value is left out."""
    if child["state"] == "not-opened":
        parts = [child["stream"], "not opened"]
    else:
        parts = [child["stream"], child["phase"] or "—", _age(child)]
        verdict = child["verdict"]
        if verdict is not None:
            own = verdict["review_round"]
            number = verdict["round"] if own is None else own
            parts.append(f"{verdict['verdict']} r{number}")
        go = child["go_request"]
        if go is not None:
            parts.append(f"go {go['gate']} seq {go['seq']}")
        pr = child["pull_request"] or {}
        if pr.get("ref") or pr.get("url"):
            parts.append(f"PR {pr.get('ref') or pr.get('url')}")
        step = child["next_step"]
        if step is not None:
            parts.append("next" + (f" {step['waits_for']}" if step["waits_for"] else "")
                         + (f": {step['note']}" if step["note"] else ""))
    if child["brief"]:
        parts.append(f"brief {child['brief']}")
    return "  - " + " · ".join(_one_line(part) for part in parts)


def _waiting_entry(child: ChildSummary) -> str:
    """A waiting child and its reason. ``child_summary`` sets ``waiting_reason`` with
    ``waiting``, so a child that waits always has one."""
    stream = _one_line(child["stream"])
    reason = child["waiting_reason"]
    go = child["go_request"]
    if reason == "go-request" and go is not None:
        return f"{stream} (go {go['gate']} seq {go['seq']})"
    return f"{stream} ({LEAD_WAIT_REASONS[reason]})"


def render_lead_handoff(doc: LeadHandoffDoc) -> str:
    """The lead handoff as text for a model (ADR 0055 points 1 and 2). Every value is
    collapsed to one line and every line is at most ``BRIEF_LINE_CHARS`` long. Open
    children print newest last event first, then the ones with no rows; done and
    suspended ones print at most ``LEAD_CLOSED_SHOWN``, newest first. It prints no
    phase, task, worklog, open gate, publish line or build rule."""
    stream = doc["stream"]
    children = doc["children"]
    newest_first = sorted(
        (c for c in children if c["state"] != "not-opened"),
        key=lambda c: (c["last_event"] or {}).get("seq", 0), reverse=True)
    opened = [c for c in newest_first if c["state"] == "open"]
    opened += [c for c in children if c["state"] == "not-opened"]
    closed = [c for c in newest_first if c["state"] in ("done", "suspended")]
    again, command = "Print it again with: ", handoff_command(stream)
    # A command is never cut: one that would pass the bound gives way to NO_COMMAND.
    if len(again + command) > BRIEF_LINE_CHARS:
        command = NO_COMMAND
    sessions = len(children)
    plan = doc["plan"]
    lines = [
        f"shipgate handoff — {_one_line(stream)}  (v{doc['version']})  · lead",
        "Built from the flow journal, the artifacts its events name and the project "
        "config; nothing comes from the session that printed it.",
        again + command,
        "",
        f"role         : the lead of {sessions} session{'' if sessions == 1 else 's'} on "
        "this project. The user resumes a lead with /shipgate:lead.",
        "request      : " + (_one_line(doc["request"]) if doc["request"] else "—"),
        "report to    : " + (_one_line(doc["report_to"]) if doc["report_to"] else "the user"),
        _packed("waiting on the user",
                [_waiting_entry(c) for c in opened if c["waiting"] == "user"]),
        _packed("waiting on the lead",
                [_waiting_entry(c) for c in opened if c["waiting"] == "lead"]),
        f"open children: {len(opened)}",
    ]
    lines.extend(_open_child_line(child) for child in opened)
    lines.append(f"done and suspended: {len(closed)}")
    for child in closed[:LEAD_CLOSED_SHOWN]:
        lines.append("  - " + " · ".join(
            _one_line(part) for part in (child["stream"], child["state"], _age(child))))
    if len(closed) > LEAD_CLOSED_SHOWN:
        lines.append(f"  … +{len(closed) - LEAD_CLOSED_SHOWN} more")
    lines.append("plan         : " + (
        _one_line(plan["note"] or "—") + (
            f" (refs: {', '.join(_one_line(ref) for ref in plan['refs'])})"
            if plan["refs"] else "")
        if plan else "—"))
    lines.append("decisions    :" + ("" if doc["decisions"] else " —"))
    for decision in doc["decisions"]:
        lines.append(
            f"  - seq {decision['seq']} · "
            f"{_one_line(decision['stream']) if decision['stream'] else '—'} · "
            f"{'user' if decision['by_user'] else 'lead'} · {_one_line(decision['text'])}")
    if doc["decisions_earlier"] > 0:
        lines.append(f"  … +{doc['decisions_earlier']} earlier")
    lines.append("rules that bind:")
    lines.append(
        "  - The repo's CLAUDE.md files load at session start and stay binding; this "
        "brief does not copy them."
    )
    lines.append("  - The lead's rules: the user starts /shipgate:lead.")
    lines.extend(_config_rule_lines(doc["rules"], doc["autonomy"]))
    return "\n".join(_bounded(line) for line in lines)


# The context nudge (ADR 0022): the line the PostToolUse hook adds after a phase
# boundary, past the handoff threshold. The hook measures; this decides.
NUDGE_EVENTS = ("design-committed", "review-verdict")
# A lead's own line (ADR 0022, amendment B): the append that brings it, and how many
# tokens away from the last line's number bring the next one.
LEAD_NUDGE_EVENT = "next-step"
LEAD_ADVICE_STEP = 100_000


def handoff_threshold(project_dir: Path, start: Optional[Path] = None) -> Optional[int]:
    """The resolved ``handoff`` setting in tokens (ADR 0028); None when it says `off`.

    The nudge runs from a hook, so this never refuses: a value outside its set gives
    the default. A settings file may hold an integer (``300000``) or a string
    (``"500k"``); a legacy ``## Session`` `Handoff:` line still counts.
    """
    return handoff_tokens(project_settings(project_dir, start).value("handoff"))


def _tokens_label(tokens: int) -> str:
    """`612k` under a million, `1m` or `1.2m` from there (rounded first, so 999,600 is
    `1m`, not `1000k`)."""
    thousands = round(tokens / 1000)
    if thousands >= 1000:
        return f"{round(tokens / 1_000_000, 1):g}m"
    return f"{thousands}k"


def nudge_line(conn: sqlite3.Connection, stream: str, event_type: str, tokens: int,
               seq: int, project_dir: Path, start: Optional[Path] = None) -> Optional[str]:
    """The nudge, or None. It speaks only when the stream's newest ``event_type`` is the
    row ``seq`` (so a quoted old append line says nothing), a verdict says ``not-ready``,
    and ``tokens`` reaches the threshold. The settings come last, as in ``lead_advice``."""
    events = [e for e in read_events(conn, stream=stream) if e.type == event_type]
    if not events or events[-1].seq != seq:
        return None
    if event_type == "review-verdict" and events[-1].data.get("verdict") != "not-ready":
        return None
    threshold = handoff_threshold(project_dir, start)
    if threshold is None or tokens < threshold:
        return None
    return _one_line(
        f"shipgate: this session's context is about {_tokens_label(tokens)} tokens, past "
        f"the handoff threshold ({_tokens_label(threshold)}). A fresh session is cheaper "
        f"from here: print the brief with `journal.py handoff "
        f"--stream={shlex.quote(stream)}`, then "
        "run /clear and /shipgate."
    )


class LeadAdvice(NamedTuple):
    """The line for a lead session and the ``handoff-advised`` payload that records it."""

    line: str
    row: HandoffAdvisedPayload


def _last_advised(conn: sqlite3.Connection, session: str) -> Optional[int]:
    """The tokens of ``session``'s last line, or None when none was said since its newest
    start: a ``session-started`` row (a start, a resume, a compaction) opens it again."""
    rows = [
        e for e in read_events(conn, stream=META_STREAM,
                               types=("handoff-advised", "session-started"))
        if event_session(e) == session
    ]
    if not rows or rows[-1].type != "handoff-advised":
        return None
    return _count_or_none(rows[-1].data.get("tokens"))


def lead_advice(conn: sqlite3.Connection, stream: str, tokens: int, seq: int, session: str,
                project_dir: Path, start: Optional[Path] = None) -> Optional[LeadAdvice]:
    """The line after a lead's own ``next-step`` append (ADR 0022, amendment B), or None.

    It speaks only past the threshold, when the row ``seq`` is the newest ``next-step`` of
    a lead stream and ``session`` wrote it. It speaks once per session start, and again
    ``LEAD_ADVICE_STEP`` tokens above the last line. A fall that large counts as a new
    start: only a compaction makes one, and its row can be missing or older than a line
    with the old number. The caller writes the row.

    The settings come after the row, the session and the lead mark: a session that only
    prints a lead's append line does not pay for the read of the config files."""
    steps = read_events(conn, stream=stream, types=(LEAD_NUDGE_EVENT,))
    if not steps or steps[-1].seq != seq or event_session(steps[-1]) != session:
        return None
    if not is_lead_stream(conn, stream):
        return None
    threshold = handoff_threshold(project_dir, start)
    if threshold is None or tokens < threshold:
        return None
    last = _last_advised(conn, session)
    if last is not None and abs(tokens - last) < LEAD_ADVICE_STEP:
        return None
    line = _one_line(
        f"shipgate: this lead session's context is about {_tokens_label(tokens)} tokens, "
        f"past the handoff threshold ({_tokens_label(threshold)}). Finish this step. At the "
        "next idle point, bring each open stream's `next-step` up to date and suggest a "
        "fresh lead session to the user: /clear, then /shipgate:lead."
    )
    return LeadAdvice(line, {
        "session": session, "stream": stream, "tokens": tokens, "threshold": threshold,
    })
