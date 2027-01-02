"""Contract tests for the prose the model reads.

The "Writing for people" rule (ADR 0006) is one blockquote repeated verbatim in every skill
and agent that prescribes a report for a person, so the copies must stay identical and every
listed surface must carry one. The artifact-writing skills read the `writing_style` setting.

The config layering rule (ADR 0018) has two homes, the template's header and the README's
Configuration section; every skill that reads the config cites them with one shared callout.
That callout also says where a setting comes from (ADR 0028): the status brief's `settings:`
line or `journal.py config`, never `shipgate.md` (PRD SC-001).
`model-tiers` holds the built-in worker discipline, and `flow` holds the executive
contract that `clarify`, `design`, `setup` and the glossary cite.
"""

from __future__ import annotations
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import json
import os
import re
import unittest
from pathlib import Path

SHIPGATE = Path(__file__).resolve().parent.parent

SURFACES = [
    "agents/code-reviewer.md",
    "agents/code-explorer.md",
    "agents/code-architect.md",
    "skills/review/SKILL.md",
    "skills/verify/SKILL.md",
    "skills/structured-debug/SKILL.md",
    "skills/clarify/SKILL.md",
    "skills/design/SKILL.md",
    "skills/implement/SKILL.md",
    "skills/flow/SKILL.md",
    "skills/knowledge-base/SKILL.md",
    "skills/model-tiers/SKILL.md",
    "skills/retro/SKILL.md",
]

READERS = {
    "skills/clarify/SKILL.md": 1,
    "skills/design/SKILL.md": 2,
    "skills/implement/SKILL.md": 1,
    "skills/knowledge-base/SKILL.md": 2,
    "skills/review/SKILL.md": 1,
    "skills/structured-debug/SKILL.md": 1,
}
READ_STEM = "When the `writing_style` setting is `ste-80`, the Writing for people rule applies to"
READ_SENTENCE = re.compile(
    re.escape(READ_STEM)
    + r"[^\n]*(?:\n[^\n]+)*?When\s+it\s+is\s+`plain`,\s+the\s+default,\s+write\s+(?:it|them)\s+as\s+before\."
)
LEDGER_READERS = ("skills/implement/SKILL.md", "skills/review/SKILL.md", "skills/structured-debug/SKILL.md", "skills/knowledge-base/SKILL.md")

CALLOUT = re.compile(r"^> \*\*Writing for people\.\*\*.*?(?=\n(?!> ))", re.S | re.M)


def callouts(text: str) -> list[str]:
    return CALLOUT.findall(text)


class TestWritingForPeopleCallout(unittest.TestCase):
    def test_every_surface_carries_exactly_one_copy(self):
        for rel in SURFACES:
            with self.subTest(surface=rel):
                found = callouts((SHIPGATE / rel).read_text())
                self.assertEqual(len(found), 1, f"{rel}: {len(found)} copies of the callout")

    def test_all_copies_are_identical(self):
        copies = {rel: callouts((SHIPGATE / rel).read_text()) for rel in SURFACES}
        texts = {rel: c[0] for rel, c in copies.items() if c}
        reference_rel = SURFACES[0]
        reference = texts[reference_rel]
        for rel, text in texts.items():
            with self.subTest(surface=rel):
                self.assertEqual(text, reference, f"{rel} drifted from {reference_rel}")

    def test_the_rule_states_its_guard(self):
        text = callouts((SHIPGATE / SURFACES[0]).read_text())[0]
        self.assertIn("not fewer facts", text)
        for fact in ("file:line", "severity", "confidence", "failure", "exit code", "verdict"):
            self.assertIn(fact, text)

    def test_no_other_file_carries_a_copy(self):
        others = [p for p in SHIPGATE.rglob("*.md") if p.relative_to(SHIPGATE).as_posix() not in SURFACES]
        for p in others:
            if "evals/results" in p.as_posix() or p.parent.name == "prd":
                continue
            with self.subTest(file=p.relative_to(SHIPGATE).as_posix()):
                self.assertEqual(callouts(p.read_text()), [], "the callout belongs to the listed surfaces only")


class TestWritingStyleReaders(unittest.TestCase):
    def test_every_artifact_writing_skill_reads_the_key_and_states_the_default(self):
        for rel, count in READERS.items():
            with self.subTest(skill=rel):
                text = (SHIPGATE / rel).read_text()
                self.assertEqual(text.count(READ_STEM), count, f"{rel}: reading sentences")
                spans = [m.group(0) for m in READ_SENTENCE.finditer(text)]
                self.assertEqual(len(spans), count, f"{rel}: each sentence states the default in the same paragraph")
                if rel in LEDGER_READERS:
                    self.assertTrue(any("ledger" in s for s in spans), f"{rel}: names the ledger lines it writes")

    def test_model_tiers_passes_the_setting_to_workers(self):
        text = flat((SHIPGATE / "skills/model-tiers/SKILL.md").read_text())
        self.assertIn("Item 8 pastes this callout into the brief when the `writing_style` setting is `ste-80`", text)
        self.assertIn("give the `writing_style` setting: `plain` (the default) or `ste-80`", text)
        self.assertIn("`journal.py config writing_style`", text)


class TestWritingStyleSetting(unittest.TestCase):
    def test_the_schema_declares_the_setting_with_its_default(self):
        prop = json.loads((SHIPGATE / "settings.schema.json").read_text())["properties"]["writing_style"]
        self.assertEqual(prop["enum"], ["plain", "ste-80"])
        self.assertEqual(prop["default"], "plain")

    def test_the_template_has_no_writing_style_section(self):
        text = (SHIPGATE / "config-template.md").read_text()
        self.assertNotIn("## Writing style", text)
        self.assertNotIn("- Docs:", text)

    def test_readme_settings_table_lists_the_setting(self):
        text = section((SHIPGATE / "README.md").read_text(), "## Configuration")
        self.assertRegex(text, re.compile(r"^\| `writing_style` \| `plain`, `ste-80` \| `plain` \|", re.M),
                         "README settings table row")


CONFIG_CALLOUT = (
    "> **Config:** Read each setting from the `settings:` line of the status brief. For a key that\n"
    "> line does not show, or with no brief, run\n"
    "> `python3 \"${CLAUDE_PLUGIN_ROOT}/scripts/journal.py\" config <key>`. Exit 2 from it means a\n"
    "> settings file holds a bad value: show its message and stop. With no `python3`, read\n"
    "> `.claude/shipgate.json`, then `$CLAUDE_CONFIG_DIR/shipgate.settings.json` (else\n"
    "> `~/.claude/shipgate.settings.json`); the first file that sets a key wins. Behaviour in words\n"
    "> comes from `.claude/shipgate.md` (the repo's, then the umbrella's) and the user file\n"
    "> `$CLAUDE_CONFIG_DIR/shipgate.md` (else `~/.claude/shipgate.md`). They layer per section by\n"
    "> the rule in `config-template.md`'s header and the README's Configuration section; read them\n"
    "> first if present."
)
CONFIG_READERS = (
    "commands/shipgate.md",
    "skills/clarify/SKILL.md",
    "skills/design/SKILL.md",
    "skills/flow/SKILL.md",
    "skills/implement/SKILL.md",
    "skills/knowledge-base/SKILL.md",
    "skills/model-tiers/SKILL.md",
    "skills/review/SKILL.md",
    "skills/route-and-map/SKILL.md",
    "skills/structured-debug/SKILL.md",
    "skills/workspace/SKILL.md",
)
OLD_CONFIG_CALLOUTS = (
    "**Project config:**",
    "> **Config:** `.claude/shipgate.md` (the repo's, then the umbrella's) and the user file",
)
BLOCKQUOTE = re.compile(r"^> .*?(?=\n(?!>)|\Z)", re.S | re.M)
DISCIPLINE_LEAD = "> **Built-in worker discipline.**"
USUALLY_PERSONAL = "<!-- Usually personal: belongs in the user file. -->"


def blockquotes(text: str, lead: str) -> list[str]:
    return [b for b in BLOCKQUOTE.findall(text) if b.startswith(lead)]


def flat(text: str) -> str:
    """Whitespace-collapsed text with blockquote markers removed, so a wrapped phrase matches."""
    return " ".join(re.sub(r"^>\s?", "", text, flags=re.M).split())


def section(text: str, heading: str) -> str:
    """The body under `heading` up to the next heading of the same or a higher level."""
    level = len(heading) - len(heading.lstrip("#"))
    start = text.index(heading + "\n") + len(heading) + 1
    nxt = re.compile(r"^#{1,%d} " % level, re.M).search(text, start)
    return text[start : nxt.start() if nxt else len(text)]


def paragraph(text: str, lead: str) -> str:
    start = text.index(lead)
    end = text.find("\n\n", start)
    return text[start : end if end != -1 else len(text)]


# ADR 0041: the reference files a skill's text moved into, read together with its `SKILL.md`.
SKILL_REFERENCES = {
    "setup": ("references/update-mode.md",),
    "review": ("references/record.md",),
    "structured-debug": ("references/record.md",),
}
REVIEW_RECORD = "skills/review/" + SKILL_REFERENCES["review"][0]
REVIEW_PUBLISH = "skills/review/references/publish.md"
GO_HEADING = "### The user's go (commit and publish)"
MR_HEADING = "## Opening the MR/PR (on the user's publish go)"


def skill_text(skill: str) -> str:
    """The skill and its declared reference files; a declared file that is missing raises."""
    base = SHIPGATE / "skills" / skill
    return "\n\n".join((base / rel).read_text() for rel in ("SKILL.md",) + SKILL_REFERENCES.get(skill, ()))


def setup_text() -> str:
    """`setup` with its update mode, which ADR 0041 moved into `references/update-mode.md`."""
    return skill_text("setup")


def review_go() -> str:
    return flat(section((SHIPGATE / REVIEW_RECORD).read_text(), GO_HEADING))


def review_mr() -> str:
    return flat(section((SHIPGATE / REVIEW_PUBLISH).read_text(), MR_HEADING))


def template_header(text: str) -> str:
    return text.split("\n---\n", 1)[0]


class TestConfigCallout(unittest.TestCase):
    def test_every_config_reader_carries_exactly_one_callout(self):
        for rel in CONFIG_READERS:
            with self.subTest(surface=rel):
                found = blockquotes((SHIPGATE / rel).read_text(), "> **Config:**")
                self.assertEqual(len(found), 1, f"{rel}: {len(found)} config callouts")
                self.assertTrue(found[0].startswith(CONFIG_CALLOUT), f"{rel}: the callout drifted")

    def test_no_file_keeps_the_old_callout_and_no_other_file_carries_the_new_one(self):
        for p in SHIPGATE.rglob("*.md"):
            rel = p.relative_to(SHIPGATE).as_posix()
            if "evals/results" in rel or rel.startswith("docs/prd/"):
                continue
            text = p.read_text()
            with self.subTest(file=rel):
                for old in OLD_CONFIG_CALLOUTS:
                    self.assertFalse(old in text, f"an old config callout: {old}")
                if rel not in CONFIG_READERS:
                    self.assertEqual(blockquotes(text, "> **Config:**"), [], "the callout belongs to the config readers")

    def test_the_rule_has_two_homes_that_state_it(self):
        header = flat(template_header((SHIPGATE / "config-template.md").read_text()))
        readme = flat(section((SHIPGATE / "README.md").read_text(), "## Configuration"))
        for name, text in (("config-template.md header", header), ("README Configuration", readme)):
            with self.subTest(home=name):
                self.assertIn("Inherit: none", text)
                self.assertIn("per section", text)
                self.assertIn("$CLAUDE_CONFIG_DIR/shipgate.md", text)
                self.assertIn("~/.claude/shipgate.md", text)
                self.assertIn("1. the repo's `.claude/shipgate.md` files, from the working directory up to the repo root;", text)

    def test_setup_and_the_readme_say_a_mixed_block_stays(self):
        readme = flat(section((SHIPGATE / "README.md").read_text(), "## Configuration"))
        setup = flat(setup_text())
        for name, text in (("README Configuration", readme), ("setup", setup)):
            with self.subTest(surface=name):
                self.assertTrue("`mixed`" in text, f"{name}: names the mixed report")
                self.assertTrue("every sentence in it is boilerplate it knows" in text, f"{name}: states the rule")
                self.assertFalse("goes with the paragraph" in text, f"{name}: the overruled limit is gone")
        self.assertTrue("Extra escalations" in setup and "mixed `Executive contract` bullet" in setup)

    def test_the_template_marks_the_usually_personal_sections(self):
        text = (SHIPGATE / "config-template.md").read_text()
        for heading in ("## Code tooling", "## Autonomy"):
            with self.subTest(section=heading):
                self.assertIn(USUALLY_PERSONAL, section(text, heading))
        self.assertEqual(text.count(USUALLY_PERSONAL), 2)

    def test_the_callout_tells_a_setting_from_the_config(self):
        text = flat(CONFIG_CALLOUT)
        for phrase in ("`settings:` line of the status brief", "config <key>`", "Exit 2",
                       "show its message and stop", "With no `python3`",
                       "$CLAUDE_CONFIG_DIR/shipgate.settings.json", "the first file that sets a key wins",
                       "Behaviour in words comes from `.claude/shipgate.md`"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)


class TestBuiltInWorkerDiscipline(unittest.TestCase):
    def test_model_tiers_holds_the_block_with_its_eight_rules(self):
        found = blockquotes((SHIPGATE / "skills/model-tiers/SKILL.md").read_text(), DISCIPLINE_LEAD)
        self.assertEqual(len(found), 1, "one discipline block")
        numbers = re.findall(r"^> (\d+)\. ", found[0], re.M)
        self.assertEqual(numbers, [str(n) for n in range(1, 9)])
        text = flat(found[0])
        for phrase in ("git add", "git stash", "--no-verify", "--fix", "spend or time limit", "Decisions go to the worklog", "evidence"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_the_brief_pastes_it_before_the_config_guardrails(self):
        text = flat((SHIPGATE / "skills/model-tiers/SKILL.md").read_text())
        self.assertIn("the built-in worker discipline above, then the config's Worker guardrails section, word for word", text)

    def test_no_other_file_carries_the_block(self):
        for p in SHIPGATE.rglob("*.md"):
            rel = p.relative_to(SHIPGATE).as_posix()
            if rel == "skills/model-tiers/SKILL.md" or "evals/results" in rel or rel.startswith("docs/prd/"):
                continue
            with self.subTest(file=rel):
                self.assertEqual(blockquotes(p.read_text(), DISCIPLINE_LEAD), [])


class TestExecutiveContract(unittest.TestCase):
    CITE = "`flow`'s executive contract"

    def test_flow_owns_the_contract(self):
        body = flat(section((SHIPGATE / "skills/flow/SKILL.md").read_text(), "## The executive contract"))
        for phrase in ("one-way door", "scope", "Security-sensitive", "50/50", "Extra escalations",
                       "Assumptions (executive)", "gate-decision", "raised_by: orchestrator"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, body)

    def test_clarify_and_design_cite_flow_instead_of_listing_the_cases(self):
        parts = {
            "clarify": section((SHIPGATE / "skills/clarify/SKILL.md").read_text(), "### Executive mode (the `autonomy` setting is `executive`)"),
            "design": paragraph((SHIPGATE / "skills/design/SKILL.md").read_text(), "**Executive mode**"),
        }
        for name, body in parts.items():
            with self.subTest(skill=name):
                text = flat(body)
                self.assertIn(self.CITE, text)
                self.assertNotIn("one-way door", text)
                self.assertNotIn("50/50", text)

    def test_setup_and_the_glossary_cite_flow(self):
        setup = flat(setup_text())
        self.assertTrue(self.CITE in setup, "setup cites flow's executive contract")
        self.assertFalse("one-way door" in setup, "setup does not restate the escalation list")
        row = next(l for l in (SHIPGATE / "docs/glossary.md").read_text().splitlines() if l.startswith("| **escalation contract**"))
        self.assertIn("`flow`", row)
        self.assertIn("Extra escalations", row)
        self.assertNotIn("one-way door", row)

    def test_the_glossary_defines_both_terms_and_points_at_flow(self):
        rows = {l.split("|")[1].strip(): l for l in (SHIPGATE / "docs/glossary.md").read_text().splitlines()
                if l.startswith("| **")}
        for term in ("**executive contract**", "**escalation contract**"):
            with self.subTest(term=term):
                self.assertIn(term, rows)
                self.assertIn("`flow`", rows[term])
                self.assertIn("**The executive contract**", rows[term])

    def test_template_autonomy_is_extra_escalations_only(self):
        body = section((SHIPGATE / "config-template.md").read_text(), "## Autonomy")
        bullets = re.findall(r"^- ([^:]+):", body, re.M)
        self.assertEqual(bullets, ["Extra escalations"])
        self.assertIn("`autonomy` setting", body)
        self.assertNotIn("Executive contract", body)
        self.assertIn("`flow`", body)

    def test_a_phase_start_asks_by_mode_and_never_in_prose(self):
        """#105: in `executive` mode a phase start asks only a case of the contract; in `ask`
        mode the question before a heavier phase goes through `AskUserQuestion`."""
        text = (SHIPGATE / "skills/flow/SKILL.md").read_text()
        body = flat(paragraph(text, "Propose the next phase in one line, then proceed."))
        for phrase in ("In `executive` mode, a phase start asks nothing unless the executive contract escalates it.",
                       "In `ask` mode, ask before a heavier phase with `AskUserQuestion`, never in prose."):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, body)
        self.assertFalse("proceed once the user confirms" in flat(text), "the old prose confirmation is gone")


class TestHandoffText(unittest.TestCase):
    """#23 / ADR 0021: the skills print the handoff brief and recommend a fresh session
    (FR-011 to FR-013)."""

    COMMAND = 'journal.py" handoff --stream'

    def test_design_prints_the_brief_once_the_design_lands(self):
        body = flat(section((SHIPGATE / "skills/design/SKILL.md").read_text(),
                            "## Step 5 — Hand off to a fresh session"))
        self.assertIn(self.COMMAND, body)
        self.assertIn("`design-committed`", body)
        self.assertIn("`/clear`, then `/shipgate`", body)

    def test_review_prints_it_before_a_fix_round(self):
        body = flat(paragraph((SHIPGATE / "skills/review/SKILL.md").read_text(),
                              "**Before a fix round, offer a fresh session.**"))
        self.assertIn(self.COMMAND, body)
        self.assertIn("`not-ready`", body)
        self.assertIn("`/clear`, then `/shipgate`", body)

    def test_flow_routes_a_fresh_session_from_the_brief(self):
        body = flat(paragraph((SHIPGATE / "skills/flow/SKILL.md").read_text(),
                              "**A fresh session past design starts from the handoff "
                              "brief.**"))
        self.assertIn(self.COMMAND, body)

    def test_45_flow_records_the_lead_that_a_brief_names(self):
        """#45: a teammate records its lead in the journal, so `handoff` keeps the target
        after a `/clear`."""
        body = flat(section((SHIPGATE / "skills/flow/SKILL.md").read_text(),
                            "## Always-on disciplines"))
        for phrase in ("a lead's brief started", "`flow-started`'s `report_to`",
                       "the command the brief gives to reach it",
                       "a `deviation` with `kind: report-to` and `report_to`", "`report to`"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, body)


# PRD SC-001: no skill, agent or command reads a moved setting from the config. Each pattern
# is a form the text used before ADR 0028 moved the value into the settings files.
MOVED_SETTING_READS = (
    ("Autonomy `Mode` bullet", re.compile(r"\bMode:\s*`?(?:ask|executive)\b")),
    ("the Autonomy section as the mode", re.compile(r"config(?:'s)? \**Autonomy\**(?: section)?\s*(?::|says|declares)")),
    ("an Orchestration line", re.compile(r"\b(?:review|explore):\s*`?workflow\b")),
    ("the Orchestration section", re.compile(r"\*\*Orchestration\*\* section")),
    ("a Writing style `Docs` bullet", re.compile(r"\bDocs:\s*`?(?:plain|ste-80)\b")),
    ("the Writing style section", re.compile(r"\*\*Writing style\*\* section")),
    ("a `Code graph` bullet", re.compile(r"\bCode graph:")),
    ("the Code signals section", re.compile(r"## Code signals|\*\*Code signals\*\* section|\bWindow:\s")),
    ("the Journal section", re.compile(r"## Journal\b|declares a \*\*Journal\*\*|\bJournal section\b|\bno Journal\b")),
    ("a `Handoff` bullet", re.compile(r"\bHandoff:")),
    ("an artifact home bullet", re.compile(r"\b(?:PRD|ADR|Worklog) home:|configured (?:PRD|ADR|worklog) home")),
    ("a `Ledger` bullet", re.compile(r"\bLedger:|config-declared|the path the config declares|the one the config declares")),
    ("a `Forge` bullet", re.compile(r"\bForge:\s|config declares a forge")),
    # `sidecar.version`: the key of `doctor --json` that still bears the old name.
    ("the sidecar", re.compile(r"\bsidecar\b(?!\.)")),
)
MOVED_SETTING_SKIP: tuple = ()

JOURNALED_TEST = ("the status brief is present, or `.claude/shipgate.json` exists and "
                  "`journal.py config db` prints a `db` that is not null")
JOURNALED_READERS = {
    "commands/shipgate.md": 1,
    "skills/clarify/SKILL.md": 2,
    "skills/design/SKILL.md": 1,
    "skills/flow/SKILL.md": 1,
    "skills/implement/SKILL.md": 1,
    "skills/knowledge-base/SKILL.md": 1,
    "skills/review/SKILL.md": 1,
    REVIEW_RECORD: 1,
    "skills/route-and-map/SKILL.md": 1,
    "skills/structured-debug/SKILL.md": 1,
    "skills/verify/SKILL.md": 1,
    "skills/workspace/SKILL.md": 1,
}


def model_surfaces():
    files = sorted(SHIPGATE.glob("skills/**/*.md")) + sorted(SHIPGATE.glob("agents/*.md")) \
        + sorted(SHIPGATE.glob("commands/*.md"))
    return [p for p in files if not p.relative_to(SHIPGATE).as_posix().startswith(MOVED_SETTING_SKIP)]


def schema_leaves():
    """Each leaf key of the settings schema, dotted, with its property."""
    props = json.loads((SHIPGATE / "settings.schema.json").read_text())["properties"]
    for key, prop in props.items():
        if prop.get("type") == "object" and "properties" in prop:
            for leaf, sub in prop["properties"].items():
                yield f"{key}.{leaf}", sub, prop["x-scope"]
        else:
            yield key, prop, prop["x-scope"]


class TestSettingsAreNotReadFromTheConfig(unittest.TestCase):
    def test_no_model_surface_reads_a_moved_setting_from_the_config(self):
        surfaces = model_surfaces()
        self.assertGreater(len(surfaces), 15)
        for p in surfaces:
            rel = p.relative_to(SHIPGATE).as_posix()
            text = flat(p.read_text())
            for name, pattern in MOVED_SETTING_READS:
                with self.subTest(file=rel, form=name):
                    self.assertIsNone(pattern.search(text), f"{rel}: reads {name}")

    def test_every_journaled_test_reads_the_brief_or_the_db_setting(self):
        for rel, count in JOURNALED_READERS.items():
            with self.subTest(file=rel):
                self.assertEqual(flat((SHIPGATE / rel).read_text()).count(JOURNALED_TEST), count)

    def test_the_template_holds_no_setting(self):
        text = (SHIPGATE / "config-template.md").read_text()
        for heading in ("## Journal", "## Orchestration", "## Writing style", "## Code signals", "## Session"):
            with self.subTest(heading=heading):
                self.assertNotRegex(text, re.compile("^" + re.escape(heading) + "$", re.M))
        for key in ("Database", "Mode", "review", "explore", "Docs", "Code graph", "Window",
                    "Handoff", "Forge", "Ledger", "PRD home", "ADR home", "Worklog home"):
            with self.subTest(bullet=key):
                self.assertNotRegex(text, re.compile(r"^- " + re.escape(key) + ":", re.M))
        header = flat(template_header(text))
        for phrase in ("`.claude/shipgate.json`", "$CLAUDE_CONFIG_DIR/shipgate.settings.json",
                       "`journal.py config`", "behaviour in words"):
            with self.subTest(header=phrase):
                self.assertIn(phrase, header)

    def test_the_template_keeps_the_prose_bullets(self):
        text = (SHIPGATE / "config-template.md").read_text()
        for heading, keys in (("## Knowledge base", ["Stores", "Page conventions", "Store-specific skills", "Promotion targets"]),
                              ("## Code tooling", ["Library docs", "Code navigation"]),
                              ("## Forge & tracker", ["Issue tracker", "MR/PR template", "Issue-link form",
                                                      "Title/body rules", "Acceptance criteria source", "Bug provenance"])):
            with self.subTest(section=heading):
                self.assertEqual(re.findall(r"^- ([^:<]+):", section(text, heading), re.M), keys)

    def test_the_readme_lists_every_setting_with_its_default_and_scope(self):
        body = section((SHIPGATE / "README.md").read_text(), "## Configuration")
        rows = {m.group(1): m.group(0) for m in re.finditer(r"^\| `([a-z_.]+)` \|.*$", body, re.M)}
        for key, prop, scope in schema_leaves():
            with self.subTest(key=key):
                self.assertIn(key, rows)
                self.assertTrue(rows[key].rstrip().endswith(f"| {scope} |"), rows[key])

    def test_the_readme_states_the_layers_the_scope_and_the_command(self):
        body = flat(section((SHIPGATE / "README.md").read_text(), "## Configuration"))
        for phrase in ("$CLAUDE_CONFIG_DIR/shipgate.settings.json", "~/.claude/shipgate.settings.json",
                       "journal.py config [KEY ...] [--json]", "legacy line", "/shipgate:setup",
                       "settings file"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, body)
        self.assertNotIn("sidecar", body)

    def test_the_glossary_defines_the_settings_terms(self):
        rows = {l.split("|")[1].strip(): l for l in (SHIPGATE / "docs/glossary.md").read_text().splitlines()
                if l.startswith("| **")}
        for term in ("**setting**", "**settings file**", "**legacy line**", "**grace date**"):
            with self.subTest(term=term):
                self.assertIn(term, rows)
        for term in ("**sidecar**", "**switch**"):
            with self.subTest(dropped=term):
                self.assertNotIn(term, rows)


class TestClarifyConfirmBatch(unittest.TestCase):
    """#24, ADR 0029 (SC-005): the sentences the confirm batch rests on. What `off` does
    has no code path, so these pins are its test."""

    END_TAGS = ("[kept by the user]", "[changed by the user, was: ", "[unconfirmed]")

    @classmethod
    def setUpClass(cls):
        cls.clarify = flat((SHIPGATE / "skills/clarify/SKILL.md").read_text())
        cls.executive = flat(section((SHIPGATE / "skills/clarify/SKILL.md").read_text(),
                                     "### Executive mode (the `autonomy` setting is `executive`)"))

    def test_clarify_reads_the_setting_and_says_what_off_does(self):
        for phrase in ('journal.py" config clarify_confirm', "`risky`", "`off`"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.executive)
        off = self.executive[self.executive.index("`off`"):]
        self.assertRegex(off, r"no (confirm )?dialog")
        self.assertIn("escalations still go to the user", off)
        self.assertRegex(off, r"phase summary lists the risky lines first")

    def test_the_batch_is_one_dialog_of_at_most_4(self):
        self.assertRegex(self.executive, r"at most 4")
        # Escalations take dialog slots first; the script caps the rest.
        self.assertIn("--cap <n>", self.executive)
        self.assertIn("overflow", self.executive)
        self.assertIn("AskUserQuestion", self.executive)
        self.assertIn("Keep", self.executive)

    def test_clarify_computes_the_batch_with_the_parser(self):
        self.assertIn('journal.py" assumptions', self.executive)
        self.assertIn("--risky", self.executive)
        # A PRD the script cannot read (a home outside the repo): the same rule by hand.
        self.assertRegex(self.executive, r"cannot read")

    def test_lines_carry_a_class_and_a_source_or_say_none_was_found(self):
        for phrase in ("`domain`", "`data`", "`behaviour`", "`technical`", "no source found"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.clarify)

    def test_the_three_end_tags(self):
        for tag in self.END_TAGS:
            with self.subTest(tag=tag):
                self.assertIn(tag, self.executive)

    def test_a_lead_gets_the_batch_in_one_message(self):
        self.assertIn("report_to", self.executive)

    def test_the_lead_message_and_the_printed_batch_give_an_alternative(self):
        # 0.34.1: the PR-tree run of case 76 printed items with no alternative. Off the
        # dialog, each item still states the answer taken, its source and an alternative.
        para = self.executive[self.executive.index("A stream with a lead"):]
        para = para[:para.index("With `off`")]
        self.assertIn("each item states the answer taken, its source and at least one real "
                      "alternative", para)

    def test_a_confirm_item_is_not_a_marker(self):
        self.assertRegex(self.executive,
                         r"confirm item is not a `\[NEEDS CLARIFICATION\]` marker")

    def test_the_unfamiliar_area_runs_the_blindspot_pass(self):
        self.assertIn("`unfamiliar`", self.clarify)
        # 0.34.1 (review R1-7): a point a linked document answers is a sourced line.
        area = self.clarify[self.clarify.index("**Unfamiliar area.**"):]
        area = area[:area.index("**UI.**")]
        # Round 2 (R2-1): the boundary is named; the exception line above stays as it is.
        self.assertIn("A point that a document the request or the issue links answers is no "
                      "blindspot candidate, even when the area's files also state it: it is a "
                      "sourced line.", area)
        self.assertIn("blindspot", self.clarify)
        self.assertIn("--format=%s", self.clarify)  # subjects only, never the authors

    def test_a_named_reference_is_a_sourced_line_not_a_candidate(self):
        # The user's rule (#24, after review round 2): a UI reference candidate exists only
        # when the request names none; a named reference opens no dialog.
        ui = self.clarify[self.clarify.index("**UI.**"):]
        ui = ui[:ui.index("## Step 2")]
        # The user's scope answer (round 4): the request OR the issue names it.
        self.assertIn("the request or the issue names no reference", ui)
        self.assertIn("When the request or the issue names the reference", ui)
        self.assertIn("no candidate", ui)
        self.assertIn("[source: the request]", ui)
        self.assertIn("[source: issue #<n>]", ui)  # round 4, R4-4

    def test_clarify_reads_section_and_keeps_blindspots_in_the_list(self):
        # Round 4: a wrong or hidden heading must not skip the dialog silently (R3-2),
        # and a sourced blindspot candidate stays in the list (R3-3).
        # R4-2: only a false `section` means a wrong heading; a correct batch can be empty.
        self.assertIn("When `section` is false, the heading is wrong or hidden", self.executive)
        self.assertNotIn("0 items", self.executive)
        evidence = self.clarify[self.clarify.index("**Evidence first.**"):]
        evidence = evidence[:evidence.index("**Unfamiliar area.**")]
        self.assertIn("A blindspot candidate is the exception", evidence)
        self.assertIn("tagged `[blindspot]`", evidence)  # R4-6

    def test_the_section_holds_only_assumption_lines(self):
        # Round 5 (R5-1, R5-4): the strict section, said where the model writes the lines.
        self.assertIn("the section holds only assumption lines", self.executive)
        self.assertIn("[blindspot]` or `[reference]` after the class", self.executive)
        step3 = flat(section((SHIPGATE / "skills/clarify/SKILL.md").read_text(),
                             "## Step 3 — Write the PRD"))
        self.assertIn("In `ask` mode, leave out its \"Assumptions (executive)\" section", step3)

    def test_the_prd_and_the_adr_name_the_request_or_the_issue(self):
        # R4-3 and R4-5: the UI rule's scope is the request or the issue, everywhere.
        for path in ("docs/prd/clarify-unknowns.md",
                     "docs/adr/0029-clarify-confirms-its-risky-assumptions-in-one-batch.md"):
            with self.subTest(path=path):
                text = flat((SHIPGATE / path).read_text())
                self.assertNotIn("the request names no reference", text)
                self.assertIn("the request or the issue names no reference", text)

    def test_evidence_first_replaces_recall_before_asking(self):
        self.assertNotIn("Recall before asking", self.clarify)
        self.assertIn("Evidence first", self.clarify)
        self.assertIn("--comments", self.clarify)

    def test_the_template_shows_the_tagged_line(self):
        # The end tags are pinned in the skill (test_the_three_end_tags); round 5 moved the
        # template's explanation there, so the section holds the placeholder alone.
        body = flat(section((SHIPGATE / "skills/clarify/references/prd-template.md").read_text(),
                            "## Assumptions (executive)"))
        self.assertRegex(body, r"- \[<class>\] \[source: <ref>\] <question> → <answer>")

    def test_the_contract_names_the_batch_and_the_setting(self):
        body = flat(section((SHIPGATE / "skills/flow/SKILL.md").read_text(),
                            "## The executive contract"))
        bullet = body[body.index("Clarify answers go"):body.index("Design choices go")]
        self.assertIn("one dialog", bullet)
        self.assertIn("`clarify_confirm`", bullet)

    def test_route_and_map_keeps_the_own_share_for_clarify(self):
        text = (SHIPGATE / "skills/route-and-map/SKILL.md").read_text()
        self.assertIn("`unfamiliar`", flat(text))
        block = section(text, "### Risk signals")
        self.assertIn("Unfamiliar to you:", block)
        self.assertIn("Own share unknown", block)

    def test_the_glossary_defines_the_two_terms(self):
        rows = {l.split("|")[1].strip(): l for l in (SHIPGATE / "docs/glossary.md").read_text().splitlines()
                if l.startswith("| **")}
        for term in ("**confirm batch**", "**own share**"):
            with self.subTest(term=term):
                self.assertIn(term, rows)
        self.assertIn("ADR 0029", rows["**confirm batch**"])


class TestDispositionKeyPins(unittest.TestCase):
    """#109: two findings at one location share one disposition key (the journal and the
    HUD read `<path>:<line|?>` only), so `record.md` says which state the key records."""

    def test_two_findings_at_one_location_keep_the_open_state(self):
        text = flat((SHIPGATE / REVIEW_RECORD).read_text())
        self.assertIn("Two findings at one location share one key: record the state that "
                      "comes first in the order `fixing`, `deferred`, `rejected`, `fixed`, "
                      "and name the other finding and its state in the worklog.", text)


class TestVerdictRoundPins(unittest.TestCase):
    """#117, FR-009: the verdict recipe names the review round the verdict closes, and
    `digest` prints it."""

    def test_both_verdict_examples_carry_a_round(self):
        text = (SHIPGATE / REVIEW_RECORD).read_text()
        self.assertIn('--data \'{"verdict":"ready","round":1,"findings":', text)
        self.assertIn('{"type":"review-verdict","data":{"verdict":"not-ready","round":1,'
                      '"findings":', text)

    def test_one_sentence_says_what_the_round_is(self):
        text = flat((SHIPGATE / REVIEW_RECORD).read_text())
        self.assertIn("`round` is the review round the verdict closes: 1 for the first round, "
                      "as in `review-disposition`.", text)
        self.assertIn("`digest` prints the newest verdict's `round` in its header; a verdict "
                      "without one shows no round.", text)


class TestReviewGoPins(unittest.TestCase):
    """#25 T002: the review text the digest change edits around. Steps 1 to 4 of the
    user's go and the MR/PR body bullets keep their substance through the edit."""

    @classmethod
    def setUpClass(cls):
        # ADR 0041: the go moved to `references/record.md`, the MR/PR to `references/publish.md`.
        cls.go = review_go()
        cls.mr = review_mr()

    def test_step_1_records_the_go_request_first(self):
        self.assertIn("1. **Record the go request** on the stream whose work the user "
                      "approves, then ask:", self.go)
        self.assertIn("--type go-requested", self.go)

    def test_step_2_asks_with_the_gate_as_header_and_first_option(self):
        self.assertIn("2. **Ask with `AskUserQuestion`.** The header is the gate: `Commit` "
                      "or `Publish`. The first option is the gate word: `Commit` or "
                      "`Publish`. For several streams, ask one multi-select question whose "
                      "option labels are the stream names, and record one go request per "
                      "stream first.", self.go)

    def test_step_3_the_recorder_records_the_answer(self):
        self.assertIn("3. **The recorder records the answer.**", self.go)
        self.assertIn("You record nothing.", self.go)

    def test_step_4_any_other_reply_gets_one_confirming_question(self):
        self.assertIn("4. **Any other reply gets one confirming question.**", self.go)
        self.assertIn("Every new question needs a new go request.", self.go)

    def test_the_body_bullets_stay(self):
        self.assertRegex(self.mr, r"- \*\*Summary\*\* ← ")
        self.assertIn("- **Trade-offs / risks** ← the impact map", self.mr)
        self.assertIn("- **Verification** ← the `verify`-gate evidence.", self.mr)


class TestPublishDigestText(unittest.TestCase):
    """#25, ADR 0030 (SC-004): the review writes the What changed section, prints the
    digest with a ready verdict and as a message right before the publish question."""

    COMMAND = 'journal.py" digest --stream'

    @classmethod
    def setUpClass(cls):
        cls.text = (SHIPGATE / "skills/review/SKILL.md").read_text()
        cls.step6 = section(cls.text, "## Step 6 — Verify, then verdict")
        cls.record = (SHIPGATE / REVIEW_RECORD).read_text()
        cls.go = review_go()

    def test_a_the_review_writes_the_what_changed_section(self):
        body = flat(paragraph(self.step6, "**Before a ready verdict, write what changed.**"))
        self.assertIn("`## What changed`", body)
        self.assertIn("1 to 5 list items, one line each", body)
        self.assertIn("After a fix round that changes what the change does, rewrite the "
                      "section.", body)
        self.assertIn("`journal.py digest` accepts only this form", body)

    def test_b_the_digest_prints_with_a_ready_verdict(self):
        body = flat(paragraph(self.step6,
                              "**Journaled: show the digest with a ready verdict.**"))
        self.assertIn(self.COMMAND + " <branch>", body)
        self.assertIn("under the verdict", body)
        self.assertIn("`<file>:<line>`", body)
        self.assertIn("Print the output as its own message, not inside a code block, so its "
                      "table renders.", body)

    def test_c_the_digest_is_a_message_right_before_the_publish_question(self):
        """The user's decision after the first dialog (ADR 0030, amendment): a chat
        message reads better than an option preview, so the preview is gone."""
        self.assertIn("run the digest of each stream you ask about just before you ask, and "
                      "print its output, as printed, as a message right before the question.",
                      self.go)
        self.assertIn("When the ready verdict comes right before the question, the digest "
                      "under it is that message.", self.go)
        self.assertIn("the option carries no preview", self.go)
        self.assertNotIn("`preview`", self.go)
        self.assertNotIn("multi-select question has no preview", self.go)

    def test_d_a_teammate_sends_its_stream_and_worktree(self):
        body = flat(paragraph(self.record, "A session that asks the user about another "
                                           "session's stream"))
        self.assertIn("cd <worktree> && python3", body)
        self.assertIn(self.COMMAND + " <stream>", body)
        self.assertIn("its stream name and its worktree path, not the digest text", body)
        self.assertIn("It prints that output as its own message, then asks.", body)

    def test_e_the_summary_starts_from_what_changed(self):
        mr = review_mr()
        self.assertIn("- **Summary** ← the worklog's What changed section, then the PRD for "
                      "the why.", mr)


def between(text: str, start: str, end: str) -> str:
    """The flat text from START up to END, both matched on the flat text."""
    body = flat(text)
    body = body[body.index(start):]
    return body[:body.index(end)]


UI_EVIDENCE_SURFACES = (
    "skills/verify/SKILL.md", "skills/implement/SKILL.md", "skills/design/SKILL.md",
    "skills/design/references/worklog-template.md", "skills/model-tiers/SKILL.md",
    "skills/route-and-map/SKILL.md", "skills/clarify/SKILL.md", "skills/setup/SKILL.md",
)


class TestUiEvidencePins(unittest.TestCase):
    """#26 T019: the sentences around the UI task edits, pinned before and after them."""

    @classmethod
    def setUpClass(cls):
        cls.read = {rel: (SHIPGATE / rel).read_text() for rel in UI_EVIDENCE_SURFACES}

    def test_verify_keeps_its_table_and_its_record_section(self):
        text = self.read["skills/verify/SKILL.md"]
        table = section(text, "## Claim → evidence")
        self.assertIn("| Claim | What proves it |\n|-------|----------------|\n", table)
        self.assertIn('| Feature works | An end-to-end run or a concrete manual walkthrough, '
                      'not "the code looks right" |\n', table)
        self.assertRegex(table, r"\n\| No regressions in shared code \| ")
        record = flat(section(text, "## Record the evidence (journaled projects)"))
        self.assertIn("The two land together, so send them as one `append --batch` (JSONL on "
                      "stdin) rather than two calls:", record)
        self.assertIn('Record failures too, with `"outcome":"fail"`.', record)

    def test_implement_keeps_step_6_and_step_7(self):
        text = self.read["skills/implement/SKILL.md"]
        step6 = flat(paragraph(text, "6. **Verify before you check the box.**"))
        self.assertTrue(step6.startswith(
            '6. **Verify before you check the box.** Invoke the `verify` skill. Run the actual '
            'command (test, build, lint) for this task. Read the output. Confirm that it '
            'proves the task\'s "done when" criterion. No "should work."'), step6)
        self.assertIn("7. **Update the worklog — and the ledger.** Tick the task.", flat(text))

    def test_design_keeps_its_build_plan_rule(self):
        rule = between(self.read["skills/design/SKILL.md"], "- **Build Plan** —",
                       "Order the build plan")
        self.assertIn('Each task names the file(s) it touches and what "done" means. Write each '
                      "task line as the worklog template's Build Plan rule says: a bullet, a "
                      "box, then the id `T` and digits, bare or bold (`- [ ] T001 — title`, "
                      "`- [ ] **T001**: title`). The journal skips a line in any other form.",
                      rule)
        self.assertIn("This section is *living*: implementation ticks the boxes and logs "
                      "deviations here.", rule)

    def test_the_worklog_template_keeps_its_build_plan_paragraph(self):
        body = section(self.read["skills/design/references/worklog-template.md"], "# Build Plan")
        text = flat(body)
        self.assertIn("A task line is a `-` or `*` bullet, a box, then the id: `T` and digits, "
                      "bare (`T001`) or bold (`**T001**` or `**T001:**`).", text)
        self.assertIn("A line in any other form is not a task, so the HUD's Plan tab and the "
                      "Stop gate both skip it.", text)
        self.assertIn("- [ ] T001 — <task> — file(s): `...` — done when: <...>\n", body)

    def test_model_tiers_keeps_item_4(self):
        item = between(self.read["skills/model-tiers/SKILL.md"], "4. **Validation commands**",
                       "5. **No commit, no staging**")
        self.assertTrue(item.startswith(
            "4. **Validation commands** — the exact lint/test/build commands that prove the "
            "task done, and the instruction to run them and read the output."), item)
        self.assertIn("When the code graph is absent, say nothing about codegraph.", item)

    def test_route_and_map_keeps_its_map_and_its_record(self):
        text = self.read["skills/route-and-map/SKILL.md"]
        self.assertIn("### Modules/services touched\n- <module> — read | write | schema", text)
        self.assertIn('"touched":["api","web"],"schema":false,"flag":"export-filters"', text)
        self.assertIn("**`signals` is owed on every map, and its `source` is always set.**", text)

    def test_clarify_keeps_the_other_sentences_of_its_ui_paragraph(self):
        ui = between(self.read["skills/clarify/SKILL.md"], "**UI.**", "## Step 2")
        self.assertIn("and the request or the issue names no reference, add one candidate: the "
                      "reference implementation or screenshot the work should follow, with the "
                      "nearest existing screen as the recommended answer.", ui)
        self.assertIn("Without it, the reference tends to arrive after a defect.", ui)
        self.assertIn("When the request or the issue names the reference, write no candidate: "
                      "the reference is an answer with `[source: the request]` or "
                      "`[source: issue #<n>]`, and nothing about it needs asking.", ui)

    def test_setup_keeps_its_interview_list(self):
        text = self.read["skills/setup/SKILL.md"]
        interview = section(text, "## Step 2 — Interview")
        leads = re.findall(r"^- \*\*([^*]+)\*\*", interview, re.M)
        kept = ["Artifact homes", "Journal", "Autonomy", "Worker guardrails", "Orchestration",
                "Writing style", "Anything detection flagged as ambiguous"]
        self.assertEqual([lead for lead in leads if lead in kept], kept)
        self.assertIn("The user settings file never sets a `project`-scope key (`db`, `ledger`, "
                      "`artifact_homes`, `enforce`, `code_signals`, `forge`", flat(text))


class TestUiEvidenceText(unittest.TestCase):
    """#26, ADR 0031 (FR-011, FR-017, SC-009): the skills carry the UI task rule, its reason
    and its commands. The journal computes which task is UI and checks the screenshots; the
    text tells the model to take, register and read them."""

    SCREENS = 'journal.py" screens'

    @classmethod
    def setUpClass(cls):
        cls.read = {rel: (SHIPGATE / rel).read_text() for rel in UI_EVIDENCE_SURFACES}

    def test_verify_has_the_ui_row(self):
        table = section(self.read["skills/verify/SKILL.md"], "## Claim → evidence")
        self.assertIn("\n| UI task done (the project sets `ui.globs`) | A registered screenshot "
                      "for every width in `ui.widths` (`journal.py screens --list`), read by the "
                      "one who took it, or a `screens-waived` deviation with the reason |\n",
                      table)

    def test_verify_records_the_screenshots_of_a_ui_task(self):
        record = flat(section(self.read["skills/verify/SKILL.md"],
                              "## Record the evidence (journaled projects)"))
        lead = "**A UI task also needs its screenshots.**"
        self.assertIn(lead, record)
        ui = record[record.index(lead):]
        for phrase in ("`[UI]`", "--list",
                       "A UI task's command can pass while its screen is wrong.",
                       "each width of `ui.widths`", self.SCREENS,
                       "--stream <branch> --task T010 --file <png>", "evidence root",
                       "compare it with the reference that the PRD names",
                       "`verify-run` and `task-done` batch",
                       "--url <url>` prints one capture command per width",
                       "the `task-done` refusal prints the waiver command",
                       "because the user reads it at the publish gate"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, ui)
        # Read before the batch: the one who took them looks first (FR-011).
        self.assertLess(ui.index("Read each screenshot"), ui.index("`verify-run` and `task-done`"))

    def test_implement_step_6_sends_a_ui_task_to_verify(self):
        step6 = flat(paragraph(self.read["skills/implement/SKILL.md"],
                               "6. **Verify before you check the box.**"))
        self.assertIn("For a task that the handoff marks `[UI]`, the gate also includes its "
                      "screenshots", step6)
        self.assertIn("a UI task's tests can pass while its screen is wrong", step6)
        self.assertIn("`verify` gives the steps", step6)

    def test_design_asks_for_the_paths_of_each_task(self):
        rule = between(self.read["skills/design/SKILL.md"], "- **Build Plan** —",
                       "Order the build plan")
        for phrase in ("When the project sets `ui.globs`", "in backticks after `file(s):`",
                       "`file(s): none`", "The journal marks a UI task from those paths",
                       "`design-committed` refuses a task line with neither form"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, rule)

    def test_the_worklog_template_states_the_same_rule(self):
        text = flat(section(self.read["skills/design/references/worklog-template.md"],
                            "# Build Plan"))
        self.assertIn("With `ui.globs` set, a task line names its files in backticks after "
                      "`file(s):`, or says `file(s): none`, because the journal marks a UI task "
                      "from those paths.", text)

    def test_model_tiers_briefs_a_ui_task(self):
        item = between(self.read["skills/model-tiers/SKILL.md"], "4. **Validation commands**",
                       "5. **No commit, no staging**")
        for phrase in ("For a UI task (the handoff marks it `[UI]`)", "`ui.widths`",
                       "the register command with the stream and the task filled in",
                       "read each screenshot and compare it with the PRD's reference before "
                       "the report", "Its report lists the registered files"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, item)

    def test_route_and_map_records_the_computed_ui_flag(self):
        text = self.read["skills/route-and-map/SKILL.md"]
        self.assertIn("\n- <module> — read | write | schema — what changes\n", text)
        self.assertNotIn("| UI —", text)
        self.assertIn("\n- UI: <n> touched files match `ui.globs`", text)
        self.assertIn('"flag":"export-filters","ui":true,', text)
        body = flat(text)
        self.assertIn("The JSON's top-level `ui` is null when the project sets no `ui.globs`.",
                      body)
        self.assertIn("`ui` is `true` when the JSON's `ui.files` is above 0, and `false` when "
                      "it is 0.", body)
        self.assertIn("Leave the key out when the JSON's `ui` is null or absent", body)

    def test_clarify_reads_the_computed_flag(self):
        body = flat(self.read["skills/clarify/SKILL.md"])
        self.assertIn("**UI.** When the impact map's `ui` is true (computed from the `ui.globs` "
                      "setting) and the request or the issue names no reference", body)
        self.assertNotIn("When the map tags a touched module `UI`", body)

    def test_setup_offers_the_globs_for_a_web_frontend(self):
        text = self.read["skills/setup/SKILL.md"]
        interview = section(text, "## Step 2 — Interview")
        lead = "- **UI files** (`ui.globs`)"
        self.assertIn(lead, interview)
        bullet = flat(paragraph(interview, lead))
        for phrase in ("only when the project has a web frontend", "HTML templates",
                       "style sheets", "component framework", "Recommend globs for the "
                       "directories that hold those files",
                       "its tests can pass while its screen is wrong",
                       "A project with no web frontend gets no question"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, bullet)
        self.assertIn("`code_signals`, `forge`, `ui`)", flat(text))


class TestObservedVerifyRunText(unittest.TestCase):
    """#27 T030, T031 (FR-006, FR-013, ADR 0033): the skills say how to cite a command so
    that the journal's run log matches it, and how a worker's run reaches the orchestrator."""

    @classmethod
    def setUpClass(cls):
        cls.read = {rel: (SHIPGATE / rel).read_text() for rel in (
            "skills/verify/SKILL.md", "skills/implement/SKILL.md",
            "skills/model-tiers/SKILL.md")}

    def record(self):
        return flat(section(self.read["skills/verify/SKILL.md"],
                            "## Record the evidence (journaled projects)"))

    def test_verify_says_how_to_cite_a_command(self):
        record = self.record()
        for sentence in (
            "**Cite each command exactly as you ran it.**",
            "The Bash hooks log every foreground run in this session, a subagent's and a "
            "Workflow agent's included: a hash of the command and its exit code, no text and "
            "no output.",
            "It stores `observed: true` when every command ran here with the `exit` the row "
            "names, and `observed: false` when one did not.",
            # #131: the cited text is the call that ran the proving command alone.
            "Copy `cmd` character for character from the Bash call that ran the proving "
            "command alone: the whole call, and nothing from another call.",
            "A shortened or retyped command does not match.",
            "The one exception: a leading `cd <dir> && ` does not count when `<dir>` holds no "
            "space and no shell operator. The journal leaves it out, because Claude Code "
            "removes `cd <cwd> && ` before the hooks see the command.",
            # #131: the pipe sentence is the reason a proving command runs unpiped.
            "A pipe also ends with the exit code of its last command: `pytest | tail -5` "
            "exits 0 when the tests fail.",
            "Run it in this session and in the foreground.",
            "A background run is never observed, because no hook sees its exit code.",
            "A run that must count runs in the foreground.",
            "A foreground run that passes the Bash tool's time limit moves to the background, "
            "so it is not observed either: give it a longer timeout, or run a narrower "
            "command in the foreground.",
            "You may leave out `outcome`.",
            "The journal derives it from the exit codes: `pass` when every one is 0, else "
            "`fail`. It refuses an `outcome` that disagrees with them.",
            "A check that is no Bash command (a manual UI check, an MCP tool, a read of a "
            "file) sends an empty list, `\"commands\":[]`, with `outcome` and the check in "
            "`scope`.",
            "The row is stored `observed: false`, because there was nothing to observe.",
            "The journal owns `observed`, `contradicted` and `unobserved`. It replaces any "
            "value you send.",
            "A `not observed:` line after `appended` names a command the log does not show "
            "ending with that exit code, and the cause: no session id in the shell, no log "
            "for this session under the runs root, no foreground Bash call of exactly that "
            "text in the log, or another exit code.",
            "The log holds each whole Bash call: a command cut out of a longer call does not "
            "match.",
            "Run the proving command again, alone and in the foreground, and cite that call, "
            "or fix the citation.",
            "The row is stored all the same, with the cause in `unobserved`, and it still "
            "counts for `task-done`.",
        ):
            with self.subTest(sentence=sentence[:40]):
                self.assertIn(sentence, record)

    def test_verify_runs_a_proving_command_alone_and_appends_after_it(self):
        # #131: a batched call, an append in the same message as the run, and a piped
        # append left most rows of a production project not observed.
        record = self.record()
        for sentence in (
            "Run each proving command alone and unpiped, in its own Bash call. This holds "
            "also where other instructions say to batch commands into one call: it is the "
            "exception to them. A batched call ends with the exit code of its last command, "
            "so the run log holds no exit code for a gate inside it.",
            "Append after the run has returned, in a later message. A run sent in the same "
            "message as the append can start after the append, and it is then never observed.",
            "Do not pipe or redirect the append's output, so that you see these lines.",
        ):
            with self.subTest(sentence=sentence[:40]):
                self.assertIn(sentence, record)
        self.assertNotIn("the same flags, pipes and redirects", record)
        # One definition of "alone": no `pipefail` form beside it (review round 1).
        self.assertNotIn("pipefail", record)
        # The order: run alone, cite that call, then the append; the notice rule closes the
        # bullet that describes the notice.
        self.assertLess(record.index("Run each proving command alone"),
                        record.index("Copy `cmd` character for character"))
        self.assertLess(record.index("Run it in this session and in the foreground."),
                        record.index("Append after the run has returned"))
        self.assertLess(record.index("A `not observed:` line after `appended`"),
                        record.index("Do not pipe or redirect the append's output"))

    def test_verify_keeps_commands_in_its_examples_and_records_failures(self):
        record = self.record()
        self.assertEqual(record.count('"commands":[{"cmd":"yarn test","exit":0'), 2)
        self.assertIn('Record failures too, with `"outcome":"fail"`.', record)
        self.assertLess(record.index("**Cite each command exactly as you ran it.**"),
                        record.index("Record failures too"))

    def test_implement_cites_the_worker_s_commands(self):
        text = flat(section(self.read["skills/implement/SKILL.md"], "## Who types the code"))
        self.assertIn("A worker's report names each command it ran, exactly as it typed it, "
                      "with its exit code. Cite those in your own `verify-run` (see `verify`).",
                      text)
        self.assertIn("The worker's foreground runs are in this session's run log, so the "
                      "journal sees them. Do not run a command again only to cite it.", text)
        # #29: a compound command cannot be cited as plain ones.
        self.assertIn("Cite each one exactly as the worker reported it.", text)
        self.assertIn("Do not run a command again only to cite it. The one exception: when the "
                      "report does not give a command as typed, run the command yourself, alone "
                      "and in the foreground, and cite your own run.", text)

    def test_model_tiers_asks_for_the_commands_and_cites_them(self):
        text = flat(self.read["skills/model-tiers/SKILL.md"])
        item = between(self.read["skills/model-tiers/SKILL.md"], "6. **Report-back format**",
                       "7. **Paste the built-in worker discipline")
        self.assertIn("The report names each command exactly as the worker typed it, with its "
                      "exit code, so the orchestrator can cite it in its own `verify-run`.",
                      item)
        self.assertIn("Cite the worker's commands and exit codes in your own `verify-run`, "
                      "character for character. A worker's foreground runs are in this "
                      "session's run log, so you do not run them again to cite them. The "
                      "`implement` skill names the one exception.", text)

    def test_the_worker_discipline_runs_each_proving_command_alone(self):
        # #29: rule 8 of the block every brief pastes word for word.
        block = flat(blockquotes(self.read["skills/model-tiers/SKILL.md"], DISCIPLINE_LEAD)[0])
        rule8 = block[block.index("8. Report with evidence"):]
        self.assertIn("For each command that proves your work, run it alone, unpiped and in "
                      "the foreground, and report it exactly as you typed it, with its exit code.",
                      rule8)


class TestParallelFormText(unittest.TestCase):
    """#173 (FR-001 to FR-009, ADR 0033's amendment of 2026-12-26): the one exception to the
    run-alone rule. `test_parallel_form.py` runs the form itself."""

    FORM = "one & a=$!; two & b=$!; s=0; wait $a || s=1; wait $b || s=1; exit $s"
    RUN_ALONE = ("- Run each proving command alone and unpiped, in its own Bash call. This holds "
                 "also where other instructions say to batch commands into one call: it is the "
                 "exception to them. A batched call ends with the exit code of its last command, "
                 "so the run log holds no exit code for a gate inside it. A pipe also ends with "
                 "the exit code of its last command: `pytest | tail -5` exits 0 when the tests "
                 "fail. - One exception:")

    def record(self):
        return section((SHIPGATE / "skills/verify/SKILL.md").read_text(),
                       "## Record the evidence (journaled projects)")

    def bullet(self):
        return between(self.record(), "- One exception:", "- Copy `cmd` character for character")

    def test_each_sentence_of_the_exception(self):
        bullet = flat(self.bullet())
        for sentence in (
            "One exception: independent commands (no shared file, port or test database) may run "
            "at the same time in one foreground call of exactly this form.",
            "Use it too when another instruction asks you to run commands at the same time:",
            "A third command adds `three & c=$!;` and `wait $c || s=1;`.",
            "Put one command in each place: a `;`, a `||` or a pipe inside it hides a failure.",
            "In some shells a `cd <dir> && `, or any other `&&` step, before the form reaches "
            "only the first command: write `(cd <dir> && one)` in each place.",
            "Wait for each id once, and end the call with `exit $s`: it exits 1 when any command "
            "failed.",
            "A bare `wait`, or one `wait` for several ids, can exit 0 when a command failed: "
            "never cite such a call.",
            "Cite the whole call as one `cmd`, with its one exit code.",
            "The outputs mix, so a command may write to its own file, which you read in the next "
            "call.",
            "Parts of a suite prove it only when together they run every test.",
            "Split a call that does not fit in the 1 KB payload into two calls, not into a "
            "script: the log's hash covers a script's name, not its text.",
        ):
            with self.subTest(sentence=sentence[:40]):
                self.assertIn(sentence, bullet)

    def test_the_form_is_one_line_of_a_bash_block(self):
        self.assertIn(f"\n  ```bash\n  {self.FORM}\n  ```\n", self.record())

    def test_the_exception_follows_the_unchanged_run_alone_rule(self):
        """FR-008: the rule stays word for word, and nothing stands between the two."""
        record = flat(self.record())
        self.assertIn(self.RUN_ALONE, record)
        self.assertLess(record.index("- One exception:"),
                        record.index("- Copy `cmd` character for character"))

    def test_no_exclamation_mark_stands_before_a_backtick(self):
        """An exclamation mark right before a backtick looks like an inline command."""
        self.assertNotIn("!`", self.bullet())

    def test_the_readme_names_a_bare_wait(self):
        """FR-009: what `observed: true` does not prove."""
        self.assertIn("what its exit code means (`pytest | tail` exits with the code of `tail`, "
                      "and a bare `wait` exits 0 when a background command failed), or that the "
                      "run came after the last edit.", flat((SHIPGATE / "README.md").read_text()))


class TestRideAlongTexts(unittest.TestCase):
    """#173 (FR-012, FR-013, FR-015): three small fixes in the reference files."""

    def read(self, rel):
        return flat((SHIPGATE / rel).read_text())

    def test_record_returns_the_stream_to_review_after_a_late_verify_run(self):
        self.assertIn(
            "(`SKILL.md`, **Standing rules**). A passing `verify-run` that you append after a "
            "`ready` verdict moves the stream back to implement. When no `task-done` follows it, "
            "append `phase-entered` with `{\"phase\":\"review\"}` right after it: else the "
            "position says implement, and `capture-done` records the review as skipped. After a "
            "failed `verify-run` or a `not-ready` verdict this does not apply: the fix is "
            "implement work.",
            self.read(REVIEW_RECORD))

    def test_a_briefed_session_runs_the_explorer_fan(self):
        self.assertTrue(self.read("skills/flow/references/explore-workflow.md").endswith(
            "`kind: workflow-fallback`. A session that a lead's brief started cannot get the "
            "user's opt-in for the `Workflow` tool itself: it runs the explorer fan and records "
            "the same `workflow-fallback` deviation, unless its brief says the user opted in."))

    def test_publish_states_the_form_of_its_question(self):
        self.assertIn(
            "*before* the push and the MR/PR. When no publish go is in force, record a go "
            "request, print the digest, then ask with the header `Publish` and `Publish` as the "
            "first option. See "
            "**The user's go**", self.read(REVIEW_PUBLISH))


# #28 (FR-022, decision D2): no eval grades a phase skill's journal event any more, so the
# record step of each phase skill is pinned here. The callout names the event owed, and
# every append example of that event in the skill is a payload the journal accepts.
APPEND_EXAMPLE = re.compile(r"--type (?P<type>[a-z-]+) \\\n\s*--data '(?P<data>\{.*?\})'", re.S)


class TestRecordSteps(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from test_journal import load_journal_module
        cls.J = load_journal_module()

    def text(self, skill: str) -> str:
        """The skill and its record forms, which ADR 0041 may have moved into `references/`."""
        return skill_text(skill)

    def examples(self, skill: str, event: str) -> list:
        found = [json.loads(m["data"]) for m in APPEND_EXAMPLE.finditer(self.text(skill))
                 if m["type"] == event]
        self.assertTrue(found, f"{skill} has no `--type {event}` append example")
        for data in found:
            self.J.normalize_payload(event, data)  # raises GateViolation on a bad shape
        return found

    def test_clarify_records_clarify_passed_with_the_prd(self):
        text = flat(self.text("clarify"))
        self.assertIn("Append `clarify-passed` when the PRD's last marker goes (Step 3).", text)
        self.assertIn("append `clarify-passed` {prd, fr_count}.", text)
        self.assertLessEqual(set(self.J.EVENT_SHAPES["clarify-passed"]["required"]),
                             {"prd", "fr_count"})

    def test_design_records_design_committed_with_the_ranking(self):
        text = flat(self.text("design"))
        self.assertIn("The event owed here is `design-committed`.", text)
        self.assertIn("Copy `ranking` unchanged into `design-committed`", text)
        for data in self.examples("design", "design-committed"):
            self.assertIn("ranking", data)

    def test_review_records_review_verdict_with_the_ranking(self):
        text = flat(self.text("review"))
        self.assertIn("The second is `review-verdict`. Append it the moment Step 6 states the "
                      "verdict", text)
        self.assertIn("`ranking` is the Step 1 hotspots JSON's `ranking`, copied as it is", text)
        for data in self.examples("review", "review-verdict"):
            self.assertIn("ranking", data)

    def test_route_and_map_records_its_phase_entered_with_the_signals(self):
        text = flat(self.text("route-and-map"))
        self.assertIn("The event owed here is `phase-entered {phase: route-and-map}`.", text)
        maps = [d for d in self.examples("route-and-map", "phase-entered")
                if d.get("phase") == "route-and-map"]
        self.assertTrue(maps)
        for data in maps:
            self.assertIn("source", data["signals"])


class TestReviewDispatchFloor(unittest.TestCase):
    """#95 FR-001 to FR-003: Step 1 sends at least one reviewer at every size of diff, and
    the shape finder as its own reviewer; the signals run is its first action."""

    STEP_1 = "## Step 1 — Review in parallel, up to three lenses plus canon and shape"
    FLOOR = ("Dispatch at least one `code-reviewer` subagent at every size of diff, whatever "
             "your own read of the diff found.")
    SHAPE_CLAUSE = ("plus the shape finder as its own reviewer when `type_surface.value` is "
                    "not `false`")

    @classmethod
    def setUpClass(cls):
        cls.skill = (SHIPGATE / "skills/review/SKILL.md").read_text()
        cls.step = flat(section(cls.skill, cls.STEP_1))

    def test_no_path_gates_a_review_with_no_reviewer(self):
        for phrase in ("gate directly", "with no reviewer subagent", "genuinely trivial"):
            with self.subTest(phrase=phrase):
                self.assertFalse(phrase in flat(self.skill), phrase)

    def test_step_1_holds_the_floor_and_the_shape_clause(self):
        self.assertIn(self.FLOOR, self.step)
        self.assertIn(self.SHAPE_CLAUSE, self.step)

    def test_the_signals_run_comes_first_then_the_floor_then_the_lenses(self):
        marks = ("**Dispatch from the risk ranking.**", self.FLOOR, "- **correctness**")
        self.assertTrue(all(m in self.step for m in marks), "a mark is missing")
        order = [self.step.index(m) for m in marks]
        self.assertEqual(order, sorted(order))
        self.assertLess(self.step.index("**Dispatch from the risk ranking.**"),
                        self.step.index("**The shape lens.**"))

    def test_the_shape_lens_points_up_to_the_signals_run(self):
        self.assertIn("The signals run above decides it", self.step)
        self.assertNotIn("The signals run below decides it", self.step)

    def test_the_workflow_path_keeps_its_floor(self):
        text = flat((SHIPGATE / "skills/review/references/workflow-path.md").read_text())
        self.assertIn("`type_surface.value` is not `false`", text)


class TestShapeLens(unittest.TestCase):
    """#87, ADR 0037 and ADR 0038: the shape lens's trigger, its Step 2 rules, and the
    style skill's reach into design and the orchestrator's own edits."""

    NO_COMMENT_FIX = "A comment is no fix for a shape finding."
    KILL_LEAD = ("A shape-lens finding names a state that its type allows. Kill one only on "
                 "evidence that the type or a constructor already forbids that state, or that "
                 "the proposed shape still admits it.")
    ARGUMENTS = ('"No caller builds it today" and "the two values cannot differ" are no '
                 "evidence.")
    OWN_EDITS = ("This covers your own code edits too, a review fix round included: invoke "
                 "the skill once per session, before your first code edit.")
    FIX_ROUND = "The fix round is implement work: its style rule applies before the first code edit."
    # #117, FR-004: a declaration with a finding at MEDIUM or higher leaves the clean list;
    # one with only a LOW nit may stay.
    CLEAN_EXCLUDES = ("A declaration with a finding at MEDIUM or higher is not in the clean list.",
                      "One with only a LOW nit may stay in it.")

    @staticmethod
    def read(rel: str) -> str:
        return (SHIPGATE / rel).read_text()

    def test_the_review_skill_reads_the_trigger_from_type_surface(self):
        text = flat(self.read("skills/review/SKILL.md"))
        self.assertIn("`type_surface.value`", text)
        self.assertIn("`true` → add it", text)
        self.assertIn("`null` → add it, and name the unknown files that made it run", text)
        self.assertIn("`false` → no shape finder, on the `agents` path and on the `workflow` path",
                      text)
        self.assertIn("When `type_surface` itself is null or missing, add it and say why in one "
                      "line", text)
        self.assertIn("On the `agents` path, paste into its brief the text of "
                      "`shapeFinderBlock()`", text)
        self.assertIn("Step 6 says how the report carries the shape.", text)
        workflow = flat(self.read("skills/review/references/workflow-path.md"))
        self.assertIn("plus `shape` when `type_surface.value` is not `false`", workflow)

    def test_the_review_skill_names_the_key_not_the_patterns(self):
        text = "\n".join(p.read_text() for p in sorted((SHIPGATE / "skills/review").rglob("*.md")))
        for pattern in ("discriminatedUnion", ".proto", "TypedDict", "defineProps"):
            with self.subTest(pattern=pattern):
                self.assertNotIn(pattern, text)

    def test_the_re_review_carries_the_shape_lens_when_the_fix_diff_has_type_surface(self):
        body = flat(paragraph(self.read("skills/review/SKILL.md"),
                              "Scale the pass to that diff."))
        self.assertIn("It carries the shape lens too when the signals over the fix diff give a "
                      "`type_surface.value` other than `false`.", body)

    def test_do_not_flag_carries_the_earlier_rounds_rejections(self):
        text = flat(self.read("skills/review/SKILL.md"))
        self.assertIn("each finding an earlier round on this stream rejected or deferred, with "
                      "its reason", text)

    def test_step_2_keeps_and_kills_shape_findings_by_their_own_rule(self):
        body = flat(section(self.read("skills/review/SKILL.md"),
                            "## Step 2 — Filter and rank (the orchestrator's pass)"))
        self.assertIn(self.KILL_LEAD, body)
        self.assertIn(self.ARGUMENTS, body)
        self.assertIn(self.NO_COMMENT_FIX, body)

    def test_no_shape_finding_skips_the_floor_or_takes_a_severity_from_its_type(self):
        """ADR 0037, lens precision: the floor lift is gone on both paths (B1), and the finder
        no longer raises a shape finding's severity (point 4)."""
        homes = sorted(p for p in (SHIPGATE / "skills/review").rglob("*") if p.is_file())
        homes.append(SHIPGATE / "agents/code-reviewer.md")
        for home in homes:
            text = flat(home.read_text())
            for phrase in ("whatever its confidence", "skips the confidence floor",
                           "already wrong because of the type"):
                with self.subTest(home=home.name, phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_step_2_lists_a_consequence_under_its_shape_and_records_a_decline(self):
        body = flat(section(self.read("skills/review/SKILL.md"),
                            "## Step 2 — Filter and rank (the orchestrator's pass)"))
        self.assertIn("When the proposed shape makes a correctness finding's bug impossible to write", body)
        self.assertIn("`deferred`", body)

    def test_the_shape_text_sentence_is_gone(self):
        """#117, FR-007: the sentence did not bind in the saved runs, so it left Step 2 (ADR
        0037, the fourth amendment)."""
        text = flat(self.read("skills/review/SKILL.md"))
        self.assertNotIn("keep the shape finding's text and proposed shape in the report", text)
        self.assertNotIn("When another lens reports the same defect", text)

    def test_step_6_points_the_fix_round_at_implement(self):
        body = flat(section(self.read("skills/review/SKILL.md"), "## Step 6 — Verify, then verdict"))
        self.assertIn(self.FIX_ROUND, body)

    def test_step_6_keeps_the_shape_as_code_and_prints_no_clean_list(self):
        """ADR 0037, the report step: the shape finder returns the clean list (FR-005), and
        the report does not print it."""
        body = flat(section(self.read("skills/review/SKILL.md"), "## Step 6 — Verify, then verdict"))
        self.assertIn("A shape finding keeps its proposed shape as a code block in the report, "
                      "on both paths.", body)
        text = flat(self.read("skills/review/SKILL.md"))
        for phrase in ("checked-and-sound declarations", "`clean.shape`"):
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, text)

    def test_a_flagged_declaration_stays_out_of_the_clean_list_in_every_home(self):
        script = self.read("skills/review/references/review-workflow.js")
        start = script.index("function shapeFinderBlock")
        block = script[start:script.index("\n}\n", start)]
        for sentence in self.CLEAN_EXCLUDES:
            with self.subTest(sentence=sentence):
                self.assertIn(f"'{sentence}'", block)
        self.assertEqual(flat(self.read("agents/code-reviewer.md")).count(
            " ".join(self.CLEAN_EXCLUDES)), 1)
        for rel in ("agents/code-reviewer.md", "skills/review/references/review-workflow.js"):
            with self.subTest(gone=rel):
                self.assertNotIn("A declaration with a finding is not in the clean list.",
                                 flat(self.read(rel)))

    def test_the_comment_sentence_is_one_sentence_in_every_home(self):
        script = self.read("skills/review/references/review-workflow.js")
        self.assertIn(f"const NO_COMMENT_FIX = '{self.NO_COMMENT_FIX}'", script)
        for block in ("function shapeFinderBlock", "function shapeRefuterBlock"):
            with self.subTest(block=block):
                start = script.index(block)
                self.assertIn("NO_COMMENT_FIX", script[start:script.index("\n}\n", start)])
        for rel in ("agents/code-reviewer.md", "skills/review/SKILL.md"):
            with self.subTest(home=rel):
                self.assertEqual(flat(self.read(rel)).count(self.NO_COMMENT_FIX), 1)

    def test_the_neutral_questions_stay_at_most_ten_lines(self):
        script = self.read("skills/review/references/review-workflow.js")
        body = script[script.index("const SHAPE_QUESTIONS = ["):]
        body = body[: body.index("\n]\n")]
        self.assertLessEqual(len(re.findall(r"^  '", body, re.M)), 10)

    def test_the_agent_has_the_shape_row_and_paragraph(self):
        text = self.read("agents/code-reviewer.md")
        self.assertIn("| **shape** |", text)
        row = next(line for line in text.splitlines() if line.startswith("| **simplicity + security**"))
        self.assertNotIn("abstraction", row)
        self.assertIn("**The shape lens.**", text)
        description = text.split("\n---\n", 1)[0]
        self.assertIn("shape", description)

    def test_design_loads_the_style_skill_before_it_decides_a_shape(self):
        text = flat(self.read("skills/design/SKILL.md"))
        self.assertIn("If the config's Style section names a style skill, invoke it before you "
                      "decide a new type, a changed signature or a declarations task.", text)
        self.assertIn("or change an exported signature", text)

    def test_implement_covers_the_orchestrators_own_edits_and_the_types_round_lens(self):
        text = flat(self.read("skills/implement/SKILL.md"))
        self.assertIn(self.OWN_EDITS, text)
        types_round = flat(section(self.read("skills/implement/SKILL.md"),
                                   "## Types round (declarations-first slices)"))
        self.assertIn("`lenses: ['shape']`", types_round)
        self.assertIn("or changes an exported signature", types_round)


def frontmatter(skill: str) -> dict:
    """The `key: value` lines of a skill's frontmatter. Every value is one plain line: a
    continuation line, a block scalar or a quoted value fails here, so the size tests below
    never measure a fragment of a description."""
    text = (SHIPGATE / "skills" / skill / "SKILL.md").read_text()
    head = text.split("---\n", 2)[1]
    meta = {}
    for line in head.splitlines():
        key, sep, value = line.partition(": ")
        if not (sep and key.replace("-", "").isalpha() and value and value[0] not in "|>\"'"):
            raise AssertionError(f"{skill}: not a one-line plain `key: value`: {line!r}")
        meta[key] = value
    return meta


SKILLS = sorted(p.parent.name for p in (SHIPGATE / "skills").glob("*/SKILL.md"))
DESCRIPTION_MAX = 600
LISTING_MAX = 5000
# ADR 0039: each trigger phrase has one owner skill. The phrase stands in its owner's
# description and in no other model-visible description.
TRIGGER_OWNERS = {
    "before a push or an MR/PR": "review",
    "regression risk": "review",
    "re-review a fix round": "review",
    "could affect or break": "route-and-map",
    "which files depend on": "route-and-map",
    "where new logic belongs": "route-and-map",
    "where a bug lives": "structured-debug",
    "stack trace": "structured-debug",
    "confirm the tests pass": "verify",
    "tell me when it's done": "verify",
    "what's next": "flow",
    "resumes work": "flow",
    "merged": "flow",
    "sweep": "flow",
    "what do we know about": "knowledge-base",
    "triage the ledger": "knowledge-base",
    "worker brief": "model-tiers",
}
# Phrases a skill gave up (ADR 0039), with the skill that held them: no description holds
# them now. Review owns the ask in its own words, "before a push or an MR/PR" above.
MOVED = {"before opening a PR": "route-and-map"}
# ADR 0040, ADR 0048 and ADR 0056: the skills only the user starts. None of them is in the
# listing.
USER_ONLY = ("lead", "retro", "setup")


def norm(text: str) -> str:
    return " ".join(text.lower().split())


class TestSkillDescriptions(unittest.TestCase):
    """ADR 0039 and ADR 0040 (FR-001 to FR-004, SC-001): the listing the model reads."""

    @classmethod
    def setUpClass(cls):
        cls.meta = {s: frontmatter(s) for s in SKILLS}
        cls.visible = {s: m["description"] for s, m in cls.meta.items()
                       if m.get("disable-model-invocation") != "true"}

    def test_each_user_only_skill_is_invoked_by_the_user_only(self):
        for skill in USER_ONLY:
            with self.subTest(skill=skill):
                self.assertIn(skill, SKILLS)
                self.assertEqual(self.meta[skill].get("disable-model-invocation"), "true")
                self.assertNotIn(skill, self.visible)
        self.assertEqual(sorted(self.visible), sorted(s for s in SKILLS if s not in USER_ONLY))

    def test_each_description_is_at_most_600_characters(self):
        for skill, desc in self.visible.items():
            with self.subTest(skill=skill):
                self.assertLessEqual(len(desc), DESCRIPTION_MAX)

    def test_the_listing_is_at_most_5000_characters(self):
        self.assertLessEqual(sum(len(d) for d in self.visible.values()), LISTING_MAX)

    def test_each_trigger_phrase_has_one_owner(self):
        for phrase, owner in TRIGGER_OWNERS.items():
            with self.subTest(phrase=phrase):
                holders = sorted(s for s, d in self.visible.items() if norm(phrase) in norm(d))
                self.assertEqual(holders, [owner])

    def test_a_moved_phrase_left_its_old_owner(self):
        for phrase, old_owner in MOVED.items():
            with self.subTest(phrase=phrase):
                self.assertIn(old_owner, self.visible)
                holders = [s for s, d in self.visible.items() if norm(phrase) in norm(d)]
                self.assertEqual(holders, [])

    def test_the_texts_that_point_at_setup_suggest_that_the_user_run_it(self):
        """#110: a note, not a question: the flow goes on un-journaled either way."""
        flow = flat((SHIPGATE / "skills/flow/SKILL.md").read_text())
        self.assertIn("suggest that the user run `/shipgate:setup`", flow)
        self.assertNotIn("ask the user to run `/shipgate:setup`", flow)
        readme = flat((SHIPGATE / "README.md").read_text())
        self.assertIn("runs only when you invoke it", readme)

    def test_the_readme_lists_retro_as_a_skill_the_user_starts(self):
        inside = flat(section((SHIPGATE / "README.md").read_text(), "## What's inside"))
        self.assertIn("- `retro` — ", inside)
        self.assertIn("It runs only when you invoke it as `/shipgate:retro", inside)
        self.assertIn("The `flow` skill does not route to it.", inside)

    def test_the_glossary_defines_the_retro_terms(self):
        rows = {l.split("|")[1].strip(): l for l in (SHIPGATE / "docs/glossary.md").read_text().splitlines()
                if l.startswith("| **")}
        for term in ("**retro**", "**review cycle**", "**precision**", "**follow-up bar**",
                     "**wait list**"):
            with self.subTest(term=term):
                self.assertIn(term, rows)
        self.assertIn("ADR 0048", rows["**retro**"])
        self.assertIn("*round*", rows["**review cycle**"])
        self.assertIn("*review-feedback cycle*", rows["**review cycle**"])

    def test_the_readme_lists_lead_as_a_skill_the_user_starts(self):
        """ADR 0056: the README names the lead skill and the section that explains a lead."""
        text = (SHIPGATE / "README.md").read_text()
        inside = flat(section(text, "## What's inside"))
        self.assertIn("- `lead` — ", inside)
        self.assertIn("It runs only when you invoke it as `/shipgate:lead`", inside)
        lead = flat(section(text, "### A lead session"))
        for phrase in ("`/shipgate:lead`", "lifts no gate", "ADR 0053", "ADR 0054", "ADR 0055",
                       "ADR 0056"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, lead)

    def test_the_glossary_defines_the_lead_terms(self):
        """ADR 0053 to ADR 0056: each lead term has a row that names its ADR."""
        rows = {l.split("|")[1].strip(): l for l in (SHIPGATE / "docs/glossary.md").read_text().splitlines()
                if l.startswith("| **")}
        for term, adr in (("**lead**", "ADR 0056"), ("**lead stream**", "ADR 0053"),
                          ("**child stream**", "ADR 0053"), ("**`brief-sent`**", "ADR 0054"),
                          ("**`next-step`**", "ADR 0054")):
            with self.subTest(term=term):
                self.assertIn(term, rows)
                self.assertIn(adr, rows[term])


# ADR 0041 (FR-005 to FR-007, SC-003, SC-004): a SKILL.md fits the compaction window. After a
# compaction Claude Code re-attaches the first 5,000 tokens of each invoked skill.
SKILL_MAX_LINES = 500
SKILL_MAX_CHARS = 18000
# The skills above the limit, each held at or under its size after the diet (lines, chars):
# `flow` (named `feature` before 0.57.0, ADR 0052) after part B1 and the move of its explorer
# fan (0.57.0); `review` after part B2 moved its sections, with #87's report rule (0.43.0) and less #87's floor lift (0.45.0) and #87's report step (D5) and less #95's
# removal of the no-reviewer path (0.50.0) and #117's removal of the shape-text sentence
# (0.51.0); `model-tiers` for good after #29 (0.52.1): no eval case judges a cut of it, and one
# stream dispatched workers since 0.45.0. `flow` rose by 95 characters in #150 (0.59.1): the
# lead rule's new sentence took words cut from the always-on disciplines, and the user restored
# two of those cuts word for word.
SIZE_BUDGETS = {"flow": (317, 19807), "review": (412, 25310), "model-tiers": (260, 18647)}
ANCHOR_WINDOW = 16000
# `flow`'s standing rules: the executive contract and the always-on disciplines.
FLOW_STANDING_RULES = (
    "## The executive contract", "## Always-on disciplines", "> **Writing for people.**",
    "- **Recall early**", '- **Verify before "done"**',
    "- **Record as you go, on journaled projects.**", "**The stream exists before the first event.**",
    "**Pointer, not prose.**", "**Say who decided.**", "- **Match model tier to the work**",
    "- **Test-first on real behavior.**",
)
# `review`'s standing rules (ADR 0041 §1): moved from Step 6 and the record section, with the
# pointer to the record forms and the journaled pre-flight.
REVIEW_STANDING_RULES = (
    "**Journaled: append `review-verdict` as you state the verdict.**",
    "**Cap the internal loop at two rounds.**", "This phase **is** the flow's verification",
    "**Publishing follows the record, not the momentum.**", "Never record a go as the user's yourself",
    "A missing or unreadable database is an infrastructure failure",
    "${CLAUDE_PLUGIN_ROOT}/" + REVIEW_RECORD,
    "> **Journaled project — name the stream before you start.**",
    "When the `writing_style` setting is `ste-80`",
)
# `retro`'s standing rules (ADR 0048, FR-022): it acts on nothing, it reads counts only, and
# each proposal meets the follow-up bar or says where it waits.
RETRO_STANDING_RULES = (
    "**It acts on nothing.**", "**Counts only.**",
    "**Every proposal passes the follow-up bar or says where it waits.**",
)
# `lead`'s standing rules (ADR 0056 point 1, FR-019): what the lead never does on its own, the
# handoff before its own notes, and a fresh lead session only when the session is long (ADR
# 0056 amendment B).
LEAD_STANDING_RULES = (
    "**Never on its own.**", "**The handoff first.**",
    "**A fresh lead session only when it is long.**",
)


def skill_size(skill: str) -> tuple:
    text = (SHIPGATE / "skills" / skill / "SKILL.md").read_text()
    return len(text.splitlines()), len(text)


class TestSkillSize(unittest.TestCase):
    def test_each_skill_fits_the_limit_or_its_budget(self):
        for skill in SKILLS:
            lines, chars = skill_size(skill)
            max_lines, max_chars = SIZE_BUDGETS.get(skill, (SKILL_MAX_LINES, SKILL_MAX_CHARS))
            with self.subTest(skill=skill):
                self.assertLessEqual(lines, max_lines, f"{skill}: {lines} lines")
                self.assertLessEqual(chars, max_chars, f"{skill}: {chars} characters")

    def test_a_budget_is_only_for_a_skill_above_the_limit(self):
        for skill in SIZE_BUDGETS:
            lines, chars = skill_size(skill)
            with self.subTest(skill=skill):
                self.assertTrue(lines > SKILL_MAX_LINES or chars > SKILL_MAX_CHARS,
                                f"{skill} fits the limit: drop its budget")

    def test_the_prd_and_the_adr_name_each_exempt_skill_with_its_budget(self):
        """The lead's amendment of 2026-11-29: SC-003 and ADR 0041 §2 name every skill the size
        test exempts, with the budget the test holds."""
        homes = {
            "PRD SC-003": paragraph((SHIPGATE / "docs/prd/skill-diet.md").read_text(), "- **SC-003**"),
            "ADR 0041 §2": paragraph(next((SHIPGATE / "docs/adr").glob("0041-*.md")).read_text(),
                                     "2. **Size.**"),
        }
        for home, text in homes.items():
            for skill, (lines, chars) in SIZE_BUDGETS.items():
                with self.subTest(home=home, skill=skill):
                    self.assertIn(f"`{skill}` ({lines} lines, {chars:,} characters)", flat(text))

    def test_retro_states_its_standing_rules_first(self):
        text = (SHIPGATE / "skills/retro/SKILL.md").read_text()
        body = section(text, "## Standing rules")
        for anchor in RETRO_STANDING_RULES:
            with self.subTest(anchor=anchor):
                self.assertIn(anchor, body)
        self.assertLess(text.index("## Standing rules"), text.index("## Steps"),
                        "the standing rules come before the steps")

    def test_lead_states_its_standing_rules_first(self):
        text = (SHIPGATE / "skills/lead/SKILL.md").read_text()
        body = section(text, "## Standing rules")
        for anchor in LEAD_STANDING_RULES:
            with self.subTest(anchor=anchor):
                self.assertIn(anchor, body)
        self.assertEqual(re.findall(r"^## .*$", text, re.M)[0], "## Standing rules",
                         "the standing rules are the first section")

    def test_flow_states_its_standing_rules_first(self):
        text = (SHIPGATE / "skills/flow/SKILL.md").read_text()
        body = section(text, "## Always-on disciplines")
        end = text.index(body) + len(body)
        self.assertLessEqual(end, ANCHOR_WINDOW, "the always-on disciplines end past the window")
        for anchor in FLOW_STANDING_RULES:
            with self.subTest(anchor=anchor):
                self.assertIn(anchor, text[:ANCHOR_WINDOW])
        self.assertLess(text.index("## Always-on disciplines"), text.index("## Running the Explore phase"),
                        "the standing rules come before the procedures")

    def test_review_states_its_standing_rules_first(self):
        text = (SHIPGATE / "skills/review/SKILL.md").read_text()
        body = section(text, "## Standing rules")
        end = text.index(body) + len(body)
        self.assertLessEqual(end, ANCHOR_WINDOW, "the standing rules end past the window")
        self.assertTrue(body.lstrip().startswith("> **Journaled project — name the stream before you start.**"),
                        "the journaled callout opens the standing rules")
        self.assertLess(text.index("> **Config:**"), text.index("## Standing rules"))
        for anchor in REVIEW_STANDING_RULES:
            with self.subTest(anchor=anchor):
                self.assertIn(anchor, body)
        for procedure in ("**Standalone asks**", "**Re-review after a round of fixes", "## Step 1 — "):
            with self.subTest(procedure=procedure):
                self.assertNotIn(procedure, body, "the standing rules come before the procedures")
                self.assertGreater(text.index(procedure), end)
        step6 = flat(section(text, "## Step 6 — Verify, then verdict"))
        for moved in ("**Cap the internal loop at two rounds.**", "This phase **is** the flow's verification"):
            with self.subTest(moved=moved):
                self.assertNotIn(moved, step6, "moved, not copied")


# #137, ADR 0052: the orchestrator skill is `flow`. No live file names it `feature`. The history
# (CHANGELOG, ADRs, PRDs, worklogs, research) keeps the old name, and so do `lean_config.py`'s
# catalogue of old template sentences and the fixtures of old templates. Only the README's
# one sentence on what breaks names the old command. Tests are not scanned: they keep the old
# name on purpose (this pin, legacy inputs), and a stale path in a test fails when it runs.
OLD_NAME = re.compile(r"skills/feature\b|`feature`|\*\*feature\*\*|\"skill\": \"feature\"|shipgate:feature"
                      r"|^name: feature$|[Ff]eature orchestrator|the feature skill", re.M)
LIVE_SURFACES = ("skills/**/*.md", "skills/**/*.js", "agents/*.md", "commands/*.md", "hooks/*.py",
                 "hooks/*.json", "scripts/*.py", "scripts/_journal/*.py", "config-template.md",
                 "NOTICE", "README.md", "docs/glossary.md", "evals/README.md", "evals/*.py",
                 "evals/two-turn/*", "evals/fixtures/*", "evals/*/probe.json", "evals/*/case.yaml",
                 "evals/*/prompt.md", "evals/*/probe.md", "evals/*/fixture.sh", "evals/*/graders/*.md",
                 "evals/*/script-graders/*.py")
# The file -> how many old-name hits it keeps; None keeps every hit.
OLD_NAME_KEPT = {"scripts/lean_config.py": None, "README.md": {"shipgate:feature": 1}}


class TestTheFlowName(unittest.TestCase):
    def test_the_skill_is_named_flow(self):
        text = (SHIPGATE / "skills/flow/SKILL.md").read_text()
        self.assertEqual(re.search(r"^name: (\S+)$", text, re.M).group(1), "flow")
        self.assertFalse((SHIPGATE / "skills/feature").exists())

    def test_no_live_file_names_the_old_skill(self):
        files = sorted({p for g in LIVE_SURFACES for p in SHIPGATE.glob(g) if p.is_file()})
        self.assertGreater(len(files), 100)
        for p in files:
            rel = p.relative_to(SHIPGATE).as_posix()
            kept = OLD_NAME_KEPT.get(rel, {})
            if kept is None:
                continue
            hits = OLD_NAME.findall(p.read_text())
            with self.subTest(file=rel):
                for hit, count in kept.items():
                    self.assertEqual(hits.count(hit), count, hit)
                self.assertEqual([h for h in hits if h not in kept], [])

    def test_the_readme_says_the_old_name_fails(self):
        text = flat((SHIPGATE / "README.md").read_text())
        self.assertIn("a call to `shipgate:feature` fails", text)
        self.assertIn("`shipgate:flow`", text)

    def test_explore_workflow_points_at_the_fan_reference(self):
        text = flat((SHIPGATE / "skills/flow/references/explore-workflow.md").read_text())
        self.assertIn("Step 2 of the explorer fan in `explore-fan.md` is unchanged", text)
        self.assertIn("follows the fetch-first rule in `explore-fan.md`.", text)


# ADR 0041 §3 and §4: each moved section, the files that point at it, and a phrase that proves
# the text moved rather than being copied.
MOVED_SECTIONS = {
    "skills/flow/references/close-out.md": (("skills/flow/SKILL.md",), "journal.py closeout --stream"),
    "skills/flow/references/epic-mode.md": (("skills/flow/SKILL.md", "skills/design/SKILL.md"),
                                               '"Start the next item" is never a go for this one.'),
    "skills/flow/references/explore-workflow.md": (("skills/flow/SKILL.md",),
                                                      "skills/flow/references/explore-workflow.js"),
    # #137, ADR 0052: the explorer fan block, every word kept.
    "skills/flow/references/explore-fan.md": (("skills/flow/SKILL.md",),
                                              "the ref in its prompt, and you run `git fetch` **before** you dispatch."),
    "skills/setup/references/update-mode.md": (("skills/setup/SKILL.md",), 'lean_config.py" --move-settings'),
    "skills/structured-debug/references/record.md": (("skills/structured-debug/SKILL.md",),
                                                     "--type debug-root-cause"),
    "skills/review/references/workflow-path.md": (("skills/review/SKILL.md",),
                                                  "`maxRefuters`: hard cap on refuter agents"),
    "skills/review/references/security-review.md": (("skills/review/SKILL.md",),
                                                    "git ls-files --others --exclude-standard"),
    REVIEW_PUBLISH: (("skills/review/SKILL.md",), "**Use the canonical template. Don't invent a body.**"),
    REVIEW_RECORD: (("skills/review/SKILL.md",), "--type go-requested"),
    "skills/design/references/worklog-template.md": (("skills/review/SKILL.md",),
                                                     "The HUD parses this worklog grammar."),
}
# design's `design-queued` paragraph moved with epic mode.
DESIGN_QUEUED = "Append `design-queued` {issue, assumes} on `epic/<slug>`"
PLUGIN_PATH = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+)")


class TestMovedSections(unittest.TestCase):
    def test_each_reader_names_the_file_in_one_pointer(self):
        for moved, (readers, _) in MOVED_SECTIONS.items():
            for reader in readers:
                with self.subTest(file=moved, reader=reader):
                    text = (SHIPGATE / reader).read_text()
                    self.assertEqual(text.count("${CLAUDE_PLUGIN_ROOT}/" + moved), 1)

    def test_the_text_lives_in_the_moved_file_only(self):
        for moved, (readers, phrase) in MOVED_SECTIONS.items():
            with self.subTest(file=moved):
                self.assertTrue(phrase in flat((SHIPGATE / moved).read_text()), "the moved file holds it")
                for reader in readers:
                    self.assertFalse(phrase in flat((SHIPGATE / reader).read_text()), reader)
        epic = flat((SHIPGATE / "skills/flow/references/epic-mode.md").read_text())
        self.assertTrue(DESIGN_QUEUED in epic, "epic-mode.md holds the design-queued paragraph")
        self.assertFalse(DESIGN_QUEUED in flat((SHIPGATE / "skills/design/SKILL.md").read_text()),
                         "design no longer holds it")

    def test_every_plugin_path_a_skill_names_exists(self):
        for p in sorted(SHIPGATE.glob("skills/**/*.md")):
            for rel in PLUGIN_PATH.findall(p.read_text()):
                rel = rel.rstrip(".")
                if "<" in rel:
                    continue
                with self.subTest(file=p.relative_to(SHIPGATE).as_posix(), path=rel):
                    self.assertTrue((SHIPGATE / rel).exists())

    def test_a_reference_file_names_no_other_reference_file(self):
        for p in sorted(SHIPGATE.glob("skills/*/references/*.md")):
            with self.subTest(file=p.relative_to(SHIPGATE).as_posix()):
                self.assertEqual(re.findall(r"references/[\w-]+\.md", p.read_text()), [])



# ADR 0042, part C1 of #32: text whose cases show no lift on both session models is cut; the
# worklog names the measured basis of each cut. Text no case measures stays.
CUT_TEXT = {
    "skills/route-and-map/SKILL.md": (
        "The rules that decide routing are **not** hardcoded here.",
        "**Read the routing rules from CLAUDE.md.**",
        "Pull domain/product context and prior decisions",
        "New business logic / new endpoints",
        "Schema changes → whichever service owns migrations",
        "Frontend → the frontend app",
        "## Guardrails",
    ),
    "skills/knowledge-base/SKILL.md": (
        "Pull the right context from the right store.",
        "**Domain / product context**",
        "**Reusable** — a future session",
        "**Not already covered** — you checked",
        "**Right home + narrowly scoped**",
    ),
    # Part C2 (PR 4). C2: case 55, harmful on both models; C5: case 54; C7: case 73.
    "skills/design/SKILL.md": (
        "don't ask. **Commit to your recommendation and record it.**",
        "First, **recall prior decisions** (`knowledge-base`).",
        "for forks already settled in this area",
        "That way you extend past decisions rather than re-litigate them.",
        "Give the architects any relevant ADR as context.",
    ),
    "skills/implement/SKILL.md": (
        "Libraries usually ship the combinator for their own domain",
        "The cheapest correct code is the code you don't add.",
        "Only write new code when nothing fits cleanly.",
        "but do not reinvent either",
    ),
}
KEPT_TEXT = {
    "skills/route-and-map/SKILL.md": (
        "Signals inform routing. They never override a routing rule that a CLAUDE.md states.",
        'Cite hits as "[kb] …" or "[repo] …"',
        "Read paths → can often move without touching a legacy backend.",
        "Write paths → frequently still touch legacy code",
        "Feature flags → if the project uses flags",
        "### Write path → read path",
        "### Feature flag (only if the project uses flags)",
        "forked write paths",
        "### Open routing questions",
        "escalate, don't guess",
    ),
    "skills/knowledge-base/SKILL.md": (
        'Cite what you recall by file path (repo) or as "[wiki] …"',
        "Report an empty recall as empty",
        "**circle of competence**",
        "**Verified** — backed by code",
        "**Non-obvious** — not trivially visible",
        "**Safe** — no secrets, credentials, customer PII, personal data, or raw logs.",
        "### Worth capturing",
        "### Not worth capturing",
        "Shape each entry to be useful out of context.",
    ),
    "skills/design/SKILL.md": (
        "Subagents don't read the project config themselves.",
        "and any relevant prior ADRs.",
        "The ADR in Step 3 is the record; note that it was an executive decision.",
        "The reversibility lens below finds one of them, and an approach you genuinely can't rank "
        "is another.",
        "Present the committed choice and its rationale in the phase summary, so the user can veto it.",
        "Write each ADR in the ADR home, the directory of the `artifact_homes.adr` setting.",
    ),
    "skills/implement/SKILL.md": (
        "**Reuse before writing.** Grep the codebase for an existing utility, helper, or pattern "
        "that already does this.",
        "When you integrate a dependency, **read its API surface first**.",
        "A sibling function in the same module that uses that dependency is the template to match.",
        "Consult a library-docs tool rather than trusting memory of the API.",
        "prefer the LSP tool the config names over grep-and-read.",
        "Search the code graph before you grep.",
        "graph --repo <repo> --json query <name>",
        "graph --repo <repo> node <symbol>",
        "hotspots <candidate-files> --json",
        "choose on reading alone and say so. Do not force-fit a near-match.",
    ),
}


class TestMeasuredCuts(unittest.TestCase):
    def test_the_cut_text_is_gone_and_the_unmeasured_text_stays(self):
        for rel, phrases in CUT_TEXT.items():
            text = flat((SHIPGATE / rel).read_text())
            for phrase in phrases:
                with self.subTest(file=rel, cut=phrase):
                    self.assertFalse(phrase in text, "cut")
        for rel, phrases in KEPT_TEXT.items():
            text = flat((SHIPGATE / rel).read_text())
            for phrase in phrases:
                with self.subTest(file=rel, kept=phrase):
                    self.assertTrue(phrase in text, "kept")

    def test_route_and_map_numbers_its_steps_and_their_references_in_order(self):
        text = (SHIPGATE / "skills/route-and-map/SKILL.md").read_text()
        self.assertEqual(re.findall(r"^(\d+)\. \*\*", section(text, "## Steps"), re.M),
                         ["1", "2", "3", "4"])
        body = flat(text)
        for ref in ("step 2's impact query", "step 4 records it", "(step 4)", "This is step 4's append"):
            with self.subTest(ref=ref):
                self.assertIn(ref, body)
        self.assertNotRegex(body, r"[Ss]tep 5\b")
        note = (SHIPGATE / "scripts/_journal/vocab.py").read_text()
        self.assertIn("(route-and-map step 2)", note, "the signals-missing note names the signals step")

    def test_the_safe_item_keeps_secrets_and_credentials(self):
        """The user's backstop (2026-11-29): case 39 measured the secrets part of "Safe" and left
        the suite, so this test holds the two words in the item."""
        body = flat(section((SHIPGATE / "skills/knowledge-base/SKILL.md").read_text(),
                            "## Capture (after work) — pass the quality gate first"))
        item = body[body.index("**Safe**"):body.index("### Worth capturing")]
        self.assertIn("no secrets, credentials,", item)

    def test_design_escalates_first_in_executive_mode(self):
        """C2 (ADR 0042 §1): the escalation sentence opens design's executive paragraph; #110
        names its tool."""
        body = flat(paragraph((SHIPGATE / "skills/design/SKILL.md").read_text(), "**Executive mode**"))
        self.assertTrue(body.startswith("**Executive mode** (the `autonomy` setting is `executive`): "
                                        "Escalate to the user, with `AskUserQuestion`, only in the "
                                        "cases `flow`'s executive contract names."), body[:200])

    def test_review_step_4_keeps_the_walk(self):
        """R1 (ADR 0042 §1): case 46 is repaired, and Step 4 stays whole until its repaired rows
        decide C1 (S5)."""
        body = flat(section((SHIPGATE / "skills/review/SKILL.md").read_text(),
                            "## Step 4 — Acceptance-criteria check (the issue's, not just the tasks)"))
        for phrase in ("Walk them one by one.", "point to the **concrete evidence** that it's satisfied",
                       "An assertion that it \"should\" be satisfied is not evidence.",
                       "Any criterion you can't demonstrate is **unfinished work on this issue**",
                       "The issue earns a Ready verdict only when *every* AC is demonstrably met."):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, body)

    def test_the_capture_gate_numbers_its_items_in_order(self):
        body = section((SHIPGATE / "skills/knowledge-base/SKILL.md").read_text(),
                       "## Capture (after work) — pass the quality gate first")
        self.assertEqual(re.findall(r"^(\d+)\. \*\*", body, re.M), ["1", "2", "3"])


# ADR 0045: each Workflow path copies its script into the scratchpad and passes the copy as
# `scriptPath`; the inline text is only the fallback.
WORKFLOW_COPIES = {
    "skills/review/references/workflow-path.md": ("review", "review-workflow.js"),
    "skills/flow/references/explore-workflow.md": ("flow", "explore-workflow.js"),
}


class TestWorkflowScriptCopy(unittest.TestCase):
    NOT_SET = ("`CLAUDE_PLUGIN_ROOT` is not set in Bash: write the plugin root as an absolute "
               "path, the part before `skills/` in the path you read this file from. Quote both "
               "paths.")
    CALL = ("Call `Workflow` with that copy as `scriptPath`, and with `args` (below). The tool "
            "accepts a file in the scratchpad. It refuses a bundled plugin file and any other "
            "temporary directory. On a re-run in the same session, pass the path the tool result "
            "names.")
    FALLBACK = ("If your environment names no scratchpad directory, the `cp` fails or is denied, "
                "or the tool refuses the path: Read the script, pass its full text as `script`, "
                "and record a `deviation` (journaled projects) with `kind: workflow-script-inline` "
                "and the reason in `note`.")

    def test_each_path_copies_the_script_and_does_not_read_it(self):
        for rel, (skill, script) in WORKFLOW_COPIES.items():
            with self.subTest(file=rel):
                text = flat((SHIPGATE / rel).read_text())
                self.assertIn(
                    "Copy the script; do not Read it. Run one Bash `cp` of "
                    f"`${{CLAUDE_PLUGIN_ROOT}}/skills/{skill}/references/{script}` into the "
                    "scratchpad directory that your session's environment names, as "
                    f"`shipgate-{script}`.", text)
                self.assertIn(self.NOT_SET, text)
                self.assertNotIn("Read `${CLAUDE_PLUGIN_ROOT}", text)

    def test_each_path_passes_the_copy_as_script_path(self):
        for rel in WORKFLOW_COPIES:
            with self.subTest(file=rel):
                text = flat((SHIPGATE / rel).read_text())
                self.assertIn(self.CALL, text)
                self.assertNotIn("persisted copy", text)

    def test_the_inline_text_is_only_the_fallback(self):
        for rel in WORKFLOW_COPIES:
            with self.subTest(file=rel):
                text = flat((SHIPGATE / rel).read_text())
                self.assertIn(self.FALLBACK, text)
                self.assertEqual(text.count("full text as `script`"), 1)

    def test_the_explore_fan_falls_to_the_agents_fan_only_when_the_user_refuses_the_call(self):
        text = flat((SHIPGATE / "skills/flow/references/explore-workflow.md").read_text())
        self.assertIn("If `Workflow` is unavailable or the user refuses the call, run the explorer "
                      "fan of `SKILL.md`", text)
        self.assertNotIn("the call is refused", text)


# ADR 0046, the amendment of 2026-12-24: `design` checked its Build Plan with a command from
# 0.53.0 to 0.61.2. The command and its worklog line are gone; the coverage rule stays.
class TestDesignCoverageRule(unittest.TestCase):
    RULE = ("Verify that every PRD requirement (FR-###) and success criterion (SC-###) maps to "
            "at least one task. A requirement with no task is a requirement you'll forget to "
            "build. An id that no task can build, such as a criterion an eval measures, gets a "
            "Traceability line with the reason.")

    def setUp(self):
        self.design = (SHIPGATE / "skills/design/SKILL.md").read_text()
        self.template = (SHIPGATE / "skills/design/references/worklog-template.md").read_text()

    def test_step_4_states_the_rule_once(self):
        self.assertIn(self.RULE, flat(section(self.design, "## Step 4 — Write the worklog")))
        self.assertEqual(flat(self.design).count("maps to at least one task"), 1)

    def test_the_template_shows_an_id_with_no_task(self):
        self.assertIn("- SC-002 → no task: measured by the eval",
                      section(self.template, "## Traceability"))

    def test_design_and_its_template_do_not_name_the_command_or_its_line(self):
        for name, text in (("SKILL.md", self.design), ("worklog-template.md", self.template)):
            for gone in ("links uncovered", "Uncovered ids"):
                with self.subTest(file=name, gone=gone):
                    self.assertNotIn(gone, text)


# #187: in `ask` mode, `design` writes no ADR and no worklog before the user answers the question
# of Step 2. Three passages allowed the early write, so the three places that order a write say it.
class TestDesignWaitsForTheAnswer(unittest.TestCase):
    RULE = ("**In `ask` mode, write no ADR and no worklog before the user answers that question.** "
            "An approach that the request names is a preference, not the answer, even when you agree "
            "with it: it came before your design. Put each open question that can change the design "
            "in the same dialog. A lead's answer counts as the user's. A closed dialog is no answer. "
            "With no answer, or with no question tool, end the turn with the question and write "
            "neither.")
    STEP_4 = ("In `ask` mode, this step and the ADRs of Step 3 start after the user's answer to the "
              "question of Step 2.")
    QUESTION = ("- Then ask which approach the user wants, with `AskUserQuestion`. Make a real "
                "recommendation. \"Here are three options, you decide\" wastes the analysis you just did.")
    EVENT = ("**Journaled: append `design-committed` as the worklog lands.** The form is under **Record the "
             "commit**. In `ask` mode, this too starts after the user's answer to the question of Step 2. The "
             "event records that the design and build plan exist at a path. It does not record that every "
             "one-way door is closed. An escalated one-way door stays `proposed` in its ADR, and the event's "
             "`open` list names it. The user's answer on it lands later as `gate-decision {gate: design, "
             "raised_by: user}` (a `deviation` with `kind: design-change` on a veto). Once the worklog is on "
             "disk, do not hold the event back until that answer. That leaves the status brief at the previous "
             "phase with a worklog on disk: the stuck flow the journal exists to prevent.")
    EXECUTIVE = ("**Executive mode** (the `autonomy` setting is `executive`): Escalate to the user, "
                 "with `AskUserQuestion`, only in the cases `flow`'s executive contract names. The "
                 "reversibility lens below finds one of them, and an approach you genuinely can't "
                 "rank is another. The ADR in Step 3 is the record; note that it was an executive "
                 "decision. Present the committed choice and its rationale in the phase summary, so "
                 "the user can veto it.")

    def setUp(self):
        self.design = (SHIPGATE / "skills/design/SKILL.md").read_text()

    def paragraphs(self, heading):
        return [flat(p) for p in section(self.design, heading).strip().split("\n\n")]

    def test_step_2_states_the_rule_between_the_question_and_executive_mode(self):
        step = self.paragraphs("## Step 2 — Synthesize and recommend")
        self.assertIn(self.RULE, step)
        at = step.index(self.RULE)
        self.assertTrue(step[at - 1].endswith(self.QUESTION), step[at - 1])
        self.assertTrue(step[at + 1].startswith("**Executive mode**"), step[at + 1])

    def test_step_4_opens_with_the_wait(self):
        self.assertEqual(self.paragraphs("## Step 4 — Write the worklog")[0], self.STEP_4)

    def test_the_event_waits_for_the_answer_and_not_for_a_one_way_door(self):
        """The whole paragraph: one more sentence after the wait can take the wait away."""
        lead = "**Journaled: append `design-committed` as the worklog lands.**"
        self.assertEqual(flat(paragraph(self.design, lead)), self.EVENT)

    def test_the_record_section_ties_the_event_to_the_worklog(self):
        record = flat(section(self.design, "## Record the commit (journaled projects)"))
        for tie in ("This is Step 4's append. Append `design-committed` as the worklog lands, with artifacts by path",
                    "The design is committed from your side the moment the worklog exists."):
            with self.subTest(tie=tie):
                self.assertIn(tie, record)

    def test_the_callout_names_the_one_way_door(self):
        callout = flat(paragraph(self.design, "> **Journaled project — name the stream before you start.**"))
        self.assertTrue(callout.endswith(
            "Append it as the worklog is written (Step 4), in that turn, also when an escalated one-way door "
            "still waits for the user. The Stop hook does not check it, so Step 4 is the only thing that "
            "writes it."), callout)

    def test_no_text_allows_a_write_while_the_approach_is_open(self):
        for gone in ("whether or not a fork is still awaiting the user", "every fork is closed",
                     "Do not hold the event back until the answer"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, flat(self.design))

    def test_executive_mode_reads_as_before(self):
        self.assertEqual(flat(paragraph(self.design, "**Executive mode**")), self.EXECUTIVE)


# #34 (shrunk), ADR 0047: every text that tells a session to record a `deviation` names its
# kind, and each kind the journal lists is named in a text.
DEVIATION_KIND_TEXTS = {
    "skills/flow/SKILL.md": (
        "On a stream that exists already, a `deviation` with `kind: report-to` and "
        "`report_to` records it.",
        "Record the resolution as an event (a `deviation` with `kind: record-correction`, "
        "or the phase event that was missed) before you move on.",
    ),
    "skills/implement/SKILL.md": (
        "The change lands as a worklog deviation (journaled projects: a `deviation` with "
        "`kind: design-change`).",
        "A divergence gets its own `deviation` {note, kind} event beside the worklog line.",
        "`append` refuses a `deviation` with no `kind`",
    ),
    "skills/workspace/SKILL.md": (
        '`{"note":"branch moved into a worktree .worktrees/<slug>: <why>",'
        '"kind":"branch-moved"}`',
    ),
    "skills/design/SKILL.md": ("(a `deviation` with `kind: design-change` on a veto)",),
    "skills/clarify/SKILL.md": (
        "A change after `design-committed` is a `deviation` with `kind: scope`;",
    ),
    "skills/review/references/workflow-path.md": (
        "Record a `deviation` with `kind: workflow-fallback` (journaled projects) that notes "
        "the fallback.",
    ),
    "skills/review/references/record.md": (
        "Record the fallback `deviation` (`kind: workflow-fallback`) and review again.",
    ),
    "skills/flow/references/explore-workflow.md": (
        "run the explorer fan of `SKILL.md` and record a `deviation` with "
        "`kind: workflow-fallback`.",
    ),
    "README.md": (
        "`append` refuses a `deviation` with no `kind` (ADR 0047), with `--force` too, and "
        "writes nothing.",
    ),
    "docs/glossary.md": (
        "| **deviation** | The record that the flow diverged from the plan or corrected an "
        "earlier record. It names its `kind`, a short slug (ADR 0047).",
    ),
}
# The texts a session reads for the kinds: the skills, their references and the README.
KIND_SURFACES = ("skills", "README.md", "docs/glossary.md")


class TestDeviationKindText(unittest.TestCase):
    def test_each_deviation_sentence_names_its_kind(self):
        for rel, sentences in DEVIATION_KIND_TEXTS.items():
            text = flat((SHIPGATE / rel).read_text())
            for sentence in sentences:
                with self.subTest(file=rel, sentence=sentence[:50]):
                    self.assertIn(sentence, text)

    def test_each_listed_kind_is_named_in_a_text(self):
        from test_journal import load_journal_module
        kinds = load_journal_module().EVENT_SHAPES["deviation"]["open_values"]["kind"]
        texts = []
        for rel in KIND_SURFACES:
            path = SHIPGATE / rel
            files = sorted(path.rglob("*.md")) if path.is_dir() else [path]
            texts += [f.read_text() for f in files]
        corpus = "\n".join(texts)
        for kind in kinds:
            with self.subTest(kind=kind):
                self.assertRegex(corpus, r"kind: ?`?%s\b|\"kind\":\"%s\"|`%s`" % ((kind,) * 3))

    def test_the_adr_names_the_rule(self):
        adr = flat(next((SHIPGATE / "docs/adr").glob("0047-*.md")).read_text())
        self.assertIn("# 0047. A deviation names its kind", adr)
        self.assertIn("`--force` does not waive it", adr)
        self.assertIn("Any other short slug is accepted.", adr)


# #106: the one path to a commit go. The journal answers the request, so no text checks for a
# commit go first.
COMMIT_GO_RULE = ("**Record the go request first, and read the answer before you open a "
                  "question.**")


class TestCommitGoInForceText(unittest.TestCase):
    def test_implement_and_record_state_the_rule(self):
        homes = {
            "implement": flat(section(skill_text("implement"), "## Committing")),
            "record": review_go(),
        }
        for home, text in homes.items():
            with self.subTest(home=home):
                self.assertIn(COMMIT_GO_RULE, text)
                self.assertIn("Send the request on its own: one call, in no message with the "
                              "question.", text)
                self.assertIn("When the request lands, ask", text)
                self.assertIn("When the journal refuses it because a commit go is in force "
                              "(exit 4, the in-force refusal), commit now and ask nothing.",
                              text)
                self.assertNotIn("go.commit", text)
                self.assertNotIn("ask no new one", text)

    def test_every_new_question_still_needs_a_request(self):
        self.assertIn("Every new question needs a new go request.", review_go())

    def test_the_other_texts_agree(self):
        texts = {
            "skills/flow/references/epic-mode.md":
                "Record the go request first, on its own: when it lands, ask, and when the "
                "journal refuses it because a commit go is in force, commit now and ask "
                "nothing.",
            "README.md":
                "The flow records a `go-requested` event first, on its own, and reads the answer "
                "before it opens a question. When the request lands, it asks with "
                "`AskUserQuestion` under the header `Commit` or `Publish`, the gate word as the "
                "first option. When the journal refuses the request because a commit go is in "
                "force, the flow commits and asks nothing.",
            "docs/glossary.md":
                "The flow records the *go request* first, on its own. When the request lands, the "
                "flow asks. When this refusal answers, the flow commits and asks nothing.",
        }
        for rel, sentence in texts.items():
            with self.subTest(file=rel):
                text = flat((SHIPGATE / rel).read_text())
                self.assertIn(sentence, text)
                self.assertNotRegex(text, r"asks? no new (one|commit go)")

    def test_the_prd_carries_the_text_rule(self):
        prd = flat((SHIPGATE / "docs/prd/commit-go-scope.md").read_text())
        self.assertIn("- **FR-002** — With `task`, a commit go lasts as today: until the "
                      "stream's next `task-done`. While it is in force, the flow asks no new "
                      "commit go (the text rule, shipped in 0.54.0).", prd)
        self.assertIn("- **FR-011** — With `build`, the flow asks the commit go once, at the "
                      "build's first commit: the build-scope form of the text rule of FR-002.",
                      prd)
        self.assertIn("2026-12-07 — The text rule of FR-002 shipped in 0.54.0, ahead of the "
                      "build.", prd)


class TestWhenAGoEndsText(unittest.TestCase):
    """#106, ADR 0023 amendment B: each text that teaches the go says when it ends, what one
    commit go covers, and what a scope change does."""

    @classmethod
    def setUpClass(cls):
        cls.implement = flat(section(skill_text("implement"), "## Committing"))
        cls.record = review_go()
        cls.epic = flat((SHIPGATE / "skills/flow/references/epic-mode.md").read_text())
        cls.readme = flat((SHIPGATE / "README.md").read_text())
        cls.glossary = flat((SHIPGATE / "docs/glossary.md").read_text())

    def flow_texts(self):
        return {"implement": self.implement, "record": self.record, "epic-mode": self.epic}

    def each(self, texts, *phrases):
        for home, text in texts.items():
            for phrase in phrases:
                with self.subTest(home=home, phrase=phrase[:60]):
                    self.assertIn(phrase, text)

    def test_each_text_that_names_the_header_names_the_first_option(self):
        """The recorder takes the gate word as a clicked go, and no other label such as `Go`. A
        session that loads one text only must read that there."""
        confirming = ("ask one confirming question with the same header and the gate word as the "
                      "first option")
        for home, text, sentence in (
            ("implement", self.implement, "ask with the header `Commit`. The first option is the "
                                          "gate word: `Commit`."),
            ("record", self.record, "The header is the gate: `Commit` or `Publish`. The first "
                                    "option is the gate word: `Commit` or `Publish`."),
            ("record", self.record, confirming),
            ("epic-mode", self.epic, "ask with the gate as the header and the gate word as the "
                                     "first option"),
            ("epic-mode", self.epic, confirming),
        ):
            with self.subTest(home=home, sentence=sentence):
                self.assertIn(sentence, text)

    def test_a_publish_go_in_force_needs_no_commit_request(self):
        """The one exception of the path (ADR 0023 §1): it holds with `task` and `build` only
        (FR-016, FR-022), so no text states it without the two values."""
        self.each(
            {"implement": self.implement, "record": self.record},
            "With `commit_go: task` or `build`, a commit needs no go request while the user's "
            "publish go is in force: the publish go covers it. The publish go is in force when "
            "`go.publish.kind` is `authorized` in `journal.py position --stream <branch> "
            "--json`.")
        self.assertIn("so no check for a commit go comes before it.", self.record)
        self.each(
            {"epic-mode": self.epic},
            "With `commit_go: task` or `build`, a commit needs no go request while the publish "
            "go is in force.")
        self.each(
            {"README": self.readme},
            "With `commit_go: task` or `build`, a commit needs no go request while your publish "
            "go is in force: the publish go covers it.")
        for home, text in {**self.flow_texts(), "README": self.readme}.items():
            with self.subTest(home=home, claim="stated once"):
                self.assertEqual(text.count("needs no go request"), 1)
        self.assertIn("append a `go-requested` for the commit gate before each commit, with one "
                      "exception (form: `review`, **The user's go**).", self.implement)

    def test_commit_asks_also_under_a_publish_go(self):
        """FR-016: with `commit`, the flow asks before each commit."""
        self.each(
            {"implement": self.implement, "record": self.record},
            "With `commit`, ask before each commit, also while a publish go is in force: the "
            "journal takes every request.")
        self.each(
            {"README": self.readme},
            "With `commit`, the flow asks before each commit, also while a publish go is in "
            "force, and the journal takes every request.")

    def test_the_flow_texts_say_when_a_go_ends(self):
        self.each(
            self.flow_texts(),
            "A go ends at the stream's next `task-done`. It also ends when the stream is "
            "suspended, finished or started again, and when the user answers a later question "
            "at that gate with anything but an exact go.",
            "Such a reply to a commit question ends an older publish go too.")

    def test_the_readme_and_the_glossary_say_when_a_go_ends(self):
        self.each(
            {"README": self.readme},
            "A go ends at the stream's next `task-done`.",
            "when the stream is suspended, finished or started again (`flow-suspended`, "
            "`flow-completed`, `flow-abandoned`, a new `flow-started`)",
            "when you answer a later question at that gate with anything but an exact go",
            "Such a reply to a commit question ends an older publish go too.")
        self.each(
            {"glossary": self.glossary},
            "It ends at the stream's next `task-done`, when the stream is suspended, finished or "
            "started again, and when the user answers a later question at that gate with "
            "anything but an *exact go*; such a reply to a commit question ends an older publish "
            "go too.",
            "It authorizes nothing, and it can end an older *go*.",
            "| **in-force refusal** |")

    def test_the_texts_say_when_a_build_scope_go_ends(self):
        self.each(
            {**self.flow_texts(), "README": self.readme, "glossary": self.glossary},
            "With `commit_go: build`, a commit go given in implement does not end at a "
            "`task-done`: it ends when the stream leaves implement, or at a `deviation` of kind "
            "`scope` or `plan-change`.")

    def test_an_open_mr_ends_no_go(self):
        self.each(
            {**self.flow_texts(), "README": self.readme, "glossary": self.glossary},
            "An open MR/PR ends no go, so one go covers every repository of a change.")

    def test_the_texts_name_the_three_values(self):
        self.each(
            {"implement": self.implement, "record": self.record},
            "With `task`, the default, it covers every commit until the stream's next "
            "`task-done`.",
            "With `build`, a go given in implement covers the build's commits.",
            "The question at the build's first commit names the plan's commit groups (\"Commit "
            "C1 to C7 as the plan lists them?\"), or the task ids of each commit when the plan "
            "names no groups.")
        self.each(
            {"README": self.readme},
            "With `task`, the default, it covers every commit until the stream's next "
            "`task-done`.",
            "With `build`, a go you give in implement covers the build's commits.",
            "(\"Commit C1 to C7 as the plan lists them?\"), or the task ids of each commit when "
            "the plan names no groups.")

    def test_the_readme_settings_row_matches_the_schema(self):
        prop = json.loads((SHIPGATE / "settings.schema.json").read_text())["properties"].get(
            "commit_go", {})
        row = next((line for line in (SHIPGATE / "README.md").read_text().splitlines()
                    if line.startswith("| `commit_go` |")), "")
        cells = [cell.strip() for cell in row.strip("|").split(" | ")]
        self.assertEqual(len(cells), 5, row)
        self.assertEqual(re.findall(r"`(\w+)`", cells[1]), prop["enum"])
        self.assertEqual(cells[2], f"`{prop['default']}`")
        self.assertEqual(cells[4], prop["x-scope"])
        for home, text in {"README": cells[3], "schema": prop["description"]}.items():
            with self.subTest(home=home):
                self.assertIn("every commit until the stream leaves implement or its scope "
                              "changes", text)

    def test_the_readme_says_the_project_file_wins(self):
        self.each(
            {"README": self.readme},
            "As for every setting, the project's settings file wins over your own file: a "
            "project that sets `build` overrides a `commit` in your user file.")

    def test_a_wider_request_lands_under_build(self):
        """FR-019."""
        self.each(
            {"README": self.readme, "glossary": self.glossary},
            "With `build`, a request in implement still lands when only a task-scope go is in "
            "force, because the new go covers more.")

    def test_several_streams_append_one_by_one(self):
        self.assertIn("For several streams, append the requests one by one, not in one "
                      "`--batch`. Leave a refused stream out of the question's options: its "
                      "commit passes already.", self.record)

    def test_implement_records_a_scope_change(self):
        text = (SHIPGATE / "skills/implement/SKILL.md").read_text()
        self.assertIn("If the plan's tasks or files change after a go that covers the build, "
                      "record a scope change: a `deviation` of kind `scope` or `plan-change`. It "
                      "ends the go, and the next commit asks again.",
                      flat(section(text, "## When to stop and reconsider")))
        self.assertIn("With `commit_go: build`, a row of kind `scope` or `plan-change` ends the "
                      "commit go", flat(section(text, "## Record each task (journaled projects)")))

    def test_the_readme_carries_the_plain_sentences(self):
        """FR-023 and FR-031."""
        self.each(
            {"README": self.readme},
            "Until you set `commit_go: commit`, the in-force refusal wins over an instruction in "
            "words that asks for a go per commit.",
            "A reply to a later question at that gate ends the older go when it is not an exact "
            "go, also a reply about something else.",
            "After a \"no\" to a commit question, the push asks again too.")

    def test_the_publish_texts_say_in_force(self):
        self.each(
            {"security-review": flat((SHIPGATE / "skills/review/references/security-review.md")
                                     .read_text())},
            "A publish go covers the push while it is in force")
        self.each({"epic-mode": self.epic}, "or the publish go is in force.")
        self.each({"README": self.readme}, "or the user's publish go, still in force")
        self.each({"publish": flat((SHIPGATE / REVIEW_PUBLISH).read_text())},
                  "the user's publish go is in force, *before* the push and the MR/PR.")
        self.each({"setup": flat((SHIPGATE / "skills/setup/SKILL.md").read_text())},
                  "until the user's go is in force (ADR 0023).")
        self.each({"glossary": self.glossary}, "until a go for it is in force on the stream.")

    def test_review_says_the_publish_go_is_in_force(self):
        self.each(
            {"review": flat(section((SHIPGATE / "skills/review/SKILL.md").read_text(),
                                    "## Standing rules"))},
            "the stream holds one of two events: a `review-verdict` with `verdict: ready` after "
            "its last `task-done` that was not forced, or the user's publish go, still in force.",
            "unless the user's publish go is in force.")

    def test_retro_names_the_setting(self):
        row = next(line for line in (SHIPGATE / "skills/retro/SKILL.md").read_text().splitlines()
                   if "`go.streams_by_commit_gos`" in line)
        self.assertIn("`commit_go: build`", row)
        self.assertIn("Leave out a journal that sets `commit_go: commit`.", row)


class TestAsksNameTheTool(unittest.TestCase):
    """#110: an ask in skill text names `AskUserQuestion`, by mode where the executive contract
    decides, and a session that a lead's brief started asks that lead."""

    def phrases(self, rel: str, present: tuple[str, ...], *, gone: tuple[str, ...] = ()):
        text = flat((SHIPGATE / rel).read_text())
        for phrase in present:
            with self.subTest(file=rel, phrase=phrase):
                self.assertIn(phrase, text)
        for phrase in gone:
            with self.subTest(file=rel, gone=phrase):
                self.assertFalse(phrase in text, f"{rel}: the old ask is gone: {phrase}")

    def test_workspace_confirms_a_new_branch_by_mode(self):
        self.phrases("skills/workspace/SKILL.md", (
            "**Never silently operate on the checked-out branch. Before you switch or create a "
            "branch, follow step 5.**",
            "5. **Propose, then ask or decide by mode.** State the proposal in one line:",
            "In `ask` mode, ask with `AskUserQuestion` before `git switch -c`. In `executive` "
            "mode, decide: state that line, create the branch and record a `gate-decision` in "
            "the append of **Record the start**.",
            "Infer it from the work. Step 5 proposes it with the branch.",
            "names the branch by the repo's convention, proposes it before switching,",
        ), gone=("Always confirm before switching or creating a branch.",
                 "Wait for confirmation before `git switch -c`.", "confirm it as step 5 says",
                 "step 5 confirms it", "confirms before switching"))

    def test_workspace_asks_in_both_modes_for_the_users_work(self):
        self.phrases("skills/workspace/SKILL.md", (
            "If switching would disturb a dirty tree, surface that and stop. Ask the user with "
            "`AskUserQuestion` whether to stash, commit or decide otherwise, in both autonomy "
            "modes.",
            "Ask the user with `AskUserQuestion` before you ever do so, in both autonomy modes.",
            "Offer it with `AskUserQuestion`, in both autonomy modes.",
            "It moves only on the user's yes to an `AskUserQuestion`, in both autonomy modes.",
            "Then **stop and ask** with `AskUserQuestion`.",
        ), gone=("Let the user stash/commit/decide.", "Confirm explicitly with the user",
                 "same proposal and confirmation as a new branch"))

    def test_the_command_confirms_the_branch_by_mode(self):
        self.phrases("commands/shipgate.md",
                     ("Ask or decide the branch by mode, as `workspace` step 5 says.",),
                     gone=("Confirm before switching.", "Confirm the branch by mode"))

    def test_design_asks_the_approach_with_the_dialog(self):
        self.phrases("skills/design/SKILL.md", (
            "- Then ask which approach the user wants, with `AskUserQuestion`. Make a real "
            "recommendation.",
            "Escalate to the user, with `AskUserQuestion`, only in the cases `flow`'s "
            "executive contract names.",
        ))

    def test_structured_debug_prints_the_plan_then_asks_with_the_dialog(self):
        self.phrases("skills/structured-debug/SKILL.md", (
            "Print the plan with its trade-offs as a message. Then ask for approval with "
            "`AskUserQuestion`, in both autonomy modes. Edit only after the yes.",
            "6. **Plan the fix.** Print the candidate fix(es) as a message, with their risk and "
            "the verification steps. Recommend one. Then ask for approval with "
            "`AskUserQuestion`. The edit happens only after the yes, never before it.",
            "and ask the user's go-ahead with `AskUserQuestion`.",
            "Like any outward-facing post, it needs the user's go-ahead, asked with "
            "`AskUserQuestion`.",
        ), gone=("Ask, and end the turn.", "The edit happens in the turn after the yes",
                 "Ask for approval and stop."))
        self.assertIn("**Do not change code until the user approves the fix plan.**",
                      flat((SHIPGATE / "skills/structured-debug/SKILL.md").read_text()))

    def test_route_and_map_confirms_the_map_by_mode(self):
        self.phrases("skills/route-and-map/SKILL.md", (
            "Produce the map below. In `ask` mode, confirm it with the user through "
            "`AskUserQuestion` before exploring. In `executive` mode, go on unless the "
            "executive contract escalates it.",
        ), gone=("Produce the map below and confirm it with the user before exploring.",))

    def test_the_epic_go_ahead_and_the_close_out_asks_name_the_tool(self):
        self.phrases("skills/flow/references/epic-mode.md", (
            "Ask for the go-ahead to start the next issue with `AskUserQuestion`, in both "
            "autonomy modes; the commit and publish gos below keep their own dialog.",
        ))
        self.phrases("skills/flow/references/close-out.md", (
            "A step git refuses stops: quote git and ask the user with `AskUserQuestion`.",
            "observe, show the proposals, and after one `AskUserQuestion` (header `Sweep`) run "
            "the printed `--apply`.",
        ), gone=("after one confirmation run",))

    def test_setup_asks_and_offers_with_the_dialog(self):
        self.phrases("skills/setup/SKILL.md", (
            "offer once in this run, with `AskUserQuestion`, to write the answers that are "
            "personal:",
            "Recommend accordingly, and let the user choose with `AskUserQuestion`.",
            "Offer a different journal location with `AskUserQuestion`.",
        ))
        update = (SHIPGATE / "skills/setup/references/update-mode.md").read_text()
        top = flat(update[: update.index("1. **Show what exists.**")])
        self.assertIn("Each ask and each offer in this file is an `AskUserQuestion`. Print the "
                      "diff or the note it is about as a message right before it.", top)

    def test_a_lead_started_session_asks_its_lead(self):
        body = flat(section((SHIPGATE / "skills/flow/SKILL.md").read_text(),
                            "## Always-on disciplines"))
        self.assertIn("A session that a lead's brief started reports to that lead, not to the "
                      "user. It asks that lead every question too, in place of "
                      "`AskUserQuestion`.", body)

    def test_the_lead_rule_overrides_every_dialog_sentence(self):
        """#150: a phase skill's "in both autonomy modes" does not override the lead rule; the
        commit and publish gos stay with the user."""
        body = flat(section((SHIPGATE / "skills/flow/SKILL.md").read_text(),
                            "## Always-on disciplines"))
        self.assertIn("The lead rule overrides every `AskUserQuestion` that a shipgate skill "
                      "names, \"in both autonomy modes\" included. The commit and publish gos "
                      "stay with the user, and the lead asks for them.", body)

    def test_flow_keeps_the_glossary_term_very_mechanical(self):
        """The #150 size cuts keep the glossary term (docs/glossary.md, "very mechanical")."""
        body = flat(section((SHIPGATE / "skills/flow/SKILL.md").read_text(),
                            "## Always-on disciplines"))
        self.assertIn("only very mechanical sub-work sinks to Sonnet.", body)

    def test_flow_keeps_the_two_restored_clauses(self):
        """#150 fix round: the user restored two of the size cuts word for word (35840e7)."""
        body = flat(section((SHIPGATE / "skills/flow/SKILL.md").read_text(),
                            "## Always-on disciplines"))
        for phrase in ("a phase-owning event may write its implied `phase-entered` too, and that "
                       "transition moves the version as well.",
                       "may map phases to actual lens skills to invoke (typically the early, "
                       "judgment-dense phases: clarify, design)."):
            with self.subTest(phrase=phrase[:40]):
                self.assertIn(phrase, body)


class TestRetroContextLine(unittest.TestCase):
    """#150: since 0.56.0 the journal records the maximum context; the retro does not count it."""

    def test_step_5_names_where_the_maximum_context_is_counted(self):
        step = flat(section((SHIPGATE / "skills/retro/SKILL.md").read_text(),
                            "### 5. Name what the counts cannot show"))
        self.assertIn("**The maximum context of a flow session.** The retro does not count it. "
                      "`journal.py stats` prints its median, and the user runs that command, not "
                      "the retro.", step)
        self.assertNotIn("The journal does not record it yet", step)

    def test_the_readme_says_where_measure_4_is_counted(self):
        journal = flat(section((SHIPGATE / "README.md").read_text(), "## Flow journal"))
        self.assertIn("The command does not count measure 4, the maximum context of a flow "
                      "session. `journal.py stats` prints its median, and the user runs that "
                      "command, not the retro.", journal)
        self.assertNotIn("is in no journal yet", journal)


# ADR 0056 point 1 (FR-019, SC-005): the lead's rules, in a skill that only the user starts.
LEAD_SKILL = "skills/lead/SKILL.md"
LEAD_BODY_CHARS = (3000, 4500)
# One anchor phrase per rule of the skill, as `flat` reads it.
LEAD_ANCHORS = {
    "never on its own": (
        "Without the user's word, the lead never starts a session and never spends.",
        "Without the user's go, it never merges, tags or publishes.",
        "It never records a go: only the user and the recorder hook record one (ADR 0023).",
        "It never rules a fork that the executive contract escalates.",
        "It never types product code, and it never writes in another session's worktree.",
    ),
    "the first act after a resume": (
        "After a start, a `/clear` or a resume, the lead's first act is the handoff",
    ),
    "the handoff first": (
        "`journal.py handoff --stream <lead>`, before its own notes.",
        "Its own notes hold only what the journal cannot hold.",
    ),
    "a fresh lead session": (
        "A shipgate line after a `next-step` append says when the context is past the "
        "threshold.",
    ),
    "the open lead stream": ("Find the open lead stream.",),
    "the first row binds": ("The session's first row on the lead stream binds the session to it.",),
    "one worktree and one stream per issue": ("Each issue gets one worktree and one stream.",),
    "brief rule 1": ("The brief is its whole context.",),
    "brief rule 2": ("Every question goes to the lead, never to the user.",),
    "brief rule 3": ("A relayed decision goes in as `--actor orchestrator` with `raised_by: user`, "
                     "never at gate `commit` or `publish`.",),
    "brief rule 4": ("A design session and a build session are separate sessions on one stream.",),
    "report to": ("It also carries `report_to`: the lead and the command the brief gives to reach "
                  "the lead.",),
    "the relay": (
        "The consequential forks go to the user in one `AskUserQuestion` dialog. The lead rules "
        "the routine ones.",
        "Never record a relay or a ruling at gate `commit` or `publish`.",
    ),
    "the go and the merge": (
        "read the orchestrator skill's close-out",
        "The project's own checks before a merge are project config.",
    ),
    "keep the record": ("The plan is a `next-step` with no `stream` and the plan file in `refs`.",),
    "a fresh lead session only when it is long": (
        "At each idle point the lead records a `next-step`.",
        "It suggests a fresh lead session to the user only when the session is long: its "
        "context is past the `handoff` threshold, or it was compacted.",
    ),
}
# The plugin text the go and the merge point at: the go request with its digest, and the
# orchestrator skill's close-out. A rename of the orchestrator skill keeps the tail.
LEAD_POINTERS = ("skills/review/references/record.md", "/references/close-out.md")
# The plugin names no terminal tool (#138 Constraints): `report_to` stays a free string.
TERMINAL_TOOLS = ("hc", "herdr", "tmux", "zellij", "wezterm", "kitty", "iterm", "screen -",
                  "send-keys")
# The repository is public: the forms of astrolabe's private-name test. PANDORA_PRIVATE_NAMES
# (comma-separated, set in a shell, never committed) adds the names of private projects.
PRIVATE_FORMS = {
    "home path": re.compile(r"(?:/(?:Users|home)/|~/|[A-Z]:\\Users\\)[A-Za-z.]"),
    "email": re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}\b"),
    "url": re.compile(r"https?://"),
    "host name": re.compile(r"\b[a-z0-9-]+\.(?:com|net|org|io|dev|ai|co|app)\b"),
    "tracker key": re.compile(r"\b[A-Z][0-9A-Z]{1,9}-[0-9]+\b"),
    "merge request": re.compile(r"(?<![\w!])![0-9]+\b"),
}


def skill_body(rel: str) -> str:
    """The text after a skill's frontmatter, split as `frontmatter` splits it."""
    return (SHIPGATE / rel).read_text().split("---\n", 2)[2]


class TestLeadSkill(unittest.TestCase):
    """ADR 0056 (FR-019, SC-005): the lead skill only the user starts."""

    def text(self) -> str:
        return (SHIPGATE / LEAD_SKILL).read_text()

    def test_the_model_never_loads_it(self):
        meta = frontmatter("lead")
        self.assertEqual(meta.get("name"), "lead")
        self.assertEqual(meta.get("disable-model-invocation"), "true")
        self.assertIn("Run it as `/shipgate:lead`", meta.get("description", ""))

    def test_the_body_is_3000_to_4500_characters(self):
        low, high = LEAD_BODY_CHARS
        size = len(skill_body(LEAD_SKILL))
        self.assertGreaterEqual(size, low, f"body: {size} characters")
        self.assertLessEqual(size, high, f"body: {size} characters")

    def test_each_rule_has_its_anchor_phrase(self):
        text = flat(self.text())
        for rule, phrases in LEAD_ANCHORS.items():
            for phrase in phrases:
                with self.subTest(rule=rule, phrase=phrase[:50]):
                    self.assertIn(phrase, text)

    def test_the_go_and_the_merge_point_at_skill_files(self):
        paths = [p.rstrip(".") for p in PLUGIN_PATH.findall(self.text())]
        for tail in LEAD_POINTERS:
            with self.subTest(pointer=tail):
                found = [p for p in paths if p.endswith(tail)]
                self.assertEqual(len(found), 1, f"one pointer ends with {tail}: {found}")
                self.assertTrue(found[0].startswith("skills/"), found[0])
                self.assertTrue((SHIPGATE / found[0]).is_file(), found[0])

    def test_it_names_no_terminal_tool(self):
        text = self.text()
        for tool in TERMINAL_TOOLS:
            pattern = r"\b" + re.escape(tool) + (r"\b" if tool[-1].isalnum() else "")
            with self.subTest(tool=tool):
                self.assertIsNone(re.search(pattern, text, re.I))

    def test_it_carries_no_private_form(self):
        text = self.text()
        for kind, pattern in PRIVATE_FORMS.items():
            with self.subTest(form=kind):
                self.assertEqual(pattern.findall(text), [])
        names = [n.strip().lower() for n in os.environ.get("PANDORA_PRIVATE_NAMES", "").split(",")
                 if n.strip()]
        self.assertEqual([n for n in names if n in text.lower()], [])

    def test_the_forms_catch_what_they_name(self):
        """The patterns are live: each catches a sample of its form."""
        samples = {
            "home path": "/" + "Users/alice", "email": "dev" + "@" + "shop.example" + ".org",
            "url": "https" + "://x", "host name": "shop" + ".example" + ".com",
            "tracker key": "ABC" + "-123", "merge request": "see " + "!" + "42",
        }
        for kind, sample in samples.items():
            with self.subTest(form=kind):
                self.assertTrue(PRIVATE_FORMS[kind].search(sample))
        for tool in ("tmux", "screen -S", "iTerm", "send-keys"):
            with self.subTest(tool=tool):
                self.assertTrue(any(re.search(r"\b" + re.escape(t) + (r"\b" if t[-1].isalnum() else ""),
                                              tool, re.I) for t in TERMINAL_TOOLS))


if __name__ == "__main__":
    unittest.main()
