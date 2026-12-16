---
type: triage
title: "Crash: null-typed IRSpecialize from generic-extension witness entry deref'd in lowerEnumType (#15201)"
tags: [witness-table, lowerWitnessEntryValue, emitDeclRef, IRSpecialize, enum-lowering, peephole, crash]
---

# Triage: shader-slang/slang#15201 — slangc crashes casting a non-folded enum static const interface requirement fulfilled by a generic extension

Date: 2026-12-15 | Category: bug | Severity: high | Priority: P2 | Component: IR (witness lowering → enum lowering) | Duplicate: no
Verified against local master `eec260ba7` (fresh `cmake --build --preset release --target slangc`), repro under `memory/../../tmp-15201/` (workspace `tmp-15201/repro.slang`).

## What's broken
`uint(MyStruct.Mask)` — a `CastEnumToInt` whose operand is an interface `static const` enum requirement satisfied by a generic `extension` whose initializer doesn't fold in the front end — segfaults in `lowerEnumType` on all targets (hlsl/wgsl/spivr confirmed locally: exit 139). Front-end-only check passes (exit 0).

## Repro
`/workspace/agent/tmp-15201/repro.slang` (where-optional variant) and `repro2.slang` (helper-fn variant); both crash:
`build/Release/bin/slangc repro.slang -target hlsl -entry csMain` → SIGSEGV.
Verified isolation matrix matches the issue: no-cast variant passes, generic-access variant passes, all 3 targets crash, repro2 crashes.

## Mechanism — VERIFIED (IR dump + code read, not hypothesis)
1. **Producer**: `DeclLoweringVisitor::lowerWitnessEntryValue` (`source/slang/lower-to-ir/slang-lower-to-ir.cpp:11248`), `Flavor::declRef` branch :11256-11266 calls `emitDeclRef(witnessContext, satisfyingDeclRef, nullptr)` — the standing TODO at :11264 ("we need to know what type to plug in here"). For a generic-extension satisfying declRef (GenericAppDeclRef), `emitDeclRef` (:15732) reaches `emitSpecializeInst(type, ...)` at :15839 with type=null → `IRBuilder::emitSpecializeInst` (`source/slang/ir/slang-ir.cpp:4003-4022`) creates the `IRSpecialize` with **null fullType**. Only this site passes null; every sibling path passes a computed type (e.g. :2015-2018 `lowerType(getType(astBuilder, declRef))`).
2. **Fold**: prelinking `peepholeOptimize` folds the typed `lookupWitnessMethod` on the concrete `MyStruct:IMasked` table into the entry value verbatim, no type check/transfer (`source/slang/ir-passes/slang-ir-peephole.cpp:1576-1606`, replace at :1596-1598). The use loses the enum type.
3. **Crash**: `linkAndOptimizeIR` runs `lowerEnumType` at `source/slang/slang-emit.cpp:1609` — *before* `specializeModule` at :1684, which is the only pass that would have replaced the specialize with a typed value. `processEnumCast` (`source/slang/ir-passes/slang-ir-lower-enum-type.cpp:91-120`) → `builder->emitCast(type, value)` at :116 → `_getTypeStyleId(value->getDataType())` (`slang-ir.cpp:4531`) → `getTypeStyle(type->getOp())` at **slang-ir.cpp:4492** derefs the null IRType* → AV/SIGSEGV. (No-cast variant passes because `processInst`'s switch (:152-167) has no case for plain stores — no `emitCast`.)
4. **IR evidence** (`-dump-ir-before lowerEnumType`): entry point holds `let %31 : UInt = CastEnumToInt(specialize(%20, %MyStruct, %26, %27))` where every well-formed inst carries `: type` but this `specialize` does not; the base generic `%20` is declared `generic %20 : Enum(UInt)` — i.e. the correct result type was computable at the producer.

## Candidate approaches
### A: Type the witness entry value at the producer (RECOMMENDED)
- Where: `slang-lower-to-ir.cpp:11261` (`lowerWitnessEntryValue`).
- Delta: compute the substituted result type of `witness.getDeclRef()` and pass it to `emitDeclRef`, following the in-file precedent at :2015-2018 (`emitDeclRef(context, declRef, lowerType(context, getType(context->astBuilder, declRef)))`) and the FuncDeclBase precedent `_lowerFuncDeclBaseTypeInfo` (:4726) → `emitDeclRef(..., info.type)` (:11057-11059, :11480-11483). Dispatch on decl kind (VarDeclBase → `getType`; FuncDeclBase → existing func-type-info path); the generic-extension declRef is already fully substituted, so the substituted type is directly available.
- Tradeoffs: touches the one call site the TODO marks; must avoid recursion when lowering a type drags in a partially built witness table (DeepWiki notes this hazard for associated-type witnesses — mitigate by only computing for value/const/func requirements, or lazily).
- Risk: moderate; long-standing TODO suggests original author lacked an easy type source, but the :2015-2018 precedent shows the mechanism exists today.
### B: Transfer the type at the peephole fold
- Where: `slang-ir-peephole.cpp:1596-1598` — when the satisfying value has null type, `setFullType(lookupInst->getFullType())` (or refuse the fold).
- Delta: the fold already knows the required type (the lookup's).
- Tradeoffs: consumer-side patch of a producer defect (repo CLAUDE.md forbids downstream repair as the fix layer); the untyped specialize remains and can reach other consumers that skip the fold (specialize pass uses the entry at slang-ir-specialize.cpp:1375 too).
- Risk: low effort, but leaves the malformed shape in the IR.
### C: Guard in emitCast / processEnumCast (defer untyped casts past specializeModule)
- Where: `slang-ir.cpp:4525` or `slang-ir-lower-enum-type.cpp:116`.
- Delta: skip/bail when operand type is null; nothing later lowers the cast (lowerEnumType is not re-run after specializeModule) — would strand `CastEnumToInt` at emit (the E99999 stranding hazard already documented in shared-wiki: enum-lowering gate). Insufficient alone; repair-pass re-run is the anti-pattern.
- Risk: rejected as primary.

## Recommended path
**Approach A.** Mechanism: null-typed `IRSpecialize` born at `lowerWitnessEntryValue` (`slang-lower-to-ir.cpp:11261`, TODO), stripped into the use by peephole fold (`slang-ir-peephole.cpp:1597`), dereferenced by `emitCast` in `lowerEnumType` (`slang-ir.cpp:4492` via `slang-ir-lower-enum-type.cpp:116`) — **verified** by `-dump-ir-before lowerEnumType` showing the typeless `specialize` operand of `CastEnumToInt` on a crashing build, plus code reads of all three sites. Fix the producer so every witness-table entry value is born typed. Estimated ~30-80 changed lines — single PR, no stack. B is the fallback if the producer recursion hazard proves blocking; C is not viable.

## Sources
- Shared wiki: [type-flow/set-specialization page] "witness-table entries from lowerWitnessEntryValue have a null type" (known hazard, #13817/#13820 chain); [enum-cast lowering gate page] (E99999 stranding if lowerEnumType is skipped).
- DeepWiki Q1: type must be supplied at producer; substituted-type computation is feasible per-decl-kind; circularity hazard documented for associated-type witnesses.
- DeepWiki Q2: no pass between link and lowerEnumType repairs null-typed specializes; peephole fold performs no type check.
- Issue #15201 body (reporter's debug stack on 4c3000c47 matches our verified frames; local master line 4492 vs reported 4483 — same function `_getTypeStyleId`, minor line drift between revisions).
