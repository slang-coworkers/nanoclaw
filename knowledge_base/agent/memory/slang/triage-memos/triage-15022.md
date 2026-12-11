---
type: triage
---
# Triage: shader-slang/slang#15022 — GLSL domain shader: input array has patch size; glslang requires gl_MaxPatchVertices or unsized
Date: 2026-12-10 | bug | severity: medium | P2 | component: target-emit (GLSL) | duplicate: no (adjacent: #14397)

## What's broken
For a GLSL domain (tess eval) shader, slangc emits each per-vertex input as an array sized by the OutputPatch count: `in vec3 patch_pos_0[3];`. glslang rejects any tessellation input array size other than `gl_MaxPatchVertices` or unsized (`[]`). Also no `layout(triangles) in;` is emitted (next glslang error). slangc exits 0 without `-validate-with-downstream-compiler`.

## Repro (verified on master 2c614dec6, Release build)
```
slangc domain.slang -target glsl -stage domain -entry domainMain -validate-with-downstream-compiler
# glslang: 0(2): error : '[]' : tessellation input array size must be gl_MaxPatchVertices or implicitly sized ; EXIT=2
# without the flag: EXIT=0, emits `in vec3 patch_pos_0[3];` and no layout(triangles) in;
```
domain.slang = issue repro verbatim (OutputPatch<PerVertex,3>, [domain("tri")], unused PatchConstant DCE'd).
Control: `-target spirv` compiles clean (EXIT=0) — GLSL-only defect.
Latent same-class: hull shader also emits `in vec3 ip_pos_0[3];` (InputPatch input) and `out vec3 ...[3];` with NO `layout(vertices=3) out;` — TCS is equally invalid GLSL today.

## Codebase digest (file:line)
- Array sizing: source/slang/ir-passes/slang-ir-glsl-legalize.cpp:3311-3338 `legalizePatchParam` — builds `getArrayType(elemType, patchType->getElementCount())` (sized) then `createGLSLGlobalVaryings`; hardcoded `Stage::Hull` at :3331 (comment: stage doesn't matter hull/domain).
- Pass serves GLSL + SPIRV + SPIRVAssembly: source/slang/slang-emit.cpp:2501-2518. SPIR-V NEEDS the sized array (validates fine) — fix must be GLSL-only.
- IR patch type: IRHLSLPatchType operand(1)=count (source/slang/ir/slang-ir.h:1483-1488); from AST via lower-to-ir/slang-lower-to-ir.cpp:3051.
- Emitter prints sized IRArrayType verbatim; unsized arrays already supported: slang-emit-c-like.cpp:186, 476-479. Unsized-IR-array precedent inside the same pass: shared system-value varying path uses getArrayType(...,0).
- Missing layout lines: GLSLSourceEmitter::emitEntryPointAttributesImpl slang-emit-glsl.cpp:1534-1799 — arms for Geometry/Pixel/Compute/Mesh only; NO Stage::Hull/Stage::Domain arm at all. IRDomainDecoration/IRPartitioningDecoration/IROutputTopologyDecoration/IROutputControlPointsDecoration all reach IR (lower-to-ir.cpp:14798-14833) but GLSL never reads them.
- Mapping tables to mirror: SPIR-V emitter slang-emit-spirv.cpp:6891-6908 (domain→Triangles/Quads/Isolines), 6538-6559 (partitioning), 6798-6810 (topology), 6884-6890 (OutputControlPoints→OutputVertices).
- glslang rule: external/glslang ParseHelper.cpp:768-773 — TCS+TES non-patch varying-in arrays must be unsized or gl_MaxPatchVertices.
- Prior art: docs/generated/tests/_meta/findings/glsl-domain-shader-patch-input-array-size.yaml documented this exact bug 2026-08-05.
- Tests: tests/glsl/tessellation-patch-constant-*.slang (5), tests/language-feature/execution-model/tessellation-emission.slang — none filecheck the input-array decl or layout lines; on master they carry no no-downstream-validation marker (author's in-flight slang-test PR adds them; glsl validation not yet wired in slang-test per tools/slang-test/README.md:342-346).

## Candidate approaches (fix 1: array size)
### Approach A: GLSL-gated unsized array in legalizePatchParam (RECOMMENDED)
- Where: slang-ir-glsl-legalize.cpp:3320-3322; when target==GLSL build unsized array type (getArrayType(elem) / IRUnsizedArrayType), keep sized for SPIR-V.
- Behaviour delta: `in vec3 patch_pos_0[];` for domain inputs and hull InputPatch inputs; glslang implicitly sizes. SPIR-V unchanged.
- Tradeoffs: target-legalization layer owns target constraint (principled); emitter already prints unsized arrays; IR loses patch size on GLSL path only (nothing downstream consumes it — per-vertex dims must stay arrayed, indices are dynamic).
- Risk: low. Verify no varying-split/location logic depends on the size (locations aren't consumed by per-vertex dims).
### Approach B: emitter-side print `[]` for sized-array VaryingInput at Hull/Domain stage
- Where: slang-emit-glsl.cpp varying emission. Zero IR change, but consumer-side patching smell; must heuristically distinguish tessellation per-vertex inputs from other arrayed varyings (GS inputs). Inferior.
### Approach C: emit gl_MaxPatchVertices as the size
- Works for inputs only, wrong for TCS outputs (must equal vertices count), more plumbing for zero gain over unsized. Ruled out.

## Fix 2: Hull/Domain execution-mode layout emission (independent, same issue)
- Add Stage::Domain arm in emitEntryPointAttributesImpl: `layout(<triangles|quads|isolines>[, <equal_spacing|fractional_even|fractional_odd>][, <cw|ccw|point_mode>]) in;` from Domain/Partitioning/OutputTopology decorations.
- Add Stage::Hull arm: `layout(vertices = N) out;` from IROutputControlPointsDecoration (HLSL puts the rest on hull; GLSL puts primitive/spacing/winding on TES only).
- ~80-120 lines incl. mapping helpers + filecheck updates.

## Recommended path
Stack of 2 PRs (each < ~150 lines):
1. PR1: Approach A (unsized tessellation input arrays for GLSL) — fixes the reported glslang error. ~15-30 lines + test filecheck updates + a new validate-with-downstream test.
2. PR2: Fix 2 (Hull/Domain layout emission) — fixes the "next error". ~80-120 lines + tests.
Repro/accept command: `slangc <repro> -target glsl -stage domain|hull -entry <ep> -validate-with-downstream-compiler` → exit 0.
Acceptance: emitted GLSL has unsized per-vertex input arrays + correct layout lines; domain AND hull repros validate; SPIR-V output byte-identical; existing tessellation tests' filechecks updated.

## Sources
- Local code read (subagents), DeepWiki Q&A (shared GLSL/SPIRV legalization; layout-qualifier checker path), glslang ParseHelper rule, #14397 (adjacent, distinct), prior findings YAML 5634a0ea1b.
