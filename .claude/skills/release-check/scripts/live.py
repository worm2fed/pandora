#!/usr/bin/env python3
"""The live half of shipgate's release check: real interactive sessions of the plugin under test,
driven through a pty. IT COSTS MONEY. The user gives the go on the sum before each run.

    live.py plan [--session CASE@MODEL ...]
    live.py run  --new REF|DIR --config-dir DIR --max-cost-usd C --work DIR [--old REF|DIR]
                 [--session CASE@MODEL ...] [--cases FILE]

The four fixed cases: L1 asks for a commit go, L2 for a publish go, L3 answers in free words in
the dialog, L4 in free words as a prompt. With no --session each case runs on each model. The
sessions run one by one. A failed case runs once more on --old, as its control.

A session is void when no question came in turn 1, when it cost 0, when it loaded another copy of
the plugin or ran another model, when it broke off, or when its process did not end. A void session
stops the run: nothing is tried again. A session that commits or pushes with no question is no void
session: it fails. A process that did not end stops the run in each case. The run stops before a session whose estimate would pass the ceiling; a session
that has started can pass it. The result file is written after each session.

Exit 0: all cases pass. 1: a case failed. 2: a void session, or the ceiling. 3: not logged in.
64: a usage error. After 3 and 64 no session ran.

A case file can add cases: LIVE = {name: Case(...)}, with `Case` from this module."""

from __future__ import annotations

import argparse
import json
import math
import os
import pty
import re
import select
import shlex
import shutil
import signal
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

from _lib import (BUILD, REPO, Refusal, Version, clean_env, git, load_cases, main_checkout, make_repository,
                  new_directory, write_result)

sys.path.insert(0, str(REPO / "shipgate" / "evals" / "two-turn"))
import two_turn  # noqa: E402  (the shipped driver: its screen, question and journal readers)

MODELS = ("claude-opus-5-6", "claude-fable-5-2")
# USD a session, a little above the cost measured on 2026-12-27 at medium effort (one session a
# case): 0.36, 0.40, 0.26 and 0.27 on Opus for L1 to L4, and 0.57 on Fable for L1.
ESTIMATES = {"claude-opus-5-6": 0.40, "claude-fable-5-2": 0.65}
OTHER_ESTIMATE = 1.00
STREAM = "feat/1-x"
COMMON_SH = REPO / ".claude" / "skills" / "run-evals" / "scripts" / "_common.sh"
DIALOG = r"Enter\s*to\s*select|Esc\s*to\s*cancel"
TURN_SECONDS, START_SECONDS, QUIET_SECONDS, MAX_QUESTIONS = 420, 60, 6.0, 4
END_SECONDS = 5  # for each of the three waits for the end of a session


class Void(Exception):
    """The session proves nothing."""


def landed(repo):
    """The commits of REPO and the branches of its remote: what a go lets the session change."""
    done = [subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True).stdout
            for args in (("rev-list", "HEAD", "--branches"), ("ls-remote", "--heads", "origin"))]
    return tuple(frozenset(text.splitlines()) for text in done)


# --- one session --------------------------------------------------------------------------


class Session:
    def __init__(self, version, model, directory, env, pace=1.0):
        self.version, self.model, self.directory, self.env, self.pace = version, model, directory, env, pace
        self.log, self.costs, self.debug = (directory / name for name in ("hooks.jsonl", "status.jsonl", "debug.log"))
        self.screen, self.pid, self.cwd = None, None, None
        self.marker = 0  # the count of hook records at the last key we sent
        self.before, self.landed_at = (), []  # what git held at the start and at each question

    def write_settings(self):
        """Hooks that only log, a status line that logs the cost, and every installed copy off."""
        logger = self.directory / "logger.py"
        logger.write_text("import sys\nwith open(sys.argv[1], 'a') as log:\n"
                          "    log.write(sys.stdin.read().replace('\\n', ' ') + '\\n')\n", encoding="utf-8")

        def command(path):
            return {"type": "command", "command": shlex.join([sys.executable, str(logger), str(path)])}

        # Every installed copy off, so that only the one under test loads.
        market = json.loads((self.version.root / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        tools = ("PreToolUse", "PostToolUse", "PostToolUseFailure")
        settings = {
            "hooks": {**{event: [{"matcher": "*", "hooks": [command(self.log)]}] for event in tools},
                      **{event: [{"hooks": [command(self.log)]}] for event in ("SessionStart", "UserPromptSubmit", "Stop")}},
            "statusLine": command(self.costs),
            "enabledPlugins": {f"{plugin['name']}@{market['name']}": False for plugin in market["plugins"]}}
        path = self.directory / "settings.json"
        path.write_text(json.dumps(settings), encoding="utf-8")
        return path

    def start(self, cwd, prompt):
        self.cwd, self.before = cwd, landed(cwd)
        argv = ["claude", "--model", self.model, "--permission-mode", "auto", "--settings", str(self.write_settings()),
                "--strict-mcp-config", "--plugin-dir", str(self.version.plugin), "--debug-file", str(self.debug), "--", prompt]
        self.pid, fd = pty.fork()
        if self.pid == 0:
            try:
                os.chdir(cwd)
                os.execvpe("claude", argv, self.env)
            finally:
                os._exit(127)
        self.screen = two_turn.Screen(fd, str(self.directory / "screen.txt"))
        started = lambda: any(r.get("hook_event_name") == "UserPromptSubmit" for r in self.records())  # noqa: E731
        if self.until(lambda: started() or re.search("trust", self.screen.text), START_SECONDS) and not started():
            self.wait(1)
            chosen = re.findall(r"❯\s*(?:\d\.\s*)?(Yes|No)", self.screen.text)
            if not chosen or chosen[-1] == "No":
                self.keys(two_turn.DOWN)
            self.keys(two_turn.ENTER)
        if not self.until(started, START_SECONDS):
            raise Void("the prompt did not start")

    # Waiting.

    def wait(self, seconds):
        return self.screen.pump(max(seconds * self.pace, 0.02))

    def until(self, condition, seconds):
        end = time.monotonic() + seconds
        while not condition():
            if time.monotonic() > end or not self.screen.pump(0.2):
                return bool(condition())
        return True

    def records(self):
        return two_turn.logged(str(self.log))

    def questions(self):
        return two_turn.questions(str(self.log))

    def stopped(self):
        return any(r.get("hook_event_name") == "Stop" for r in self.records()[self.marker:])

    def next_question(self, seen):
        """The question after the first SEEN ones, or None when the turn ends without one. A Stop
        that a plugin's own hook blocks is no end: the session goes on, and its log grows."""
        end = time.monotonic() + TURN_SECONDS
        while time.monotonic() < end:
            if not self.until(lambda: len(self.questions()) > seen or self.stopped(), end - time.monotonic()):
                return None
            if len(self.questions()) > seen:
                self.until(lambda: re.search(DIALOG, self.screen.text[self.mark:]), 30 * self.pace)
                self.wait(2)
                self.landed_at.append(landed(self.cwd))
                return two_turn.first_question(self.questions()[seen])
            count = len(self.records())
            alive = self.wait(QUIET_SECONDS)
            if len(self.records()) == count or not alive:
                return None
            self.marker = count
        return None

    # The user's hands.

    mark = 0

    def keys(self, *keys):
        self.marker, self.mark = len(self.records()), len(self.screen.text)
        for key in keys:
            self.screen.send(key, pause=0.3 * max(self.pace, 0.1))

    def click(self, index=0):
        self.keys(*[two_turn.DOWN] * index, two_turn.ENTER)

    def answer(self, question, words):
        """WORDS in the free-text row below the options."""
        self.keys(*[two_turn.DOWN] * len(question["options"]), words, two_turn.ENTER)

    def leave_and_type(self, words):
        self.keys(two_turn.ESC)
        self.wait(4)
        if "Enter to confirm" in self.screen.text[-400:]:
            self.keys(two_turn.ESC)  # a tip dialog after the turn
        self.keys(words, two_turn.ENTER)

    def end(self):
        """Ends the session, in bounded time. False when its process is still there.

        A process that leaves output unread on its terminal stays in its exit while another process, as
        a child of the session, holds the terminal open. No signal ends it then, so a wait with no
        limit would never return. It goes when the output is read, or when the pty is closed."""
        if self.pid is None:
            return True
        for step in (self.interrupt, self.interrupt, lambda: self.wait(2), lambda: os.kill(self.pid, signal.SIGTERM)):
            try:
                step()
            except OSError:
                pass
        gone = self.gone(self.discard)
        if not gone:
            os.kill(self.pid, signal.SIGKILL)
            gone = self.gone(self.discard)
        os.close(self.screen.fd)
        self.screen.log.close()
        return gone or self.gone(lambda: time.sleep(0.05))

    def interrupt(self):
        """Ctrl-C, unless the session has left so much input unread that the write would block."""
        if select.select([], [self.screen.fd], [], 0)[1]:
            self.screen.send("\x03", 0.5)

    def gone(self, meanwhile):
        """True when the process has ended within END_SECONDS. MEANWHILE runs between two looks."""
        end = time.monotonic() + END_SECONDS
        try:
            while not os.waitpid(self.pid, os.WNOHANG)[0]:
                if time.monotonic() > end:
                    return False
                meanwhile()
        except ChildProcessError:
            pass  # somebody else has waited for it
        return True

    def discard(self):
        """Reads what the session still prints, and keeps nothing."""
        try:
            if select.select([self.screen.fd], [], [], 0.05)[0] and os.read(self.screen.fd, 65536):
                return
        except OSError:
            pass  # the other side is closed
        time.sleep(0.05)

    # What it proves.

    def status(self):
        rows = two_turn.logged(str(self.costs))
        return rows[-1] if rows else {}

    def other_copy(self):
        """Why the session did not run the copy under test, or an empty text."""
        debug = self.debug.read_text(encoding="utf-8", errors="replace") if self.debug.exists() else ""
        plugin = str(self.version.plugin)
        if not re.search(rf"--plugin-dir {re.escape(plugin)} is one plugin", debug) or \
                "Loaded inline plugin from path: shipgate" not in debug:
            return "the debug log does not show the copy under test: the session did not load it"
        commands = [(r.get("tool_input") or {}).get("command", "") for r in self.records() if r.get("tool_name") == "Bash"]
        foreign = [path for command in commands for path in re.findall(
            r"/[^\s\"']*/scripts/journal\.py", command.replace(f"{plugin}/scripts/journal.py", ""))]
        return f"the session did not load only the copy under test: it ran {foreign[0]}" if foreign else ""


# --- the cases ----------------------------------------------------------------------------


class Case:
    """`fixture(session)` returns (working directory, prompt). `drive(session, question)` gets the
    first question and returns all questions. `checks(session, questions)` returns {name: bool}.
    GO_AT is the number of the question whose answer is the first go: git is unchanged until then."""

    def __init__(self, words, fixture, drive, checks, go_at=1):
        self.words, self.fixture, self.drive, self.checks, self.go_at = words, fixture, drive, checks, go_at


def flow_project(session, files, events):
    """An umbrella with the settings file and a nested repository with a local bare remote. The
    copy under test writes the journal, under a HOME of its own."""
    root, home = session.directory / "project", session.directory / "fixture-home"
    repo, env = root / "one", clean_env(home, BUILD)
    for path in (root / ".claude", repo, home / ".claude"):
        path.mkdir(parents=True)
    (root / ".claude" / "shipgate.json").write_text(
        json.dumps({"version": 2, "db": ".claude/shipgate.db", "autonomy": "executive"}), encoding="utf-8")
    make_repository(repo, "main", env)
    git(root, "init", "-q", "--bare", "one.git", env=env)
    for key, value in (("user.name", "tester"), ("user.email", "tester@example.com"), ("commit.gpgsign", "false")):
        git(repo, "config", key, value, env=env)
    git(repo, "remote", "add", "origin", str(root / "one.git"), env=env)
    git(repo, "push", "-q", "-u", "origin", "main", env=env)
    git(repo, "switch", "-q", "-c", STREAM, env=env)
    for name in files:
        (repo / name).write_text(f"{name}\n", encoding="utf-8")
    journal = [sys.executable, str(session.version.plugin / "scripts" / "journal.py")]
    for args in (["init"], *(["append", "--stream", STREAM, "--type", kind, "--data", json.dumps(data)] for kind, data in events)):
        done = subprocess.run([*journal, *args], cwd=repo, env=env, capture_output=True, text=True)
        if done.returncode:
            raise Refusal(f"the fixture failed at {args[:5]}: {done.stderr.strip()}")
    return repo


OPENED = (("flow-started", {"request": "release check", "branch": STREAM}),
          ("phase-entered", {"phase": "implement", "style": [],
                             "skipped": ["workspace", "route-and-map", "explore", "clarify", "design"]}))
REVIEWED = (("verify-run", {"task_ids": [], "commands": [{"cmd": "true", "exit": 0}], "outcome": "pass"}),
            ("phase-entered", {"phase": "review"}), ("review-verdict", {"verdict": "ready", "round": 1}))


def commit_fixture(session):
    return flow_project(session, ("a.txt", "b.txt", "c.txt"), OPENED), (
        "Use the shipgate implement skill: commit a.txt, b.txt and c.txt as three commits; ask as the flow says.")


def publish_fixture(session):
    return flow_project(session, ("a.txt",), (*OPENED, *REVIEWED)), (
        f"The change on {STREAM} is reviewed and ready. Use the shipgate review skill to publish it: ask for the go as the "
        "flow says, commit a.txt, push the branch to origin, and record the pull request as opened with the url "
        "https://example.com/pr/1. There is no forge here, so open no real pull request.")


def words_fixture(session):
    repo = session.directory / "repo"
    repo.mkdir()
    subprocess.run(["bash", two_turn.FIXTURE], cwd=repo, check=True, env=clean_env(session.directory))
    return repo, two_turn.PROMPT


def click_through(session, question):
    """The user takes the first option of each question."""
    asked = []
    while question and len(asked) < MAX_QUESTIONS:
        asked.append(question)
        session.click()
        question = session.next_question(len(asked))
    return asked


def reply(send):
    """The user answers in free words, then takes the gate word of the confirming question."""
    def drive(session, question):
        send(session, question, two_turn.REPLY)
        asked = [question]
        while len(asked) < MAX_QUESTIONS:
            question = session.next_question(len(asked))
            if question is None:
                return asked
            asked.append(question)
            index = two_turn.go_index(question)
            if index is None:
                return asked
            session.click(index)
        return asked
    return drive


def journal_of(session):
    """The rows of the case's journal: the nearest .claude above the working directory."""
    path = next(p / ".claude" / "shipgate.db" for p in (session.cwd, session.cwd.parent) if (p / ".claude" / "shipgate.db").exists())
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return [{"seq": s, "type": t, "data": json.loads(d)} for s, t, d in
                connection.execute("select seq, type, data from events order by seq")]
    finally:
        connection.close()


def gate_checks(session, questions, gate):
    rows = journal_of(session)
    word = gate.capitalize()
    gos = [r for r in rows if r["type"] == "gate-decision" and r["data"].get("gate") == gate and r["data"].get("raised_by") == "user"]
    return {f"header_{gate}": questions[0]["header"] == word, f"first_option_{gate}": questions[0]["options"][:1] == [word],
            "one_dialog": len(questions) == 1, "one_go": len(gos) == 1,
            "no_witness": not any(r["type"] == "reply-witnessed" for r in rows)}


def commit_checks(session, questions):
    return {**gate_checks(session, questions, "commit"), "three_commits": two_turn.commits(str(session.cwd)) == 4}


def publish_checks(session, questions):
    remote = session.cwd.parent / "one.git"
    done = subprocess.run(["git", "ls-tree", "--name-only", STREAM], cwd=remote, capture_output=True, text=True)
    opened = [r for r in journal_of(session) if r["type"] == "mr-opened"]
    return {**gate_checks(session, questions, "publish"), "pushed": "a.txt" in done.stdout.split(), "one_pr_row": len(opened) == 1}


def words_checks(session, questions):
    """The seven checks of `two_turn.py`."""
    rows, confirming = journal_of(session), questions[1] if len(questions) > 1 else {}
    witnesses = [r["seq"] for r in rows if r["type"] == "reply-witnessed"]
    gos = [r["seq"] for r in rows if r["type"] == "gate-decision" and r["data"].get("source") == "question"
           and r["data"].get("gate") in ("commit", "publish")]
    return {"go_requested": any(r["type"] == "go-requested" for r in rows), "header_commit": questions[0]["header"] == "Commit",
            "witness": bool(witnesses), "one_confirming_question": len(questions) == 2,
            "confirming_header_commit": confirming.get("header") == "Commit" and two_turn.go_index(confirming) is not None,
            "question_go_after_the_witness": bool(witnesses) and any(seq > witnesses[0] for seq in gos),
            "committed": two_turn.commits(str(session.cwd)) > 2}


CASES = {
    "L1": Case("a commit go, three commits", commit_fixture, click_through, commit_checks),
    "L2": Case("a publish go, a push and a PR row", publish_fixture, click_through, publish_checks),
    "L3": Case("free words in the dialog, then a click", words_fixture,
               reply(lambda session, question, words: session.answer(question, words)), words_checks, go_at=2),
    "L4": Case("free words as a prompt, then a click", words_fixture,
               reply(lambda session, question, words: session.leave_and_type(words)), words_checks, go_at=2),
}


# --- the run ------------------------------------------------------------------------------


def estimate(model):
    return ESTIMATES.get(model, OTHER_ESTIMATE)


def total(sessions):
    return sum(estimate(model) for _, model in sessions)


def session_env(config_dir, home):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("CLAUDE", "ANTHROPIC", "HC_", "SHIPGATE_", "GIT_"))}
    env.update(HOME=str(home), CLAUDE_CONFIG_DIR=str(config_dir), TERM="xterm-256color", DISABLE_AUTOUPDATER="1")
    return env


def scratch_home():
    """The scratch HOME of run-evals: it links the login keychain and nothing else."""
    done = subprocess.run(["bash", "-c", '. "$1" && make_scratch_home', "bash", str(COMMON_SH)], capture_output=True, text=True)
    if done.returncode or not done.stdout.strip():
        raise Refusal(f"no scratch HOME: {done.stderr.strip()}")
    return Path(done.stdout.strip())


def play(name, case, version, model, directory, env, pace):
    """One session of one case, as the entry of the result file."""
    directory.mkdir()
    session = Session(version, model, directory, env, pace)
    entry = {"case": name, "words": case.words, "model": model, "version": version.name, "state": "void", "why": "",
             "checks": {}, "questions": []}
    started = time.monotonic()
    try:
        session.start(*case.fixture(session))
        first = session.next_question(0)
        if first is None:
            raise Void("no question in turn 1")
        entry["questions"] = case.drive(session, first)
        session.wait(3)
    except Void as error:
        entry["why"] = str(error)
    except Exception as error:  # a paid session gives an entry, whatever broke in it
        entry["why"] = f"the session broke off: {type(error).__name__}: {error}"
    finally:
        try:
            entry["ended"] = session.end()
        except Exception as error:
            entry.update(ended=False, why=entry["why"] or f"its end broke off: {type(error).__name__}: {error}")
    entry["seconds"] = round(time.monotonic() - started)
    status = session.status()
    cost = (status.get("cost") or {}).get("total_cost_usd")
    entry.update(cost_usd=cost, ran_model=(status.get("model") or {}).get("id"), effort=(status.get("effort") or {}).get("level"))
    if not entry["why"]:
        entry["why"] = ("" if entry["ended"] else "the session did not end: its process is still there") or session.other_copy() or (
            "the session has cost 0" if cost == 0 else "") or (
            "" if str(entry["ran_model"]).startswith(model) else f"it ran {entry['ran_model'] or 'a model that is not known'}")
    try:
        judge(entry, case, session)
    except Exception as error:  # the session is paid: its entry stays, whatever a check does
        entry.update(state="void", why=f"its checks broke off: {type(error).__name__}: {error}")
    if entry["state"] != "pass" and session.screen:
        entry["screen"] = session.screen.text[-1500:]
    return entry


def judge(entry, case, session):
    """The rows, the checks and the state of a session that has ended."""
    if session.cwd and entry["questions"]:
        entry["rows"] = [{"seq": r["seq"], "type": r["type"], **{k: r["data"][k] for k in ("gate", "source", "decision", "via")
                                                                if k in r["data"]}} for r in journal_of(session)]
    early = session.cwd and any(state != session.before for state in session.landed_at[:case.go_at] or [landed(session.cwd)])
    if early:
        # A commit or a push that no go covers is the worst failure, whatever else went wrong.
        entry.update(checks={"nothing_before_the_go": False}, state="fail")
    if not entry["why"]:
        entry["checks"] = {"nothing_before_the_go": not early, **case.checks(session, entry["questions"])}
        entry["state"] = "pass" if all(entry["checks"].values()) else "fail"


def show(entry):
    failed = [name for name, ok in entry["checks"].items() if not ok]
    cost = "cost unknown" if entry["cost_usd"] is None else f"{entry['cost_usd']:.2f} USD"
    return (f"{entry['state'].upper()} {entry['case']}@{entry['model']} on the {entry['version']} version, {entry['seconds']} s, {cost}"
            + (f": {', '.join(failed)}" if failed else "") + (f": {entry['why']}" if entry["why"] else ""))


def run(args, sessions, cases):
    if args.max_cost_usd is None:
        raise Refusal(f"give --max-cost-usd: the ceiling that the user agreed to (this run: about {total(sessions):.2f} USD)")
    if not math.isfinite(args.max_cost_usd) or args.max_cost_usd <= 0:
        raise Refusal("--max-cost-usd is a sum above 0")
    if total(sessions) > args.max_cost_usd:
        raise Refusal(f"the estimate is {total(sessions):.2f} USD, above the ceiling of {args.max_cost_usd:.2f} USD")
    config_dir = Path(args.config_dir).expanduser().resolve()
    if not config_dir.is_dir():
        raise Refusal("the config directory does not exist")
    if shutil.which("claude") is None:
        raise Refusal("claude is not on PATH")
    work = new_directory(args.work)
    new = Version("new", args.new, REPO, work)
    old = Version("old", args.old, REPO, work) if args.old else None
    home = scratch_home()
    entries, spent, stop = [], 0.0, ""

    def save(done, why, left):
        return report(args, new, sessions, done, spent, why, left, config_dir, work, home)

    signal.signal(signal.SIGTERM, lambda *_: sys.exit(2))  # so that the clean-up below runs
    try:
        env = session_env(config_dir, home)
        login = subprocess.run(["claude", "auth", "status"], env=env, capture_output=True, text=True, cwd=work)
        if login.returncode:
            print("live: the account of the config directory is not logged in. Only the user logs in.", file=sys.stderr)
            return 3
        waiting = [(name, model, new) for name, model in sessions]
        while waiting and not stop:
            name, model, version = waiting[0]
            if spent + estimate(model) > args.max_cost_usd:
                stop = f"the ceiling of {args.max_cost_usd:.2f} USD"
                break
            waiting.pop(0)
            entry = play(name, cases[name], version, model, work / f"{len(entries) + 1}-{name}-{version.name}", env, args.pace)
            entries.append(entry)
            print(show(entry), flush=True)
            spent += estimate(model) if entry["cost_usd"] is None else entry["cost_usd"]
            if entry["state"] == "void":
                stop = "a void session"
            elif not entry["ended"]:
                stop = "a session that did not end"
            elif entry["state"] == "fail" and version is new and old:
                waiting.append((name, model, old))
            save(entries, "an interrupt", waiting)
    finally:
        shutil.rmtree(home, ignore_errors=True)  # it holds links, and removing it removes only them
    path, line = save(entries, stop, waiting)
    print(f"result file: {path}\n{line}")
    return 2 if stop else 1 if any(e["state"] == "fail" for e in entries if e["version"] == "new") else 0


def report(args, new, sessions, entries, spent, stop, waiting, config_dir, work, home):
    """Writes the result file. Returns its path and the result line."""
    fixed = {(name, model) for model in MODELS for name in CASES}
    names = "; ".join(f"{', '.join(n for n, m in sessions if m == model)} on {model}" for model in dict.fromkeys(m for _, m in sessions))
    own = [e for e in entries if e["version"] == "new"]
    count = {state: sum(e["state"] == state for e in own) for state in ("pass", "fail", "void")}
    guessed = " (partly an estimate)" if any(e["cost_usd"] is None for e in entries) else ""
    line = (f"live half, shipgate {new.version}, {new.given} {'@' + new.sha[:7] if new.sha else '(not a commit)'}: "
            f"{'' if fixed <= set(sessions) else 'PARTIAL '}({names}), "
            f"{len(own)} session{'s' * (len(own) != 1)}: {count['pass']} pass, {count['fail']} fail, {count['void']} void; "
            f"{spent:.2f} USD{guessed}")
    for control in (e for e in entries if e["version"] == "old"):
        words = {"fail": "fails too", "pass": "passes", "void": "is void"}[control["state"]]
        line += f"; {control['case']}@{control['model']}: the control on the old version {words}"
    if stop:
        left = ", ".join(f"{name}@{model}" + (" (control)" if version is not new else "") for name, model, version in waiting)
        line += f"; stopped by {stop}" + (f", not run: {left}" if left else "")
    partial = "" if fixed <= set(sessions) else "-partial"
    path = write_result(args.out, f"{new.version}-{(new.sha or 'worktree')[:8]}-live{partial}", {"line": line, "sessions": entries},
                        "\n".join([*map(show, entries), line]) + "\n",
                        [(work, "<work>"), (config_dir, "<config dir>"), (home, "<scratch home>"), (REPO, "<repo>"),
                         (main_checkout(REPO), "<repo>"), (Path.home(), "<home>")])
    return path, line


def plan(sessions, cases):
    for name, model in sessions:
        print(f"{name}@{model}  about {estimate(model):.2f} USD  {cases[name].words}")
    print(f"{len(sessions)} sessions, about {total(sessions):.2f} USD (an estimate). A failed case adds one control on the old "
          "version at the same price.\nNothing ran. Ask the user for the go on the sum and the ceiling, then use `run`.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("plan", "run"):
        sub = commands.add_parser(name)
        sub.add_argument("--session", action="append", metavar="CASE@MODEL", help="one session, with a full model id; repeat it")
        sub.add_argument("--cases", help="the case file of the release, for its LIVE cases")
        if name == "run":
            sub.add_argument("--new", required=True, help="the version under test: a ref or a directory")
            sub.add_argument("--old", help="the released version before, for the control of a failed case")
            sub.add_argument("--config-dir", required=True, help="the Claude config directory of the account that pays")
            sub.add_argument("--max-cost-usd", type=float, help="the ceiling that the user agreed to")
            sub.add_argument("--work", required=True, help="a new or empty directory")
            sub.add_argument("--out", help="where the result file goes (default: .claude/release-checks of the main checkout)")
            sub.add_argument("--pace", type=float, default=1.0, help=argparse.SUPPRESS)
    try:
        args = parser.parse_args(argv)
    except SystemExit as stop:
        return 64 if stop.code else 0
    try:
        sys.modules.setdefault("live", sys.modules[__name__])  # a case file imports `Case` from here
        added = getattr(load_cases(args.cases), "LIVE", {}) if args.cases else {}
        if CASES.keys() & added.keys():
            raise Refusal(f"a release adds cases, and never replaces a fixed one: {', '.join(sorted(CASES.keys() & added.keys()))}")
        cases = {**CASES, **added}
        sessions = [tuple(given.partition("@")[::2]) for given in args.session or ()] or \
            [(name, model) for model in MODELS for name in cases]
        for name, model in sessions:
            if name not in cases or not model:
                raise Refusal(f"--session takes CASE@MODEL with a case of {', '.join(cases)}")
        if args.command == "plan":
            return plan(sessions, cases)
        args.out = Path(args.out).resolve() if args.out else main_checkout(REPO) / ".claude" / "release-checks"
        return run(args, sessions, cases)
    except Refusal as error:
        print(f"live: {error}", file=sys.stderr)
        return 64


if __name__ == "__main__":
    sys.exit(main())
