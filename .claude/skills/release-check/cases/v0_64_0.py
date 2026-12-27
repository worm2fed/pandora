"""The cases of shipgate 0.64.0 (#167): a lead session's own `next-step` append brings one line
about its context past the `handoff` threshold. Old version: 0.63.1.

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

import json

LEAD_LINE = "appended next-step to chore/lead: seq 3, version 3"
LEAD_JSON = json.dumps({"type": "next-step", "stream": "chore/lead", "seq": 3, "version": 3})


def after_bash(stdout):
    """A finished Bash call that printed STDOUT, as the PostToolUse hook sees it."""
    return {"tool_name": "Bash", "tool_input": {"command": "python3 journal.py append"}, "tool_use_id": "toolu_step",
            "tool_response": {"stdout": stdout, "stderr": "", "interrupted": False}}


# A lead's append line in the output of a session that is no lead, or where no journal is.
EVENTS = (("post_tool_use.py", "PostToolUse", "a printed append line", after_bash(LEAD_LINE)),
          ("post_tool_use.py", "PostToolUse", "a printed append line as JSON", after_bash(LEAD_JSON)))


def run(rc):
    lead = rc.project("lead")
    lead.append("old", rc.BUILD, rc.WORK_STREAM, "flow-started", {"request": "a build stream"})
    lead.append("old", rc.LEAD, rc.LEAD_STREAM, "flow-started", {"request": "a lead", "kind": "lead"})

    def advised():
        return lead.rows("handoff-advised")

    def line_after(stdout, session, version="new", **extra):
        """The line for the user after a Bash call that printed STDOUT, or None for no output."""
        done = lead.hook(version, "post_tool_use.py", "PostToolUse", session, **after_bash(stdout), **extra)
        assert done.exit == 0 and done.err == "", done
        model = (done.json.get("hookSpecificOutput") or {}).get("additionalContext")
        assert done.json.get("systemMessage") == model, done
        return model

    def step(session, stream, *more, version="new"):
        done = lead.append(version, session, stream, "next-step", {"waits_for": "user", "note": "a step"}, *more)
        return done.out

    def lead_step(tokens, *more, said_by=None, **extra):
        """The lead reports a step at TOKENS; the hook then runs for SAID_BY (the lead)."""
        lead.tokens(tokens)
        return line_after(step(rc.LEAD, rc.LEAD_STREAM, *more), said_by or rc.LEAD, **extra)

    def start(session, source):
        lead.hook("new", "session_start.py", "SessionStart", session, source=source)

    # The threshold and the repeat rule.
    start(rc.LEAD, "startup")
    rc.check("a lead below the threshold (499,999 tokens): no line, no row", lead_step(499_999) is None and not advised())
    line = lead_step(500_000) or ""
    rc.check("a lead at the threshold (500,000): one line with the number and the way on",
             "500k" in line and "/shipgate:lead" in line and "\n" not in line, line)
    rows = advised()
    rc.check("the line left one row on the meta stream, with the session, the stream and both numbers",
             [(s, d) for s, _, d, _ in rows] == [("shipgate", {"session": rc.LEAD, "stream": rc.LEAD_STREAM,
                                                                "tokens": 500_000, "threshold": 500_000})], rows)
    rc.check("the next step at 560,000: silent, no new row", lead_step(560_000) is None and len(advised()) == 1)
    line = lead_step(600_000, "--json") or ""
    rc.check("100k more (600,000), the append printed as JSON: the line again, a second row",
             "600k" in line and len(advised()) == 2, line)
    start(rc.LEAD, "compact")
    rc.check("after a compaction, at 120,000: silent", lead_step(120_000) is None and len(advised()) == 2)
    line = lead_step(505_000) or ""
    rc.check("after that compaction, past the threshold again (505,000): the line, a third row",
             "505k" in line and len(advised()) == 3, line)

    # Whose call it is.
    rc.check("a subagent's call at 2,000,000: silent", lead_step(2_000_000, agent_id="agent-probe") is None and len(advised()) == 3)
    stale = step(rc.LEAD, rc.LEAD_STREAM)
    rc.check("another session's call that prints the lead's fresh append line: silent, no row",
             line_after(stale, rc.OTHER) is None and len(advised()) == 3)
    step(rc.LEAD, rc.LEAD_STREAM)
    rc.check("the lead's own old append line, quoted after a newer step: silent, no row",
             line_after(stale, rc.LEAD) is None and len(advised()) == 3)
    rc.check("a next-step on a stream that is no lead stream: silent, no row",
             line_after(step(rc.BUILD, rc.WORK_STREAM), rc.BUILD) is None and len(advised()) == 3)
    rc.check("a printed append line with a seq that the journal does not hold: silent, no row",
             line_after("appended next-step to chore/lead: seq 99999, version 99999", rc.LEAD) is None and len(advised()) == 3)

    # The setting.
    lead.settings({"handoff": "off"})
    rc.check("handoff: off, at 2,000,000: silent, no row", lead_step(2_000_000) is None and len(advised()) == 3)
    lead.settings({"handoff": "300k"})
    start(rc.LEAD2, "startup")
    lead.append("new", rc.LEAD2, "chore/lead-2", "flow-started", {"request": "a second lead", "kind": "lead"})
    lead.tokens(310_000)
    line = line_after(step(rc.LEAD2, "chore/lead-2"), rc.LEAD2) or ""
    rc.check("handoff: 300k, a second lead session at 310,000: the line names both numbers",
             "310k" in line and "300k" in line and len(advised()) == 4, line)
    rc.check("each of the four rows has the actor hook", all(a.startswith("hook") for *_, a in advised()), advised())

    # The rows bind no session and change no gate.
    for session, words in ((rc.LEAD, "the lead"), (rc.BUILD, "the build session")):
        done = lead.journal("new", session, "status", "--json", "--session", session)
        rc.check(f"status --session for {words} works with the rows, and no session drives the meta stream",
                 done.exit == 0 and done.err == "" and '"stream": "shipgate"' not in done.out, done)
    for gate in ("commit", "publish"):
        verdicts = [lead.authorize(version, gate, rc.WORK_STREAM) for version in ("old", "new")]
        rc.check(f"authorize {gate} on a build stream with no go, the rows in the journal: both versions hold",
                 verdicts == ["hold", "hold"], verdicts)
    push = {"tool_name": "Bash", "tool_input": {"command": "git push origin HEAD"}, "tool_use_id": "toolu_push"}
    done = lead.hook("new", "pre_tool_use.py", "PreToolUse", rc.BUILD, **push)
    rc.check("the hold of a push names the header and the first option",
             done.denied and "header `Publish` and `Publish` as the first option" in done.reason, done.reason[:300])

    # The feature is new.
    lead.tokens(2_000_000)
    rc.check("the old version's hook after a lead's step: no line",
             line_after(step(rc.LEAD, rc.LEAD_STREAM, version="old"), rc.LEAD, version="old") is None)
    return [lead]
