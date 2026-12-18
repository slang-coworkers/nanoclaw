---
type: triage
---
# Triage: shader-slang/slang#15282 — WGSL: flatten constant-index arrays of buffers into separate bindings; name variable in E56105
Date: 2026-12-17 | Category: enhancement | Severity: medium | Priority: P2 | Component: target-emit (WGSL) + IR legalization

## What's being requested
- WGSL target: legalize arrays of resource types (and structs holding them) whose every index is a compile-time constant into N separate bindings; keep one binding range of count N for reflection.
- Dynamic index: keep the error but name the variable + index and explain why.
- (Optional follow-up) constant-indexed texture/sampler arrays could use the same path, dropping the experimental `sized_binding_array` dependency.

## Repro (verified on master 3e68cd487, fresh release build; label `reproduced` applied)
`slangc c{1..4}.slang -target wgsl -entry main -stage compute` → all four exit 2 with E56105.
- Cases 1 & 3: diagnostic WITH source caret on current master (reporter's c99061e6da showed none).
- Cases 2 & 4: diagnostic with NO location — matches the issue.
- Texture array (`Texture2D<float> tex[4]`): compiles via `binding_array<texture_2d<f32>,4>` (slang-emit-wgsl.cpp:658) — exemption confirmed.

## Codebase digest (file:line)
- E56105: defined slang-diagnostics.lua:6706-6711; SOLE emitter slang-emit-wgsl.cpp:922 in `emitVarKeywordImpl` (decl line 874), emit-time (CodeGenContext::emitEntryPointsSourceFromIR, slang-emit.cpp:3213) — NOT an IR pass. Condition (wgsl.cpp:914-918): IRArrayType with element IRHLSLStructuredBufferTypeBase/IRByteAddressBufferTypeBase.
- Struct→binding flattening: `legalizeResourceTypes` slang-ir-legalize-types.cpp:4263 (declareVars :3737, legalizeFieldAddress :1384, buildSimpleVarLayout :1699). It floats resource fields out of structs but keeps an array-of-resource field as ONE array-typed global param.
- Constant-index split precedent (the template): slang-ir-legalize-local-resource-arrays.cpp — trySplitResourceArray :57, legalizeLocalResourceArrays :174 (WGPU-gated :179); constant-index check via tryGetConstantIntLit :94; rejects whole-array uses :85, dynamic/out-of-range :91. Currently function-locals ONLY, invoked from specializeResourceUsage slang-ir-specialize-resources.cpp:1586.
- WGSL pipeline: legalizeIRForWGSL slang-ir-wgsl-legalize.cpp:243 (registered slang-emit.cpp:2642, block 2636-2643); address-space specialization later at slang-emit.cpp:2903.
- Layout/reflection: array binding range count via createArrayLikeTypeLayout slang-type-layout.cpp:5257, multiply :5395; ranges built addRangesRec slang-reflection-api.cpp:2110, count=multiplier :2219.
- Missing-loc causes: case 2/3's synthesized global param has nameHint ("globalParams.arr.b") but no sourceLoc; case 4 additionally may pass through SSA-synthesized insts (slang-ir-ssa.cpp:1057) with unset loc.

## Verified mechanism
IR dump (`-dump-ir`, final section before emit) for case 1:
```
[nameHint("bufs")] let %bufs : Array(StructuredBuffer(Float,DefaultLayout), 4) = global_param
... getElement(%bufs, 0 : Int) ...   // constant indices
```
Case 2 after legalization reduces to the same shape:
```
[nameHint("globalParams.arr.b")] let %globalParamsx5Farrx5Fb : Array(StructuredBuffer(Float,...), 2) = global_param
```
So struct-wrapped cases (2,3) are ALREADY reduced to case 1's shape by legalizeResourceTypes; one split pass at the global-param seam covers all three. Nothing decomposes the array dimension; WGSL emission rejects it (E56105). Verified by IR dumps + live repro (not hypothesis).

## Candidate approaches
### A: Constant-index split pass for global resource-array params (RECOMMENDED)
- Where: new pass modeled on trySplitResourceArray (slang-ir-legalize-local-resource-arrays.cpp:57), hooked in the WGSL pipeline block (slang-emit.cpp:2636-2643, alongside legalizeIRForWGSL), running AFTER legalizeResourceTypes (struct flattening) and BEFORE specializeAddressSpaceForWGSL (:2903).
- Behaviour: split array-of-buffer global params into N per-element global params with consecutive bindings derived from the original VarLayout (buildSimpleVarLayout chain, slang-ir-legalize-types.cpp:1699 → reflection keeps one range count N); rewrite constant getElement accesses; bail with targeted diagnostic on dynamic index/whole-array use.
- Tradeoffs: layout/reflection preservation is the hard part (per-element VarLayout with offset base+i); ordering must respect resource specialization (run after it).
- Risk: non-getElement uses (array passed whole into a function) must bail cleanly; DeepWiki notes no existing mechanism keeps one reflected range of N while emitting N globals — needs design sign-off.
### B: Diagnostic-only fix (Step 1 of the stack)
- Where: slang-emit-wgsl.cpp:914-923 (+ the synthesized-param nameHint for cases 2/3).
- Behaviour: E56105 names the variable, carries a sourceLoc, and for dynamic indices (case 4) points at the offending index expression with the "must be compile-time constant" message.
- ~20-40 lines. Low risk.
### C: Emit-time flattening in the WGSL emitter — REJECTED: emitter cannot rewrite IR accesses; violates "heavy transforms in IR passes" (repo CLAUDE.md).
### D: Fold N buffers into one aggregated storage buffer — REJECTED: changes memory layout semantics and breaks binding parity with other targets.

## Recommended path
Mechanism: array-of-buffer global params survive type legalization as ONE array-typed global_param (verified by `-dump-ir` on cases 1 and 2); WGSL emit then rejects (E56105, slang-emit-wgsl.cpp:922).
Plan (stack, ~each step <200 lines):
1. Diagnostic fix (Approach B) — name the param (nameHint), carry sourceLoc, targeted dynamic-index message. Covers the issue's case-4 ask.
2. Approach A for direct `StructuredBuffer<T>[N]` global params (case 1): split + layout/reflection preservation + tests (`tests/wgsl/`).
3. Extend/verify struct-wrapped cases (2,3) — mostly falls out of step 2 because legalizeResourceTypes already reduces them; add accept tests.
4. (Follow-up, not bundled) constant-indexed texture/sampler arrays via the same path to drop the experimental feature dependency.

## Sources
- DeepWiki: legalizeResourceTypes float-out + declareVars layout chains (search c7019e5d); no existing explode-into-N-bindings design + ordering constraints (search 75dbc951).
- Related: #7980 (added diagnostic), #10924/commit bdee77106 (current message), #9528 + #13708 (binding_array for textures/samplers), #10842/#13074 (Metal arrays-of-resources sibling).
- Labels applied: `reproduced`; Issue Type set: Feature. No duplicates found.
