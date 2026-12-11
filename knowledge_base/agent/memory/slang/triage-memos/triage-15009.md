---
type: triage
title: "Triage: shader-slang/slang#15009 — mesh shader swizzled store to struct-typed OutputVertices element crashes SPIR-V legalization"
tags: [spirv, glsl-legalize, mesh-shader, ScalarizedVal, swizzled-store]
---

# Triage: shader-slang/slang#15009 — SPIR-V: swizzle assignment to a `float3 SV_Position` in a mesh shader fails internally

Date: 2026-12-10 | bug | Severity: medium | Priority: P2 | Component: target-emit (GLSL/SPIR-V entry-point legalization)

## What's broken
Mesh shader writing a swizzle of a struct field of an `OutputVertices<Vertex,3>` element (`vertices[i].position.yx = float2(6,7)`) aborts with `InternalError: Swizzled store to a non-address ScalarizedVal`. Whole-field store to the same field works. SV_Position is incidental: ANY struct-typed mesh-output element hit by an IRSwizzledStore crashes (the replacement is always non-address — tuple or typeAdapter flavor).

## Repro (CONFIRMED on master 2c614dec6, 2026-12-10)
```
/workspace/agent/slang/build/Release/bin/slangc /workspace/agent/scratch/repro-15009.slang -target spirv-asm
```
(repro-15009.slang = the issue's repro.slang verbatim.) Fails with the exact reported E99997. Pre-existing since original mesh-shader support (#2464, commit 1643471da); NOT a regression. v2026.23.1 (2026-12-03) also affected per reporter. No duplicates found (gh search).

## Codebase digest
- Crash site: `replaceAllUsesOfMeshOutputValWithLegalizedVal()` — `source/slang/ir-passes/slang-ir-glsl-legalize.cpp:3344`; the `IRSwizzledStore` branch at **3513-3516** is an unconditional `SLANG_UNEXPECTED` (handles no flavor).
- Handled users in same fn: IRMeshOutputSet (3386), IRMeshOutputRef (3424), IRFieldAddress (3460), IRGetElementPtr (3472), IRStore (3488), IRLoad (3506), IRCall (3517).
- Why non-address: `legalizeMeshOutputParam` (3608) → `createGLSLGlobalVaryingsImpl` (2095): struct → `ScalarizedVal::tuple` of per-field leaves (2266); `float3 : SV_Position` → `gl_Position` requires float4 (`getGLSLSystemValueInfo`, 447/523-525) → leaf wrapped in `ScalarizedVal::typeAdapter` (2053-2057). Swizzle traversal ends at tuple/typeAdapter, not address → crash.
- Bare `OutputVertices<float4,N> : SV_Position` swizzle passes because replacement is Flavor::value → plain RAUW at 3355 (existing test `tests/pipeline/rasterization/mesh/swizzled-store.slang`).

## Candidate approaches
### Approach A (recommended): implement the swizzled-store branch at 3513-3516
- Where: slang-ir-glsl-legalize.cpp:3513 (plus helpers `getSubscriptVal` 2751 / `dereferenceVal` / `assign` 2626 already exist).
- Behaviour delta: decompose IRSwizzledStore into per-element extracts + `assign()` to `getSubscriptVal(replacement, swizzleIndex[k])`; for pure address flavor re-emit `emitSwizzledStore` (SPIR-V emitter supports it, slang-emit-spirv.cpp:9129).
- Tradeoffs: smallest blast radius; reuses existing assign/getSubscriptVal machinery (tuple + typeAdapter already handled there). Constraint: `traverseUsers` snapshots uses; line 3569 asserts zero remaining uses — build destinations only from the ScalarizedVal, never new uses of instToReplace.
- Risk: low; new code path only reachable where it currently crashes.
### Approach B: lower IRSwizzledStore → per-component IRStore before/during this pass
- Where: decomposition idiom exists in `processSwizzledStore` (slang-ir-lower-tuple-types.cpp:300); then existing IRStore branch (3488) handles it.
- Tradeoffs: uniform for all consumers, but changes IR seen by other passes/backends — bigger blast radius, ordering constraints.
- Risk: medium (cross-backend).
- (Routing mesh outputs through an address-flavor representation is NOT viable: gl_Position must be vec4 storage, no ptr-to-float3 can exist.)

## Recommended path
Approach A. Files: `source/slang/ir-passes/slang-ir-glsl-legalize.cpp` (~30-60 changed lines) + regression test next to `tests/pipeline/rasterization/mesh/swizzled-store.slang` with the issue's struct-typed repro, directive `//TEST:CROSS_COMPILE:-target spirv -profile sm_6_5 -entry main -stage mesh`. Accept when: issue repro compiles to spirv-asm with the swizzle updating gl_Position components; existing mesh tests pass.
**Coordination:** open PR #14939 (unmerged, despite a shared-learning claiming it merged 2026-12-09) rewrites the ADJACENT IRGetElementPtr branch of this same function — expect merge conflict; sequence with that PR.

## Sources
- DeepWiki: confirmed raising branch and ScalarizedVal flavor model (search bff5fcc3).
- Recall: /workspace/shared/wiki/concepts/slang-backends-f0909b0-spirv-legalization-crashes.md (assign()/flavor map) — its claim "#14939 shipped" is WRONG (PR is open).
