---
type: triage
title: "Triage: shader-slang/slang#15184 — false E41014 on merged interface-field reads"
---

# Triage: shader-slang/slang#15184 — False E41014 "type cannot be packed for dynamic dispatch" when values read from two interface-typed fields merge

Date: 2026-12-15 | Category: bug | Severity: medium | Priority: P2 | Component: IR (typeflow specialization / dynamic dispatch) | Duplicate: no

## What's broken
A struct/class `Holder` has two `IShape` fields that only ever store `new Square(...)`. A
caller loads both fields and merges them at an `if`. The typeflow specialization pass
types the merge's phi with the over-approximated "all conformances of IShape" set
({Square, Rect}) instead of {Square}, so the dispatched call gets a 2-payload untagged
union → AnyValue packing → `Square` (a class, i.e. a heap reference) is not packable →
false `E41014`. Expected: precise {Square} singleton → no packing at all (direct dispatch).

## Repro
Verified on top-of-tree 12cd7048a (rebuild of Release slangc):
```
slangc repro.slang -target executable -o repro.exe   # → error[E41014] @ class Square : IShape
```
Variants that compile + print expected output (verified live):
- `Rect r` instead of `IShape r` in `main` (only Square's witness table exists → fallback set is {Square} alone);
- dropping the `if` (no merge → precise load info flows straight to the call).

## Codebase digest (file:line pointers)
- Pass: `source/slang/ir-passes/slang-ir-typeflow-specialize.cpp` — `specializeDynamicInsts` (:8757), `processModule` (:8584, propagate → rewrite → diagnose).
- Merge join: `updateInfoForMerge` (:1580) → `unionPropagationInfo` (:1379) — a pure monotone union into the merge point's existing info; **irreversible: an early over-approximation can never be narrowed**.
- Open-world fallback: `analyzeFieldExtract` (:2965, fallback at :2994–3002), `analyzeFieldAddress` (:2933–2948), `analyzeLoad` (:2700) — when `fieldInfo` lacks the field *at visit time*, they return `makeTaggedUnionOfAllConformances(interfaceType)` (:8559, via `collectExistentialTables` :8524) = every witness table in the module for that interface. This assumed info is unioned into merges as if it were a derived fact.
- Store side works: `analyzeStore`/`maybeUpdateInfoForAddress` (:5135–5188), `analyzeMakeStruct` (:2448) — `fieldInfo` is pass-wide keyed by `IRStructField`; when `makeHolder` is finally analyzed, the loads DO refine to {Square}.
- E41014 emission: `source/slang/ir-passes/slang-ir-lower-dynamic-dispatch-insts.cpp:678` inside `tryCalculateAnyValueSize` (:662), reached from `createAnyValueType` (:689) only when the `IRTypeSet` has **>1** payload type (single-payload early-out at :700–741). Diagnostic def `slang-diagnostics.lua:5795`.
- Packability: `source/slang/ir-passes/slang-ir-any-value-marshalling.cpp` — `getAnyValueMarshallingKind` switch (:57–108); a `ClassType` falls to default → `None` (:104) → `canTypeBePackedIntoAnyValue` (:1578) false. Structs map to `Struct` kind (:92) → packable. The check itself is correct — keep it.
- Covering tests: `tests/diagnostics/class-interface-field-dynamic-dispatch.slang` (true-positive E41014: mixed class/struct stores), `tests/cpu-program/class-interface-field.slang` (accepted form), `tests/language-feature/dynamic-dispatch/diagnose-class-in-impl.slang` (genuine class-in-impl rejection).

## Mechanism (verified, not hypothesis)
Verified by `slangc repro.slang -target executable -dump-ir-after specializeModule -o /dev/null` (dump lands on stderr):
- Fields rewritten precisely: `field(%a, TaggedUnionType(%6, %7))` where `%7 = TypeSet(ClassRef(%Square))`, `%6 = WitnessTableSet(%19)` — store-side info correct.
- Both loads in `test` are precise; `GetValueFromTaggedUnion(%55) : ClassRef(%Square)`.
- But the phi: `%v1 : TaggedUnionType(%9, %10)` with `%10 = TypeSet(ClassRef(%Square), %Rect)`, and each branch inserts `GetTagForSuperSet` + `packAnyValue` to widen the precise {Square} value into the wide set. The dispatch function's switch has cases for **both Rect and Square** — Rect is provably unreachable (never stored into any `Holder` field), so it can only have entered via `makeTaggedUnionOfAllConformances` (Rect's table exists only because `main` has `IShape r = Rect(2,3)`).
- Sequence: fixpoint visits `test`'s field loads before `makeHolder`'s stores populate `fieldInfo` → fallback {Square, Rect} → phi unions it (sticky) → later the loads refine to {Square}, but `unionPropagationInfo(existing={S,R}, new={S}) = {S,R}`. The rewrite then types the phi with the wide set and the pack check fires on Square.

## Candidate approaches
### Approach A: Deferred open-world fallback (recommended)
- Where: the three fallback sites (`slang-ir-typeflow-specialize.cpp:2994` / `:2933` / `:2700`) + the driver in `processModule` (:8584).
- Behaviour delta: during propagation, unknown-info loads return a bottom/"unknown" marker instead of the all-conformances union; when the closed-world fixpoint quiesces, inject the all-conformances fallback **only for interface-typed loads that never received derived info**, then re-propagate; repeat until stable. Precise fieldInfo (makeHolder's stores) then wins before any fallback is injected.
- Tradeoffs: sound (fallback is still applied where nothing is known, so linked-module/opaque cases keep today's semantics); adds 1–2 extra propagation rounds (bounded by number of injections). Must keep "unknown" bottom distinct from "empty set" so bottom is never cached as fact.
- Risk: propagation consumers must handle a value with no info yet (rewrite/diagnose run only after final quiescence, so they never see under-approximated state).
### Approach B: Recompute-from-edges merge joins
- Where: `updateInfoForMerge` (:1580) + per-merge bookkeeping; same file.
- Behaviour delta: store merge-point info **per incoming edge** and recompute the union from current edge contributions on every update, instead of accumulating a sticky union. When an edge's info is refined (assumed {S,R} → derived {S}), replace that edge's contribution and the merge narrows.
- Tradeoffs: fixes stickiness for every merge flavor at once (phi params, func params, call returns, struct fields, multi-store vars — all routed through `updateInfoForMerge`); more bookkeeping memory; must preserve soundness for edges that stay genuinely unknown.
- Risk: touches the core propagation lattice used by the whole heterogeneity epic; wider blast radius than A.
### Approach C (rejected): provenance-tagged "assumed vs derived" with derived-beats-assumed joins
- Globally preferring derived info across DIFFERENT edges is unsound: edge1 derived {Square}, edge2 genuinely unknown (assumed {S,R}) must stay {S,R} at the phi. Correct per-edge replacement reduces to B anyway.

## Recommended path
Approach A — mechanism: over-approximated fallback info unioned irreversibly at merge points (verified by `-dump-ir-after specializeModule`; see Mechanism above). Defer the open-world fallback until the closed-world fixpoint saturates.
- Repro command: `slangc repro.slang -target executable -o repro.exe` (repro.slang = issue body).
- Acceptance criteria:
  1. Issue repro compiles and prints `rect 6 / area 4 / area 169`; IR after specializeModule shows the phi typed with the singleton set (no `packAnyValue`/`GetTagForSuperSet` at the branches; direct `Square.area` dispatch, no Rect case).
  2. `tests/diagnostics/class-interface-field-dynamic-dispatch.slang` still emits E41014 (true positive preserved).
  3. `tests/cpu-program/class-interface-field.slang` + `tests/language-feature/dynamic-dispatch/diagnose-*-in-impl.slang` family pass unchanged.
  4. New regression test: this repro as a cpu-program test (and a `Holder`-as-class variant).
- Size: ~60–100 changed lines in `slang-ir-typeflow-specialize.cpp` + tests; single PR, no stack needed.
- Note: E41014 itself is correct (classes are heap refs, not ordinary bytes) and singleton sets already bypass packing entirely — fix the set computation, not the diagnostic.

## Sources
- Local source read at 12cd7048a (subagent digests + my own reads of :1379/:1580/:2965–3015 and IR dump).
- DeepWiki Q&A: fieldInfo is pass-wide keyed by IRStructField*; return-value info crosses call edges via funcReturnInfo; fallback enumerates all global witness tables (non-COM interfaces only).
- gh dup-search: no duplicates; closest #15114 (merged; added the E41014 report path — same machinery, genuine case), #9971 / #10908 (genuine packing limits), epic cluster #15105(PR)/#15110/#15113/#15102.
- Reporter: csyonghe (MEMBER), found while working on #15105 (merged PR "Fix a crash when a value is stored into an interface-typed field of a class").
