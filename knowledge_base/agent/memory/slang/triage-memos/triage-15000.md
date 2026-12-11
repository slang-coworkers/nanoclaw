---
type: triage
---
# Triage: shader-slang/slang#15000 — [Metal] Conditional<T,false> field in a vertex output fails with E99999
Date: 2026-12-10 | bug (regression since #14810) | medium | P1 | target-emit (Metal) / IR varying legalization | duplicate: no
Labels applied: regression, reproduced; Issue Type set: Bug.

## What's broken
A `Conditional<float2,false>` field in a vertex shader output struct ICEs the Metal target:
`internal error[E99999]: unexpected IR opcode during code emit`. Worked in v2026.23.1, broken on master since #14810. `Conditional<T,true>`, fragment input, and SPIRV/HLSL/GLSL/WGSL targets all compile.

## Repro
Reproduced on master 2c614dec6 (rebuilt slangc first):
```
slangc repro.slang -target metal -entry vertMain -stage vertex -o repro.metal
```
with the issue's struct (float4 pos : SV_Position; Conditional<float2,false> foo : TEXCOORD0; body sets o.foo.set(p.xy)). Exit 2 with E99999. Repro file: /workspace/agent/scratch/repro-15000.slang.

## Root-cause chain (file:line)
1. `legalizeShaderOutputParamsForMetal` wraps every vertex struct return via `lowerOutParameters(..., alwaysUseReturnStruct=true)` (slang-ir-legalize-varying-params.cpp:5500-5543; slang-ir-lower-out-parameters.cpp:427) → artificial `vertexMain_Result{result: VertexOutput}` nesting.
2. Nesting triggers `maybeFlattenNestedStructs` (:3810) → `_flattenNestedStructs` (:3704) copies the void leaf unconditionally (`createStructField(dst,newKey,voidType)` :3775).
3. `MapStructToFlatStruct::_emitCopy` StructIntoFlatStruct (:3618-3660, rewritten by #14810) emits `get_field_addr(flatVar,foo) : Ptr<Void>` + `store` of the void extract (:3638-3659).
4. `cleanUpVoidType` (slang-emit.cpp:2709/:2885; slang-ir-cleanup-void.cpp:252-268) removes the void struct field and replaces void `get_field` uses with `void_constant` (:275-293) but never touches `kIROp_Store`/`kIROp_FieldAddress` → orphaned `store(Ptr<Void>, void_constant)` reaches emit.
5. Trip: `emitStore`→`_emitStoreImpl` (slang-emit-c-like.cpp:3625-3657) → `emitOperand(voidLit)` → `emitInstExpr` has no `kIROp_VoidLit` case → `defaultEmitInstExpr` (:3290) → `diagnoseUnhandledInst` (:2510) = E99999.
6. Regression mechanics: pre-#14810 the same store existed but mistyped as the enclosing struct type, so it textually emitted a dangling `.foo` ref (silently invalid Metal). #14810 made the IR honest → loud error. The bad copy predates #14810.
7. Why others pass: HLSL — no varying flattening in the Metal switch; GLSL/SPIRV — scalarization, void leaf = `ScalarizedVal::Flavor::none` (slang-ir-glsl-legalize.cpp:2884-2889); WGSL — no out-param wrapper → no nesting → no flatten.

## Candidate approaches
### Approach A: skip void leaf fields in the flatten copy (producer fix) — RECOMMENDED
- Where: `MapStructToFlatStruct::_emitCopy`, slang-ir-legalize-varying-params.cpp:~3630 (`if (as<IRVoidType>(field.getFieldType())) continue;`), optionally also skip flat-field creation at :3771-3800 with null-mapping tolerance at :3639.
- Behaviour delta: flattened varying struct never gains/copies void fields; nothing dangling remains.
- Tradeoffs: small, principled (producer stops making the bad shape); touches shared flatten helper used by Metal/WGSL paths.
- Risk: low; must not skip non-void empties that Conditional<T,true>/Optional rely on (only `VoidType` leaf).
### Approach B: cleanUpVoidType removes void-typed stores (hardening, complementary)
- Where: slang-ir-cleanup-void.cpp — add `kIROp_Store` case removing stores whose value is void-typed.
- Behaviour delta: no producer can leave a void store landmine; dead get_field_addr is then harmless at emit.
- Tradeoffs: consumer-side cleanup; good defense-in-depth, but alone leaves the flattened struct briefly wrong and masks future producer bugs if used as the only fix.
- Risk: low-medium (debug-info/DebugVar interactions already handled there).
### Approach C: emit kIROp_VoidLit in c-like emitter — REJECTED (band-aid).

## Recommended path (solution brief)
Approach A (+ optionally B as hardening).
- Hypothesis: skipping void-typed leaf fields in `_emitCopy` removes the orphaned store; Metal vertex output compiles, output struct has only `pos`.
- Suspected files: source/slang/slang-ir-legalize-varying-params.cpp:3618-3660 (copy), :3704-3800 (flatten field creation); optionally source/slang/slang-ir-cleanup-void.cpp.
- Repro: `slangc repro.slang -target metal -entry vertMain -stage vertex -o repro.metal` (issue code).
- Acceptance: repro compiles on Metal and the emitted struct has no `foo`; existing tests pass (esp. tests/language-feature/types/conditional-varying.slang); new test: vertex-output struct with `Conditional<T,false>` field, `//TEST:SIMPLE` with `-target metal` (+ hlsl/wgsl lines).
- Size: ~10 lines + test — no stack needed.

## Test gap
tests/language-feature/types/conditional-varying.slang is fragment-input, SPIRV/HLSL only.

## Sources
- Local code trace (explore subagent, reproduced on master 2c614dec6); DeepWiki Q&A confirming cleanUpVoidType's allowlist excludes Store/FieldAddress and that _flattenNestedStructs/_emitCopy have no void guard.
- Related: #12664/#12665 (cleanUpVoidType ordering E99999 family), #13620 (nested-struct varying E99999 on WGSL — same bug class), #14810 (regression source), #14946 (Metal compiler validation now catches bad output).
