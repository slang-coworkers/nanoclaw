---
type: triage
title: "Triage: slang#15079 — sized-to-unsized buffer views inhibit struct-load specialization at -O0"
---

# Triage: shader-slang/slang#15079 — Sized-to-unsized buffer views inhibit struct-load specialization at -O0
Date: 2026-12-12 | enhancement (missed specialization; output is functionally correct) | low | P3 | IR (specialization passes)

## What's broken / being requested
Passing `StructuredBuffer<Element>` to a `__UnsizedStructuredBuffer<Element>` parameter, then
passing `buffer[i]` by value to a callee that reads 2 components, materializes the whole struct
(`OpLoad %Element_std430` + `OpCopyLogical` + function-local temp) at -O0. With a sized
`StructuredBuffer<Element>` parameter the load is deferred into the callee (specialized
`readFields(buffer, i)` loads only the used fields). Reporter: pdeayton-nv, v2026.24, Windows x64,
compiler-output comparison (no runtime perf measured).

## Repro
```sh
slangc repro.slang -target spirv-asm -O0   # issue body; saved at /workspace/agent/.scratch/15079/repro.slang
```
CONFIRMED on freshly rebuilt master 2fe4b3bdc (Release slangc): unsized → 1x OpCopyLogical +
`OpLoad %Element_std430`; sized → 0x OpCopyLogical, `%44 = OpFunctionCall %float %readFields %i`
(load deferred; call takes just the index). No labels pre-set; Type blank; no human triage.
NOT a regression (no "used to work" indicator; SizedBufferToUnsizedBuffer view dates to the
unsized-buffer feature).

## Codebase digest (file:line pointers)
- `__UnsizedStructuredBuffer` + view ctor: source/slang/hlsl.meta.slang:6689-6765 —
  `__implicit_conversion __init(StructuredBuffer<T,L>)` lowers to
  `kIROp_SizedBufferToUnsizedBuffer` (:6701-6705); element subscript is the SAME
  `kIROp_StructuredBufferLoad` for sized and unsized (:6757-6764).
- Specialization condition: `FuncBufferLoadSpecializationCondition::doesParamWantSpecialization`,
  source/slang/ir-passes/slang-ir-specialize-buffer-load-arg.cpp:41-137 — access-chain walk
  (:59-119) handles GetElement / StructuredBufferLoad / ByteAddressBufferLoad(reject) /
  FieldExtract / GetElementPtr / RWStructuredBufferGetElementPtr / FieldAddress / Load, but has
  NO case for `kIROp_SizedBufferToUnsizedBuffer` → walk breaks at the conversion inst (:116-119);
  root check (:128-136) then rejects it (not IRGlobalParam; `HLSLUnsizedStructuredBufferType`
  is not a user-ptr type per isUserPointerType slang-ir-util.cpp:216-222) → no specialization.
- Generic framework DOES handle the conversion: eligibility walk
  slang-ir-specialize-function-call.cpp:88-111 (`case kIROp_SizedBufferToUnsizedBuffer` :100)
  and view reconstruction in the specialized callee (:1043-1066). So only the condition pass
  is missing the case — the machinery downstream is ready.
- Why the whole-struct temp appears once specialization is skipped:
  `lowerBufferElementTypeToStorageType` materializes the by-value struct arg (temp + CopyLogical,
  slang-ir-lower-buffer-element-type.cpp:1385-1479, emitCopyLogical :1433-1448).
- Pass scheduling: both passes run unconditionally in linkAndOptimizeIR (slang-emit.cpp:2322
  specializeFuncsForBufferLoadArgs, :2325 deferBufferLoad; +2nd SPIR-V-direct run :2883) — NOT
  gated on -O level; -O0 only skips simplifyIR/DCE (slang-ir-ssa-simplification.cpp:19-34).
- -O1 masking (verified): default-opt unsized repro has 0 OpCopyLogical — inlining + in-function
  deferBufferLoad clean it up. HYPOTHESIS: the pass-coverage gap still bites at -O1+ whenever the
  callee is not inlined (noinline, recursive, too large).

## Candidate approaches
### Approach A: teach the condition walk the conversion (RECOMMENDED)
- Where: slang-ir-specialize-buffer-load-arg.cpp:91-94 (add an else-if arm)
- Delta: `else if (auto argView = as<IRSizedBufferToUnsizedBuffer>(a)) { a = argView->getOperand(0); continue; }`
  — walk proceeds to the IRGlobalParam root; framework reconstructs the view in the callee
  (already supported, specialize-function-call.cpp:1043-1066). Memory-safety: a view creation is
  not a load, so no isMemoryLocationUnmodifiedBetweenLoadAndUser concern beyond existing checks.
- Tradeoffs: ~3-6 lines, single file, mirrors the framework's own :100 case. Blast radius tiny.
- Risk: low — the framework already round-trips the conversion; worst case = specialization fires
  where reconstruction fails, which the framework guards.
### Approach B: fix at specializeResourceParameters
- Where: slang-ir-specialize-resources.cpp:119-208
- Delta: prevent specializing the unsized-buffer param to the global, so the conversion stays at
  the call boundary... but that is what happens today and it's the failing shape; actually B would
  mean NOT creating the view in the callee — larger semantic change, loses the working sized case.
- Risk: medium, touches the working path. Rejected.
### Approach C: rely on inlining
- Non-fix: -O1 inlining masks the simple case; no guarantee for noinline/large/recursive callees,
  and -O0 users get nothing. Rejected.

## Recommended path
Approach A. Size ~3-6 changed lines (one file) + a `-O0` SPIR-V regression test
(tests/language-feature/unsized-buffers/ or tests/bugs/gh-15079-*.slang) asserting no
OpCopyLogical and that the callee receives buffer+index. Well under 100 lines — single PR.

## Sources
- Local checkout master 2fe4b3bdc; verified repro (unsized vs sized) after `cmake --build --preset release --target slangc`.
- Two explore subagents (specialization pass trace; unsized-buffer conversion trace) — concordant.
- DeepWiki: shared specialization machinery recognizes kIROp_SizedBufferToUnsizedBuffer; the
  buffer-load-arg trace loop does not (https://deepwiki.com/search/2051672f-787b-43c7-9503-7a2c30ac2505).
- Shared wiki: buffer-element whole-struct copies + specializeFuncsForBufferLoadArgs narrowing
  (concepts/slang-backends-f0909b0-spirv-varyings-pointers-waveops.md); CopyLogical lowering-config
  pair (concepts/slang-backends-f0909b0-spirv-legalization-crashes.md).
- Duplicate search ("unsized buffer view specialization", "defer buffer load unsized"): none.
- Related, not dupes: #13012 (deferBufferLoad cache), #12698 (sized/unsized ptr strides), #13379 (CopyLogical configs).
