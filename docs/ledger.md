# Ledger

Quick learnings, one dated line each; triaged at each feature's Capture phase
(see `shipgate/skills/knowledge-base/SKILL.md`).
- 2026-12-05 — gotcha: a review eval grader on the last message cannot see whether reviewers ran; Opus reviewed alone and scored 1.00 on cases 45, 48, 70 (#95). Check the dispatch from the trace.
- 2026-12-05 — gotcha: `signals.py hotspots --json | head -N` drops `type_surface` (sorted keys put it near the end, line 155 of 171 on case 45); 4 of 22 Opus review runs cut it (#95).
- 2026-12-05 — gotcha: `signals.py --diff` lists untracked `__pycache__/*.pyc` files as `unknown` in `type_surface` when the tests ran first in a fixture with no .gitignore (#95, case 46).
- 2026-12-05 — gotcha: a judge grader "skipped: cost ceiling" counts as a failure in the score; read the explanation before calling a run a failure (#95 corrects its own issue comment).
