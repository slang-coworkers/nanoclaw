---
type: triage
---
# Triage: shader-slang/slang#15027 — GLSL mesh shader: helper writing indices precedes `layout(triangles) out;`, glslang rejects it
Date: 2026-12-10 | bug | medium | P2 | target-emit (GLSL)

## What's broken
For a GLSL mesh shader, Slang emits the standalone layout lines (`layout(max_vertices=…) out; layout(max_primitives=…) out; layout(triangles) out;`) immediately before `main`. glslang gates the legality of `gl_Primitive{Point,Line,Triangle}IndicesEXT` on the output-primitive-topology declaration, so any helper function that writes the indices (emitted before main) uses the builtin "before" the layout declaration and glslang rejects it: `'gl_PrimitiveTriangleIndicesEXT' : cannot be used (output primitive type mismatch)`. `slangc` exits 0 unless `-validate-with-downstream-compiler` is passed. Blocks jkwak-work's WIP to give GLSL SIMPLE tests downstream validation (tests/bugs/gh-9918.slang carries `no-downstream-validation` there).

## Repro (confirmed on master 2c614dec6, Release slangc)
File /workspace/agent/issues-15027/mesh.slang (copy of issue repro).
```
/workspace/agent/slang/build/Release/bin/slangc mesh.slang -target glsl -stage mesh -entry meshMain -validate-with-downstream-compiler
# exit 2, glslang errors; without the flag: exit 0, GLSL written
```
Emitted order (out.glsl): extension → `gl_MeshVerticesEXT` block + `gl_PrimitiveTriangleIndicesEXT` globals → helper `writeTriangle_0` → `layout(local_size_x=3…) in; layout(max_vertices=3) out; layout(max_primitives=1) out; layout(triangles) out;` → main. Variant with the helper also writing vertices fails identically (only the indices builtin is gated).

## Codebase digest
- Mesh layout lines: `GLSLSourceEmitter::emitEntryPointAttributesImpl`, source/slang/emission/slang-emit-glsl.cpp:1534; mesh case at ~1752 (max_vertices 1755, max_primitives 1761, topology 1765-1770); `layout(local_size…)` via `emitLocalSizeLayout` lambda 1543-1572 for Compute/Mesh/Amplification.
- Called from `CLikeSourceEmitter::emitSimpleFuncImpl` (slang-emit-c-like.cpp:4075→4083) — i.e. just before the entry fn header, after all globals/helpers.
- `gl_PrimitiveTriangleIndicesEXT` global: `_maybeEmitGLSLBuiltin` slang-emit-glsl.cpp:1258-1274 (indices at 1271-1273; mesh-vertex block 1249-1256); name picked in `getMeshOutputIndicesSystemValueInfo` slang-ir-glsl-legalize.cpp:423.
- Legalization lifts mesh decorations onto the entry func: `legalizeMeshOutputParam` slang-ir-glsl-legalize.cpp:3608; copies IRMeshOutputDecoration→func at 4190-4201; `IROutputTopologyDecoration` from `[outputtopology]` in lower-to-ir (slang-lower-to-ir.cpp:14810-14823). All layout data is on `irFunc` at emit time.
- **Key flow fact:** slang-emit.cpp:3289 `emitModule` runs FIRST (globals+functions+entry attrs), then front matter/prelude/`emitPreModule` (3323/3345) are PREPENDED. So anything collected during module emit can be printed at the top of the file (this is how `#extension GL_EXT_mesh_shader` already gets hoisted). `emitPreModuleImpl` = slang-emit-c-like.cpp:133.
- SPIR-V unaffected: execution modes (slang-emit-spirv.cpp:6813/6835/6846) live in the structurally-first section.
- Tests: gh-9918 is the only GLSL mesh test with a helper touching OutputIndices. 7 expected `.glsl` files under tests/pipeline/rasterization/mesh/ (hello, component-write, nested-component-write, passing-outputs, primitive-output, swizzled-store, hlsl-syntax) contain the layout lines and would need regeneration if ordering changes. geometry-shader.slang.glsl is Stage::Geometry — unaffected if the hoist is mesh-only.

## Candidate approaches
### A (recommended): collect mesh layout quals during emit, flush before module code
- Where: record instead of write in the `Stage::Mesh` arm of `emitEntryPointAttributesImpl` (slang-emit-glsl.cpp:1752-1771); flush in a GLSL `emitPreModuleImpl` override (currently only base exists, slang-emit-c-like.cpp:133) or in `emitFrontMatterImpl` (slang-emit-glsl.cpp:3421). Dedupe identical lines across multiple mesh entries in one module.
- Behaviour delta: `layout(max_vertices)/max_primitives/topology out;` move from just-before-main to the top of the file (after extensions, before all globals/functions). Keep `local_size` where it is — glslang doesn't gate on it, and leaving it avoids touching every compute/mesh test expectation.
- Tradeoffs: principled (matches GLSL semantics: standalone layout quals are translation-unit scope; mirrors SPIR-V's execution-mode section); covers point/line topology variants and any future topology-gated builtin; needs the 7 expected `.glsl` files regenerated.
- Risk: low; reordering only. Multi-entry modules with conflicting topologies were already invalid GLSL; dedupe keeps it no worse.
### B: emit the three layout lines right before the mesh-output globals
- Where: global-param emission path / `_maybeEmitGLSLBuiltin` (slang-emit-glsl.cpp:~1258), before the indices global.
- Behaviour delta: same ordering guarantee (globals precede functions in emit actions).
- Tradeoffs: smaller diff; but puts entry-point execution-mode qualifiers in the wrong layer, relies on globals-before-functions ordering staying true, and needs care when several mesh outputs exist.
- Risk: ordering fragility; layer violation.
### C: text-level post-process of emitted GLSL
- Rejected: hack, defeats the emitter's structure.

## Recommended path (solution brief)
- Approach A. Hypothesis: emitting the mesh output-layout qualifiers (`max_vertices`, `max_primitives`, topology) at the top of the translation unit — after `#extension` lines, before all globals and function definitions — satisfies glslang's declaration-before-use rule for `gl_Primitive*IndicesEXT` with no IR changes.
- Suspected files: source/slang/emission/slang-emit-glsl.cpp:1534 (Stage::Mesh arm ~1752-1771) — record lines into a member; flush from a new `GLSLSourceEmitter::emitPreModuleImpl` override (base at slang-emit-c-like.cpp:133); prepending flow at source/slang/slang-emit.cpp:3289-3345 confirms timing.
- Repro command: see above (must pass WITH `-validate-with-downstream-compiler`).
- Accept when: emitted GLSL has the three layout lines before every function definition; repro validates clean under glslang; point/line topology variants likewise; 7 mesh `.glsl` expected files regenerated; new regression test tests/bugs/gh-15027.slang (filecheck: layout lines precede the helper fn); gh-9918 can drop `no-downstream-validation` in the author's follow-up.
- Size: ~30-50 changed lines in the emitter + regenerated expected files (test lines don't count). Single PR, no stack.

## Sources
- DeepWiki: qualifiers are emitted with the entry-point function; no existing front-matter mechanism for entry-point layout decls; no documented TODOs on mesh GLSL ordering or glslang validation.
- Shared wiki: slang-backends-glsl-entry-point-and-varying-legalization.md; slang-backends-spirv-entry-points-varyings-and-execution-modes.md.
- Dupe search: none (gh-3872 unrelated, closed).
- Author: jkwak-work (maintainer); blocks his GLSL downstream-validation WIP for gh-9918.
