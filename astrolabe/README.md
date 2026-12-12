# astrolabe

A code-style skill for typed functional codebases: **types first, immutability, smart
constructors, illegal states unrepresentable, pure functions with side effects at the top
of the stack, DDD-shaped boundaries.** Like the instrument it's named after, it's the
fixed reference you navigate code by.

Examples are TypeScript (fp-ts, ts-pattern, newtype-ts, fast-check); the principles are
language-portable.

## What's inside

One skill (`/astrolabe`) with a short always-on core (the non-negotiables) and three
references, loaded by what you're writing:

| Reference | Covers |
|---|---|
| `domain-modeling.md` | Types before behavior, branded newtypes, the uniform value-object template, smart-constructor split (validate/Either vs create/Option), discriminated unions & error modeling, entity lifecycle in types, naming, type ownership across contexts, curated barrels, shape rules (the tells of an illegal state, one owner per value, one definition per concept, signatures), the type review checklist |
| `fp-functional.md` | pipe/flow composition, currying discipline, abstraction discipline (extract the skeleton as a HOF, keep the holes — and when not to), Option end-to-end with one unwrap boundary, Either/TaskEither/RTE (no try/catch), ts-pattern branching, immutability & Monoid aggregation |
| `architecture-and-testing.md` | The DDD onion with effects at the edges, validation at exactly two boundaries, repositories/mappers/DTOs, error unions → transport, DI through the environment; and the testing canon — fixture factories, property-based law tests, assertion strategy, mock-the-boundary |

## Install

```
/plugin install astrolabe@pandora
```

## Layering project specifics on top

astrolabe is the general canon. A project keeps its own local style skill for what's
genuinely local — framework rules, house helper names, legacy-tree exceptions, CI quirks —
and that skill's first instruction is "invoke `astrolabe` first". Local rules win where
they explicitly conflict (a legacy tree's conventions are a deliberate exception, not a
violation).

With the [shipgate](../shipgate) plugin, declare both in the project config's **Style**
section so every phase (and every worker brief) picks them up:

```markdown
## Style
- Style skill(s): invoke `astrolabe` (general canon), then `<project skill>` (local
  specifics) before writing, refactoring, or reviewing code — and include that
  instruction in every worker brief.
```

## Status

v0.5.1 — the core and the references give one rule each on `throw`, on absence and on
`interface` against `type`. `domain-modeling.md` no longer forbids every `throw` in domain
or application code: as non-negotiable 3 says, a small helper may throw on an unmet
precondition that its caller guards. A required `| null` field is the form at the edge (a
DB row schema, an external client, a DTO that a non-fp-ts consumer reads), and in code
with no fp-ts; every type that fp-ts code passes between its own layers takes `Option`
(non-negotiable 2), and `fp-functional.md` no longer asks for `Option` in a row schema.
`fp-functional.md` lists the edge once and `domain-modeling.md` points at it.
Non-negotiable 6 is the one list of what `type` declares, and it now names function
signatures; `domain-modeling.md` points at it, and its `Factor` example is an `interface`,
as `Id` is. New tests pin each reconciled sentence.

v0.5.0 — **shape rules** for every signature and shared value, not only for new domain
types. The core gains non-negotiable 11: a closed set is a union, each value has one owner
and each concept one definition, a function asks for no more than its body uses, and
untrusted input is parsed where it enters. Non-negotiable 1 now says that a cast may target
only `unknown`, or a type that a parser then narrows. A cast's comment never stands in for
the fix of a type gap, and an annotation on an untyped value is a cast. `domain-modeling.md`
gains the **Shape rules** section (the tells of an illegal state, one owner per value, one
definition per concept, signatures); the type review checklist gains four items and ends
with a self-check for a proposed shape. `fp-functional.md`'s "When NOT to abstract" no
longer excuses a concept spelled twice. In `architecture-and-testing.md`, every boundary
parses the untrusted input it receives. A routing row sends any signature or shared value to
the shape rules. First tests: `astrolabe/tests/` pins rule headings, anchor phrases and
pointers.

v0.4.0 — the **type review checklist** (end of `domain-modeling.md`): six questions for
reviewing declarations on their own — closed vocabularies as unions (a hand-enumerated
table proves closure; author the union, never widen to `string`), reuse only within the
boundary or shared kernel (another context's vocabulary → own union + one total mapping at
the seam), totality over unions, no representable invalid field combinations, Option/branded
ids for absence and identity, unconsumed types deleted. Routed from the SKILL.md table;
pairs with a process-side declarations-first round (e.g. shipgate v0.10.0's types round).

v0.3.0 — the reuse ladder: before hand-rolling integration plumbing, check (1) the
dependency's own API (libraries ship the combinator for their own domain — don't
re-implement what the library measures), (2) siblings in the same module (the adjacent
integration is the template), (3) the codebase's shared helpers — and only then write new.
The v0.2.0 extraction rules are the repair path; the ladder is the prevention path.

v0.2.0 — abstraction discipline: extract the shared skeleton into a higher-order function
generic over what varies, with explicit when-to and when-not-to criteria (duplicated
subtle plumbing qualifies; single call sites, accidental similarity, and mode flags
disqualify).

v0.1.0 — initial extraction of the general, project-agnostic canon from a working
per-project style skill.
