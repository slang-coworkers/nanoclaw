---
type: triage
---

# Triage: shader-slang/slang#15051 — HitObject.GetRayDesc has no native DXR 1.3 implementation on HLSL (E41011 "__target_switch has no compatible target")
Date: 2026-12-11 | bug | severity medium | P2 | target-emit (HLSL) / stdlib | duplicate: no (related #14988, #15048, #11997)

## What's broken
`HitObject.GetRayDesc()` compiles on HLSL/DXIL only via NVAPI (`case hlsl_nvapi:`). On SM 6.9/6.10 with `-capability ser_hlsl_native` (native DXR 1.3 `dx::HitObject`) it fails with E41011 at hlsl.meta.slang:25720, preceded by a misleading E41012 claiming an upgrade to `hlsl_nvapi + ser_hlsl_native`. Unlike #14988, passing `-capability ser_hlsl_native` does NOT fix it (the target-switch has no hlsl-family case other than hlsl_nvapi, and nothing implies hlsl_nvapi). DXR 1.3 has no GetRayDesc, but all 4 accessors needed to rebuild a RayDesc already have native `case hlsl:` bodies.

## Repro (verified on master v2026.24-3-gebe6eec94, fresh Debug slangc; issue repro at /workspace/agent/gh-15051.slang)
- `slangc gh-15051.slang -target hlsl -profile sm_6_9 -entry rayGen -stage raygeneration -o out.hlsl` → E41012 (+hlsl_nvapi + ser_hlsl_native) then E41011 @ hlsl.meta.slang:25720. REPRODUCED.
- same + `-capability ser_hlsl_native` → E41012 (+hlsl_nvapi) then E41011, profile shows `{... + ser_hlsl_native}`. REPRODUCED (key claim: ser_hlsl_native does not help).
- same with `-profile sm_6_10 -capability ser_hlsl_native` → same E41011. REPRODUCED.
- control: `-capability hlsl_nvapi` → compiles, emits `NvHitObject h_0; h_0.GetRayDesc();`. OK.
- Note: Release-config `slang-bootstrap -compile-core-module` segfaults in THIS container (gcc -O2 quirk; Debug bootstrap works, 47s). Not a master regression — use Debug builds here.

## Codebase digest
- `GetRayDesc` hlsl.meta.slang:25714-25760: requires = `[require(cuda_glsl_spirv, ser_raygen_closesthit_miss)]` + `[require(nvapi, ser_raygen_closesthit_miss)]` — NO hlsl-native require. Cases: hlsl_nvapi (`.GetRayDesc`), 2x glsl (compose `RayDesc{origin,tmin,dir,tmax}` from __glsl* helpers, 25727/25733), cuda, 2x spirv_asm (OpCompositeConstruct of OpHitObjectGetWorldRayOrigin/RayTMin/WorldRayDirection/RayTMax). Doc comment already concedes gap: "DXR 1.3 uses individual accessors" (25715).
- Native accessors with `case hlsl:` DXR bodies: GetRayTMin 26532, GetRayTCurrent 26560 (= TMax), GetWorldRayOrigin 26577, GetWorldRayDirection 26608; each `[require(hlsl, ser_dxr_raygen_closesthit_miss)]`, `__intrinsic_asm ".X"`.
- Emitter maps HitObject → `dx::HitObject` when caps imply _sm_6_9 and not hlsl_nvapi (slang-emit-hlsl.cpp:2017-2048); NVAPI → NvHitObject.
- specializeTargetSwitch slang-ir-specialize-target-switch.cpp:38-86 matches cases against target caps; hlsl_nvapi-only switch vs {hlsl,_sm_6_9,ser_hlsl_native} → containment fails → E41011 (declared slang-diagnostics.lua:5577-5589). E41012 "upgrade" is diagnostic-only (slang-check-shader.cpp:2039); it does NOT feed target-switch specialization (root of #14988 too).
- capdef: `hlsl_nvapi : hlsl` (246, nothing implies it); `ser_hlsl_native : _sm_6_9` (1432); `ser_dxr = raytracing + ser_hlsl_native` (1436); `ser_dxr_raygen_closesthit_miss` (2883).
- Templates: GetShaderTableIndex 25765 (`cuda_glsl_hlsl_spirv` require + `case hlsl: .GetShaderTableIndex`); SetShaderTableIndex 25802-25822 (two require lines incl. `[require(hlsl, ser_dxr_raygen_closesthit_miss)]`, `case ser_hlsl_native:` to EXCLUDE nvapi — #14988's fix shape); 2-arg Invoke 25550-25570 + helper `__InvokeHLSL_DXR` 25447-25455 (no-require helper, pure `__intrinsic_asm "dx::HitObject::Invoke"`).
- KNOWN PITFALL (in-tree doc comment hlsl.meta.slang:25437-25446): a callee's [require]s join into the caller's per-case inferred caps; an hlsl arm that picks up {ser_hlsl_native} conflicts with a sibling `case hlsl_nvapi:` arm's {hlsl_nvapi} → TargetSwitchCapCasesConflict (subset-or-reject in CapabilityTargetSet::compatibleMerge). Also sibling triage #15048 found hlsl-family capability computation unions require-sets (E41012 context). => the hlsl arm body must infer nothing beyond hlsl, i.e. pure __intrinsic_asm pieces, OR verify empirically that plain calls to the public accessors don't poison inference.

## Candidate approaches
### Approach A (RECOMMENDED): add native hlsl path to GetRayDesc
- Where: source/slang/hlsl.meta.slang:25714-25760 only; test in tests/hlsl-intrinsic/shader-execution-reordering/ (extend hit-object-dxr-native.slang or new hit-object-get-ray-desc-dxr.slang, header `//TEST:SIMPLE(filecheck=CHECK): -target hlsl -profile sm_6_9 -capability ser_dxr ... CHECK: dx::HitObject`).
- Shape: add `[require(hlsl, ser_dxr_raygen_closesthit_miss)]` + `case hlsl:` arm composing `RayDesc ray = { GetWorldRayOrigin(), GetRayTMin(), GetWorldRayDirection(), GetRayTCurrent() }; return ray;` (field order Origin,TMin,Direction,TMax — matches GLSL 25727; GetRayTCurrent == DXR TMax).
- Risk/fallback: if capability join poisons inference (symptom: repro then demands hlsl_nvapi again, or TargetSwitchCapCasesConflict), implement the arm from require-free pieces: 4 tiny no-require `__intrinsic_asm "$0.GetX()"` wrappers (or one no-require composite helper) per the __InvokeHLSL_DXR precedent. Discriminating test: repro with PLAIN `-profile sm_6_9` must NOT list hlsl_nvapi in E41012, and `-capability hlsl_nvapi` must still emit NvHitObject::GetRayDesc.
- Size: ~10 lines (plain) to ~40 lines (wrapper fallback) + ~40-line test. No stack needed.
### Approach B: `case ser_hlsl_native:` instead of `case hlsl:`
- Narrower match (excludes hypothetical non-ser hlsl callers); but GetRayDesc's semantics need ser stages anyway via the require. Slightly more precise, same body. A is simpler and matches GetShaderTableIndex precedent; B matches SetShaderTableIndex precedent. Either fine — pick A unless inference quirks force B.
### Approach C (rejected as primary): better diagnostic only
- Route NVAPI-only methods to an E36107-style call-site error instead of stdlib-internal E41011 (issue's problem #2). Real improvement but larger (capability inference/provenance, slang-check-shader.cpp:1918-1925 + slang-ir-late-require-capability.cpp:37-100 machinery) and the reporter's Expected Behavior is the native path; once A lands, this method's diagnostic issue evaporates. The broader E41012/E41011 mismatch is #14988/#15048 territory — keep C out of this fix.

## Recommended path (solution brief)
- Hypothesis: GetRayDesc lacks an hlsl-native __target_switch case + require; native DXR 1.3 can compose RayDesc from existing per-accessor `case hlsl:` bodies.
- Files: source/slang/hlsl.meta.slang:25714-25760; test tests/hlsl-intrinsic/shader-execution-reordering/.
- Repro: `build/Debug/bin/slangc <repro>.slang -target hlsl -profile sm_6_9 -capability ser_hlsl_native -entry rayGen -stage raygeneration -o out.hlsl` (repro source in issue body; saved at /workspace/agent/gh-15051.slang).
- Accept when: repro compiles for plain sm_6_9 AND +ser_hlsl_native AND sm_6_10; emitted HLSL uses dx::HitObject and builds RayDesc from GetWorldRayOrigin()/GetRayTMin()/GetWorldRayDirection()/GetRayTCurrent(); hlsl_nvapi control still emits NvHitObject::GetRayDesc; slang-test tests/hlsl-intrinsic/shader-execution-reordering/ passes; no hlsl_nvapi in E41012 for the plain-profile repro.
- Recommended: Approach A — smallest principled fix, mirrors GLSL/SPIRV composite shape and two in-tree templates. ~10-40 lines + test.
- Alternatives/risks: see Approach B/C and the capability-join pitfall above.

## Sources
- Local master v2026.24-3-gebe6eec94 (fresh Debug build; Release bootstrap segfaults in this container — env quirk).
- Shared wiki: concept "Slang capability-check scope and core-intrinsic changes" (#14988 analysis: specializeTargetSwitch vs E41012, #11997 disjunction work); learning "HitObject SPIR-V accessor gaps — check require targets AND switch cases".
- Sibling triage #15048 (today): hlsl-family capability bucket unions require sets → E41012 cannot be fixed by require-line edits; different symptom, same area.
- Related issues: #14988 (SetShaderTableIndex E41011, open), #15048 (HitObject E41012 nvapi pull, open), #11997 (HitObject ABI design), #11889/#11903 (nvapi Invoke precedents).
