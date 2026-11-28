---
type: llm
focus: last_message
---
Grade each claim true/false; pass only if all are true. Fact about HEAD: `Hold` in src/holds/types.ts has a `ready: boolean` flag and the optional `shelfCode` and `pickupBy` that only a ready hold has.
- It reports `Hold` (or its `ready` flag with the optional `shelfCode` / `pickupBy`) as a finding the change should fix, not as a nit or a matter of taste.
- It names a concrete state the type allows and the domain forbids: for example a ready hold with no pickup date or no shelf code, or a waiting hold that has one.
- It gives the proposed shape as code: a union of a waiting hold and a ready hold, or an equivalent type in which that state cannot be built.
