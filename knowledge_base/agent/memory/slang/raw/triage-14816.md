---
type: triage
---
# Triage: shader-slang/slang#14816 — SPIR-V: `-preserve-params` aborts on a ByteAddressBuffer passed as an unsized buffer
Date: 2026-12-02 | bug | medium | P2 | IR (byte-address legalize) | Duplicate: no (residual gap of #14045)

## What's broken
With `-preserve-params`, `ByteAddressBuffer` global → `__UnsizedByteAddressBuffer` param aborts SPIR-V
emit: `unimplemented: Unhandled global inst in spirv-emit: let %1 : _ = ByteAddressBuffer`.
Without the flag it compiles. GLSL target: no abort, but the buffer is declared twice at binding 0.

## Repro (VERIFIED on master 2026.13.1-50-g3649fb982, rebuilt slangc)
- `/workspace/agent/scratch/issue-14816/repro.slang` (verbatim from the issue)
- `slangc repro.slang -target spirv-asm -preserve-params` → abort (exact issue error)
- same without `-preserve-params` → exit 0
- `slangc repro.slang -target glsl -preserve-params -stage compute -entry computeMain` →
  two blocks at `binding = 0` (`StructuredBuffer_uint_t_1` + `_S1`)

## Codebase digest (file:line)
- `hlsl.meta.slang:163-176`: `__UnsizedByteAddressBuffer` + `__readNone __intrinsic_op(kIROp_SizedBufferToUnsizedBuffer)`
  conversion (added #14630). Passing the sized buffer materializes `sizedBufferToUnsizedBuffer(%g)`.
- `slang-ir-byte-address-legalize.cpp:1457-1473`: `getEquivalentStructuredBuffer` on a
  `SizedBufferToUnsizedBuffer` operand emits a NEW conversion over the equivalent StructuredBuffer
  param — but leaves the ORIGINAL conversion inst in place (dead, still using the BAB global).
- `slang-ir-byte-address-legalize.cpp:1593-1641`: `createEquivalentStructuredBufferParam` clones
  layout/binding onto the new StructuredBuffer param; old param recorded in
  `m_replacedByteAddressBufferParams` (:1638).
- Removal loop `:73-81`: `removeDeadElementAccesses` strips only dead `IRGetElement` users
  (:152-162); the dead `SizedBufferToUnsizedBuffer` user keeps `param->hasUses()` true →
  original BAB param survives alongside its same-binding clone.
- `-preserve-params` → `keepGlobalParamsAlive` (`slang-emit.cpp:1578`, `slang-ir-dce.cpp:617`):
  DCE can no longer reap the orphaned param. SPIR-V emit preserve-params loop
  (`slang-emit-spirv.cpp:12613`) forces `ensureInst(param)` → `ensureInst(dataType)` →
  `IRHLSLByteAddressBufferType` has no emit case → `SLANG_UNIMPLEMENTED_X` at `:3069-3073`
  (the dumped `let %1 = ByteAddressBuffer` is the type inst, detailed-mode dump).
- GLSL emitter (`slang-emit-glsl.cpp:418-474`) emits each surviving global as its own block →
  duplicate `binding = 0`. Root cause is the same orphaned param; one IR-side fix covers both.

## Candidate approaches
### A: dead-conversion cleanup in the removal loop (recommended)
- Where: `slang-ir-byte-address-legalize.cpp:73-81` (alongside `removeDeadElementAccesses`)
- Delta: also remove DEAD `kIROp_SizedBufferToUnsizedBuffer` users of a replaced param (readNone,
  side-effect-free — safe when use-count is 0), letting `!param->hasUses()` deallocate it.
- Tradeoffs: localized, mirrors #14045's existing dead-user-cleanup pattern; fixes SPIR-V abort AND
  GLSL double-binding at the true source (orphaned param). Only removes conversions that are
  already dead at pass end, so live views elsewhere are untouched.
- Risk: low — dead-only check mirrors `removeDeadElementAccesses`.
### B: replace uses of the original conversion at creation
- Where: `slang-ir-byte-address-legalize.cpp:1457-1473` — `replaceUsesWith(newInst)` after emitting
  the equivalent-view conversion.
- Delta: original conversion dies immediately, hasUses() goes false in the existing loop.
- Tradeoffs: touches the shared translation path (all targets); `!buffer` early-return path can't
  replace; builder insertion point differs from the original inst's location.
- Risk: medium (semantic re-pointing of any remaining users).
### C: relax `hasUses()` skip in `translateUnusedByteAddressBufferParams` (:113) — REJECTED
- Comment at :110-114 explicitly warns a use this pass doesn't translate would yield two params at
  one binding; cannot distinguish deliberate keeps from dead views.
### D: emit `HLSLByteAddressBufferType` in SPIR-V — REJECTED
- Violates repo philosophy: emitter has no BAB representation by design; legalization owns this.
  Also wouldn't fix the GLSL duplicate.

## Recommended path (solution brief)
- Hypothesis: legalization leaves a dead `sizedBufferToUnsizedBuffer(%g)` user on the replaced BAB
  global; removal loop never prunes it, so the param survives; `-preserve-params` DCE pin makes
  SPIR-V emit force-emit its untranslatable type (abort) and GLSL emit it alongside its
  same-binding clone (duplicate).
- Suspected files: `source/slang/ir-passes/slang-ir-byte-address-legalize.cpp:73-81,1457-1473,152-162`
- Repro: `slangc repro.slang -target spirv-asm -preserve-params` (repro.slang in issue; also run
  the GLSL variant to check single declaration per binding)
- Accept when: repro compiles to SPIR-V with `-preserve-params`; GLSL output has exactly one
  buffer block per binding; new regression test under `tests/language-feature/unsized-buffers/`
  with a SPIR-V `-preserve-params` row (existing `unused-conversion.slang` lacks that row);
  byte-address-buffer + unsized-buffer test dirs pass.
- Recommended: Approach A — dead `SizedBufferToUnsizedBuffer` cleanup beside
  `removeDeadElementAccesses` in the removal loop.

## Sources
- Local source read (verified file:line above) + live repro on rebuilt master slangc.
- Recall: /workspace/shared/wiki/concepts/slang-compiler-preserve-params-and-unused-globals.md
  (PR #14045, commit 2518a942d — unused-BAB gap fixed; this is the used-but-fully-translated
  residual); tracking issue #6947.
- DeepWiki: -preserve-params end-to-end flow (linker keep-alive cloning, DCE keepGlobalParamsAlive,
  SPIR-V preserve-params emit loop) — consistent with local trace.
