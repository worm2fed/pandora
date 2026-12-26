"""No tracked file of the repository carries a private form (root `CLAUDE.md`, "Public repo").

The repository is public, and a leak cannot be undone. This module reads every file that
`git ls-files` names, in all plugins, and fails on four forms: the home path of a person, a
session id, a terminal or person label, and a mail address. Each allow rule below is narrow
and says why it is there. A new hit is a leak until someone shows that it is not: write the
generic form in the file, and widen no rule for it. Some ordinary text matches too, such as a
route with a word after `users/`: write it with a placeholder (`users/<id>`).

A failure names the file and the line, not the value. Line 0 is the file's own path, and only
there the output shows the value, as part of the path. The names of private projects are never
committed: PANDORA_PRIVATE_NAMES (comma-separated, set in a shell) gives them. Without it the
name check does not run, and one line on stderr says so. A name matches in slug form and inside
a longer word, so list a distinctive one.

What it does not see, so the grep of the diff stays: a file that is not in the git index yet, a
staged text that differs from the file on disk, a path that starts with `~/`, and a private
directory after an allowed home name. A local workflow run id (`wf_...`) is no private form.
"""

from __future__ import annotations
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import json
import os
import re
import subprocess
import sys
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

# `test_prose.py` and astrolabe's `test_rules.py` hold wider lists for a few files each. Those
# cannot run here: plugin docs use `~/`, and the tracker-key form matches every FR- and SC- id.
# No pattern starts with a repeat: on a long run it would try every start.
SEP = r"(?:[/\\]|%2F)"  # / or \, also escaped in JSON or in a URL
FORMS = {
    # A Claude Code project directory spells the same path with hyphens.
    "home path": re.compile(rf"(?:{SEP}(?:Users|home){SEP}+|(?<![A-Za-z0-9])-(?:Users|home)-)"
                            r"(\.{3}(?![\w.])|[\w.-]*\w)", re.I),
    "session id": re.compile(r"([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})", re.I),
    # A terminal of the lead's terminal tool: "t", digits, then a letter and more. "t" and
    # digits alone is no form: the fixtures number their tool calls that way.
    "terminal label": re.compile(r"(?<![A-Za-z0-9])(t[0-9]+[A-Za-z][0-9A-Za-z]*)"),
    # The journal's actor form for a person. A mail address is the form below.
    "person label": re.compile(r"(?<![A-Za-z0-9])user@([\w-]+)(?![\w.-]*\.[A-Za-z])", re.I),
    "mail address": re.compile(r"(?<![\w.+-])([\w.+-]+(?:@|%40)(?:[\w-]+\\?\.)+[A-Za-z]{2,})\b"),
}

# Names that stand for no person: the root CLAUDE.md's placeholder (alice), four generic words
# in examples and fixtures, and an elided path (...).
HOME_NAMES = {"alice", "someone", "user", "u", "x", "..."}
# Two directories below a test's own temporary `home` directory, each in its one file.
HOME_DIRECTORIES = {
    ("shipgate/tests/test_eval_graders.py", "cwd"),
    ("shipgate/docs/prd/test-sandbox.worklog.md", "Library"),
}
# Made-up ids. The tests need the shape of a real id, because the code under test reads it.
SESSION_IDS = {
    "0b6f1c2e-5d4a-4f3b-9a8e-1c2d3e4f5a6b",
    "aaaaaaaa-0000-4000-8000-00000000000a",
    "bbbbbbbb-0000-4000-8000-00000000000b",
    "00000000-0000-4000-8000-000000000000",
}
# The placeholder that the root CLAUDE.md gives.
PERSON_LABELS = {"alice"}
# Domains that no person can own. RFC 2606 reserves more (example.org, example.net), left out
# until a file needs one.
RESERVED_DOMAIN = re.compile(r"(?:^|\.)(?:example|test|invalid|example\.com)$", re.I)
# The author publishes this address in the manifests on purpose, and nowhere else.
MARKETPLACE = ".claude-plugin/marketplace.json"
MANIFESTS = {MARKETPLACE} | {f"{p}/.claude-plugin/plugin.json" for p in ("astrolabe", "shipgate", "shipgate-hud")}


def allowed(form: str, value: str, rel: str, author: str) -> bool:
    if form == "home path":
        return value in HOME_NAMES or (rel, value) in HOME_DIRECTORIES
    if form == "session id":
        return value in SESSION_IDS
    if form == "person label":
        return value in PERSON_LABELS
    if form == "mail address":
        domain = re.split("@|%40", value)[-1].replace("\\", "")
        return bool(RESERVED_DOMAIN.search(domain)) or (value == author and rel in MANIFESTS)
    return False


def private_forms(rel: str, content: str, author: str = "") -> list[str]:
    """'<file>:<line>: <form>' for each private form in the file's path (line 0) and its content."""
    text = rel + "\n" + content
    return [f"{rel}:{text.count(chr(10), 0, m.start(1))}: {form}" for form, pattern in FORMS.items()
            for m in pattern.finditer(text) if not allowed(form, m.group(1), rel, author)]


def private_names(setting: str) -> list[str]:
    return [n.strip() for n in setting.split(",") if re.search(r"[^\W_]", n)]


def named(rel: str, content: str, names: list[str]) -> list[str]:
    """'<file>:<line>: name <n> of the list', for a name in any case and in slug form too."""
    text = rel + "\n" + content
    hits = ((n, re.search(r"[\W_]*".join(re.findall(r"[^\W_]+", name)), text, re.I)) for n, name in enumerate(names, 1))
    return [f"{rel}:{text.count(chr(10), 0, m.start())}: name {n} of the list" for n, m in hits if m]


def git(*args: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, env=env, check=False)


def tracked() -> dict[str, str]:
    """{path: text} of every tracked file on disk. A link gives its target, which is never opened."""
    listed = git("ls-files", "-z")
    if listed.returncode:
        raise AssertionError(f"git ls-files failed, so no file was checked: {os.fsdecode(listed.stderr)}")
    out = {}
    for raw in listed.stdout.split(b"\0"):
        rel = os.fsdecode(raw)
        path = REPO / rel
        if rel and path.is_symlink():
            out[rel] = os.readlink(path)
        elif rel and path.is_file():
            out[rel] = path.read_bytes().decode("utf-8", errors="replace")
    return out


class TrackedFilesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (REPO / ".git").exists():
            raise unittest.SkipTest("not a git checkout of the repository: the tracked files are unknown")
        cls.files = tracked()

    def test_the_whole_repository_is_read(self):
        self.assertIn("CLAUDE.md", self.files)
        for plugin in ("astrolabe", "shipgate", "shipgate-hud"):
            self.assertIn(f"{plugin}/.claude-plugin/plugin.json", self.files)
        self.assertEqual([f for f in self.files if "/evals/results/" in f], [])

    def test_no_file_carries_a_private_form(self):
        author = json.loads(self.files[MARKETPLACE])["owner"]["email"]
        hits = [h for rel, text in self.files.items() for h in private_forms(rel, text, author)]
        self.assertEqual(hits, [], "write the generic form (root CLAUDE.md, \"Public repo\")")

    def test_no_file_names_a_private_project(self):
        names = private_names(os.environ.get("PANDORA_PRIVATE_NAMES", ""))
        if not names:
            print("\nWARNING: PANDORA_PRIVATE_NAMES is not set: NO tracked file was checked for private project names",
                  file=sys.stderr)
            return
        hits = [h for rel, text in self.files.items() for h in named(rel, text, names)]
        self.assertEqual(hits, [])


# Each sample is joined from parts, so that this file holds no form itself.
AT = "@"
AUTHOR = "author" + AT + "mail.dev"


class FormsTest(unittest.TestCase):
    def forms(self, text, rel="docs/a.md"):
        return [h.split(": ")[1] for h in private_forms(rel, text, AUTHOR)]

    def test_each_form_is_caught(self):
        real_id = "3f2b8c1d" + "-9e47-4a6b-8d05-" + "7c1e2f9a4b60"
        for text, form in (
                ("/Users" + "/jsmith/work", "home path"), ("/home" + "/jsmith", "home path"),
                ("file:///Users" + "/jsmith", "home path"), ("C:" + "\\Users" + "\\jsmith\\x", "home path"),
                ("projects/-Users" + "-jsmith-work", "home path"), ("/home" + "/alice2/x", "home path"),
                ("/Users" + "/x.smith/", "home path"), ("/users" + "/jsmith", "home path"),
                ("/Users/" + "/jsmith", "home path"), ("\\/Users" + "\\/jsmith", "home path"),
                ("%2FUsers" + "%2Fjsmith", "home path"), ("/Users" + "/...jsmith/x", "home path"),
                ("/home" + "/cwd/x", "home path"), ("/Users" + "/Library", "home path"),
                ("session " + real_id, "session id"), (real_id.upper(), "session id"),
                (real_id + ".jsonl", "session id"), ("trace-" + real_id, "session id"),
                (real_id + "-1.png", "session id"), ("id" + real_id + "a", "session id"),
                ("send " + "t4" + "k9 done", "terminal label"), ("`" + "t12" + "q`", "terminal label"),
                ("t4" + "K9", "terminal label"), ("lead_t4" + "k9_x", "terminal label"),
                ("user" + AT + "jsmith decided", "person label"), ("by user" + AT + "jsmith.", "person label"),
                ("User" + AT + "jsmith", "person label"), ("my_user" + AT + "jsmith", "person label"),
                ("jsmith" + AT + "corp.io", "mail address"), ("jsmith%40" + "corp.io", "mail address"),
                ("jsmith" + AT + "corp" + "\\.io", "mail address"),
                ("j.smith+x" + AT + "mail.corp.co.uk", "mail address"),
                ("a" + AT + "notexample.com", "mail address"), ("a" + AT + "example.com.corp.io", "mail address")):
            with self.subTest(form=form, text=text):
                self.assertEqual(self.forms(text), [form])

    def test_each_allow_rule_passes_its_own_value(self):
        for text in ("/home" + "/alice/x", "/home" + "/.../skills", "/Users" + "/<name>/",
                     "id 00000000-0000-4000-8000-000000000000", "user@alice", "user@<label>",
                     "dev@example.com", "a@shop.example", "a@x.invalid", "A@EXAMPLE.TEST", "Dev@Example.COM",
                     "fp-ts@2.16.0", "t1 T001 t12 utf8 3t9" + "x9", "a-scratch-home-dir"):
            with self.subTest(text=text):
                self.assertEqual(self.forms(text), [])

    def test_a_fixture_directory_passes_in_its_own_file_only(self):
        for rel, name in HOME_DIRECTORIES:
            with self.subTest(name=name):
                self.assertEqual(self.forms("tmp/home" + f"/{name}/x", rel), [])
                self.assertEqual(self.forms("tmp/home" + f"/{name}/x"), ["home path"])

    def test_the_author_address_passes_in_the_manifests_only(self):
        for rel in MANIFESTS:
            self.assertEqual(self.forms(AUTHOR, rel), [])
        self.assertEqual(self.forms(AUTHOR), ["mail address"])

    def test_a_hit_names_the_file_and_the_line_and_not_the_value(self):
        self.assertEqual(private_forms("docs/a.md", "one\ntwo /home" + "/jsmith/x\n"), ["docs/a.md:2: home path"])

    def test_a_long_line_is_read_in_linear_time(self):
        """A pattern that starts with a repeat tries every start in a long run: 30,000 took 15 s or more."""
        for run in ("/", "%2F", "a", "a.", "-", "t1"):
            with self.subTest(run=run):
                start = time.monotonic()
                self.assertEqual(self.forms(run * 30_000), [] if run != "t1" else ["terminal label"])
                self.assertLess(time.monotonic() - start, 5)

    def test_the_file_path_is_checked_too(self):
        rel = "docs/t4" + "k9.md"
        self.assertEqual(private_forms(rel, ""), [rel + ":0: terminal label"])

    def test_a_private_name_is_found_in_any_case_and_over_a_line_break(self):
        names = private_names(" Acme Shop, ,-,other")
        self.assertEqual(names, ["Acme Shop", "other"])
        for text in ("one\nthe ACME shop", "one\nthe acme\nshop", "one\nacme-shop", "one\nx_AcmeShop", "one\n> acme\n> shop"):
            with self.subTest(text=text):
                self.assertEqual(named("docs/a.md", text, names), ["docs/a.md:2: name 1 of the list"])


if __name__ == "__main__":
    unittest.main()
