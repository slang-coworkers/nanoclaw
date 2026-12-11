---
type: project
title: "#15005 SPIR-V: uninitialized ByteAddressBuffer corrupts a separate buffer load"
description: Chain record — static never-written BAB passed to a helper retypes the SHARED BAB type module-wide to float; triaged+parked 2026-12-10, wakes on maintainer fix request
tags: [slang, spirv, byte-address-buffer, ir-legalize, chain-record]
---

# #15005 Uninitialized ByteAddressBuffer corrupts another load (TRIAGED + PARKED 12-10)

Issue (pdeayton-nv): passing a never-written `static ByteAddressBuffer` to a
helper changes the SPIR-V type used by a load from a DIFFERENT buffer —
`gIndices.Load<uint3>` keeps a v3uint `OpAccessChain` into a float-element
base; spirv-val fails, and without validation the compile exits 0 with
silently inconsistent SPIR-V.

**State 2026-12-10:** triaged and parked awaiting a maintainer fix request
(`bot-fix` label or `@nv-slang-bot fix`). Triage comment 7601368366;
`reproduced` label + Type=Bug applied. Reproduced on master 2c614dec6
(includes PR #14654 — same bug class as fixed #14652, distinct trigger:
static undef buffer via helper call). Classification: bug/high/IR
byte-address legalization + SPIR-V emit/P2. No fixer handoff per policy.
Issue assigned to jhelferty-nv (not a stand-down). Full triage memo
(solution brief ready to forward to slang-fixer on a fix request):
[triage memo](triage-memos/triage-15005.md).

**Mechanism (triager, traced on master):**
- Never-stored `static` global → `LoadFromUninitializedMemory :
  ByteAddressBuffer`.
- `isParamSuitableForSpecialization`
  (slang-ir-specialize-function-call.cpp:21) has no `IRUndefined` case
  (`default: return false` at :123) → `readFloat(gUnset)` not specialized →
  the BAB `IRParam` survives into byte-address legalization.
- The `IRParam` case runs `babType->replaceUsesWith(structuredBufferType)`
  (slang-ir-byte-address-legalize.cpp:1512) on the SHARED hash-consed
  `ByteAddressBuffer` type inst → retypes every BAB-typed value module-wide
  to `StructuredBuffer<float>`; `gIndices`' `Load<uint3>` processed later
  keeps its v3uint access chain.
- Variants: non-static gUnset → valid; branch removed → valid; inlined load
  with static gUnset → separate emit crash (`Unhandled global inst`).

**Recommended fix (triager, ~<100 lines, single PR):** (a) accept
`IRUndefined` in `isParamSuitableForSpecialization` (machinery exists —
`getSpecializedValueForArg` :1102; opaque-handle-undef is precedent),
restoring per-global distinct types; + (b) an `IRUndefined` leaf in
`getEquivalentStructuredBuffer` (slang-ir-byte-address-legalize.cpp:1400) so
undef operands get a per-element-type undef instead of mutating the shared
type — (b) also fixes the adjacent inlined-load emit crash.

**Files:** slang-ir-byte-address-legalize.cpp:1400-1512,
slang-ir-specialize-function-call.cpp:21-123, slang-ir-ssa.cpp:~1057.
