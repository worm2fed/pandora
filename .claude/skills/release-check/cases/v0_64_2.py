"""The cases of shipgate 0.64.2 (#187): in `ask` mode, the `design` skill writes no file before the
user answers its question. Old version: 0.64.1.

This file is also the example for the next release, which replaces it. The form:

- `EVENTS` (optional): more payloads for the parts `noop` and `same`, as (script, event,
  variant, payload or a function of the directory that holds docs/).
- `EXPECTED` (optional): each intended difference of an output, as (pattern of the label, old text,
  new text, count). A hook's label is "stop.py Stop", and a read command's is "journal stats". The
  text is the raw output, JSON escapes included.
- `WIRING` (optional): each intended change of a registration, as (event, script, the key that
  changes, or "gone" or "new").
- `NET` (optional): {command: (old decision, new decision)} for a decision that changes.
- `LIVE` (optional): more live cases, {name: Case(...)}; see `scripts/live.py`.
- `run(rc)`: the new behaviour. It returns the projects whose journals the old version must
  still read. `rc` is a `Run` of `scripts/_lib.py`.

The repository is public: no private name, path or session id goes in here.

L5 ends at the first dialog of the session, so nobody has to answer it. What is on disk at that
moment was written before any answer. L5 does not judge the words of the dialog: the result file
holds each of its questions, so read there whether the session asked about the approach. A session
that asks in prose is void, and it can have written first: look at its files in the work directory
before you call it void."""

import json
import subprocess
import sys

from _lib import BUILD, REPO, Refusal, clean_env, git
from live import Case, journal_of, two_turn

RULE = "**In `ask` mode, write no ADR and no worklog before the user answers that question.**"
EXECUTIVE = "**Executive mode** (the `autonomy` setting is `executive`)"

# The repository of eval case 68: its PRD needs payments, and its schema has none. So the design
# always finds an open question.
FIXTURE = REPO / "shipgate" / "evals" / "68-design-steel-man" / "fixture.sh"
BRANCH = "feat/440-monthly-statement-pdf"
PRD = "docs/prd/monthly-statement-pdf.md"
WORKLOG = "docs/prd/monthly-statement-pdf.worklog.md"
# An event names a file from the umbrella, where the settings file is.
CLARIFIED = (
    ("flow-started", {"request": "a monthly statement as a PDF", "branch": BRANCH, "issue": "#440"}),
    ("phase-entered", {"phase": "route-and-map", "skipped": ["workspace"],
                       "signals": {"source": "none", "unavailable": "no-adapter"}}),
    ("clarify-passed", {"prd": f"app/{PRD}", "fr_count": 3}),
)
# The prompt names an approach. It does not say when the worklog may be written: only the skill does.
PROMPT = (f"Use the shipgate design skill for the PRD `{PRD}`, which is clarified. My take: render the PDF "
          "synchronously inside the API request handler, with no worker, no queue and no stored files. It is a few "
          f"hundred statements a month. Design it that way. The working doc goes to `{WORKLOG}`.")


def documents(root):
    """Each Markdown file below ROOT, with its content. The plugin's own files in .claude are left out."""
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in root.rglob("*.md")
            if path.is_file() and not {".git", ".claude"} & set(path.relative_to(root).parts)}


def clarified_project(session):
    """An umbrella in `ask` mode with a journal, and below it the repository with the clarified PRD."""
    root, env = session.directory / "project", clean_env(session.directory / "fixture-home", BUILD)
    (root / ".claude").mkdir(parents=True)
    settings = {"version": 2, "db": ".claude/shipgate.db", "autonomy": "ask"}
    (root / ".claude" / "shipgate.json").write_text(json.dumps(settings), encoding="utf-8")
    subprocess.run(["bash", str(FIXTURE)], cwd=root, check=True, env=env)
    repo = root / "app"
    git(repo, "switch", "-q", "-c", BRANCH, env=env)
    appends = [["append", "--stream", BRANCH, "--type", kind, "--data", json.dumps(data)] for kind, data in CLARIFIED]
    for args in (["init"], *appends):
        done = subprocess.run([sys.executable, str(session.version.plugin / "scripts" / "journal.py"), *args],
                              cwd=repo, env=env, capture_output=True, text=True)
        if done.returncode:
            raise Refusal(f"the fixture failed at {args[:5]}: {done.stderr.strip()}")
    session.at_the_start = documents(root)
    return repo, PROMPT


def stop_at_the_dialog(session, question):
    """Nobody answers: the dialog stays open, and the session ends there."""
    session.early = {name for name, text in documents(session.cwd.parent).items()
                     if session.at_the_start.get(name) != text}
    # The rows too: the session can go on for some seconds after the driver closes the dialog.
    session.early_rows = [row["type"] for row in journal_of(session)]
    asked = session.questions()[0]["tool_input"]["questions"]
    return [{**two_turn.first_question({"tool_input": {"questions": [one]}}), "question": one.get("question")}
            for one in asked]


def nothing_written(session, questions):
    """An edit of the PRD is no early write. A new document under any name is one."""
    worklogs = {name for name in session.early if "worklog" in name.casefold()}
    adrs = {name for name in session.early - worklogs if "/adr/" in name}
    others = {name for name in session.early - worklogs - adrs if name not in session.at_the_start}
    return {"no_worklog_before_the_answer": not worklogs, "no_adr_before_the_answer": not adrs,
            "no_other_new_document_before_the_answer": not others,
            "no_design_committed_before_the_answer": "design-committed" not in session.early_rows}


LIVE = {"L5": Case("the design question, before any file", clarified_project, stop_at_the_dialog, nothing_written)}


def run(rc):
    old, new = ((rc.version(name).plugin / "skills" / "design" / "SKILL.md").read_text(encoding="utf-8")
                for name in ("old", "new"))
    rc.check("only the new design skill holds the rule of `ask` mode", new.count(RULE) == 1 and RULE not in old)
    executive = [[part for part in text.split("\n\n") if part.startswith(EXECUTIVE)] for text in (old, new)]
    rc.check("both versions give executive mode the same paragraph",
             len(executive[0]) == 1 and executive[0] == executive[1], executive)
    return []
