#!/usr/bin/env python3
"""Unit tests for shipgate's ``scripts/_config.py``, the shared config reader (ADR 0018).

Run from the repo root:

    python3 -m unittest discover -s shipgate/tests -p 'test_config.py'

In-process tests; every file lives in a temp directory, and every test that resolves
the user file patches ``CLAUDE_CONFIG_DIR`` or ``HOME``.
"""

from __future__ import annotations
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import ast
import importlib.util
import itertools
import os
import random
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
CONFIG = TESTS_DIR.parent / "scripts" / "_config.py"
TEMPLATE = TESTS_DIR.parent / "config-template.md"

# Whole-value placeholders from the config template that hold backticks inside.
TEMPLATE_PRD_HOME = "<path, e.g. `docs/prd/` or a wiki path>"
TEMPLATE_WORKLOG_HOME = "<path — usually beside the PRD as `<name>.worklog.md`>"


def template_placeholder_values():
    """The value of every template bullet that opens with `<` (backticked or not),
    wrapped lines joined until its angle brackets balance."""
    text = re.sub(r"<!--.*?-->", "", TEMPLATE.read_text(encoding="utf-8"), flags=re.S)
    values, current, depth = [], None, 0
    for line in text.splitlines():
        if current is None:
            bullet = re.match(r"^\s*[-*+]\s+[^:]+?:\s*(`?<.*)$", line)
            if not bullet:
                continue
            current = bullet.group(1).rstrip()
        else:
            current += " " + line.strip()
        depth = current.count("<") - current.count(">")
        if depth <= 0:
            values.append(current)
            current = None
    return tuple(values)


# The one placeholder rule (`_config.is_placeholder_value`), shared with the
# boilerplate recogniser's tests: `from test_config import PLACEHOLDER_CASES, ...`.
PLACEHOLDER_CASES = (
    "<a> <b>",
    "<months, e.g. 18>",
    "`<regex over the commit subject>`",
    "  <path>  ",
    "<a>, <b>",
    "<a> | <b>",
    "<GitHub | GitLab | …> — CLI: <gh | glab | …>",
    TEMPLATE_PRD_HOME,
    TEMPLATE_WORKLOG_HOME,
    "<e.g.: x>",
    "<path: e.g. docs/prd>",
) + template_placeholder_values()

REAL_VALUE_CASES = (
    "plain",
    "12",
    "``",
    "",
    "<type>/<slug>",
    "`<type>/<issue-id>-<slug>`",
    "<type>/<issue-id>-<slug>",
    "<type>: <summary>",
    "<https://tracker.example/x>",
    "<ops@example.test>",
    "<mailto:ops@example.test>",
    "<@alice> and <@bob>",
    "<a><b>",
    "<a> and <b>",
    "<a",
    "a>",
    "<a>>",
    "<a> b",
)


def load_config_module():
    """Import _config.py directly: `scripts/` is not a package."""
    spec = importlib.util.spec_from_file_location("shipgate_config", CONFIG)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


cfg = load_config_module()


class TestConstants(unittest.TestCase):
    def test_the_names_other_scripts_load(self):
        self.assertEqual(cfg.CONFIG_RELPATH, os.path.join(".claude", "shipgate.md"))
        self.assertEqual(cfg.USER_CONFIG_NAME, "shipgate.md")
        self.assertEqual(cfg.KNOWLEDGE_SECTION, "knowledge base")
        self.assertIs(cfg.BACKTICK_RE, cfg._BACKTICK_RE)
        self.assertEqual(cfg.BACKTICK_RE.findall("`a` b `c`"), ["a", "c"])
        self.assertEqual((cfg.ROLE_PROJECT, cfg.ROLE_UMBRELLA, cfg.ROLE_USER),
                         ("project", "umbrella", "user"))


# The patterns that `_config.py` read a line with until #182, kept word for word. Their
# time grows faster than the line, so they read short lines only.
OLD_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
OLD_BULLET = re.compile(r"^\s*[-*+]\s+([^:]+?)\s*:\s*(.*)$")
OLD_KEY_VALUE = re.compile(r"^([^:]+?)\s*:\s*(.*)$")
OLD_GAP = re.compile(r"^\s*(?:[—–\-|,]\s*)?(?:[A-Za-z][\w-]*(?: [\w-]+){0,3}:\s)?\s*$")
OLD_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
OLD_FENCE_OPEN = re.compile(r"^(\s*)(`{3,}(?!.*`)|~{3,})")


def old_heading(line):
    match = OLD_HEADING.match(line)
    return (len(match.group(1)), match.group(2)) if match else None


def old_bullet(line):
    match = OLD_BULLET.match(line)
    return (match.group(1).strip(), match.group(2)) if match else None


def old_placeholder_item(item):
    if cfg.is_placeholder_value(item):
        return True
    match = OLD_KEY_VALUE.match(item)
    if match is None or not match.group(2).strip():
        return False
    return not cfg._value_present(match.group(2))


def old_gap(gap):
    return bool(re.search(r"\s", gap) and OLD_GAP.match(gap))


def groups(pattern):
    """A reader that gives the groups of PATTERN's match at the start of a line."""
    def read(line):
        match = pattern.match(line)
        return match.groups() if match else None
    return read


class TestTheReadersMatchTheOldPatterns(unittest.TestCase):
    """#182 T001 (FR-002, SC-003): each linear reader gives what the old pattern gave, on
    every line of up to 5 tokens of its alphabet and on longer random lines."""

    # Per reader: the old rule, the new one, the tokens, and what the old rule gives for a line
    # that does not match. The spaces include some that only Unicode counts: `\s` and
    # `str.isspace` must agree on them.
    READERS = {
        "heading": (old_heading, lambda line: cfg._heading(line),
                    ("#", " ", "\t", "a", ":", "\xa0", "\x1f"), lambda line: None),
        "bullet": (old_bullet, lambda line: cfg._bullet(line),
                   ("-", "*", "+", " ", "\t", "a", ":", "\u3000"), lambda line: None),
        "key and value": (old_placeholder_item, lambda item: cfg._placeholder_item(item),
                          ("<", ">", ":", " ", "a", "`", "\t"), lambda line: False),
        "gap": (old_gap, lambda gap: cfg._gap(gap),
                ("—", "-", ",", " ", "a", ":", "\n"), lambda line: False),
        "comment": (lambda text: OLD_COMMENT.sub("", text),
                    lambda text: cfg._without_comments(text),
                    ("<!--", "-->", "<!", "-", ">", "a", "\n"), lambda line: line),
        "fence open": (groups(OLD_FENCE_OPEN), lambda line: groups(cfg._FENCE_OPEN_RE)(line),
                       ("```", "`", "~", "~~~", " ", "\t", "a"), lambda line: None),
    }

    def assertSame(self, name, lines):
        old, new, _tokens, nothing = self.READERS[name]
        matched = 0
        for line in lines:
            was = old(line)
            self.assertEqual(new(line), was, f"{name}: {line!r}")
            matched += was != nothing(line)
        self.assertGreater(matched, 40, f"{name}: the alphabet matches too little")

    def test_every_short_line(self):
        for name, (_old, _new, tokens, _nothing) in self.READERS.items():
            with self.subTest(reader=name):
                self.assertSame(name, ("".join(line) for size in range(6)
                                       for line in itertools.product(tokens, repeat=size)))

    def test_random_longer_lines(self):
        """More spaces and letters than the short lines have: without them, a long line
        matches almost never."""
        rng = random.Random(182)
        for name, (_old, _new, tokens, _nothing) in self.READERS.items():
            with self.subTest(reader=name):
                pool = tokens + (" ",) * 8 + ("a",) * 2
                self.assertSame(name, ["".join(rng.choices(pool, k=rng.randint(8, 24)))
                                       for _ in range(5000)])

    def test_the_heading_forms(self):
        forms = {
            "## a ##": (2, "a"), "## a##": (2, "a"), "##\ta \t## ": (2, "a"),
            "## a # #": (2, "a #"), "## a #b": (2, "a #b"),
            "## ": (2, ""), "## ##": (2, ""), "## ## ": (2, ""), "###### a": (6, "a"),
            "##": None, "##a": None, "####### a": None, " ## a": None, "": None,
        }
        for line, expected in forms.items():
            with self.subTest(line=line):
                self.assertEqual(old_heading(line), expected)
                self.assertEqual(cfg._heading(line), expected)

    def test_each_separator_and_a_label_of_four_words(self):
        """The short lines hold three of the five separators and a label of two words."""
        for gap, expected in ((" — ", True), (" – ", True), (" - ", True), (" | ", True),
                              (", ", True), (" ; ", False), (" a b c d: ", True),
                              (" — a-b c d e: ", True), (" a b c d e: ", False)):
            with self.subTest(gap=gap):
                self.assertEqual(old_gap(gap), expected)
                self.assertEqual(cfg._gap(gap), expected)

    def test_a_wrapped_line_joins_its_bullet_with_one_space(self):
        for marker in "-*+":
            with self.subTest(marker=marker):
                text = f"{marker} Inherit:\n    none  \n\tx\n"
                self.assertEqual(cfg.title_bullets(text), [("inherit", " none x")])
                self.assertEqual(cfg.section_bullets("## s\n" + text, "s"),
                                 [("inherit", " none x")])
                self.assertEqual(cfg.inherit_mode(text), cfg.INHERIT_NONE)

    def test_the_two_odd_bullets(self):
        """Two spaces before the colon give a bullet with an empty key; one gives none."""
        for line, expected in (("-  : x", ("", "x")), ("- : x", None)):
            with self.subTest(line=line):
                self.assertEqual(old_bullet(line), expected)
                self.assertEqual(cfg._bullet(line), expected)
                self.assertEqual(cfg.section_bullets(f"## s\n{line}\n", "s"),
                                 [expected] if expected else [])


# What a child process runs before a case: the module under test as `cfg`.
CHILD = """
import importlib.util, sys
spec = importlib.util.spec_from_file_location("shipgate_config", sys.argv[1])
cfg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cfg)
"""


class TestTheReadersAreLinear(unittest.TestCase):
    """#182 T002 (FR-001, SC-001): each input takes under a second in linear time, and far
    more than the limit in the time of the old patterns. The wide limit holds on a busy
    machine, and a process of its own ends a run that would take days."""

    LIMIT = 20  # seconds

    # Per case: the call, and the value it gives.
    CASES = {
        "a heading with 100,000 spaces": (
            "cfg.title_bullets('a: b\\n## a' + ' ' * 100_000 + 'b\\nc: d\\n')",
            [("a", "b")]),
        "a heading with 100,000 marks": (
            "cfg.title_bullets('a: b\\n## a' + '#' * 100_000 + 'b\\nc: d\\n')",
            [("a", "b")]),
        "a bullet with 100,000 spaces": (
            "cfg.section_bullets('## s\\n-' + ' ' * 100_000 + 'b\\n- c: d\\n', 's')",
            [("c", "d")]),
        "a key and 200,000 spaces": (
            "len(cfg.section_lines('## s\\na' + ' ' * 200_000 + 'b\\n', 's')[0])",
            200_002),
        "100,000 comments with no close": (
            "cfg.section_bullets('<!--' * 100_000 + '\\n## s\\n- c: d\\n', 's')",
            [("c", "d")]),
        "400,000 closed comments": (
            "cfg.section_bullets('<!---->' * 400_000 + '\\n## s\\n- c: d\\n', 's')",
            [("c", "d")]),
        "800,000 backticks, a letter and a backtick": (
            "cfg.section_bullets('## s\\n' + '`' * 800_000 + 'x`\\n- c: d\\n', 's')",
            [("c", "d")]),
        "a placeholder gap of 100,000 spaces": (
            "cfg.is_placeholder_value("
            "'<a>' + ' ' * 100_000 + '-' + ' ' * 100_000 + '/' + '<b>')",
            False),
        "1,000,000 wrapped lines of a title": (
            "len(cfg.title_bullets('- c: d' + '\\n e' * 1_000_000)[0][1])",
            2_000_001),
        "1,000,000 wrapped lines": (
            "len(cfg.section_bullets('## s\\n- c: d' + '\\n e' * 1_000_000, 's')[0][1])",
            2_000_001),
        "1,000,000 times ./ in a PRD home": (
            "cfg.legacy_home('prd', '`' + './' * 1_000_000 + 'docs/`')",
            "docs/*.md"),
        # Python 3.11 and later refuse this number at once.
        "a Window of 4,000,000 digits": (
            "len(cfg.code_signals_lines("
            "'## Code signals\\n- Window: `' + '1' * 4_000_000 + '`\\n')[1])",
            1),
    }

    # Per pattern that the file writes: its worst known input, and the call that takes it.
    PATTERNS = {
        cfg._BARE_RE.pattern: "cfg._BARE_RE.match('a' + ' ' * 200_000 + 'b')",
        cfg.BACKTICK_RE.pattern: "cfg.BACKTICK_RE.findall('`' + 'a' * 200_000)",
        cfg._FENCE_OPEN_RE.pattern:
            "cfg._FENCE_OPEN_RE.match(' ' * 200_000 + '`' * 200_000 + 'x`')",
        cfg._FENCE_CLOSE_RE.pattern:
            "cfg._FENCE_CLOSE_RE.match('`' * 200_000 + ' ' * 200_000 + 'x')",
        cfg._GAP_RE.pattern:
            "cfg._GAP_RE.fullmatch('-' + ' ' * 200_000 + 'a' * 200_000 + ' a' * 4 + '/')",
        cfg._URI_RE.pattern: "cfg._URI_RE.match('a' * 200_000)",
        cfg._LIST_MARKER_RE.pattern: "cfg._LIST_MARKER_RE.match(' ' * 200_000 + '-x')",
        cfg._WORD_RE.pattern: "cfg._WORD_RE.search('-' * 200_000)",
        cfg._BESIDE_RE.pattern: "cfg._BESIDE_RE.search('beside the ' * 20_000)",
        cfg._HOME_PART_RE.pattern: "cfg._HOME_PART_RE.sub('*', '<a' * 100_000)",
        cfg._HOME_CHARS_RE.pattern: "cfg._HOME_CHARS_RE.fullmatch('a' * 200_000 + '<')",
        # Inline ones, each through the function that holds it.
        r"\s*([a-z]*)": "cfg.inherit_mode('Inherit: ' + '` ' * 200_000)",
        r"[`*_]": "cfg._legacy_word('*' * 200_000 + 'a')",
        r"CLI:\s*`?([A-Za-z]+)": "cfg.forge_cli('CLI:' + (' ' * 1000 + 'CLI:') * 200)",
        r"^(?:\./)+": "cfg.legacy_home('prd', '`' + './' * 200_000 + '`')",
        r"[\w.-]+": "cfg._bad_value('p', 'a' * 200_000 + ' ', 1, {})",
    }

    def run_child(self, call):
        """What CALL prints as `repr` in a process of its own, or None past the limit."""
        try:
            result = subprocess.run(
                [sys.executable, "-c", f"{CHILD}\nprint(repr({call}))", str(CONFIG)],
                capture_output=True, text=True, timeout=self.LIMIT)
        except subprocess.TimeoutExpired:
            return None
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def test_each_input_ends_in_time(self):
        for name, (call, expected) in self.CASES.items():
            with self.subTest(case=name):
                self.assertEqual(self.run_child(call), repr(expected),
                                 f"None is no answer in {self.LIMIT} s")

    def test_each_pattern_of_the_file_has_a_worst_input(self):
        """A new pattern fails here until PATTERNS names an input that would show a time
        that grows faster than the line. A pattern in the source is the first argument of a
        `re` call; `_compiles` and `_matches` get theirs from a file."""
        calls = [node for node in ast.walk(ast.parse(CONFIG.read_text(encoding="utf-8")))
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                 and isinstance(node.func.value, ast.Name) and node.func.value.id == "re"]
        written = [node.args[0].value for node in calls
                   if isinstance(node.args[0], ast.Constant)]
        self.assertEqual([ast.dump(node.args[0]) for node in calls
                          if not isinstance(node.args[0], ast.Constant)],
                         [ast.dump(ast.Name("pattern", ast.Load()))] * 2)
        self.assertEqual(set(written), set(self.PATTERNS))
        for pattern, call in self.PATTERNS.items():
            with self.subTest(pattern=pattern):
                self.assertEqual(self.run_child(f"({call}, True)[1]"), "True",
                                 f"None is no answer in {self.LIMIT} s")


class TestSectionBullets(unittest.TestCase):
    def test_reads_one_section_and_joins_a_wrapped_line(self):
        text = ("# T\n\n## Code signals\n<!-- - Window: `1` -->\n- Window: `3`\n"
                "- Exclude: `a/`,\n  `b/`\n## Next\n- Window: `9`\n")
        self.assertEqual(cfg.section_bullets(text, "code signals"),
                         [("window", "`3`"), ("exclude", "`a/`, `b/`")])

    def test_a_fenced_heading_does_not_end_the_section(self):
        text = "## Code signals\n```\n## no\n- Window: `1`\n```\n- Window: `2`\n"
        self.assertEqual(cfg.section_bullets(text, "code signals"), [("window", "`2`")])


class TestSectionLines(unittest.TestCase):
    """`section_lines`: a section's lines as written, for the handoff brief (ADR 0021)."""

    def test_prose_bullets_and_wrapped_lines_read_whole(self):
        text = ("# T\n\n## Security-sensitive areas\n\n<!-- default: auth -->\n"
                "- **Hooks.** They run everywhere, so the\n  no-op path matters.\n"
                "- Reads outside the plugin.\n\n## Next\n- x\n")
        self.assertEqual(cfg.section_lines(text, "security-sensitive areas"), [
            "- **Hooks.** They run everywhere, so the", "  no-op path matters.",
            "- Reads outside the plugin.",
        ])

    def test_placeholder_items_drop_with_their_continuations(self):
        text = ("## Autonomy\n- Mode: <ask | executive>\n- Extra escalations: <cases,\n"
                "  if any>\n- <domains, e.g.\n  billing>\n")
        self.assertEqual(cfg.section_lines(text, "autonomy"), [])

    def test_a_real_value_beside_a_placeholder_stays(self):
        text = "## Autonomy\n- Mode: executive\n- Extra escalations: <cases>\n"
        self.assertEqual(cfg.section_lines(text, "autonomy"), ["- Mode: executive"])

    def test_a_subheading_stays_and_a_sibling_heading_ends_it(self):
        text = "## A\n### sub\n- x\n## B\n- y\n"
        self.assertEqual(cfg.section_lines(text, "a"), ["### sub", "- x"])

    def test_a_fenced_heading_is_content_not_an_end(self):
        text = "## A\n```\n## not a heading\n```\n- x\n## B\n"
        self.assertEqual(cfg.section_lines(text, "a"),
                         ["```", "## not a heading", "```", "- x"])

    def test_an_absent_section_is_empty(self):
        self.assertEqual(cfg.section_lines("## A\n- x\n", "b"), [])

    def test_a_lead_in_bullet_ending_in_a_colon_stays(self):
        text = "## A\n- Anything under hooks/:\n  - the no-op path\n"
        self.assertEqual(cfg.section_lines(text, "a"),
                         ["- Anything under hooks/:", "  - the no-op path"])

    def test_a_heading_that_repeats_the_section_name_narrows_it(self):
        """The walk before 0.27.0 did this; `_walk_section` keeps it for every reader."""
        text = "## Review\n- A: 1\n### Review\n- B: 2\n### Other\n- C: 3\n"
        self.assertEqual(cfg.section_bullets(text, "review"), [("a", "1"), ("b", "2")])
        self.assertEqual(cfg.section_lines(text, "review"), ["- A: 1", "- B: 2"])

    def test_a_fence_under_a_placeholder_bullet_drops_with_it(self):
        text = "## A\n- <domains, e.g.\n  billing>\n  ```\n  code\n  ```\n- real\n"
        self.assertEqual(cfg.section_lines(text, "a"), ["- real"])

    def test_both_readers_walk_fences_alike(self):
        """A fence indented four spaces outside a section is not a fence (CommonMark),
        for section_bullets and section_lines alike: one walker."""
        text = "# T\n    ```\n## A\n- Key: v\n## B\n- x\n"
        self.assertEqual(cfg.section_bullets(text, "a"), [("key", "v")])
        self.assertEqual(cfg.section_lines(text, "a"), ["- Key: v"])


class TestTitleBullets(unittest.TestCase):
    def test_stops_at_the_first_level_two_heading(self):
        text = "# Title\n\n- Inherit: none\n- Owner: `x`\n\n## Section\n- Inherit: other\n"
        self.assertEqual(cfg.title_bullets(text),
                         [("inherit", "none"), ("owner", "`x`")])

    def test_a_deeper_heading_also_ends_the_title_block(self):
        self.assertEqual(cfg.title_bullets("# T\n### Deep\n- Inherit: none\n"), [])

    def test_a_bare_key_line_counts(self):
        self.assertEqual(cfg.title_bullets("# T\n\nInherit: none\n"),
                         [("inherit", "none")])

    def test_comments_and_fenced_code_are_inert(self):
        text = ("# T\n<!-- - Inherit: none -->\n<!--\nInherit: none\n-->\n"
                "```\n- Inherit: none\n## not a heading\n```\n"
                "  ~~~\n  Inherit: none\n  ~~~\n- Mode: `x`\n## S\n")
        self.assertEqual(cfg.title_bullets(text), [("mode", "`x`")])

    def test_text_before_any_title_counts_too(self):
        self.assertEqual(cfg.title_bullets("- Inherit: none\n# T\n"),
                         [("inherit", "none")])

    def test_the_template_header_holds_no_inherit_line(self):
        """The header explains `Inherit: none`; it must not read as one."""
        text = TEMPLATE.read_text(encoding="utf-8")
        self.assertNotIn("inherit", [key for key, _ in cfg.title_bullets(text)])
        self.assertEqual(cfg.inherit_mode(text), "umbrella")

    def test_prose_and_quotes_are_not_bullets(self):
        text = "# T\n\n> Note: this is a quote\nSome prose, with: a colon later.\n"
        keys = [key for key, _ in cfg.title_bullets(text)]
        self.assertNotIn("inherit", keys)
        self.assertNotIn("> note", keys)


class TestInheritMode(unittest.TestCase):
    def test_none_forms(self):
        for line in ("Inherit: none", "- Inherit: none", "- Inherit: `none`",
                     "Inherit: `NONE`", "* inherit:   None  ", "INHERIT: none"):
            with self.subTest(line=line):
                self.assertEqual(cfg.inherit_mode(f"# Repo\n\n{line}\n\n## S\n"), "none")

    def test_the_first_word_of_the_value_decides(self):
        for value, mode in (("none — see the umbrella", "none"), ("`none`, for now", "none"),
                            ("None.", "none"), ("umbrella — the default", "umbrella"),
                            ("**none**", "none"), ("_none_", "none"),
                            ("*`none`*, for now", "none")):
            with self.subTest(value=value):
                self.assertEqual(cfg.inherit_mode(f"# Repo\nInherit: {value}\n"), mode)

    def test_everything_else_is_umbrella(self):
        for text in ("# Repo\n", "# Repo\n- Inherit: umbrella\n",
                     "# Repo\n- Inherit: <none | umbrella>\n",
                     "# Repo\n- Inherit: nonesuch\n",
                     "# Repo\n## Section\n- Inherit: none\n",
                     "# Repo\n<!-- Inherit: none -->\n", ""):
            with self.subTest(text=text):
                self.assertEqual(cfg.inherit_mode(text), "umbrella")


class TestSectionPresent(unittest.TestCase):
    def present(self, body):
        return cfg.section_present(f"# T\n## Code signals\n{body}## Next\n- X: `1`\n",
                                   "code signals")

    def test_a_real_value_makes_the_section_present(self):
        for body in ("- Window: `3`\n", "- Window: 3\n",
                     "- Window: `<n>`\n- Exclude: `a/`\n",
                     "- Exclude: `<globs>`, `a/`\n"):
            with self.subTest(body=body):
                self.assertTrue(self.present(body))

    def test_placeholders_only_or_no_bullets_is_absent(self):
        for body in ("", "Prose only.\n", "- Window: `<months>`\n",
                     "- Window: <months>\n- Fix pattern:\n",
                     "- Exclude: `<a>`, `<b>`\n", "<!-- - Window: `3` -->\n"):
            with self.subTest(body=body):
                self.assertFalse(self.present(body))

    def test_a_whole_value_placeholder_with_backticks_inside_is_absent(self):
        for value in (TEMPLATE_PRD_HOME, TEMPLATE_WORKLOG_HOME,
                      "<path of the inbox.\n  Default when absent: `docs/ledger.md`>"):
            with self.subTest(value=value):
                self.assertFalse(self.present(f"- Home: {value}\n"))

    def test_the_unfilled_template_has_no_section_present(self):
        text = TEMPLATE.read_text(encoding="utf-8")
        for section in ("knowledge base", "code tooling", "code signals"):
            with self.subTest(section=section):
                self.assertFalse(cfg.section_present(text, section))

    def test_an_empty_backticked_value_is_a_value(self):
        """`Ranking exclude: ``` turns the built-in list off: it is a real value."""
        self.assertTrue(self.present("- Ranking exclude: ``\n"))

    def test_a_missing_heading_is_absent(self):
        self.assertFalse(cfg.section_present("# T\n- Window: `3`\n", "code signals"))


class TestBulletValue(unittest.TestCase):
    def test_first_backticked_span_else_the_bare_value(self):
        self.assertEqual(cfg.bullet_value("`docs/ledger.md` (the ledger)"),
                         "docs/ledger.md")
        self.assertEqual(cfg.bullet_value("`a`, `b`"), "a")
        self.assertEqual(cfg.bullet_value("  docs/ledger.md  "), "docs/ledger.md")

    def test_a_placeholder_is_none(self):
        for value in ("`<path>`", "<path>", "", "   ", "``", TEMPLATE_PRD_HOME,
                      TEMPLATE_WORKLOG_HOME, "  " + TEMPLATE_PRD_HOME + "  "):
            with self.subTest(value=value):
                self.assertIsNone(cfg.bullet_value(value))


class TestIsPlaceholder(unittest.TestCase):
    def test_forms(self):
        self.assertTrue(cfg.is_placeholder(""))
        self.assertTrue(cfg.is_placeholder("  <x | y>  "))
        self.assertFalse(cfg.is_placeholder("x"))
        self.assertFalse(cfg.is_placeholder("<x> y"))

    def test_every_placeholder_case_is_a_placeholder(self):
        for value in PLACEHOLDER_CASES:
            with self.subTest(value=value):
                self.assertTrue(cfg.is_placeholder_value(value))
                self.assertTrue(cfg.is_placeholder(value))

    def test_every_real_value_case_is_not_a_placeholder(self):
        for value in REAL_VALUE_CASES:
            with self.subTest(value=value):
                self.assertFalse(cfg.is_placeholder_value(value))
        self.assertTrue(cfg.is_placeholder(""))  # empty is a placeholder for a bullet

    def test_the_template_yields_its_placeholder_lines(self):
        # The artifact homes and the forge are settings since #60 (ADR 0028): their
        # placeholder bullets left the template, and its prose bullets remain.
        values = template_placeholder_values()
        self.assertGreaterEqual(len(values), 20)
        self.assertNotIn(TEMPLATE_PRD_HOME, values)
        self.assertIn("<two or three real-shaped but neutral examples>", values)
        self.assertIn("<conventions the template itself doesn't capture>", values)

    def test_a_real_value_with_angle_brackets_makes_a_section_present(self):
        for value in ("`<type>/<issue-id>-<slug>`", "<type>: <summary>"):
            with self.subTest(value=value):
                self.assertTrue(cfg.section_present(f"## Branching\n- Pattern: {value}\n",
                                                    "branching"))
                self.assertIsNotNone(cfg.bullet_value(value))


class TestUserConfigPath(unittest.TestCase):
    def test_the_variable_names_the_directory(self):
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": "/cfg/dir"}):
            self.assertEqual(cfg.user_config_path(), Path("/cfg/dir") / "shipgate.md")

    def test_a_tilde_in_the_variable_expands(self):
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": "~/alt",
                                          "HOME": "/home/alice"}):
            self.assertEqual(cfg.user_config_path(),
                             Path("/home/alice") / "alt" / "shipgate.md")

    def test_unset_or_empty_falls_back_to_the_home_directory(self):
        for value in (None, ""):
            with self.subTest(value=value):
                env = {"HOME": "/home/alice"}
                if value is not None:
                    env["CLAUDE_CONFIG_DIR"] = value
                with mock.patch.dict(os.environ, env):
                    if value is None:
                        os.environ.pop("CLAUDE_CONFIG_DIR", None)
                    self.assertEqual(cfg.user_config_path(),
                                     Path("/home/alice") / ".claude" / "shipgate.md")

    def test_no_home_directory_is_none(self):
        with mock.patch.dict(os.environ, {}), \
                mock.patch.object(cfg.Path, "home", side_effect=RuntimeError("no home")):
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
            self.assertIsNone(cfg.user_config_path())


class LayersCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()

    def file(self, rel, text):
        path = self.tmp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path


class TestReadLayers(LayersCase):
    def test_reads_existing_files_in_order_and_appends_the_user_file(self):
        near = self.file("repo/sub/.claude/shipgate.md", "near")
        repo = self.tmp / "repo/.claude/shipgate.md"  # missing: skipped
        umbrella = self.file("u/.claude/shipgate.md", "umbrella")
        user = self.file("cfg/shipgate.md", "user")
        files = cfg.read_layers([(near, "project"), (repo, "project"),
                                 (umbrella, "umbrella")], user)
        self.assertEqual([(f.path, f.role, f.text) for f in files],
                         [(near, "project", "near"), (umbrella, "umbrella", "umbrella"),
                          (user, "user", "user")])

    def test_a_missing_user_file_or_none_adds_nothing(self):
        repo = self.file("repo/.claude/shipgate.md", "repo")
        for user in (None, self.tmp / "cfg" / "shipgate.md"):
            with self.subTest(user=user):
                files = cfg.read_layers([(repo, "project")], user)
                self.assertEqual([f.role for f in files], ["project"])

    def test_a_directory_in_place_of_a_file_is_skipped(self):
        (self.tmp / "repo/.claude/shipgate.md").mkdir(parents=True)
        self.assertEqual(cfg.read_layers(
            [(self.tmp / "repo/.claude/shipgate.md", "project")], None), [])

    def test_dedupe_by_resolved_path_keeps_the_first_occurrence(self):
        home = self.file("home/.claude/shipgate.md", "home")
        (self.tmp / "link").symlink_to(self.tmp / "home", target_is_directory=True)
        alias = self.tmp / "link" / ".claude" / "shipgate.md"
        files = cfg.read_layers([(home, "umbrella"), (alias, "umbrella")], home)
        self.assertEqual([(f.path, f.role) for f in files], [(home, "umbrella")])

    def test_inherit_none_in_the_nearest_project_file_drops_every_umbrella_file(self):
        repo = self.file("repo/.claude/shipgate.md", "# Repo\n\nInherit: none\n")
        mid = self.file("u/.claude/shipgate.md", "## Code signals\n- Window: `9`\n")
        far = self.file("v/.claude/shipgate.md", "## Code signals\n- Window: `8`\n")
        user = self.file("cfg/shipgate.md", "## Code signals\n- Window: `7`\n")
        files = cfg.read_layers([(repo, "project"), (mid, "umbrella"),
                                 (far, "umbrella")], user)
        self.assertEqual([f.role for f in files], ["project", "user"])

    def test_only_the_nearest_project_file_decides(self):
        near = self.file("repo/sub/.claude/shipgate.md", "# Sub\n")
        repo = self.file("repo/.claude/shipgate.md", "# Repo\n- Inherit: none\n")
        umbrella = self.file("u/.claude/shipgate.md", "# U\n")
        files = cfg.read_layers([(near, "project"), (repo, "project"),
                                 (umbrella, "umbrella")], None)
        self.assertEqual([f.role for f in files], ["project", "project", "umbrella"])

    def test_without_a_project_file_the_nearest_umbrella_file_decides(self):
        """It keeps itself and drops the farther umbrella files."""
        mid = self.file("u/.claude/shipgate.md", "# U\nInherit: none\n")
        far = self.file("v/.claude/shipgate.md", "# V\n")
        files = cfg.read_layers([(self.tmp / "repo/.claude/shipgate.md", "project"),
                                 (mid, "umbrella"), (far, "umbrella")], None)
        self.assertEqual([f.path for f in files], [mid])

    def test_inherit_none_drops_a_home_file_read_as_an_umbrella(self):
        """ADR 0018: when $HOME is a git work tree, ~/.claude/shipgate.md is first an
        umbrella candidate; the dedupe keeps that role, and Inherit: none drops it."""
        repo = self.file("home/repo/.claude/shipgate.md", "# Repo\nInherit: none\n")
        home = self.file("home/.claude/shipgate.md", "# Home\n")
        files = cfg.read_layers([(repo, "project"), (home, "umbrella")], home)
        self.assertEqual([f.path for f in files], [repo])


class TestSectionOwner(LayersCase):
    def test_the_first_file_with_the_section_present_owns_it(self):
        files = [cfg.ConfigFile(Path("a"), "project", "## Code signals\n- Window: `<n>`\n"),
                 cfg.ConfigFile(Path("b"), "umbrella", "## Code tooling\n- Code graph: off\n"),
                 cfg.ConfigFile(Path("c"), "user", "## Code signals\n- Window: `4`\n")]
        self.assertEqual(cfg.section_owner(files, "code signals").path, Path("c"))
        self.assertEqual(cfg.section_owner(files, "code tooling").path, Path("b"))
        self.assertIsNone(cfg.section_owner(files, "knowledge base"))
        self.assertIsNone(cfg.section_owner([], "code signals"))

    def test_a_present_predicate_replaces_the_general_rule(self):
        files = [cfg.ConfigFile(Path("a"), "project", "## Code signals\n- Window: 18\n"),
                 cfg.ConfigFile(Path("b"), "umbrella", "## Code signals\n- Window: `9`\n")]
        self.assertEqual(cfg.section_owner(files, "code signals").path, Path("a"))
        owner = cfg.section_owner(files, "code signals",
                                  lambda text: "`" in text)
        self.assertEqual(owner.path, Path("b"))


if __name__ == "__main__":
    unittest.main()
