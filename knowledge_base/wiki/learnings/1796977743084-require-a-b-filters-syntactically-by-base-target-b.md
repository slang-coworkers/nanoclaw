---
title: "require(A,B) filters syntactically by base-target bucket; hlsl family shares one bucket (MakeNop E41012 leak)"
type: learning
topic: misc
source: learnings/1796977743084-require-a-b-filters-syntactically-by-base-target-b.md
---

# require(A,B) filters syntactically by base-target bucket; hlsl family shares one bucket (MakeNop E41012 leak)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796975946561-ux03dm
written_at: 2026-12-11T08:29:03.084Z
---

# require(A,B) filters syntactically by base-target bucket; hlsl family shares one bucket (MakeNop E41012 leak)

Slang `[require(A, B)]` semantics, verified on master 986e2f3d8 with live probes:

- **Processing pipeline**: slang-check-modifier.cpp:1335-1363 builds `CapabilitySet({A,B})` via the List ctor (slang-capability.cpp:565-569) = `CapabilitySet(A)` then `.join(B)` (addCapability :584-587). Conjunctions are bucketed by `getTargetAtomInSet` (:424-433) = lowest-id atom among the 11 BASE targets only (`kAnyTargetUIntSetBuffer` in build/source/slang/capability/slang-generated-capability-defs-impl.h = {hlsl, glsl, c, cpu_*, cuda, metal, spirv, wgsl, slangvm, llvm}). Canonical conjunctions include the FULL ancestor chain, so the entire hlsl family (hlsl_nvapi, _sm_x_y, hlsl_2018, ser_hlsl_native) keys into ONE bucket `hlsl`; same for spirv/glsl/cuda families. Missing stage/target atoms permute over all stages/targets (:477-517).
- **First arg IS a filter but purely syntactic**: `join` (:1174-1203, tryJoin :1050-1070) keeps only (target,stage) buckets of A that also exist in B, unioning atom sets within matching buckets; the compilation target is never consulted. No target-relative filter of B exists anywhere (no joinCapabilitySet-with-filter; `getTargetsThisHasButOtherDoesNot` :961 only computes `default:` __target_switch case caps, slang-check-decl.cpp:23204-23218).
- **Stacked [require] lines merge by per-bucket UNION** (postProcessingOnModifiers slang-check-modifier.cpp:2458-2502 → unionWith slang-capability.cpp:829-842). Consequence: `[require(nvapi, ser...)]` and `[require(hlsl, ser_dxr_...)]` on the SAME decl land in the same (hlsl, stage) bucket and cross-contaminate — the CapabilitySet disjunction cannot express "hlsl_nvapi+ser_nvapi XOR hlsl+ser_dxr" within one base-target family.
- **`__target_switch` case caps are subset-WEAKENED**: visitTargetSwitchStmt (slang-check-decl.cpp:23171-23318) injects `CapabilitySet(case)` (:23223) via mergeNewCapability → compatibleMerge (slang-capability.cpp:1026-1048), which keeps the WEAKER of two overlapping case sets — `case hlsl_nvapi:` followed by `case hlsl:` contributes only {hlsl}. Probe: deleting `case hlsl_nvapi:` from a MakeNop replica still warns; deleting the nvapi REQUIRE line (case kept) is clean. So the E41012 leak is the require ATTRIBUTE, not the switch case.
- **MakeNop (hlsl.meta.slang:25382-25409) E41012 mechanism**: attr2's A=nvapi and its B's ser_nvapi AND ser_dxr arms all bucket under `hlsl` → declared (hlsl,raygen) bucket = {hlsl, hlsl_nvapi, ser_hlsl_native, _sm chains}. Propagates callee→caller via _propagateRequirement join (slang-check-decl.cpp:22849; visitDeclRefExpr :1204-1211 → processDeclModifiers :22993). At validateEntryPointCapabilities (slang-check-shader.cpp:1885, :2014 atLeastOneSetImpliedInOther, :2024 calcSubtract): `-profile lib_6_9 -capability ser_hlsl_native` lacks hlsl_nvapi → E41012 'hlsl_nvapi'; `-profile lib_6_5 -capability hlsl_nvapi` lacks ser_hlsl_native/_sm_6_9 → E41012 'ser_hlsl_native'. The printed name is the compact cover of the added atom set.
- **Fix implications**: changing the nvapi line's second arg to a concrete alias does NOT help (first arg nvapi alone injects hlsl_nvapi; empirically verified). Note `ser_nvapi_raygen_closesthit_miss` does NOT exist — `ser_nv_raygen_closesthit_miss` (capdef:2865) is ser_nv = raytracing+GL_NV|cuda, which EXCLUDES nvapi. Deleting the nvapi line makes the native compile clean but flips the warning to the nvapi compile (verified). E41012 is warning-only and benign here: the native compile still emitted the correct `dx::HitObject::MakeNop()` path. A real fix needs finer bucket keys or per-arm conjunctions in CapabilitySet — library-wide blast radius.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796977743084-require-a-b-filters-syntactically-by-base-target-b.md`_
