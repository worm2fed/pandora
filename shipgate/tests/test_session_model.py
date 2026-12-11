"""The public-id rule (#142, ADR 0051 amendment, decision 2): `public_model_id` keeps the
core of a documented public model id and gives `other` for any other value, so a private
string never reaches the journal."""

from __future__ import annotations
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import sys
import unittest
from pathlib import Path
from unittest import mock

HOOKS = Path(__file__).resolve().parent.parent / "hooks"
sys.path.insert(0, str(HOOKS))

import _common  # noqa: E402
from test_journal import load_journal_module  # noqa: E402

PUBLIC = {
    "claude-opus-5-5": "claude-opus-5-5",
    "claude-fable-5-2": "claude-fable-5-2",
    "claude-haiku-4-5-20251001": "claude-haiku-4-5",
    "us.anthropic.claude-haiku-4-5-20251001-v1:0": "claude-haiku-4-5",
    "global.anthropic.claude-opus-5-5": "claude-opus-5-5",
    "anthropic.claude-sonnet-5": "claude-sonnet-5",
    "claude-haiku-4-5@20251001": "claude-haiku-4-5",
    "claude-sonnet-4-20250514": "claude-sonnet-4",
    "claude-opus-5-20990101": "claude-opus-5",
    "eu.anthropic.claude-sonnet-4-5-20250929-v1:0": "claude-sonnet-4-5",
    "apac.claude-opus-5": "claude-opus-5",
    "claude-opus-5-5[1m]": "claude-opus-5-5",
    "claude-opus-5-5-20990101[1m]": "claude-opus-5-5",
}

ARN = ("arn:aws:bedrock:us-east-1:123456789012:"
       "application-inference-profile/made-up-profile")
HOSTILE = [
    ARN,
    "my-gateway-alias",
    "claude-opus-5-5\n",
    "claude-opus-5-5\x00",
    "claude-opus-5-5\x1b",
    "x" * 10_000,
    "claude-opus-5-5" + "x" * 10_000,
    "claude-opus-5-5-" + "1" * 10_000,
    "acme-claude-opus-5-5",
    "claude-opus-5-5-acme",
    "claude-opus-5-5.acme",
    "us.us.anthropic.claude-opus-5-5",
    "anthropic.anthropic.claude-opus-5-5",
    "claude-gpt-5",
    "CLAUDE-OPUS-5-5",
    "claude-opus-5-5 ",
    " claude-opus-5-5",
    "claude-opus-5-5-123",
    "claude-opus-5-5-2025100",
    "claude-opus-5-5-v1:0:0",
    "claude-opus-٥",
    "",
    5,
    None,
    True,
    ["claude-opus-5-5"],
    {"id": "claude-opus-5-5"},
    b"claude-opus-5-5",
    "claude-opus-5-5[2m]",
    "claude-opus-5-5[1M]",
    "claude-opus-5-5[1m][1m]",
    "claude-opus-5-5[acme]",
    "claude-opus-5-5[1m]x",
    "claude-opus-5-5[1m]\n",
    "[1m]claude-opus-5-5",
]


class TestThePublicIdRule(unittest.TestCase):
    def test_the_families(self):
        self.assertEqual(_common.MODEL_FAMILIES, ("opus", "sonnet", "haiku", "fable"))
        self.assertEqual(_common.OTHER_MODEL, "other")
        self.assertEqual(_common.MAX_MODEL_ID_CHARS, 200)

    def test_each_documented_public_form_reduces_to_its_core_id(self):
        for value, core in PUBLIC.items():
            with self.subTest(value=value):
                self.assertEqual(_common.public_model_id(value), core)

    def test_every_other_value_is_other(self):
        for value in HOSTILE:
            with self.subTest(value=repr(value)[:80]):
                self.assertEqual(_common.public_model_id(value), "other")

    def test_a_public_id_at_the_length_bound(self):
        """A value past 200 characters is refused before the match is tried."""
        self.assertEqual(len(PUBLIC), len(set(PUBLIC)))
        self.assertEqual(_common.public_model_id("claude-opus-5-5"), "claude-opus-5-5")
        with mock.patch.object(_common, "MAX_MODEL_ID_CHARS", 14):
            self.assertEqual(_common.public_model_id("claude-opus-5-5"), "other")
        with mock.patch.object(_common, "MAX_MODEL_ID_CHARS", 15):
            self.assertEqual(_common.public_model_id("claude-opus-5-5"),
                             "claude-opus-5-5")

    def test_the_pattern_is_anchored_at_both_ends(self):
        self.assertTrue(_common.MODEL_ID_PATTERN.startswith(r"\A"))
        self.assertTrue(_common.MODEL_ID_PATTERN.endswith(r"\Z"))
        for family in _common.MODEL_FAMILIES:
            self.assertIn(family, _common.MODEL_ID_PATTERN)

    def test_the_regex_compiles_on_first_use(self):
        source = (HOOKS / "_common.py").read_text(encoding="utf-8")
        top_level = [text for text in source.splitlines()
                     if text.startswith(("import ", "from "))]
        self.assertNotIn("import re", top_level)


class TestTheJournalReexport(unittest.TestCase):
    def test_the_plugin_module_gives_the_same_result_on_every_value(self):
        plugin = load_journal_module()._package.plugin
        self.assertIs(plugin.public_model_id, plugin._hooks_common.public_model_id)
        for value in list(PUBLIC) + HOSTILE:
            with self.subTest(value=repr(value)[:80]):
                self.assertEqual(plugin.public_model_id(value),
                                 _common.public_model_id(value))


if __name__ == "__main__":
    unittest.main()
