"""The form of the two changelogs (#59, ADR 0057).

An entry is for a person who upgrades. The rules are FR-001 to FR-018 of
`shipgate/docs/prd/readable-changelog.md`; the root `CLAUDE.md` states the form for a session
that adds a release. These tests pin the form, never a sentence of a changelog.
"""

import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import json
import re
import unittest
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PLUGINS = ("shipgate", "shipgate-hud")

WEB = "https://github.com/worm2fed/pandora/"
GROUPS = ["Upgrade", "Added", "Changed", "Fixed", "Removed"]
NO_TAG = "*The versions below have no tag.*"
MAX_BULLETS = 12
MAX_CHARS = 300  # a paragraph or a bullet, its links left out
MAX_LINE = 100
# plugin -> version -> the exact number of bullets of an entry whose upgrade facts do not fit
# MAX_BULLETS. The worklog of the release says why.
OVER_CAP = {"shipgate": {}, "shipgate-hud": {}}
# plugin -> its oldest version with a tag: the no-tag line stands below this entry.
OLDEST_TAGGED = {"shipgate": "0.18.0", "shipgate-hud": "0.12.0"}

HEADING = re.compile(r"^## (\d+\.\d+\.\d+) — (\d{4}-\d{2}-\d{2})$", re.M)
# What Markdown reads as a heading: `#` with up to three spaces before it, or an underline.
ANY_HEADING = re.compile(r" {0,3}(#{1,6}(\s|$)|(=+|-{2,})\s*$)")
GROUP = re.compile(r"\*\*(\w+)\*\*")
GROUP_LABEL = re.compile(rf"\*\*({'|'.join(GROUPS)})\b")  # also `**Upgrade:** text`
# In Markdown, a numbered list below a text line starts with 1: `12. Then` is a wrapped sentence.
LIST_ITEM = re.compile(r"\s*([-*+]|1[.)])(\s|$)")
DEFINITION = re.compile(r"\[([^\]]+)\]: (\S+)$")
CODE = re.compile(r"(`+).+?\1")
CODE_OR_LABEL = re.compile(r"(?P<ticks>`+).+?(?P=ticks)|\[(?P<label>[^\[\]]+)\]")
OLD_LINK = re.compile(r"\[the changelog as of (\d+\.\d+\.\d+)\]\[old\]")
ISSUE = re.compile(r"#(\d+)")
COMMIT = re.compile(r"commit ([0-9a-f]{7})")
ADR = re.compile(r"((?:\w+ )?ADR) (\d{4})")
# How a plugin's changelog names an ADR: the label's prefix -> the plugin that holds the ADR.
ADR_HOMES = {"shipgate": {"ADR": "shipgate", "HUD ADR": "shipgate-hud"},
             "shipgate-hud": {"HUD ADR": "shipgate-hud", "shipgate ADR": "shipgate"}}


def one_line(text):
    return " ".join(text.split())


def target_form(name, plugin):
    """The pattern of a label's target, or None when the name is no label of this plugin."""
    web = re.escape(WEB)
    issue, commit, adr = (kind.fullmatch(name) for kind in (ISSUE, COMMIT, ADR))
    if issue:
        return f"{web}issues/{issue[1]}"
    if commit:
        return f"{web}commit/{commit[1]}[0-9a-f]{{33}}"
    if adr and adr[1] in ADR_HOMES[plugin]:
        home = ADR_HOMES[plugin][adr[1]]
        folder = "" if home == plugin else f"{web}blob/main/{home}/"
        return rf"{folder}docs/adr/{adr[2]}-[\w-]+\.md"
    return None


def split_labels(text, plugin):
    """(What a reader reads, the link labels). The first has no label and no comma between two
    labels. Code spans stay in it, and what looks like a label in a code span is none."""
    found = []

    def take(match):
        if match["label"] and target_form(match["label"], plugin):
            found.append(match["label"])
            return "\0"
        return match[0]

    kept = CODE_OR_LABEL.sub(take, one_line(text))
    return one_line(re.sub(r"\s*\0(,\s*(?=\0))?", "", kept)), found


def blocks(lines):
    """The runs of lines between blank lines."""
    found = [[]]
    for line in lines:
        if line.strip():
            found[-1].append(line)
        elif found[-1]:
            found.append([])
    return [block for block in found if block]


def is_paragraph(block):
    return not any(GROUP_LABEL.match(line) or LIST_ITEM.match(line) for line in block)


def reference_problems(read):
    """A reference in a text whose labels are gone."""
    bare = CODE.sub("", read)
    if re.search(r"(?<!\w)#\d|\bADR \d|https?://", bare):
        yield f"a reference outside a label: {read[:50]}"
    elif "[" in bare or "]" in bare:
        yield f"a bracket that is no label: {read[:50]}"


def prose_problems(read):
    """The paragraph or one bullet of an entry, its labels left out."""
    if not read:
        yield "an empty paragraph or bullet"
    if len(read) > MAX_CHARS:
        yield f"{len(read)} characters, more than {MAX_CHARS}: {read[:50]}"
    yield from reference_problems(read)


def entry_problems(parts, plugin, listed):
    """The blocks below one version heading; `listed` is the entry's number in OVER_CAP, or None.
    Returns (problems, labels)."""
    if not parts or not is_paragraph(parts[0]):
        return ["no paragraph of its own below the heading"], []
    bad = []
    read, own = split_labels(" ".join(parts[0]), plugin)
    used = list(own)
    if not own:
        bad.append("the paragraph has no link")
    bad += prose_problems(read)

    names, bullets = [], []
    for part in parts[1:]:
        group = GROUP.fullmatch(part[0])
        if not group:
            bad.append(f"neither a group nor its bullets: {part[0][:50]}")
            continue
        names.append(group[1])
        if len(part) == 1:
            bad.append(f"the group {group[1]} has no bullet")
        for n, line in enumerate(part[1:]):
            if line.startswith("- "):
                bullets.append(line[2:])
            elif n and line.startswith("  ") and not LIST_ITEM.match(line):
                bullets[-1] += line
            else:
                bad.append(f"neither a group nor its bullets: {line[:50]}")
                break
    if names != [name for name in GROUPS if name in names]:
        bad.append(f"groups {names}, not {GROUPS} in this order, each once")
    for bullet in bullets:
        read, found = split_labels(bullet, plugin)
        repeated = sorted(set(found) & set(own))
        if repeated:
            bad.append(f"a bullet repeats the link {repeated[0]} of its paragraph")
        used += found
        bad += prose_problems(read)
    if listed is None and len(bullets) > MAX_BULLETS:
        bad.append(f"{len(bullets)} bullets, more than {MAX_BULLETS}")
    if listed is not None and not MAX_BULLETS < len(bullets) == listed:
        bad.append(f"in OVER_CAP as {listed}, with {len(bullets)} bullets")
    return bad, used


def target_problem(name, target, plugin):
    """What is wrong with the definition of a label, or None."""
    form = target_form(name, plugin)
    if form is None:
        return "is no known kind of label"
    if not re.fullmatch(form, target):
        return f"goes to {target}"
    on_main = f"{WEB}blob/main/"
    if target.startswith(on_main):
        path = REPO / target[len(on_main):]
    elif target.startswith(WEB):
        return None
    else:
        path = REPO / plugin / target
    return None if path.is_file() else f"goes to no file: {target}"


def problems(text, plugin, over_cap, oldest_tagged):
    """Each way in which a changelog's text leaves the form, as a list of messages."""
    lines = text.rstrip("\n").split("\n")
    definitions = []
    while lines and (not lines[-1].strip() or DEFINITION.match(lines[-1])):
        line = lines.pop()
        if line.strip():
            definitions.append(DEFINITION.match(line).groups())

    bad = []
    if not lines or lines[0] != "# Changelog":
        bad.append("title: the first line is not `# Changelog`")
    bad += [f"line {n}: {len(line)} characters, more than {MAX_LINE}"
            for n, line in enumerate(lines, 1) if len(line) > MAX_LINE]
    starts = [n for n, line in enumerate(lines) if n and ANY_HEADING.match(line)]
    wrong = [f"heading: not `## <version> — <date>`: {lines[n][:50]}" for n in starts
             if not HEADING.fullmatch(lines[n])]
    if wrong or not starts:  # with no true list of the entries, each later message is noise
        return bad + (wrong or ["heading: no `## <version> — <date>` in the file"])

    used, versions, days, no_tag_below = set(), [], [], []
    header = blocks(lines[1:starts[0]])
    if len(header) != 1 or not is_paragraph(header[0]):
        bad.append("header: not one paragraph")
    header = one_line(" ".join(lines[1:starts[0]]))
    old = OLD_LINK.search(header)
    if old:
        used.add("old")
    else:
        bad.append("header: no link to the old text")
    read, found = split_labels(OLD_LINK.sub("", header), plugin)
    used.update(found)
    bad += [f"header: {message}" for message in reference_problems(read)]

    for start, end in zip(starts, starts[1:] + [len(lines)]):
        version, day = HEADING.fullmatch(lines[start]).groups()
        try:
            date.fromisoformat(day)
        except ValueError:
            bad.append(f"{version}: {day} is no date")
        versions.append(version)
        days.append(day)
        parts = blocks(lines[start + 1:end])
        if parts and parts[-1] == [NO_TAG]:
            parts.pop()
            no_tag_below.append(version)
        found, names = entry_problems(parts, plugin, over_cap.get(version))
        bad += [f"{version}: {message}" for message in found]
        used.update(names)
    bad += [f"order: {b} below {a}" for a, b in zip(versions, versions[1:])
            if tuple(map(int, b.split("."))) >= tuple(map(int, a.split(".")))]
    bad += [f"order: the date {b} below {a}" for a, b in zip(days, days[1:]) if b > a]
    if no_tag_below != [oldest_tagged]:
        bad.append(f"the no-tag line stands below {no_tag_below}, not below {oldest_tagged} only")
    bad += [f"{version}: in OVER_CAP with no entry" for version in over_cap
            if version not in versions]

    names = [name for name, _ in definitions]
    bad += [f"definition: {name} has {names.count(name)}" for name in sorted(set(names))
            if names.count(name) > 1]
    bad += [f"definition: {name} has none" for name in sorted(used - set(names))]
    bad += [f"definition: {name} is not used" for name in sorted(set(names) - used)]
    for name, target in definitions:
        if name != "old":
            wrong = target_problem(name, target, plugin)
            bad += [f"target: {name} {wrong}"] if wrong else []
        elif old and target != f"{WEB}blob/{plugin}--v{old[1]}/{plugin}/CHANGELOG.md":
            bad.append(f"target: old is not the file at the tag of {old[1]}: {target}")
    return bad


class TestTheChangelogs(unittest.TestCase):
    maxDiff = None

    def text(self, plugin):
        return (REPO / plugin / "CHANGELOG.md").read_text(encoding="utf-8")

    def test_each_changelog_has_the_form(self):
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                self.assertEqual(problems(self.text(plugin), plugin, OVER_CAP[plugin],
                                          OLDEST_TAGGED[plugin]), [])

    def test_the_newest_heading_is_the_released_version(self):
        market = json.loads((REPO / ".claude-plugin" / "marketplace.json")
                            .read_text(encoding="utf-8"))
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                manifest = json.loads((REPO / plugin / ".claude-plugin" / "plugin.json")
                                      .read_text(encoding="utf-8"))
                newest = HEADING.search(self.text(plugin))
                self.assertIsNotNone(newest, "no version heading")
                self.assertEqual(newest[1], manifest["version"], "plugin.json")
                self.assertEqual([p["version"] for p in market["plugins"] if p["name"] == plugin],
                                 [manifest["version"]], "marketplace.json")


GOOD = f"""# Changelog

What changed, newest first. The long form is in [the changelog as of 1.1.0][old].

## 1.2.0 — 2026-02-03

Exports run at night, and `#7`, `[x]` or `[#99]` in code is no link. [#12], [ADR 0023]

**Upgrade**
- Set `night: off` to keep the time of
  12. It was the old time.

**Fixed**
- An empty export no longer fails. [#13], [HUD ADR 0010]

*The versions below have no tag.*

## 1.1.0 — 2026-02-03

Text only. [commit 0123abc]

[old]: {WEB}blob/shipgate--v1.1.0/shipgate/CHANGELOG.md
[#12]: {WEB}issues/12
[#13]: {WEB}issues/13
[commit 0123abc]: {WEB}commit/0123abc{'0' * 33}
[ADR 0023]: docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md
[HUD ADR 0010]: {WEB}blob/main/shipgate-hud/docs/adr/0010-the-publish-dialog-records-the-approval.md
"""
FIXED = "- An empty export no longer fails. [#13], [HUD ADR 0010]\n"
# The rule -> (a text of GOOD, what replaces it, the start of each message).
BAD = {
    "title": ("# Changelog\n", "# Changes\n", ["title:"]),
    "a v in a heading": ("## 1.2.0 —", "## v1.2.0 —", ["heading: not"]),
    "a title in a heading": ("## 1.1.0 — 2026-02-03", "## 1.1.0 — 2026-02-03 — text",
                             ["heading: not"]),
    "another heading": ("**Fixed**\n", "### Fixed\n", ["heading: not"]),
    "no date": ("1.2.0 — 2026-02-03", "1.2.0 — 2026-02-30", ["1.2.0: 2026-02-30 is no date"]),
    "versions go up": ("## 1.1.0", "## 1.3.0", ["order: 1.3.0 below 1.2.0"]),
    "a version twice": ("## 1.1.0", "## 1.2.0", ["order: 1.2.0 below 1.2.0"]),
    "dates go up": ("1.1.0 — 2026-02-03", "1.1.0 — 2026-02-04", ["order: the date 2026-02-04"]),
    "an indented heading": ("the old time.", "the old time.\n   ## More", ["heading: not"]),
    "an underlined heading": ("Text only. [commit 0123abc]", "Text only.\n---", ["heading: not"]),
    "a heading underlined with =": ("Text only. [commit 0123abc]", "Text only.\n===",
                                    ["heading: not"]),
    "two paragraphs in the header": ("newest first. ", "newest first.\n\n",
                                     ["header: not one paragraph"]),
    "a list in the header": ("What changed, newest first.", "- What changed, newest first.",
                             ["header: not one paragraph"]),
    "a reference in the header": ("newest first.", "newest first (#12).",
                                  ["header: a reference outside"]),
    "a label with no definition in the header": ("newest first.", "newest first. [#14]",
                                                 ["definition: #14 has none"]),
    "no old link": ("[the changelog as of 1.1.0][old]", "the old file",
                    ["header:", "definition: old is not used"]),
    "no paragraph": ("Text only. [commit 0123abc]\n", "",
                     ["1.1.0: no paragraph", "definition: commit 0123abc is not used"]),
    "a group in the paragraph": ("Text only. [commit 0123abc]\n",
                                 "Text only. [commit 0123abc]\n**Fixed**\n- More.\n",
                                 ["1.1.0: no paragraph", "definition: commit 0123abc is not used"]),
    "a group with no bullet in the paragraph": (
        "Text only. [commit 0123abc]\n", "Text only. [commit 0123abc]\n**Fixed**\n",
        ["1.1.0: no paragraph", "definition: commit 0123abc is not used"]),
    "a group label in the paragraph": ("Text only.", "**Upgrade:** Text only.",
                                       ["1.1.0: no paragraph",
                                        "definition: commit 0123abc is not used"]),
    "a list in the paragraph": ("Text only. [commit 0123abc]\n",
                                "Text only. [commit 0123abc]\n1. More.\n",
                                ["1.1.0: no paragraph", "definition: commit 0123abc is not used"]),
    "a second paragraph": ("Text only. [commit 0123abc]", "Text only. [commit 0123abc]\n\nMore.",
                           ["1.1.0: neither a group"]),
    "a long paragraph": ("Text only.", "\n".join(["Text only, long."] * 18),
                         ["1.1.0: 305 characters"]),
    "a paragraph with no link": ("Text only. [commit 0123abc]", "Text only.",
                                 ["1.1.0: the paragraph has no link",
                                  "definition: commit 0123abc is not used"]),
    "an unknown group": ("**Fixed**", "**Notes**", ["1.2.0: groups"]),
    "groups out of order": ("**Upgrade**", "**Removed**", ["1.2.0: groups"]),
    "a group twice": ("**Upgrade**", "**Fixed**", ["1.2.0: groups"]),
    "a group with no bullet": (FIXED, "",
                               ["1.2.0: the group Fixed has no bullet",
                                "definition: #13 is not used",
                                "definition: HUD ADR 0010 is not used"]),
    "text in a group": (FIXED, FIXED + "More.\n", ["1.2.0: neither a group"]),
    "a nested bullet": (FIXED, FIXED + "  - More.\n", ["1.2.0: neither a group"]),
    "a nested star": (FIXED, FIXED + "  * More.\n", ["1.2.0: neither a group"]),
    "a nested plus": (FIXED, FIXED + "  + More.\n", ["1.2.0: neither a group"]),
    "a nested number": (FIXED, FIXED + "  1. More.\n", ["1.2.0: neither a group"]),
    "a group that starts with no bullet": (FIXED, "  More.\n",
                                           ["1.2.0: neither a group", "definition: #13 is not used",
                                            "definition: HUD ADR 0010 is not used"]),
    "an empty bullet": (FIXED, FIXED + "- \n", ["1.2.0: an empty"]),
    "a bullet of links only": ("- An empty export no longer fails. ", "- ", ["1.2.0: an empty"]),
    "bullets with no group": ("**Fixed**\n", "", ["1.2.0: neither a group",
                                                  "definition: #13 is not used",
                                                  "definition: HUD ADR 0010 is not used"]),
    "too many bullets": (FIXED, FIXED + "- One more.\n" * 11, ["1.2.0: 13 bullets"]),
    "a long bullet": (FIXED, FIXED + "- One more" + "\n  and one more" * 24 + "\n",
                      ["1.2.0: 320 characters"]),
    "a long line": ("Text only.", "Text only, and" + " long" * 20, ["line 20:"]),
    "a repeated link": ("fails. [#13]", "fails. [#12], [#13]",
                        ["1.2.0: a bullet repeats the link #12"]),
    "a bare issue": ("Text only.", "Text only (#12).", ["1.1.0: a reference outside"]),
    "a bare ADR": ("Text only.", "Text only, ADR 0023.", ["1.1.0: a reference outside"]),
    "a bare issue between code": ("Text only.", "`[#12]` and #99 and `x` only.",
                                  ["1.1.0: a reference outside"]),
    "a bare link": ("Text only.", "Text only, https://example.com.",
                    ["1.1.0: a reference outside"]),
    "a bracket": ("Text only.", "Text [only].", ["1.1.0: a bracket"]),
    "a link in place": ("Text only.", "[Text](x) only.", ["1.1.0: a bracket"]),
    "a label of the other file": ("Text only.", "Text only. [shipgate ADR 0023]",
                                  ["1.1.0: a reference outside"]),
    "no definition": (f"[#12]: {WEB}issues/12\n", "", ["definition: #12 has none"]),
    "two definitions": (f"[#12]: {WEB}issues/12\n", f"[#12]: {WEB}issues/12\n" * 2,
                        ["definition: #12 has 2"]),
    "an unused definition": ("[old]:", f"[#14]: {WEB}issues/14\n[old]:",
                             ["definition: #14 is not used"]),
    "an unknown label": ("[old]:", "[more]: x\n[old]:",
                         ["definition: more is not used", "target: more is no known kind"]),
    "a definition in an entry": ("*The versions", "[#13]: x\n\n*The versions",
                                 ["1.2.0: neither a group"]),
    "a wrong issue": ("issues/12", "issues/21", ["target: #12 goes to"]),
    "a pull link": ("issues/12", "pull/12", ["target: #12 goes to"]),
    "a short sha": ("0" * 33, "", ["target: commit 0123abc goes to"]),
    "another commit": ("commit/0123abc", "commit/0123abd",
                       ["target: commit 0123abc goes to"]),
    "another ADR": ("docs/adr/0023-the-users-go-is-recorded-where-the-user-answers.md",
                    "docs/adr/0001-sqlite-flow-journal.md", ["target: ADR 0023 goes to"]),
    "an absent ADR": ("docs/adr/0023-the", "docs/adr/0023-a",
                      ["target: ADR 0023 goes to no file"]),
    "an absent ADR of the other plugin": ("0010-the-publish", "0010-a-publish",
                                          ["target: HUD ADR 0010 goes to no file"]),
    "a relative link to the other plugin": (f"{WEB}blob/main/shipgate-hud/", "../shipgate-hud/",
                                            ["target: HUD ADR 0010 goes to"]),
    "an old link on main": ("blob/shipgate--v1.1.0/", "blob/main/", ["target: old is not"]),
    "an old link to another tag": ("blob/shipgate--v1.1.0/", "blob/shipgate--v1.0.0/",
                                   ["target: old is not"]),
    "no no-tag line": (NO_TAG + "\n\n", "", ["the no-tag line stands below []"]),
    "the no-tag line twice": ("Text only. [commit 0123abc]\n",
                              f"Text only. [commit 0123abc]\n\n{NO_TAG}\n\n"
                              "## 1.0.0 — 2026-02-01\n\nMore. [#12]\n",
                              ["the no-tag line stands below"]),
    "the no-tag line at another version": (
        f"{NO_TAG}\n\n## 1.1.0 — 2026-02-03\n\nText only. [commit 0123abc]\n",
        f"## 1.1.0 — 2026-02-03\n\nText only. [commit 0123abc]\n\n{NO_TAG}\n",
        ["the no-tag line stands below ['1.1.0']"]),
}


def example_problems(text, plugin="shipgate", over_cap={}):
    return problems(text, plugin, over_cap, "1.2.0")


class TestTheRules(unittest.TestCase):
    """Each rule finds its bad example, so no rule is empty."""

    def test_the_good_example_has_no_problem(self):
        self.assertEqual(example_problems(GOOD), [])

    def test_each_bad_example_gives_its_problem_only(self):
        for rule, (old, new, starts) in BAD.items():
            with self.subTest(rule=rule):
                self.assertEqual(GOOD.count(old), 1, "the example changes one place")
                found = example_problems(GOOD.replace(old, new))
                self.assertEqual(len(found), len(starts), found)
                for start in starts:
                    self.assertTrue([m for m in found if m.startswith(start)], (start, found))

    def test_an_entry_over_the_cap_is_listed_with_its_number(self):
        long = GOOD.replace(FIXED, FIXED + "- One more.\n" * 11)
        self.assertEqual(example_problems(long, over_cap={"1.2.0": 13}), [])
        for text, over_cap, message in (
            (long, {"1.2.0": 12}, "1.2.0: in OVER_CAP as 12, with 13 bullets"),
            (long, {"1.2.0": 14}, "1.2.0: in OVER_CAP as 14, with 13 bullets"),
            (GOOD, {"1.2.0": 2}, "1.2.0: in OVER_CAP as 2, with 2 bullets"),
            (GOOD, {"0.9.0": 13}, "0.9.0: in OVER_CAP with no entry"),
        ):
            with self.subTest(message=message):
                self.assertEqual(example_problems(text, over_cap=over_cap), [message])

    def test_the_hud_names_the_adrs_the_other_way(self):
        hud = (GOOD.replace("blob/shipgate--v1.1.0/shipgate/",
                            "blob/shipgate-hud--v1.1.0/shipgate-hud/")
               .replace("[ADR 0023]: ", f"[shipgate ADR 0023]: {WEB}blob/main/shipgate/")
               .replace("[ADR 0023]", "[shipgate ADR 0023]")
               .replace(f"{WEB}blob/main/shipgate-hud/", ""))
        self.assertEqual(example_problems(hud, "shipgate-hud"), [])


if __name__ == "__main__":
    unittest.main()
