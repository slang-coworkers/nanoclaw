---
type: triage
title: "Triage: #15273 — optional conformance lost through generic typealias / factory for a conditionally conforming wrapper"
---

# Triage: shader-slang/slang#15273 — Optional conformance is lost through a generic type alias or factory for a conditionally conforming wrapper

Date: 2026-12-17 | bug | severity: medium | P2 | Component: frontend (semantic checking) | Duplicate: no (sibling: #15274, related: #10639→#11226, design: #10185)
Reproduced: YES — fresh master 8cbd5c05c, `cmake --build --preset release --target slangc` (no-op, binary current), repro → HLSL gives 1 0 0 0 0 0; workaround → 1 1 1 0 0 0.

## What's broken

`Wrapper<T>` conforms to `IExtra` via `extension<T : IExtra> Wrapper<T> : IExtra {}`. `Probe<T>` has
`where optional T : IExtra` and `check()` returns `T is IExtra ? 1 : 0`. Direct `Probe<Wrapper<Yes>>`
resolves the optional constraint (1), but the same type spelled via `typealias Alias<T> = Probe<Wrapper<T>>`
or a generic factory `make<T> where optional T : IExtra` resolves to NoneWitness (0). Silent — no diagnostic.
Workaround (verified): write the compound constraint explicitly —
`typealias Alias<T> where optional Wrapper<T> : IExtra = ...` / `make<T> where optional Wrapper<T> : IExtra`.

## Repro

- Issue reproducer verbatim: /workspace/agent/scratch/repro-15273-full.slang
- `slangc repro-15273-full.slang -target hlsl -entry computeMain -stage compute` → out.hlsl: index0=1, index1..5=0 (bug: 1,2 should be 1)
- Notably all failing paths CSE to one `Probe_check_0()`: `make(Yes())` and `make(No())` collapse into the
  SAME specialization — the baked NoneWitness participates in type identity (also causes E30019
  "expected Probe<Wrapper<Yes>>, got Probe<Wrapper<Wrapper<Yes>>-from-make>" on `Probe<Wrapper<Yes>> made = make(Yes());`).
- Workaround file: /workspace/agent/scratch/repro-15273-workaround.slang → 1 1 1 0 0 0.

## Codebase digest (verified by -dump-ir + source reads)

- Alias path: `propagateOptionalConstraintsThroughTypealias` (slang-check-decl.cpp:14198-14320, from #11226)
  synthesizes the "constraint the user could have written" on the alias GenericDecl and replaces the body's
  NoneWitness with a DeclaredSubtypeWitness over it. At slang-check-decl.cpp:14269-14277 it SKIPS any sub type
  that is not a bare alias type variable:
  `auto subTypeDeclRefType = as<DeclRefType>(subType); if (!subTypeDeclRefType || ...parentDecl != parentGenericDecl) continue;`
  For `Alias<T> = Probe<Wrapper<T>>` the sub is `Wrapper<T>` — a DeclRefType whose parent is Wrapper's GenericDecl
  → skipped → NoneWitness permanent. The skip's assumption ("missing conformance cannot change") is falsified by
  conditional conformance through extensions. #11226's regression test documents the compound skip deliberately.
- Factory path: at body-check time, solving Probe's `optional Wrapper<T> : IExtra` goes through
  applyExtensionToType (slang-check-decl.cpp:19306) → trySolveGenericArguments; the extension's own HARD
  constraint `T : IExtra` is solved in trySolveSubtypeWitnessForConstraint (slang-check-constraint.cpp:2968-3058);
  the only in-scope witness for make's `T : IExtra` is optional, and slang-check-constraint.cpp:3046-3051
  (`if (subTypeWitness && (!witnessIsOptional || constraintIsOptional))`) rejects it because the extension's
  constraint is hard → extension not applied → NoneWitness baked (3057-3058). Optional facets are also demoted in
  checkAndConstructSubtypeWitness (slang-check-conformance.cpp:285). IR proof: make's generic carries constant
  `witness_table (Void)` while make's real witness param `witness_table_t(%IExtra)` is never referenced;
  `T is IExtra` lowers to `GetSequentialID(witness) != -1` (slang-lower-to-ir.cpp:7494-7502). IR specialization
  never re-solves — failure is at AST body-check time, not ir-specialize passes.
- Direct path works via `_getInheritanceInfo` → considerExtension → applyExtensionToType: TryUnifyTypes unifies
  `Wrapper<T>` with `Wrapper<Yes>` (T=Yes), extension's hard `T : IExtra` holds concretely (slang-check-inheritance.cpp:833-877).

## Candidate approaches

### A: Extend alias propagation to compound subjects (alias path only)
- Where: slang-check-decl.cpp:14269-14277.
- Delta: when the substituted sub type is a compound type expressed in the alias's parameters (e.g. `Wrapper<T>`),
  still synthesize the optional constraint on the alias's GenericDecl and replace NoneWitness with the
  DeclaredSubtypeWitness over it — i.e. automate the user's verified workaround spelling.
- Tradeoffs: mechanical, follows the #11226 pattern; discharged at alias application time (Alias<Yes>) by the
  existing solver, where the conformance is provable concretely. No hard/optional soundness question because the
  constraint stays optional end-to-end.
- Risk: must confirm DeclaredSubtypeWitness substitution resolves for compound subs at specialization
  (workaround proves the checker handles the user-written form). Dedup with existing constraints if alias
  already declares one.
- Size: ~40-80 lines + tests.

### B: Solver-level conditional witnesses (factory path, the general lifting question)
- Where: slang-check-constraint.cpp:3046-3051 (+ facet demotion slang-check-conformance.cpp:285).
- Delta: when the constraint being solved is optional, allow an in-scope optional witness to satisfy an
  extension's hard intermediate constraint, emitting a symbolic/conditional witness referencing the enclosing
  generic's constraint (IR already supports it: make's witness param exists; direct path emits specialize(ext, Yes, witness)).
- Tradeoffs: fixes the factory and the general "derive Wrapper<T> : I from optional T : I" semantics — the exact
  question the reporter asks; touches soundness-sensitive witness flow; intersects design issue #10185
  ("should optional constraints stay in the language") and sibling #15274 (explicit compound forwarding with
  associated-type equality also fails).
- Risk: optional witnesses must NOT leak into hard positions of non-optional consumers; needs careful guarding.
- Size: likely >100 lines + tests → stack if chosen.

### C: Declare factory behavior intended (design), fix only the alias via A
- Delta: document "optional conformance is not lifted through conditional conformance; forward the wrapper
  constraint explicitly" (the workaround), fix only the alias/direct disagreement.
- Tradeoffs: smallest change; DeepWiki found no test/doc establishing lifting as intended semantics, so current
  factory behavior is arguably unsupported rather than wrong. But it contradicts user expectation and #15274
  shows even explicit forwarding fails in harder cases.
- Risk: leaves silent-wrong-result class open for factories.

## Recommended path

Two independent fixes; only A is recommended for immediate fix; B needs a maintainer design decision.

Step 1 (A, clear bug): extend propagateOptionalConstraintsThroughTypealias to compound subjects at
slang-check-decl.cpp:14269-14277 — synthesizes `optional Wrapper<T> : IExtra` on the alias generic; the
discharging solver run at Alias<Yes> proves it concretely. Verified mechanism (verified by `slangc repro → out.hlsl`:
direct=1 vs alias=0; workaround spelling → 1 1 1 0 0 0 proves the checker handles the synthesized shape).
Accept when: issue reproducer emits 1 1 1 0 0 0 for the alias path (index 1); no regression in #11226's tests
(tests/compiler/ generic-alias constraint tests).

Step 2 (factory, design decision for a maintainer): whether to derive `Wrapper<T> : IExtra` from in-scope
`optional T : IExtra` (Approach B) or document explicit forwarding as required (Approach C). Mechanism for the
factory failure verified by -dump-IR (NoneWitness baked at body-check; make's witness param unreferenced) —
hypothesis: B is feasible, deciding experiment = patch slang-check-constraint.cpp:3046-3051 to accept optional
witnesses when the outer constraint is optional and check specialization at make(Yes()).

## Sources

- Local source reads (slang-check-decl.cpp, slang-check-constraint.cpp, slang-check-conformance.cpp,
  slang-check-inheritance.cpp, slang-lower-to-ir.cpp) + -dump-ir on fresh master 8cbd5c05c.
- DeepWiki: optional-constraint witness semantics (NoneWitness vs symbolic; no established lifting rule);
  #11226 alias-propagation scope (declaration-time repair, compound skip documented in its regression test;
  no equivalent machinery for generic functions).
- Related: #10639 (fixed by #11226, bare-param alias propagation), #15274 (sibling: explicit compound forwarding
  with associated-type equality fails through factory), #10185 (design: should optional constraints stay),
  #14127, #13061 (optional-constraint enforcement family).
