---
type: triage
---

# Triage: shader-slang/slang#14988 — HitObject.SetShaderTableIndex "__target_switch has no compatible target" on plain sm_6_9/6_10
Date: 2026-12-10 | bug | severity: high | P2 | Component: frontend capability-inference + IR target-switch | regression (behavior changed by #9744, 2026-01-28)

## What's broken
`HitObject.SetShaderTableIndex` (HLSL) fails E41011 on plain `-profile sm_6_10` unless `-capability ser_hlsl_native` is passed. E41012 says the profile was "automatically updated to include 'hlsl_nvapi + ser_hlsl_native'" but the upgrade is diagnostic-only; the `__target_switch` in the intrinsic still matches against the original profile and finds no case.

## Repro (verified on master HEAD 3e4749bef, fresh Release slangc)
```
slangc repro.slang -target hlsl -profile sm_6_10 -entry rayGen -stage raygeneration -o out.hlsl
```
(repro shader at /tmp/sl/repro14988.slang; matches issue verbatim)
- Result: E41012 (hlsl_nvapi + ser_hlsl_native) then E41011 at hlsl.meta.slang:25777. EXIT=2. ✔ matches issue
- With `-capability ser_hlsl_native`: compiles, emits `h_0.SetShaderTableIndex(61453U);`. E41012 still fires for spurious `hlsl_nvapi` (the `ser` disjunction-union defect, #11997). ✔ matches issue

## Root cause (facts)
1. #9744 (be4c8efb3) split SetShaderTableIndex's require into `[require(cuda_glsl_spirv, ser_raygen_closesthit_miss)]` + `[require(hlsl, ser_dxr_raygen_closesthit_miss)]` and changed the HLSL arm from `case hlsl:` to `case ser_hlsl_native:` (hlsl.meta.slang:25774-25781) — because NVAPI's NvHitObject lacks the method (#9509). All other HitObject methods keep `case hlsl:`.
2. `ser_dxr = raytracing + ser_hlsl_native` (capdef:1431); `def ser_hlsl_native : _sm_6_9;` (capdef:1427). Implication runs child→parent: `{hlsl, _sm_6_10}` implies `_sm_6_9` but NOT the leaf `ser_hlsl_native`.
3. E41012 (validateEntryPointCapabilities, slang-check-shader.cpp:1885; warning at :2039) works on a **by-value copy** `auto targetCaps = target->getTargetCaps()` (:1909); `setTargetCaps` is never called → the "automatic update" never reaches codegen.
4. `specializeTargetSwitch` (slang-ir-specialize-target-switch.cpp:38-66, invoked from slang-ir-link.cpp:2506) matches cases ONLY against `target->getTargetCaps()`: case accepted iff `targetCaps.atLeastOneSetImpliedInOther(capSet)` is Implied (:52). `{hlsl, _sm_6_10}` doesn't imply `ser_hlsl_native` → failedImplies → E41011 (:82) + emitMissingReturn.
5. Emitter consistency: kIROp_HitObjectType emission (slang-emit-hlsl.cpp:2025-2042) tests `hlsl_nvapi` FIRST, then `_sm_6_9` → plain sm_6_10 picks `dx::HitObject` (native). Its comment claims type emission "agrees with how the operations lower" via the same implies primitive as specializeTargetSwitch — that invariant is exactly what breaks: type agrees (sm_6_10 ⇒ _sm_6_9), op case rejects (sm_6_10 ⇏ ser_hlsl_native).
6. Spurious `hlsl_nvapi` in E41012 comes from the OTHER HitObject methods' `ser_raygen_closesthit_miss` requires: abstract `ser` (capdef:1437, disjunction) unions all branches during inference → demands hlsl_nvapi AND ser_hlsl_native simultaneously. Same root defect as #11997 (verified 2026-11-16; CapabilityStageSet addNewSet unions branches, slang-capability.cpp:519-524).

## Load-bearing constraint
Cannot revert to `case hlsl:` (reopens #9509: on hlsl_nvapi+sm_6_9 profiles the emitter picks NvHitObject, and `.SetShaderTableIndex` doesn't exist there — silent bad codegen). Capabilities are positive-only; no way to express "sm_6_9 AND NOT hlsl_nvapi" as a case. So the meta-only quick fix does not exist.

## Candidate approaches
### Approach A: make the implicit upgrade real (two parts) — RECOMMENDED
- Part 1: fix disjunctive-alias inference so `ser` picks the target-compatible branch instead of unioning (slang-capability.cpp:519-524 / CapabilityStageSet, slang-capability.h:83). Without this, folding inferred caps into codegen bakes spurious `hlsl_nvapi` into target caps and the emitter's nvapi-first check (slang-emit-hlsl.cpp:2031) flips HitObject to NvHitObject on plain sm_6_10 — ABI break. This is the #11997 root fix.
- Part 2: propagate entry-point inferred caps to the set consulted by specializeTargetSwitch (either per-entry-point at slang-ir-link.cpp:2506/slang-ir-specialize-target-switch.cpp:52, or setTargetCaps after validation). Careful: TargetRequest is shared across entry points — folding into it leaks caps between entry points; per-entry-point/per-function-require scoping is the precise variant.
- Behaviour delta: E41012's promise becomes true; SetShaderTableIndex compiles on sm_6_9+ native, still fails (correctly, with a clear diagnostic) on hlsl_nvapi.
- Tradeoffs: fixes the whole class (every [require] exceeding the profile), but touches capability inference core; design-sensitive (#11997 chain is maintainer-paced).
- Risk: high blast radius if part 1 is skipped; moderate with it. Size: >100 lines → stack (capdef/inference fix first, propagation second, tests each step).

### Approach B: keep behavior, improve the diagnostic
- Where: slang-ir-specialize-target-switch.cpp:82 (E41011) — when the failed case atom is an inferable leaf, append "pass -capability ser_hlsl_native" guidance; document in user-guide SER section.
- Behaviour delta: none; better UX. Size ~30-60 lines.
- Tradeoffs: cheap, but does NOT meet the reporter's expected behavior (compile like other HitObject methods).

### Approach C: revert HLSL arm to `case hlsl:` — RULED OUT
- Constraint: reopens #9509 (NVAPI+sm_6_9 silently selects native case → invalid HLSL on NvHitObject). Positive-only capability algebra cannot express the native-but-not-nvapi set.

## Recommended path
Approach A, stacked: PR1 = disjunctive-alias inference fix (#11997 root, no behavior change beyond warning text), PR2 = per-entry-point inferred-cap propagation into target-switch matching, PR3 = regression test (tests/bugs/gh-14988.slang, SIMPLE(diag) for the NVAPI rejection). If maintainers judge A too invasive, fall back to B as an interim. Design fork (A vs "by design + B") is a maintainer call — flagged.

## Sources
- Local: hlsl.meta.slang:24457-25795; slang-check-shader.cpp:1885-2045; slang-ir-specialize-target-switch.cpp:38-95; slang-emit-hlsl.cpp:2025-2042; slang-capabilities.capdef:246,1416,1423,1427,1431,1437,2878; be4c8efb3 (#9744).
- Prior chain: memory/issues/11997.md (E41012 disjunction-union root, verified 2026-11-16); shared wiki slang-compiler-capability-check-scope concept.
- DeepWiki: confirmed specializeTargetSwitch consults getTargetCaps() only; inference is diagnostic-level.
