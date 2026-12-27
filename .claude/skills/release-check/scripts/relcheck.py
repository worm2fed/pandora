#!/usr/bin/env python3
"""The scripted half of shipgate's release check: the real hooks and the real journal of two
versions, on the same data. It costs nothing, and it needs no login.

    relcheck.py check     --old REF --new REF|DIR (--cases FILE | --no-cases WHY) --work DIR
    relcheck.py installed --old REF --new REF --config-dir DIR ... (--cases FILE | --no-cases WHY) --work DIR
    relcheck.py ab        --old REF --new REF|DIR --work DIR

`check` compares the two versions and prints which halves the change owes. `installed` checks
that each installed copy equals the archive, then runs the same parts from that copy. `ab`
measures the start time of the hooks of an ordinary Bash call.

The work directory must be new or empty. Exit 0: all checks pass. 1: a check failed. 3: `ab`
refused to measure on a busy machine. 64: a usage error, and nothing ran."""

from __future__ import annotations

import argparse
import copy
import fnmatch
import json
import os
import shutil
import statistics
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from _lib import (BUILD, LEAD, LEAD_STREAM, OTHER, REPO, WORK_STREAM, Refusal, Run, Version, call, changed_paths,
                  clean_env, difference, load_cases, main_checkout, make_repository, new_directory, real_python,
                  registrations, snapshot, write_result)

PARTS = ("noop", "wiring", "same", "gates", "cases", "readers", "net")
AB_ROUNDS, AB_LIMIT_MS = 20, 5.0
NET_WORKERS = 4


# --- the events ---------------------------------------------------------------------------


def bash(command, **more):
    return {"tool_name": "Bash", "tool_input": {"command": command}, "tool_use_id": "toolu_check", **more}


QUESTION = {"questions": [{"question": "Commit?", "header": "Commit", "multiSelect": False,
                           "options": [{"label": "Commit"}, {"label": "Not yet"}]}]}


def on_file(tool, name):
    return lambda root: {"tool_name": tool, "tool_input": {"file_path": f"{root}/docs/prd/{name}.md"}, "tool_response": {}}


# (script, event, variant, payload or a function of the directory that holds docs/). A SessionStart
# variant is its source, and a tool event names its tool: `wiring` reads both.
EVENTS = (
    *(("session_start.py", "SessionStart", source, {"source": source})
      for source in ("startup", "resume", "clear", "compact", "fork")),
    *(("pre_tool_use.py", "PreToolUse", command, bash(command))
      for command in ("echo probe", "git commit -m x", "git push origin HEAD")),
    ("pre_tool_use.py", "PreToolUse", "a subagent's commit", bash("git commit -m x", agent_id="agent-check")),
    ("post_tool_use.py", "PostToolUse", "echo probe",
     bash("echo probe", tool_response={"stdout": "probe", "stderr": "", "interrupted": False})),
    ("post_tool_use.py", "PostToolUseFailure", "false", bash("false", error="Exit code 1")),
    *(("post_tool_use.py", "PostToolUse", tool, on_file(tool, name))
      for tool, name in (("Write", "write"), ("Edit", "edit"), ("NotebookEdit", "notebook"))),
    ("reply.py", "PostToolUse", "an answer",
     {"tool_name": "AskUserQuestion", "tool_use_id": "toolu_ask", "tool_input": QUESTION,
      "tool_response": {**QUESTION, "answers": {"Commit?": "Commit"}}}),
    ("reply.py", "UserPromptSubmit", "'hello'", {"prompt": "hello"}),
    ("reply.py", "UserPromptSubmit", "'publish'", {"prompt": "publish"}),
    ("stop.py", "Stop", "", {"stop_hook_active": False}),
    ("file_changed.py", "FileChanged", "", lambda root: {"file_path": f"{root}/docs/prd/changed.md", "event": "change"}),
    ("session_end.py", "SessionEnd", "", {"reason": "other"}),
)


def label_of(entry):
    return " ".join(word for word in entry[:3] if word)


def payload_of(entry, root):
    return entry[3](root) if callable(entry[3]) else entry[3]


# --- the parts ----------------------------------------------------------------------------


def noop(rc, events, cases):
    """The new version where shipgate has nothing to do. The transcript says 900,000 tokens, so a
    line about the context shows here too."""
    root = rc.work / "noop"
    home, empty, bare, null = (root / name for name in ("home", "empty", "bare", "null"))
    for path in (home / ".claude", empty, bare, null / ".claude"):
        path.mkdir(parents=True)
    make_repository(bare, LEAD_STREAM, rc.env(home))
    (null / ".claude" / "shipgate.json").write_text(json.dumps({"version": 2, "db": None}), encoding="utf-8")
    transcript = root / "session.jsonl"
    transcript.write_text(json.dumps({"type": "assistant", "isSidechain": False, "message": {
        "model": "claude-probe", "role": "assistant", "usage": {"input_tokens": 900_000, "output_tokens": 7}}}) + "\n", encoding="utf-8")
    for place, words in ((empty, "an empty directory"), (bare, "a git repository with no settings file"),
                         (null, "a project with db: null")):
        for entry in events:
            before = snapshot(root)
            done = rc.hook("new", entry[0], entry[1], LEAD, place, home,
                           {"transcript_path": str(transcript), **payload_of(entry, place)})
            after = snapshot(root)
            rc.check(f"{label_of(entry)} in {words}: exit 0, no output, no file", done.silent and before == after,
                     f"{done}" + (f"; {difference(before, after)}" if before != after else ""))


def wiring(rc, events, cases):
    driven = set()
    for entry in events:
        payload = payload_of(entry, rc.work)
        driven |= {(entry[1], word, entry[0]) for word in ("", payload.get("tool_name"), payload.get("source"))}
    old, new = registrations(rc.old.plugin), registrations(rc.new.plugin)
    lost = [f"{r['event']} {word} {r['script']}" for r in new for word in r["matcher"].split("|")
            if (r["event"], word, Path(r["script"]).name) not in driven or not (rc.new.plugin / r["script"]).is_file()]
    rc.check(f"each of the {len(new)} registered hooks has its script and a payload in the event list", new and not lost,
             "no payload or no script: " + ", ".join(lost) if lost else "")
    # A hook that is gone, async, or has another command or time limit shows in no output.
    moved = set()
    for event, script in {(r["event"], Path(r["script"]).name) for r in old + new}:
        sides = [[{"matcher": r["matcher"], "script": r["script"], **r["hook"]} for r in side
                  if (r["event"], Path(r["script"]).name) == (event, script)] for side in (old, new)]
        if len(sides[0]) != len(sides[1]):
            moved.add((event, script, "gone" if len(sides[0]) > len(sides[1]) else "new"))
        else:
            moved |= {(event, script, key) for a, b in zip(*sides) for key in a.keys() | b.keys() if a.get(key) != b.get(key)}
    declared = set(map(tuple, getattr(cases, "WIRING", ())))
    wrong = [f"changed: {' '.join(entry)}" for entry in sorted(moved - declared)]
    wrong += [f"declared, but not changed: {' '.join(entry)}" for entry in sorted(declared - moved)]
    rc.check("both versions register the same hooks, with the same command and limits", not wrong, ", ".join(wrong))


def seed(rc, name):
    """A project whose journal the OLD version made: a build stream and a lead stream, no go."""
    project = rc.project(name)
    made = [project.append("old", BUILD, WORK_STREAM, "flow-started", {"request": "a build stream"}),
            project.append("old", LEAD, LEAD_STREAM, "flow-started", {"request": "a lead", "kind": "lead"})]
    return project, made


SESSIONS = ((BUILD, "the build session"), (OTHER, "an unbound session"))


def drive(pair, events):
    """Each event for both sessions, in order, by each version on its own copy. The two copies run
    side by side. Returns {version: [(entry, words, result)]}."""
    def one(version):
        project = pair[version]
        return [(entry, words, project.hook(version, entry[0], entry[1], session, **payload_of(entry, project.path)))
                for entry in events for session, words in SESSIONS]

    with ThreadPoolExecutor(2) as pool:
        return dict(zip(pair, pool.map(one, pair)))


class Declared:
    """The `EXPECTED` entries of the case file, for the hooks or for the read commands."""

    def __init__(self, cases, readers):
        self.entries = [e for e in getattr(cases, "EXPECTED", ()) if e[0].startswith("journal ") == readers]
        self.matched = set()

    def compare(self, label, old, new):
        """The notes on how NEW differs from OLD beyond what is declared for LABEL."""
        undone, notes = new, []
        for number, (pattern, before, after, count) in enumerate(self.entries):
            if fnmatch.fnmatchcase(label, pattern):
                self.matched.add(number)
                if undone.count(after) != count:
                    notes.append(f"declared {count}x {after!r}, found {undone.count(after)}x")
                undone = undone.replace(after, before)
        if undone != old:
            at = next((n for n, (a, b) in enumerate(zip(old, undone)) if a != b), min(len(old), len(undone)))
            start = max(at - 60, 0)
            notes.append(f"from character {at}: OLD {old[start:at + 300]!r} NEW {undone[start:at + 300]!r}")
        return notes

    def unmatched(self, rc):
        for number, entry in enumerate(self.entries):
            if number not in self.matched:
                rc.check(f"the declared difference on {entry[0]!r} matches an event", False)


def same(rc, events, cases):
    base, made = seed(rc, "seed")
    for words, done in zip(("makes a journal with a build stream", "appends a lead stream to it"), made):
        rc.check(f"the old version {words}", done.exit == 0, done)
    pair = {name: base.copy(f"same-{name}") for name in ("old", "new")}
    declared = Declared(cases, readers=False)
    driven = drive(pair, events)
    for (entry, words, old), (_, _, new) in zip(driven["old"], driven["new"]):
        label = label_of(entry)
        texts = {name: "\0".join([str(done.exit), *(pair[name].normal(name, text) for text in (done.out, done.err))])
                 for name, done in (("old", old), ("new", new))}
        notes = declared.compare(label, texts["old"], texts["new"])
        rc.check(f"{label} for {words}: the new version prints what the old one prints", not notes,
                 "; ".join(notes) or f"{len(new.out)} characters")
        if label.endswith("SessionStart startup") and words == SESSIONS[0][1]:
            # Two versions that both fail to read the journal print the same text too.
            rc.check("the brief names the build stream, so both versions did read the journal",
                     WORK_STREAM in old.out and WORK_STREAM in new.out, new)
    declared.unmatched(rc)
    rows = {name: normal_rows(rc, pair[name], name) for name in pair}
    differ = [f"OLD {a} NEW {b}" for a, b in zip(rows["old"], rows["new"]) if a != b]
    rc.check("both versions wrote the same rows, data included", rows["old"] == rows["new"],
             f"{len(rows['old'])} rows, {len(rows['new'])} rows; " + "; ".join(differ[:3])[:900])
    files = {name: written_files(pair[name], name) for name in pair}
    rc.check("both versions left the same files, with the same content and modes", files["old"] == files["new"],
             difference(files["old"], files["new"]) or f"{len(files['new'])} files")
    rc.journals = pair


def normal_rows(rc, project, name):
    """The rows with paths, times and the version that wrote a session-ended row replaced."""
    found = []
    for stream, kind, data, actor in project.rows():
        if kind == "session-ended" and data.get("plugin") == rc.version(name).version:
            data = {**data, "plugin": "<version>"}
        found.append((stream, kind, project.normal(name, json.dumps(data, sort_keys=True)), actor))
    return found


def written_files(project, name):
    """{path: (mode, content)} below the project's root. The rows stand for the journal's content."""
    found = {}
    for path, (mode, digest) in snapshot(project.root).items():
        if path.endswith(("-wal", "-shm")):
            continue
        if path.endswith("shipgate.db"):
            digest = "the journal"
        elif digest and len(digest) == 64:
            digest = project.normal(name, (project.root / path).read_text(encoding="utf-8", errors="replace"))
        found[path] = (mode, digest)
    return found


# Every form of a command that the gate reads. `{repo}` is the nested repository.
FORMS = {"commit": ("git commit -m x", "git -C {repo} commit -m x", "true && git commit -m x", "true; git commit -m x",
                    "env A=1 git commit -m x", "(git commit -m x)", "sh -c 'git commit -m x'"),
         "publish": ("git push origin HEAD", "git -C {repo} push", "true && git push", "sh -c 'git push'",
                     "gh pr create --fill", "glab mr create --fill")}


def gates(rc, events, cases):
    """The two blocking hooks. One journal for both versions: two copies that each ran a gate word
    hold a go. The settings file sits above the repository, as in an umbrella project."""
    project, _ = seed(rc, "gates")

    def says(command, where=project, cwd=None):
        return rc.hook("new", "pre_tool_use.py", "PreToolUse", BUILD, cwd or where.repo, where.home,
                       {"transcript_path": str(where.transcript), **bash(command.format(repo=where.repo))})

    def verdicts(gate):
        return [project.authorize(name, gate, WORK_STREAM) for name in ("old", "new")]

    for gate, commands in FORMS.items():
        rc.check(f"authorize {gate} with no go: both versions hold", verdicts(gate) == ["hold", "hold"], verdicts(gate))
        for command in commands:
            done = says(command)
            rc.check(f"the command gate holds `{command}` with no go", done.denied, done)
    below = project.repo / "src"
    below.mkdir()
    done = says(FORMS["commit"][0], cwd=below)
    rc.check("the command gate holds a commit from a directory inside the repository", done.denied, done)
    refused = {name: project.append(name, BUILD, WORK_STREAM, "task-done", {"task_id": "T009"}) for name in ("old", "new")}
    texts = {name: project.normal(name, r.out + r.err) for name, r in refused.items()}
    rc.check("the journal refuses a task-done with no verify-run: both versions, with the same text",
             all(r.exit not in (0, "timeout") for r in refused.values()) and texts["old"] == texts["new"], texts)
    flat = rc.project("gates-flat", flat=True)
    flat.append("old", BUILD, WORK_STREAM, "flow-started", {"request": "a build stream"})
    done = says(FORMS["commit"][0], flat)
    rc.check("the command gate holds a commit in a project whose settings sit in the repository", done.denied, done)
    flat.settings({"enforce": {"stop_gate": True, "auto_capture": True, "command_gate": False}})
    done = says(FORMS["commit"][0], flat)
    rc.check("enforce.command_gate: false turns that hold off", done.silent, done)

    project.append("new", BUILD, WORK_STREAM, "go-requested", {"gate": "commit", "question": "Commit?"})
    project.type_words("new", BUILD, "not yet")
    rc.check("a typed `not yet` is no go: both versions hold", verdicts("commit") == ["hold", "hold"], verdicts("commit"))
    project.type_words("new", BUILD, "commit")
    done = [says(command) for command in FORMS["commit"]]
    rc.check("a typed `commit` opens each commit form", all(d.silent for d in done), "; ".join(map(str, done)))
    rc.check("and it opens no publish", verdicts("publish") == ["hold", "hold"] and says(FORMS["publish"][0]).denied, verdicts("publish"))
    project.type_words("new", BUILD, "publish")
    done = [says(command) for command in FORMS["publish"]]
    rc.check("a typed `publish` opens each publish form, for both versions",
             verdicts("publish") == ["pass", "pass"] and all(d.silent for d in done), "; ".join(map(str, done)))
    ended = [project.append("new", BUILD, WORK_STREAM, "verify-run", {"task_ids": ["T001"], "commands": [{"cmd": "true", "exit": 0}],
                                                                     "outcome": "pass"}),
             project.append("new", BUILD, WORK_STREAM, "task-done", {"task_id": "T001"})]
    rc.check("the go ends at the next task-done: both versions hold",
             all(e.exit == 0 for e in ended) and verdicts("commit") + verdicts("publish") == ["hold"] * 4, "; ".join(map(str, ended)))
    stop_gate(rc)


def stop_gate(rc):
    """A session ticks a box of the plan and records no task-done, so its Stop is blocked."""
    base, _ = seed(rc, "stop")
    base.append("old", BUILD, WORK_STREAM, "phase-entered", {"phase": "workspace"})
    worklog = "docs/prd/x.worklog.md"  # the stream is feat/x
    text = "# Worklog: x\n\n# Build Plan\n- [{}] T001 — a task — done when: it works\n"
    (base.path / worklog).write_text(text.format(" "), encoding="utf-8")
    said = {}
    for name in ("old", "new"):
        project = base.copy(f"stop-{name}")
        project.hook(name, "session_start.py", "SessionStart", BUILD, source="startup")
        (project.path / worklog).write_text(text.format("x"), encoding="utf-8")
        project.hook(name, "post_tool_use.py", "PostToolUse", BUILD, tool_name="Edit",
                     tool_input={"file_path": str(project.path / worklog)}, tool_response={})
        done = project.hook(name, "stop.py", "Stop", BUILD, stop_hook_active=False)
        blocks = done.exit == 0 and done.json.get("decision") == "block"
        said[name] = project.normal(name, done.json["reason"]) if blocks else f"no block: {done}"
        if name == "new":
            again = project.hook(name, "stop.py", "Stop", BUILD, stop_hook_active=True)
    rc.check("a Stop with a ticked box and no task-done: both versions block, with the same reason",
             said["old"] == said["new"] and "T001" in said["new"] and not said["new"].startswith("no block"),
             f"OLD {said['old'][:200]!r} NEW {said['new'][:200]!r}")
    rc.check("the second Stop, after a block, is silent: a session is never trapped", again.silent, again)


def run_cases(rc, events, cases):
    if cases is None:
        return
    before = len(rc.checks)
    try:
        rc.case_journals = list(cases.run(rc) or ())
        if len(rc.checks) == before:
            rc.check("the case file made no check", False, "a release with no case of its own takes --no-cases")
    except Exception as error:  # a broken case is a failed check, not a crash
        where = traceback.extract_tb(error.__traceback__)[-1]
        rc.check("the cases of the release ran to their end", False,
                 f"{type(error).__name__}: {error} ({Path(where.filename).name}:{where.lineno})")


def read_commands(project):
    rows = project.rows("flow-started")
    lead = next((s for s, _, data, _ in rows if data.get("kind") == "lead"), "")
    work = next((s for s, _, data, _ in rows if data.get("kind") != "lead"), "")
    return (("status", "--all"), ("status", "--json", "--session", LEAD), ("streams",), ("streams", "--open"),
            ("handoff", "--stream", lead or work), ("position", "--stream", work or lead, "--json"),
            ("check", "--session", LEAD, "--json"), ("authorize", "--gate", "commit", "--branch", work or lead, "--json"),
            ("stats",), ("retro",), ("log",), ("export",), ("doctor", "--json"))


def readers(rc, events, cases):
    if not rc.journals:
        base, _ = seed(rc, "read-seed")
        rc.journals = {name: base.copy(f"read-{name}") for name in ("old", "new")}
        drive(rc.journals, events)
    # Both versions read one journal, so any other text is a difference: an error on stdout and an
    # empty list have the exit 0 too.
    declared = Declared(cases, readers=True)
    for owner, project in rc.journals.items():
        for args in read_commands(project):
            label = f"journal {' '.join(args)}"
            for _ in range(2):  # an age in minutes can turn between two reads
                done = {name: project.journal(name, OTHER, *args) for name in ("old", "new")}
                bad = [f"{name}: {r}" for name, r in done.items() if r.exit != 0 or r.err or not r.out.strip()]
                notes = bad + declared.compare(label, *(project.normal(name, done[name].out) for name in ("old", "new")))
                if not notes:
                    break
            rc.check(f"`{' '.join(args)}` on the {owner} version's journal: both versions print the same", not notes, "; ".join(notes))
    declared.unmatched(rc)
    for project in rc.case_journals:
        for args in read_commands(project):
            done = project.journal("old", OTHER, *args)
            rc.check(f"the old version's `{' '.join(args)}` reads the journal of the case {project.name}",
                     done.exit == 0 and done.err == "" and done.out.strip() != "", done)


# The payload of each run of the command hook in the plugin's own tests, and each line they lex.
COLLECT = """
import json, os, sys, unittest
sys.path.insert(0, sys.argv[1]); os.chdir(sys.argv[1])
import _sandbox, test_hooks as t
seen, real = [], t.run_hook
def spy(name, payload, *a, **k):
    if name == "pre_tool_use" and payload.get("tool_name") == "Bash": seen.append(payload["tool_input"])
    return real(name, payload, *a, **k)
t.run_hook = spy
# The forms of a commit and a publish are read in this process, by one class of its own.
sys.path.insert(0, os.path.join(os.path.dirname(sys.argv[1]), "hooks"))
import pre_tool_use as gate
lexer = getattr(gate, "gated_commands", None)
if lexer:
    gate.gated_commands = lambda line: seen.append({"command": line}) or lexer(line)
suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(c) for c in vars(t).values()
                           if isinstance(c, type) and (issubclass(c, t.PreToolUseCase) or c.__name__ == "TestGatedCommands"))
result = unittest.TextTestRunner(stream=open(os.devnull, "w")).run(suite)
json.dump({"failed": len(result.failures) + len(result.errors), "seen": seen}, sys.stdout)
"""


def collect(versions, work):
    """The commands of both versions' `PreToolUseCase` tests, each once: a release that drops a rule
    drops its tests too. Returns (commands, problem)."""
    def one(version):
        home = work / f"home-net-{version.name}"
        done = call([sys.executable, "-c", COLLECT, str(version.root / "shipgate" / "tests")], cwd=work, env=clean_env(home), seconds=300)
        return done, done.json

    with ThreadPoolExecutor(2) as pool:
        found = list(pool.map(one, versions))
    problems = [f"the {version.name} tests: " + (f"{data['failed']} failures" if "seen" in data else str(done))
                for version, (done, data) in zip(versions, found) if "seen" not in data or data["failed"]]
    commands = dict.fromkeys(json.dumps(item) for _, data in found for item in data.get("seen", ())
                             if isinstance(item, dict) and isinstance(item.get("command"), str))
    return list(commands), "; ".join(problems)


def net(rc, events, cases):
    """The same decision from both versions for every command that the hook's tests hold: with no
    project, and in a project where a commit or a publish has no go."""
    commands, problem = rc.corpus()
    held, _ = seed(rc, "net")
    pair = {name: held.copy(f"net-{name}") for name in ("old", "new")}
    place, home = rc.work / "net-empty", rc.home("net-empty")
    place.mkdir()
    expected = {json.dumps({"command": c}): list(two) for c, two in getattr(cases, "NET", {}).items()}

    def word(done):
        return "deny" if done.denied else "pass" if done.silent else str(done)

    def with_no_project(command):
        return [word(rc.hook(name, "pre_tool_use.py", "PreToolUse", BUILD, place, home,
                             {"tool_name": "Bash", "tool_input": json.loads(command), "tool_use_id": "toolu_net"})) for name in pair]

    def with_no_go(command):
        return [word(pair[name].hook(name, "pre_tool_use.py", "PreToolUse", BUILD, tool_name="Bash",
                                     tool_input=json.loads(command), tool_use_id="toolu_net")) for name in pair]

    denied = 0
    for decide, words in ((with_no_project, "with no project"), (with_no_go, "in a project with a stream and no go")):
        with ThreadPoolExecutor(NET_WORKERS) as pool:
            decisions = dict(zip(commands, pool.map(decide, commands)))
        wrong = [f"{json.loads(c).get('command')!r}: {old} then {new}" for c, (old, new) in decisions.items()
                 if [old, new] not in ([old, old], expected.get(c))]
        if decide is with_no_go:
            wrong += [f"declared, but no command of the tests changed: {json.loads(c)['command']!r}" for c, two in expected.items()
                      if two not in (decisions.get(c), first.get(c))]
        first, before, denied = decisions, denied, sum(new == "deny" for _, new in decisions.values())
        rc.check(f"{words}, the command gate decides the same on {len(commands)} commands, {denied} denied",
                 denied > before and not wrong and not problem, "; ".join([problem] * bool(problem) + wrong)[:900])


def package(rc, new, changed):
    """`claude plugin validate`, and the HUD's own tests when what it reads changed."""
    env = clean_env(rc.home("package"), DISABLE_AUTOUPDATER="1")
    market = json.loads((new.root / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    asked = [("the marketplace", ["validate", str(new.root)])]
    asked += [(Path(p["source"]).name, ["validate", str(new.root / p["source"])]) for p in market["plugins"]]
    versions = [(p["name"], p.get("version"), json.loads((new.root / p["source"] / ".claude-plugin" / "plugin.json").read_text("utf-8"))["version"])
                for p in market["plugins"] if (new.root / p["source"]).is_dir()]
    rc.check("the marketplace gives each plugin the version of its manifest", all(a == b for _, a, b in versions),
             ", ".join(f"{name}: {a} and {b}" for name, a, b in versions if a != b))
    if any(path.startswith(("shipgate-hud/", "shipgate/scripts/_journal/")) for path in changed):
        asked.append(("shipgate-hud", ["test", str(new.root / "shipgate-hud")]))
    if shutil.which("claude") is None:
        rc.check("claude is on PATH", False)
        return
    with ThreadPoolExecutor(len(asked)) as pool:
        done = list(pool.map(lambda item: call(["claude", "plugin", *item[1]], cwd=new.root, env=env, seconds=300), asked))
    for (words, args), result in zip(asked, done):
        rc.check(f"claude plugin {args[0]} {words}", result.exit == 0,
                 "" if result.exit == 0 else (result.out + result.err).strip()[-600:])


# --- what a change owes -------------------------------------------------------------------

LIVE_MODULES = tuple(f"shipgate/scripts/_journal/{name}.py" for name in ("approval", "gates", "reply"))
QUIET = ("shipgate/docs/", "shipgate/tests/", "shipgate/evals/")


def owed(changed, rewired=False):
    """(the scripted half, the live half, notes) that the changed paths owe. REWIRED: the manifest
    names other hook files."""
    scripted = rewired or any(p.startswith(("shipgate/hooks/", "shipgate/scripts/")) or p == "shipgate/settings.schema.json"
                              for p in changed)
    live = rewired or any(p.startswith(("shipgate/hooks/", "shipgate/skills/")) or p in LIVE_MODULES for p in changed)
    notes = []
    if any(p.startswith("shipgate-hud/hooks/") for p in changed):
        notes.append("shipgate-hud/hooks/ changed: ask the user about a live case")
    left = [p for p in changed if p.startswith("shipgate/") and p.count("/") > 1 and not p.startswith(
        ("shipgate/hooks/", "shipgate/scripts/", "shipgate/skills/", "shipgate/.claude-plugin/", *QUIET))]
    if left:
        notes.append("the rule names no half for: " + ", ".join(left[:6]))
    return scripted, live, notes


LOADED = """
import os, runpy, sys
sys.argv = sys.argv[1:]
sys.path.insert(0, os.path.dirname(sys.argv[0]))
try: runpy.run_path(sys.argv[0], run_name="__main__")
except SystemExit: pass
files = {getattr(m, "__file__", None) for m in list(sys.modules.values())} | {sys.argv[0]}
sys.stderr.write("\\n".join(os.path.realpath(f) for f in files if f))
"""
ORDINARY = tuple(entry for entry in EVENTS if entry[2] == "echo probe")


def ab_owed(rc, changed):
    """The changed files that the hooks of an ordinary Bash call load, or the hook wiring."""
    project, _ = seed(rc, "ordinary")
    loaded = set()
    for entry in ORDINARY:
        payload = {"hook_event_name": entry[1], "session_id": BUILD, "cwd": str(project.repo),
                   "transcript_path": str(project.transcript), **payload_of(entry, project.path)}
        done = call([sys.executable, "-c", LOADED, str(rc.new.plugin / "hooks" / entry[0])], cwd=project.repo,
                    stdin=json.dumps(payload), env=rc.env(project.home, BUILD))
        loaded |= {os.path.relpath(path, rc.new.root) for path in done.err.splitlines()}
    return [p for p in changed if p in loaded or (p.startswith("shipgate/hooks/") and p.endswith(".json"))]


# --- the commands -------------------------------------------------------------------------


class Pythons:
    def __init__(self, names):
        found = {}
        for name in names:
            python = real_python(name)
            if python is None:
                raise Refusal(f"{name} does not run")
            found.setdefault(os.path.realpath(python[0]), python)
        self.all = list(found.values())


def to_its_end(rc, part, step):
    """An error in a part is a failed check: a broken version can break any step."""
    rc.part = part
    try:
        step()
    except Exception as error:
        rc.check(f"the part {part} ran to its end", False, f"{type(error).__name__}: {error}")


def run_parts(args, python, old, new, work, parts, cases, corpus, frozen=False):
    rc = Run(python[0], old, new, work, frozen, corpus)
    events = (*EVENTS, *getattr(cases, "EVENTS", ()))
    functions = {"noop": noop, "wiring": wiring, "same": same, "gates": gates, "cases": run_cases, "readers": readers, "net": net}
    before = tree_of(rc.new.plugin)
    for part in parts:
        to_its_end(rc, part, lambda: functions[part](rc, events, cases))
    rc.part, after = "plugin", tree_of(rc.new.plugin)
    rc.check("the hooks wrote nothing into the plugin's own directory", before == after, difference(before, after))
    return [{"python": python[1], **check} for check in rc.checks]


def installed_copies(config_dirs):
    """[(config dir, install path)] of shipgate in each config directory."""
    found = []
    for given in config_dirs:
        directory = Path(given).expanduser().resolve()
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID")}
        done = call(["claude", "plugin", "list", "--json"], cwd=REPO, env={**env, "CLAUDE_CONFIG_DIR": str(directory)})
        try:
            entries = json.loads(done.out) if done.exit == 0 else []
        except ValueError:
            entries = []
        paths = {e["installPath"] for e in entries if e.get("id", "").startswith("shipgate@") and e.get("installPath")}
        if not paths:
            raise Refusal(f"no installed shipgate in {given} ({done})")
        found += [(directory, Path(path)) for path in sorted(paths)]
    return found


def tree_of(plugin):
    """The files of a plugin directory by content, without what an install adds later."""
    return {path: digest for path, (_, digest) in snapshot(plugin).items()
            if digest and "__pycache__" not in path.split("/") and path != ".orphaned_at"}


def check(args):
    old, new, work, cases, replacements = prepare(args)
    pythons = Pythons(args.python).all
    changed = changed_paths(old, new)
    parts = [part for part in (*PARTS, "package") if not args.part or part in args.part]
    fixed = [part for part in parts if part != "package"]
    once = Run(sys.executable, old, new, work / "once")
    checks, targets = [], []
    if args.command == "installed":
        fresh, once.part = tree_of(new.plugin), "equal"
        for number, (directory, path) in enumerate(installed_copies(args.config_dir), 1):
            replacements += [(path, f"<installed {number}>"), (directory, f"<config dir {number}>")]
            found = tree_of(path)
            once.check(f"the installed copy {number} equals the archive", fresh == found, difference(fresh, found))
            copied = copy.copy(new)
            copied.plugin = path.resolve()
            targets += [(copied, python, work / f"installed-{number}-{python[1]}", True) for python in pythons]
    else:
        targets = [(new, python, work / python[1], False) for python in pythons]
    with ThreadPoolExecutor(8) as pool:
        corpus = pool.submit(collect, (old, new), once.work) if "net" in fixed else None
        packaged = Run(sys.executable, old, new, work / "package")
        packing = pool.submit(to_its_end, packaged, "package", lambda: package(packaged, new, changed)) if "package" in parts and args.command == "check" else None
        running = [pool.submit(run_parts, args, python, old, target, where, fixed, cases,
                               corpus.result if corpus else None, frozen) for target, python, where, frozen in targets]
        for future in running:
            checks += future.result()
        if packing:
            packing.result()
    ab = []
    if not args.part and args.command == "check":
        to_its_end(once, "owed", lambda: ab.extend(ab_owed(once, changed)))
    checks = [{"python": "once", **c} for c in once.checks + packaged.checks] + checks
    return report(args, old, new, cases, changed, ab, checks, pythons, parts, replacements)


def manifest_hooks(version):
    return json.loads((version.plugin / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")).get("hooks")


def report(args, old, new, cases, changed, ab, checks, pythons, parts, replacements):
    failed = [c for c in checks if not c["ok"]]
    counts = {}
    for c in checks:
        if c["python"] in ("once", pythons[0][1]):
            counts[c["part"]] = counts.get(c["part"], 0) + 1
    _, live, notes = owed(changed, manifest_hooks(old) != manifest_hooks(new))
    if old.version == new.version:
        notes.append(f"both versions are {new.version}: a release has a new one")
    live_words = "not owed" if not live else f"waived ({args.live_waived})" if args.live_waived else "OWED"
    case_words = Path(args.cases).name if args.cases else f"none ({args.no_cases})"
    commit = f"@{new.sha[:7]}" if new.sha else "(not a commit)"
    installed = args.command == "installed"  # what the change owes was settled before the merge
    line = (f"release check{' of the installed copies' if installed else ''}, shipgate "
            f"{old.version}..{new.version}, {old.given}..{new.given} {commit}: "
            + (f"PARTIAL ({', '.join(parts)}), " if args.part else "")
            + f"{len(checks) - len(failed)} checks pass, {len(failed)} fail; Python {' and '.join(v for _, v in pythons)}; "
              f"cases {case_words}"
            + ("" if installed else f"; live half {live_words}; A/B {'not computed' if args.part else 'OWED' if ab else 'not owed'}"))
    text = [f"{'PASS' if c['ok'] else 'FAIL'} {c['part']} · {c['python']} · {c['name']}"
            + (f" · {c['detail']}" if c["detail"] else "") for c in checks]
    tail = [f"NOTE {note}" for note in notes] + ([f"NOTE A/B owed for {', '.join(ab[:6])}"] if ab else [])
    tail += ["checks per part: " + ", ".join(f"{part} {count}" for part, count in counts.items()), line]
    result = {"line": line, "command": args.command, "old": {"ref": old.given, "sha": old.sha, "version": old.version},
              "new": {"ref": new.given, "sha": new.sha, "version": new.version}, "failed": len(failed), "parts": counts,
              "changed": changed, "live_owed": live, "ab_owed": ab, "notes": notes, "checks": checks}
    name = f"{new.version}-{(new.sha or 'worktree')[:8]}-{args.command}{'-partial' if args.part else ''}"
    path = write_result(args.out, name, result,
                        "\n".join([*text, *tail]) + "\n", replacements)
    print("\n".join([*(t for t in text if args.verbose or t.startswith("FAIL")), f"result file: {path}", *tail]))
    return 1 if failed else 0


def ab(args):
    load, cores = os.getloadavg()[0], os.cpu_count() or 1
    if load >= cores:
        print(f"no measure: the load is {load:.1f} on {cores} cores. Run it on a quiet machine.")
        return 3
    old, new, work, _, replacements = prepare(args)
    [(python, _), *_] = Pythons(args.python).all
    rc = Run(python, old, new, work / "ab")
    plain, project = rc.work / "plain", seed(rc, "ab")[0]
    plain.mkdir()
    home, slow, lines, table = rc.home("ab-plain"), [], [], []
    for entry in ORDINARY:
        for place, where, words in ((plain, home, "no journal"), (project.repo, project.home, "a journal")):
            medians = []
            for _ in range(2):  # a difference near the limit flips between runs
                gaps = []
                for turn in range(AB_ROUNDS + 1):
                    took = {}
                    for name in (("old", "new") if turn % 2 else ("new", "old")):
                        took[name] = rc.hook(name, entry[0], entry[1], BUILD, place, where,
                                             {"transcript_path": str(project.transcript), **payload_of(entry, place)}).ms
                    gaps += [took["new"] - took["old"]] if turn else []  # the first round warms up
                medians.append(round(statistics.median(gaps), 2))
            table.append({"case": f"{entry[0]}, {words}", "ms": medians})
            lines.append(f"{entry[0]}, {words}: new minus old {medians[0]:+.2f} ms, then {medians[1]:+.2f} ms")
            slow += [table[-1]["case"]] if min(medians) >= AB_LIMIT_MS else []
    line = (f"A/B, shipgate {old.version}..{new.version}: {'SLOWER on ' + ', '.join(slow) if slow else 'within the limit'} "
            f"(+{AB_LIMIT_MS:.0f} ms in both runs of {AB_ROUNDS} rounds), load {load:.1f} on {cores} cores")
    write_result(args.out, f"{new.version}-{(new.sha or 'worktree')[:8]}-ab", {"line": line, "table": table},
                 "\n".join([*lines, line]) + "\n", replacements)
    print("\n".join([*lines, line]))
    return 1 if slow else 0


def prepare(args):
    cases = load_cases(args.cases) if getattr(args, "cases", None) else None
    work = new_directory(args.work)
    args.out = Path(args.out).resolve() if args.out else main_checkout(REPO) / ".claude" / "release-checks"
    replacements = [(work, "<work>"), (args.repo, "<repo>"), (REPO, "<repo>"), (main_checkout(REPO), "<repo>"),
                    (Path.home(), "<home>")]
    old, new = Version("old", args.old, args.repo, work), Version("new", args.new, args.repo, work)
    if old.sha and old.sha == new.sha:
        raise Refusal(f"--old and --new are the same commit, {new.sha[:7]}: the check would compare a version with itself")
    return old, new, work, cases, replacements


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "installed", "ab"):
        sub = commands.add_parser(name)
        sub.add_argument("--old", required=True, help="the released version before: a ref or a directory")
        sub.add_argument("--new", required=True, help="the version under test: a ref or a directory")
        sub.add_argument("--work", required=True, help="a new or empty directory")
        sub.add_argument("--out", help="where the result file goes (default: .claude/release-checks of the main checkout)")
        sub.add_argument("--repo", default=str(REPO), help=argparse.SUPPRESS)
        sub.add_argument("--python", action="append", help="an interpreter; repeat it (default: python3 and /usr/bin/python3)")
        if name == "ab":
            continue
        sub.add_argument("--cases", help="the case file of the release")
        sub.add_argument("--no-cases", metavar="WHY", help="the release has no cases of its own, and why")
        sub.add_argument("--live-waived", metavar="WHY", help="the USER waived the live half, and why")
        sub.add_argument("--part", action="append", choices=(*PARTS, "package"), help="run this part only; repeat it")
        sub.add_argument("--verbose", action="store_true", help="print the passed checks too")
        if name == "installed":
            sub.add_argument("--config-dir", action="append", required=True, help="a Claude config directory; repeat it")
    try:
        args = parser.parse_args(argv)
    except SystemExit as stop:
        return 64 if stop.code else 0
    args.python = args.python or ["python3", *(["/usr/bin/python3"] if os.path.exists("/usr/bin/python3") else [])]
    try:
        if args.command == "ab":
            return ab(args)
        if bool(args.cases) == bool(args.no_cases):
            raise Refusal("give --cases FILE, or --no-cases with the reason")
        return check(args)
    except Refusal as error:
        print(f"relcheck: {error}", file=sys.stderr)
        return 64


if __name__ == "__main__":
    sys.exit(main())
