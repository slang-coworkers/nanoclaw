---
type: triage
---

# Triage: shader-slang/slang#15050 — Internal error (slang-intrinsic-expand.cpp argIndex assert) when an empty struct is passed to ReportHit on HLSL/DXIL

Date: 2026-12-11 | bug | high | P2 | IR (ray-tracing legalize) / target-emit HLSL-DXIL

## What's broken
`ReportHit(tHit, hitKind, attrs)` with an empty `Attrs` struct aborts HLSL/DXIL codegen:
`slang-intrinsic-expand.cpp(376): (0 <= argIndex) && (argIndex < m_argCount)` (E99997). SPIR-V OK. Non-empty struct OK.

## Repro (CONFIRMED on master ebe6eec94, fresh Debug slangc, 2026-12-11)
```slang
struct Attributes {};
[shader("intersection")]
void intersect() { Attributes a = {}; ReportHit(1.0, 0, a); }
```
`slangc repro.slang -target hlsl -profile lib_6_3 -entry intersect -stage intersection -o out.hlsl`
→ exact assert from the issue (line 376). SPIR-V exit 0. DXIL untestable here (no dxc in container) but shares the HLSL intrinsic-expand path.
Repro file: /workspace/agent/scratch/15050/repro.slang

## Root cause (confirmed)
1. HLSL arm of ReportHit: `__intrinsic_asm "ReportHit($0, $1, $2)"` — hlsl.meta.slang:21654-21655 (decl 21644-21665). SPIR-V arm stores attrs to a `__vulkanHitAttributes` global and only uses $0/$1 → survives.
2. `legalizeD3DCall` ReportHit case (source/slang/ir-passes/slang-ir-ray-tracing-legalize.cpp:437-452): `needsForcedStructWrapper` (:89-91) is `!as<IRStructType> && !isEmptyType` → false for empty struct → early return, NO dummy substitution (CallShader arm :420-435 does substitute via `createDummyPayloadArgument` + `replaceNativeCallArgumentAndUpdateSignature`).
3. `legalizeResourceTypes` → `legalizeCall` (slang-ir-legalize-types.cpp:485-493): empty struct → `LegalType::none` (slang-legalize-types.cpp:539-545) → `LegalCallBuilder::addArg` silently drops it (:232-233). 3-arg call becomes 2-arg.
4. HLSL emit: `_emitSpecial` digit case (slang-intrinsic-expand.cpp:356-380) parses `$2` → argIndex=2 >= m_argCount=2 → SLANG_RELEASE_ASSERT :376.

## Candidate approaches
### Approach A: empty-attr dummy substitution in legalizeD3DCall ReportHit arm (RECOMMENDED)
- Where: slang-ir-ray-tracing-legalize.cpp:437-452; add `isEmptyType(attrType)` branch before the early return, mirroring CallShader :420-435: `replaceNativeCallArgumentAndUpdateSignature(call, 2, createDummyPayloadArgument(call, /*isRayPayload*/false))`.
- Behaviour delta: D3D targets pass a dummy one-uint struct as attributes; identical to the documented dummy-field workaround (slang-rhi) and the CallShader/TraceRay fixes (#12723, #13256).
- Tradeoffs: reuses proven helpers; ~15-30 lines + test; no meta.slang/ABI change. Risk: low, D3D-path only. Fixer should also sanity-check CUDA (`ReportHitOptix`, hlsl.meta.slang:21672-21684; flatten path slang-ir-legalize-varying-params.cpp:1137) for the same hole.
### Approach B: bounds-guard in intrinsic-expand digit case (skip missing $N)
- Consumer-side band-aid; masks the dropped-arg mismatch. Rejected (unprincipled).
### Approach C: keep placeholder slots for `none` args in LegalCallBuilder
- Broad blast radius across all intrinsics/arg numbering. Rejected.

## Recommended path (solution brief)
- Hypothesis: ReportHit's D3D legalization omits the empty-struct dummy substitution that CallShader/TraceRay got; type legalization then drops the attr arg and HLSL `$2` expansion asserts.
- Files: source/slang/ir-passes/slang-ir-ray-tracing-legalize.cpp:437-452 (fix), :420-435 (pattern), hlsl.meta.slang:21644-21665 (decl).
- Repro: `slangc repro.slang -target hlsl -profile lib_6_3 -entry intersect -stage intersection` (repro above).
- Accept when: repro compiles to HLSL (and DXIL with dxc); SPIR-V unchanged; new test tests/vkray/report-hit-empty-attributes.slang; existing tests/vkray/* pass.
- Size: ~15-30 changed lines + test. Single PR, no stack.

## Sources
- DeepWiki: legalizeD3DCall dispatch (CallShader gets dummy, ReportHit doesn't); intrinsic-expand $N has no re-pad/re-number after LegalCallBuilder drops `none` args.
- Prior fixes: PR #12723 (9e4788bf7, hlsl-legalize), PR #13256 (1519fd944, moved to slang-ir-ray-tracing-legalize.cpp).
- Related: #8837 (brace-init ReportHit, different error), #12718/#12731/#13106 (CallShader family), #13654/#12529 (same assert, different causes — not duplicates).
- Shared learnings: /workspace/shared/wiki/concepts/slang-backends-optix-raytracing.md (legalizeD3DCall empty-payload coverage), slang-intrinsic-expand two-marker-families learning.
