"""Contract tests for the bundled Workflow scripts.

The scripts are plain JS the `Workflow` tool runs with the body wrapped in an async
function, its `agent`/`parallel`/`phase`/`log` hooks injected. These tests inject the same
hooks from a stub harness so the pure logic — dedupe, the refuter quorum, the guards — is
provable without spending an agent: each case declares canned per-label agent responses and
asserts on the script's return value, its logs and the agent calls it made.
"""

from __future__ import annotations
import _sandbox  # noqa: F401  (first statement: see _sandbox.py)

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SHIPGATE = Path(__file__).resolve().parent.parent
REVIEW = SHIPGATE / "skills" / "review" / "references" / "review-workflow.js"
EXPLORE = SHIPGATE / "skills" / "feature" / "references" / "explore-workflow.js"
NODE = shutil.which("node")

HARNESS = r"""
const __RESPONSES = %RESPONSES%;
const __LOGS = [];
const __CALLS = [];
const args = %ARGS%;
const budget = { spent: 0, limit: null, remaining: null };
function log(message) { __LOGS.push(String(message)); }
function phase(title) { __LOGS.push('phase:' + String(title)); }
function __respond(label) {
  if (Object.prototype.hasOwnProperty.call(__RESPONSES, label)) return __RESPONSES[label];
  let best = null;
  for (const key of Object.keys(__RESPONSES)) {
    if (label.startsWith(key) && (best === null || key.length > best.length)) best = key;
  }
  return best === null ? null : __RESPONSES[best];
}
function agent(prompt, opts) {
  const options = opts || {};
  const label = String(options.label || '');
  __CALLS.push({
    label,
    prompt,
    agentType: options.agentType || null,
    phase: options.phase || null,
    effort: options.effort || null,
    model: options.model || null,
    schema: options.schema || null,
  });
  return Promise.resolve(__respond(label));
}
function parallel(thunks) { return Promise.all(thunks.map((thunk) => thunk())); }
function pipeline(thunks) {
  return thunks.reduce((chain, thunk) => chain.then((carry) => thunk(carry)), Promise.resolve(null));
}
async function __run() {
%BODY%
}
__run().then(
  (result) => console.log(JSON.stringify({ ok: true, result, logs: __LOGS, calls: __CALLS })),
  (error) => console.log(JSON.stringify({
    ok: false,
    error: String((error && error.message) || error),
    logs: __LOGS,
    calls: __CALLS,
  })),
);
"""


def run_script(script: Path, args: dict, responses: dict) -> dict:
    body = script.read_text(encoding="utf-8").replace("export const meta", "const meta", 1)
    source = (
        HARNESS.replace("%RESPONSES%", json.dumps(responses))
        .replace("%ARGS%", json.dumps(args))
        .replace("%BODY%", body)
    )
    with tempfile.TemporaryDirectory() as tmp:
        case = Path(tmp) / "case.mjs"
        case.write_text(source, encoding="utf-8")
        proc = subprocess.run(
            [NODE, str(case)], capture_output=True, text=True, timeout=120
        )
    if proc.returncode != 0:
        raise AssertionError(f"node exited {proc.returncode}: {proc.stderr}")
    return json.loads(proc.stdout)


def finding(**over) -> dict:
    base = {
        "severity": "MEDIUM",
        "confidence": 90,
        "file": "src/a.js",
        "line": None,
        "summary": "a finding",
        "why": "because the guard is missing",
        "fix": "add the guard",
    }
    base.update(over)
    return base


def verdict(refuted=True, evidence="src/a.js:10 shows the guard", confidence=90) -> dict:
    return {"refuted": refuted, "reason": "the guard exists", "evidence": evidence, "confidence": confidence}


def finders(reports: dict) -> dict:
    return {
        f"review:{lens}": (None if items is None else {"findings": items})
        for lens, items in reports.items()
    }


@unittest.skipUnless(NODE, "node is required to run the Workflow scripts")
class ScriptCase(unittest.TestCase):
    script: Path

    def ok(self, args: dict, responses: dict | None = None) -> dict:
        out = run_script(self.script, args, responses or {})
        self.assertTrue(out["ok"], out.get("error"))
        return out

    def err(self, args: dict, responses: dict | None = None) -> str:
        out = run_script(self.script, args, responses or {})
        self.assertFalse(out["ok"], out.get("result"))
        return out["error"]


class ReviewWorkflow(ScriptCase):
    script = REVIEW

    def review(self, reports: dict, verdicts: dict | None = None, **overrides) -> dict:
        args = {"lenses": list(reports), "finderBrief": "diff: HEAD~1", "model": "sonnet"}
        args.update(overrides)
        return self.ok(args, {**finders(reports), **(verdicts or {})})

    def deduped(self, reports: dict) -> dict:
        return self.review(reports, verify="none")["result"]

    def test_lineless_findings_in_one_file_stay_separate(self):
        result = self.deduped(
            {
                "correctness": [
                    finding(summary="the retry loop never terminates"),
                    finding(summary="config is read before it is validated"),
                    finding(summary="errors are swallowed by the catch"),
                ]
            }
        )
        self.assertEqual(result["counts"]["deduped"], 3)

    def test_same_line_merges_and_keeps_the_loser_wording(self):
        result = self.deduped(
            {
                "correctness": [finding(line=10, summary="off by one in the loop bound", confidence=80)],
                "conventions+design": [
                    finding(line=10, severity="HIGH", confidence=90, summary="loop bound drops the last row")
                ],
            }
        )
        self.assertEqual(result["counts"]["deduped"], 1)
        survivor = result["survivors"][0]
        self.assertEqual(survivor["summary"], "loop bound drops the last row")
        self.assertEqual(survivor["lenses"], ["correctness", "conventions+design"])
        self.assertEqual(
            survivor["alsoReported"],
            [{"lens": "correctness", "summary": "off by one in the loop bound"}],
        )

    def test_same_summary_merges_across_different_lines(self):
        result = self.deduped(
            {
                "correctness": [finding(line=10, summary="the token is logged in clear text")],
                "simplicity+security": [finding(line=99, summary="the token is logged in clear text")],
            }
        )
        self.assertEqual(result["counts"]["deduped"], 1)

    def test_path_case_shares_a_merge_key_and_the_first_spelling_stays(self):
        """#13: two lenses spell one file in two cases. One card, the first finder's path."""
        result = self.deduped(
            {
                "correctness": [
                    finding(file="src/widget/widget.test.ts", summary="the fixture leaks a timer")
                ],
                "conventions+design": [
                    finding(file="src/widget/Widget.test.ts", severity="HIGH",
                            summary="the fixture leaks a timer")
                ],
            }
        )
        self.assertEqual(result["counts"]["deduped"], 1)
        survivor = result["survivors"][0]
        self.assertEqual(survivor["file"], "src/widget/widget.test.ts")
        self.assertEqual(survivor["severity"], "HIGH")
        self.assertEqual(survivor["lenses"], ["correctness", "conventions+design"])

    def test_path_case_merges_on_the_same_line(self):
        result = self.deduped(
            {
                "correctness": [
                    finding(file="src/widget/Widget.test.ts", line=7, summary="off by one in the bound")
                ],
                "simplicity+security": [
                    finding(file="SRC/widget/widget.test.ts", line=7, summary="the last row is dropped")
                ],
            }
        )
        self.assertEqual(result["counts"]["deduped"], 1)
        survivor = result["survivors"][0]
        self.assertEqual(survivor["file"], "src/widget/Widget.test.ts")
        self.assertEqual(survivor["lenses"], ["correctness", "simplicity+security"])

    def test_nearby_lines_do_not_chain(self):
        result = self.deduped(
            {
                "correctness": [
                    finding(line=10, summary="the retry loop never terminates"),
                    finding(line=12, summary="config is read before it is validated"),
                    finding(line=14, summary="errors are swallowed by the catch"),
                ]
            }
        )
        self.assertEqual(result["counts"]["deduped"], 3)

    def test_path_forms_share_a_merge_key(self):
        for label, files in (
            ("two segments", ["src/a.js", "./src/a.js", "/src/a.js"]),
            ("three segments", ["pkg/src/a.js", "./pkg/src/a.js", "/build/w/pkg/src/a.js"]),
        ):
            with self.subTest(label):
                result = self.deduped(
                    {
                        "correctness": [
                            finding(file=files[0], line=10, summary="first wording"),
                            finding(file=files[1], line=10, summary="second wording"),
                            finding(file=files[2], line=10, summary="third wording"),
                        ]
                    }
                )
                self.assertEqual(result["counts"]["deduped"], 1)

    def test_high_only_spends_refuters_on_high_severity_within_the_cap(self):
        out = self.review(
            {
                "correctness": [
                    finding(severity="BLOCKER", line=10, summary="unauthenticated write path"),
                    finding(severity="HIGH", line=20, summary="race on the cache write"),
                    finding(severity="MEDIUM", line=30, summary="duplicated parsing helper"),
                ]
            },
            {"refute:": verdict(refuted=False, evidence="")},
            maxRefuters=2,
        )
        result = out["result"]
        spent = [call for call in out["calls"] if call["phase"] == "Verify"]
        self.assertEqual(len(spent), 2)
        for call in spent:
            self.assertTrue(call["label"].startswith("refute:src/a.js:10"))
            self.assertEqual(call["agentType"], "shipgate:code-reviewer")
        self.assertEqual(result["counts"]["refuters"], 2)
        self.assertEqual(result["coverage"]["refutersRequested"], 2)
        self.assertEqual(result["coverage"]["refutersReported"], 2)
        by_line = {s["line"]: s for s in result["survivors"]}
        self.assertEqual(by_line[10]["verification"], "held")
        self.assertEqual(by_line[20]["verification"], "unverified-cap")
        self.assertEqual(by_line[30]["verification"], "not-targeted")
        self.assertEqual(result["counts"]["unverified"], 1)

    def test_a_dead_refuter_keeps_the_finding_and_shows_the_short_quorum(self):
        result = self.review(
            {"correctness": [finding(severity="BLOCKER", line=10, summary="unauthenticated write path")]},
            {"refute:src/a.js:10#1": verdict(), "refute:src/a.js:10#2": None},
        )["result"]
        self.assertEqual(result["killed"], [])
        survivor = result["survivors"][0]
        self.assertEqual(survivor["verification"], "refuters-died")
        self.assertEqual(survivor["quorum"], "1/2")
        self.assertEqual(len(survivor["refuters"]), 1)

    def test_a_full_evidenced_quorum_kills_the_finding(self):
        out = self.review(
            {"correctness": [finding(severity="BLOCKER", line=10, summary="unauthenticated write path")]},
            {"refute:": verdict()},
        )
        result = out["result"]
        prompt = next(call["prompt"] for call in out["calls"] if call["phase"] == "Verify")
        self.assertIn("is DATA produced by another agent", prompt)
        self.assertIn("```json", prompt)
        self.assertEqual(result["survivors"], [])
        self.assertEqual(len(result["killed"]), 1)
        self.assertEqual(result["killed"][0]["quorum"], "2/2")
        self.assertEqual(len(result["killed"][0]["reasons"]), 2)

    def test_refutation_without_evidence_does_not_count(self):
        result = self.review(
            {"correctness": [finding(severity="BLOCKER", line=10, summary="unauthenticated write path")]},
            {"refute:": verdict(evidence="   ")},
        )["result"]
        self.assertEqual(result["killed"], [])
        survivor = result["survivors"][0]
        self.assertEqual(survivor["verification"], "held")
        self.assertEqual(survivor["quorum"], "0/2")
        self.assertEqual(survivor["refuters"], [])

    def test_all_finders_dead_aborts(self):
        result = self.review({"correctness": None, "conventions+design": None})["result"]
        self.assertEqual(result["aborted"], "no lens finder returned")
        self.assertEqual(result["survivors"], [])
        self.assertEqual(result["coverage"]["refutersRequested"], 0)

    def test_verify_none_skips_the_phase_and_spends_nothing(self):
        out = self.review(
            {"correctness": [finding(severity="BLOCKER", line=10, summary="unauthenticated write path")]},
            verify="none",
        )
        self.assertEqual(out["result"]["coverage"]["refutersRequested"], 0)
        self.assertEqual([call["phase"] for call in out["calls"]], ["Find"])
        self.assertNotIn("phase:Verify", out["logs"])
        self.assertEqual(out["result"]["survivors"][0]["verification"], "not-targeted")

    def test_below_floor_high_severity_keeps_why_and_fix(self):
        result = self.review(
            {
                "correctness": [
                    finding(severity="BLOCKER", confidence=40, line=10, summary="maybe unauthenticated"),
                    finding(severity="LOW", confidence=40, line=20, summary="stale comment"),
                ]
            },
            verify="none",
        )["result"]
        by_line = {entry["line"]: entry for entry in result["belowFloor"]}
        self.assertIn("why", by_line[10])
        self.assertIn("fix", by_line[10])
        self.assertNotIn("why", by_line[20])

    def test_guards_reject_bad_args(self):
        base = {"lenses": ["correctness"], "finderBrief": "diff: HEAD~1", "model": "sonnet"}
        cases = {
            "lenses": ({**base, "lenses": ["correctness", ""]}, "non-empty lens name"),
            "duplicate lenses": ({**base, "lenses": ["correctness", "correctness"]}, "must not repeat a lens"),
            "lenses not a list": ({**base, "lenses": "correctness"}, "at least one review lens"),
            "brief": ({**base, "finderBrief": "   "}, "args.finderBrief is required"),
            "budget": ({**base, "maxRefuters": 1}, "could ever be verified"),
            "floor": ({**base, "confidenceFloor": 140}, "must be a number 0-100"),
            "doNotFlag": ({**base, "doNotFlag": [{"note": "x"}]}, "must be an array of strings"),
        }
        for label, (args, expected) in cases.items():
            with self.subTest(label):
                self.assertIn(expected, self.err(args))

    def test_file_risk_steers_the_refuter_budget_to_the_top_risk_file(self):
        out = self.review(
            {
                "correctness": [
                    finding(severity="HIGH", confidence=90, file="src/safe.js", line=10, summary="safe race"),
                    finding(severity="HIGH", confidence=80, file="src/hot.js", line=20, summary="hot race"),
                ]
            },
            {"refute:": verdict(refuted=False, evidence="")},
            maxRefuters=2,
            refutersForHigh=2,
            fileRisk={"src/safe.js": "low", "src/hot.js": "top"},
        )
        result = out["result"]
        spent = [call["label"] for call in out["calls"] if call["phase"] == "Verify"]
        self.assertEqual(len(spent), 2)
        for label in spent:
            self.assertTrue(label.startswith("refute:src/hot.js:20"), label)
        by_file = {s["file"]: s for s in result["survivors"]}
        self.assertEqual(by_file["src/hot.js"]["verification"], "held")
        self.assertEqual(by_file["src/safe.js"]["verification"], "unverified-cap")
        self.assertEqual(result["counts"]["unverified"], 1)
        self.assertTrue(any(line == "risk-ordered verify over 2 file(s)" for line in out["logs"]))

    def test_file_risk_never_overrides_severity_in_verify(self):
        out = self.review(
            {
                "correctness": [
                    finding(severity="BLOCKER", confidence=70, file="src/safe.js", line=10, summary="auth bypass"),
                    finding(severity="HIGH", confidence=95, file="src/hot.js", line=20, summary="hot race"),
                ]
            },
            {"refute:": verdict(refuted=False, evidence="")},
            maxRefuters=2,
            fileRisk={"src/hot.js": "top"},
        )
        spent = [call["label"] for call in out["calls"] if call["phase"] == "Verify"]
        self.assertTrue(all(label.startswith("refute:src/safe.js:10") for label in spent), spent)

    def test_file_risk_breaks_a_severity_and_confidence_tie(self):
        result = self.deduped_with_risk(
            [
                finding(file="src/cold.js", line=1, summary="cold issue"),
                finding(file="src/hot.js", line=1, summary="hot issue"),
            ],
            {"src/hot.js": "top", "src/cold.js": "low"},
        )
        self.assertEqual([s["file"] for s in result["survivors"]], ["src/hot.js", "src/cold.js"])

    def test_file_risk_keys_are_path_normalized(self):
        result = self.deduped_with_risk(
            [finding(file="src/a.js", line=1, summary="an issue")],
            {"./src/a.js": "high"},
        )
        self.assertEqual(result["survivors"][0]["risk"], "high")

    def test_file_risk_keys_fold_path_case(self):
        """#13: a `fileRisk` key that differs from the finding's path in case only."""
        result = self.deduped_with_risk(
            [finding(file="src/a.js", line=1, summary="an issue")],
            {"SRC/A.js": "top"},
        )
        self.assertEqual(result["survivors"][0]["risk"], "top")
        self.assertEqual(result["survivors"][0]["file"], "src/a.js")

    def test_file_risk_is_labelled_on_compacted_findings_when_present(self):
        result = self.deduped_with_risk(
            [
                finding(file="src/hot.js", line=1, summary="hot issue"),
                finding(file="src/other.js", line=2, summary="unmapped issue"),
                finding(file="src/hot.js", line=3, confidence=10, summary="low confidence"),
            ],
            {"src/hot.js": "mid"},
        )
        self.assertIs(result["coverage"]["riskOrdered"], True)
        by_file = {s["file"]: s for s in result["survivors"]}
        self.assertEqual(by_file["src/hot.js"]["risk"], "mid")
        self.assertNotIn("risk", by_file["src/other.js"])
        self.assertEqual(result["belowFloor"][0]["risk"], "mid")

    def test_file_risk_absent_leaves_the_output_byte_identical(self):
        reports = {
            "correctness": [
                finding(severity="BLOCKER", line=10, summary="unauthenticated write path"),
                finding(severity="HIGH", line=20, file="src/b.js", summary="race on the cache write"),
                finding(severity="MEDIUM", line=30, summary="duplicated parsing helper"),
                finding(severity="HIGH", confidence=40, line=40, summary="maybe a leak"),
            ]
        }
        verdicts = {"refute:src/a.js:10": verdict(), "refute:": verdict(refuted=False, evidence="")}
        absent = self.review(reports, verdicts, maxRefuters=2)
        for label, value in (("null", None), ("empty", {}), ("only null labels", {"src/a.js": None})):
            with self.subTest(label):
                given = self.review(reports, verdicts, maxRefuters=2, fileRisk=value)
                self.assertEqual(json.dumps(given["result"]), json.dumps(absent["result"]))
                self.assertEqual(given["logs"], absent["logs"])
        result = absent["result"]
        self.assertEqual(
            sorted(result["coverage"]), ["refutersReported", "refutersRequested", "unverified", "verify"]
        )
        self.assertNotIn("risk-ordered", "\n".join(absent["logs"]))
        entries = result["survivors"] + result["belowFloor"] + [k["finding"] for k in result["killed"]]
        self.assertTrue(entries)
        for entry in entries:
            self.assertNotIn("risk", entry)

    def test_file_risk_null_labels_are_treated_as_absent(self):
        result = self.deduped_with_risk(
            [
                finding(file="a.js", line=1, summary="shallow-row issue"),
                finding(file="b.js", line=1, summary="ranked issue"),
            ],
            {"a.js": None, "b.js": "top"},
        )
        self.assertIs(result["coverage"]["riskOrdered"], True)
        by_file = {s["file"]: s for s in result["survivors"]}
        self.assertEqual(by_file["b.js"]["risk"], "top")
        self.assertNotIn("risk", by_file["a.js"])

    def test_file_risk_guard_rejects_bad_values(self):
        base = {"lenses": ["correctness"], "finderBrief": "diff: HEAD~1", "model": "sonnet"}
        for label, value in (
            ("unknown label", {"a.js": "hot"}),
            ("string", "top"),
            ("array", [["a.js", "top"]]),
            ("non-string label", {"a.js": 3}),
        ):
            with self.subTest(label):
                self.assertTrue(
                    self.err({**base, "fileRisk": value}).startswith("review-workflow: args.fileRisk"),
                )
        self.ok({**base, "fileRisk": None}, finders({"correctness": []}))

    def deduped_with_risk(self, findings: list, risk: dict) -> dict:
        return self.review({"correctness": findings}, verify="none", fileRisk=risk)["result"]


class ReviewCanonLens(ScriptCase):
    """#11, ADR 0012: the canon lens loads the style skill(s) and scores rule breaks."""

    script = REVIEW

    def run_review(self, reports, verdicts=None, **overrides):
        args = {"lenses": list(reports), "finderBrief": "diff: HEAD~1", "model": "opus",
                "styleSkills": ["astrolabe"]}
        args.update(overrides)
        return self.ok(args, {**finders(reports), **(verdicts or {})})

    def prompt(self, out, label):
        return next(c["prompt"] for c in out["calls"] if c["label"] == label)

    def test_the_canon_lens_needs_style_skills(self):
        for skills in (None, [], ["  "]):
            with self.subTest(skills=skills):
                args = {"lenses": ["canon"], "finderBrief": "diff", "model": "opus"}
                if skills is not None:
                    args["styleSkills"] = skills
                self.assertIn("canon lens needs args.styleSkills", self.err(args))

    def test_style_skills_must_be_strings(self):
        error = self.err({"lenses": ["canon"], "finderBrief": "diff", "model": "opus",
                          "styleSkills": "astrolabe"})
        self.assertIn("args.styleSkills must be an array of strings", error)

    def test_the_canon_finder_loads_the_named_skills(self):
        out = self.run_review({"correctness": [], "canon": []}, verify="none",
                              styleSkills=["astrolabe", "house-style"])
        canon = self.prompt(out, "review:canon")
        self.assertIn("load each style skill with the Skill tool: `astrolabe`, `house-style`",
                      canon)
        self.assertIn("never decline one as taste", canon)
        self.assertIn("at least MEDIUM", canon)
        self.assertIn("diff: HEAD~1", canon)
        correctness = self.prompt(out, "review:correctness")
        self.assertNotIn("astrolabe", correctness)
        self.assertEqual(out["result"]["lensesRun"], ["correctness", "canon"])
        self.assertEqual({c["agentType"] for c in out["calls"]}, {"shipgate:code-reviewer"})

    def test_a_canon_finding_lands_like_any_other(self):
        out = self.run_review({"canon": [finding(line=4, summary="switch where a match belongs")]},
                              verify="none")
        survivor = out["result"]["survivors"][0]
        self.assertEqual(survivor["lenses"], ["canon"])
        self.assertEqual(survivor["line"], 4)

    def test_a_refuter_of_a_canon_finding_loads_the_canon(self):
        reports = {
            "canon": [finding(line=4, severity="HIGH", summary="enum where a union belongs")],
            "correctness": [finding(file="src/b.js", line=9, severity="HIGH",
                                    summary="null deref on empty input")],
        }
        out = self.run_review(reports, {"refute:": verdict(refuted=False, evidence="")})
        refuters = [c for c in out["calls"] if c["label"].startswith("refute:")]
        canon = [c["prompt"] for c in refuters if c["label"].startswith("refute:src/a.js:4")]
        other = [c["prompt"] for c in refuters if c["label"].startswith("refute:src/b.js:9")]
        self.assertEqual(len(canon), 2)
        self.assertEqual(len(other), 2)
        for prompt in canon:
            self.assertIn("Load each style skill with the Skill tool first: `astrolabe`", prompt)
            self.assertIn('"A matter of taste" or "a prose convention" is not a refutation', prompt)
        for prompt in other:
            self.assertNotIn("astrolabe", prompt)

    def test_a_merged_finding_that_canon_also_reported_gets_the_canon_refuter(self):
        reports = {
            "conventions+design": [finding(line=4, severity="HIGH", summary="naming drift")],
            "canon": [finding(line=4, severity="HIGH", summary="unbranded id in the domain")],
        }
        out = self.run_review(reports, {"refute:": verdict(refuted=False, evidence="")})
        prompts = [c["prompt"] for c in out["calls"] if c["label"].startswith("refute:")]
        self.assertTrue(prompts)
        self.assertTrue(all("`astrolabe`" in p for p in prompts))

    def test_style_skills_without_the_canon_lens_are_logged(self):
        out = self.run_review({"correctness": []}, verify="none")
        self.assertTrue(any("without the canon lens" in line for line in out["logs"]))

    def test_the_reviewer_agent_can_load_a_skill(self):
        definition = (SHIPGATE / "agents" / "code-reviewer.md").read_text(encoding="utf-8")
        tools_line = next(line for line in definition.splitlines() if line.startswith("tools:"))
        tools = {tool.strip() for tool in tools_line.split(":", 1)[1].split(",")}
        self.assertIn("Skill", tools)
        self.assertIn("**canon**", definition)


def shape(**over) -> dict:
    base = {
        "current": "type Loan = { status: string; returnedAt?: Date }",
        "illegal_state": 'status "returned" with no returnedAt',
        "proposed": "type Loan = { type: 'open' } | { type: 'returned'; returnedAt: Date }",
        "self_check": "a returned loan without a date cannot be built; no new state; not type-checked",
        "pre_existing": False,
    }
    base.update(over)
    return base


class ReviewShapeLens(ScriptCase):
    """#87, ADR 0037: the shape lens reviews the type surface and proposes the shape."""

    script = REVIEW

    def run_review(self, reports, verdicts=None, **overrides):
        args = {"lenses": list(reports), "finderBrief": "diff: HEAD~1", "model": "opus"}
        args.update(overrides)
        return self.ok(args, {**finders(reports), **(verdicts or {})})

    def prompt(self, out, label):
        return next(c["prompt"] for c in out["calls"] if c["label"] == label)

    def test_the_shape_lens_has_a_definition(self):
        out = self.run_review({"shape": []}, verify="none")
        prompt = self.prompt(out, "review:shape")
        self.assertIn("ONE lens and nothing else: shape —", prompt)
        self.assertFalse(any("unknown lens" in line for line in out["logs"]))

    def test_the_shape_finder_carries_scope_questions_format_and_scoring(self):
        out = self.run_review({"shape": [], "correctness": []}, verify="none",
                              doNotFlag=["src/a.ts:3 — deferred: the legacy id stays a string"])
        prompt = self.prompt(out, "review:shape")
        for anchor in (
            "pre-existing declarations the change only uses or passes on",
            "at most MEDIUM",
            "the other side of a module or service boundary",
            "Ask of each declaration in scope",
            "1. Closed sets: is each finite set of values a closed type",
            "5. Owner: does code read each stored value from its owner instead of recomputing it?",
            "9. Purpose: does each new abstraction's name say what it does",
            "`current`", "`illegal_state`", "`proposed`", "`self_check`", "`pre_existing`",
            "Score confidence on whether the current type admits the named state",
            "A comment is no fix for a shape finding.",
            "`clean`",
            "A declaration with a finding at MEDIUM or higher is not in the clean list.",
            "One with only a LOW nit may stay in it.",
            "src/a.ts:3 — deferred: the legacy id stays a string",
            "Rate every shape finding MEDIUM, or LOW for a nit.",
            "Only the orchestrator's filter raises one, when `proposed` makes a correctness "
            "finding's bug impossible to write.",
        ):
            with self.subTest(anchor=anchor):
                self.assertIn(anchor, prompt)
        # ADR 0037, lens precision: question 5 keeps its recompute half (A1), and the finder
        # no longer raises a shape finding's severity (point 4).
        for gone in ("does each value, constant and derived value have one owner",
                     "already wrong because of the type", "at full severity",
                     # #117, FR-004: a LOW nit may stay in the clean list.
                     "A declaration with a finding is not in the clean list."):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, prompt)
        self.assertNotIn("Skill tool", prompt)
        self.assertNotIn("Ask of each declaration", self.prompt(out, "review:correctness"))

    def test_the_neutral_questions_stay_at_most_ten_lines(self):
        prompt = self.prompt(self.run_review({"shape": []}, verify="none"), "review:shape")
        numbered = [line for line in prompt.splitlines()
                    if line[:1].isdigit() and ". " in line[:4]]
        self.assertEqual(len(numbered), 9)
        self.assertLessEqual(len(numbered), 10)

    def test_the_shape_finder_loads_the_style_skills_only_when_given(self):
        out = self.run_review({"shape": []}, verify="none", styleSkills=["astrolabe"])
        prompt = self.prompt(out, "review:shape")
        self.assertIn("load each style skill with the Skill tool: `astrolabe`", prompt)
        self.assertIn("Ask of each declaration in scope", prompt)

    def test_style_skills_with_only_the_shape_lens_log_no_warning(self):
        out = self.run_review({"shape": []}, verify="none", styleSkills=["astrolabe"])
        self.assertFalse(any("no reviewer loads them" in line for line in out["logs"]))

    def test_a_refuter_of_a_shape_finding_gets_the_shape_rule(self):
        reports = {
            "shape": [finding(file="src/loan.ts", line=4, severity="HIGH",
                              summary="loan status admits returned without a date",
                              shape=shape())],
            "correctness": [finding(file="src/b.ts", line=9, severity="HIGH",
                                    summary="null deref on empty input")],
        }
        out = self.run_review(reports, {"refute:": verdict(refuted=False, evidence="")})
        refuters = [c for c in out["calls"] if c["label"].startswith("refute:")]
        mine = [c["prompt"] for c in refuters if c["label"].startswith("refute:src/loan.ts:4")]
        other = [c["prompt"] for c in refuters if c["label"].startswith("refute:src/b.ts:9")]
        self.assertEqual(len(mine), 2)
        for prompt in mine:
            self.assertIn("the type or constructor that already forbids that state", prompt)
            self.assertIn('"No caller builds it today" and "the two values cannot differ" are no evidence.',
                          prompt)
            self.assertIn("A comment is no fix for a shape finding.", prompt)
            self.assertIn("returnedAt: Date", prompt)
        for prompt in other:
            self.assertNotIn("A comment is no fix", prompt)

    def test_a_shape_finding_meets_the_floor_like_any_lens(self):
        """ADR 0037, lens precision (B1): the proof lifts no finding over the floor."""
        reports = {"shape": [
            finding(file="src/loan.ts", line=4, confidence=55, summary="under", shape=shape()),
            finding(file="src/loan.ts", line=8, confidence=60, summary="at", shape=shape()),
        ]}
        out = self.run_review(reports, verify="none")
        self.assertEqual([s["summary"] for s in out["result"]["survivors"]], ["at"])
        self.assertEqual([b["summary"] for b in out["result"]["belowFloor"]], ["under"])
        self.assertFalse(any("kept as candidates" in line for line in out["logs"]))

    def test_a_survivor_keeps_the_proposal_unclipped(self):
        long_code = "type Loan =\n" + "  | { type: 'state' }\n" * 80
        reports = {"shape": [finding(line=4, why="w" * 900, shape=shape(
            proposed=long_code, current="c" * 900))]}
        survivor = self.run_review(reports, verify="none")["result"]["survivors"][0]
        self.assertEqual(survivor["shape"]["proposed"], long_code)
        self.assertLessEqual(len(survivor["shape"]["current"]), 601)
        self.assertIs(survivor["shape"]["pre_existing"], False)
        self.assertLessEqual(len(survivor["why"]), 301)

    def test_clean_comes_back_per_lens(self):
        responses = {
            "review:shape": {"findings": [], "clean": ["Member: a closed union", "Shelf: one owner"]},
            "review:correctness": {"findings": []},
        }
        out = self.ok({"lenses": ["shape", "correctness"], "finderBrief": "diff",
                       "model": "opus", "verify": "none"}, responses)
        # Only a finder that returned a `clean` list has an entry: [] means "found none sound".
        self.assertEqual(out["result"]["clean"],
                         {"shape": ["Member: a closed union", "Shelf: one owner"]})

    def test_clean_is_capped_at_ten(self):
        responses = {"review:shape": {"findings": [], "clean": [f"T{i}" for i in range(14)]}}
        out = self.ok({"lenses": ["shape"], "finderBrief": "diff", "model": "opus",
                       "verify": "none"}, responses)
        self.assertEqual(len(out["result"]["clean"]["shape"]), 10)

    def test_a_shape_and_a_canon_finding_at_one_line_stay_two_records(self):
        """Each keeps its lens, severity, text and refuter rule; only shape has the proof."""
        reports = {
            "canon": [finding(file="src/loan.ts", line=4, severity="BLOCKER", confidence=95,
                              summary="string where a union belongs")],
            "shape": [finding(file="src/loan.ts", line=4, severity="HIGH",
                              summary="status admits any text", shape=shape())],
        }
        out = self.run_review(reports, {"refute:": verdict(refuted=False, evidence="")},
                              styleSkills=["astrolabe"])
        by_lens = {tuple(s["lenses"]): s for s in out["result"]["survivors"]}
        self.assertEqual(set(by_lens), {("canon",), ("shape",)})
        canon, shaped = by_lens[("canon",)], by_lens[("shape",)]
        self.assertEqual((canon["severity"], canon["summary"]),
                         ("BLOCKER", "string where a union belongs"))
        self.assertEqual((shaped["severity"], shaped["summary"]), ("HIGH", "status admits any text"))
        self.assertNotIn("shape", canon)
        self.assertEqual(shaped["shape"]["illegal_state"], shape()["illegal_state"])
        refuters = [c for c in out["calls"] if c["label"].startswith("refute:")]
        with_rule = ["A comment is no fix" in c["prompt"] for c in refuters]
        self.assertEqual(sorted(with_rule), [False, False, True, True])

    def test_two_shape_findings_at_one_line_stay_two_records(self):
        """Each keeps its own text, severity and proof: no record joins one finding's claim
        to another finding's type."""
        reports = {"shape": [
            finding(file="src/loan.ts", line=4, severity="MEDIUM", summary="A: status is text",
                    shape=shape(current="type Loan = { status: string }")),
            finding(file="src/loan.ts", line=4, severity="HIGH", summary="B: id is a bare string",
                    shape=shape(current="type LoanId = string")),
        ]}
        survivors = self.run_review(reports, verify="none")["result"]["survivors"]
        self.assertEqual(len(survivors), 2)
        got = {s["summary"]: (s["severity"], s["shape"]["current"]) for s in survivors}
        self.assertEqual(got, {"A: status is text": ("MEDIUM", "type Loan = { status: string }"),
                               "B: id is a bare string": ("HIGH", "type LoanId = string")})

    def test_a_shape_and_a_correctness_finding_at_one_line_stay_two_records(self):
        """FR-007: Step 2 lists the bug under the shape finding, so both claims survive."""
        reports = {
            "correctness": [finding(file="src/loan.ts", line=4, severity="HIGH",
                                    summary="off by one in the due date")],
            "shape": [finding(file="src/loan.ts", line=4, confidence=90,
                              summary="status admits any text", shape=shape())],
        }
        out = self.run_review(reports, {"refute:": verdict(refuted=False, evidence="")})
        by_lens = {tuple(s["lenses"]): s for s in out["result"]["survivors"]}
        self.assertEqual(set(by_lens), {("correctness",), ("shape",)})
        self.assertEqual(by_lens[("correctness",)]["severity"], "HIGH")
        self.assertNotIn("shape", by_lens[("correctness",)])
        self.assertEqual(by_lens[("shape",)]["shape"]["proposed"], shape()["proposed"])
        prompts = [c["prompt"] for c in out["calls"] if c["label"].startswith("refute:")]
        self.assertTrue(prompts)
        self.assertTrue(all("A comment is no fix" not in p for p in prompts))

    def test_a_pre_existing_shape_finding_is_capped_at_medium(self):
        reports = {"shape": [
            finding(file="src/loan.ts", line=4, severity="BLOCKER", summary="old",
                    shape=shape(pre_existing=True)),
            finding(file="src/loan.ts", line=9, severity="HIGH", summary="new", shape=shape()),
        ]}
        out = self.run_review(reports, verify="none")
        by_summary = {s["summary"]: s["severity"] for s in out["result"]["survivors"]}
        self.assertEqual(by_summary, {"old": "MEDIUM", "new": "HIGH"})
        self.assertTrue(any("capped at MEDIUM" in line for line in out["logs"]))

    def test_the_schema_accepts_the_shape_object_and_clean(self):
        out = self.run_review({"shape": []}, verify="none")
        schema = next(c["schema"] for c in out["calls"] if c["label"] == "review:shape")
        item = schema["properties"]["findings"]["items"]
        self.assertNotIn("shape", item["required"])
        proof = item["properties"]["shape"]
        self.assertEqual(sorted(proof["required"]),
                         ["current", "illegal_state", "pre_existing", "proposed", "self_check"])
        self.assertEqual(proof["properties"]["pre_existing"], {"type": "boolean"})
        self.assertFalse(proof["additionalProperties"])
        self.assertEqual(schema["properties"]["clean"]["maxItems"], 10)
        self.assertEqual(schema["required"], ["findings"])

class ExploreWorkflow(ScriptCase):
    script = EXPLORE

    def explore(self, reports: dict, **overrides) -> dict:
        args = {
            "lenses": [{"name": name, "prompt": f"trace {name}"} for name in reports],
            "brief": "config excerpts",
            "model": "sonnet",
        }
        args.update(overrides)
        responses = {f"explore:{name}": report for name, report in reports.items()}
        return self.ok(args, responses)

    def test_all_explorers_dead_aborts(self):
        out = self.explore({"write-path": None, "read-models": None})
        self.assertEqual(out["result"]["aborted"], "no lens explorer returned")
        self.assertEqual(out["result"]["essentialFiles"], [])
        self.assertTrue(any("explored nothing" in line for line in out["logs"]))
        self.assertFalse(any("continuing on the rest" in line for line in out["logs"]))

    def test_brief_is_required(self):
        args = {
            "lenses": [{"name": "write-path", "prompt": "trace it"}],
            "brief": "  ",
            "model": "sonnet",
        }
        self.assertIn("args.brief is required", self.err(args))

    def test_path_forms_merge_into_one_essential_file(self):
        result = self.explore(
            {
                "write-path": {
                    "findings": [],
                    "essential_files": [
                        {"path": "pkg/src/a.js", "why": "the write path lives here"},
                        {"path": "pkg/src/a.js", "why": "the write path lives here"},
                    ],
                },
                "read-models": {
                    "findings": [],
                    "essential_files": [{"path": "/build/w/pkg/src/a.js", "why": "the read model reads it"}],
                },
            }
        )["result"]
        self.assertEqual(len(result["essentialFiles"]), 1)
        entry = result["essentialFiles"][0]
        self.assertEqual(entry["path"], "pkg/src/a.js")
        self.assertEqual(
            entry["why"],
            [
                {"lens": "write-path", "why": "the write path lives here"},
                {"lens": "read-models", "why": "the read model reads it"},
            ],
        )

    def test_the_dispatched_explorer_can_read_other_refs(self):
        """A lens may need a ref that is not checked out (`origin/<integration>` for a
        staleness check) or the history; with Glob/Grep/Read alone it can read neither."""
        out = self.explore({"staleness": {"findings": [], "essential_files": []}})
        agent_types = {call["agentType"] for call in out["calls"]}
        self.assertEqual(agent_types, {"shipgate:code-explorer"})
        definition = (SHIPGATE / "agents" / "code-explorer.md").read_text(encoding="utf-8")
        tools_line = next(line for line in definition.splitlines() if line.startswith("tools:"))
        tools = {tool.strip() for tool in tools_line.split(":", 1)[1].split(",")}
        self.assertIn("Bash", tools)
        # the shell stays read-only: the prompt names what it is for and what it never does
        self.assertIn("git show <ref>:<path>", definition)
        self.assertIn("never `git fetch`", definition)

    def test_findings_are_capped_per_lens(self):
        many = [{"topic": f"t{i}", "detail": "d", "refs": []} for i in range(25)]
        out = self.explore({"write-path": {"findings": many, "essential_files": []}})
        self.assertEqual(len(out["result"]["lenses"][0]["findings"]), 20)
        self.assertTrue(any("dropping 5" in line for line in out["logs"]))


@unittest.skipUnless(NODE, "node is required to run the Workflow scripts")
class EmptyArgs(unittest.TestCase):
    """ADR 0045 §5: a call with empty `args` throws before any agent starts, so a check of
    whether the tool accepts a script path costs nothing."""

    def test_both_scripts_throw_on_empty_args_before_any_agent(self):
        for script in (REVIEW, EXPLORE):
            with self.subTest(script=script.name):
                out = run_script(script, {}, {})
                self.assertFalse(out["ok"], out.get("result"))
                self.assertIn("args.model is required", out["error"])
                self.assertEqual(out["calls"], [])


if __name__ == "__main__":
    unittest.main()
