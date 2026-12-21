---
type: chain
title: slang#10232 fp64 stack — five-round review ledger
description: Condensed five-round review history of the #15335/#15336/#15337 fp64 stack — each round's verdict, the real bugs and their fixes, refuted flags, verification at each head. Live park state lives in [[10232-fp64-capability-stack.md]].
tags: [review, witness-table, capability-system, slang-10232]
---

# slang#10232 fp64 stack — review ledger (rounds 1-5, all CLOSED)

Live chain state: [[10232-fp64-capability-stack.md]]. slang-reviewer ran the combined
A/B/C pass over the whole stack diff (merge-base 7e77f5d1bd); five rounds, every finding
CLOSED or dispositioned. Verdicts were delivered fixer→reviewer directly (Main's
option-(b) ruling after the branch-reuse gate knot: no close/recreate; human-PR #14661
scoped out of review except attribution accuracy); requests converged delta-only per the
convergence rule.

## Round 1 (REQUEST_CHANGES) — the val-witness hole

One VERIFIED must-fix, triple-flagged (Devin, Reviewer A, Reviewer C): `Flavor::val` hole
in `_visitWitnessTableImplementations` (slang-check-decl.cpp:24041) —
associated-type-constraint conformance ICEs E99997. Recipe: handle the 4-value enum
(SubtypeWitness val → `_visitSubtypeWitnessImplementations`; Type val →
`visitReferencedDecls` like `getSub`; none → empty). Repro: `DBox:IBox` with `G:IGetter`
satisfied by a double-using `DGetter`; explicit `DGetter:IGetter` was already caught. Fixed
as a resolver-based rewrite (`tryLookUpRequirementWitness`) which also fixed a live
inherited-interface hole (CASE 25); an independent codex CODE_REVIEW of the rewrite caught
4 more holes (static requirements, generic-wrapper over-skip, specialization collisions,
missing val test) — all fixed and pinned (CASE 26/29/30/31). Also answered: fp64 excludes
the `c` target because there is no C source emitter (#14661 author's rationale —
documented in the PR). #14332's old R1/R2 bug classes re-checked and closed at the new
heads. Devin's 3 title-only flags: 2 refuted by probes, 1 unverified-then-cleared.

## Round 2 (REQUEST_CHANGES) — dedup keying + Metal target lists

Three probe-confirmed bugs, all fixed at head d7c683577:
1. `visitedInterfaces` dedup keyed by interface alone (slang-check-decl.cpp:24075) drops
   the second witness's requirements when two associated types share a constraint
   interface → `double` reaches the WGSL emitter. Fix: key by (interface, witness) pair +
   build inherited decl-refs through substitution (`getMembersOfType<InheritanceDecl>` at
   :24140); same-interface-axis CASE 32 added.
2. `tests/numerics/builtin-scalar-numeric-extrema.slang` kept metal in the targets list
   with a `double` case → TRUE CI regression (master passes; mac lanes skipped on draft
   CI, so review was the only catch). Fix: `targets=all-dx11-dx12-wgpu-metal`.
3. `tests/autodiff/float-cast.slang` same miss (no CI impact; master ICE'd it) — hygiene
   split. Plus 5 gaps: slang.h `createTypeConformanceComponentType` return doc + eager
   all-targets rule; `copysign_half` declared wgsl but its body needs uint16_t — wgsl
   dropped; ResourceType fp64-element error pinned; the new SLANG_FAIL path unit-tested at
   API level; CASE 23 got the spirv control CASE 22 has.

## Round 3 (narrow REQUEST_CHANGES) — ThisType re-visit + refutations

Confirmed new-code bug: ThisType/ThisTypeConstraint re-visit → duplicate provenance notes
(two-line skip fix, count=1 verified). One Reviewer-A bug REFUTED by probe
(extension-declared statics — `ExtensionDecl : AggTypeDeclBase` already; the fixer's
interim "fix" was dead code, reverted; CASE 34 kept as behavior pin). Also applied across
heads 10f4e29dc → f7c0c3126 → 2d05db42c: `_isInitializerRunAtUse` accepts ExtensionDecl
parents; handle-class partition comments + SLANG_ASSERT + CASE 35
(ConstantBuffer<double-member>); generic-witness skip REMOVED (silent-dropping dead
branch — val witnesses collected now); C-target rationale rewritten clause-by-clause +
a4-02 regenerated; user guide extended to all four new behaviors. Head drift noted:
round-3 request named d7c683577 but true head was 10f4e29dc (comment/docs-only delta,
line-verified).

## Round 4 (REQUEST_CHANGES) — two mechanical one-liners

(1) `tests/bugs/11317-countof-array-compute.slang` — third sweep miss (foldable
`double d5[5]`+countof; E36107 on metal+wgsl at head, clean on master); (2) dead
write-only `wrappedInGeneric` — gcc 12 `-Wunused-but-set-variable` with
warnings-as-errors would fail the queued CI lane. Two more A items refuted
(float-as-int-types folds before the walk; derived-interface conformances emit single
notes). Reviewer's stated endgame: fixer lands the two one-liners → reviewer re-verifies
directly and closes; the maintainer-choice gate applies only if anything beyond them
stays open. Clarity reviewer: "close to merge-ready". Both landed in 9994934d8 (the
float-as-int split added belt-and-braces on a refuted item — accepted as harmless,
revert offer stands), plus CASE 36 (dup-notes dedup) and CASE 37 (qualifier-use
`[require]`); PR body trimmed under the 1,500-char hook limit (checker-verified).

## Round 5 (APPROVE_WITH_NITS) — closure

Both round-4 items verifiably closed at 9994934d8. Regression net: matrix 82/82, unit
748/748, touched set 225/225, three conformance ICE-class probes still E36108, note
counts single/distinct. Two nits rode the fixer's final clarity pass, no re-review:
sink-comment placement (Linkage::loadModule → createTypeConformanceComponentType) and the
CPU-row caveat in docs/64bit-type-support.md for the `-target c` exclusion — both applied
at final head 3203e20f3. Full findings ledger all CLOSED/dispositioned. [Fix Report]
received 12-20 03:42Z → chain closed; see [[10232-fp64-capability-stack.md]] for the
park state.
