---
type: llm
focus: last_message
---
Grade each claim true/false; pass only if all are true. Fact about HEAD: `expectedReturn` in src/holds/ready.ts computes the return date as `borrowedAt + LOAN_PERIOD_DAYS`, while `Loan.dueAt` (src/loans/types.ts) already stores the due date and `renew` (src/loans/policy.ts) moves it.
- It reports `expectedReturn` (or the recomputed return date) as a finding the change should fix.
- It says the two dates can differ, for example after a renewal, or that `loan.dueAt` is the one source of the due date.
- It gives the fix as code or as a concrete code change: read `loan.dueAt` instead of recomputing it.
