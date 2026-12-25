"""Which project and journal a directory belongs to: sidecar, db path, config files."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any, cast, Dict, List, NamedTuple, Optional, Tuple, get_args

from .vocab import CommitGo, InfraError, LEDGER_NUDGE_THRESHOLD, UsageError
from .plugin import (
    _config, _hooks_common, DEFAULT_DB_RELPATH, journaled_root, SIDECAR_RELPATH,
)
from .text import _one_line


# --------------------------------------------------------------------------
# Database resolution
# --------------------------------------------------------------------------


class Sidecar(NamedTuple):
    path: Path
    project_dir: Path
    config: Dict[str, Any]
    # False when the file holds NaN or Infinity (`_hooks_common.parse_sidecar`).
    strict: bool = True


class Resolution(NamedTuple):
    db_path: Path
    sidecar: Optional[Sidecar]
    project_dir: Path
    source: str  # "flag" | "sidecar" | "default"


def find_sidecar(start_dir: Path) -> Optional[Sidecar]:
    """The nearest ``.claude/shipgate.json`` from start_dir up to the filesystem root.

    The walk is the hooks' own (``journaled_root``), so a session's hooks and this CLI
    always pick the same journal. A nested ``.git`` is no boundary: a linked worktree
    (``.git`` file) or an independent repo (``.git`` directory) inside a journaled
    project uses that project's journal, not a second one under its own directory.
    """
    root = journaled_root(str(start_dir))
    if root is None:
        return None
    project_dir = Path(root).resolve()
    return _load_sidecar(project_dir / SIDECAR_RELPATH, project_dir)


def _load_sidecar(path: Path, project_dir: Path) -> Sidecar:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InfraError(f"cannot read sidecar {path}: {exc}") from exc
    except ValueError as exc:  # UnicodeDecodeError; SessionStart points here (#60, T053)
        raise InfraError(f"sidecar {path} is not valid UTF-8: {exc}") from exc
    try:
        config, strict = _hooks_common.parse_sidecar(raw)
    except ValueError as exc:
        raise InfraError(f"sidecar {path} is not valid JSON: {exc}") from exc
    if not isinstance(config, dict):
        raise InfraError(f"sidecar {path} must contain a JSON object")
    _warn_sidecar_version(config)
    return Sidecar(path=path, project_dir=project_dir, config=config, strict=strict)


# Set once the newer-sidecar warning is printed: once per process is enough.
_sidecar_version_warned = False


def _warn_sidecar_version(config: Dict[str, Any]) -> None:
    """Say on stderr, once per run, that the sidecar is newer than this shipgate.

    The run goes on: the keys this shipgate knows are read as they are. The hooks'
    SessionStart line carries the same text (`_hooks_common.sidecar_version_note`).
    """
    global _sidecar_version_warned
    if _sidecar_version_warned:
        return
    note = _hooks_common.sidecar_version_note(config)
    if note:
        _sidecar_version_warned = True
        print(f"journal.py: {note}", file=sys.stderr)


def _resolve_against(base: Path, value: str) -> Path:
    # `base / absolute` yields the absolute path, so this handles both cases;
    # resolve() normalizes symlinked parents so db paths compare equal.
    return (base / Path(value).expanduser()).resolve()


def resolve_db(db_flag: Optional[str], cwd: Path) -> Resolution:
    """Work out which database to use.

    ``--db`` wins. Otherwise the sidecar's ``db`` key (default
    ``.claude/shipgate.db``), with relative values resolved against the sidecar's
    *project directory* (never the cwd, because hooks invoke this script from
    arbitrary directories), or against the main worktree when that directory is a
    linked worktree with a committed sidecar. With no sidecar, the default under
    the cwd. A sidecar whose ``db`` is null declares no journal (ADR 0028, J2): the
    hooks' rule, and this raises ``InfraError`` (exit 1) for every command that needs
    one.
    """
    sidecar = find_sidecar(cwd)
    project_dir = sidecar.project_dir if sidecar else cwd.resolve()

    if db_flag:
        # resolve() (not absolute()) so a path reached through a symlinked parent
        # — /tmp -> /private/tmp on macOS — still compares equal to the sidecar's.
        return Resolution(
            db_path=Path(db_flag).expanduser().resolve(),
            sidecar=sidecar,
            project_dir=project_dir,
            source="flag",
        )

    if sidecar is not None:
        if _hooks_common.declares_no_journal(sidecar.config, sidecar.strict):
            raise InfraError(
                f'this project declares no journal ("db": null in {sidecar.path})'
            )
        declared = sidecar.config.get("db")
        return Resolution(
            db_path=_journal_of(sidecar),
            sidecar=sidecar,
            project_dir=project_dir,
            source="sidecar" if isinstance(declared, str) and declared else "default",
        )

    return Resolution(
        db_path=(cwd / DEFAULT_DB_RELPATH).resolve(),
        sidecar=sidecar,
        project_dir=project_dir,
        source="default",
    )


def _journal_of(sidecar: Sidecar) -> Path:
    """The journal a settings file names, by the hooks' rule, so both reach one journal:
    a relative db (the default one included) resolves against the settings file's
    directory, or against the main worktree in a linked worktree that carries a
    committed settings file."""
    return Path(
        _hooks_common.sidecar_db_path(str(sidecar.project_dir), sidecar.config)
    ).resolve()


def journal_path(sidecar: Optional[Sidecar]) -> Optional[Path]:
    """The absolute path of the journal that every write uses, from a directory below
    the settings file (``resolve_db`` with no ``--db``); None when there is no settings
    file, which the hooks read as no journal, or when it says ``"db": null`` (#164). It
    reads no database and creates no file."""
    if sidecar is None or _hooks_common.declares_no_journal(sidecar.config, sidecar.strict):
        return None
    try:
        return _journal_of(sidecar)
    except (OSError, RuntimeError, ValueError):
        # A symlink loop (RuntimeError before Python 3.13) or a NUL (ValueError): the
        # path as the hooks give it.
        return Path(os.path.abspath(
            _hooks_common.sidecar_db_path(str(sidecar.project_dir), sidecar.config)))


def sidecar_db_path(sidecar: Sidecar) -> Optional[Path]:
    declared = sidecar.config.get("db")
    if isinstance(declared, str) and declared:
        return _journal_of(sidecar)
    return None


def ledger_summary(
    project_dir: Path, sidecar: Optional[Sidecar]
) -> Dict[str, Any]:
    """How many untriaged entries the ledger is holding.

    The ledger is a staging inbox the knowledge-base skill drains at triage, so a
    non-zero count is normal mid-flow and an empty ledger is the healthy end state —
    this is information, never a gate. It is surfaced because that skill asks for a
    nudge past ~15 unpromoted entries, and counting lines is a job for a script rather
    than for a model's attention.
    """
    relative = _sidecar_settings(sidecar).value("ledger")
    path = _resolve_against(project_dir, relative)
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {"path": relative, "exists": False, "entries": 0, "nudge": False}
    entries = count_ledger_entries(text)
    return {
        "path": relative,
        "exists": True,
        "entries": entries,
        "nudge": entries >= LEDGER_NUDGE_THRESHOLD,
    }


def count_ledger_entries(text: str) -> int:
    """Count markdown list items — the ledger's "one dated line per entry" shape."""
    return sum(
        1 for line in text.splitlines()
        if re.match(r"\s*[-*+]\s+\S", line)
    )


def artifact_homes(sidecar: Optional[Sidecar]) -> Dict[str, str]:
    """A glob per artifact kind: the schema defaults, with each home the sidecar sets
    over them, and each extra kind it names after them. A home that is no string keeps
    its default; an `artifact_homes` that is no object gives the defaults."""
    return dict(_sidecar_settings(sidecar).value("artifact_homes"))


def _sidecar_settings(sidecar: Optional[Sidecar]) -> Any:
    """The settings of the sidecar alone (ADR 0028). `status` and the hooks read
    `ledger` and `artifact_homes` from the settings file alone on purpose: the hook path
    reads no markdown and no user file, and `status` runs from SessionStart. The legacy
    home and ledger lines of `shipgate.md` are for the skills, through `journal.py
    config`. Read with `.value`: a bad value gives the default and never raises."""
    return _config.resolve_settings(sidecar.path if sidecar is not None else None,
                                    [], None)


def _config_label(config: Any, project_dir: Path) -> str:
    """``user file``, else the file's path relative to the journal's project root."""
    if config.role == _config.ROLE_USER:
        return "user file"
    try:
        return config.path.resolve().relative_to(project_dir.resolve()).as_posix()
    except (ValueError, OSError, RuntimeError):
        return config.path.name


def nearest_repo(project_dir: Path, start: Optional[Path] = None) -> Optional[Path]:
    """The nearest directory from ``start`` up to the project root that holds a ``.git``
    entry (a linked worktree's ``.git`` is a file, and counts). None when there is no
    such directory, or ``start`` lies outside the project root. None for ``start`` reads
    the root only. No subprocess."""
    root = project_dir.resolve()
    try:
        here = (start or root).resolve()
    except (OSError, RuntimeError):
        here = root
    if here != root and root not in here.parents:
        return None
    for directory in [here, *here.parents]:
        if os.path.lexists(str(directory / ".git")):
            return directory
        if directory == root:
            break
    return None


def config_candidates(project_dir: Path,
                      start: Optional[Path] = None) -> List[Tuple[Path, str]]:
    """ADR 0018's layer list as journal.py sees it, nearest first, for
    ``_config.read_layers``: each ``.claude/shipgate.md`` from ``start`` up to the repo
    that holds it (role ``project``), then the repo's parent and the journal's project
    root (role ``umbrella``), the two umbrella files ``signals.py`` reads. A directory
    between those two is no layer. With no repo below the project root, every file from
    ``start`` up to the root is ``project``. A ``start`` outside the project root, or
    None, reads the root only. No subprocess: a repo is a directory with a ``.git``
    entry (a linked worktree's ``.git`` is a file, and counts).
    """
    root = project_dir.resolve()
    try:
        here = (start or root).resolve()
    except (OSError, RuntimeError):
        here = root
    if here != root and root not in here.parents:
        return [(root / _config.CONFIG_RELPATH, _config.ROLE_PROJECT)]
    chain = [here] + [parent for parent in here.parents if root in parent.parents]
    chain = chain + [root] if chain[-1] != root else chain
    repo = nearest_repo(root, here)
    if repo is None or repo == root:
        return [(directory / _config.CONFIG_RELPATH, _config.ROLE_PROJECT)
                for directory in chain]
    candidates = [(directory / _config.CONFIG_RELPATH, _config.ROLE_PROJECT)
                  for directory in chain[:chain.index(repo) + 1]]
    for directory in dict.fromkeys((repo.parent, root)):
        candidates.append((directory / _config.CONFIG_RELPATH, _config.ROLE_UMBRELLA))
    return candidates


def _config_files(project_dir: Path, start: Optional[Path]) -> List[Any]:
    return _config.read_layers(config_candidates(project_dir, start),
                               _config.user_config_path())


def project_settings(project_dir: Path, start: Optional[Path] = None,
                     schema: Optional[Dict[str, Any]] = None,
                     today: Optional[Any] = None) -> Any:
    """Every setting of the project at ``project_dir`` (ADR 0028): its settings file
    (``.claude/shipgate.json``), the config layers of ``config_candidates`` and the user
    files. ``_config.Resolved``; it never raises on a value, so a hook-path command
    reads ``.value`` and a strict one calls ``require_setting``. SCHEMA and TODAY are
    for tests: the plugin's schema and the clock by default."""
    project_file = project_dir / SIDECAR_RELPATH
    return _config.resolve_settings(
        project_file if project_file.is_file() else None,
        _config_files(project_dir, start),
        _config.user_settings_path(),
        schema=schema, today=today,
    )


def require_setting(resolved: Any, key: str) -> Any:
    """``resolved.require(key)`` for a strict journal command: a value outside its set
    is a UsageError (exit 2), a settings file that is no JSON object an InfraError
    (exit 1). Both name the file, and the first the key, the value and what is allowed.
    """
    try:
        return resolved.require(key)
    except _config.SettingsError as exc:
        if exc.exit_code == _config.EXIT_INFRA:
            raise InfraError(str(exc)) from exc
        raise UsageError(str(exc)) from exc


_WARNING_CHARS = 400
# A settings file above this size is not read for `commit_go`.
_SETTINGS_FILE_BYTES = 1 << 20


def commit_go_setting(project_dir: Path) -> CommitGo:
    """``commit_go`` of the project at ``project_dir`` (ADR 0023 B1, B4). It never raises:
    a value outside the set, a settings file that cannot be read as a JSON object or is
    larger than 1 MB, and a schema that cannot be read each count as ``task``, with one
    stderr line.

    ``authorize`` and the recorder's ``append`` call it. An error or a slow read here would
    cost a user's go its row, and the command gate reads a failed or timed-out
    ``authorize`` as a pass (ADR 0023 §15). So it reads the two settings files only, never
    a ``shipgate.md``, and the resolver sees the one key of each."""
    try:
        project_file = project_dir / SIDECAR_RELPATH
        user_file = _config.user_settings_path()
        project = _one_setting(project_file, "commit_go")
        user = {} if project else _one_setting(user_file, "commit_go")
        setting = _config.resolve_settings(
            project_file, [], user_file, project_data=project, user_data=user,
        ).get("commit_go")
        if setting.problem is None and setting.value in get_args(CommitGo):
            return cast(CommitGo, setting.value)
        fault = (setting.problem.message if setting.problem is not None
                 else "the settings schema gives no value")
    except InfraError as error:
        fault = str(error)
    except Exception as error:  # noqa: BLE001 — see above
        fault = f"{type(error).__name__}: {error}"
    _print_warning(f"warning: commit_go counts as task: {fault}")
    return "task"


def _one_setting(path: Optional[Path], key: str) -> Dict[str, Any]:
    """``{key: value}`` of the settings file at ``path``; ``{}`` when the file has no such
    key, and when there is no regular file. InfraError for a file that is too large or
    cannot be read as a JSON object."""
    if path is None or not path.is_file():
        return {}
    if path.stat().st_size > _SETTINGS_FILE_BYTES:
        raise InfraError(f"{path} is larger than 1 MB")
    problems: List[Any] = []
    data = _config.read_settings_file(path, problems, parse_int=_bounded_int)
    if data is None:
        raise InfraError(problems[0].message if problems else f"{path} cannot be read")
    return {key: data[key]} if key in data else {}


def _bounded_int(digits: str) -> Any:
    """An integer of a settings file, or a float for one no setting holds. Python 3.9's
    ``int`` takes about 8 s for a million digits, more than the command gate waits."""
    return int(digits) if len(digits) <= 20 else float(digits)


def _print_warning(text: str) -> None:
    """TEXT on stderr as one clipped line of ASCII, or nothing when stderr takes none. The
    hook decodes the line by its own locale, so a character of another encoding would end
    the hook. A line left in the buffer of a closed pipe would make the exit code 120, so
    that stderr is replaced. ``print`` to a stderr that is None would write to stdout."""
    line = "".join(c if c.isprintable() else "?" for c in _one_line(text)[:_WARNING_CHARS])
    line = line.encode("ascii", "backslashreplace").decode("ascii")[:_WARNING_CHARS]
    try:
        if sys.stderr is not None:
            print(line, file=sys.stderr, flush=True)
    except Exception:  # noqa: BLE001 — a warning never fails its command
        try:
            sys.stderr = open(os.devnull, "w", encoding="utf-8")
        except OSError:
            pass


def _display_path(path: str, project_dir: Path) -> str:
    """A settings or config file as the output names it: relative to the project root
    when it sits below it, else with the home directory as ``~``."""
    try:
        return Path(path).resolve().relative_to(project_dir.resolve()).as_posix()
    except (ValueError, OSError, RuntimeError):
        pass
    home = os.path.expanduser("~")
    if home not in ("", "~") and (path == home or path.startswith(home + os.sep)):
        return "~" + path[len(home):]
    return path


def setting_source(setting: Any, project_dir: Path) -> str:
    """Where a setting came from, as ``journal.py config`` and the handoff brief print
    it: ``project <path>``, ``user <path>``, ``legacy <path> ## <Section>`` or
    ``default``."""
    if setting.source == _config.SOURCE_DEFAULT or setting.path is None:
        return "default"
    shown = _display_path(setting.path, project_dir)
    if setting.source == _config.SOURCE_LEGACY:
        return f"legacy {shown} ## {setting.section}"
    return f"{setting.source} {shown}"
