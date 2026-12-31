"""The cases of shipgate 0.64.1 (#182): the config parser reads each line in linear time, and a
regex that `re.compile` refuses with any error is a bad value. Old version: 0.64.0.

This file is also the example for the next release, which replaces it. The form:

- `EVENTS` (optional): more payloads for the parts `noop` and `same`, as (script, event,
  variant, payload or a function of the directory that holds docs/).
- `EXPECTED` (optional): each intended difference of an output, as (pattern of the label, old text,
  new text, count). A hook's label is "stop.py Stop", and a read command's is "journal stats". The
  text is the raw output, JSON escapes included.
- `WIRING` (optional): each intended change of a registration, as (event, script, the key that
  changes, or "gone" or "new").
- `NET` (optional): {command: (old decision, new decision)} for a decision that changes.
- `LIVE` (optional): more live cases; see `scripts/live.py`.
- `run(rc)`: the new behaviour. It returns the projects whose journals the old version must
  still read. `rc` is a `Run` of `scripts/_lib.py`.

The repository is public: no private name, path or session id goes in here."""

NORMAL = """# A project

- Inherit: umbrella

## Knowledge base ##

- PRD home: `docs/prd/`
- Worklog home: <path — usually beside the PRD as `<name>.worklog.md`>
- Ledger: `./docs/ledger.md`

<!-- a comment
- Mode: ask -->
## Autonomy

- Mode: **executive** — the orchestrator answers
- Extra escalations: publishing, and any change to
  a public contract

## Session
- Handoff: 300k

## Code signals

- Window: `18`
- Fix pattern: `^(fix|hotfix)`
- Exclude: `gen/`,
  `vendor/`
```
## Autonomy
- Mode: ask
```
"""
NESTED = "# A nested repository\n\n## Writing style\n\n- Docs: `ste-80`\n\n## Forge & tracker\n\n- Forge: GitHub — CLI: gh\n"

# About 2 seconds at the old version: slow, but inside the limit of the hook.
SLOWER = "## a" + " " * 400 + "b\n\n" + NORMAL
# More than the limit of the hook at the old version.
SLOW = ("# p\n\n## Session\n\n- Handoff: 300k\n\n## a" + " " * 1500 + "b\n\n-" + " " * 1500 + "b\n"
        "- Mode: <a>" + " " * 20_000 + "/<b>\n\n" + "<!--" * 12_000 + "\n")

BAD_REGEX = "a{99999999999}"
FAILED = "reading it failed"


def run(rc):
    base = rc.project("config")
    base.append("old", rc.BUILD, rc.WORK_STREAM, "flow-started", {"request": "a build stream"})
    (base.repo / ".claude").mkdir()

    def with_config(name, umbrella=None, nested=None, settings=None):
        """A copy of the project with these config files."""
        project = base.copy(name)
        for directory, text in ((project.path, umbrella), (project.repo, nested)):
            if text is not None:
                (directory / ".claude" / "shipgate.md").write_text(text, encoding="utf-8")
        if settings is not None:
            project.settings(settings)
        return project

    def start(project, version):
        """The brief of the real session start."""
        done = project.hook(version, "session_start.py", "SessionStart", rc.BUILD, source="startup")
        assert done.exit == 0 and done.err == "", done
        return project.normal(version, (done.json.get("hookSpecificOutput") or {}).get("additionalContext") or "")

    def line_after(project, version, stdout):
        """The line for the user after a Bash call that printed STDOUT, or None."""
        done = project.hook(version, "post_tool_use.py", "PostToolUse", rc.BUILD, tool_name="Bash",
                            tool_input={"command": "python3 journal.py append"}, tool_use_id="toolu_design",
                            tool_response={"stdout": stdout, "stderr": "", "interrupted": False})
        assert done.exit == 0 and done.err == "", done
        return done.json.get("systemMessage")

    # A normal config: the same answers.
    normal = with_config("normal", NORMAL, NESTED)
    for args in (("status", "--json"), ("config", "--json"), ("handoff", "--stream", rc.WORK_STREAM)):
        old, new = (normal.journal(version, rc.BUILD, *args) for version in ("old", "new"))
        rc.check(f"a normal config: both versions print the same for {' '.join(args[:2])}",
                 old.exit == new.exit == 0 and old.out
                 and normal.normal("old", old.out) == normal.normal("new", new.out), f"{old}\n{new}")
    config = normal.journal("new", rc.BUILD, "config", "--json").out
    rc.check("that config is read: its values are in the answer of the new version",
             all(word in config for word in ("executive", "300k", "hotfix", "vendor/", "ste-80")), config)
    briefs = [start(with_config(f"normal-{version}", NORMAL, NESTED), version) for version in ("old", "new")]
    rc.check("a normal config: both versions start the session with the same brief",
             briefs[0] == briefs[1] and rc.WORK_STREAM in briefs[0], briefs)

    # A heading that the old version can still read.
    briefs = [start(with_config(f"slower-{version}", SLOWER), version) for version in ("old", "new")]
    rc.check("a heading with 400 inner spaces: both versions start the session with the same brief",
             briefs[0] == briefs[1] and rc.WORK_STREAM in briefs[0] and FAILED not in briefs[0], briefs)

    # The slow config. An append of design-committed parses the config too, so the rows come first.
    nudged = base.copy("nudged")
    stale = nudged.append("new", rc.BUILD, rc.WORK_STREAM, "design-committed", {"worklog": "docs/prd/a.md"}).out
    fresh = nudged.append("new", rc.BUILD, rc.WORK_STREAM, "design-committed", {"worklog": "docs/prd/a.md"}).out
    (nudged.path / ".claude" / "shipgate.md").write_text(SLOW, encoding="utf-8")
    nudged.tokens(400_000)
    line = line_after(nudged, "new", fresh) or ""
    rc.check("the slow config: a design commit at 400,000 tokens brings the line with the threshold of that file",
             "400k" in line and "300k" in line, line)
    rc.check("the slow config: an old append line in an output brings no line",
             line_after(nudged, "new", stale) is None)
    slow = with_config("slow", SLOW)
    for command, gate in (("git commit -m x", "commit"), ("git push origin HEAD", "publish")):
        for version in ("old", "new"):
            done = slow.hook(version, "pre_tool_use.py", "PreToolUse", rc.BUILD, tool_name="Bash",
                             tool_input={"command": command}, tool_use_id="toolu_gate")
            rc.check(f"the slow config: the {version} version holds a {gate} with no go",
                     done.denied and f"held this {gate}" in done.reason, done)
    brief = start(slow, "new")
    rc.check("the slow config: the new version starts the session with its brief",
             rc.WORK_STREAM in brief and FAILED not in brief, brief)

    # A regex that `re.compile` refuses with an error of another type.
    places = {"a legacy line": {"umbrella": f"## Code signals\n\n- Fix pattern: `{BAD_REGEX}`\n"},
              "the settings file": {"settings": {"code_signals": {"fix_pattern": BAD_REGEX}}}}
    for number, (place, files) in enumerate(places.items()):
        briefs = [start(with_config(f"regex-{number}-{version}", **files), version) for version in ("old", "new")]
        rc.check(f"a bad regex in {place}: the old version loses the brief, the new one prints it",
                 FAILED in briefs[0] and FAILED not in briefs[1] and rc.WORK_STREAM in briefs[1], briefs)
    # Not `nudged`: the old version needs minutes for its config, and its rows are of old types.
    return [normal]
