---
name: structured-debug
description: Evidence-first debugging of a bug, regression, failing test, incident or error spike, and which files most likely hold the defect. Ranks suspects by git history, reproduces, tests one hypothesis at a time, finds the introducing commit, and agrees the fix before any edit. Use when the user reports broken behaviour, pastes a stack trace or error log (with or without repo access), or asks where a bug lives, also when they have a guess or say "just fix it". Not for a feature request, for explaining working code, or for a one-line edit.
---

# Structured debug

The failure mode of debugging is this: you change code on a hunch, see the symptom move, and
declare victory without knowing why. This skill keeps you honest. Understand, reproduce,
isolate, then fix with a plan.

**Do not change code until the user approves the fix plan.** Investigation is read-mostly.
The fix is deliberate. "Just fix it", "go ahead and fix" or "please patch this" *in the bug
report* is not that approval. It is the report's urgency, given before anyone knows what the
fix is. Approval is a yes to a plan that you have presented (step 6: the candidate fix, its
risk, the verification steps). Until then, finish the investigation. Print the plan with its
trade-offs as a message. Then ask for approval with `AskUserQuestion`, in both autonomy
modes. Edit only after the yes. Do this even when the fix looks like a one-liner and
the failing tests already point at it.

**Standalone asks** are questions like "which file most likely has the defect?", "where
should I look?" or "don't fix anything". For these, run step 1 (clarify), the suspect-list
part of step 2 (skip the repro itself), and step 3 (hypotheses). Answer with the ranked
candidate files and one line of evidence each: fix history, proximity to the reported
symptom, what the code there does. Skip the ledger jot and the fix plan, and edit nothing.
The suspect ranking is where to look first, not a verdict. Say so.

> **Config:** Read each setting from the `settings:` line of the status brief. For a key that
> line does not show, or with no brief, run
> `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/journal.py" config <key>`. Exit 2 from it means a
> settings file holds a bad value: show its message and stop. With no `python3`, read
> `.claude/shipgate.json`, then `$CLAUDE_CONFIG_DIR/shipgate.settings.json` (else
> `~/.claude/shipgate.settings.json`); the first file that sets a key wins. Behaviour in words
> comes from `.claude/shipgate.md` (the repo's, then the umbrella's) and the user file
> `$CLAUDE_CONFIG_DIR/shipgate.md` (else `~/.claude/shipgate.md`). They layer per section by
> the rule in `config-template.md`'s header and the README's Configuration section; read them
> first if present.

> **Journaled project — name the stream before you start.** A project is journaled when the
> status brief is present, or `.claude/shipgate.json` exists and `journal.py config db` prints
> a `db` that is not null. On such a project this bug's events are owed to a stream. The stream
> is this work's branch. That is the checked-out branch when it is a work branch. Otherwise it
> is the name the config's **Branching** pattern gives the fix: `fix/<issue-id>-<slug>`, or
> `fix/<slug>` with no issue. `workspace` reuses the name when it creates the branch. The
> integration branch (`main`, `master`, `develop`) is never a stream. Is there no stream of
> that name in the status brief? Then open it with `flow-started {request, branch}` in the same
> append as the first event. A bug reported on `main` before any branch exists is the normal
> case, not a reason to skip. Two events are owed here: `bug-reproduced` at step 2 and
> `debug-root-cause` at step 4. Append each one in the step that establishes it (the forms are
> in `${CLAUDE_PLUGIN_ROOT}/skills/structured-debug/references/record.md`: read it before the
> first append). The Stop hook checks neither, so the step is the only thing that writes them.
> A standalone "which file?" ask establishes neither and records nothing.

## Steps

> **Writing for people.** A report a person reads follows the STE-80 principles: sentences of
> about 20 words with one idea each, common words, one term per concept, the same term every
> time, one action per step, active voice, no clause chains joined by dashes or parentheses.
> Shorter sentences, not fewer facts: every file:line, severity, confidence, failure scenario,
> command, exit code, count and verdict the report carried stays in it. Code, commands and
> error text go in fenced blocks, not in prose.

1. **Clarify.** State observed vs expected behavior as one concise diff. Confirm scope and what
   "fixed" means. Recall prior context (`knowledge-base`). Past root causes and gotchas live in
   the repo's `CLAUDE.md` / the ADR home (the `artifact_homes.adr` setting). Domain context
   (what the behavior *should* be, business-rule-wise) lives in the configured knowledge base.
   This bug may already have a known cause.

2. **Reproduce.** Capture the minimal steps that trigger it. Capture the environment
   fingerprint: runtime, versions, config, data sample, platform. If you can't reproduce a
   bug, you can't confirm you fixed it. If you can't reproduce it, say so and narrow until
   you can.

   **Observe the real system — don't guess. Match the evidence source to the layer.** Use
   whichever sources are available. A backend null-deref needs no browser, and a CSS bug
   needs no logs.
   - Frontend / browser behavior → the `chrome-devtools-mcp` skill (console, network, DOM,
     perf traces).
   - Service logs, prod/QA error spikes → the log-query skill the config's **Debug evidence
     sources** section names (if any).
   - Local service behavior → the container's logs (`docker logs` / compose logs).
   - CI failures → the configured CI integration (default: the forge CLI, e.g.
     `gh run view --log` / `glab ci trace`).
   - Logic-level → run the failing test in isolation. Add targeted logging or a
     `--inspect`/debugger session.
   - Symbol-level (who calls this, what's this type, where is it defined) → the LSP tool
     when the config's **Code tooling** section names one. In typed code,
     `findReferences`/`goToDefinition`/`hover` beat grep-plus-read.
   - A dependency's actual behavior/API → a library-docs tool, before you trust memory of
     the API. When a context7-style MCP (resolve a library id, then query its docs) is
     present in the session, use it by default. The **Library docs** line of the config's
     **Code tooling** section is an override: it names the tool to use instead.

   **Pull the suspect list** before you form hypotheses. Seed it with the files that the
   stack trace or the report names:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/signals.py" suspects <symptom-files> --json
   ```

   Carry the top entries into the hypothesis table as `[signals]` evidence: fix-rate,
   staleness, proximity to the symptom. The list ranks where to look first, not what is
   wrong. You still test a suspect one variable at a time. A high rank does not make it
   more guilty. If the signals are unavailable (`no-git`, `shallow`, `empty-history`;
   suspects needs the history), note `Risk signals: unavailable (<reason>)` in one line.
   Then form hypotheses as before.

   When the suspects JSON says `structure.source` is `graph`, also walk the code graph from
   the symptom symbol. Take the symbol from the stack trace or the report. Ask for its
   callers, and for its callees when the fault may sit below it:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/signals.py" graph --repo <repo> --json callers <symbol>
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/signals.py" graph --repo <repo> --json callees <symbol>
   ```

   Put the shipgate flags before the action. When the result says `ambiguous: true`, run the
   call again with `-f <path>` after the symbol. Cite each caller or callee the walk finds as
   `[graph]` evidence, next to the `[signals]` suspect list. The graph knows structure, not
   history, so `suspects` still sets the order. Relay a top-level `advisory` as one line.
   When the code graph is absent, this step is as before, plus that one advisory line.

   **Journaled: append `bug-reproduced` now** (form: `references/record.md`), the moment the
   repro fails the way the report says. The event carries expected vs actual in one sentence
   and `refs` to where the steps live. The steps and the environment fingerprint stay in the
   worklog or on the issue, not in the event.

3. **Hypothesize and test — one variable at a time.** For each hypothesis, write down three
   things. First, the evidence you'd see if it's true. Second, what you'd see if it's
   false. Third, the exact command/check that distinguishes them. Run it. Let the evidence
   kill hypotheses. Don't pattern-match to the first plausible cause. Change one thing per
   test so you know what moved the result.

   This step *is* the scientific method, and a few lenses sharpen it. Invoke the lens skills
   that the config's **Thinking lenses** section maps to debugging, if any. Otherwise, apply
   the idea:
   - **occam's-razor** — test the fewest-assumption hypothesis first. Escalate to exotic
     causes only when the simple ones are ruled out.
   - **kepner-tregoe** — use it when the bug is *selective*: some endpoints, users, regions
     or times, not all. Map what IS vs IS-NOT affected. The boundary points at the cause.
   - **five-whys-plus** — once you have the proximate cause, chain "why" with evidence at
     each step. This reaches the systemic root, not just the surface trigger.
   - **map-territory** — use it when behaviour contradicts a doc, test, comment or diagram.
     Those are maps. The code path that runs and the real data are the territory. Read that
     path, run it, query the data, and *then* theorize. The territory wins, and the map gets
     fixed after. (A generated type or schema that the code is derived from *is* territory.
     Don't second-guess it.)
   - **OODA** — use it in an incident under time pressure: observe → orient → decide →
     *propose*. Propose a reversible stabilizing move at ~70% confidence (rollback, failover,
     flag off), and ask the user's go-ahead with `AskUserQuestion`. Re-observe once it lands,
     and only then root-cause. Hold two hypotheses while you orient. An irreversible move waits
     for evidence. The approval gate above holds.
   - **systems** — use it when a fix here breaks something there, or when no single
     component is at fault. Map the components and their feedback loops (retry storm, cache
     stampede, queue backup). Trace the symptom upstream. Look for the delay that hides the
     cause from the effect.

4. **Trace the provenance.** Once the root cause is confirmed, find the commit that
   introduced it. This is part of the root cause, not an optional extra:
   - When the defect is textual, `git log -S'<defect pattern>'` / `-G` on the faulty code,
     or `git blame` on the exact lines, gets you there cheaply.
   - When it isn't (emergent behavior, interaction bugs), use `git bisect run` with the
     repro from step 2 as the test.
   - **Prove it counterfactually**: the repro fails at the suspect commit and passes at its
     parent. A commit that merely *touched* the file is not the introducing commit.

   Then name *why it slipped through*. Examples: no test covered the path, the review missed
   it, the spec was ambiguous, a cross-repo contract drifted, a migration went unrefreshed.
   That one line turns a fixed bug into a pattern the team can act on.

   **Journaled: append `debug-root-cause` the moment the cause is confirmed** (form:
   `references/record.md`). Include the introducing commit once you have it. In any case,
   append before step 5. The root-cause report, the ledger jot and this event describe one
   fact, and they land in the same turn. A diagnosis delivered without the event leaves the
   stream saying nothing happened.

5. **Jot the trap to the ledger — now, before the fix plan.** The confirmed cause is the
   moment the learning exists in full. By the time the fix is verified and reported, the
   learning has been compressed to "fixed", and Capture finds an empty ledger. The cause may
   be a *reusable trap*: a default that silently disables a feature, a command or log line
   that lies, a test that passes vacuously, a tool or library quirk, a contract that
   drifted. If so, append one dated line to the project **ledger**. The ledger is the file
   the `ledger` setting names (default `docs/ledger.md`). Write to it when a settings file
   sets `ledger` or when that file already exists. It is one tool call with no quality gate,
   because Capture triages it. If you ask "is it worth a line?",
   the answer is yes:

   ```bash
   printf -- '- %s — gotcha: <what silently bit, where, the one-line rule>\n' "$(date +%F)" >> docs/ledger.md
   ```

   The line goes in the ledger. It does not go in `CLAUDE.md` (operating instructions, not a
   gotcha landfill). It does not go in an ADR (a Capture-time promotion, if at all). It does
   not go in Claude's built-in memory. A project with no ledger (no `ledger` in a settings
   file, no file) gets none from a debugging step. Skip the line and let the "why it slipped
   through" sentence carry the trap. A typo or a one-off data glitch is not a trap either; skip
   the line. Anything smaller you hit on the way (a misleading log line, a debugging trick, a
   fixture quirk) gets the same one-liner the moment it surfaces. This step is one command
   between the diagnosis and the plan. It never replaces or delays the root-cause report, and
   it is not the fix.

6. **Plan the fix.** Print the candidate fix(es) as a message, with their risk and the
   verification steps. Recommend one. Then ask for approval with `AskUserQuestion`. The edit
   happens only after the yes, never before it.

## Validate the fix

- Confirm a **failing signal existed before** the fix (you reproduced it).
- Apply the fix. Confirm success via `verify`, including the regression pattern for bugs:
  the test fails on the unfixed code and passes on the fixed code.
- Summarize residual risk and any follow-ups.

**Report the provenance on the tracker issue.** When the bug has a tracker issue on the forge
of the `forge` setting, post a root-cause comment. Like any outward-facing post, it needs the
user's go-ahead, asked with `AskUserQuestion`. The comment carries the root cause in a
sentence, the introducing commit (hash + one line on what it changed), and why it slipped
through. This is how the team maps *where and why* bugs enter the codebase. A fix without the
provenance comment loses that signal.

When the `writing_style` setting is `ste-80`, the Writing for people rule applies to
the ledger line and the provenance comment. When it is `plain`, the default, write them as
before.

When you land the root cause, capture it via `knowledge-base`. A root cause + fix is
**technical** knowledge. So it routes to the store configured for engineering knowledge, not
a product/domain store. The default is an ADR if it changed a decision, otherwise a repo
docs note. Capture the diagnosis and the fix, so the next person (or the next you) doesn't
re-derive it from scratch. The ledger line from step 5 is its raw material. If it is not
there, a step was skipped. Write it before the report, not instead of it.
