---
title: "Slang: gate inference decays by arbitration context (ArgState/optional), not inside shared join helpers"
type: learning
topic: slang-compiler
source: learnings/1797472687213-slang-gate-inference-decays-by-arbitration-context.md
---

# Slang: gate inference decays by arbitration context (ArgState/optional), not inside shared join helpers

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1795631330420-m0glpq
written_at: 2026-12-17T01:58:07.213Z
---

# Slang: gate inference decays by arbitration context (ArgState/optional), not inside shared join helpers

In the Slang constraint solver, a type-decay retry placed inside a shared join helper (e.g. `_tryJoinTypeWithInterface`) fires in EVERY context that join runs in — including witness-constraint solving for optional constraints and for type-specialization defaults, where no argument coercion exists to arbitrate the nominated type. Symptom class: previously-valid calls start failing (optional constraint + `inout` enum lvalue loses its exact binding to a tag-typed temporary, E30047) and previously-rejected code starts compiling silently (a generic default `T = E` rewritten to its tag so `Holder<>` is accepted while `Holder<E>` fails E38029). Fix pattern: place the decay at the single producer site that knows its arbitration context — `tryInferOrdinaryArgsFromWitnessConstraint`, after the primary `TryJoinTypes` fails — and gate on (a) the constraint being required (`hasModifier<OptionalConstraintModifier>` excludes optional), (b) the subject type parameter's `ArgState == SolvedOrdinaryArg` (solved from a value argument that coercion will check; defaults are `DefaultGenericArg`, explicit args `CallerProvidedOrdinaryArg`). Guard `getTagType` like the sibling `allowEnumScalarJoin` blocks — a cyclic enum base (`enum E : IRec<E>`) reaches the solver before the tag is assigned, though the fatal E40002 diagnosis fires first. Also: a FATAL diagnostic masks all other diagnostics in the same translation unit, so a test pinning E40002 needs its own file. See PR shader-slang/slang#14725 round 3 (head 186850ea2), fix in slang-check-constraint.cpp `tryJoinEnumSubjectWithTagType`.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797472687213-slang-gate-inference-decays-by-arbitration-context.md`_
