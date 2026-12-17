---
type: triage
title: "Triage #15229 — Metal pointer pass rebuilds physical ParameterBlock unnecessarily"
description: Verified triage of shader-slang/slang#15229: discovery/leaf rule mismatch in MetalPointerBufferElementTypeLoweringPolicy clones all-identity structs.
tags: [slang, metal, parameter-block, ir-lowering, triage]
---
# Triage: shader-slang/slang#15229 — Metal: preserve physical parameter block types when pointer fields need no conversion
Date: 2026-12-16 | Category: bug (IR-hygiene; borders enhancement — compiles fine, unnecessary type rebuild) | Severity: low | Priority: P3 | Component: IR (Metal pointer policy in lowerBufferElementTypeToStorageType)

## What's broken
The 3rd Metal invocation of `lowerBufferElementTypeToStorageType` (`MetalPointerBufferElementTypeLoweringPolicy`) rebuilds an already-`[PhysicalType]` ParameterBlock element struct even when every field lowers to identity. For `ParameterBlock<Params>` with `Params { uint* data; }`, the input already has physical `Params_default`; the pass creates `Params_default_default`, emits `packStorage`/`unpackStorage`, and switches the entry point — with the pointer field representation unchanged. Deferred from #11331 review (r3337936106). Compiles successfully; cost is compile-time IR churn + cosmetic MSL artifact + latent identity hazard (rebuilding changes identity of nested structs whose addresses other IR values hold). NOTE: the code TODO claims helpers are "eliminated by simplifyNonSSAIR", but the doubled name reaches emitted MSL (`struct Params_default_default_0 { uint device* data_0; }`) — churn is user-visible.

## Repro (VERIFIED on top-of-tree)
`slangc repro.slang -target metal -entry computeMain -validate-ir -dump-ir-before lowerBufferElementTypeToStorageType -dump-ir-after lowerBufferElementTypeToStorageType -o repro.metal`
- Fresh rebuild (`cmake --build --preset release --target slangc`) at HEAD dc047df10. Caveat: `slangc -v` prints configure-time `2026.13.1-50-g3649fb982` — the embedded version string is a CONFIGURE-time artifact (ancestor commit), not a build-freshness signal; binary mtime (2026-12-16 04:02) > all source mtimes.
- BEFORE: `[nameHint("Params_default")] [PhysicalType] struct %Paramsx5Fdefault { field(%data, Ptr(UInt, 0, 4294967297, DefaultLayout)) }`. AFTER: `Params_default_default` struct with IDENTICAL field, `func %unpackStorage`, `func %packStorage`, `param %params : ParameterBlock(%Paramsx5Fdefaultx5Fdefault)`. exit 0.
- Bonus (cascade): a nested NON-pointer struct `Inner { uint count; }` is also doubly rebuilt (`Inner_default` → `Inner_default_default`, identical fields) — the churn is not pointer-field-specific once discovery fires.

## Codebase digest (verified by direct read at dc047df10; line numbers match the issue's links)
- Metal runs the pass 3x (source/slang/slang-emit.cpp:3079-3103); 3rd uses the policy at slang-ir-lower-buffer-element-type.cpp:3518.
- **Discovery:** `needsElementLowering` (:3546-3566) returns true for ANY `IRPtrType` (recursing arrays/structs) — no address-space awareness. `processModule` (:1821) uses it as the only pre-filter; :1840-1842 re-processes `[PhysicalType]` structs because `shouldSkipPhysicalTypes()` returns false (:3575).
- **Leaf:** `lowerLeafLogicalType` (:3577-3628) lowers a pointer to `UIntPtr` only if `config.addressSpace == StorageBuffer` (:3595) or the pointee is itself a pointer (:3604). ParameterBlock/ConstantBuffer map to `AddressSpace::Uniform` (`getTypeLoweringConfigForBuffer` :2665-2673) → single-level `uint*` is identity (:3624-3627). THIS is the rule mismatch.
- **Rebuild gate:** `getLoweredTypeInfoImpl` struct branch (:793-826) computes `isTrivial` but :801-803 ORs in `config.layoutRuleName != Natural`; ParameterBlock on Metal uses the `MetalParameterBlock` rule (:2506-2511) → `isTrivial=false` even when all field lowerings are identity → :817 unconditionally creates a new struct + pack/unpack helpers; name suffix (:820-825, `getLayoutName` :443) stacks → `Params_default_default`.
- The file's own TODO (:3532-3545) documents exactly this and states the fix "requires needsElementLowering to be address-space-aware (shared base-class signature change)".
- Existing tests (all reference #10841): tests/metal/pointer-in-buffer-mixed.slang (single+multi-level in one ParameterBlock), tests/metal/pointer-in-paramblock-multilevel.slang (multi-level must lower), tests/metal/pointer-in-storage-buffer-single-level.slang (storage single-level MUST lower). NO existing test covers the #15229 shape (ParameterBlock whose only pointer field is single-level).

## Candidate approaches
### Approach A: address-space-aware discovery (RECOMMENDED — issue's direction, file's own TODO)
- Where: base virtual `needsElementLowering` (:369) + Metal pointer override (:3546) + `processModule` call site (:1821; `getTypeLoweringConfigForBuffer` currently computed later at ~:1840 — hoist above the filter).
- Behaviour delta: discovery applies the same rule as `lowerLeafLogicalType` — single-level `T*` under Uniform (ParameterBlock/ConstantBuffer) not discovered → the framework's existing identity skip (:1848-1850, isTrivial path :808-816) keeps `Params_default` untouched. `T**`+ always discovered; ALL pointers under StorageBuffer still discovered. Default base implementation ignores the config → other policies (Default :3145 delegates to base) unchanged.
- Tradeoffs: base-class signature change (thread `TypeLoweringConfig` or the bufferType); recursion must carry the per-buffer config.
- Risk: must not regress storage-buffer single-level lowering — guarded by tests/metal/pointer-in-storage-buffer-single-level.slang.
- Size: ~40-80 changed lines + new test → single PR.
### Approach B: identity-aware struct clone gate
- Where: `getLoweredTypeInfoImpl` :801-803 — don't force `isTrivial=false` for non-Natural layout when all field lowerings are identity.
- Behaviour delta: all policies/targets stop cloning structs whose fields all lower to identity.
- Tradeoffs: no signature change, but modifies shared framework semantics for every target; the non-Natural gate is load-bearing for policies where layout alone implies structural change (`shouldAlwaysCreateLoweredStorageTypeForCompositeTypes` at :808 encodes that intent separately).
- Risk: higher than A — silent cross-target behavior change in a shared lowering path.
### Approach C: post-pass dedup/re-map of structurally identical lowered types
- Downstream repair of a shape the producer shouldn't have made — violates fix-the-producer. Rejected.

## Recommended path
**Approach A.** Mechanism: pointer discovery over-approximation (:3546, any IRPtrType) + unconditional non-Natural clone (:801-817) rebuilds a physical struct whose leaf conversions are all identity — verified by the repro's `-dump-ir-before/after` pair (`Params_default` → `Params_default_default` with byte-identical fields, plus pack/unpack + entry-point switch). Fix at the discovery layer so it agrees with the leaf rule; the framework's identity skip then preserves the type.
- Suspected files: source/slang/ir-passes/slang-ir-lower-buffer-element-type.cpp (:369, :1821, :1840, :3546-3566, :3577-3628); tests/metal/ (new test for the #15229 shape).
- Repro command: above.
- Acceptance criteria: (1) repro's BEFORE/AFTER pair shows `Params_default` preserved — no `_default_default`, no `packStorage`/`unpackStorage`, entry-point param type unchanged; (2) tests/metal/pointer-in-storage-buffer-single-level.slang unchanged (still lowers); (3) pointer-in-paramblock-multilevel.slang unchanged; (4) pointer-in-buffer-mixed.slang unchanged; (5) new regression test added.

## Classification
Category bug / Severity low / Component IR (Metal pointer policy) / Priority P3 / Duplicate: no (gh search empty; #11331-review origin, #10841 is the pointer-work parent, neither is a dup).

## Sources
- Repro run on fresh build (see Repro section) — experiment-verified mechanism.
- DeepWiki Q&A: discovery is a conservative over-approximation; non-Natural layout forces struct clone independent of field identity — matches the local read.
- Shared wiki: concepts/slang-backends-metal-buffer-lowering-and-layout-rules.md; learnings/1791092001213 (layout-rule NAME as lowering selector — the `_default` suffix mechanism).
