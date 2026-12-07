"""``journal.py links``: the artifact graph, built per call in memory (ADR 0046).

Experimental: the stop rule of the artifact-graph PRD removed ``bind`` and ``findings``.
Two actions stay: ``uncovered`` and ``export``. A later release may remove the whole
command. Since 0.53.0 the ``design`` skill calls ``uncovered``; nothing else in the plugin
calls the command.

``uncovered`` reads only the PRDs and the worklogs. It reads no git and no journal. It
loads the nodes and the links into ``sqlite3.connect(":memory:")`` and answers from there.

``export`` reads every document of the artifact homes. It also reads ``git ls-files``,
``git rev-parse HEAD`` and the journal's events. It prints from the graph in memory and
uses no SQLite.

Neither action keeps anything. Neither writes a file or an event. The journal is opened
with ``mode=ro``.

A call builds only the link families its action needs (``LINKS_ACTION_FAMILIES``). The
extractor makes no guess: a token it cannot scope gives no link and one unresolved
record (rules R1 to R15 of the worklog ``docs/prd/artifact-graph.worklog.md``).

Names: ``journal.py`` copies every top-level name of every module of the package into
one namespace, and a later module wins. So every name this module defines starts with
``links_``, ``_links_`` or ``LINKS_``, or is a class whose name starts with ``Link``.
Patterns are compiled on first use (``_links_patterns``), not at import: every
``journal.py`` call, the hooks' calls included, imports this module.
"""

from __future__ import annotations

import argparse
import functools
import itertools
import json
import os
import posixpath
import re
import sqlite3
import sys
import time
from pathlib import Path, PurePosixPath
from typing import (
    Any, Dict, Iterator, List, NamedTuple, Optional, Pattern, Sequence, Set, Tuple,
    TypedDict, get_args,
)

from .vocab import (
    _BUILD_PLAN_RE, _PLAN_TASK_RE, EXIT_OK, FindingState, InfraError, ReviewVerdict,
)
from .project import Resolution, artifact_homes, find_sidecar, resolve_db
from .store import Event, read_events
from .fold import _position_dispositions
from .artifacts import _build_plan_span, classify_artifact


# --------------------------------------------------------------------------
# Vocabulary
# --------------------------------------------------------------------------

# The version of every JSON output and of the export's `meta` line.
LINKS_VERSION = 1

# The link families. Each extractor function builds one or more of them.
#   requirements  DEFINES, IMPLEMENTS, PLANS, COVERS, TRACES (R1 to R9)
#   touches       TOUCHES from a task's `file(s):` part (R5, R12)
#   adr-mentions  MENTIONS from an ADR to a tracked file (R12, R13)
#   amends        AMENDS, SUPERSEDES between ADRs (R10, R11)
#   cites         CITES from any document to an ADR (R10, R11); builds `amends` too
#   related       RELATED from a document's `related:` front matter
#   mentions      MENTIONS from every document that is no ADR (R12, R13); with
#                 `adr-mentions` it gives every mention, and no link comes from both
#   findings      finding nodes, ON, IN, and OWNS from a stream to its worklog (R15)
#   events        decision and verify-run nodes, their IN, OWNS from clarify-passed,
#                 DECIDED, PROVES; the stream to worklog OWNS is the `findings` one
LINKS_FAMILIES = (
    "requirements", "touches", "adr-mentions", "amends", "cites", "related", "mentions",
    "findings", "events",
)

# The families each action builds, and no others (ADR 0046, decision 2).
LINKS_ACTION_FAMILIES: Dict[str, Tuple[str, ...]] = {
    "uncovered": ("requirements",),
    "export": LINKS_FAMILIES,
}

# The link types of the worklog's "Links" table, and the node kinds that are no
# document. A document node's kind is `prd`, `worklog`, `adr`, or `doc` for a document of
# an extra home (its home's name is in the node's data), so a home named `task` or `file`
# cannot pass for another kind.
LINKS_TYPES = (
    "DEFINES", "IMPLEMENTS", "PLANS", "COVERS", "TRACES", "TOUCHES", "MENTIONS", "CITES",
    "AMENDS", "SUPERSEDES", "RELATED", "OWNS", "DECIDED", "ON", "IN", "PROVES",
)
LINKS_DOCUMENT_KINDS = ("prd", "worklog", "adr", "doc")
LINKS_NODE_KINDS = (
    "fr", "sc", "task", "file", "stream", "finding", "decision", "verify-run",
)

# The parts of a worklog a mention lies in (R13).
LINKS_PARTS = ("design", "plan", "review")

# What a call could not read: the `missing` list of every report and of the export.
LINKS_MISSING = ("no artifact documents", "no git repository", "no journal")

# How a document wrote a link down (FR-011). When two sources give the same link, the
# lower rank wins: `traceability` over `task-line`, `path` and `frontmatter` over `prose`.
LINKS_VIA_RANK: Dict[str, int] = {
    "definition": 0, "frontmatter": 0, "filename": 1, "plan": 0, "traceability": 0,
    "task-line": 1, "path": 0, "prose": 1, "event": 0,
}

# The classes of `uncovered`, in the order the class rule tests them (FR-012).
LINKS_UNCOVERED_CLASSES = (
    "no-worklog", "named-no-task", "no-traceability", "partial-traceability", "absent",
)

# The states a finding node keeps: the last disposition of a key, one of these exactly.
# The fold already drops a state outside the vocabulary.
LINKS_FINDING_STATUSES: Tuple[FindingState, ...] = ("rejected", "deferred")

# The journal event types each journal family reads.
LINKS_EVENT_TYPES: Dict[str, Tuple[str, ...]] = {
    "findings": ("review-disposition", "review-verdict", "design-committed", "task-done"),
    "events": ("design-committed", "clarify-passed", "task-done", "gate-decision",
               "verify-run"),
}

# The exit codes, as every `links` help gives them.
LINKS_EXIT_CODES = (
    "Exit codes: 0 for an answer, an empty or a partial one included (the missing list "
    "names what it could not read); 1 when the settings file .claude/shipgate.json "
    "cannot be read; 2 for a usage error."
)

# A requirement's or a task's text in a node is cut to this many characters.
LINKS_TEXT_CAP = 200


# --------------------------------------------------------------------------
# Shapes
# --------------------------------------------------------------------------


class LinkDocument(TypedDict):
    """One file of an artifact home, read once per call."""

    path: str  # from the project directory, with `/`
    home: str  # prd, worklog, adr, or the name of an extra home
    text: str
    front: Dict[str, Any]  # front matter: a str per key, or a list of str
    body_at: int  # the offset of the first character after the front matter


class LinkNode(TypedDict):
    """A node: a document, a requirement, a task, a file, a stream or an event (FR-002)."""

    id: str
    kind: str  # one of LINKS_DOCUMENT_KINDS or LINKS_NODE_KINDS
    label: Optional[str]
    doc: Optional[str]  # the document that defines it, when one does
    line: Optional[int]  # 1-based, in `doc`
    flag: int  # 1 for a worklog with a `## Traceability` section, else 0
    data: Dict[str, Any]  # what only the output needs: text, done, title, status, home


class LinkEdge(TypedDict):
    """A link. `(src, type, dst)` is unique; `via` says how the document wrote it."""

    src: str
    type: str  # one of LINKS_TYPES
    dst: str
    via: str  # a key of LINKS_VIA_RANK
    doc: Optional[str]  # the document that holds it
    line: Optional[int]  # 1-based, in `doc`: the first mention
    n: int  # MENTIONS: the count of mentions in `doc`; 1 for every other link
    # MENTIONS: `n_decision` (the mentions under a heading that starts with "Decision"),
    # `section` (the heading of the first mention), `part` (one of LINKS_PARTS in a
    # worklog, else None). The extractor counts them and adds one MENTIONS link per
    # document and file.
    data: Dict[str, Any]


class LinkUnresolved(TypedDict):
    """A token the extractor cannot scope: never a link, never an exit code (R14)."""

    doc: str  # a document's path, or `event:<seq>` for a token of a journal event
    line: Optional[int]  # None for a token of a journal event
    token: str
    reason: str


class LinkFiles:
    """The files git tracks, for R12 and R15.

    ``known`` is False when the project is no git repository or git cannot run; then
    every token resolves to nothing and gives no reason: the build's ``missing`` says
    "no git repository" once.
    """

    known: bool
    paths: Set[str]
    by_name: Dict[str, List[str]]  # the file name to every tracked path with it

    def __init__(self, paths: Optional[Sequence[str]]) -> None:
        self.known = paths is not None
        self.paths = set(paths or ())
        self.by_name = {}
        for path in sorted(self.paths):
            self.by_name.setdefault(path.rsplit("/", 1)[-1], []).append(path)

    def resolve(self, token: str, doc: str) -> Tuple[Optional[str], Optional[str]]:
        """R12: the tracked file a backticked token names, from the project directory
        or from the document's own top directory, after a ``:line`` or ``:line-line``
        suffix goes. A token with no ``/`` names a file only when exactly one tracked
        file has that name. Returns the file and None, or None and the reason; the
        reason is None for a token that is plainly no path (a word, a command). Never a
        file and a reason together."""
        patterns = _links_patterns()
        name = patterns["line_suffix"].sub("", token.strip())
        while name.startswith("./"):
            name = name[2:]
        if not name or not patterns["path_chars"].match(name):
            return None, None
        if "/" not in name and "." not in name:
            return None, None
        # Only a token that ends in a file extension looks like a path when it fails.
        looks = patterns["extension"].search(name) is not None
        if not self.known:
            return None, None
        if "/" not in name:
            hits = self.by_name.get(name, [])
            if len(hits) == 1:
                return hits[0], None
            if len(hits) > 1:
                return None, "%d tracked files have this name" % len(hits)
            # A bare name no tracked file has is no path of this project: `Class.method`,
            # `0.14.0`, a file of another project. It gives no record.
            return None, None
        top = doc.split("/docs/", 1)[0] if "/docs/" in doc else None
        for candidate in (name, top + "/" + name if top else None):
            if candidate is not None and candidate in self.paths:
                return candidate, None
        return None, ("no tracked file" if looks else None)

    def suffix_hits(self, path: str) -> List[str]:
        """R15: every tracked file whose path is ``path`` or ends with ``/path``, a
        leading ``./`` dropped. A key names a file only when exactly one is listed."""
        path = path.strip()
        while path.startswith("./"):
            path = path[2:]
        if not path:
            return []
        if path in self.paths:
            return [path]
        return [known for known in self.by_name.get(path.rsplit("/", 1)[-1], ())
                if known.endswith("/" + path)]


class LinkGraph:
    """The nodes, the links and the unresolved records of one call."""

    def __init__(self) -> None:
        self.nodes: Dict[str, LinkNode] = {}
        self.edges: Dict[Tuple[str, str, str], LinkEdge] = {}
        self.unresolved: List[LinkUnresolved] = []

    def node(self, node_id: str, kind: str, label: Optional[str] = None,
             doc: Optional[str] = None, line: Optional[int] = None, flag: int = 0,
             data: Optional[Dict[str, Any]] = None) -> str:
        """Add a node once; a second call for the same id keeps the first values.
        Returns the id."""
        if node_id not in self.nodes:
            self.nodes[node_id] = {
                "id": node_id, "kind": kind, "label": label, "doc": doc, "line": line,
                "flag": flag, "data": dict(data or {}),
            }
        return node_id

    def edge(self, src: str, link_type: str, dst: str, via: str,
             doc: Optional[str] = None, line: Optional[int] = None, n: int = 1,
             data: Optional[Dict[str, Any]] = None) -> None:
        """Add a link once. A second call for the same (src, type, dst) replaces
        `via`, `doc`, `line` and `data` only when its LINKS_VIA_RANK is lower; it never
        changes `n`."""
        key = (src, link_type, dst)
        known = self.edges.get(key)
        if known is None:
            self.edges[key] = {
                "src": src, "type": link_type, "dst": dst, "via": via, "doc": doc,
                "line": line, "n": n, "data": dict(data or {}),
            }
        elif LINKS_VIA_RANK[via] < LINKS_VIA_RANK[known["via"]]:
            known.update(via=via, doc=doc, line=line, data=dict(data or {}))

    def unresolve(self, doc: str, line: Optional[int], token: str, reason: str) -> None:
        self.unresolved.append({"doc": doc, "line": line, "token": token, "reason": reason})


class LinkExportMeta(TypedDict):
    """The export's first line (FR-018)."""

    record: str  # "meta"
    version: int  # LINKS_VERSION
    head: Optional[str]  # the HEAD commit; None with no git repository
    journal_seq: Optional[int]  # the journal's highest event number; None: no journal
    nodes: int
    edges: int
    unresolved: int
    missing: List[str]  # values of LINKS_MISSING


class LinkBuild(NamedTuple):
    """What ``links_build`` gives a query or the export."""

    graph: LinkGraph
    missing: List[str]  # values of LINKS_MISSING
    journal_seq: Optional[int]  # the journal's highest event number; None: not read


LinkUncoveredId = TypedDict("LinkUncoveredId", {
    "id": str,  # the scoped id: `<defining document>#FR-001`
    "prd": str,  # the defining document
    "class": str,  # one of LINKS_UNCOVERED_CLASSES
    "line": Optional[int],
    "text": Optional[str],
})


class LinkUncoveredReport(TypedDict):
    version: int
    total: int  # every FR and SC id in scope
    uncovered: int
    classes: Dict[str, int]  # every class of LINKS_UNCOVERED_CLASSES, 0 included
    ids: List[LinkUncoveredId]
    unresolved: int
    missing: List[str]  # values of LINKS_MISSING


# --------------------------------------------------------------------------
# Read
# --------------------------------------------------------------------------


@functools.lru_cache(maxsize=None)
def _links_patterns() -> Dict[str, Pattern[str]]:
    """Every pattern of this module, compiled on the first call and kept for the
    process. Never at import."""
    # A range: `FR-009 to FR-014`, `FR-001..FR-008`, `FR-009 … FR-014`, `FR-009 ... FR-014`,
    # with an en or em dash too (R8). The second end may drop its prefix.
    joint = r"[ \t]*(?:\bto\b|\.\.\.?|…|–|—)[ \t]*"
    return {
        "front_key": re.compile(r"^([A-Za-z_][\w-]*):(?:[ \t]+(.*?))?[ \t]*$"),
        "front_item": re.compile(r"^[ \t]*-[ \t]+(.*?)[ \t]*$"),
        "outline": re.compile(r"^[ \t]*(```|~~~)|^(#{1,6})[ \t]+(\S[^\n]*?)[ \t]*$",
                              re.MULTILINE),
        "definition": re.compile(
            r"^[-*][ \t]+\*\*((?:FR|SC)-\d{3,})[.:]?\*\*[.:]?[ \t]*(?:[—–-][ \t]*)?(.*)$",
            re.MULTILINE),
        "ids": re.compile(
            r"(?P<rr>\b(?P<rp>FR|SC)-(?P<ra>\d{3,})" + joint
            + r"(?:(?P=rp)-)?(?P<rb>\d{3,})\b)"
            r"|(?P<r>\b(?:FR|SC)-\d{3,}\b)"
            r"|(?P<tr>\bT(?P<ta>\d+)" + joint + r"T(?P<tb>\d+)\b)"
            r"|(?P<t>\bT\d+\b)"
            r"|(?P<a>→|->)"),
        "files_part": re.compile(r"file\(s\):(.*?)(?=\s+[—–](?:\s|$)|$)", re.DOTALL),
        "continuation": re.compile(r"(?:\n[ \t]+(?![-*+][ \t])\S[^\n]*)*"),
        "backticked": re.compile(r"`([^`\n]+)`"),
        "line_suffix": re.compile(r":\d+(?:-\d+)?$"),
        "path_chars": re.compile(r"^(?![/~])[\w.@+-][\w./@+-]*$"),
        "extension": re.compile(r"[^/.]\.[A-Za-z0-9]+$"),
        # Both start with a literal, so the search skips ahead fast; the caller checks the
        # word boundary before "ADR" and walks back from ".md" to the path's start.
        "adr_prose": re.compile(r"ADR[ -]?(\d{4})\b"),
        "md_end": re.compile(r"\.md\b"),
        "adr_file": re.compile(r"(?:^|/)\d{4}-[\w.-]*\.md$"),
        "qualifier": re.compile(r"\b([A-Za-z][\w-]*)[ \t]+$"),
        "adr_number": re.compile(r"^(\d{4})-"),
        "amended_by": re.compile(r"\bamended[ \t]+by\b[^.;]*$", re.IGNORECASE),
        "verb": re.compile(r"\b(amends|supersedes|superseded)\b", re.IGNORECASE),
        "by": re.compile(r"\bby\b", re.IGNORECASE),
        "negation": re.compile(r"\b(?:nothing|neither|nor|none|not|no)\b", re.IGNORECASE),
        "status_clause": re.compile(
            r"\b(amended|superseded|amends|supersedes)\b([^;,()]*)", re.IGNORECASE),
        "status_number": re.compile(
            r"(?:\b([A-Za-z][\w-]*)[ \t]+)?(?:ADR[ -]?)?\b(\d{4})\b(?![-.\d])"),
        "review_heading": re.compile(r"review|finding|deviation|what changed",
                                     re.IGNORECASE),
    }


def links_front_matter(text: str) -> Tuple[Dict[str, Any], int]:
    """The front matter between a first ``---`` line and the next ``---`` line: ``key:
    value`` lines (quotes stripped), ``- item`` lists under a key with no value, and
    inline lists ``key: [a, "b"]``. No YAML library. Returns the keys and the offset of
    the body; ({}, 0) with none."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip() != "---":
        return {}, 0
    patterns = _links_patterns()
    front: Dict[str, Any] = {}
    key: Optional[str] = None
    offset = len(lines[0])
    for line in lines[1:]:
        offset += len(line)
        bare = line.rstrip("\r\n")
        if bare.rstrip() == "---":
            return front, offset
        match = patterns["front_key"].match(bare)
        if match:
            key, raw = match.group(1), (match.group(2) or "").strip()
            if raw.startswith("[") and raw.endswith("]"):
                front[key] = _links_flow_list(raw[1:-1])
            else:
                value = _links_unquote(raw)
                front[key] = [] if value == "" else value
            continue
        item = patterns["front_item"].match(bare)
        if item and key is not None and isinstance(front.get(key), list):
            front[key].append(_links_unquote(item.group(1)))
    return {}, 0


def _links_flow_list(inner: str) -> List[str]:
    """The items of an inline list without its brackets: split on the commas outside
    quotes, each item unquoted as a ``- item`` line is; an empty item goes."""
    items: List[str] = []
    start, quote = 0, ""
    for at, ch in enumerate(inner + ","):
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "\"'":
            quote = ch
        elif ch == ",":
            item = inner[start:at].strip()
            if item:
                items.append(_links_unquote(item))
            start = at + 1
    if quote and inner[start:].strip():
        items.append(_links_unquote(inner[start:]))
    return items


def _links_unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def links_read_documents(project_dir: Path, homes: Dict[str, str],
                         kinds: Optional[Set[str]]) -> Dict[str, LinkDocument]:
    """Every file that a home's glob matches under ``project_dir``, once, keyed by its
    path from the project directory, kept when its home is in ``kinds`` (all with
    None). Each file is classed with the full ``homes``, a worklog before a PRD, as
    ``classify_artifact`` does; so a filter never changes a class. A file that cannot be
    read as UTF-8 is skipped.

    Nothing outside the project directory is read: a glob with a ``..`` part is skipped,
    as ``_is_safe_ref`` in ``artifacts.py`` refuses ``..``, and so is a match whose
    resolved path leaves the project (a symlinked file or directory). A symlink that
    stays inside is read under its own path, the path the home's glob names."""
    root = project_dir.resolve()
    order = [k for k in ("worklog", "adr", "prd") if k in homes]
    order += [k for k in homes if k not in order]
    found: Dict[str, str] = {}
    for kind in order:
        pattern = homes[kind]
        if not isinstance(pattern, str):
            continue
        pattern = pattern[2:] if pattern.startswith("./") else pattern
        if (not pattern or pattern.startswith("/") or Path(pattern).is_absolute()
                or ".." in PurePosixPath(pattern).parts):
            continue
        try:
            matches = sorted(root.glob(pattern))
        except (OSError, ValueError, NotImplementedError):
            continue
        for path in matches:
            try:
                rel = path.relative_to(root).as_posix()
            except ValueError:
                continue
            if rel in found:
                continue
            try:
                real = path.resolve()
            except (OSError, RuntimeError):
                continue
            if (real != root and root not in real.parents) or not path.is_file():
                continue
            found[rel] = classify_artifact(rel, homes) or kind
    docs: Dict[str, LinkDocument] = {}
    for rel in sorted(found):
        home = found[rel]
        if kinds is not None and home not in kinds:
            continue
        try:
            text = (root / rel).read_text(encoding="utf-8")
        except (OSError, ValueError):
            continue
        front, body_at = links_front_matter(text)
        docs[rel] = {"path": rel, "home": home, "text": text, "front": front,
                     "body_at": body_at}
    return docs


def links_tracked_files(project_dir: Path) -> Optional[List[str]]:
    """``git ls-files`` of the project directory, paths from that directory; None when
    it is no git repository or git cannot run. Reads only: no optional locks. Known
    limit: a project directory above its repositories (an umbrella) gives None."""
    out = _links_git(project_dir, "ls-files", "-z")
    if out is None:
        return None
    return [path for path in out.split("\0") if path]


def _links_git(project_dir: Path, *args: str) -> Optional[str]:
    """The output of one read-only git command; None when git fails or cannot run."""
    import subprocess

    try:
        proc = subprocess.run(
            ["git", "--no-optional-locks", "-C", str(project_dir), *args],
            stdin=subprocess.DEVNULL, capture_output=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.decode("utf-8", "surrogateescape")


def links_head(project_dir: Path) -> Optional[str]:
    """The HEAD commit of the project directory's repository; None with none."""
    out = _links_git(project_dir, "rev-parse", "HEAD")
    head = out.strip() if out else ""
    return head or None


def _links_open_ro(path: Path) -> sqlite3.Connection:
    """``mode=ro``, then ``mode=ro&immutable=1`` when the first open or its first read
    raises ``OperationalError``. Never read-write."""
    base = path.resolve().as_uri()
    try:
        conn = sqlite3.connect(base + "?mode=ro", uri=True)
    except sqlite3.OperationalError:
        return sqlite3.connect(base + "?mode=ro&immutable=1", uri=True)
    try:
        conn.execute("SELECT count(*) FROM sqlite_master").fetchone()
    except sqlite3.OperationalError:
        conn.close()
        return sqlite3.connect(base + "?mode=ro&immutable=1", uri=True)
    except BaseException:
        conn.close()
        raise
    return conn


def links_read_events(db_path: Path,
                      types: Sequence[str]) -> Tuple[List[Event], Optional[int]]:
    """The events of these types in ``seq`` order (``store.read_events``) and the
    highest ``seq`` of the whole journal, read through a ``mode=ro`` connection that is
    closed before the function returns. When that open or its first read fails, as on
    a WAL journal with no ``-shm`` file under the SQLite that macOS ships, it opens the
    journal again with ``immutable=1`` (``_open_ro`` in ``_codegraph.py``). An
    ``immutable=1`` read takes no lock, so a write that lands during the read can make
    the read fail; it never writes. Raises ``InfraError`` when the database is missing
    or cannot be read."""
    path = Path(db_path)
    if not path.is_file():
        raise InfraError("no journal database at %s" % path)
    try:
        conn = _links_open_ro(path)
    except sqlite3.Error as exc:
        raise InfraError("cannot open the journal %s read-only: %s" % (path, exc)) from exc
    try:
        conn.row_factory = sqlite3.Row
        events = read_events(conn, types=tuple(types))
        top = conn.execute("SELECT MAX(seq) FROM events").fetchone()[0]
    except sqlite3.Error as exc:
        raise InfraError("cannot read the journal %s: %s" % (path, exc)) from exc
    finally:
        conn.close()
    return events, (int(top) if top is not None else None)


# --------------------------------------------------------------------------
# Text helpers of the extractors
# --------------------------------------------------------------------------


class _links_DocText:
    """One document's line starts and headings, computed once per extractor call."""

    def __init__(self, text: str) -> None:
        from bisect import bisect_right

        self._bisect_right = bisect_right
        self.text = text
        self.starts = [0]
        self.starts.extend(itertools.accumulate(map((1).__add__,
                                                    map(len, text.split("\n")[:-1]))))
        # (offset, level, text) of each heading outside a fenced code block.
        self.headings: List[Tuple[int, int, str]] = []
        # Each heading's chain: its own text and the texts of the headings above it.
        self.chains: List[Tuple[str, ...]] = []
        fence: Optional[str] = None
        stack: List[Tuple[int, str]] = []
        for match in _links_patterns()["outline"].finditer(text):
            if match.group(1):
                if fence is None:
                    fence = match.group(1)
                elif match.group(1) == fence:
                    fence = None
                continue
            if fence is not None:
                continue
            level, title = len(match.group(2)), match.group(3).rstrip("\r")
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, title))
            self.headings.append((match.start(), level, title))
            self.chains.append(tuple(name for _, name in stack))
        self.offsets = [start for start, _, _ in self.headings]

    def line(self, pos: int) -> int:
        """The 1-based line of an offset."""
        return self._bisect_right(self.starts, pos)

    def chain(self, pos: int) -> Tuple[str, ...]:
        """The heading of an offset and the headings above it, nearest last."""
        index = self._bisect_right(self.offsets, pos) - 1
        return self.chains[index] if index >= 0 else ()

    def section(self, title_start: str) -> Optional[Tuple[int, int]]:
        """The body of the first heading whose text starts with ``title_start``, up to
        the next heading of its level or a higher one: (start, end); None with none."""
        for index, (start, level, title) in enumerate(self.headings):
            if not title.startswith(title_start):
                continue
            body = self.text.find("\n", start)
            body = len(self.text) if body < 0 else body + 1
            for later, later_level, _ in self.headings[index + 1:]:
                if later_level <= level:
                    return body, later
            return body, len(self.text)
        return None


@functools.lru_cache(maxsize=512)
def _links_text(text: str) -> _links_DocText:
    """One _links_DocText per text: several extractors read the same document."""
    return _links_DocText(text)


def _links_document_kind(doc: LinkDocument) -> str:
    return doc["home"] if doc["home"] in LINKS_DOCUMENT_KINDS else "doc"


def _links_add_documents(graph: LinkGraph, docs: Dict[str, LinkDocument]) -> None:
    """A node per document; a second call adds nothing."""
    for path, doc in docs.items():
        if path in graph.nodes:
            continue
        kind = _links_document_kind(doc)
        data: Dict[str, Any] = {}
        if kind == "doc":
            data["home"] = doc["home"]
        for key in ("title", "status"):
            if isinstance(doc["front"].get(key), str):
                data[key] = doc["front"][key]
        flag = 0
        if kind == "worklog":
            flag = int(_links_text(doc["text"]).section("Traceability") is not None)
        graph.node(path, kind, label=data.get("title"), flag=flag, data=data)


def _links_relative(doc_path: str, ref: str) -> Optional[str]:
    """A reference written in a document, as a path from the project directory: read
    from the document's own directory; None for a URL or a path that leaves the
    project."""
    ref = ref.split("#", 1)[0].strip()
    if not ref or "://" in ref or ref.startswith(("/", "~")):
        return None
    path = posixpath.normpath(posixpath.join(posixpath.dirname(doc_path), ref))
    return None if path == ".." or path.startswith("../") else path


def _links_front_line(doc: LinkDocument, needle: str) -> Optional[int]:
    """The line of the front matter that holds ``needle``; None when none does."""
    at = doc["text"].find(needle, 0, doc["body_at"] or len(doc["text"]))
    return doc["text"].count("\n", 0, at) + 1 if at >= 0 else None


def _links_worklog_prd(graph: LinkGraph, path: str, doc: LinkDocument,
                       docs: Dict[str, LinkDocument]) -> Optional[Tuple[str, str]]:
    """R1 and FR-004: the PRD a worklog implements and the `via`; None with none. A
    ``prd:`` path that names no PRD gives an unresolved record, then the name rule."""
    value = doc["front"].get("prd")
    if isinstance(value, str) and value.split("#", 1)[0].strip().endswith(".md"):
        for candidate in (_links_relative(path, value), _links_relative("", value)):
            if candidate in docs and docs[candidate]["home"] == "prd":
                return candidate, "frontmatter"
        graph.unresolve(path, _links_front_line(doc, value), value,
                        "prd: names no PRD of the artifact homes")
    if path.endswith(".worklog.md"):
        same = path[: -len(".worklog.md")] + ".md"
        if same in docs and docs[same]["home"] == "prd":
            return same, "filename"
    return None


def _links_cap(text: str) -> str:
    return text.strip()[:LINKS_TEXT_CAP]


def _links_tasks(doc: LinkDocument) -> List[Tuple[str, int, str, bool]]:
    """R4, R5: (id, line, text, done) of each task of the Build Plan, the first line of
    a repeated id only. The text is the line after the id and the indented lines after
    it that are no bullets, joined with a space."""
    text = doc["text"]
    start, end = _build_plan_span(text)
    region = text[start:end]
    continuation = _links_patterns()["continuation"]
    lines = _links_text(text)
    out: List[Tuple[str, int, str, bool]] = []
    seen: Set[str] = set()
    for match in _PLAN_TASK_RE.finditer(region):
        task_id = match.group(2) or match.group(3)
        if task_id in seen:
            continue
        seen.add(task_id)
        # `^\s*` in the task pattern can begin on a blank line above: count to the box.
        line = lines.line(start + match.start(1))
        wrapped = continuation.match(region, match.end()).group(0)
        parts = [match.group(4).strip()] + [part.strip() for part in wrapped.split("\n")]
        out.append((task_id, line, " ".join(part for part in parts if part),
                    match.group(1) != " "))
    return out


def _links_add_tasks(graph: LinkGraph, path: str, doc: LinkDocument,
                     plans: bool) -> List[Tuple[str, int, str, bool]]:
    """A node per task; with ``plans``, the worklog's PLANS link to each."""
    tasks = _links_tasks(doc)
    for task_id, line, text, done in tasks:
        node_id = graph.node("%s#%s" % (path, task_id), "task", label=task_id, doc=path,
                             line=line, data={"text": _links_cap(text), "done": done})
        if plans:
            graph.edge(path, "PLANS", node_id, "plan", doc=path, line=line)
    return tasks


def _links_split_files_part(text: str) -> Tuple[str, Optional[str]]:
    """A task's text without its ``file(s):`` part, and the part (None with none)."""
    match = _links_patterns()["files_part"].search(text)
    if match is None:
        return text, None
    return text[: match.start()] + text[match.end():], match.group(1)


def _links_trace_items(text: str, span: Tuple[int, int],
                       lines: _links_DocText) -> List[Tuple[int, str]]:
    """R6: (line, text) of each Traceability item: a bullet with its indented lines, or
    one table row with the first cell as the left side of an arrow."""
    items: List[List[Any]] = []
    current: Optional[List[Any]] = None
    first = lines.line(span[0])
    for number, raw in enumerate(text[span[0]:span[1]].split("\n")):
        stripped = raw.strip()
        if not stripped:
            current = None
        elif stripped.startswith("|"):
            current = None
            cells = [cell.strip() for cell in stripped.strip("|").split("|")]
            if cells and not all(set(cell) <= set("-: ") for cell in cells):
                items.append([first + number, cells[0] + " → " + " ; ".join(cells[1:])])
        elif stripped[:1] in "-*+" and stripped[1:2] in (" ", "\t"):
            current = [first + number, stripped[2:]]
            items.append(current)
        elif current is not None and raw[:1] in (" ", "\t"):
            current[1] += " " + stripped
        else:
            current = None
    return [(line, item) for line, item in items]


def _links_expand_ids(graph: LinkGraph, path: str, line: int,
                      match: Any) -> List[str]:
    """R8: the ids of one id or one range of ids."""
    if not match.group("rr"):
        return [match.group("r")]
    low, high = int(match.group("ra")), int(match.group("rb"))
    if low > high or high - low > 100:
        graph.unresolve(path, line, match.group(0), "a range of ids that runs backward "
                        "or spans more than 100 ids")
        return []
    width = len(match.group("ra"))
    return ["%s-%0*d" % (match.group("rp"), width, n) for n in range(low, high + 1)]


def _links_expand_tasks(graph: LinkGraph, path: str, line: int, match: Any,
                        planned: Sequence[str]) -> List[str]:
    """R8: the tasks of one task id or one range; a range keeps the planned ids only."""
    if not match.group("tr"):
        task_id = match.group("t")
        if task_id in planned:
            return [task_id]
        graph.unresolve(path, line, task_id, "no %s in this worklog's plan" % task_id)
        return []
    low, high = int(match.group("ta")), int(match.group("tb"))
    tasks = [task for task in planned if low <= int(task[1:]) <= high]
    if not tasks:
        graph.unresolve(path, line, match.group(0), "no task of this worklog's plan "
                        "in this range")
    return tasks


def _links_mappings(graph: LinkGraph, path: str, line: int, item: str,
                    planned: Sequence[str]) -> List[Tuple[List[str], List[str]]]:
    """R7: the (ids, tasks) mappings of one item. Ids collect until an arrow, tasks
    collect after it, and the next id after an arrow starts a new mapping."""
    mappings: List[Tuple[List[str], List[str]]] = []
    ids: List[str] = []
    tasks: List[str] = []
    arrow = False
    for match in _links_patterns()["ids"].finditer(item):
        if match.group("rr") or match.group("r"):
            if arrow:
                mappings.append((ids, tasks))
                ids, tasks, arrow = [], [], False
            ids.extend(_links_expand_ids(graph, path, line, match))
        elif match.group("a"):
            arrow = True
        elif arrow:
            tasks.extend(_links_expand_tasks(graph, path, line, match, planned))
    mappings.append((ids, tasks))
    return [(ids, tasks) for ids, tasks in mappings if ids]


def _links_adr_homes(docs: Dict[str, LinkDocument]) -> Dict[str, Dict[str, str]]:
    """Each ADR home's directory to its ADRs by number."""
    number = _links_patterns()["adr_number"]
    homes: Dict[str, Dict[str, str]] = {}
    for path, doc in docs.items():
        if doc["home"] != "adr":
            continue
        directory, _, name = path.rpartition("/")
        match = number.match(name)
        if match:
            homes.setdefault(directory, {}).setdefault(match.group(1), path)
    return homes


def _links_nearest_home(homes: Dict[str, Dict[str, str]], path: str) -> Optional[str]:
    """R10: the ADR home with the longest common path prefix with the document; None
    on a tie between several homes."""
    parts = path.split("/")[:-1]
    best: List[str] = []
    score = -1
    for directory in homes:
        common = 0
        for mine, theirs in zip(parts, directory.split("/") if directory else []):
            if mine != theirs:
                break
            common += 1
        if common > score:
            best, score = [directory], common
        elif common == score:
            best.append(directory)
    return best[0] if len(best) == 1 else None


def _links_qualified(homes: Dict[str, Dict[str, str]],
                     word: Optional[str]) -> Optional[str]:
    """R10: the ADR home a word before "ADR" selects: a top directory of the home, or
    that directory's last hyphen part; None when no home or several match."""
    if not word:
        return None
    word = word.lower()
    hits = [directory for directory in homes
            if word in (directory.split("/")[0].lower(),
                        directory.split("/")[0].rsplit("-", 1)[-1].lower())]
    return hits[0] if len(hits) == 1 else None


def _links_prose_change(graph: LinkGraph, text: str, body_at: int, at: int, path: str,
                        target: str, line: int) -> None:
    """R11 in an ADR's prose, for the ADR number at ``at``."""
    patterns = _links_patterns()
    if patterns["amended_by"].search(text[max(body_at, at - 24):at]):
        graph.edge(target, "AMENDS", path, "prose", doc=path, line=line)
        return
    start = max(text.rfind(".", body_at, at), text.rfind(";", body_at, at),
                text.rfind("\n\n", body_at, at), body_at - 1) + 1
    sentence = text[start:at]
    verbs = list(patterns["verb"].finditer(sentence))
    if not verbs:
        return
    verb = verbs[-1].group(1).lower()
    after = sentence[verbs[-1].end():]
    if patterns["negation"].search(after):
        return
    if verb == "superseded":
        if patterns["by"].search(after):
            graph.edge(target, "SUPERSEDES", path, "prose", doc=path, line=line)
    else:
        graph.edge(path, "AMENDS" if verb == "amends" else "SUPERSEDES", target, "prose",
                   doc=path, line=line)


def _links_status_changes(graph: LinkGraph, path: str, doc: LinkDocument,
                          homes: Dict[str, Dict[str, str]], near: Optional[str],
                          cites: bool) -> None:
    """R11 in an ADR's ``status:`` line, a bare number included ("amended by 0007")."""
    status = doc["front"].get("status")
    if not isinstance(status, str):
        return
    patterns = _links_patterns()
    line = _links_front_line(doc, "status:")
    for clause in patterns["status_clause"].finditer(status):
        verb, rest = clause.group(1).lower(), clause.group(2)
        passive = verb in ("amended", "superseded")
        if passive:
            by = patterns["by"].search(rest)
            if by is None:
                continue
            rest = rest[by.end():]
        if patterns["negation"].search(rest):
            continue
        for number in patterns["status_number"].finditer(rest):
            home = _links_qualified(homes, number.group(1))
            token = ("%s %s" % (number.group(1), number.group(2)) if home
                     else number.group(2))
            home = home or near
            target = homes.get(home, {}).get(number.group(2)) if home is not None else None
            if target is None:
                graph.unresolve(path, line, token, _links_adr_reason(home, number.group(2)))
                continue
            if target == path:
                continue
            link_type = "AMENDS" if verb.startswith("amend") else "SUPERSEDES"
            if passive:
                graph.edge(target, link_type, path, "frontmatter", doc=path, line=line)
            else:
                graph.edge(path, link_type, target, "frontmatter", doc=path, line=line)
            if cites:
                graph.edge(path, "CITES", target, "frontmatter", doc=path, line=line)


def _links_adr_reason(home: Optional[str], number: str) -> str:
    if home is None:
        return "no ADR home is nearest to this document"
    return "no ADR %s in the ADR home %s" % (number, home)


def _links_path_cites(graph: LinkGraph, path: str, doc: LinkDocument,
                      docs: Dict[str, LinkDocument], lines: _links_DocText) -> None:
    """CITES by a path to an ADR file in the body: from the document's directory, from
    the project directory, or under the document's own top directory."""
    text = doc["text"]
    top = path.split("/docs/", 1)[0] if "/docs/" in path else None
    failed: Set[str] = set()
    patterns = _links_patterns()
    for match in patterns["md_end"].finditer(text, doc["body_at"]):
        start = match.start()
        while start > doc["body_at"] and (text[start - 1].isalnum()
                                          or text[start - 1] in "_./-"):
            start -= 1
        token = text[start:match.end()]
        if not patterns["adr_file"].search(token):
            continue
        candidates = [_links_relative(path, token), _links_relative("", token)]
        if top:
            candidates.append(_links_relative("", top + "/" + token))
        target = next((c for c in candidates if c in docs and docs[c]["home"] == "adr"),
                      None)
        line = lines.line(start)
        if target is None:
            if ("adr/" in token and token not in failed
                    and not any(c in docs for c in candidates)):
                failed.add(token)
                graph.unresolve(path, line, token, "no ADR document at this path")
            continue
        if target != path:
            graph.edge(path, "CITES", target, "path", doc=path, line=line)


def _links_journal_path(value: Any, docs: Dict[str, LinkDocument]) -> Optional[str]:
    """A document path a journal event names, as a key of ``docs``; None when it names
    none. A leading ``./`` goes; an absolute path matches the one document it ends with."""
    if not isinstance(value, str):
        return None
    path = value.split("#", 1)[0].strip()
    while path.startswith("./"):
        path = path[2:]
    if path in docs:
        return path
    if path.startswith("/"):
        hits = [doc for doc in docs if path.endswith("/" + doc)]
        return hits[0] if len(hits) == 1 else None
    return None


def _links_stream_worklog(events: Sequence[Event], docs: Dict[str, LinkDocument]
                          ) -> Tuple[Optional[str], Optional[Event]]:
    """The stream's worklog: the last ``design-committed.worklog``, else the first
    ``task-done.worklog``. Returns the document (None when the path names none) and the
    event that named it (None when no event did)."""
    named = [e for e in events if e.type == "design-committed"
             and isinstance(e.data.get("worklog"), str)]
    if named:
        event: Optional[Event] = named[-1]
    else:
        event = next((e for e in events if e.type == "task-done"
                      and isinstance(e.data.get("worklog"), str)), None)
    if event is None:
        return None, None
    path = _links_journal_path(event.data["worklog"], docs)
    if path is not None and docs[path]["home"] != "worklog":
        path = None
    return path, event


def _links_list_items(doc: LinkDocument) -> List[Tuple[int, str]]:
    """(line, text) of each ``-`` or ``*`` list item of a document, with its indented
    lines that are no bullets."""
    items: List[List[Any]] = []
    current: Optional[List[Any]] = None
    for number, raw in enumerate(doc["text"].split("\n"), start=1):
        stripped = raw.strip()
        if stripped[:1] in ("-", "*") and stripped[1:2] in (" ", "\t"):
            current = [number, stripped[2:].strip()]
            items.append(current)
        elif stripped and current is not None and raw[:1] in (" ", "\t"):
            current[1] += " " + stripped
        else:
            current = None
    return [(line, text) for line, text in items]


def _links_sentence_index(items: List[Tuple[int, str]]
                          ) -> Dict[str, Tuple[int, str]]:
    """FR-015, for every key at once: each backticked token's last path part to the
    first list item that holds it, (line, capped text). A key's sentence is the entry of
    its own last path part, ``path:line``; so `x.py:4` matches `a/x.py:4` and never
    `a/myx.py:4`."""
    backticked = _links_patterns()["backticked"]
    index: Dict[str, Tuple[int, str]] = {}
    for line, text in items:
        for token in backticked.findall(text):
            index.setdefault(token.strip().rsplit("/", 1)[-1], (line, _links_cap(text)))
    return index


def _links_findings_of(graph: LinkGraph, stream: str, events: Sequence[Event],
                       worklog: Optional[str], docs: Dict[str, LinkDocument],
                       files: LinkFiles,
                       items: Dict[str, Dict[str, Tuple[int, str]]]) -> None:
    """R15: a finding node per key whose last disposition in the stream is rejected or
    deferred, with its IN and ON links."""
    verdicts = [e for e in events if e.type == "review-verdict"
                and e.data.get("verdict") in get_args(ReviewVerdict)]
    for key, entry in _position_dispositions(events, verdicts).items():
        status = entry["state"]
        if status not in LINKS_FINDING_STATUSES:
            continue
        seq = entry["seq"]
        line: Optional[int] = None
        text: Optional[str] = None
        if worklog is not None:
            if worklog not in items:
                items[worklog] = _links_sentence_index(_links_list_items(docs[worklog]))
            line, text = items[worklog].get(key.rsplit("/", 1)[-1], (None, None))
        node_id = graph.node("event:%d#%s" % (seq, key), "finding", label=key, data={
            "key": key, "status": status, "stream": stream, "seq": seq,
            "worklog": worklog, "line": line, "text": text,
        })
        source = "event:%d" % seq
        graph.edge(node_id, "IN", graph.node("stream:" + stream, "stream", label=stream),
                   "event", doc=source)
        path = key.rsplit(":", 1)[0] if ":" in key else key
        hits = files.suffix_hits(path) if files.known else []
        if len(hits) == 1:
            graph.edge(node_id, "ON", graph.node(hits[0], "file"), "event", doc=source)
        elif not files.known:
            graph.unresolve(source, None, key, "no git repository")
        elif hits:
            graph.unresolve(source, None, key, "%d tracked files end with this path"
                            % len(hits))
        else:
            graph.unresolve(source, None, key, "no tracked file ends with this path")


def _links_events_of(graph: LinkGraph, stream: str, events: Sequence[Event],
                     worklog: Optional[str], docs: Dict[str, LinkDocument],
                     plans: Dict[str, List[str]]) -> None:
    """The ``events`` family of one stream: decision and verify-run nodes, their IN,
    OWNS of the PRD, DECIDED, PROVES. ``plans`` keeps each worklog's task ids."""
    stream_id = "stream:" + stream
    for event in events:
        source = "event:%d" % event.seq
        data = event.data
        if event.type == "clarify-passed":
            prd = _links_journal_path(data.get("prd"), docs)
            if prd is not None and docs[prd]["home"] == "prd":
                graph.node(stream_id, "stream", label=stream)
                graph.edge(stream_id, "OWNS", prd, "event", doc=source)
        elif event.type == "design-committed":
            adrs = data.get("adrs")
            named = list(adrs) if isinstance(adrs, list) else []
            if isinstance(data.get("adr"), str):
                named.append(data["adr"])
            for value in named:
                adr = _links_journal_path(value, docs)
                if adr is not None and docs[adr]["home"] == "adr":
                    graph.node(stream_id, "stream", label=stream)
                    graph.edge(stream_id, "DECIDED", adr, "event", doc=source)
                elif isinstance(value, str):
                    graph.unresolve(source, None, value,
                                    "no ADR of the artifact homes at this path")
        elif event.type in ("gate-decision", "verify-run"):
            if event.type == "gate-decision":
                gate = data.get("gate") if isinstance(data.get("gate"), str) else None
                node_data = {"gate": gate}
                if isinstance(data.get("raised_by"), str):
                    node_data["raised_by"] = data["raised_by"]
                node_id = graph.node(source, "decision", label=gate, data=node_data)
            else:
                outcome = data.get("outcome")
                node_id = graph.node(source, "verify-run", data={
                    "outcome": outcome if isinstance(outcome, str) else None})
            graph.edge(node_id, "IN", graph.node(stream_id, "stream", label=stream),
                       "event", doc=source)
            task_ids = data.get("task_ids")
            if (event.type != "verify-run" or worklog is None
                    or not isinstance(task_ids, list)):
                continue
            if worklog not in plans:
                plans[worklog] = [task[0] for task in _links_add_tasks(
                    graph, worklog, docs[worklog], plans=False)]
            planned = plans[worklog]
            for task_id in task_ids:
                if task_id in planned:
                    graph.edge(node_id, "PROVES", "%s#%s" % (worklog, task_id), "event",
                               doc=source)
                elif isinstance(task_id, str):
                    graph.unresolve(source, None, task_id,
                                    "no %s in the stream's worklog plan" % task_id)


# --------------------------------------------------------------------------
# Extract: one function per family
# --------------------------------------------------------------------------


def links_extract_requirements(graph: LinkGraph, docs: Dict[str, LinkDocument]) -> None:
    """DEFINES, IMPLEMENTS, PLANS, COVERS and TRACES: rules R1 to R9."""
    _links_add_documents(graph, docs)
    definition = _links_patterns()["definition"]
    prd_of: Dict[str, str] = {}
    for path, doc in docs.items():
        if doc["home"] != "worklog":
            continue
        target = _links_worklog_prd(graph, path, doc, docs)
        if target is not None:
            prd_of[path] = target[0]
            graph.edge(path, "IMPLEMENTS", target[0], target[1], doc=path,
                       line=_links_front_line(doc, "prd:") if target[1] == "frontmatter"
                       else None)
    defined: Dict[str, Set[str]] = {}
    for path, doc in docs.items():
        if not (doc["home"] == "prd" or (doc["home"] == "worklog" and path not in prd_of)):
            continue
        lines = _links_text(doc["text"])
        for match in definition.finditer(doc["text"], doc["body_at"]):
            rid = match.group(1)
            node_id = "%s#%s" % (path, rid)
            if node_id in graph.nodes:
                continue
            line = lines.line(match.start())
            graph.node(node_id, rid[:2].lower(), label=rid, doc=path, line=line,
                       data={"text": _links_cap(match.group(2))})
            graph.edge(path, "DEFINES", node_id, "definition", doc=path, line=line)
            defined.setdefault(path, set()).add(rid)

    def scope(worklog: str, rid: str, line: int) -> Optional[str]:
        """R1: the worklog's own definition first, then its PRD's."""
        for owner in (worklog, prd_of.get(worklog)):
            if owner is not None and rid in defined.get(owner, ()):
                return "%s#%s" % (owner, rid)
        graph.unresolve(worklog, line, rid, "no %s in this worklog or its PRD" % rid)
        return None

    ids = _links_patterns()["ids"]
    for path, doc in docs.items():
        if doc["home"] != "worklog":
            continue
        tasks = _links_add_tasks(graph, path, doc, plans=True)
        for task_id, line, text, _ in tasks:
            prose, _ = _links_split_files_part(text)
            for match in ids.finditer(prose):
                if not (match.group("rr") or match.group("r")):
                    continue
                for rid in _links_expand_ids(graph, path, line, match):
                    target = scope(path, rid, line)
                    if target is not None:
                        graph.edge("%s#%s" % (path, task_id), "COVERS", target,
                                   "task-line", doc=path, line=line)
        lines = _links_text(doc["text"])
        span = lines.section("Traceability")
        if span is None:
            continue
        planned = [task_id for task_id, _, _, _ in tasks]
        for line, item in _links_trace_items(doc["text"], span, lines):
            for rids, covered in _links_mappings(graph, path, line, item, planned):
                for rid in rids:
                    target = scope(path, rid, line)
                    if target is None:
                        continue
                    graph.edge(path, "TRACES", target, "traceability", doc=path, line=line)
                    for task_id in covered:
                        graph.edge("%s#%s" % (path, task_id), "COVERS", target,
                                   "traceability", doc=path, line=line)


def links_extract_touches(graph: LinkGraph, docs: Dict[str, LinkDocument],
                          files: LinkFiles) -> None:
    """TOUCHES from each task's ``file(s):`` part, its wrapped lines included (R5)."""
    _links_add_documents(graph, docs)
    backticked = _links_patterns()["backticked"]
    for path, doc in docs.items():
        if doc["home"] != "worklog":
            continue
        for task_id, line, text, _ in _links_add_tasks(graph, path, doc, plans=False):
            _, part = _links_split_files_part(text)
            for token in backticked.findall(part or ""):
                target, reason = files.resolve(token, path)
                if target is not None:
                    graph.edge("%s#%s" % (path, task_id), "TOUCHES",
                               graph.node(target, "file"), "plan", doc=path, line=line)
                elif reason is not None:
                    graph.unresolve(path, line, token, reason)


def links_extract_adrs(graph: LinkGraph, docs: Dict[str, LinkDocument],
                       cites: bool) -> None:
    """AMENDS and SUPERSEDES between ADRs (R10, R11); with ``cites``, also CITES from
    every document to the ADRs it names (R10), by path, and by a ``status:`` note."""
    _links_add_documents(graph, docs)
    patterns = _links_patterns()
    homes = _links_adr_homes(docs)
    for path, doc in docs.items():
        is_adr = doc["home"] == "adr"
        if not (cites or is_adr):
            continue
        text, body_at = doc["text"], doc["body_at"]
        lines = _links_text(text)
        near = _links_nearest_home(homes, path)
        failed: Set[Tuple[str, str]] = set()
        for match in patterns["adr_prose"].finditer(text, body_at):
            if match.start() > 0 and (text[match.start() - 1].isalnum()
                                      or text[match.start() - 1] == "_"):
                continue
            number = match.group(1)
            word = patterns["qualifier"].search(text, max(body_at, match.start() - 40),
                                                match.start())
            home = _links_qualified(homes, word.group(1) if word else None)
            token = "%s %s" % (word.group(1), match.group(0)) if home else match.group(0)
            home = home or near
            target = homes.get(home, {}).get(number) if home is not None else None
            line = lines.line(match.start())
            if target is None:
                reason = _links_adr_reason(home, number)
                if (token, reason) not in failed:
                    failed.add((token, reason))
                    graph.unresolve(path, line, token, reason)
                continue
            if target == path:
                continue
            if cites:
                graph.edge(path, "CITES", target, "prose", doc=path, line=line)
            if is_adr:
                _links_prose_change(graph, text, body_at, match.start(), path, target, line)
        if cites:
            _links_path_cites(graph, path, doc, docs, lines)
        if is_adr:
            _links_status_changes(graph, path, doc, homes, near, cites)


def links_extract_mentions(graph: LinkGraph, docs: Dict[str, LinkDocument],
                           files: LinkFiles, adrs: bool) -> None:
    """MENTIONS to the tracked files that documents name in backticks: from the ADRs
    with ``adrs`` (the ``adr-mentions`` family), from every other document without it
    (``mentions``). One link per document and file, with the count, the first line,
    the section, the part and the count under a Decision heading (R12, R13)."""
    _links_add_documents(graph, docs)
    patterns = _links_patterns()
    for path, doc in docs.items():
        if (doc["home"] == "adr") != adrs:
            continue
        text = doc["text"]
        lines = _links_text(text)
        worklog = doc["home"] == "worklog"
        plan = _BUILD_PLAN_RE.search(text) if worklog else None
        counts: Dict[str, Dict[str, Any]] = {}
        failed: Set[str] = set()
        for match in patterns["backticked"].finditer(text, doc["body_at"]):
            token = match.group(1)
            target, reason = files.resolve(token, path)
            if target is None:
                bare = patterns["line_suffix"].sub("", token.strip())
                if reason is not None and bare not in failed:
                    failed.add(bare)
                    graph.unresolve(path, lines.line(match.start()), token, reason)
                continue
            if target in docs:
                continue
            chain = lines.chain(match.start())
            entry = counts.get(target)
            if entry is None:
                part: Optional[str] = None
                if worklog:
                    part = "plan" if plan and match.start() > plan.start() else "design"
                    if any(patterns["review_heading"].search(title) for title in chain):
                        part = "review"
                entry = counts[target] = {
                    "n": 0, "n_decision": 0, "line": lines.line(match.start()),
                    "section": chain[-1] if chain else None, "part": part,
                }
            entry["n"] += 1
            if any(title.startswith("Decision") for title in chain):
                entry["n_decision"] += 1
        for target, entry in counts.items():
            graph.edge(path, "MENTIONS", graph.node(target, "file"), "prose", doc=path,
                       line=entry["line"], n=entry["n"],
                       data={"n_decision": entry["n_decision"],
                             "section": entry["section"], "part": entry["part"]})


def links_extract_related(graph: LinkGraph, docs: Dict[str, LinkDocument],
                          files: LinkFiles) -> None:
    """RELATED from each document's ``related:`` front matter."""
    _links_add_documents(graph, docs)
    for path, doc in docs.items():
        refs = doc["front"].get("related")
        if isinstance(refs, str):
            refs = [refs]
        if not isinstance(refs, list):
            continue
        for ref in refs:
            if not isinstance(ref, str) or not ref.strip() or "://" in ref:
                continue
            candidates = [c for c in (_links_relative(path, ref), _links_relative("", ref))
                          if c is not None]
            target = next((c for c in candidates if c in docs), None)
            if target is None:
                target = next((graph.node(c, "file") for c in candidates
                               if c in files.paths), None)
            line = _links_front_line(doc, ref)
            if target is None:
                graph.unresolve(path, line, ref,
                                "related: names no document or tracked file" if files.known
                                else "no git repository")
            elif target != path:
                graph.edge(path, "RELATED", target, "frontmatter", doc=path, line=line)


def links_extract_journal(graph: LinkGraph, docs: Dict[str, LinkDocument],
                          files: LinkFiles, events: Sequence[Event],
                          families: Sequence[str]) -> None:
    """The ``findings`` family when ``families`` holds it: the last disposition per
    stream and key (``fold._position_dispositions`` per stream), R15, the stream's
    OWNS of its worklog. The ``events`` family when ``families`` holds it."""
    _links_add_documents(graph, docs)
    streams: Dict[str, List[Event]] = {}
    for event in events:
        streams.setdefault(event.stream, []).append(event)
    items: Dict[str, Dict[str, Tuple[int, str]]] = {}
    plans: Dict[str, List[str]] = {}
    for stream, own in streams.items():
        worklog, named_by = _links_stream_worklog(own, docs)
        if "findings" in families:
            if worklog is not None and named_by is not None:
                graph.node("stream:" + stream, "stream", label=stream)
                graph.edge("stream:" + stream, "OWNS", worklog, "event",
                           doc="event:%d" % named_by.seq)
            elif named_by is not None:
                graph.unresolve("event:%d" % named_by.seq, None, named_by.data["worklog"],
                                "no worklog of the artifact homes at this path")
            _links_findings_of(graph, stream, own, worklog, docs, files, items)
        if "events" in families:
            _links_events_of(graph, stream, own, worklog, docs, plans)


def links_build(project_dir: Path, homes: Dict[str, str], families: Sequence[str],
                db_path: Optional[Path]) -> LinkBuild:
    """Read only the documents, the files and the events the families named need, and
    extract those families, no others. ``db_path`` None means no journal is read, and
    "no journal" is then missing when a family needs one."""
    wanted = set(families) & set(LINKS_FAMILIES)
    kinds: Optional[Set[str]] = set()
    if wanted & {"cites", "mentions", "related"}:
        kinds = None
    else:
        for family, need in (("requirements", {"prd", "worklog"}), ("touches", {"worklog"}),
                             ("adr-mentions", {"adr"}), ("amends", {"adr"}),
                             ("findings", {"worklog"}),
                             ("events", {"prd", "worklog", "adr"})):
            if family in wanted:
                kinds |= need
    missing: List[str] = []
    docs: Dict[str, LinkDocument] = {}
    if kinds is None or kinds:
        docs = links_read_documents(project_dir, homes, kinds)
        if not docs:
            missing.append("no artifact documents")
    files = LinkFiles(None)
    if wanted & {"touches", "adr-mentions", "mentions", "related", "findings"}:
        files = LinkFiles(links_tracked_files(project_dir))
        if not files.known:
            missing.append("no git repository")
    graph = LinkGraph()
    _links_add_documents(graph, docs)
    if "requirements" in wanted:
        links_extract_requirements(graph, docs)
    if "touches" in wanted:
        links_extract_touches(graph, docs, files)
    if wanted & {"amends", "cites"}:
        links_extract_adrs(graph, docs, cites="cites" in wanted)
    if "adr-mentions" in wanted:
        links_extract_mentions(graph, docs, files, adrs=True)
    if "mentions" in wanted:
        links_extract_mentions(graph, docs, files, adrs=False)
    if "related" in wanted:
        links_extract_related(graph, docs, files)
    journal_seq: Optional[int] = None
    journal = [family for family in ("findings", "events") if family in wanted]
    if journal:
        types: List[str] = []
        for family in journal:
            types += [t for t in LINKS_EVENT_TYPES[family] if t not in types]
        try:
            if db_path is None:
                raise InfraError("no journal")
            events, journal_seq = links_read_events(db_path, types)
        except InfraError:
            missing.append("no journal")
        else:
            links_extract_journal(graph, docs, files, events, journal)
    return LinkBuild(graph, missing, journal_seq)


# --------------------------------------------------------------------------
# Load and query
# --------------------------------------------------------------------------


_links_schema = """
CREATE TABLE node (id TEXT PRIMARY KEY, kind TEXT NOT NULL, label TEXT, doc TEXT,
                   line INTEGER, flag INTEGER, data TEXT);
CREATE TABLE edge (src TEXT NOT NULL, type TEXT NOT NULL, dst TEXT NOT NULL, via TEXT,
                   doc TEXT, line INTEGER, n INTEGER, data TEXT,
                   PRIMARY KEY (src, type, dst)) WITHOUT ROWID;
CREATE INDEX edge_dst ON edge (dst, type);
"""

# FR-012. The scope is every FR and SC node, or those of the documents in the temporary
# table `scope`. The worklogs of a defining document D are the sources of IMPLEMENTS to
# D, or D alone when D is a worklog (R2).
_links_in_scope_sql = """
SELECT r.id, r.doc, r.line, json_extract(r.data, '$.text') AS text
FROM node r
WHERE r.kind IN ('fr', 'sc') AND (:all = 1 OR r.doc IN (SELECT path FROM temp.scope))
"""

_links_uncovered_sql = """
WITH req AS (""" + _links_in_scope_sql + """), wl AS (
  SELECT i.dst AS doc, count(*) AS n, sum(w.flag = 1) AS traced
  FROM edge i JOIN node w ON w.id = i.src
  WHERE i.type = 'IMPLEMENTS'
  GROUP BY i.dst
  UNION ALL
  SELECT id, 1, flag = 1 FROM node WHERE kind = 'worklog'
)
SELECT req.id, req.doc, req.line, req.text,
  CASE
    WHEN wl.n IS NULL THEN 'no-worklog'
    WHEN EXISTS (SELECT 1 FROM edge t WHERE t.dst = req.id AND t.type = 'TRACES')
      THEN 'named-no-task'
    WHEN wl.traced = 0 THEN 'no-traceability'
    WHEN wl.traced < wl.n THEN 'partial-traceability'
    ELSE 'absent'
  END AS class
FROM req LEFT JOIN wl ON wl.doc = req.doc
WHERE NOT EXISTS (SELECT 1 FROM edge c WHERE c.dst = req.id AND c.type = 'COVERS')
ORDER BY req.doc, req.id
"""


def links_load(graph: LinkGraph) -> sqlite3.Connection:
    """The nodes and the links in ``sqlite3.connect(":memory:")``: the ``node`` and
    ``edge`` tables of the worklog's design."""
    # One encoder: json.dumps with a keyword builds a new one per call.
    encode = json.JSONEncoder(ensure_ascii=False).encode
    conn = sqlite3.connect(":memory:")
    conn.executescript(_links_schema)
    conn.executemany(
        "INSERT INTO node VALUES (?, ?, ?, ?, ?, ?, ?)",
        [(node["id"], node["kind"], node["label"], node["doc"], node["line"],
          node["flag"], encode(node["data"]))
         for node in graph.nodes.values()])
    conn.executemany(
        "INSERT INTO edge VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [(edge["src"], edge["type"], edge["dst"], edge["via"], edge["doc"], edge["line"],
          edge["n"], encode(edge["data"]))
         for edge in graph.edges.values()])
    return conn


def _links_scope(conn: sqlite3.Connection, paths: Sequence[str]) -> None:
    """The temporary table ``scope``: the paths of the call's arguments."""
    conn.execute("CREATE TEMP TABLE IF NOT EXISTS scope (path TEXT PRIMARY KEY)")
    conn.execute("DELETE FROM temp.scope")
    conn.executemany("INSERT OR IGNORE INTO temp.scope VALUES (?)",
                     [(path,) for path in paths])


def links_uncovered(conn: sqlite3.Connection, prds: Sequence[str],
                    unresolved: int, missing: Sequence[str]) -> LinkUncoveredReport:
    """Every FR and SC id that no task covers, of all PRDs or of the ones named, each
    with its class (FR-012)."""
    _links_scope(conn, prds)
    scope = {"all": 0 if prds else 1}
    total = conn.execute("SELECT count(*) FROM (" + _links_in_scope_sql + ")",
                         scope).fetchone()[0]
    classes = {name: 0 for name in LINKS_UNCOVERED_CLASSES}
    ids: List[LinkUncoveredId] = []
    for rid, doc, line, text, klass in conn.execute(_links_uncovered_sql, scope):
        classes[klass] += 1
        ids.append({"id": rid, "prd": doc, "class": klass, "line": line, "text": text})
    return {"version": LINKS_VERSION, "total": total, "uncovered": len(ids),
            "classes": classes, "ids": ids, "unresolved": unresolved,
            "missing": list(missing)}


def _links_line(record: Dict[str, Any]) -> str:
    # ensure_ascii stays on: the bytes do not depend on the locale.
    return json.dumps(record, sort_keys=True, separators=(",", ":"))


def _links_flat(record: Dict[str, Any], data: Dict[str, Any],
                fields: Dict[str, Any]) -> Dict[str, Any]:
    """RECORD with the keys of DATA, then FIELDS over them, each only when not None."""
    for source in (data, fields):
        for key, value in source.items():
            if value is not None:
                record[key] = value
    return record


def links_export(graph: LinkGraph, meta: LinkExportMeta) -> Iterator[str]:
    """The export's lines (FR-017, FR-018): the ``meta`` line, the nodes by id, the
    links by source, type and target, the unresolved records by document and line;
    keys sorted, so two runs on the same tree and journal give the same bytes."""
    yield _links_line(dict(meta))
    for node_id in sorted(graph.nodes):
        node = graph.nodes[node_id]
        record = _links_flat({}, node["data"], {
            "label": node["label"], "doc": node["doc"], "line": node["line"]})
        record.update(record="node", id=node["id"], kind=node["kind"])
        if node["kind"] == "worklog":
            record["traceability"] = bool(node["flag"])
        yield _links_line(record)
    for key in sorted(graph.edges):
        edge = graph.edges[key]
        record = _links_flat({}, edge["data"], {"doc": edge["doc"], "line": edge["line"]})
        record.update(record="edge", src=edge["src"], type=edge["type"], dst=edge["dst"],
                      via=edge["via"])
        if edge["type"] == "MENTIONS":
            record["n"] = edge["n"]
        yield _links_line(record)
    for item in sorted(graph.unresolved, key=lambda u: (
            u["doc"], u["line"] if u["line"] is not None else 0, u["token"], u["reason"])):
        yield _links_line({"record": "unresolved", "doc": item["doc"], "line": item["line"],
                           "token": item["token"], "reason": item["reason"]})


# --------------------------------------------------------------------------
# Render and the command
# --------------------------------------------------------------------------


def _links_plain(value: Any) -> str:
    """One line of printable text: whitespace runs become one space, and a control or
    format character (an escape sequence, a bidi override) becomes U+FFFD."""
    import unicodedata

    text = " ".join(str(value).split())
    return "".join("\ufffd" if unicodedata.category(ch) in ("Cc", "Cf") else ch
                   for ch in text)


def _links_missing_line(missing: Sequence[str]) -> List[str]:
    return ["missing: " + ", ".join(missing)] if missing else []


def links_render_uncovered(report: LinkUncoveredReport) -> str:
    lines = ["links uncovered (experimental): %d of %d ids have no task"
             % (report["uncovered"], report["total"]),
             "  " + ", ".join("%s %d" % (name, report["classes"].get(name, 0))
                              for name in LINKS_UNCOVERED_CLASSES),
             "  unresolved tokens in the documents: %d" % report["unresolved"]]
    lines += ["  " + line for line in _links_missing_line(report["missing"])]
    full = [row for row in report["ids"]
            if row["class"] in ("absent", "partial-traceability")]
    if full:
        lines += ["", "absent or partial-traceability:"]
        for row in full:
            lines.append("  %s  %s  line %s  %s" % (
                _links_plain(row["id"]), row["class"],
                row["line"] if row["line"] is not None else "?",
                _links_plain(row["text"] or "")))
    per_doc: Dict[str, Dict[str, int]] = {}
    for row in report["ids"]:
        if row["class"] not in ("absent", "partial-traceability"):
            counts = per_doc.setdefault(row["prd"], {})
            counts[row["class"]] = counts.get(row["class"], 0) + 1
    if per_doc:
        lines += ["", "the other classes, per document:"]
        for doc, counts in per_doc.items():
            lines.append("  %s: %s" % (_links_plain(doc), ", ".join(
                "%s %d" % (name, counts[name]) for name in LINKS_UNCOVERED_CLASSES
                if name in counts)))
    return "\n".join(lines)


def _links_add_db_flag(parser: argparse.ArgumentParser) -> None:
    """``--db`` after the action too, as ``cli._add_db_flag`` does."""
    parser.add_argument("--db", metavar="PATH", default=argparse.SUPPRESS,
                        help="path to the journal database (also accepted before the "
                             "subcommand)")


def links_add_parser(subparsers: Any) -> argparse.ArgumentParser:
    """The ``links`` parser and its two actions, each with "experimental" in its help.
    ``cli.build_parser`` calls it."""
    parser = subparsers.add_parser(
        "links",
        help="experimental: the artifact graph of the PRDs, worklogs and ADRs, built "
             "per call in memory (ADR 0046); writes nothing",
        description="Experimental: the artifact graph (ADR 0046). Each call reads the "
                    "documents of the artifact homes and, for export, the files git "
                    "tracks and the journal through a read-only connection. It builds "
                    "the links in memory, answers one action and writes nothing. "
                    + LINKS_EXIT_CODES + " A later release may remove the command.",
    )
    actions = parser.add_subparsers(dest="links_action", metavar="ACTION")
    actions.required = True
    specs = (
        ("uncovered", "experimental: every FR and SC id that no task covers, with its "
                      "class, for every PRD or for the PRDs named"),
        ("export", "experimental: every node, link and unresolved record as JSON lines "
                   "on standard output; the elapsed time on standard error"),
    )
    for name, text in specs:
        action = actions.add_parser(name, help=text,
                                    description=text + ". " + LINKS_EXIT_CODES)
        _links_add_db_flag(action)
        if name == "uncovered":
            action.add_argument("prds", nargs="*", metavar="PRD",
                                help="a PRD (or a worklog that defines ids); all when none")
        if name == "export":
            action.add_argument("--format", choices=("jsonl",), default="jsonl",
                                help="jsonl, the only format (the default)")
        else:
            action.add_argument("--json", action="store_true",
                                help="one JSON document with a version number")
    return parser


def _links_project_path(project_dir: Path, cwd: Path, arg: str) -> str:
    """An argument as a path from the project directory: read from the working
    directory, the parent's symlinks resolved, the file's own kept. A path outside the
    project directory stays as written."""
    full = os.path.normpath(os.path.join(str(cwd), arg))
    real = Path(os.path.realpath(os.path.dirname(full))) / os.path.basename(full)
    try:
        return real.relative_to(project_dir).as_posix()
    except ValueError:
        return arg


def _links_journal(args: argparse.Namespace) -> Optional[Path]:
    """The journal database of the call; None when there is none."""
    try:
        db_path = resolve_db(getattr(args, "db", None), Path.cwd()).db_path
    except InfraError:
        return None
    return db_path if db_path.is_file() else None


def links_command(args: argparse.Namespace, resolution: Optional[Resolution]) -> int:
    """Run one action. ``main`` resolves no database for ``links``: this finds the
    sidecar and the project directory itself, and it asks for the database only for
    ``export``, the one action that reads the journal. Exit 0 for an answer, an empty or
    a partial one included ("no journal" in ``missing`` when the export has no readable
    journal); 1 when the settings file cannot be read (``find_sidecar`` raises
    ``InfraError``, and ``cli.main`` turns it into exit 1, as for every journal command);
    2 for a usage error."""
    started = time.perf_counter()
    action = args.links_action
    cwd = Path.cwd()
    sidecar = find_sidecar(cwd)
    project_dir = sidecar.project_dir if sidecar is not None else cwd.resolve()
    db_path = _links_journal(args) if action == "export" else None
    build = links_build(project_dir, artifact_homes(sidecar),
                        LINKS_ACTION_FAMILIES[action], db_path)
    if action == "export":
        meta: LinkExportMeta = {
            "record": "meta", "version": LINKS_VERSION, "head": links_head(project_dir),
            "journal_seq": build.journal_seq, "nodes": len(build.graph.nodes),
            "edges": len(build.graph.edges), "unresolved": len(build.graph.unresolved),
            "missing": list(build.missing),
        }
        for line in links_export(build.graph, meta):
            sys.stdout.write(line + "\n")
        sys.stdout.flush()
        print("links export: %d ms" % round((time.perf_counter() - started) * 1000),
              file=sys.stderr)
        return EXIT_OK
    prds = [_links_project_path(project_dir, cwd, arg) for arg in args.prds]
    for prd in prds:
        if prd not in build.graph.nodes:
            print("links uncovered: no PRD document at %s" % prd, file=sys.stderr)
    conn = links_load(build.graph)
    try:
        report = links_uncovered(conn, prds, len(build.graph.unresolved), build.missing)
    finally:
        conn.close()
    print(json.dumps(report, ensure_ascii=False) if args.json
          else links_render_uncovered(report))
    return EXIT_OK
