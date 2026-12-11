---
type: triage
---
# Triage: shader-slang/slang#15024 — GLSL: never-written `Sampler2D` passed to a function is used without a declaration

Date: 2026-12-10 | Category: bug | Severity: medium | Priority: P2 | Component: target-emit (GLSL) | Duplicate: no (related: #15005, #13685, #14682 — different shapes/targets)

## What's broken
A never-written local `Sampler2D<float4>` passed to a `[noinline]` function compiles with warning E41016 (correct) but the GLSL output passes `combined_1` at the call site with no declaration anywhere — glslang rejects it (`'combined_1' : undeclared identifier`). Without `-validate-with-downstream-compiler`, `slangc` exits 0 emitting invalid GLSL.

## Repro (verified on rebuilt master 2c614dec6)
```
slangc undefcomb.slang -target glsl -stage compute -entry main -validate-with-downstream-compiler
```
(repro source = the issue body; also exactly `tests/ir/undefined-combined-texture-sampler-whole-value.slang`, which carries `no-downstream-validation` until fixed). Confirmed: exit 0 without validation, glslang 4 errors / exit 2 with it.

## Codebase digest (facts, file:line)
- SSA construction: a never-written var read in its defining block becomes `emitLoadFromUninitializedMemory(type)` — `source/slang/slang-ir-ssa.cpp:1144-1147`; `nameHint("combined")` → `combined_1`; DCE removes the var. Final IR: `%combined1 : TextureType = LoadFromUninitializedMemory; call %sampleWith(%combined1)`.
- `lowerCombinedTextureSamplers` runs only for HLSL/Metal/WGSL/CPU — `slang-emit.cpp:2057-2070`. GLSL keeps combined samplers whole; param prints as `sampler2D` via `slang-emit-glsl.cpp:3776-3779`.
- **Bug site**: `CLikeSourceEmitter::getFoldPolicy` — `slang-emit-c-like.cpp:1686-1691` returns `FoldPolicy::Always` on GLSL for any `IRResourceTypeBase` ("GLSL doesn't allow texture/resource types as first-class values"). `shouldFoldInstIntoUseSites` (:1760-1767) returns true on `Always` before the `IRUndefined` don't-fold guard (:1793-1801) is reached — that guard is dead for this shape.
- `_emitInst` (:3320-3323) skips the statement for folded insts, so the declaration path `kIROp_LoadFromUninitializedMemory → _emitInstAsDefaultInitializedVar` (:3436-3443, :3659-3676) never runs. At the use site `emitOperandImpl` (:2128-2134) folds and `defaultEmitInstExpr` (:2577-2581) prints bare `getName(inst)` = undeclared `combined_1`.
- SPIR-V side (the working precedent): `eliminateUndefinedOpaqueHandles` runs only under `emitSpirvDirectly` — `slang-emit.cpp:2847-2852` (after `performIntrinsicFunctionInlining`). It specializes calls passing undefined image/sampler/AS handles (`UndefinedOpaqueHandleArgSpecializationCondition`, pass file :171-214), so the callee clone owns a fresh undefined (`slang-ir-specialize-function-call.cpp:1114`); recognized resource accesses on undefined handles are removed, results replaced with fresh undefined of result type (:260-329); `[__assumeValidResourceOperands]` SPIRVAsm blocks may be deleted (:282-286); leftovers diagnosed by `diagnoseUndefinedOpaqueHandles` (:367-377, called from `slang-ir-spirv-legalize.cpp:3545`).
- E41016 = `Diagnostics::UsingUninitializedVariable` (`slang-diagnostics.lua:5563-5568`), from `checkUninitializedValues` (`slang-ir-use-uninitialized-values.cpp:1599-1605`), pre-link from `slang-lower-to-ir.cpp:15935` — target-independent, keep as-is.
- GLSL language constraint: locals of opaque type (`sampler2D combined_1;`) are not valid GLSL — opaque types are only declarable as uniforms/function params. So the issue's literal "declare the variable" expectation is NOT achievable; the value must never cross the call boundary in text form.

## Candidate approaches
### Approach A: run undefined-opaque-handle elimination for GLSL (recommended)
- Where: widen the `emitSpirvDirectly` gate at `slang-emit.cpp:2847-2852` to include the GLSL text target; adapt `slang-ir-eliminate-undefined-opaque-handles.cpp` where its rewrite keys off SPIRVAsm (that part simply has no matches for GLSL; the call-specialization half is target-independent IR).
- Behaviour delta: `sampleWith(combined_1)` gets specialized; callee clone's undefined sampler never becomes an identifier; the dead sample collapses to an undefined (non-opaque) vec4 result, which the existing `_emitInstAsDefaultInitializedVar` path declares as a temp. Output compiles. Matches SPIR-V behavior contract.
- Tradeoffs: principled, reuses an existing tested mechanism; no new emitter special cases. Risk: the pass assumes SSA + post-intrinsic-inlining and was built for SPIRVAsm shapes — needs a careful GLSL-run audit (e.g. GLSL texture ops are regular IR ops, so the access-rewrite half must recognize them or leave them for the specialization half to make dead).
- Risk: medium-low; gated to GLSL, existing SPIR-V tests pin no regressions there.

### Approach B: emitter-side — don't fold undefined resource values; declare a temp
- Where: hoist the `IRUndefined` check above `FoldPolicy::Always` in `shouldFoldInstIntoUseSites` (:1760).
- Ruled out: the declaration it would emit (`sampler2D combined_1;` as a local) is invalid GLSL (that's exactly why the 1686 policy exists). There is no legal GLSL spelling of an undefined opaque value. Non-viable.

### Approach C: diagnose-and-error for GLSL instead of silent bad code
- Where: run `diagnoseUndefinedOpaqueHandles` (or a GLSL variant) in GLSL legalize; turn exit-0-invalid-code into a hard error.
- Tradeoffs: honest failure, but contradicts the SPIR-V precedent (silently rewrite what can be rewritten) and the issue's expectation that generated code compiles. Keep as fallback if A's audit proves the pass can't be adapted.

## Recommended path (solution brief)
- **Hypothesis**: `LoadFromUninitializedMemory` of combined sampler type is force-folded at GLSL use sites (fold policy Always for `IRResourceTypeBase`) so its declaration is never emitted; fix by keeping undefined opaque handles from crossing the call boundary, as SPIR-V already does.
- **Suspected files**: `source/slang/slang-emit.cpp:2847-2852` (gate); `source/slang/ir-passes/slang-ir-eliminate-undefined-opaque-handles.cpp:171-214, 260-329`; `source/slang/emission/slang-emit-c-like.cpp:1686-1691, 1793-1801` (context).
- **Repro**: `slangc undefcomb.slang -target glsl -stage compute -entry main -validate-with-downstream-compiler` (source in issue body / tests/ir/undefined-combined-texture-sampler-whole-value.slang).
- **Acceptance criteria**: emitted GLSL passes glslang validation; no undeclared identifier; `tests/ir/undefined-combined-texture-sampler-whole-value.slang` loses its `no-downstream-validation` marker and its GLSL checks updated; SPIR-V tests (`tests/spirv/undefined-opaque-handle-*.slang`) unchanged; E41016 warning still emitted.
- **Recommended**: Approach A — ungate/adapt `eliminateUndefinedOpaqueHandles` for GLSL.
- **Size**: ~40-90 changed lines + test updates (under the ~100-line stack threshold if the pass needs no GLSL-specific rewrite rules).

## Sources
- Rebuilt master 2c614dec6 repro (this session): exit 0 / glslang rejects under validation.
- DeepWiki: getFoldPolicy rationale (opaque types can't be GLSL locals); eliminateUndefinedOpaqueHandles pass structure + `emitSpirvDirectly` gating.
- Prior related fix: PR #14342 (`eliminateUndefinedOpaqueHandles` + `[__assumeValidResourceOperands]`) — SPIR-V-only by contract.
- Related (not dupes): #15005 (SPIR-V uninitialized ByteAddressBuffer), #13685 (struct texture field), #14682 (E56003 struct field never used).
