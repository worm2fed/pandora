"""The plugin's own files (`hooks/_common.py`, `_config.py`, `plugin.json`) and the journal
commands the output prints.
"""

from __future__ import annotations

import json
import shlex
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .vocab import SECURITY_REVIEW_GATE, WAIVED_DECISION


def _load_hooks_common():
    """The hooks' shared module, loaded by path: `hooks/` is not a package.

    The plugin always ships `hooks/` beside `scripts/`; without it this script cannot
    know which project a directory belongs to, so it stops with an infrastructure error
    (exit 1). The same loader sits in `signals.py`: keep the two in step.
    """
    import importlib.util

    path = Path(__file__).resolve().parent.parent.parent / "hooks" / "_common.py"
    try:
        spec = importlib.util.spec_from_file_location("shipgate_hooks_common", path)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
    except (OSError, ImportError) as exc:
        sys.exit(f"error: cannot load {path} (shipgate install incomplete): {exc}")
    return module


# The hooks' sidecar walk, the only one: hooks and scripts must name the same project.
_hooks_common = _load_hooks_common()
journaled_root = _hooks_common.journaled_root
public_model_id = _hooks_common.public_model_id
OTHER_MODEL = _hooks_common.OTHER_MODEL
plugin_version = _hooks_common.plugin_version
SIDECAR_RELPATH = _hooks_common.SIDECAR_RELPATH
DEFAULT_DB_RELPATH = _hooks_common.DEFAULT_DB_RELPATH


def _load_config_module():
    """The config reader shared with `signals.py`, loaded by path: `scripts/` is not a
    package. Without it the doctor cannot read `.claude/shipgate.md`, so it stops with an
    infrastructure error (exit 1), as `_load_hooks_common` does.
    """
    import importlib.util

    path = Path(__file__).resolve().parent.parent / "_config.py"
    try:
        spec = importlib.util.spec_from_file_location("shipgate_config", path)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
    except (OSError, ImportError) as exc:
        sys.exit(f"error: cannot load {path} (shipgate install incomplete): {exc}")
    return module


_config = _load_config_module()


def _load_ui_module():
    """The UI function shared with `signals.py` (ADR 0031), loaded by path as
    `_load_config_module` loads `_config.py`. Without it no gate can tell a UI task, so it
    stops with an infrastructure error (exit 1).
    """
    import importlib.util

    path = Path(__file__).resolve().parent.parent / "_ui.py"
    try:
        spec = importlib.util.spec_from_file_location("shipgate_ui", path)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
    except (OSError, ImportError) as exc:
        sys.exit(f"error: cannot load {path} (shipgate install incomplete): {exc}")
    return module


_ui = _load_ui_module()


# The question text a printed go request leaves to the flow to write. `append` takes
# either as it stands, so a printed request runs as printed (#55).
CONFIRMING_QUESTION_PLACEHOLDER = "<the confirming question>"
GATE_QUESTION_PLACEHOLDER = "<the gate question>"


def _request_command(
    db_path: Path, stream: str, gate: str,
    question: str = CONFIRMING_QUESTION_PLACEHOLDER,
) -> Optional[str]:
    """The go request for ``gate`` of ``stream``, through `_suggest` (the interpreter,
    this script's absolute quoted path, ``--db``, ``--stream=``), or None when
    `_suggest` cannot print it (#52, #55)."""
    return _suggest(db_path, stream, "go-requested",
                    {"gate": gate, "question": question})


def _db_file(conn: sqlite3.Connection) -> Optional[Path]:
    """The file of the database ``conn`` opened, or None for one with no file."""
    for _, name, file in conn.execute("PRAGMA database_list"):
        if name == "main":
            return Path(file) if file else None
    return None


def closeout_command(stream: str) -> str:
    """``journal.py closeout --stream=<s>``, quoted, or ``NO_COMMAND`` for a name that
    does not print on one line (``_suggest``'s rule)."""
    command = "journal.py closeout --stream=" + shlex.quote(stream)
    return command if command.isprintable() else NO_COMMAND


def handoff_command(stream: str) -> str:
    """``journal.py handoff --stream=<s>``, quoted, or ``NO_COMMAND`` for a name that
    does not print on one line (``closeout_command``'s rule)."""
    command = "journal.py handoff --stream=" + shlex.quote(stream)
    return command if command.isprintable() else NO_COMMAND


def waiver_command(db_path: Path, stream: str) -> Optional[str]:
    """The user's own `!` waiver of ``stream``'s built-in security review (ADR 0023 C3):
    `_suggest` of a ``gate-decision`` at the gate ``security-review`` with
    ``source: shell`` and ``--actor user``, or None when `_suggest` cannot print it. The
    forgery net refuses it from the model."""
    return _suggest(db_path, stream, "gate-decision", {
        "gate": SECURITY_REVIEW_GATE, "decision": WAIVED_DECISION, "raised_by": "user",
        "mode": "ask", "source": "shell",
        "question": f"publish {stream} without the built-in /security-review",
    }, actor="user")


def _suggest(db_path: Path, stream: str, event_type: str,
             data: Dict[str, Any], actor: Optional[str] = None) -> Optional[str]:
    """A ready `append` for ``stream``, or None when its name cannot be printed.

    The command reaches the session inside the Stop block text. A stream name comes from
    the journal, so two shapes need care. A name that starts with ``-`` goes as
    ``--stream=<name>``: as a separate token argparse would read it as a flag and the
    command would fail. A name that holds a line break, or any other character that
    does not print on one line (``str.isprintable``), gets no command: collapsing a line
    break would address another stream, and printing it would add lines to the block
    text. The same holds for the whole command, whose db path comes from the sidecar.
    """
    from shlex import quote

    command = " ".join([
        *_journal_prefix(db_path),
        "append",
        "--stream=" + quote(stream),
        "--type", quote(event_type),
        *(["--actor", quote(actor)] if actor else []),
        "--data", quote(json.dumps(data, sort_keys=True)),
    ])
    return command if command.isprintable() else None


def _journal_prefix(db_path: Path) -> List[str]:
    """The quoted words that run this script on ``db_path``: the interpreter, this
    script's absolute path and ``--db`` (#55)."""
    from shlex import quote

    return ["python3", quote(str(Path(__file__).resolve().parent.parent / "journal.py")), "--db", quote(str(db_path))]


def _journal_command(db_path: Path, *args: str) -> Optional[str]:
    """A ready command of this script on ``db_path``, or None when it does not print on
    one line (see `_suggest`)."""
    from shlex import quote

    command = " ".join([*_journal_prefix(db_path), *(quote(arg) for arg in args)])
    return command if command.isprintable() else None


# What stands in for a command `_suggest` would not print.
NO_COMMAND = "(no command: a name in it holds a character that does not print on one line)"


# The digest step before the Publish question (`review/references/record.md`), in every
# text that holds or refuses a publish (#149). `hooks/pre_tool_use.py` keeps a copy of
# `digest_step()`'s generic text as `DIGEST_STEP`; a test pins the two equal.
DIGEST_STEP_WORDS = (
    "and print its output, as printed, as a message right before the question"
)


def digest_step(db_path: Optional[Path] = None, stream: Optional[str] = None) -> str:
    """The digest step for ``Publish``: the stream's own absolute ``digest`` command
    when ``db_path`` and ``stream`` give one that prints on one line, else the generic
    ``journal.py digest --stream <stream>`` (#149)."""
    command = (_journal_command(db_path, "digest", "--stream=" + stream)
               if db_path is not None and stream else None)
    shown = command or "journal.py digest --stream <stream>"
    return f"For `Publish`, first run the digest, `{shown}`, {DIGEST_STEP_WORDS}."
