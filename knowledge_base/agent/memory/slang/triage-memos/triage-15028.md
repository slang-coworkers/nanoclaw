---
type: triage
---
# Triage: shader-slang/slang#15028 — GLSL: SV_InstanceID in a pixel shader becomes gl_InstanceIndex, which glslang rejects, and the SPIR-V target uses a flat input
Date: 2026-12-10 | bug | medium | P2 | target-emit (GLSL)

## What's broken / being requested
In a fragment shader, `SV_InstanceID` is a user input routed from the vertex stage. The `spirv` target correctly demotes it to a plain `Location N` + `Flat` varying input. The `glsl` target instead emits `gl_InstanceIndex - gl_BaseInstance`; both are vertex-stage-only builtins in GLSL, so glslang rejects the fragment shader. Without `-validate-with-downstream-compiler`, slangc exits 0 and silently emits invalid GLSL.

## Repro (confirmed on master 2c614dec6, 2026-12-10, Release slangc)
```
slangc instance.slang -target glsl -stage fragment -entry main -validate-with-downstream-compiler
# -> glslang: 0(8): error : 'gl_InstanceIndex' : undeclared identifier; exit=2
slangc instance.slang -target glsl -stage fragment -entry main
# -> emits "gl_InstanceIndex - gl_BaseInstance" in fragment main(); exit=0 (silent)
slangc instance.slang -target spirv-asm -stage fragment -entry main
# -> OpDecorate %13 Location 0 + Flat; no BuiltIn InstanceIndex
```
Repro file: /workspace/agent/scratch/gh15028/instance.slang (the issue's PSInput snippet).

## Codebase digest (file:line pointers, master 2c614dec6)
- Front end: `SV_InstanceID` macro-listed at source/slang/ir-passes/slang-ir-legalize-varying-params.h:61; layout attaches `IRSystemValueSemanticAttr` via lower-to-ir (slang-lower-to-ir.cpp:16537-16542).
- `getGLSLSystemValueInfo`: "sv_instanceid" → name "gl_InstanceIndex", `targetVarName = HlslInstanceID` at source/slang/ir-passes/slang-ir-glsl-legalize.cpp:685-696. No stage check.
- **The seam**: `createSimpleGLSLGlobalVarying`, slang-ir-glsl-legalize.cpp:1573-1603. Gate at :1576 `isSPIRV(target)` && `targetBuiltinRequiresLegalization(...)` (:1478-1482 covers HlslInstanceID + HlslVertexID) && `stage == Stage::Fragment` (:1578; also vertex VaryingOutput clause) → strips `IRSystemValueSemanticAttr` (:1582-1601) and sets `targetVarName = Unknown` (:1602), demoting the param to an ordinary Location varying. `isSPIRV` = SPIRV||SPIRVAssembly only (slang-type-layout.cpp:3313-3316), so the GLSL target never demotes.
- **The bug**: `legalizeTargetBuiltinVar`, slang-ir-glsl-legalize.cpp:4845-4936; InstanceID branch :4871-4903 creates `SpvInstanceIndex`+`SpvBaseInstance` globals (:4874-4879) and rewrites every load into `gl_InstanceIndex - gl_BaseInstance` (:4880-4895). Invoked unconditionally from `legalizeEntryPointForGLSL` epilogue :5153-5156. Stage is available (`GLSLLegalizationContext.stage` :316, populated :4948/:4959) but unused. Only gate is `targetBuiltinRequiresLegalization` :1478-1482 (name-based, not stage-based).
- GLSL emit: name map SpvInstanceIndex→"gl_InstanceIndex" at slang-emit-c-like.cpp:353-364; GLSL emitter deliberately emits NO declaration for builtin-var globals (slang-emit-glsl.cpp:1944-1948) → fragment main() references undeclared vertex-only builtins. Plain integral fragment varying inputs DO get `flat` emitted (slang-emit-glsl.cpp:3985-3988, `_maybeEmitGLSLFlatModifier`) — the demoted shape is already fully supported on the GLSL emit side.
- SPIR-V side (works): `maybeEmitSystemVal` slang-emit-spirv.cpp:7864-7977 has no plain "sv_instanceid" case → falls to varying path, Location at :3609-3610, default Flat for integer fragment inputs :3718-3733. Vertex stage keeps the builtin: SpvInstanceIndex→SpvBuiltInInstanceIndex with DrawParameters capability :7872-7881.
- Shared pass: `legalizeEntryPointsForGLSL` runs for GLSL AND SPIRV (slang-emit.cpp:2501-2518); the only divergence is the isSPIRV conjunct at glsl-legalize.cpp:1576.
- History: the gate is SPIRV-only since its introduction in #7150 (commit 634e3960c, SV_VertexID→gl_VertexIndex-gl_BaseVertex, SV_Vulkan*ID); fragment stage was included from the start but only for SPIR-V validity. Predecessor issue #3087 (closed) fixed the SPIR-V half; gh-3087.slang's GLSL checkline encodes the buggy shape.
- Test: tests/bugs/gh-3087.slang — `// GLSL-DAG: gl_InstanceIndex` (line 9) must flip to a flat-varying check; SPIRV checks (lines 11-16) already assert the desired shape. NOTE: on master the test does NOT yet carry `no-downstream-validation` — that's on the author's pending branch adding -validate-with-downstream-compiler to glsl SIMPLE tests.

## Candidate approaches
### Approach A: extend the fragment-stage demotion to the GLSL target (RECOMMENDED)
- Where: slang-ir-glsl-legalize.cpp:1576 — drop/extend the `isSPIRV(target)` conjunct so the `Stage::Fragment` demotion also fires for `CodeGenTarget::GLSL` (e.g. `isSPIRV(...) || target == GLSL` on the fragment clause; keep the vertex-VaryingOutput clause as-is to bound blast radius).
- Behaviour delta: fragment-stage `SV_InstanceID` (and `SV_VertexID`, same class — gl_VertexIndex is also vertex-only in GLSL) becomes `layout(location=N) flat in uint` in GLSL, matching SPIR-V; gl_InstanceIndex/gl_BaseInstance and the GL_ARB_shader_draw_parameters requirement disappear from fragment-only shaders. Vertex-stage behaviour unchanged (stage check at :1578).
- Tradeoffs: smallest diff; reuses the demotion path already proven on SPIR-V and the existing GLSL flat-varying emission; GLSL output changes for any fragment shader using SV_InstanceID (that output was invalid GLSL anyway — nothing working breaks).
- Risk: low. Verify the `#extension GL_ARB_shader_draw_parameters` line is no longer emitted for fragment-only GLSL; run full glsl/spirv test dirs.

### Approach B: stage-gate the rebase inside legalizeTargetBuiltinVar
- Where: slang-ir-glsl-legalize.cpp:4871-4903 — skip the rewrite when `context.stage == Stage::Fragment` and demote there instead.
- Behaviour delta: same user-visible result.
- Tradeoffs: creates a second demotion site duplicating :1573-1603 logic; the IRTargetBuiltinVarDecoration is already attached by then (:1150-1154) and the GLSL emitter emits no declaration for builtin-var globals (:1944-1948), so B must additionally strip decoration+attr — messier.
- Risk: medium; two places own the same invariant.

### Approach C: patch the GLSL emitter to special-case fragment builtin-var refs
- Where: slang-emit-glsl.cpp emission of builtin-var globals / loads.
- Tradeoffs: consumer-side patch over a wrong IR shape — rejected by the repo methodology (fix the phase that made the wrong shape); IR still claims a vertex-only builtin.
- Risk: high (masking).

## Recommended path
Approach A: extend the fragment-stage demotion at slang-ir-glsl-legalize.cpp:1576 to the GLSL target.
- Repro command: `slangc instance.slang -target glsl -stage fragment -entry main -validate-with-downstream-compiler` (must exit 0; GLSL shows `flat in uint` varying, no gl_InstanceIndex/gl_BaseInstance, no GL_ARB_shader_draw_parameters in a fragment-only shader).
- Accept when: repro passes; tests/bugs/gh-3087.slang updated (GLSL checkline flips to flat varying; SPIRV checks unchanged) and passes; vertex-stage SV_InstanceID → gl_InstanceIndex - gl_BaseInstance unchanged; slang-test tests/bugs/gh-3087.slang + tests/glsl + tests/spirv clean.
- Size: ~5-15 source lines + test checkline updates. Well under 100 — no stack.

## Sources
- Local code read (2 explore subagents, master 2c614dec6); repro run locally (Release slangc, Linux).
- DeepWiki: confirmed legalizeTargetBuiltinVar rebase rationale (HLSL zero-based vs Vulkan base-instance-inclusive, #7150).
- Shared learnings: slang-backends-glsl-entry-point-and-varying-legalization; 1795936300087 DrawParameters ungated note.
- Related: #3087 (predecessor, closed), #7150 (introduced the SPIRV-only gate), #14771 (Metal/WGSL base-instance, closed). No duplicate.
