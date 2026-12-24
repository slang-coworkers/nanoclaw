---
type: triage
title: "Triage: shader-slang/slang#15377 — Invalid SPIR-V for partial bool-vector swizzle store in storage buffer struct"
description: "buf[0].m.xy = bool2(true) on a struct with bool2 member emits OpAccessChain ptr<bool> into int-lowered storage — lowerBufferElementTypeToStorageType has no SwizzledStore case"
tags: [triage, spirv, bool, swizzle, storage-buffer, lower-buffer-element-type, spirv-val]
---

# Triage: shader-slang/slang#15377 — partial bool-vector swizzle store in a storage-buffer struct emits invalid SPIR-V.
Date: 2026-12-23 | bug | medium | P2 | IR (lower-buffer-element-type) → target-emit (SPIR-V) | Duplicate: no (related #13590, distinct gap)

## The bug
`buf[0].m.xy = bool2(true)` on `RWStructuredBuffer<A{bool2 m; uint n;}>` compiles without error but the emitted
SPIR-V fails `spirv-val`: "OpAccessChain result type 'OpTypeBool' does not match the type that results from indexing
into the base 'OpTypeInt'". Full-vector store (`buf[0].m = bool2(true)`) and single-component store
(`buf[0].m.x = true`) are both valid — only multi-element swizzle writes fail. Reporter: rcarty, Slang 2026.24.2,
Linux x64 (found with a random shader generator).

## Mechanism (verified via -dump-ir after lowerBufferElementTypeToStorageType, reproduced on master 1b2fae8b0)
- The pass `slang-ir-lower-buffer-element-type.cpp` lowers the struct's `bool2` member to storage `int2`, but has
  **no `kIROp_SwizzledStore` case**; its unrecognized-use fallback (:2117-2123) rewrites the store's destination to
  the raw `ptr<int2>` with no conversion, leaving `swizzledStore(Ptr(Vec(Int,2)), Vec(Bool,2), 0, 1)` — a
  type-inconsistent IR instruction.
- SPIR-V emit (`emitSwizzledStore`, `slang-emit-spirv.cpp:9129-9150`) derives per-element `ptr<bool>` access chains
  from the *source* element type → OpAccessChain type mismatch → spirv-val rejects.
- `.x` works only because the front end lowers single-element swizzles to plain `IRStore`
  (`slang-lower-to-ir.cpp:10652-10654`), which the pass already handles (:2048-2115 Store precedent).
- Not a duplicate of #13590 (`StructuredBuffer<bool2>` spirv-val failure — plain bool2 buffer, different gap),
  though both stem from bool-in-storage-buffer representation; worth a shared-root-cause glance at fix time.

## Candidate approaches
- **A (recommended):** handle `kIROp_SwizzledStore` in `materializeStorageToLogicalCastsImpl` — expand to
  per-element stores through element addresses using the existing `convertOriginalToLowered` /
  `applyDestinationDriven` machinery that already makes scalar/full stores correct. ~40-70 lines, one file + test.
  Producer-side fix; keeps emitSwizzledStore simple.
- **B:** push-cast-through in the defer path — analysis showed it converges on A.
- **C (rejected):** patch `emitSwizzledStore` to handle the type mismatch — consumer-side patching of
  type-inconsistent IR; violates repo's "fix the producer, keep emission simple" rule.

## State
Triaged 2026-12-23; reproduced on master with SLANG_RUN_SPIRV_VALIDATION=1; `reproduced` label + Type=Bug applied;
triage comment 8009047669 posted on the issue. **Parked awaiting maintainer fix request** (`bot-fix` label or `@nv-slang-bot fix`) —
no fixer handoff; event-driven park (fix_requested webhook fires the handoff).

## Sources
- Triager report on the canonical thread `gh-issue-shader-slang/slang-15377` (2026-12-23 21:12).
- Issue body: reproducer + spirv-val error inline; refs #13590.
