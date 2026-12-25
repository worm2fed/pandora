"""shipgate's release files carry one version (#109).

A release bumps `shipgate/.claude-plugin/plugin.json`, the shipgate entry of the root
`.claude-plugin/marketplace.json` and the newest `shipgate/CHANGELOG.md` entry together
(the root `CLAUDE.md`). astrolabe pins the same for itself in `astrolabe/tests/`.
"""

import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import json
import re
import unittest
from pathlib import Path

SHIPGATE = Path(__file__).resolve().parents[1]
REPO = SHIPGATE.parent
# A changelog entry opens with its heading: `## 0.48.0 — 2026-12-04`.
ENTRY = re.compile(r"^## (\d+\.\d+\.\d+) — ", re.M)


class ReleaseTest(unittest.TestCase):

    def test_the_plugin_the_marketplace_and_the_changelog_carry_one_version(self):
        plugin = json.loads((SHIPGATE / ".claude-plugin" / "plugin.json")
                            .read_text(encoding="utf-8"))["version"]
        market = json.loads((REPO / ".claude-plugin" / "marketplace.json")
                            .read_text(encoding="utf-8"))
        entries = [p for p in market["plugins"] if p["name"] == "shipgate"]
        self.assertEqual(len(entries), 1)
        newest = ENTRY.search((SHIPGATE / "CHANGELOG.md").read_text(encoding="utf-8"))
        if newest is None:
            self.fail("no `## <version> — <date>` heading in shipgate/CHANGELOG.md")
        self.assertEqual(entries[0]["version"], plugin, "marketplace.json")
        self.assertEqual(newest.group(1), plugin, "the newest CHANGELOG.md entry")


if __name__ == "__main__":
    unittest.main()
