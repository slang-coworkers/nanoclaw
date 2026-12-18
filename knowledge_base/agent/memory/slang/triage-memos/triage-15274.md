---
type: triage
---
# Triage: shader-slang/slang#15274 — Optional conformance lost through a conditional extension with an associated-type equality constraint
Date: 2026-12-17 | Category: bug | Severity: medium | Priority: P2 | Component: frontend (generics / constraint solving)

## What's broken
`make<T>` forwards `where optional Both<T>.Item : IExtra`, but the checker bakes NoneWitness into
`Probe`'s optional-constraint slot inside `make`, so `make<Yes>().check()` emits 0 while direct
`Probe<Both<Yes>>().check()` emits 1. Silent wrong codegen, no diagnostics, target-independent
(frontend); reporter saw HLSL, we confirmed + IR on top-of-tree (v2026.24.2-41-g3e68cd487 content).

## Repro (verified 2026-12-17, Release build of top-of-tree)
```
/workspace/agent/slang/build/Release/bin/slangc pair.slang -target hlsl -entry computeMain -stage compute -o out.hlsl
```
- Original (extension conformance + `where L.Item == R.Item`): `1 0 0` — BUG (`make<Yes>` emits 0).
- Control (a) drop equality: `1 1 0`. Control (b) conformance on struct, equality kept: `1 1 0`.
- Control (c) constraint on `Leaf<T>.Item`: `1 1 0`.
- Differential E: `where optional T : IExtra` (same semantics, non-MemberExpr syntax): `1 1 0`.
- Differential E2: `Pair<Leaf<T>, Leaf<T>>.Item : IExtra` (MemberExpr without alias): still `1 0 0`.

## Codebase digest (file:line)
- Guard: `source/slang/semantic-checking/slang-check-inheritance.cpp:1367-1382` — enclosing-generic
  constraint scan skips any constraint whose `sub.exp` is a MemberExpr when computing the bare
  generic param's inheritance ("a member-expression subject can't possibly constrain the *bare*
  generic type parameter"). Guard added by PR #6490 (2025-02-28), predates `optional` constraints.
- Attachment: same scan, `:1388-1392` deferral (`ioSkippedIncompleteFacet`), `:1409-1420` resolved-
  subject identity filter, `:1431-1433` `addDirectBaseType`.
- Extension application: `source/slang/semantic-checking/slang-check-decl.cpp:19306`
  (`applyExtensionToType`); equality where-clause solved via
  `trySolveSubtypeWitnessForConstraint` / `checkRequirementProjectionForConstraint`
  (`source/slang/semantic-checking/slang-check-constraint.cpp:2918,2943`), which resolves BOTH
  endpoints (`ensureAndResolveRequirementProjection`).
- Fold: optional constraint accepts NoneWitness at `slang-check-constraint.cpp:3054-3058`.

## Mechanism (VERIFIED — IR dump + differential experiments, no code patch needed)
1. Collapse: applying the extension to `Pair<Leaf<T>, Leaf<T>>` must solve `L.Item == R.Item`; the
   equality forces both projections to resolve through Leaf's typealias to the bare param T, so
   `Both<T>.Item` resolves to T instead of staying a symbolic IScene.Item projection.
   [Verified: make's mangled export name carries `TCGP04pair6IExtra` (TypeConstraint directly on
   generic param 0) with the equality; symbolic `TC..IScene4Item..IExtra` form without it.]
2. Skip: proving Probe's constraint needs T's inheritance frames; the scan at
   slang-check-inheritance.cpp:1370 enumerates make's where-clauses but the MemberExpr guard at
   :1381 unconditionally skips `optional Both<T>.Item : IExtra` — its premise is exactly what the
   collapse violates. No frame attaches IExtra to T.
   [Verified differentially: same constraint written `where optional T : IExtra` works (E);
    MemberExpr syntax fails with alias (A) or without (E2); non-collapsing MemberExpr subject
    works (control c).]
3. Fold: no frame → `trySolveSubtypeWitnessForConstraint` finds nothing → NoneWitness fallback at
   slang-check-constraint.cpp:3057-3058 → constant empty table baked into make's IR
   (`witness_table %39 : witness_table_t(Void)(Void)`, substitutes to itself at make<Yes>).
   [Verified: -dump-ir shows %39 in make's Probe specialization while direct construction gets
    the real `%16 : witness_table_t(%IExtra)(%Yes)`; make<Yes> call does pass the true witness %16
    into make itself — only the forwarding into Probe breaks.]

## Candidate approaches
### Approach A: make the skip semantic, not syntactic (RECOMMENDED)
- Where: `source/slang/semantic-checking/slang-check-inheritance.cpp:1377-1382`
- Behaviour delta: drop the blanket `as<MemberExpr>` skip; let `tryResolveConstraintTypes`
  (:1388) resolve the subject, keep the existing deferral (:1390-1392) for in-progress projections
  and the resolved-subject identity filter (:1419) as the actual gate.
- Tradeoffs: the guard's stated purpose (avoid circular checking on the generic param, e.g.
  `where optional T.Item : IFoo`) is already handled by the same deferral machinery the
  associated-type scan above uses; risk is re-entrancy regressions in those shapes — must run
  tests/generics + optional-extensions suites.
- Risk: fixpoint/deferral path must actually absorb the self-projection cycle; deciding experiment
  is the patch + full repro matrix.
### Approach B: re-scan at the NoneWitness fallback
- Where: `source/slang/semantic-checking/slang-check-constraint.cpp:3054-3058`
- Behaviour delta: before falling back, re-match enclosing constraints with resolved subjects.
- Tradeoffs: consumer-side context rediscovery (AGENTS.md self-review flags exactly this); fixes
  only the fold site, leaves the frame set wrong for every other consumer of T's inheritance.
- Risk: duplicates the constraint-matching rule in a second place.
### Approach C: record the collapse at the resolution site
- Where: requirement-projection resolution (`ensureAndResolveRequirementProjection`)
- Behaviour delta: when a constraint subject collapses to a param, add a second frame there.
- Tradeoffs: parallel bookkeeping / second source of truth for "what constrains T".
- Risk: rejected — violates one-canonical-representation.

## Recommended path
Mechanism: MemberExpr guard at slang-check-inheritance.cpp:1381 skips a constraint whose subject
resolved through the equality-collapsed extension projection to the bare param (verified by
IR dump `TCGP0..IExtra` + `witness_table %39 (Void)` and the E/E2 differential; see above).
Fix at the producer of the frame set: Approach A, ~10 changed lines + test, single PR (no stack).
Deciding experiment for the fixer: patch :1381, run the repro matrix (expect `1 1 0` with
`make<No>` still 0 — NoneWitness must still fire for genuinely unsatisfied optionals), then
tests/generics + optional-extensions suites; also run the #15273 repro (cousin issue, possibly
same root cause — the fixer should check whether it moves).

## Acceptance criteria
- Original repro emits `1 1 0`; all three reporter controls stay `1 1 0`; `make<No>()` stays 0.
- No new diagnostics; existing generics/optional suites pass.

## Sources
- Local: Release slangc, top-of-tree (v2026.24.2-41-g3e68cd487 content, compiler sources identical
  to HEAD), repro + 5 variants + -dump-ir evidence (this memo).
- Subagent code traces (two independent, agree): scan/guard/attachment lines, applyExtensionToType,
  solver path (cited above).
- DeepWiki Q&A: guard purpose + projection-resolution eagerness asymmetry (matches local evidence).
- Related: #15273 (cousin — alias/factory wrapper, possibly shared root cause), #6490 (guard origin),
  shared wiki: #13011/#14096 optional-witness plumbing, #12690/#12659 equality-constraint re-entrancy.
