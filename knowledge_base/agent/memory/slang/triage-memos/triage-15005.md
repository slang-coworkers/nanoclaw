---
type: triage
---
# Triage: shader-slang/slang#15005 — SPIR-V: passing an uninitialized `ByteAddressBuffer` corrupts a separate buffer load
Date: 2026-12-10 | bug | high | P2 | IR (byte-address legalization) / target-emit SPIR-V

## What's broken
A never-written `static ByteAddressBuffer` passed to a helper makes the SPIR-V
element type of a SEPARATE bound `ByteAddressBuffer` wrong: both buffers share one
deduplicated `%StructuredBuffer = OpTypeStruct %_runtimearr_float`, while
`gIndices.Load<uint3>` keeps an `OpAccessChain %_ptr_StorageBuffer_v3uint` into the
float-element base → spirv-val: "OpAccessChain result type <id> '%v3uint' does not
match the type that results from indexing into the base '%float'".
Validation disabled: exits 0 with silently inconsistent SPIR-V.

## Repro
Reproduced on top-of-tree 2c614dec6 (2026-12-10), which INCLUDES PR #14654.
`/workspace/agent/repro-15005.slang` (issue body verbatim);
`SLANG_RUN_SPIRV_VALIDATION=1 slangc repro-15005.slang -target spirv-asm -o /dev/null`
→ exit 2, validation error above. Compiler also warns E41017 (use of uninitialized
global 'gUnset') — diagnose-only, compile continues.
Variants: (a) branch removed → valid; (b) NON-static gUnset → valid, two DISTINCT
struct types (v3uint vs float); (c) static gUnset + load inlined in main (no helper)
→ exit 3 crash: "unimplemented: Unhandled global inst in spirv-emit:
let %1 : _ = ByteAddressBuffer" (distinct symptom, same neighborhood).

## Codebase digest (verified file:line)
- BAB element-type legalization: `source/slang/ir-passes/slang-ir-byte-address-legalize.cpp`
  (NOT lower-buffer-element-type.cpp — BAB isn't IRHLSLStructuredBufferTypeBase).
- `getEquivalentStructuredBuffer` :1400 — returns buffer as-is when its type is
  already a structured buffer (:1407-1408); global-param path follows.
- IRParam case :1512 — `babType->replaceUsesWith(structuredBufferType)` retypes the
  SHARED hash-consed `ByteAddressBuffer` type inst module-wide (getType dedup,
  slang-ir.cpp:2960) → gIndices and the gUnset undef both become
  `StructuredBuffer<float>`.
- Specialization hole: `isParamSuitableForSpecialization`
  (slang-ir-specialize-function-call.cpp:21) has no `IRUndefined` case →
  `default: return false` (:123), so `readFloat(gUnset-undef)` is NOT specialized
  and the `ByteAddressBuffer` param survives into byte-address legalization.
  `getSpecializedValueForArg` already handles IRUndefined (:1102-1115) — precedent:
  `UndefinedOpaqueHandleArgSpecializationCondition` (image/sampler/AS only).
- Undef provenance: legalize-resource-globals → per-entry-point local → SSA read of
  never-stored local = `LoadFromUninitializedMemory : ByteAddressBuffer`
  (slang-ir-ssa.cpp ~1057); E41017 from slang-ir-use-uninitialized-values.cpp:1714;
  SPIR-V emit maps it to `OpUndef` (slang-emit-spirv.cpp:5661).

## Candidate approaches
### Approach A: accept IRUndefined in call specialization (recommended, with B)
  - Where: slang-ir-specialize-function-call.cpp:21 (base leaf next to IRGlobalParam),
    or a ResourceParameterSpecializationCondition override.
  - Behaviour delta: `readFloat(gUnset-undef)` gets specialized; per-callee element
    types as in the non-static variant (b); param-case retype never fires on undef.
  - Tradeoffs: small, targeted; specializing an undef arg is semantics-safe (any
    access through it is UB). Doesn't by itself guard the shared-type retype.
  - Risk: more specialization churn; other undef args may now specialize (good).
### Approach B: IRUndefined case in getEquivalentStructuredBuffer
  - Where: slang-ir-byte-address-legalize.cpp after :1408.
  - Behaviour delta: per-element-type undef (`emitLoadFromUninitializedMemory` of the
    equivalent structured-buffer type) instead of mutating the shared type; also fixes
    variant (c)'s emit crash (today: bail at :1522 → unhandled global inst).
  - Tradeoffs: root-cause guard for undef-shaped operands; alone it leaves the
    unspecialized-param retype able to hit OTHER shared-type shapes.
  - Risk: low; new leaf on an existing pattern-match.
### Approach C: key the retype per-usage instead of replaceUsesWith on the shared type
  - Larger rework of the pass; ruled out as oversized for this trigger.

## Recommended path
A + B together (each ~15-30 lines + tests; total <100 → single PR, no stack).
- A restores per-global distinct types (the non-static behaviour); B removes the
  shared-type mutation for undef operands and the related emit crash.
- Suspected files: source/slang/ir-passes/slang-ir-specialize-function-call.cpp:21,
  source/slang/ir-passes/slang-ir-byte-address-legalize.cpp:1400-1512.
- Repro command: `SLANG_RUN_SPIRV_VALIDATION=1 slangc repro.slang -target spirv-asm -o /dev/null`.
- Acceptance: repro emits SPIR-V that passes spirv-val; gIndices access chain result
  type matches its buffer element type; variant (c) no longer crashes;
  `slang-test tests/` byte-address / compute buffer suites green; new regression
  test under tests/ (SIMPLE + spirv validation).

## Sources
- DeepWiki: not queried (local trace was conclusive; sibling bug PR #14654 diff read).
- #14652 (CLOSED, fixed by PR #14654, commit 41541c017, in HEAD) — same bug class:
  cross-function BAB element-type confusion via unspecialized descriptor-heap arg.
- #13948 — different bug (structType assert, task shader); PR #13951 open.
- Adjacent open: #14816 (-preserve-params abort on unsized BAB), #13022 (descriptor-heap
  ConstantBuffer invalid SPIR-V), #13443 (OpAccessChain + DebugLocalVariable -g2).
- Duplicate of open issue: NO.
- Human triage on #15005: none (0 labels, 0 comments, no Type; assigned jhelferty-nv;
  author pdeayton-nv, MEMBER).
