#!/usr/bin/env python3
"""Tests of ``scripts/journal.py links``: the artifact graph, built per call in memory
(#113, ADR 0046, the PRD ``docs/prd/artifact-graph.md``).

The extraction rules run in process through ``load_journal_module``; the command runs as
a subprocess, as the other journal tests do. Fixtures are small document trees with
generic names in a temporary directory.
"""

from __future__ import annotations
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import argparse
import ast
import inspect
import json
import os
import re
import sqlite3
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path
from typing import get_args
from unittest import mock

from test_journal import (
    insert_legacy_row, JOURNAL, load_journal_module, OK, run_journal,
)

J = load_journal_module()
LINKS_SOURCE = JOURNAL.parent / "_journal" / "links.py"

# The homes of a project with one docs directory, and of one with a plugin per directory.
HOMES = {"prd": "docs/prd/*.md", "adr": "docs/adr/*.md",
         "worklog": "docs/prd/*.worklog.md"}
PLUGIN_HOMES = {"prd": "*/docs/prd/*.md", "adr": "*/docs/adr/*.md",
                "worklog": "*/docs/prd/*.worklog.md"}
PRD = "docs/prd/export.md"
WORKLOG = "docs/prd/export.worklog.md"


def _write(root: Path, files) -> None:
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            path.write_bytes(text)
        else:
            path.write_text(textwrap.dedent(text), encoding="utf-8")


def _git(root: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                          text=True, check=True)
    return proc.stdout


def _git_track(root: Path, commit: bool = False) -> None:
    """A repository in the fixture's temporary directory with every file in the index."""
    _git(root, "-c", "init.defaultBranch=main", "init", "-q")
    _git(root, "add", "-A")
    if commit:
        _git(root, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
             "commit", "-q", "-m", "fixture")


def _docs(root: Path, homes=None, kinds=None):
    return J.links_read_documents(root, homes or HOMES, kinds)


def _links(graph, link_type: str):
    """The (src, dst) pairs of one link type."""
    return {(src, dst) for (src, kind, dst) in graph.edges if kind == link_type}


class LinksCase(unittest.TestCase):
    """A temporary project directory."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def write(self, files) -> None:
        _write(self.root, files)

    def requirements(self, files, homes=None):
        self.write(files)
        graph = J.LinkGraph()
        J.links_extract_requirements(graph, _docs(self.root, homes))
        return graph

    def reasons(self, graph):
        return [(u["doc"], u["token"], u["reason"]) for u in graph.unresolved]


def _defined_names(path: Path):
    """The names a module's own top-level statements bind: functions, classes and
    assignments; imports excluded."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.append(node.name)
        elif isinstance(node, ast.Assign):
            names.extend(t.id for t in node.targets if isinstance(t, ast.Name))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.append(node.target.id)
    return names


class TestCommandSurface(unittest.TestCase):
    """T002: today's command surface stays as it is."""

    def test_top_help_lists_every_command(self):
        proc = run_journal(["--help"])
        self.assertEqual(proc.returncode, OK, proc.stderr)
        # The subcommands print one per line, indented by four spaces, under COMMAND.
        listed = set(re.findall(r"^    ([a-z][a-z-]*)(?:\s|$)", proc.stdout, re.MULTILINE))
        self.assertEqual(listed, set(J.COMMANDS))

    def test_every_command_help_exits_0(self):
        for command in sorted(J.COMMANDS):
            with self.subTest(command=command):
                proc = run_journal([command, "--help"])
                self.assertEqual(proc.returncode, OK, proc.stderr)
                self.assertIn("usage:", proc.stdout)


class TestLinksNames(unittest.TestCase):
    """T003: journal.py copies every module's names into one namespace, and a later
    module wins. links.py keeps its own names apart."""

    def test_every_defined_name_has_the_prefix(self):
        bad = [name for name in _defined_names(LINKS_SOURCE)
               if not (name.startswith(("links_", "_links_", "LINKS_"))
                       or name.startswith("Link"))]
        self.assertEqual(bad, [])

    def test_no_defined_name_exists_in_another_module(self):
        package = J._package
        links = package.links
        clashes = []
        for name in _defined_names(LINKS_SOURCE):
            for module in package._LAYERS:
                if module is links or name not in vars(module):
                    continue
                if vars(module)[name] is not vars(links)[name]:
                    clashes.append(f"{module.__name__}.{name}")
        self.assertEqual(clashes, [])

    def test_links_sits_after_digest_and_before_cli(self):
        layers = [m.__name__.rsplit(".", 1)[-1] for m in J._package._LAYERS]
        self.assertEqual(layers.index("links"), layers.index("digest") + 1)
        self.assertEqual(layers.index("cli"), layers.index("links") + 1)

    def test_import_compiles_no_pattern(self):
        source = LINKS_SOURCE.read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in tree.body:
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                calls = [n for n in ast.walk(node) if isinstance(n, ast.Call)
                         and isinstance(n.func, ast.Attribute)
                         and n.func.attr == "compile"]
                self.assertEqual(calls, [], ast.get_source_segment(source, node))



# --------------------------------------------------------------------------
# T010: the read, the front matter, the definitions, IMPLEMENTS (FR-001 to FR-004)
# --------------------------------------------------------------------------

PRD_TEXT = """\
    ---
    type: prd
    title: "PRD: export"
    status: clarified
    ---

    # PRD: export

    - **FR-001** — The export prints one line per record.
    - **FR-002**: The export sorts its keys.
    * **SC-001** — Two runs print the same bytes.
    """


class TestLinksFrontMatter(unittest.TestCase):

    def test_key_value_quotes_and_lists(self):
        text = textwrap.dedent("""\
            ---
            title: "PRD: a title"
            status: 'accepted'
            prd: ./export.md
            tags: []
            related:
              - "../adr/0001-x.md"
              - ./other.md
            ---
            # Body
            """)
        front, body_at = J.links_front_matter(text)
        self.assertEqual(front, {
            "title": "PRD: a title", "status": "accepted", "prd": "./export.md",
            "tags": [], "related": ["../adr/0001-x.md", "./other.md"],
        })
        self.assertEqual(text[body_at:], "# Body\n")

    def test_an_inline_flow_list(self):
        """Shipgate's ADRs 0001 to 0013 write `related:` as an inline flow list."""
        text = textwrap.dedent("""\
            ---
            title: "[draft] a, b"
            related: ["../prd/journal.md", "./0001-x.md"]
            tags: [adr, 'a, b', "c"]
            spaced: [ "x" ,  y , ]
            empty: []
            items:
              - "./0002-y.md"
            ---
            """)
        front, _ = J.links_front_matter(text)
        self.assertEqual(front, {
            "title": "[draft] a, b", "related": ["../prd/journal.md", "./0001-x.md"],
            "tags": ["adr", "a, b", "c"], "spaced": ["x", "y"], "empty": [],
            "items": ["./0002-y.md"],
        })

    def test_no_front_matter(self):
        self.assertEqual(J.links_front_matter("# Title\n\ntext\n"), ({}, 0))
        self.assertEqual(J.links_front_matter("---\ntitle: x\nno end\n"), ({}, 0))


class TestLinksRead(LinksCase):

    def test_each_home_and_a_worklog_classed_before_a_prd(self):
        self.write({PRD: PRD_TEXT, WORKLOG: "# Worklog\n", "docs/adr/0001-x.md": "# 0001\n",
                    "docs/other/readme.md": "# not a home\n"})
        docs = _docs(self.root)
        self.assertEqual({path: doc["home"] for path, doc in docs.items()}, {
            PRD: "prd", WORKLOG: "worklog", "docs/adr/0001-x.md": "adr",
        })
        self.assertEqual(docs[PRD]["front"]["title"], "PRD: export")
        self.assertTrue(docs[PRD]["text"][docs[PRD]["body_at"]:].startswith("\n# PRD"))

    def test_the_kinds_filter_never_changes_a_class(self):
        self.write({PRD: PRD_TEXT, WORKLOG: "# Worklog\n",
                    "docs/adr/0001-x.md": "# 0001\n"})
        self.assertEqual(set(_docs(self.root, kinds={"prd"})), {PRD})
        self.assertEqual(set(_docs(self.root, kinds={"adr"})), {"docs/adr/0001-x.md"})
        self.assertEqual(set(_docs(self.root, kinds={"prd", "worklog"})), {PRD, WORKLOG})

    def test_an_extra_home_is_a_doc_node_even_when_named_task(self):
        homes = dict(HOMES, task="docs/notes/*.md")
        self.write({"docs/notes/a.md": "---\ntitle: A note\n---\n# A\n", PRD: PRD_TEXT})
        docs = _docs(self.root, homes)
        self.assertEqual(docs["docs/notes/a.md"]["home"], "task")
        self.assertEqual(set(_docs(self.root, homes, kinds={"prd"})), {PRD})
        graph = J.LinkGraph()
        J.links_extract_requirements(graph, docs)
        node = graph.nodes["docs/notes/a.md"]
        self.assertEqual(node["kind"], "doc")
        self.assertEqual(node["data"]["home"], "task")
        self.assertEqual(node["data"]["title"], "A note")
        self.assertEqual(graph.nodes[PRD]["kind"], "prd")
        self.assertEqual(graph.nodes[PRD]["data"]["status"], "clarified")

    def test_a_file_that_is_no_utf8_is_skipped(self):
        self.write({PRD: PRD_TEXT, "docs/prd/bad.md": b"\xff\xfe\x00bad"})
        self.assertEqual(set(_docs(self.root)), {PRD})


class TestLinksReadStaysInTheProject(LinksCase):
    """No home glob reads a file outside the project directory: not by a `..` part, not
    through a symlinked file, not through a symlinked directory."""

    def setUp(self):
        super().setUp()
        self.project = self.root / "project"
        _write(self.root / "outside", {"x.md": "# outside\n", "prd/y.md": "# outside\n"})
        _write(self.project, {PRD: PRD_TEXT})

    def test_a_home_with_a_parent_part(self):
        for pattern in ("../outside/*.md", "docs/../../outside/*.md", "./../outside/*.md"):
            with self.subTest(pattern=pattern):
                docs = _docs(self.project, dict(HOMES, extra=pattern))
                self.assertEqual(set(docs), {PRD})

    def test_a_symlinked_file_that_points_out(self):
        (self.project / "docs/prd/link.md").symlink_to(self.root / "outside/x.md")
        self.assertEqual(set(_docs(self.project)), {PRD})

    def test_a_symlinked_directory_that_points_out(self):
        (self.project / "docs/notes").symlink_to(self.root / "outside/prd",
                                                 target_is_directory=True)
        docs = _docs(self.project, dict(HOMES, notes="docs/notes/*.md"))
        self.assertEqual(set(docs), {PRD})

    def test_a_symlink_inside_the_project_is_read_under_its_own_path(self):
        (self.project / "docs/prd/alias.md").symlink_to(self.project / PRD)
        docs = _docs(self.project)
        self.assertEqual(set(docs), {PRD, "docs/prd/alias.md"})
        self.assertEqual(docs["docs/prd/alias.md"]["text"], docs[PRD]["text"])


class TestLinksDefinitions(LinksCase):

    def test_a_prd_defines_scoped_ids(self):
        graph = self.requirements({PRD: PRD_TEXT, "docs/prd/other.md": PRD_TEXT})
        node = graph.nodes[PRD + "#FR-001"]
        self.assertEqual((node["kind"], node["label"], node["doc"], node["line"]),
                         ("fr", "FR-001", PRD, 9))
        self.assertEqual(node["data"]["text"], "The export prints one line per record.")
        self.assertEqual(graph.nodes[PRD + "#SC-001"]["kind"], "sc")
        self.assertIn("docs/prd/other.md#FR-001", graph.nodes)
        self.assertEqual(graph.edges[(PRD, "DEFINES", PRD + "#FR-002")]["via"],
                         "definition")

    def test_r3_a_period_or_colon_inside_the_bold(self):
        graph = self.requirements({PRD: """\
            # PRD
            - **FR-007.** text seven
            - **FR-008:** text eight
            - **FR-009**. text nine
            """})
        for rid in ("FR-007", "FR-008", "FR-009"):
            self.assertIn((PRD, PRD + "#" + rid), _links(graph, "DEFINES"), rid)
        self.assertEqual(graph.nodes[PRD + "#FR-007"]["data"]["text"], "text seven")

    def test_text_is_capped(self):
        graph = self.requirements({PRD: "- **FR-001** — " + "x" * 500 + "\n"})
        self.assertEqual(len(graph.nodes[PRD + "#FR-001"]["data"]["text"]),
                         J.LINKS_TEXT_CAP)

    def test_r1_a_worklog_whose_prd_has_another_name(self):
        graph = self.requirements({PRD: PRD_TEXT, "docs/prd/export-build.worklog.md": """\
            ---
            prd: "./export.md"
            ---
            - **FR-001** — a note that repeats the id
            """})
        edge = graph.edges[("docs/prd/export-build.worklog.md", "IMPLEMENTS", PRD)]
        self.assertEqual(edge["via"], "frontmatter")
        self.assertNotIn("docs/prd/export-build.worklog.md#FR-001", graph.nodes)

    def test_implements_by_the_same_name(self):
        graph = self.requirements({PRD: PRD_TEXT, WORKLOG: "# Worklog\n"})
        self.assertEqual(graph.edges[(WORKLOG, "IMPLEMENTS", PRD)]["via"], "filename")

    def test_r2_a_result_note_is_no_definition(self):
        graph = self.requirements({PRD: PRD_TEXT, WORKLOG: """\
            # Worklog
            ## Deviations & notes
            - **SC-004**: case 14 passes on the second run.
            """})
        self.assertNotIn(WORKLOG + "#SC-004", graph.nodes)
        self.assertEqual({src for src, _ in _links(graph, "DEFINES")}, {PRD})

    def test_r2_a_worklog_with_no_prd_defines(self):
        graph = self.requirements({"docs/prd/solo.worklog.md": """\
            ---
            prd: none
            ---
            - **FR-001** — the worklog's own requirement
            """})
        self.assertIn(("docs/prd/solo.worklog.md", "docs/prd/solo.worklog.md#FR-001"),
                      _links(graph, "DEFINES"))
        self.assertEqual(_links(graph, "IMPLEMENTS"), set())

    def test_a_prd_line_that_names_no_prd_is_unresolved(self):
        graph = self.requirements({"docs/prd/lost.worklog.md": """\
            ---
            prd: "./missing.md"
            ---
            # Worklog
            """})
        self.assertEqual(_links(graph, "IMPLEMENTS"), set())
        self.assertEqual([(u["doc"], u["token"], u["line"]) for u in graph.unresolved],
                         [("docs/prd/lost.worklog.md", "./missing.md", 2)])



# --------------------------------------------------------------------------
# T012: the plan, the Traceability section, the task-line ids (R4 to R9)
# --------------------------------------------------------------------------

RANGE_PRD = "".join("- **FR-%03d** — requirement %d\n" % (n, n) for n in range(1, 16))
RANGE_PRD += "- **SC-001** — criterion 1\n- **SC-002** — criterion 2\n"


def _worklog(plan: str, trace: str = "", front: str = "") -> str:
    head = "---\n%s---\n" % front if front else ""
    text = head + "# Worklog\n\n# Build Plan\n\n" + textwrap.dedent(plan)
    if trace:
        text += "\n## Traceability\n\n" + textwrap.dedent(trace)
    return text


PLAN = """\
    - [x] T001 — first — file(s): none
    - [ ] T002 — second — file(s): none
    - [ ] T003 — third — file(s): none
    """


class TestLinksPlan(LinksCase):

    def build(self, plan, trace="", front="", prd=RANGE_PRD, worklog=WORKLOG):
        return self.requirements({PRD: prd, worklog: _worklog(plan, trace, front)})

    def covers(self, graph):
        return {(src.split("#")[1], dst.split("#")[1])
                for src, dst in _links(graph, "COVERS")}

    def test_task_nodes_and_plans(self):
        graph = self.build(PLAN)
        task = graph.nodes[WORKLOG + "#T001"]
        self.assertEqual((task["kind"], task["label"], task["doc"], task["line"]),
                         ("task", "T001", WORKLOG, 5))
        self.assertEqual(task["data"], {"text": "— first — file(s): none", "done": True})
        self.assertFalse(graph.nodes[WORKLOG + "#T002"]["data"]["done"])
        self.assertEqual(graph.edges[(WORKLOG, "PLANS", WORKLOG + "#T003")]["via"], "plan")

    def test_r4_a_bold_task_id(self):
        graph = self.build("""\
            - [x] **T001** — bold — file(s): none
            - [ ] **T002:** bold with a colon — file(s): none
            """)
        self.assertIn(WORKLOG + "#T001", graph.nodes)
        self.assertIn(WORKLOG + "#T002", graph.nodes)

    def test_an_id_on_a_task_line_covers(self):
        graph = self.build("""\
            - [ ] T001 — build FR-001 and SC-002 — file(s): `src/FR-009.py` — done: SC-001
            """)
        self.assertEqual(self.covers(graph), {("T001", "FR-001"), ("T001", "SC-002"),
                                              ("T001", "SC-001")})
        edge = graph.edges[(WORKLOG + "#T001", "COVERS", PRD + "#FR-001")]
        self.assertEqual((edge["via"], edge["line"]), ("task-line", 5))

    def test_r5_a_wrapped_task_line(self):
        graph = self.build("""\
            - [ ] T001 — a task whose line wraps
              onto a second line that names FR-002 — file(s):
              `src/x.py` — done when: it passes
            - [ ] T002 — next
            """)
        self.assertEqual(self.covers(graph), {("T001", "FR-002")})
        self.assertIn("file(s): `src/x.py`", graph.nodes[WORKLOG + "#T001"]["data"]["text"])

    def test_r7_a_line_with_several_mappings(self):
        graph = self.build(PLAN, "- FR-001 → T001; FR-002 → T002, T003\n")
        self.assertEqual(self.covers(graph), {("T001", "FR-001"), ("T002", "FR-002"),
                                              ("T003", "FR-002")})

    def test_r7_ids_collect_until_the_arrow(self):
        graph = self.build(PLAN, "- FR-001, FR-002, SC-001 -> T002\n")
        self.assertEqual(self.covers(graph), {("T002", "FR-001"), ("T002", "FR-002"),
                                              ("T002", "SC-001")})

    def test_r8_each_range_form(self):
        forms = ["FR-009 to FR-014", "FR-009..FR-014", "FR-009 … FR-014",
                 "FR-009 ... FR-014", "FR-009–FR-014", "FR-009 — FR-014", "FR-009–014"]
        for form in forms:
            with self.subTest(form=form):
                graph = self.build(PLAN, "- %s → T001\n" % form)
                want = {("T001", "FR-%03d" % n) for n in range(9, 15)}
                self.assertEqual(self.covers(graph), want)
                self.assertEqual(len(_links(graph, "TRACES")), 6)

    def test_r8_task_ranges_keep_only_planned_tasks(self):
        plan = "".join("- [ ] T%03d — task — file(s): none\n" % n for n in (3, 10, 11, 13))
        for form in ("T010 to T014", "T010..T014", "T003–T010", "T003 … T010"):
            with self.subTest(form=form):
                graph = self.build(plan, "- FR-001 → %s\n" % form)
                if form.startswith("T010"):
                    want = {"T010", "T011", "T013"}
                else:
                    want = {"T003", "T010"}
                self.assertEqual({task for task, _ in self.covers(graph)}, want)

    def test_r6_a_wrapped_traceability_line(self):
        graph = self.build(PLAN, "- FR-001 → T001,\n  T002\n- FR-002 → T003\n")
        self.assertEqual(self.covers(graph), {("T001", "FR-001"), ("T002", "FR-001"),
                                              ("T003", "FR-002")})

    def test_r6_a_table_row(self):
        graph = self.build(PLAN, """\
            | Requirement | Tasks | Evidence |
            | --- | --- | --- |
            | FR-001, FR-002 | T001, T002 | `src/x.py`: a test |
            | SC-001..SC-002 | T001..T003 | verify-runs |
            """)
        self.assertEqual(self.covers(graph), {
            ("T001", "FR-001"), ("T002", "FR-001"), ("T001", "FR-002"), ("T002", "FR-002"),
            ("T001", "SC-001"), ("T002", "SC-001"), ("T003", "SC-001"),
            ("T001", "SC-002"), ("T002", "SC-002"), ("T003", "SC-002"),
        })
        edge = graph.edges[(WORKLOG + "#T001", "COVERS", PRD + "#FR-001")]
        self.assertEqual((edge["via"], edge["line"]), ("traceability", 13))

    def test_r9_named_with_no_task(self):
        graph = self.build(PLAN, "- FR-003 → review\n- FR-004 — withdrawn\n")
        self.assertEqual(_links(graph, "TRACES"), {(WORKLOG, PRD + "#FR-003"),
                                                   (WORKLOG, PRD + "#FR-004")})
        self.assertEqual(_links(graph, "COVERS"), set())
        self.assertEqual(graph.edges[(WORKLOG, "TRACES", PRD + "#FR-003")]["via"],
                         "traceability")

    def test_r1_a_worklog_whose_prd_has_another_name(self):
        graph = self.build(PLAN, "- FR-001 → T001\n", front='prd: "./export.md"\n',
                           worklog="docs/prd/export-build.worklog.md")
        self.assertIn(("docs/prd/export-build.worklog.md#T001", PRD + "#FR-001"),
                      _links(graph, "COVERS"))

    def test_traceability_wins_over_the_task_line(self):
        graph = self.build("- [ ] T001 — build FR-001 — file(s): none\n",
                           "- FR-001 → T001\n")
        edge = graph.edges[(WORKLOG + "#T001", "COVERS", PRD + "#FR-001")]
        self.assertEqual((edge["via"], edge["line"]), ("traceability", 9))

    def test_the_flag_marks_a_traceability_section_at_any_level(self):
        graph = self.requirements({
            PRD: RANGE_PRD,
            WORKLOG: "# W\n### Traceability (FR to task)\n- FR-001 → T001\n",
            "docs/prd/none.worklog.md": "# W\n## Notes\n",
        })
        self.assertEqual(graph.nodes[WORKLOG]["flag"], 1)
        self.assertEqual(graph.nodes["docs/prd/none.worklog.md"]["flag"], 0)

    def test_an_id_or_a_task_that_does_not_scope_is_unresolved(self):
        graph = self.build(PLAN, "- FR-099 → T001\n- FR-001 → T042\n")
        self.assertEqual(_links(graph, "COVERS"), set())
        tokens = {(u["token"], u["line"]) for u in graph.unresolved}
        self.assertEqual(tokens, {("FR-099", 11), ("T042", 12)})



# --------------------------------------------------------------------------
# T014: cites, amends, supersedes, file mentions, related, unresolved (R10 to R14)
# --------------------------------------------------------------------------

LINKS_MODULE = J._package.links

# The `via` values of each link type: the worklog's "Links" table.
VIA_OF_TYPE = {
    "DEFINES": {"definition"}, "IMPLEMENTS": {"frontmatter", "filename"},
    "PLANS": {"plan"}, "COVERS": {"traceability", "task-line"},
    "TRACES": {"traceability"}, "TOUCHES": {"plan"}, "MENTIONS": {"prose"},
    "CITES": {"prose", "path", "frontmatter"}, "AMENDS": {"prose", "frontmatter"},
    "SUPERSEDES": {"prose", "frontmatter"}, "RELATED": {"frontmatter"},
    "OWNS": {"event"}, "DECIDED": {"event"}, "ON": {"event"}, "IN": {"event"},
    "PROVES": {"event"},
}

ADR_A1 = "plugin-a/docs/adr/0001-x.md"
ADR_A2 = "plugin-a/docs/adr/0002-y.md"
ADR_A3 = "plugin-a/docs/adr/0003-z.md"
ADR_B1 = "plugin-b/docs/adr/0001-w.md"
PRD_A = "plugin-a/docs/prd/export.md"
PRD_B = "plugin-b/docs/prd/export.md"


class TestLinksFiles(unittest.TestCase):

    def test_r12_a_file_name_two_tracked_files_share(self):
        files = J.LinkFiles(["a/x.py", "b/x.py", "src/only.py"])
        self.assertEqual(files.resolve("x.py", PRD),
                         (None, "2 tracked files have this name"))
        self.assertEqual(files.resolve("only.py", PRD), ("src/only.py", None))

    def test_r12_the_line_suffix_goes_first(self):
        files = J.LinkFiles(["src/only.py"])
        for token in ("src/only.py:12", "src/only.py:12-20", "./src/only.py", "only.py:3"):
            with self.subTest(token=token):
                self.assertEqual(files.resolve(token, PRD), ("src/only.py", None))

    def test_r12_the_documents_own_top_directory(self):
        files = J.LinkFiles(["plugin-a/scripts/run.py", "scripts/top.py"])
        self.assertEqual(files.resolve("scripts/run.py", ADR_A1),
                         ("plugin-a/scripts/run.py", None))
        self.assertEqual(files.resolve("scripts/top.py", ADR_A1), ("scripts/top.py", None))
        self.assertEqual(files.resolve("scripts/run.py", PRD), (None, "no tracked file"))

    def test_r12_a_token_that_is_plainly_no_path_gives_no_reason(self):
        files = J.LinkFiles(["src/only.py"])
        for token in ("--json", "feature/x", "status", "docs/prd/*.md", "/usr/bin/env",
                      "a b.py", "~/.claude/x.json", "fix/1290-date-off-by-one",
                      "shipgate/scripts/", "user@alice", "Class.method", "0.14.0",
                      "other.py"):
            with self.subTest(token=token):
                self.assertEqual(files.resolve(token, PRD), (None, None))

    def test_no_git_repository(self):
        files = J.LinkFiles(None)
        self.assertFalse(files.known)
        self.assertEqual(files.resolve("src/x.py", PRD), (None, None))
        self.assertEqual(files.resolve("x.py", PRD), (None, None))
        self.assertEqual(files.resolve("status", PRD), (None, None))


class TestLinksGit(LinksCase):

    def test_tracked_files_and_head_read_with_no_optional_locks(self):
        self.write({"src/a.py": "a\n", "docs/b.md": "b\n"})
        _git_track(self.root, commit=True)
        with mock.patch.object(subprocess, "run", wraps=subprocess.run) as run:
            tracked = J.links_tracked_files(self.root)
            head = J.links_head(self.root)
        self.assertEqual(sorted(tracked), ["docs/b.md", "src/a.py"])
        self.assertEqual(head, _git(self.root, "rev-parse", "HEAD").strip())
        for call in run.call_args_list:
            self.assertIn("--no-optional-locks", call.args[0])

    def test_no_repository_gives_none(self):
        self.assertIsNone(J.links_tracked_files(self.root))
        self.assertIsNone(J.links_head(self.root))


class TestLinksMentions(LinksCase):

    def setUp(self):
        super().setUp()
        self.write({"src/a.py": "", "src/b.py": "", "lib/x.py": "", "tool/x.py": "",
                    "src/c.py": ""})

    def mentions(self, files, adrs, homes=None):
        self.write(files)
        _git_track(self.root)
        graph = J.LinkGraph()
        docs = _docs(self.root, homes)
        tracked = J.LinkFiles(J.links_tracked_files(self.root))
        J.links_extract_mentions(graph, docs, tracked, adrs=adrs)
        return graph

    def test_r13_the_section_and_the_part_of_a_mention(self):
        graph = self.mentions({WORKLOG: """\
            # Worklog
            ## Approach
            Uses `src/a.py` and `src/a.py:12`.
            # Build Plan
            - [ ] T001 — x — file(s): `src/a.py`, `src/c.py`
            ## Review findings
            - `src/b.py:3` was wrong.
            """}, adrs=False)
        a = graph.edges[(WORKLOG, "MENTIONS", "src/a.py")]
        self.assertEqual((a["via"], a["line"], a["n"]), ("prose", 3, 3))
        self.assertEqual(a["data"], {"n_decision": 0, "section": "Approach",
                                     "part": "design"})
        self.assertEqual(graph.edges[(WORKLOG, "MENTIONS", "src/c.py")]["data"]["part"],
                         "plan")
        b = graph.edges[(WORKLOG, "MENTIONS", "src/b.py")]
        self.assertEqual(b["data"], {"n_decision": 0, "section": "Review findings",
                                     "part": "review"})
        self.assertEqual(graph.nodes["src/a.py"]["kind"], "file")

    def test_r13_mentions_under_a_decision_heading(self):
        graph = self.mentions({"docs/adr/0001-x.md": """\
            # 0001. X
            ## Context
            `src/a.py`
            ## Decision
            ### 1. One
            `src/a.py` and `src/a.py`
            ## Consequences
            """}, adrs=True)
        edge = graph.edges[("docs/adr/0001-x.md", "MENTIONS", "src/a.py")]
        self.assertEqual((edge["n"], edge["line"]), (3, 3))
        self.assertEqual(edge["data"],
                         {"n_decision": 2, "section": "Context", "part": None})

    def test_adrs_and_the_other_documents_are_two_families(self):
        files = {"docs/adr/0001-x.md": "`src/a.py`\n", PRD: "`src/b.py`\n"}
        self.assertEqual(_links(self.mentions(files, adrs=True), "MENTIONS"),
                         {("docs/adr/0001-x.md", "src/a.py")})
        self.assertEqual(_links(self.mentions(files, adrs=False), "MENTIONS"),
                         {(PRD, "src/b.py")})

    def test_a_document_of_a_home_gives_no_mention(self):
        graph = self.mentions({PRD: "`docs/adr/0001-x.md` and `src/a.py`\n",
                               "docs/adr/0001-x.md": "# 0001\n"}, adrs=False)
        self.assertEqual(_links(graph, "MENTIONS"), {(PRD, "src/a.py")})

    def test_r14_an_unresolved_record_for_each_failing_token(self):
        graph = self.mentions({PRD: """\
            # PRD
            `src/missing.py` and `x.py` and `src/missing.py:9` again.
            `--json`, `feature/x`, `status` and `#1234` are no paths.
            """}, adrs=False)
        self.assertEqual(_links(graph, "MENTIONS"), set())
        self.assertEqual(sorted(self.reasons(graph)), [
            (PRD, "src/missing.py", "no tracked file"),
            (PRD, "x.py", "2 tracked files have this name"),
        ])
        self.assertEqual({u["line"] for u in graph.unresolved}, {2})

    def test_touches_from_the_files_part_of_a_wrapped_task_line(self):
        self.write({WORKLOG: _worklog("""\
            - [ ] T001 — a task that wraps — file(s):
              `src/a.py`, `b.py`, `src/missing.py` — done when: it passes
            - [ ] T002 — none — file(s): none
            """)})
        _git_track(self.root)
        graph = J.LinkGraph()
        J.links_extract_touches(graph, _docs(self.root),
                                J.LinkFiles(J.links_tracked_files(self.root)))
        self.assertEqual(_links(graph, "TOUCHES"), {(WORKLOG + "#T001", "src/a.py"),
                                                    (WORKLOG + "#T001", "src/b.py")})
        edge = graph.edges[(WORKLOG + "#T001", "TOUCHES", "src/a.py")]
        self.assertEqual((edge["via"], edge["line"]), ("plan", 5))
        self.assertEqual(self.reasons(graph),
                         [(WORKLOG, "src/missing.py", "no tracked file")])


class TestLinksAdrs(LinksCase):

    ADRS = {ADR_A1: "# 0001. X\n", ADR_A2: "# 0002. Y\n", ADR_A3: "# 0003. Z\n",
            ADR_B1: "# 0001. W\n"}

    def adrs(self, files, cites=True):
        self.write(dict(self.ADRS, **files))
        graph = J.LinkGraph()
        J.links_extract_adrs(graph, _docs(self.root, PLUGIN_HOMES), cites=cites)
        return graph

    def test_r10_an_adr_number_that_two_plugins_share(self):
        graph = self.adrs({
            PRD_A: "# PRD\nSee ADR 0001.\nAlso plugin-b ADR 0001 and B ADR 0001.\n",
            PRD_B: "# PRD\nSee ADR 0001.\n",
        })
        self.assertEqual(_links(graph, "CITES"), {(PRD_A, ADR_A1), (PRD_A, ADR_B1),
                                                  (PRD_B, ADR_B1)})
        edge = graph.edges[(PRD_A, "CITES", ADR_A1)]
        self.assertEqual((edge["via"], edge["line"]), ("prose", 2))

    def test_r10_no_such_adr_is_unresolved(self):
        graph = self.adrs({PRD_A: "# PRD\nSee ADR 0042 and plugin-b ADR 0002.\n"})
        self.assertEqual(_links(graph, "CITES"), set())
        self.assertEqual([(u["doc"], u["line"], u["token"]) for u in graph.unresolved],
                         [(PRD_A, 2, "ADR 0042"), (PRD_A, 2, "plugin-b ADR 0002")])

    def test_r11_supersedes_nothing(self):
        graph = self.adrs({ADR_A2: "# 0002. Y\nSupersedes nothing; extends ADR 0001.\n"
                                   "It amends neither ADR 0001 nor ADR 0003.\n"})
        self.assertEqual(_links(graph, "SUPERSEDES") | _links(graph, "AMENDS"), set())
        self.assertEqual(_links(graph, "CITES"), {(ADR_A2, ADR_A1), (ADR_A2, ADR_A3)})

    def test_r11_amends_and_supersedes_in_prose(self):
        graph = self.adrs({
            ADR_A1: "# 0001. X\nSection 2 was amended by ADR 0002.\n",
            ADR_A2: "# 0002. Y\nThis decision amends ADR 0001.\n",
            ADR_A3: "# 0003. Z\nSuperseded in part by ADR 0002 in a later round.\n",
        }, cites=False)
        self.assertEqual(_links(graph, "AMENDS"), {(ADR_A2, ADR_A1)})
        self.assertEqual(_links(graph, "SUPERSEDES"), {(ADR_A2, ADR_A3)})
        self.assertEqual(graph.edges[(ADR_A2, "AMENDS", ADR_A1)]["via"], "prose")
        self.assertEqual(_links(graph, "CITES"), set())

    def test_r11_a_status_note_with_a_bare_number(self):
        graph = self.adrs({
            ADR_A1: "---\nstatus: accepted (sections 1 and 5 amended by 0002; "
                    "decision amended by plugin-b ADR 0001)\n---\n# 0001. X\n",
            ADR_A3: "---\nstatus: accepted (§3 superseded 2026-11-07 by ADR 0002, "
                    "plugin-a 0.11.0)\n---\n# 0003. Z\n",
        })
        self.assertEqual(_links(graph, "AMENDS"), {(ADR_A2, ADR_A1), (ADR_B1, ADR_A1)})
        self.assertEqual(_links(graph, "SUPERSEDES"), {(ADR_A2, ADR_A3)})
        self.assertEqual(graph.edges[(ADR_A2, "AMENDS", ADR_A1)]["via"], "frontmatter")
        self.assertEqual(graph.edges[(ADR_A1, "CITES", ADR_A2)]["via"], "frontmatter")

    def test_a_path_cite_wins_over_prose(self):
        graph = self.adrs({PRD_A: "# PRD\nSee [ADR 0001](../adr/0001-x.md) and "
                                  "`plugin-b/docs/adr/0001-w.md`.\n",
                           PRD_B: "# PRD\n`docs/adr/0001-w.md` and `docs/adr/0009-q.md`\n"})
        self.assertEqual(graph.edges[(PRD_A, "CITES", ADR_A1)]["via"], "path")
        self.assertEqual(graph.edges[(PRD_A, "CITES", ADR_B1)]["via"], "path")
        self.assertEqual(graph.edges[(PRD_B, "CITES", ADR_B1)]["via"], "path")
        self.assertEqual(self.reasons(graph), [(PRD_B, "docs/adr/0009-q.md",
                                                "no ADR document at this path")])


class TestLinksRelated(LinksCase):

    def test_related_names_documents_and_files(self):
        self.write({PRD: """\
            ---
            related:
              - "../adr/0001-x.md"
              - "../../src/a.py"
              - "./missing.md"
              - "https://example.invalid/x"
            ---
            # PRD
            """, "docs/adr/0001-x.md": "# 0001\n", "src/a.py": ""})
        _git_track(self.root)
        graph = J.LinkGraph()
        J.links_extract_related(graph, _docs(self.root),
                                J.LinkFiles(J.links_tracked_files(self.root)))
        self.assertEqual(_links(graph, "RELATED"), {(PRD, "docs/adr/0001-x.md"),
                                                    (PRD, "src/a.py")})
        self.assertEqual(graph.edges[(PRD, "RELATED", "src/a.py")]["via"], "frontmatter")
        self.assertEqual([(u["line"], u["token"]) for u in graph.unresolved],
                         [(5, "./missing.md")])

    def test_an_inline_flow_list_gives_one_link_per_item(self):
        self.write({PRD: """\
            ---
            related: ["../adr/0001-x.md", "../../src/a.py"]
            ---
            # PRD
            """, "docs/adr/0001-x.md": "# 0001\n", "src/a.py": ""})
        _git_track(self.root)
        graph = J.LinkGraph()
        J.links_extract_related(graph, _docs(self.root),
                                J.LinkFiles(J.links_tracked_files(self.root)))
        self.assertEqual(_links(graph, "RELATED"), {(PRD, "docs/adr/0001-x.md"),
                                                    (PRD, "src/a.py")})
        self.assertEqual(graph.edges[(PRD, "RELATED", "src/a.py")]["line"], 2)
        self.assertEqual(graph.unresolved, [])


class TestLinksVia(LinksCase):

    def test_every_link_names_its_via(self):
        self.write({PRD: RANGE_PRD + "See ADR 0001 and `src/a.py`.\n",
                    WORKLOG: _worklog("- [ ] T001 — FR-002 — file(s): `src/a.py`\n",
                                      "- FR-001 → T001\n",
                                      front='related:\n  - "../adr/0001-x.md"\n'),
                    "docs/adr/0001-x.md": "---\nstatus: amended by 0002\n---\n`src/a.py`\n",
                    "docs/adr/0002-y.md": "# 0002\nThis amends ADR 0001.\n",
                    "src/a.py": ""})
        _git_track(self.root)
        graph = J.LinkGraph()
        docs = _docs(self.root)
        files = J.LinkFiles(J.links_tracked_files(self.root))
        J.links_extract_requirements(graph, docs)
        J.links_extract_touches(graph, docs, files)
        J.links_extract_adrs(graph, docs, cites=True)
        J.links_extract_mentions(graph, docs, files, adrs=True)
        J.links_extract_mentions(graph, docs, files, adrs=False)
        J.links_extract_related(graph, docs, files)
        types = {edge["type"] for edge in graph.edges.values()}
        self.assertEqual(types, {"DEFINES", "IMPLEMENTS", "PLANS", "COVERS", "TRACES",
                                 "TOUCHES", "MENTIONS", "CITES", "AMENDS", "RELATED"})
        for edge in graph.edges.values():
            self.assertIn(edge["via"], VIA_OF_TYPE[edge["type"]], edge)
            if edge["type"] != "MENTIONS":
                self.assertEqual(edge["n"], 1, edge)



# --------------------------------------------------------------------------
# T016: the journal stage (FR-001, FR-015, SC-004, R15)
# --------------------------------------------------------------------------

FINDINGS_WORKLOG = """\
    # Worklog

    # Build Plan

    - [ ] T001 — build — file(s): `pkg/y.py`
    - [ ] T002 — test — file(s): none

    ## Review findings

    - The loop is fine.
    - `x.py:12` — rejected: the reviewer misread
      the loop bound.
    - `pkg/y.py:5` — deferred to #1234.
    """


class TestLinksJournal(LinksCase):

    def setUp(self):
        super().setUp()
        self.write({"pkg/_journal/x.py": "", "pkg/y.py": "", "other/y.py": "",
                    WORKLOG: FINDINGS_WORKLOG, PRD: RANGE_PRD,
                    "docs/adr/0001-x.md": "# 0001\n"})
        _git_track(self.root)
        self.db = self.root / "journal" / "shipgate.db"
        self.db.parent.mkdir()
        proc = run_journal(["--db", str(self.db), "init"], cwd=self.root)
        self.assertEqual(proc.returncode, OK, proc.stderr)

    def event(self, stream, etype, data):
        return insert_legacy_row(self.db, stream, etype, data, "orchestrator")

    def dispose(self, stream, dispositions):
        return self.event(stream, "review-disposition",
                          {"dispositions": dispositions, "round": 1})

    def build(self, families=("findings",), db="default"):
        return J.links_build(self.root, HOMES, families,
                             self.db if db == "default" else db)

    def findings(self, graph):
        return {node_id: node["data"] for node_id, node in graph.nodes.items()
                if node["kind"] == "finding"}

    def test_the_journal_is_read_through_a_read_only_connection(self):
        self.event("feature/x", "flow-started", {"request": "#1234"})
        seq = self.dispose("feature/x", {"pkg/y.py:5": "deferred"})
        before = self.db.read_bytes()
        listing = set(os.listdir(self.db.parent))
        with mock.patch.object(LINKS_MODULE.sqlite3, "connect",
                               wraps=sqlite3.connect) as connect:
            events, top = J.links_read_events(self.db, ("review-disposition",))
            build = self.build()
        self.assertEqual([(e.seq, e.type) for e in events], [(seq, "review-disposition")])
        self.assertIsInstance(events[0], J.Event)
        self.assertEqual(top, seq)
        self.assertEqual(build.journal_seq, seq)
        for call in connect.call_args_list:
            self.assertEqual(call.args[0], self.db.resolve().as_uri() + "?mode=ro")
            self.assertTrue(call.kwargs.get("uri"))
        self.assertEqual(connect.call_count, 2)
        self.assertEqual(self.db.read_bytes(), before)
        added = set(os.listdir(self.db.parent)) - listing
        self.assertLessEqual(added, {"shipgate.db-wal", "shipgate.db-shm"})

    def test_a_missing_database(self):
        missing = self.root / "nowhere" / "shipgate.db"
        with self.assertRaises(J.InfraError):
            J.links_read_events(missing, ("review-disposition",))
        for db in (missing, None):
            with self.subTest(db=db):
                build = self.build(db=db)
                self.assertEqual(build.missing, ["no journal"])
                self.assertIsNone(build.journal_seq)
                self.assertEqual(self.findings(build.graph), {})
        self.assertFalse(missing.parent.exists())

    def test_the_last_disposition_per_stream_and_key(self):
        self.dispose("feature/x", {"pkg/_journal/x.py:40": "rejected"})
        self.dispose("feature/x", {"./pkg/_journal/x.py:40": "fixed"})
        self.dispose("feature/y", {"_journal/x.py:12": "rejected"})
        verdict = self.event("feature/y", "review-verdict", {
            "verdict": "ready", "dispositions": {"./_journal/x.py:12": "deferred"}})
        zed = self.dispose("feature/z", {"pkg/y.py:5": "deferred", "pkg/y.py:9": "fixing"})
        graph = self.build().graph
        self.assertEqual(set(self.findings(graph)), {
            "event:%d#_journal/x.py:12" % verdict, "event:%d#pkg/y.py:5" % zed})
        node = graph.nodes["event:%d#_journal/x.py:12" % verdict]
        self.assertEqual((node["kind"], node["label"]), ("finding", "_journal/x.py:12"))
        self.assertEqual(node["data"]["status"], "deferred")
        self.assertEqual(node["data"]["stream"], "feature/y")
        self.assertEqual(node["data"]["seq"], verdict)
        self.assertEqual(_links(graph, "IN"), {
            ("event:%d#_journal/x.py:12" % verdict, "stream:feature/y"),
            ("event:%d#pkg/y.py:5" % zed, "stream:feature/z")})
        self.assertEqual(graph.nodes["stream:feature/y"]["kind"], "stream")

    def test_r15_a_key_by_suffix(self):
        seq = self.dispose("feature/x", {"_journal/x.py:12": "rejected",
                                         "y.py:3": "deferred", "gone.py:1": "rejected"})
        graph = self.build().graph
        self.assertEqual(_links(graph, "ON"),
                         {("event:%d#_journal/x.py:12" % seq, "pkg/_journal/x.py")})
        self.assertEqual(graph.edges[("event:%d#_journal/x.py:12" % seq, "ON",
                                      "pkg/_journal/x.py")]["via"], "event")
        self.assertEqual(sorted((u["doc"], u["line"], u["token"], u["reason"])
                                for u in graph.unresolved), [
            ("event:%d" % seq, None, "gone.py:1", "no tracked file ends with this path"),
            ("event:%d" % seq, None, "y.py:3", "2 tracked files end with this path"),
        ])
        files = J.LinkFiles(["pkg/_journal/x.py", "pkg/y.py", "other/y.py"])
        self.assertEqual(files.suffix_hits("_journal/x.py"), ["pkg/_journal/x.py"])
        self.assertEqual(files.suffix_hits("./pkg/y.py"), ["pkg/y.py"])
        self.assertEqual(files.suffix_hits("y.py"), ["other/y.py", "pkg/y.py"])
        self.assertEqual(files.suffix_hits("journal/x.py"), [])
        self.assertEqual(files.suffix_hits(" "), [])
        self.assertEqual([name for name in ("by_suffix", "_suffix_hits")
                          if hasattr(J.LinkFiles, name)], [])

    def test_r15_the_build_resolves_a_key_through_suffix_hits(self):
        """The R15 lookup the tests pin is the one the build runs."""
        seq = self.dispose("feature/x", {"_journal/x.py:12": "rejected"})
        with mock.patch.object(J.LinkFiles, "suffix_hits", autospec=True,
                               side_effect=J.LinkFiles.suffix_hits) as hits:
            graph = self.build().graph
        self.assertEqual([call.args[1] for call in hits.call_args_list], ["_journal/x.py"])
        self.assertEqual(_links(graph, "ON"),
                         {("event:%d#_journal/x.py:12" % seq, "pkg/_journal/x.py")})

    def test_a_state_outside_the_vocabulary_makes_no_finding(self):
        seq = self.dispose("feature/x", {"pkg/y.py:5": "rejected: later",
                                         "pkg/y.py:6": "deferredx",
                                         "pkg/_journal/x.py:1": "deferred"})
        # The fold drops a state outside the vocabulary.
        self.assertEqual(set(self.findings(self.build().graph)),
                         {"event:%d#pkg/_journal/x.py:1" % seq})
        # The build keeps only an exact state, too: a prefix of a word is not the word.
        folded = {"pkg/y.py:5": {"state": "rejected-later", "seq": seq, "at": "",
                                 "label": None},
                  "pkg/y.py:6": {"state": "deferred", "seq": seq, "at": "", "label": None}}
        with mock.patch.object(LINKS_MODULE, "_position_dispositions",
                               return_value=folded):
            self.assertEqual(set(self.findings(self.build().graph)),
                             {"event:%d#pkg/y.py:6" % seq})
        self.assertEqual(J.LINKS_FINDING_STATUSES, ("rejected", "deferred"))
        self.assertLessEqual(set(J.LINKS_FINDING_STATUSES),
                             set(get_args(J._package.vocab.FindingState)))
        self.assertIs(LINKS_MODULE.FindingState, J._package.vocab.FindingState)

    def test_the_streams_worklog_and_the_sentence(self):
        self.event("feature/x", "design-committed", {"worklog": WORKLOG})
        x = self.dispose("feature/x", {"pkg/_journal/x.py:12": "rejected",
                                       "pkg/y.py:7": "deferred"})
        self.event("feature/y", "task-done", {"task_id": "T001", "worklog": "./" + WORKLOG})
        self.event("feature/y", "task-done", {"task_id": "T002",
                                              "worklog": "docs/prd/other.worklog.md"})
        y = self.dispose("feature/y", {"pkg/y.py:5": "deferred"})
        z = self.dispose("feature/z", {"pkg/y.py:5": "rejected"})
        graph = self.build().graph
        self.assertEqual(_links(graph, "OWNS"), {("stream:feature/x", WORKLOG),
                                                 ("stream:feature/y", WORKLOG)})
        found = self.findings(graph)
        self.assertEqual(found["event:%d#pkg/_journal/x.py:12" % x], {
            "key": "pkg/_journal/x.py:12", "status": "rejected", "stream": "feature/x",
            "seq": x, "worklog": WORKLOG, "line": 11,
            "text": "`x.py:12` — rejected: the reviewer misread the loop bound.",
        })
        no_match = found["event:%d#pkg/y.py:7" % x]
        self.assertEqual((no_match["worklog"], no_match["line"], no_match["text"]),
                         (WORKLOG, None, None))
        self.assertEqual(found["event:%d#pkg/y.py:5" % y]["line"], 13)
        alone = found["event:%d#pkg/y.py:5" % z]
        self.assertEqual((alone["worklog"], alone["line"], alone["text"]),
                         (None, None, None))

    def test_the_findings_family_reads_the_worklogs_only(self):
        build = self.build()
        kinds = {node["kind"] for node in build.graph.nodes.values()}
        self.assertIn("worklog", kinds)
        self.assertFalse(kinds & {"prd", "adr", "fr", "sc"})
        self.assertNotIn("no git repository", build.missing)

    def test_the_events_family(self):
        self.event("feature/x", "clarify-passed", {"prd": PRD})
        self.event("feature/x", "design-committed",
                   {"worklog": WORKLOG, "adrs": ["docs/adr/0001-x.md"]})
        decision = self.event("feature/x", "gate-decision", {
            "gate": "design", "question": "Which secret path?",
            "decision": "the hidden one", "mode": "ask", "raised_by": "user"})
        run = self.event("feature/x", "verify-run", {
            "task_ids": ["T001", "T099"], "outcome": "pass",
            "commands": [{"cmd": "make test", "exit": 0}]})
        graph = self.build(families=("events",)).graph
        node = graph.nodes["event:%d" % decision]
        self.assertEqual((node["kind"], node["label"], node["data"]),
                         ("decision", "design", {"gate": "design", "raised_by": "user"}))
        self.assertNotIn("secret", repr(graph.nodes) + repr(graph.edges))
        self.assertEqual(graph.nodes["event:%d" % run]["data"], {"outcome": "pass"})
        self.assertEqual(_links(graph, "IN"), {("event:%d" % decision, "stream:feature/x"),
                                               ("event:%d" % run, "stream:feature/x")})
        self.assertEqual(_links(graph, "PROVES"), {("event:%d" % run, WORKLOG + "#T001")})
        self.assertEqual(_links(graph, "OWNS"), {("stream:feature/x", PRD)})
        self.assertEqual(_links(graph, "DECIDED"),
                         {("stream:feature/x", "docs/adr/0001-x.md")})
        for edge in graph.edges.values():
            self.assertIn(edge["via"], VIA_OF_TYPE[edge["type"]], edge)


class TestLinksBuild(LinksCase):

    def test_a_build_reads_only_what_its_families_need(self):
        self.write({PRD: RANGE_PRD, WORKLOG: _worklog("- [ ] T001 — FR-001 — file(s): "
                                                      "`src/a.py`\n"),
                    "docs/adr/0001-x.md": "`src/a.py`\n", "src/a.py": ""})
        build = J.links_build(self.root, HOMES, ("requirements",), None)
        self.assertEqual(build.missing, [])
        self.assertIsNone(build.journal_seq)
        self.assertNotIn("docs/adr/0001-x.md", build.graph.nodes)
        self.assertIn((WORKLOG + "#T001", PRD + "#FR-001"), _links(build.graph, "COVERS"))
        self.assertEqual(_links(build.graph, "TOUCHES"), set())
        build = J.links_build(self.root, HOMES, ("requirements", "touches"), None)
        self.assertEqual(build.missing, ["no git repository"])
        _git_track(self.root)
        build = J.links_build(self.root, HOMES,
                              ("requirements", "touches", "adr-mentions", "amends"), None)
        self.assertEqual(build.missing, [])
        self.assertEqual(_links(build.graph, "TOUCHES"), {(WORKLOG + "#T001", "src/a.py")})
        self.assertEqual(_links(build.graph, "MENTIONS"),
                         {("docs/adr/0001-x.md", "src/a.py")})
        self.assertEqual(_links(build.graph, "CITES"), set())

    def test_a_project_with_no_documents(self):
        build = J.links_build(self.root, HOMES, J.LINKS_FAMILIES, None)
        self.assertEqual(build.missing,
                         ["no artifact documents", "no git repository", "no journal"])
        self.assertEqual(build.graph.nodes, {})

    def test_each_action_and_its_families(self):
        """The stop rule removed `bind` and `findings`; the export keeps every family."""
        self.assertEqual(J.LINKS_ACTION_FAMILIES, {
            "uncovered": ("requirements",), "export": J.LINKS_FAMILIES})
        self.assertEqual(set(J.LINKS_FAMILIES), {
            "requirements", "touches", "adr-mentions", "amends", "cites", "related",
            "mentions", "findings", "events"})
        self.assertEqual(list(inspect.signature(J.links_build).parameters),
                         ["project_dir", "homes", "families", "db_path"])
        gone = [name for name in (
            "links_bind", "links_findings", "links_render_bind", "links_render_findings",
            "LinkBindReport", "LinkFindingsReport", "_links_focus_docs")
            if hasattr(J._package.links, name)]
        self.assertEqual(gone, [])

    def test_a_build_gives_the_graph_the_missing_list_and_the_seq(self):
        """No reader is left for the tracked files after `bind` and `findings` went."""
        self.assertEqual(J.LinkBuild._fields, ("graph", "missing", "journal_seq"))



# --------------------------------------------------------------------------
# T020: the load and `uncovered` (FR-012)
# --------------------------------------------------------------------------

def _prd(*rids: str) -> str:
    return "# PRD\n\n" + "".join("- **%s** — the text of %s\n" % (rid, rid) for rid in rids)


# One fixture with every class. `export.md` has two worklogs, one with the Traceability
# section and one without; `full.md` has one worklog with the section; `bare.md` has one
# worklog without it; `lonely.md` has none; `solo.worklog.md` defines its own ids (R2).
UNCOVERED_FILES = {
    "docs/prd/export.md": _prd("FR-001", "FR-002", "FR-003", "SC-001"),
    "docs/prd/export.worklog.md": _worklog(
        "- [ ] T001 — build — file(s): none\n", "- FR-001 → T001\n- FR-002 → review\n"),
    "docs/prd/export-b.worklog.md": _worklog(
        "- [ ] T001 — more — file(s): none\n", front='prd: "./export.md"\n'),
    "docs/prd/full.md": _prd("FR-001", "FR-002"),
    "docs/prd/full.worklog.md": _worklog("- [ ] T001 — x — file(s): none\n",
                                         "- FR-001 → T001\n"),
    "docs/prd/bare.md": _prd("FR-001", "SC-001"),
    "docs/prd/bare.worklog.md": _worklog("- [ ] T001 — x — file(s): none\n"),
    "docs/prd/lonely.md": _prd("FR-001"),
    "docs/prd/solo.worklog.md": _worklog("- [ ] T001 — x FR-001 — file(s): none\n",
                                         front="prd: none\n")
    + "\n## Requirements\n\n- **FR-001** — own one\n- **FR-002** — own two\n",
}


class LinksQueryCase(LinksCase):

    def query_build(self, action, db=None):
        return J.links_build(self.root, HOMES, J.LINKS_ACTION_FAMILIES[action], db)

    def uncovered(self, prds=()):
        build = self.query_build("uncovered")
        conn = J.links_load(build.graph)
        self.addCleanup(conn.close)
        return J.links_uncovered(conn, list(prds), len(build.graph.unresolved),
                                 build.missing)


class TestLinksLoad(LinksCase):

    def test_two_tables_an_index_and_json_data(self):
        graph = self.requirements(UNCOVERED_FILES)
        conn = J.links_load(graph)
        self.addCleanup(conn.close)
        names = {row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type IN ('table', 'index')")}
        self.assertLessEqual({"node", "edge", "edge_dst"}, names)
        self.assertEqual(conn.execute("SELECT count(*) FROM node").fetchone()[0],
                         len(graph.nodes))
        self.assertEqual(conn.execute("SELECT count(*) FROM edge").fetchone()[0],
                         len(graph.edges))
        row = conn.execute("SELECT kind, label, doc, line, flag, data FROM node "
                           "WHERE id = ?", ("docs/prd/full.md#FR-002",)).fetchone()
        self.assertEqual(row[:5], ("fr", "FR-002", "docs/prd/full.md", 4, 0))
        self.assertEqual(json.loads(row[5]), {"text": "the text of FR-002"})
        flag = conn.execute("SELECT flag FROM node WHERE id = ?",
                            ("docs/prd/full.worklog.md",)).fetchone()[0]
        self.assertEqual(flag, 1)
        self.assertEqual(conn.execute("PRAGMA database_list").fetchone()[2], "")


class TestLinksUncovered(LinksQueryCase):

    def test_each_class_on_one_fixture(self):
        self.write(UNCOVERED_FILES)
        report = self.uncovered()
        self.assertEqual(report["version"], 1)
        self.assertEqual(report["missing"], [])
        got = [(row["id"], row["class"]) for row in report["ids"]]
        self.assertEqual(got, [
            ("docs/prd/bare.md#FR-001", "no-traceability"),
            ("docs/prd/bare.md#SC-001", "no-traceability"),
            ("docs/prd/export.md#FR-002", "named-no-task"),
            ("docs/prd/export.md#FR-003", "partial-traceability"),
            ("docs/prd/export.md#SC-001", "partial-traceability"),
            ("docs/prd/full.md#FR-002", "absent"),
            ("docs/prd/lonely.md#FR-001", "no-worklog"),
            ("docs/prd/solo.worklog.md#FR-002", "no-traceability"),
        ])
        self.assertEqual(report["classes"], {
            "no-worklog": 1, "named-no-task": 1, "no-traceability": 3,
            "partial-traceability": 2, "absent": 1})
        # 11 ids in scope: 4 + 2 + 2 + 1 + 2 (solo); export#FR-001, full#FR-001 and
        # solo#FR-001 have a task.
        self.assertEqual((report["total"], report["uncovered"]), (11, 8))
        row = report["ids"][0]
        self.assertEqual(row, {"id": "docs/prd/bare.md#FR-001", "prd": "docs/prd/bare.md",
                               "class": "no-traceability", "line": 3,
                               "text": "the text of FR-001"})
        self.assertEqual(report["unresolved"], 0)

    def test_a_prd_filter(self):
        self.write(UNCOVERED_FILES)
        report = self.uncovered(["docs/prd/export.md", "docs/prd/lonely.md"])
        self.assertEqual([row["id"] for row in report["ids"]], [
            "docs/prd/export.md#FR-002", "docs/prd/export.md#FR-003",
            "docs/prd/export.md#SC-001", "docs/prd/lonely.md#FR-001"])
        self.assertEqual(report["classes"], {
            "no-worklog": 1, "named-no-task": 1, "no-traceability": 0,
            "partial-traceability": 2, "absent": 0})
        self.assertEqual((report["total"], report["uncovered"]), (5, 4))
        none = self.uncovered(["docs/prd/missing.md"])
        self.assertEqual((none["total"], none["uncovered"], none["ids"]), (0, 0, []))
        self.assertEqual(set(none["classes"].values()), {0})

    def test_the_text_render(self):
        self.write(UNCOVERED_FILES)
        text = J.links_render_uncovered(self.uncovered())
        lines = text.splitlines()
        self.assertIn("8 of 11", lines[0])
        for name, count in (("no-worklog", 1), ("named-no-task", 1),
                            ("no-traceability", 3), ("partial-traceability", 2),
                            ("absent", 1)):
            self.assertIn("%s %d" % (name, count), text)
        # Every absent and partial-traceability id in full: id, line and text.
        for rid, line in (("docs/prd/full.md#FR-002", 4), ("docs/prd/export.md#FR-003", 5),
                          ("docs/prd/export.md#SC-001", 6)):
            row = [ln for ln in lines if rid in ln]
            self.assertEqual(len(row), 1, rid)
            self.assertIn("line %d" % line, row[0])
            self.assertIn("the text of " + rid.split("#")[1], row[0])
        # The other classes: one line per PRD with the count per class, no id.
        per_prd = [ln for ln in lines if "docs/prd/bare.md" in ln]
        self.assertEqual(len(per_prd), 1)
        self.assertIn("no-traceability 2", per_prd[0])
        self.assertNotIn("#FR-001", per_prd[0])
        lonely = [ln for ln in lines if "docs/prd/lonely.md" in ln]
        self.assertEqual(len(lonely), 1)
        self.assertIn("no-worklog 1", lonely[0])
        self.assertNotIn("docs/prd/export.md#FR-002", text)

    def test_a_project_with_no_documents(self):
        report = self.uncovered()
        self.assertEqual((report["total"], report["uncovered"], report["ids"]), (0, 0, []))
        self.assertEqual(report["missing"], ["no artifact documents"])
        self.assertIn("no artifact documents", J.links_render_uncovered(report))



# --------------------------------------------------------------------------
# T026: the command (FR-016, SC-004, SC-010)
# --------------------------------------------------------------------------

ACTIONS = ("uncovered", "export")

# The project of the command tests: four ADRs (0002 amends 0001, 0003 amends 0002),
# a PRD and a worklog whose tasks touch the files.
PROJECT_FILES = {
    "src/a.py": "", "src/b.py": "", "src/c.py": "",
    # src/a.py: 0003 names it under Decision, 0004 and 0002 three times each, 0001 once.
    "docs/adr/0001-x.md": "# 0001. X\n## Context\n`src/a.py` and `src/b.py`\n",
    "docs/adr/0002-y.md": "# 0002. Y\n## Context\nThis amends ADR 0001.\n"
                          "`src/a.py`, `src/a.py:3` and `src/a.py:9`\n",
    "docs/adr/0003-z.md": "# 0003. Z\n## Context\nThis amends ADR 0002.\n"
                          "## Decision\n`src/a.py`\n",
    "docs/adr/0004-w.md": "# 0004. W\n## Context\n`src/a.py` `src/a.py` `src/a.py`\n",
    PRD: _prd("FR-001", "FR-002", "SC-001"),
    WORKLOG: _worklog(
        "- [ ] T001 — first — file(s): `src/a.py`\n"
        "- [ ] T002 — second, SC-001 and FR-001 — file(s): `src/a.py`, `src/c.py`\n"
        "- [ ] T003 — third — file(s): `src/b.py`\n",
        "- FR-001 → T001\n- FR-002 → T003\n"),
}


def _snapshot(root: Path):
    """Every path under ROOT with its bytes; a directory maps to None."""
    found = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        found[rel] = None if path.is_dir() else path.read_bytes()
    return found


def _listed_help(text: str, name: str) -> str:
    """The help a parser's listing gives NAME, its wrapped lines included: the help
    starts on the name's line or on the next one, as the Python version lays it out."""
    match = re.search(r"^    %s\b(.*?)(?=^    \S|^\S|\Z)" % re.escape(name), text,
                      re.MULTILINE | re.DOTALL)
    return match.group(1) if match else ""


def _sidecar(db="default", homes=None):
    config = {"version": 2, "artifact_homes": homes or HOMES}
    if db != "default":
        config["db"] = db
    return json.dumps(config)


class LinksCommandCase(LinksCase):
    """A project with a sidecar, the documents, a git index and a journal, and a HOME
    and a configuration directory of its own for the subprocess."""

    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve() / "home"
        self.config = Path(tmp.name).resolve() / "config"
        self.home.mkdir()
        self.config.mkdir()
        (self.config / "shipgate.md").write_text("# config\n", encoding="utf-8")
        self.env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CODE_SESSION_ID"}
        # The Python that macOS ships caches the bytecode of the standard library under
        # $HOME/Library/Caches: an interpreter write on a module's first import, not one
        # of the command's. links.py imports subprocess, bisect and unicodedata on first
        # use, so a links call can be the first to import them.
        self.env.update(HOME=str(self.home), CLAUDE_CONFIG_DIR=str(self.config),
                        PYTHONDONTWRITEBYTECODE="1")
        self.db = self.root / ".claude" / "shipgate.db"

    def project(self, sidecar=True, git=True, journal=True, docs=True):
        files = dict(PROJECT_FILES) if docs else {"src/a.py": "", "src/b.py": ""}
        if docs:
            files[WORKLOG] = files[WORKLOG] + textwrap.dedent("""
                ## Review findings

                - `a.py:2` — rejected: the reviewer misread it.
                """)
        if sidecar:
            files[".claude/shipgate.json"] = _sidecar()
        self.write(files)
        if git:
            _git_track(self.root, commit=True)
        if journal:
            proc = run_journal(["--db", str(self.db), "init"], cwd=self.root, env=self.env)
            self.assertEqual(proc.returncode, OK, proc.stderr)
            insert_legacy_row(self.db, "feature/x", "design-committed",
                              {"worklog": WORKLOG}, "orchestrator")
            insert_legacy_row(self.db, "feature/x", "review-disposition",
                              {"dispositions": {"src/a.py:2": "rejected"}, "round": 1},
                              "orchestrator")
            insert_legacy_row(self.db, "feature/x", "gate-decision", {
                "gate": "design", "question": "Which hidden path?", "decision": "secret",
                "mode": "ask", "raised_by": "user"}, "orchestrator")

    def links(self, *args, cwd=None):
        return run_journal(["links", *args], cwd=cwd or self.root, env=self.env)

    def state(self):
        return (_snapshot(self.root), self.db.read_bytes(), _snapshot(self.home),
                _snapshot(self.config))

    def assert_no_write(self, before, after):
        """AFTER equals BEFORE, except beside the database: a `-wal` file may appear
        empty, and the `-shm` file (SQLite's shared-memory index of the WAL, where a
        reader keeps its read mark) may appear or change. The `-wal` file and the `-shm`
        file stay after the last connection closes on the SQLite that macOS ships."""
        tree, earlier = dict(after[0]), dict(before[0])
        wal, shm = ".claude/shipgate.db-wal", ".claude/shipgate.db-shm"
        if wal in tree and wal not in earlier:
            self.assertEqual(tree.pop(wal), b"")
        tree.pop(shm, None)
        earlier.pop(shm, None)
        self.assertEqual(tree, earlier)
        self.assertEqual(after[1:], before[1:])

    def json_of(self, *args, cwd=None):
        proc = self.links(*args, "--json", cwd=cwd)
        self.assertEqual(proc.returncode, OK, proc.stderr)
        self.assertEqual(len(proc.stdout.splitlines()), 1, proc.stdout)
        return json.loads(proc.stdout)


class TestLinksParser(LinksCommandCase):

    def test_the_top_help_says_experimental(self):
        proc = run_journal(["--help"], env=self.env)
        self.assertEqual(proc.returncode, OK, proc.stderr)
        self.assertIn("experimental", _listed_help(proc.stdout, "links"))

    def test_links_help_and_each_action(self):
        proc = self.links("--help")
        self.assertEqual(proc.returncode, OK, proc.stderr)
        self.assertIn("experimental", proc.stdout)
        for action in ACTIONS:
            self.assertIn(action, proc.stdout)
            self.assertIn("experimental", _listed_help(proc.stdout, action), action)
            with self.subTest(action=action):
                sub = self.links(action, "--help")
                self.assertEqual(sub.returncode, OK, sub.stderr)
                self.assertIn("experimental", sub.stdout)
                self.assertIn("--db", sub.stdout)

    def test_the_help_names_each_exit_code(self):
        for args in ((), *((action,) for action in ACTIONS)):
            with self.subTest(args=args):
                proc = self.links(*args, "--help")
                self.assertEqual(proc.returncode, OK, proc.stderr)
                text = " ".join(proc.stdout.split())
                self.assertIn("0 for an answer, an empty or a partial one included", text)
                self.assertIn("1 when the settings file .claude/shipgate.json cannot be "
                              "read", text)
                self.assertIn("2 for a usage error", text)

    def test_usage_errors_exit_2(self):
        for args in ((), ("nothing",), ("export", "--format", "csv"),
                     ("uncovered", "--bogus")):
            with self.subTest(args=args):
                proc = self.links(*args)
                self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                self.assertEqual(proc.stdout, "")

    def test_the_actions_are_uncovered_and_export(self):
        """The stop rule of the PRD removed `bind` and `findings`."""
        [commands] = [action for action in J.build_parser()._actions
                      if isinstance(action, argparse._SubParsersAction)]
        [actions] = [action for action in commands.choices["links"]._actions
                     if isinstance(action, argparse._SubParsersAction)]
        self.assertEqual(list(actions.choices), ["uncovered", "export"])

    def test_bind_and_findings_are_invalid_choices(self):
        self.project()
        for action in ("bind", "findings"):
            for args in ((action, "src/a.py"), (action, "src/a.py", "--json")):
                with self.subTest(args=args):
                    proc = self.links(*args)
                    self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                    self.assertEqual(proc.stdout, "")
                    self.assertIn("invalid choice", proc.stderr)
                    self.assertIn(action, proc.stderr)


def _meta(proc) -> dict:
    """The export's `meta` line."""
    return json.loads(proc.stdout.splitlines()[0])


class TestLinksCommand(LinksCommandCase):

    def test_text_and_json_of_uncovered(self):
        self.project()
        report = self.json_of("uncovered")
        self.assertEqual(report["version"], 1)
        self.assertEqual(report["missing"], [])
        self.assertEqual((report["total"], report["uncovered"]), (3, 0))
        proc = self.links("uncovered")
        self.assertEqual(proc.returncode, OK, proc.stderr)
        self.assertIn("experimental", proc.stdout)
        with self.assertRaises(ValueError):
            json.loads(proc.stdout)

    def test_a_prd_argument_that_names_no_document(self):
        self.project()
        proc = self.links("uncovered", "docs/prd/none.md", PRD, "--json")
        self.assertEqual(proc.returncode, OK, proc.stderr)
        self.assertEqual(proc.stderr, "links uncovered: no PRD document at "
                                      "docs/prd/none.md\n")
        self.assertEqual(json.loads(proc.stdout)["total"], 3)
        self.assertEqual(self.links("uncovered", PRD).stderr, "")

    def test_a_path_from_a_subdirectory_or_absolute(self):
        self.project()
        self.assertEqual(self.json_of("uncovered", str(self.root / PRD),
                                      cwd=self.root / "src")["total"], 3)
        # A filter path that names no defining document gives no id in scope.
        self.assertEqual(self.json_of("uncovered", "prd/export.md",
                                      cwd=self.root / "docs")["total"], 3)
        self.assertEqual(self.json_of("uncovered", "export.md", cwd=self.root / "docs")
                         ["total"], 0)

    def test_a_project_with_no_documents_no_git_and_no_sidecar(self):
        report = self.json_of("uncovered")
        self.assertEqual(report["missing"], ["no artifact documents"])
        self.assertEqual((report["total"], report["ids"]), (0, []))

    def test_a_project_with_no_documents(self):
        self.project(docs=False)
        report = self.json_of("uncovered")
        self.assertEqual((report["total"], report["missing"]), (0, ["no artifact documents"]))

    def test_a_sidecar_that_declares_no_journal(self):
        self.project(journal=False)
        self.write({".claude/shipgate.json": _sidecar(db=None)})
        self.assertEqual(self.json_of("uncovered")["missing"], [])
        proc = self.links("export")
        self.assertEqual(proc.returncode, OK, proc.stderr)
        self.assertEqual(_meta(proc)["missing"], ["no journal"])

    def test_no_database_file(self):
        self.project(journal=False)
        self.assertFalse(self.db.exists())
        for args in (("export",), ("export", "--db", str(self.root / "none.db"))):
            with self.subTest(args=args):
                proc = self.links(*args)
                self.assertEqual(proc.returncode, OK, proc.stderr)
                self.assertEqual(_meta(proc)["missing"], ["no journal"])
                self.assertIsNone(_meta(proc)["journal_seq"])
        self.assertEqual(self.json_of("uncovered")["missing"], [])
        self.assertFalse(self.db.exists())
        self.assertFalse((self.root / "none.db").exists())

    def test_a_database_that_cannot_be_read(self):
        self.project(journal=False)
        self.write({".claude/shipgate.db": b"not a database, " * 64})
        export = self.links("export")
        self.assertEqual(export.returncode, OK, export.stderr)
        self.assertEqual(_meta(export)["missing"], ["no journal"])
        self.assertEqual(self.json_of("uncovered")["missing"], [])

    def test_a_settings_file_that_cannot_be_read_exits_1(self):
        """As every journal command does with a sidecar that is not valid JSON."""
        self.project(sidecar=False)
        self.write({".claude/shipgate.json": "{bad"})
        for action in ACTIONS:
            with self.subTest(action=action):
                proc = self.links(action)
                self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
                self.assertEqual(proc.stdout, "")
                self.assertIn("shipgate.json", proc.stderr)

    def test_a_database_flag_before_the_action_or_after_it(self):
        self.project()
        self.write({".claude/shipgate.json": _sidecar(db="none.db")})
        self.assertEqual(_meta(self.links("export"))["missing"], ["no journal"])
        before = run_journal(["--db", str(self.db), "links", "export"], cwd=self.root,
                             env=self.env)
        after = self.links("export", "--db", str(self.db))
        for proc in (before, after):
            self.assertEqual(proc.returncode, OK, proc.stderr)
            self.assertEqual((_meta(proc)["missing"], _meta(proc)["journal_seq"]), ([], 3))

    def test_no_git_repository(self):
        self.project(git=False)
        report = self.json_of("uncovered")
        self.assertEqual((report["missing"], report["total"]), ([], 3))
        self.assertEqual(self.links("uncovered").returncode, OK)

    def test_no_write(self):
        """SC-004: the project tree, the database's bytes, HOME and the configuration
        directory are the same after each action. Only an empty `-wal` file and a `-shm`
        file may appear beside the database (the worklog's deviation of T003). That the
        journal opens read-only: TestLinksJournal.test_the_journal_is_read_through_a_read_
        only_connection. The export: TestLinksExport.test_no_write."""
        self.project()
        for args in (("uncovered",), ("uncovered", "--json")):
            with self.subTest(args=args):
                before = self.state()
                proc = self.links(*args)
                self.assertEqual(proc.returncode, OK, proc.stderr)
                self.assert_no_write(before, self.state())


class TestLinksJournalWithNoSideFiles(LinksCase):
    """A WAL journal whose last writer removed the `-wal` and `-shm` files on close, as
    most SQLite builds do. A `mode=ro` open must still read it. Fails on the SQLite that
    macOS ships (/usr/bin/python3): that build cannot make the `-shm` file in read-only
    mode, so the export drops the journal part."""

    def test_a_read_only_open_with_no_side_files(self):
        db = self.root / "shipgate.db"
        conn = sqlite3.connect(str(db))
        conn.execute("PRAGMA journal_mode=WAL")
        conn.close()
        proc = run_journal(["--db", str(db), "init"], cwd=self.root)
        self.assertEqual(proc.returncode, OK, proc.stderr)
        seq = insert_legacy_row(db, "feature/x", "review-disposition",
                                {"dispositions": {"x.py:1": "rejected"}, "round": 1},
                                "orchestrator")
        for side in ("shipgate.db-wal", "shipgate.db-shm"):
            if (self.root / side).exists():
                (self.root / side).unlink()
        events, top = J.links_read_events(db, ("review-disposition",))
        self.assertEqual(([e.seq for e in events], top), ([seq], seq))


class TestLinksJournalFallback(LinksCase):
    """When the `mode=ro` open or its first read fails, the read opens the journal
    again with `immutable=1`, as `_open_ro` in `_codegraph.py` does. Never read-write."""

    def test_the_fallback_and_no_read_write_open(self):
        db = self.root / "shipgate.db"
        proc = run_journal(["--db", str(db), "init"], cwd=self.root)
        self.assertEqual(proc.returncode, OK, proc.stderr)
        seq = insert_legacy_row(db, "feature/x", "review-disposition",
                                {"dispositions": {"x.py:1": "rejected"}, "round": 1},
                                "orchestrator")
        real = sqlite3.connect
        uris = []

        def connect(database, *args, **kwargs):
            uris.append(database)
            if "immutable=1" not in database:
                raise sqlite3.OperationalError("unable to open database file")
            return real(database, *args, **kwargs)

        with mock.patch.object(LINKS_MODULE.sqlite3, "connect", side_effect=connect):
            events, top = J.links_read_events(db, ("review-disposition",))
        self.assertEqual(([e.seq for e in events], top), ([seq], seq))
        self.assertEqual(len(uris), 2)
        for uri in uris:
            self.assertTrue(uri.startswith(db.resolve().as_uri() + "?"), uri)
            query = uri.split("?", 1)[1].split("&")
            self.assertTrue("mode=ro" in query or "immutable=1" in query, uri)
            self.assertNotIn("mode=rw", query)
            self.assertNotIn("mode=rwc", query)

    def test_an_error_of_both_opens_is_an_infra_error(self):
        with mock.patch.object(LINKS_MODULE.sqlite3, "connect",
                               side_effect=sqlite3.OperationalError("nope")):
            self.write({"shipgate.db": b"x"})
            with self.assertRaises(J.InfraError):
                J.links_read_events(self.root / "shipgate.db", ("review-disposition",))


# The modules links.py may import at its top: each one an earlier layer of the journal
# package already imports on every call (`python3 -X importtime journal.py config db`,
# on 3.15.2 and 3.9.6). Any other import goes into the function that uses it, because
# every journal.py call, the hooks' calls included, imports links.py (ADR 0046,
# decision 4). `argparse`: cli.py imports it on every call.
LINKS_TOP_IMPORTS = {
    "__future__", "argparse", "functools", "itertools", "json", "os", "posixpath", "re",
    "sqlite3", "sys", "time", "pathlib", "typing",
}


class TestLinksImportCost(unittest.TestCase):

    def test_top_level_imports_are_on_the_allow_list(self):
        tree = ast.parse(LINKS_SOURCE.read_text(encoding="utf-8"))
        names = set()
        for node in tree.body:
            if isinstance(node, ast.Import):
                names.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names.add(node.module.split(".")[0])
        self.assertEqual(names - LINKS_TOP_IMPORTS, set())


class TestLinksNoGitRecords(LinksCase):
    """With no git repository a backticked token gives no link and no record: `missing`
    already says "no git repository". Every other record stays."""

    def test_no_per_token_record(self):
        self.write({PRD: RANGE_PRD + "`src/a.py`, `x.py` and ADR 0042.\n",
                    WORKLOG: _worklog("- [ ] T001 — x — file(s): `src/a.py`\n",
                                      front='related:\n  - "../../src/a.py"\n'),
                    "docs/adr/0001-x.md": "`src/a.py`\n", "src/a.py": ""})
        build = J.links_build(self.root, HOMES, J.LINKS_FAMILIES, None)
        self.assertIn("no git repository", build.missing)
        reasons = [(u["token"], u["reason"]) for u in build.graph.unresolved]
        self.assertNotIn(("src/a.py", "no git repository"), reasons)
        self.assertNotIn(("x.py", "no git repository"), reasons)
        self.assertIn(("../../src/a.py", "no git repository"), reasons)
        self.assertIn("ADR 0042", [token for token, _ in reasons])
        self.assertEqual(_links(build.graph, "MENTIONS") | _links(build.graph, "TOUCHES"),
                         set())



# --------------------------------------------------------------------------
# T030: the export (FR-017, FR-018, SC-009)
# --------------------------------------------------------------------------

META_KEYS = {"record", "version", "head", "journal_seq", "nodes", "edges", "unresolved",
             "missing"}


class TestLinksExportLines(unittest.TestCase):
    """``links_export`` on a graph built by hand."""

    def lines(self):
        graph = J.LinkGraph()
        graph.node("b.md", "worklog", label="B", flag=1, data={"title": "B"})
        graph.node("a.md", "prd", data={"status": None})
        graph.node("a.md#FR-001", "fr", label="FR-001", doc="a.md", line=3,
                   data={"text": "caf\u00e9 — one"})
        graph.node("src/x.py", "file")
        graph.edge("b.md", "MENTIONS", "src/x.py", "prose", doc="b.md", line=7, n=2,
                   data={"n_decision": 0, "section": "Approach", "part": None})
        graph.edge("a.md", "DEFINES", "a.md#FR-001", "definition", doc="a.md", line=3)
        graph.edge("b.md", "IMPLEMENTS", "a.md", "filename")
        graph.unresolve("b.md", 9, "x.py", "2 tracked files have this name")
        graph.unresolve("event:4", None, "gone.py:1", "no tracked file ends with this path")
        graph.unresolve("b.md", 2, "ADR 0042", "no ADR 0042 in the ADR home docs/adr")
        meta = {"record": "meta", "version": 1, "head": None, "journal_seq": None,
                "nodes": 4, "edges": 3, "unresolved": 3, "missing": ["no journal"]}
        return list(J.links_export(graph, meta))

    def test_the_lines(self):
        lines = self.lines()
        self.assertEqual(lines[0], '{"edges":3,"head":null,"journal_seq":null,'
                                   '"missing":["no journal"],"nodes":4,"record":"meta",'
                                   '"unresolved":3,"version":1}')
        self.assertEqual(lines[1:5], [
            '{"id":"a.md","kind":"prd","record":"node"}',
            '{"doc":"a.md","id":"a.md#FR-001","kind":"fr","label":"FR-001","line":3,'
            '"record":"node","text":"caf\\u00e9 \\u2014 one"}',
            '{"id":"b.md","kind":"worklog","label":"B","record":"node","title":"B",'
            '"traceability":true}',
            '{"id":"src/x.py","kind":"file","record":"node"}',
        ])
        self.assertEqual(lines[5:8], [
            '{"doc":"a.md","dst":"a.md#FR-001","line":3,"record":"edge","src":"a.md",'
            '"type":"DEFINES","via":"definition"}',
            '{"dst":"a.md","record":"edge","src":"b.md","type":"IMPLEMENTS",'
            '"via":"filename"}',
            '{"doc":"b.md","dst":"src/x.py","line":7,"n":2,"n_decision":0,'
            '"record":"edge","section":"Approach","src":"b.md","type":"MENTIONS",'
            '"via":"prose"}',
        ])
        self.assertEqual([json.loads(line)["token"] for line in lines[8:]],
                         ["ADR 0042", "x.py", "gone.py:1"])
        self.assertEqual(json.loads(lines[10]), {
            "record": "unresolved", "doc": "event:4", "line": None, "token": "gone.py:1",
            "reason": "no tracked file ends with this path"})
        self.assertEqual(len(lines), 11)
        self.assertTrue(all(line.isascii() for line in lines))


class TestLinksExport(LinksCommandCase):

    def export(self):
        proc = self.links("export")
        self.assertEqual(proc.returncode, OK, proc.stderr)
        self.assertRegex(proc.stderr, r"\Alinks export: \d+ ms\n\Z")
        return proc.stdout

    def test_the_export_holds_every_family(self):
        self.project()
        out = self.export()
        self.assertTrue(out.isascii())
        records = [json.loads(line) for line in out.splitlines()]
        meta = records[0]
        self.assertEqual(set(meta), META_KEYS)
        self.assertEqual(meta["record"], "meta")
        self.assertEqual(meta["version"], 1)
        self.assertEqual(meta["head"], _git(self.root, "rev-parse", "HEAD").strip())
        self.assertEqual(meta["journal_seq"], 3)
        self.assertEqual(meta["missing"], [])
        kinds = [record["record"] for record in records[1:]]
        self.assertEqual(kinds, sorted(kinds, key=["node", "edge", "unresolved"].index))
        nodes = [r for r in records if r["record"] == "node"]
        edges = [r for r in records if r["record"] == "edge"]
        unresolved = [r for r in records if r["record"] == "unresolved"]
        self.assertEqual((meta["nodes"], meta["edges"], meta["unresolved"]),
                         (len(nodes), len(edges), len(unresolved)))
        ids = [node["id"] for node in nodes]
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(len(ids), len(set(ids)))
        keys = [(e["src"], e["type"], e["dst"]) for e in edges]
        self.assertEqual(keys, sorted(keys))
        self.assertEqual(len(keys), len(set(keys)))
        for edge in edges:
            self.assertIn(edge["src"], ids, edge)
            self.assertIn(edge["dst"], ids, edge)
            self.assertEqual("n" in edge, edge["type"] == "MENTIONS", edge)
        order = [(u["doc"], u["line"] or 0, u["token"]) for u in unresolved]
        self.assertEqual(order, sorted(order))
        for record in unresolved:
            self.assertEqual(set(record), {"record", "doc", "line", "token", "reason"})
        self.assertEqual({e["type"] for e in edges}, {
            "DEFINES", "IMPLEMENTS", "PLANS", "COVERS", "TRACES", "TOUCHES", "MENTIONS",
            "CITES", "AMENDS", "OWNS", "ON", "IN"})
        by_id = {node["id"]: node for node in nodes}
        self.assertIs(by_id[WORKLOG]["traceability"], True)
        self.assertNotIn("traceability", by_id[PRD])
        self.assertEqual(by_id[PRD + "#FR-001"]["text"], "the text of FR-001")
        finding = [n for n in nodes if n["kind"] == "finding"][0]
        self.assertEqual((finding["key"], finding["status"], finding["stream"]),
                         ("src/a.py:2", "rejected", "feature/x"))
        decision = [n for n in nodes if n["kind"] == "decision"][0]
        self.assertEqual((decision["gate"], decision["raised_by"]), ("design", "user"))
        self.assertNotIn("question", decision)
        self.assertNotIn("decision", decision)
        self.assertNotIn("hidden", out)
        self.assertNotIn("secret", out)

    def test_the_same_bytes_on_a_second_run(self):
        self.project()
        self.assertEqual(self.export(), self.export())

    def test_the_document_part_alone_with_no_journal(self):
        self.project(journal=False)
        self.write({".claude/shipgate.json": _sidecar(db=None)})
        out = self.export()
        meta = json.loads(out.splitlines()[0])
        self.assertIsNone(meta["journal_seq"])
        self.assertEqual(meta["missing"], ["no journal"])
        kinds = {json.loads(line).get("kind") for line in out.splitlines()[1:]}
        self.assertIn("adr", kinds)
        self.assertFalse(kinds & {"finding", "decision", "stream"})
        self.write({".claude/shipgate.json": _sidecar()})
        self.assertEqual(json.loads(self.export().splitlines()[0])["missing"],
                         ["no journal"])

    def test_no_documents_no_git_no_journal(self):
        out = self.export()
        self.assertEqual(json.loads(out), {
            "record": "meta", "version": 1, "head": None, "journal_seq": None,
            "nodes": 0, "edges": 0, "unresolved": 0,
            "missing": ["no artifact documents", "no git repository", "no journal"]})

    def test_no_write(self):
        """SC-004 for the export: see TestLinksCommand.test_no_write."""
        self.project()
        before = self.state()
        self.export()
        self.assert_no_write(before, self.state())



class TestLinksConstants(LinksCommandCase):
    """The vocabulary constants are the contract of every value the build can give."""

    def test_every_family_gives_only_values_of_the_constants(self):
        self.project()
        self.write({"docs/prd/other.md": '---\nrelated: ["./export.md", "../../src/b.py"]'
                                         '\n---\n# Other\n`src/a.py`\n'})
        _git(self.root, "add", "-A")
        insert_legacy_row(self.db, "feature/x", "verify-run", {
            "task_ids": ["T001"], "outcome": "pass",
            "commands": [{"cmd": "make test", "exit": 0}]}, "orchestrator")
        insert_legacy_row(self.db, "feature/x", "clarify-passed", {"prd": PRD},
                          "orchestrator")
        build = J.links_build(self.root, HOMES, J.LINKS_FAMILIES, self.db)
        self.assertEqual(build.missing, [])
        graph = build.graph
        kinds = {node["kind"] for node in graph.nodes.values()}
        types = {edge["type"] for edge in graph.edges.values()}
        parts = {edge["data"]["part"] for edge in graph.edges.values()
                 if edge["type"] == "MENTIONS"}
        self.assertLessEqual(kinds, set(J.LINKS_DOCUMENT_KINDS + J.LINKS_NODE_KINDS))
        self.assertLessEqual(types, set(J.LINKS_TYPES))
        self.assertLessEqual(parts, set(J.LINKS_PARTS) | {None})
        # The fixture reaches every family, so the checks above are not empty.
        self.assertLessEqual({"prd", "worklog", "adr", "fr", "sc", "task", "file",
                              "stream", "finding", "decision", "verify-run"}, kinds)
        self.assertLessEqual({"RELATED", "PROVES", "MENTIONS", "ON", "OWNS"}, types)
        self.assertIn(None, parts)
        self.assertTrue(parts - {None})

    def test_every_missing_value_is_in_the_constant(self):
        missing = set(J.links_build(self.root, HOMES, J.LINKS_FAMILIES,
                                    self.root / "nowhere.db").missing)
        self.assertEqual(missing, set(J.LINKS_MISSING))


# --------------------------------------------------------------------------
# The sentence index of a finding node (FR-015): the export's finding nodes carry it
# --------------------------------------------------------------------------

class TestLinksSentence(unittest.TestCase):
    """FR-015: the first list item that holds, in backticks, a token whose last path
    part is the key's last path part."""

    def test_the_first_item_and_a_whole_path_part(self):
        items = [(3, "`src/myx.py:4` no"), (5, "`a/x.py:4` and `x.py:4`"),
                 (9, "`x.py:4` later"), (11, "`  b/y.py:2  ` spaced")]
        index = LINKS_MODULE._links_sentence_index(items)

        def sentence(key):
            return index.get(key.rsplit("/", 1)[-1], (None, None))

        self.assertEqual(sentence("pkg/x.py:4"), (5, "`a/x.py:4` and `x.py:4`"))
        self.assertEqual(sentence("x.py:4"), (5, "`a/x.py:4` and `x.py:4`"))
        self.assertEqual(sentence("y.py:2"), (11, "`  b/y.py:2  ` spaced"))
        self.assertEqual(sentence("myx.py:4"), (3, "`src/myx.py:4` no"))
        self.assertEqual(sentence("z.py:4"), (None, None))
        self.assertEqual(sentence("x.py:5"), (None, None))


if __name__ == "__main__":
    unittest.main()
