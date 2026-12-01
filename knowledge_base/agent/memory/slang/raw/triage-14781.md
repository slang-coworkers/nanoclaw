---
type: triage
---
# Triage: shader-slang/slang#14781 — Provide a way to query the conformance ID stored in an existential box
Date: 2026-11-30 | Category: feature-request | Severity: low | Priority: P3 | Component: IR (dynamic dispatch) + core-module intrinsic surface

## What's being requested
Maintainer (tangent-vector, self-assigned) asks for experimental intrinsics on existential boxes (`dyn IFoo`):
- `__getConformanceID(foo)` → uint: the conformance ID the box carries (equal to the `typeId` the user passed to `createDynamicObject(id, data)`).
- (Secondary) `__getPayloadData<X>(foo)` → X: the packed payload, enabling a bijection between user structs and `dyn I` without storing the ID twice.
Author says the use case may evolve — he may follow up with more detail.

## Repro / motivating example
```slang
Material m;
dyn IMaterial mat = createDynamicObject(m.typeID, m.data); // ID stored once, in the box
MaterialTypeID id = __getConformanceID(mat);               // read it back out
```

## Codebase digest (file:line)
- `createDynamicObject` intrinsic: `source/slang/core.meta.slang:3497-3516`, `__intrinsic_op($(kIROp_CreateExistentialObject))`.
- Box IR: `dyn I` lowers to tuple `(RTTIHandle, WitnessTableIDHandle, AnyValue payload)` — `source/slang/ir-passes/slang-ir-lower-dynamic-dispatch-insts.cpp:2004` (bound-interface out-of-line case `:1995`, pass overview `:2206`).
- `lowerCreateExistentialObject`: `slang-ir-lower-dynamic-dispatch-insts.cpp:2132-2168` → `MakeTuple(0, userIDHandle, packAnyValue(value))`.
- Existing extractors (lowered to tuple elements): type/RTTI `kIROp_ExtractExistentialType` `:2008-2030`; witness-table-ID handle `kIROp_ExtractExistentialWitnessTable` `:2032-2047`; payload `kIROp_ExtractExistentialValue` `:2103-2119` (builders `slang-ir.cpp:3764-3791`).
- ID plumbing: explicit override via `IRSequentialIDDecoration` from `createTypeConformanceComponentType(..., conformanceIdOverride)` (`include/slang.h:4816-4820`, applied `slang-lower-to-ir.cpp:16124`) or auto-assigned in `ensureWitnessTableSequentialIDs` (`slang-ir-lower-dynamic-dispatch-insts.cpp:1125-1237`).
- Host-side query today: `ISession::getTypeConformanceWitnessSequentialID` (`include/slang.h:4787`, `source/slang/slang-session.cpp:940-970`) — the API the issue says users already use.
- Precedent intrinsic exposing an IR op: `__getRegisterIndex` (`source/slang/hlsl.meta.slang:28209-28213`, pass `slang-ir-lower-binding-query.cpp:26-45`).
- Related-but-not-duplicate: #14698 (explicit/auto ID collisions), #11266 (`is`/`as` with createDynamicObject), #13261, #13245, #14177.

## Gap
No IR op returns the box's stored ID as a plain `uint`: `ExtractExistentialWitnessTable` yields the opaque `WitnessTableIDType` handle (element 1), and `GetSequentialID` takes a witness/handle operand — the handle→uint conversion (`getIDFromHandle`) lives only inside the lowering pass. `__getPayloadData` is nearly free (existing `ExtractExistentialValue` + `unpackAnyValue`) but has unchecked reinterpret semantics needing a checker decision.

## Candidate approaches
### Approach A: intrinsic lowers to composition of existing ops (no new IR op)
- Where: new `__getConformanceID` intrinsic in `core.meta.slang` next to `createDynamicObject` (:3497); emit `GetSequentialID(ExtractExistentialWitnessTable(box))` at lower-to-ir, or add a small case in `lower-dynamic-dispatch-insts.cpp` where the handle→uint conversion already exists.
- Behaviour delta: new query op only; nothing existing changes.
- Tradeoffs: smallest diff; reuses all pass wiring (`GetSequentialID` already flows through typeflow `slang-ir-typeflow-specialize.cpp:5817,8038`, autodiff `slang-ir-autodiff-primal-hoist.cpp:2098`).
- Risk: uncertain whether `GetSequentialID` accepts a handle-typed operand directly at front-end emission — the fixer must verify; if not, this becomes B.
### Approach B: dedicated IR op (e.g. `getSequentialIDFromBox` taking the box operand)
- Where: `slang-ir-insts.lua` (+ stable-names file) new op modeled on `GetSequentialIDFromTag` (`slang-ir-insts.lua:3321`); lower to tuple-element-1 extract + `getIDFromHandle` in `lower-dynamic-dispatch-insts.cpp`.
- Behaviour delta: clean semantic anchor; passes can pattern-match the query directly.
- Tradeoffs: new IR op = more wiring (emit classification `slang-emit.cpp:554-562`, specialization `slang-ir-specialize.cpp:2229`, typeflow, autodiff rebuilds).
- Risk: boilerplate breadth; still low risk.
### Approach C: `__getPayloadData<X>(foo)` via existing `ExtractExistentialValue` + `unpackAnyValue<X>`
- Where: intrinsic + checker rule that X is legal to reinterpret from the payload; lowering mirrors `getValueFromBoundInterface` (`:2061-2101`).
- Tradeoffs: enables the Material↔dyn IMaterial bijection the maintainer wants.
- Risk: unchecked reinterpret semantics — needs explicit experimental-intrinsic framing (user responsibility), decision for maintainer.

## Recommended path
A first (verify `GetSequentialID` accepts the handle operand; fall back to B), with C as a stretch goal gated on maintainer confirmation. Feature is low-risk, additive, and well-precedented. **Park until (a) operator go-ahead for a fixer chain and (b) maintainer's promised follow-up on the use case land.**

## Acceptance criteria
- New test next to `tests/language-feature/dynamic-dispatch/conformance-id-explicit-with-static-auto.slang` (model), asserting `__getConformanceID(createDynamicObject(id, data)) == id` for both explicit and auto-assigned conformances, via `COMPARE_COMPUTE` (CPU-interpreter OK).
- If C ships: `__getPayloadData` round-trips payload values through the box.

## Sources
- DeepWiki Q&A 2026-11-30 (existential extraction ops; confirmation no box→uint ID op exists).
- Shared wiki: concepts/slang-language-witness-and-conformance.md; concepts/slang-language-reflection-api.md; learnings/1784022520457, 1790318450614.
- Local checkout exploration (subagent digest above), master @ 2026-11-30.
