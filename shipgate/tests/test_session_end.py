"""The SessionEnd record (#85, ADR 0051): in a journaled project, one `session-ended` row on
the meta stream with the session's maximum context, its public model ids and the plugin
version (#142), and nothing else of the transcript; in a project with no journal, no stdin
read, no transcript read, no manifest read, no process and no file.

Every hook runs under a temporary HOME and Claude config directory, in a nested layout: an
umbrella holds the settings file, and the session's directory is a repository below it.
"""

from __future__ import annotations
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import builtins
import contextlib
import importlib.util
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import typing
import unittest
from pathlib import Path
from unittest import mock

SHIPGATE = Path(__file__).resolve().parent.parent
HOOKS = SHIPGATE / "hooks"
sys.path.insert(0, str(HOOKS))

import _common  # noqa: E402
import _context  # noqa: E402
from test_hooks import hook_env, init_git_checkout, journal  # noqa: E402
from test_journal import load_journal_module  # noqa: E402

SESSION = "session-a"
MANIFEST = SHIPGATE / ".claude-plugin" / "plugin.json"
PLUGIN_VERSION = json.loads(MANIFEST.read_text(encoding="utf-8"))["version"]
OPUS = "claude-opus-5-5"
SONNET = "claude-sonnet-5"
ARN = ("arn:aws:bedrock:us-east-1:123456789012:"
       "application-inference-profile/made-up-profile")


def load_hook(hooks: Path = HOOKS):
    """The hook as a fresh module: its START is now, and `main` has not run."""
    spec = importlib.util.spec_from_file_location("session_end_under_test",
                                                  hooks / "session_end.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


REASONS = load_hook().REASONS
KEYS = ["complete", "context_last", "context_max", "models", "plugin", "reason",
        "session"]
DROP = object()  # a payload key left out

# The spy `_context` and the stub journal log to the plugin copy's root, so a test sees
# whether the hook imported the scan, asked for one, or started journal.py.
SPY_CONTEXT = """import os
from collections import namedtuple

_LOG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "context.log")
with open(_LOG, "a", encoding="utf-8") as handle:
    handle.write("import\\n")
ContextScan = namedtuple("ContextScan", ("measure", "complete", "models"))


def max_context(path, deadline):
    with open(_LOG, "a", encoding="utf-8") as handle:
        handle.write("scan\\n")
    return ContextScan(None, False, ())
"""
STUB_JOURNAL = """import os
import sys

log = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "calls.log")
with open(log, "a", encoding="utf-8") as handle:
    handle.write("\\t".join(sys.argv[1:]) + "\\n")
"""


def usage(tokens: int, *, sidechain: bool = False, model: str = "model-x",
          **extra) -> dict:
    record = {"type": "assistant", "isSidechain": sidechain, "message": {
        "model": model, "usage": {
            "input_tokens": 2, "cache_creation_input_tokens": 1000,
            "cache_read_input_tokens": tokens - 1002, "output_tokens": 50}}}
    record.update(extra)
    return record


def response(model: str, message_id=None, tokens: int = 100_000, **extra) -> dict:
    """A main-thread assistant record of `model`; `message_id` None leaves the id out."""
    record = usage(tokens, model=model, **extra)
    if message_id is not None:
        record["message"]["id"] = message_id
    return record


def line(record) -> bytes:
    return json.dumps(record).encode("utf-8") + b"\n"


def filler(size: int) -> bytes:
    parts, total = [], 0
    while total < size:
        text = "f" * max(1, min(64 * 1024, size - total - 60))
        parts.append(line({"type": "user", "message": {"content": text}}))
        total += len(parts[-1])
    return b"".join(parts)


COMPACT_BOUNDARY = {"type": "system", "subtype": "compact_boundary",
                    "compactMetadata": {"trigger": "auto", "preTokens": 640_000}}


class SessionEndCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.umbrella = self.base / "umbrella"
        self.repo = self.umbrella / "svc"
        self.repo.mkdir(parents=True)
        init_git_checkout(self.repo, "feature/x")
        self.settings(".claude/shipgate.db")
        self.db = self.umbrella / ".claude" / "shipgate.db"
        self.assertEqual(journal(self.db, "init").returncode, 0)
        (self.base / "transcripts").mkdir()
        self.transcript = self.base / "transcripts" / f"{SESSION}.jsonl"
        self.write_transcript(line(usage(100_000)))

    def settings(self, db) -> None:
        (self.umbrella / ".claude").mkdir(exist_ok=True)
        (self.umbrella / ".claude" / "shipgate.json").write_text(
            json.dumps({"version": 2, "db": db}), encoding="utf-8")

    def write_transcript(self, data: bytes) -> None:
        self.transcript.write_bytes(data)

    def payload(self, **overrides) -> dict:
        body = {"session_id": SESSION, "transcript_path": str(self.transcript),
                "cwd": str(self.repo), "hook_event_name": "SessionEnd",
                "reason": "prompt_input_exit"}
        body.update(overrides)
        return {key: value for key, value in body.items() if value is not DROP}

    def end(self, payload=None, *, hooks: Path = HOOKS, raw: str | None = None,
            cwd: Path | None = None, timeout: float = 60):
        """Run the hook as the harness does; it exits 0 and prints nothing."""
        where = cwd or self.repo
        result = subprocess.run(
            [sys.executable, str(hooks / "session_end.py")],
            input=json.dumps(self.payload() if payload is None else payload)
            if raw is None else raw,
            capture_output=True, text=True, cwd=str(where), timeout=timeout,
            env=hook_env({"CLAUDE_PROJECT_DIR": str(where)}))
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
        return result

    def rows(self) -> list:
        result = journal(self.db, "export")
        self.assertEqual(result.returncode, 0, result.stderr)
        return [json.loads(text) for text in result.stdout.splitlines() if text.strip()]

    def ended(self) -> list:
        return [row for row in self.rows() if row["type"] == "session-ended"]

    def one_row(self) -> dict:
        rows = self.ended()
        self.assertEqual(len(rows), 1, rows)
        row = rows[0]
        self.assertEqual((row["stream"], row["actor"]), ("shipgate", "hook"))
        return row["data"]

    def spy_plugin(self, *, journal_script: bool = True) -> Path:
        """A copy of the hooks whose `_context` is a spy, beside a stub journal.py."""
        plugin = self.base / "plugin"
        shutil.copytree(HOOKS, plugin / "hooks",
                        ignore=shutil.ignore_patterns("__pycache__"))
        (plugin / "hooks" / "_context.py").write_text(SPY_CONTEXT, encoding="utf-8")
        if journal_script:
            (plugin / "scripts").mkdir()
            (plugin / "scripts" / "journal.py").write_text(STUB_JOURNAL, encoding="utf-8")
        return plugin

    def manifest_plugin(self) -> Path:
        """A copy of the hooks beside a link to the real scripts, whose manifest a test
        writes: the hook reads the manifest of its own plugin root."""
        plugin = self.base / "manifest-plugin"
        shutil.copytree(HOOKS, plugin / "hooks",
                        ignore=shutil.ignore_patterns("__pycache__"))
        os.symlink(str(SHIPGATE / "scripts"), str(plugin / "scripts"))
        (plugin / ".claude-plugin").mkdir()
        return plugin

    def assert_untouched(self, plugin: Path) -> None:
        """No journal process started, and the scan module never imported."""
        self.assertFalse((plugin / "calls.log").exists(), "the hook started journal.py")
        self.assertFalse((plugin / "context.log").exists(), "the hook imported the scan")


class TestNoJournal(SessionEndCase):
    """FR-015, SC-003: no stdin read, no transcript read, no process, no file."""

    def start(self, hooks: Path, where: Path):
        process = subprocess.Popen(
            [sys.executable, str(hooks / "session_end.py")], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=str(where),
            env=hook_env({"CLAUDE_PROJECT_DIR": str(where)}))

        def stop():
            if process.poll() is None:
                process.kill()
                process.wait()
            for pipe in (process.stdin, process.stdout, process.stderr):
                pipe.close()

        self.addCleanup(stop)
        return process

    def test_no_settings_file_reads_no_stdin_and_starts_nothing(self):
        """stdin is a pipe the test holds open and never writes: a read would block."""
        plugin = self.spy_plugin()
        elsewhere = self.base / "elsewhere"
        elsewhere.mkdir()
        init_git_checkout(elsewhere, "main")
        before = sorted(p.name for p in elsewhere.iterdir())
        process = self.start(plugin / "hooks", elsewhere)
        try:
            code = process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            self.fail("the hook read stdin in a project with no settings file")
        self.assertEqual((code, process.stdout.read(), process.stderr.read()),
                         (0, b"", b""))
        self.assert_untouched(plugin)
        self.assertEqual(sorted(p.name for p in elsewhere.iterdir()), before)

    def test_the_control_a_journaled_project_reads_stdin(self):
        """The method above sees a read: here the hook waits on the open pipe."""
        process = self.start(self.spy_plugin() / "hooks", self.repo)
        with self.assertRaises(subprocess.TimeoutExpired):
            process.wait(timeout=2)
        process.stdin.write(json.dumps(self.payload()).encode("utf-8"))
        process.stdin.close()
        self.assertEqual(process.wait(timeout=20), 0)

    def test_db_null_starts_nothing_and_writes_nothing(self):
        plugin = self.spy_plugin()
        self.settings(None)
        before = sorted(str(p) for p in self.umbrella.rglob("*"))
        self.end(hooks=plugin / "hooks")
        self.assert_untouched(plugin)
        self.assertEqual(sorted(str(p) for p in self.umbrella.rglob("*")), before)

    def test_the_real_hook_off_a_journal_leaves_the_tree_as_it_was(self):
        elsewhere = self.base / "elsewhere"
        elsewhere.mkdir()
        self.end(self.payload(cwd=str(elsewhere)), cwd=elsewhere)
        self.assertEqual(list(elsewhere.iterdir()), [])
        self.settings(None)
        rows = len(self.rows())
        self.end()
        self.assertEqual(len(self.rows()), rows)


class TestNoManifestRead(SessionEndCase):
    """FR-018: the hook reads its plugin's manifest only in a journaled project, for a
    valid session id. `main` runs in this process with `os.open` and `open` logging each
    path, so a read moved before the project check shows."""

    # The hooks under test. A scratch copy whose hook reads the manifest first takes
    # this place to show that the no-op tests below then fail.
    hooks = HOOKS

    def opened(self, where: Path, payload: dict) -> list:
        """The real paths `os.open` and `open` got while `main` ran with `where` as the
        working and project directory, the journal append stubbed."""
        hook = load_hook(self.hooks)
        paths = []
        real_os_open, real_open = os.open, builtins.open

        def log(path):
            if isinstance(path, (str, bytes, os.PathLike)):
                paths.append(os.path.realpath(os.fsdecode(path)))

        def os_open(path, *args, **kwargs):
            log(path)
            return real_os_open(path, *args, **kwargs)

        def any_open(file, *args, **kwargs):
            log(file)
            return real_open(file, *args, **kwargs)

        here = os.getcwd()
        os.chdir(str(where))
        self.addCleanup(os.chdir, here)
        with mock.patch.object(sys, "stdin", io.StringIO(json.dumps(payload))), \
                mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(where)}), \
                mock.patch.object(os, "open", os_open), \
                mock.patch.object(builtins, "open", any_open), \
                mock.patch.object(io, "open", any_open), \
                mock.patch.object(_common, "run_journal"):
            os.environ.pop("CLAUDE_CODE_SESSION_ID", None)
            try:
                hook.main()
            except SystemExit as stop:
                self.assertIn(stop.code, (0, None))
        return paths

    def manifest(self) -> str:
        """The manifest the reader in `_common` opens: the hook under test imports the
        `_common` this process already holds."""
        root = os.path.dirname(os.path.dirname(os.path.abspath(_common.__file__)))
        return os.path.realpath(os.path.join(root, ".claude-plugin", "plugin.json"))

    def test_no_settings_file_reads_no_manifest(self):
        elsewhere = self.base / "elsewhere"
        elsewhere.mkdir()
        self.assertNotIn(self.manifest(),
                         self.opened(elsewhere, self.payload(cwd=str(elsewhere))))

    def test_db_null_reads_no_manifest(self):
        self.settings(None)
        self.assertNotIn(self.manifest(), self.opened(self.repo, self.payload()))

    def test_a_bad_session_id_reads_no_manifest(self):
        for session in ("../x", "session-a\n", 7, DROP):
            with self.subTest(session=session):
                self.assertNotIn(self.manifest(),
                                 self.opened(self.repo, self.payload(session_id=session)))

    def test_the_control_a_journaled_project_reads_the_manifest(self):
        """The method above sees a read: here the same run logs the manifest."""
        self.assertIn(self.manifest(), self.opened(self.repo, self.payload()))


class TestTheReasons(unittest.TestCase):
    def test_the_hook_and_the_journal_name_the_same_five(self):
        """The hook keeps its own tuple (it never imports the journal package); this
        test ties it to the journal's `SessionEndReason`."""
        journal_module = load_journal_module()
        self.assertEqual(REASONS, typing.get_args(journal_module.SessionEndReason))
        self.assertEqual(len(REASONS), 5)


class TestTheShapeBounds(unittest.TestCase):
    """The hook's own bounds fit the journal's `session-ended` shape, so a row the hook
    writes is never refused for its length."""

    def test_the_version_bound_is_the_shape_s(self):
        shape = load_journal_module().EVENT_SHAPES["session-ended"]
        self.assertEqual(_common.MAX_VERSION_CHARS, shape["max_chars"]["plugin"])

    def test_the_longest_public_id_fits_the_shape(self):
        shape = load_journal_module().EVENT_SHAPES["session-ended"]
        bound = shape["list_objects"]["models"]["max_chars"]["id"]
        longest = "claude-" + max(_common.MODEL_FAMILIES, key=len) + "-99-99"
        self.assertEqual(_common.public_model_id(longest), longest)
        self.assertLessEqual(len(longest), bound)
        self.assertLessEqual(len(_common.OTHER_MODEL), bound)


class TestOneVersionReader(SessionEndCase):
    """The hook and the journal read the plugin's version with one bounded reader."""

    def test_the_hook_uses_the_shared_reader(self):
        self.assertIs(load_hook().plugin_version, _common.plugin_version)
        source = (HOOKS / "session_end.py").read_text(encoding="utf-8")
        self.assertNotIn("def plugin_version", source)

    def test_the_journal_re_exports_the_same_object(self):
        plugin = load_journal_module()._package.plugin
        self.assertIs(plugin.plugin_version, plugin._hooks_common.plugin_version)
        self.assertIs(plugin.OTHER_MODEL, plugin._hooks_common.OTHER_MODEL)
        source = (SHIPGATE / "scripts" / "_journal" / "plugin.py").read_text(
            encoding="utf-8")
        self.assertNotIn("def plugin_version", source)

    def test_the_journal_meta_holds_the_real_version(self):
        connection = sqlite3.connect(str(self.db))
        try:
            meta = dict(connection.execute("SELECT key, value FROM meta"))
        finally:
            connection.close()
        self.assertEqual(meta["plugin_version"], PLUGIN_VERSION)


class TestTheRow(SessionEndCase):
    """FR-012, FR-013, FR-014: one row, numbers only, the pre-compaction peak included."""

    def test_a_journaled_project_gets_one_row(self):
        self.write_transcript(
            line({"type": "user", "message": {"content": "hi"}})
            + line(usage(300_000)) + line(usage(640_000)) + line(COMPACT_BOUNDARY)
            + line({"type": "user", "message": {"content": "summary"}})
            + line(usage(45_000, sidechain=True)) + line(usage(52_000))
            + line(usage(700_000, model="<synthetic>")))
        before = sorted(p.name for p in self.repo.iterdir())
        self.end()
        self.assertEqual(self.one_row(), {
            "session": SESSION, "reason": "prompt_input_exit",
            "context_max": 640_000, "context_last": 52_000, "complete": True,
            "models": [{"id": "other", "responses": 3}], "plugin": PLUGIN_VERSION})
        self.assertEqual(sorted(p.name for p in self.repo.iterdir()), before)

    def test_each_reason_is_kept_and_any_other_is_other(self):
        cases = [(reason, reason) for reason in REASONS] + [
            ("bye", "other"), ("", "other"), ("CLEAR", "other"), (7, "other"),
            (None, "other"), (["clear"], "other"), (DROP, "other")]
        for given, kept in cases:
            with self.subTest(reason=given):
                self.end(self.payload(reason=given))
                self.assertEqual(self.ended()[-1]["data"]["reason"], kept)
        self.assertEqual(len(self.ended()), len(cases))

    def test_a_valid_session_id_is_kept(self):
        for session in ("a" * 128, "00000000-0000-4000-8000-000000000000", "S_1-x"):
            with self.subTest(session=session):
                self.end(self.payload(session_id=session))
                self.assertEqual(self.ended()[-1]["data"]["session"], session)

    def test_a_bad_session_id_writes_no_row_and_reads_no_transcript(self):
        plugin = self.spy_plugin()
        for session in ("", "a" * 129, "session/a", "session-a\n", "a\nb", "session.a",
                        "../x", " session-a", 7, None, ["session-a"], DROP):
            with self.subTest(session=session):
                self.end(self.payload(session_id=session), hooks=plugin / "hooks")
                self.assert_untouched(plugin)
                self.end(self.payload(session_id=session))
        self.assertEqual(self.ended(), [])

    def test_malformed_input_writes_no_row(self):
        for raw in ("", "not json", "[]", "null", "{", '"x"', "7"):
            with self.subTest(raw=raw):
                self.end(raw=raw)
        self.assertEqual(self.ended(), [])

    def test_no_output_and_exit_0_with_no_journal_reachable(self):
        plugin = self.spy_plugin(journal_script=False)
        self.end(hooks=plugin / "hooks")
        self.assertEqual(self.ended(), [])


class TestTranscripts(SessionEndCase):
    """A transcript that cannot be read gives a row with `complete` false and no context
    keys; an empty one is read whole."""

    def assert_unmeasured(self, payload, complete):
        self.end(payload)
        self.assertEqual(self.ended()[-1]["data"],
                         {"session": SESSION, "reason": "prompt_input_exit",
                          "complete": complete, "plugin": PLUGIN_VERSION})

    def test_transcripts_that_give_no_measure(self):
        fifo = self.base / "transcripts" / "fifo.jsonl"
        os.mkfifo(str(fifo))
        directory = self.base / "transcripts" / "a-dir"
        directory.mkdir()
        cases = {
            "missing": str(self.base / "transcripts" / "missing.jsonl"),
            "relative": f"transcripts/{SESSION}.jsonl",
            "a FIFO": str(fifo),
            "a directory": str(directory),
            "a NUL byte": str(self.transcript) + "\0",
            "empty text": "",
            "a number": 7,
            "a list": [str(self.transcript)],
            "left out": DROP,
        }
        for label, path in cases.items():
            with self.subTest(transcript=label):
                started = time.monotonic()
                self.assert_unmeasured(self.payload(transcript_path=path), False)
                self.assertLess(time.monotonic() - started, 10)

    def test_an_unreadable_transcript(self):
        if os.geteuid() == 0:
            self.skipTest("root reads a file of mode 000")
        os.chmod(self.transcript, 0)
        self.addCleanup(os.chmod, self.transcript, 0o600)
        self.assert_unmeasured(self.payload(), False)

    def test_an_empty_transcript_is_read_whole(self):
        self.write_transcript(b"")
        self.assert_unmeasured(self.payload(), True)

    def test_a_malformed_transcript_gives_no_traceback(self):
        deep = (b'{"type": "assistant", "usage": 1, "x": ' + b"[" * 100_000
                + b"]" * 100_000 + b"}\n")
        self.write_transcript(b"\xff\xfe\x00 not json\n" + deep
                              + b'{"type": "assistant", "usage": \n' + b"null\n[1]\n")
        self.assert_unmeasured(self.payload(), True)
        self.write_transcript(line(usage(80_000)) + deep + b"\x00\x01")
        self.end()
        self.assertEqual(self.ended()[-1]["data"]["context_max"], 80_000)


class TestTheModels(SessionEndCase):
    """FR-001 to FR-006, SC-001: the row's `models`, most responses first."""

    def test_two_models_give_the_fixture_s_counts(self):
        self.write_transcript(b"".join(line(record) for record in [
            response(OPUS, "msg_1"), response(OPUS, "msg_1"),
            {"type": "user", "message": {"content": "go on"}},
            response(SONNET, "msg_2"), response(OPUS, "msg_3", sidechain=True),
            response("<synthetic>", "msg_4"), response(OPUS, "msg_5"),
            response(SONNET, "msg_6"), response(SONNET, "msg_6"),
            response(OPUS, "msg_7"), response(OPUS),
        ]))
        self.end()
        self.assertEqual(self.one_row()["models"], [
            {"id": OPUS, "responses": 4}, {"id": SONNET, "responses": 2}])

    def test_no_counted_response_leaves_models_out(self):
        self.write_transcript(b"".join(line(record) for record in [
            {"type": "user", "message": {"content": "hi"}},
            response(OPUS, "msg_1", sidechain=True), response("<synthetic>", "msg_2"),
        ]))
        self.end()
        self.assertEqual(sorted(self.one_row()),
                         ["complete", "plugin", "reason", "session"])

    def test_six_models_fold_to_four_entries(self):
        """SC-003, through the hook."""
        models = (OPUS, SONNET, "claude-haiku-4-5", "claude-fable-5-2",
                  "claude-opus-4-1", "claude-sonnet-4-5")
        self.write_transcript(b"".join(
            line(response(model)) for model, count in zip(models, (10, 9, 8, 3, 2, 1))
            for _ in range(count)))
        self.end()
        self.assertEqual(self.one_row()["models"], [
            {"id": OPUS, "responses": 10}, {"id": SONNET, "responses": 9},
            {"id": "claude-haiku-4-5", "responses": 8}, {"id": "other", "responses": 6}])


ABSENT, DIRECTORY, FIFO, ZERO = (object() for _ in range(4))


class TestThePluginVersion(SessionEndCase):
    """FR-007, SC-004: `plugin` holds the version of the manifest of the hook's own plugin
    root, and `"unknown"` for any manifest that fails."""

    def setUp(self) -> None:
        super().setUp()
        self.plugin = self.manifest_plugin()
        self.manifest = self.plugin / ".claude-plugin" / "plugin.json"

    def place(self, content) -> None:
        """The manifest as `content`: bytes, a JSON value, or a special file."""
        if self.manifest.is_dir() and not self.manifest.is_symlink():
            self.manifest.rmdir()
        elif os.path.lexists(str(self.manifest)):
            self.manifest.unlink()
        if content is ABSENT:
            return
        if content is DIRECTORY:
            self.manifest.mkdir()
        elif content is FIFO:
            os.mkfifo(str(self.manifest))
        elif content is ZERO:
            os.symlink("/dev/zero", str(self.manifest))
        elif isinstance(content, bytes):
            self.manifest.write_bytes(content)
        else:
            self.manifest.write_text(json.dumps(content), encoding="utf-8")

    def plugin_value(self, content) -> str:
        self.place(content)
        started = time.monotonic()
        self.end(hooks=self.plugin / "hooks", timeout=20)
        self.assertLess(time.monotonic() - started, 10)
        return self.ended()[-1]["data"]["plugin"]

    def sized(self, size: int) -> bytes:
        """A manifest of exactly `size` bytes with a valid version."""
        head = json.dumps({"name": "shipgate", "version": "0.59.0", "pad": ""})
        data = head[:-2] + "p" * (size - len(head)) + head[-2:]
        self.assertEqual(len(data), size)
        return data.encode("utf-8")

    def test_the_real_manifest(self):
        self.end()
        self.assertEqual(self.one_row()["plugin"], PLUGIN_VERSION)

    def test_the_version_of_the_copy_s_manifest(self):
        for version in ("0.59.0", "1.2.3-rc.1", "10.0.0+build.7", "9999.9999.9999",
                        "0.0.1-" + "a" * 24):
            with self.subTest(version=version):
                self.assertEqual(self.plugin_value({"name": "shipgate",
                                                    "version": version}), version)

    def test_a_manifest_of_64_kb_is_read(self):
        self.assertEqual(self.plugin_value(self.sized(64 * 1024)), "0.59.0")

    def test_a_manifest_that_fails_gives_unknown(self):
        cases = {
            "missing": ABSENT,
            "bad JSON": b"{not json",
            "empty": b"",
            "not UTF-8": b'{"version": "0.59.0", "x": "\xff"}',
            "a list": ["0.59.0"],
            "no version": {"name": "shipgate"},
            "a number": {"version": 59},
            "null": {"version": None},
            "a list version": {"version": ["0.59.0"]},
            "a 10 kB version": {"version": "0.59.0-" + "a" * 10_000},
            "a newline": {"version": "0.59.0\n"},
            "a suffix of 25": {"version": "0.0.1-" + "a" * 25},
            "two parts": {"version": "0.59"},
            "a v prefix": {"version": "v0.59.0"},
            "a space": {"version": " 0.59.0"},
            "non-ASCII digits": {"version": "0.\u0665\u0669.0"},
            "a part of 5 digits": {"version": "0.59.00000"},
            "over 64 KB": self.sized(64 * 1024 + 1),
            "a directory": DIRECTORY,
            "a FIFO": FIFO,
            "a symlink to /dev/zero": ZERO,
        }
        for label, content in cases.items():
            with self.subTest(manifest=label):
                self.assertEqual(self.plugin_value(content), "unknown")
        self.assertEqual(len(self.ended()), len(cases))


MARKERS = ("zq-marker-text", "zq-marker-tool", "zq-marker-cwd", "zq-marker-model",
           "zq-marker-path", "zq-marker-id", "zq-marker-private", "made-up-profile",
           "123456789012")


class TestNumbersOnly(SessionEndCase):
    """SC-006 of #85, SC-005 of #142: no row holds any text of the transcript, its path,
    a message id or a model id that fails the public-id rule."""

    def whole_db(self) -> bytes:
        files = sorted((self.umbrella / ".claude").glob("shipgate.db*"))
        self.assertIn(self.db, files)
        data = b"".join(path.read_bytes() for path in files)
        connection = sqlite3.connect(str(self.db))
        try:
            dump = "\n".join(connection.iterdump())
        finally:
            connection.close()
        return data + dump.encode("utf-8")

    def test_no_row_holds_a_marker(self):
        folder = self.base / "transcripts" / "zq-marker-path"
        folder.mkdir()
        self.transcript = folder / f"{SESSION}.jsonl"
        model = "model-zq-marker-model"
        cwd = {"cwd": "/work/zq-marker-cwd/svc", "gitBranch": "feature/x"}
        private = "acme-claude-opus-5-5-zq-marker-private"
        self.write_transcript(b"".join(line(record) for record in [
            response(private, "msg_zq-marker-id-1", 100_000, **cwd),
            response(ARN, "msg_zq-marker-id-2", 100_000, **cwd),
            response(OPUS + "\n", "msg_zq-marker-id-3", 100_000, **cwd),
            response(OPUS, "msg_zq-marker-id-4", 100_000, **cwd),
            {"type": "user", "message": {"role": "user", "content":
                                         "zq-marker-text: please look"}, **cwd},
            usage(410_000, model=model, **cwd),
            {"type": "assistant", "message": {
                "model": model, "content": [{"type": "text", "text": "zq-marker-text"}],
                "usage": usage(420_000)["message"]["usage"]}, **cwd},
            {"type": "user", "message": {"role": "user", "content": [
                {"type": "tool_result", "content": "zq-marker-tool output"}]},
             "toolUseResult": {"stdout": "zq-marker-tool", "stderr": ""}, **cwd},
            usage(415_000, model=model, **cwd),
        ]))
        self.end()
        data = self.one_row()
        self.assertEqual(sorted(data), KEYS)
        self.assertEqual((data["context_max"], data["context_last"]), (420_000, 415_000))
        self.assertEqual(data["models"], [{"id": "other", "responses": 6},
                                          {"id": OPUS, "responses": 1}])
        whole = self.whole_db()
        for marker in MARKERS + (model, private, ARN, str(self.transcript), str(folder)):
            with self.subTest(marker=marker):
                self.assertNotIn(marker.encode("utf-8"), whole)

    def test_with_no_measure_the_context_keys_are_absent(self):
        self.write_transcript(line({"type": "user", "message": {"content": "hi"}}))
        self.end()
        self.assertEqual(sorted(self.one_row()),
                         ["complete", "plugin", "reason", "session"])


def slow_pread(seconds):
    real = os.pread

    def read(fd, size, offset):
        time.sleep(seconds)
        return real(fd, size, offset)

    return read


class TestTheBudget(SessionEndCase):
    """ADR 0051 §4, §5: a slow read stops at the scan's deadline, and the hook still
    appends a row inside the 1.5 s SessionEnd budget. A subprocess cannot be slowed from
    outside, so `main` runs in this process with the transcript read slowed."""

    def run_main(self, hook, read_delay: float) -> float:
        """`hook.main()` in this process, the transcript read slowed by `read_delay` per
        chunk; it prints nothing. Returns the wall time."""
        here = os.getcwd()
        os.chdir(str(self.repo))
        self.addCleanup(os.chdir, here)
        out, err = io.StringIO(), io.StringIO()
        started = time.monotonic()
        with mock.patch.object(sys, "stdin", io.StringIO(json.dumps(self.payload()))), \
                mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.repo)}), \
                mock.patch.object(os, "pread", slow_pread(read_delay)), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            os.environ.pop("CLAUDE_CODE_SESSION_ID", None)
            try:
                hook.main()
            except SystemExit as stop:
                self.assertIn(stop.code, (0, None))
        elapsed = time.monotonic() - started
        self.assertEqual((out.getvalue(), err.getvalue()), ("", ""))
        return elapsed

    def test_a_slow_read_ends_in_time_with_the_part_read(self):
        chunk = _context.CHUNK_BYTES
        tail = line(usage(200_000)) + line(usage(100_000))
        self.write_transcript(line(usage(900_000)) + filler(11 * chunk)
                              + filler(chunk - len(tail)) + tail)
        elapsed = self.run_main(load_hook(), 0.1)
        self.assertLess(elapsed, 1.4)
        self.assertEqual(self.one_row(), {
            "session": SESSION, "reason": "prompt_input_exit",
            "context_max": 200_000, "context_last": 100_000, "complete": False,
            "models": [{"id": "other", "responses": 2}], "plugin": PLUGIN_VERSION})

    def test_the_append_gets_the_time_left_and_compact_data(self):
        self.write_transcript(line(usage(300_000)) + line(usage(250_000)))
        hook = load_hook()
        with mock.patch.object(_common, "run_journal") as append:
            self.run_main(hook, 0)
        (project, args), options = append.call_args
        self.assertEqual(project.root, str(self.umbrella))
        self.assertEqual(args, [
            "append", "--stream", "shipgate", "--type", "session-ended", "--data",
            '{"session":"session-a","reason":"prompt_input_exit","context_max":300000,'
            '"context_last":250000,"complete":true,'
            '"models":[{"id":"other","responses":2}],"plugin":"' + PLUGIN_VERSION + '"}',
            "--actor", "hook"])
        self.assertEqual(sorted(options), ["timeout"])
        self.assertGreater(options["timeout"], 0.5)
        self.assertLessEqual(options["timeout"], hook.BUDGET_SECONDS)

    def test_no_time_left_writes_no_row(self):
        """A read that outlasts the budget: the hook skips the append and exits."""
        hook = load_hook()
        elapsed = self.run_main(hook, hook.BUDGET_SECONDS)
        self.assertLess(elapsed, 1.5)
        self.assertEqual(self.ended(), [])


if __name__ == "__main__":
    unittest.main()
