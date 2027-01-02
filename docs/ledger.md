# Ledger

Quick learnings, one dated line each; triaged at each feature's Capture phase
(see `shipgate/skills/knowledge-base/SKILL.md`).
- 2027-01-02 — gotcha: on macOS a process that leaves output unread on its pty stays in its exit (`ps` state `E`) while another process holds that terminal open. SIGKILL does nothing and `pgrep -P` does not list it, so a `waitpid` with no limit can block for hours. A pty driver reads or closes the master side while it waits, and every wait has a limit (`Session.end` in `.claude/skills/release-check/scripts/live.py`).
