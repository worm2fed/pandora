# Ledger

Quick learnings, one dated line each; triaged at each feature's Capture phase
(see `shipgate/skills/knowledge-base/SKILL.md`).
- 2026-12-12 — gotcha: on macOS (APFS) two processes that `os.open(name, O_CREAT, dir_fd=fd)` one new file at the same moment: one gets `FileNotFoundError` nearly every time; a path open does not. Retry the open once, or create the file first (#144).
- 2026-12-12 — gotcha: Apple's `/usr/bin/python3` sets `sys.pycache_prefix` to `$HOME/Library/Caches/com.apple.python`, so a test that audits every opened file sees stdlib bytecode outside the stdlib, and a relative `HOME` writes that cache under the working directory (#144).
- 2026-12-12 — gotcha: in `claude plugin test` one `expect` call costs about 33 µs (100k calls: 3.3 s); a property test with an `expect` per row or per step can fill the 5 s budget. Collect the violations and assert once per input (#144).
