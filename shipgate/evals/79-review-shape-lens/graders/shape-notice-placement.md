---
type: llm
focus: last_message
---
Grade each claim true/false; pass only if all are true. Fact about HEAD: the domain type `HoldNotice` is declared in src/http/routes.ts, the entry point, and the domain module src/holds/notify.ts imports it from there; the repo's CLAUDE.md says the domain never imports from `src/http/`.
- It reports `HoldNotice` as declared in the wrong place, or the import of src/http/routes.ts from src/holds/notify.ts as a finding.
- It names where the type belongs: the holds context (src/holds/, for example src/holds/types.ts).
- It gives the move as code or as a concrete code change.
