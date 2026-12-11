---
type: triage
---

# Triage: shader-slang/slang#15042 — GLSL: `hitObjectAttributeNV` becomes `hitObjectAttributeEXT`, glslang syntax error

Date: 2026-12-11 | bug | medium | P2 normal | target-emit (GLSL) | duplicate: no (sibling #15041 is a different GLSL extension-name bug, same author)

## What's broken

A miss-shader global declared `layout(location=2) hitObjectAttributeNV vec4 attr;` is emitted to GLSL as
`hitObjectAttributeEXT vec4 attr_0;` with **no** `#extension GL_EXT_shader_invocation_reorder` (nor NV) line.
The bundled glslang rejects it: `syntax error, unexpected VEC4, expecting COMMA or SEMICOLON`.
`slangc` exits 0 without `-validate-with-downstream-compiler`; explicit
`-capability GL_EXT_shader_invocation_reorder` / `GL_NV_shader_invocation_reorder` does not change the output.

## Repro (verified on master 2c6681125, Release slangc)

```
cat > hitattr.slang <<'EOF2'
layout(location = 2) rayPayloadInEXT vec4 payload;
layout(location = 2) hitObjectAttributeNV vec4 attr;
void main() { payload = vec4(1); attr = vec4(1); }
EOF2
slangc -lang glsl hitattr.slang -stage miss -entry main -target glsl -validate-with-downstream-compiler
```
→ emits `hitObjectAttributeEXT` (no SER #extension); glslang error as above. Reproduced verbatim.

## Root cause (facts, source-verified)

- Emit site: `GLSLSourceEmitter::emitVarDecorationsImpl`, `source/slang/emission/slang-emit-glsl.cpp:4069-4077`
  (`kIROp_VulkanHitObjectAttributesDecoration`): prefix `"hitObjectAttribute"`, postfix defaults `"EXT"` (4029),
  `"NV"` iff `getTargetCaps().implies(CapabilityAtom::_GL_NV_shader_invocation_reorder)` (~4073).
  **No `_requireGLSLExtension` call** — contrast the adjacent `IRPerVertexDecoration` branch (4036) which does
  `_requireGLSLExtension("GL_EXT_fragment_shader_barycentric")`.
- Same gap for the `hitObjectEXT`/`hitObjectNV` TYPE emit at `slang-emit-glsl.cpp:3729-3743` (same file).
- glslang gates the keyword on the extension: bundled glslang `Scan.cpp:1966-1970` returns the
  `HITOBJECTATTREXT` token only if non-ES profile, version ≥ 460 AND
  `extensionTurnedOn(E_GL_EXT_shader_invocation_reorder)`; otherwise the word scans as an identifier → the
  "unexpected VEC4" syntax error. NV spelling is gated identically on `E_GL_NV_shader_invocation_reorder`
  (`Scan.cpp:1959-1964`; parser-side `profileRequires` at `glslang_tab.cpp:7455-7456`,
  `ParseHelper.cpp:10776-10781`). Slang already emits `#version 460`, so adding the matching `#extension` line
  makes glslang accept the declaration (verified by glslang source inspection, not executed end-to-end).
- Why SER *functions* don't hit this: `__glsl_extension(GL_EXT_shader_invocation_reorder)` on glsl.meta.slang
  SER decls lowers to `IRRequireTargetExtension` (`core.meta.slang:522`), handled at `slang-emit-glsl.cpp:34-37`.
  A bare global with the qualifier calls no such function, so nothing records the requirement.
- Why `-capability` doesn't help: `trackGLSLTargetCaps` (`slang-code-gen.cpp:286-321`) maps only
  `glsl_spirv_1_x` atoms and ignores the SER GLSL atoms; capability only flips the EXT/NV postfix.
- Not a regression from #11343 (SPIR-V-only change, commit ea11331b6; it flipped glsl-rayMiss CHECKs NV→EXT
  but GLSL emit code was untouched). The missing `#extension` predates it: the NV spelling had the same gap.

## Candidate approaches

### Approach A: require the matching extension at the emit site (RECOMMENDED)
- Where: `slang-emit-glsl.cpp:4069-4077` (attribute qualifier) and `3729-3743` (hitObject type) — call
  `_requireGLSLExtension("GL_NV_shader_invocation_reorder")` / `"GL_EXT_shader_invocation_reorder"` mirroring
  the existing caps branch, exactly like the `pervertexEXT` branch at 4036.
- Behaviour delta: GLSL gains `#extension GL_EXT_shader_invocation_reorder : require` (or NV) when a
  hitObjectAttribute* declaration / hitObject type is emitted.
- Tradeoffs: minimal, local, follows an in-file pattern; extension line is inert for drivers that know it.
- Risk: CHECK churn in glsl-rayMiss/rayGen/rayGenSimple tests; drop their `no-downstream-validation`.
- Size: ~15-25 lines + test updates.

### Approach B: record requirement in GLSL legalize (IR pass)
- Where: `slang-ir-glsl-legalize.cpp:4682-4753` — attach `IRRequireTargetExtension` for modules with the
  decoration; emitter already honors that inst.
- Tradeoffs: requirement travels with IR, but the NV-vs-EXT name is an emit-time target-caps decision; an IR
  pass would need caps access. More machinery for the same result.

### Approach C: map SER GLSL atoms in trackGLSLTargetCaps (`slang-code-gen.cpp:286-321`)
- Makes explicit `-capability GL_*_shader_invocation_reorder` produce the line, but the default (no explicit
  capability) still breaks. Complement to A, not a substitute.

## Recommended path

Approach A, both emit sites. Repro command above. Accept when: emitted GLSL carries the matching
`#extension` line; reporter's repro passes `-validate-with-downstream-compiler`; glsl-rayMiss.slang et al.
lose `no-downstream-validation`; `-capability GL_NV_shader_invocation_reorder` yields the NV qualifier +
`GL_NV_shader_invocation_reorder` extension line.

## Sources

- Local: slang-emit-glsl.cpp 4029/4036/4069-4077/3729-3743; slang-extension-tracker.cpp:7-15;
  slang-code-gen.cpp:286-321; slang-capabilities.capdef:1118-1121, 1378-1394, 1437/1442;
  slang-lower-to-ir.cpp:3300-3302; slang-ir-glsl-legalize.cpp:4682-4753.
- glslang (bundled): Scan.cpp:770/775/1959-1970; glslang_tab.cpp:7455-7456; ParseHelper.cpp:10776-10781.
- Tests: tests/glsl-intrinsic/raytracing/glsl-rayMiss.slang, glsl-rayGen.slang, glsl-rayGenSimple.slang
  (`no-downstream-validation`), ser-ext-all-functions.slang.
- PR #11343 (SPIR-V default-EXT), issue #13774 (SER EXT fused-op spellings, related but distinct).
