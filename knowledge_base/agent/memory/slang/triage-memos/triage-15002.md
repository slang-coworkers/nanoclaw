---
type: triage
---

# Triage: shader-slang/slang#15002 — SPIR-V reports E56004 for element-by-element assignment to a local texture array
Date: 2026-12-10 | bug | medium | P2 | IR (SSA construction / redundancy removal)

## What's broken
`Texture2D<float> t[2]; t[0]=texA; t[1]=texB;` then constant-index reads → E56004 "opaque type in local variable is not supported for Khronos targets" on SPIR-V/GLSL/WGSL. HLSL and Metal compile. The initializer-list form `= {texA, texB}` compiles on all targets. Reproduced on master 2c614dec6 (repro at /workspace/agent/scratch/15002/repro.slang; `slangc repro.slang -target spirv-asm`).

## Root cause (verified by IR dumps + code reading)
1. `var %t : Ptr(Array(Texture2D,2))` with element stores is NEVER SSA-promoted: `isPromotableVar` (source/slang/ir-passes/slang-ir-ssa.cpp:497) requires GEP uses to satisfy `allUsesLeadToLoads` (:130), which returns false on a Store user (:137-138). Partial stores through access chains are explicitly "not yet implemented... best if combined with scalarization" (:522-529). The init-list form is a single FULL store (`store(%t, makeArray(texA,texB))`, slang-lower-to-ir.cpp:12015-12020), which IS promotable, so it folds via peephole `getElement(makeArray,const)` (slang-ir-peephole.cpp:957-970) and the var dies.
2. The only fold that fires is `tryRemoveRedundantLoad` (slang-ir-redundancy-removal.cpp:700-741, called from deferBufferLoad's removeRedundancyInFunc, slang-ir-defer-buffer-load.cpp:345): a same-block backward scan that breaks at any inst where `canInstHaveSideEffectAtAddress` (slang-ir-util.cpp) is true. On SPIR-V the first SampleLevel is an `IRSPIRVAsm` inst → default case (:1867-1871) `mightHaveSideEffects()` blocks the scan → t[1] load not forwarded. On GLSL the sampler is a plain `call` and the Call escape (:1797-1806, caller-exclusive root) lets BOTH loads forward.
3. Forwarding is NOT sufficient: nothing deletes the now-load-less stores (`tryRemoveRedundantStore` doesn't cover this) and `checkUnsupportedInst` (slang-ir-check-unsupported-inst.cpp:526-545) visits EVERY `kIROp_Var` with no liveness check → on GLSL the fully dead var+stores still hit E56004 (verified in IR dump: calls use texA/texB directly yet var survives to pass 088).

## Candidate approaches
### Approach A: promote constant-index partial stores in constructSSA (RECOMMENDED)
- Where: source/slang/ir-passes/slang-ir-ssa.cpp:497 (`isPromotableVar`) + store rewriting; reuse the store-through-access-chain → `updateElement` pattern from slang-ir-addr-inst-elimination.cpp:41-66 (`storeValue`/`emitUpdateElement`, currently only used by autodiff-fwd at slang-ir-autodiff-fwd.cpp:2457).
- Behaviour delta: `store(gep(%t,k), v)` at constant k rewrites to `store(%t, updateElement(load(%t), k, v))` → var becomes promotable → peephole folds reads to texA/texB on ALL targets; no var reaches checkUnsupportedInst. Restrict to constant indices; dynamic-index chains stay unpromotable as today.
- Tradeoffs: producer-side class fix the code comment already anticipates; semantically neutral for non-opaque types; touches central SSA construction so a full slang-test run is required.
- Risk: medium — additive promotion path, rejection fallback unchanged.
- Size: ~60-120 lines + test.

### Approach B: aliasing escape for SPIRVAsm on non-escaped locals + dead-store elim
- Where: slang-ir-util.cpp:1867-1871 (default case of canInstHaveSideEffectAtAddress; mirror the Call escape at :1797-1806) PLUS a dead-store-to-loadless-local cleanup.
- Why not primary: INSUFFICIENT alone — GLSL already forwards both loads and still fails on the dead var (finding 3). Needs two consumer-side changes and only covers same-block straight-line code.

### Approach C: skip load-less vars in checkUnsupportedInst
- Consumer-side band-aid; the dead var would reach the SPIR-V emitter (function-local OpVariable of image type is invalid SPIR-V), so the emitter would also have to skip it. Rejected per repo methodology (fix the producer).

## Recommended path
Approach A.
- Hypothesis: promoting constant-index partial stores via updateElement makes the var fully SSA, folding all reads and eliminating the var before checkUnsupportedInst — fixes SPIR-V/GLSL/WGSL at once.
- Suspected files: source/slang/ir-passes/slang-ir-ssa.cpp:497,582-583,130-138 (guard + rewrite); pattern source slang-ir-addr-inst-elimination.cpp:41-66.
- Repro: `slangc repro.slang -target spirv-asm` (also `-target glsl`, `-target wgsl`) — repro file body in issue #15002.
- Accept when: repro compiles to valid SPIR-V/GLSL/WGSL (SLANG_RUN_SPIRV_VALIDATION=1 clean), init-list form still compiles, new regression test under tests/ passes, full slang-test suite green.
- Size: ~60-120 changed lines + test — single PR, no stack.
- Alternatives/risks: above.

## Duplicates / related
Not a dup. Same E56004 family but distinct mechanism (straight-line element assignment, no control flow): #13685/#13700 (all-undef phi), #14214 (constant ?: across calls/structs), #14102 (?: selection), #10526/#13248 (dynamic resource selection — genuinely unsupported). In-flight draft PR #14358 (for #14101, sink branches to uses) targets control-flow shapes, not this one.

## Sources
- IR dumps: /workspace/agent/scratch/15002/dump.txt (+init/-glsl variants), passes 052-055 and 084-088 decisive.
- DeepWiki: constructSSA promotability / partial stores "not yet implemented"; canInstHaveSideEffectAtAddress default-case conservatism for SPIRVAsm confirmed.
- Shared wiki concepts: slang-compiler-ir-phis-and-global-value-placement.md, slang-backends-spirv-emit-and-legalization-defects.md.
