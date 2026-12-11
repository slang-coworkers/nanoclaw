---
type: chain
title: "#15022 GLSL domain shader: per-vertex input array sized by OutputPatch — glslang requires gl_MaxPatchVertices or unsized"
description: TRIAGED+PARKED P2 GLSL-emit bug — 2-PR stack (GLSL-gated unsized array in legalizePatchParam, then Hull/Domain layout emission); wakes on maintainer fix request
---

# #15022 — GLSL domain shader: the input array has the patch size, and glslang requires `gl_MaxPatchVertices` or an unsized array

- Issue: https://github.com/shader-slang/slang/issues/15022 (author jkwak-work, human-set GLSL+bug labels)
- State: **TRIAGED + PARKED 2026-12-10** — wakes on a maintainer fix request (`bot-fix` label or `@nv-slang-bot fix`). Event-driven, no timer.
- Canonical thread: `gh-issue-shader-slang/slang-15022`; owner: slang-triager session.
- Classification: bug / medium / target-emit (GLSL) / P2; Type=Bug set. Not a duplicate (adjacent: #14397 user-authored layout qualifiers, distinct). Triage posted on issue (comment 7602496651).

## Summary

GLSL domain shaders emit each per-vertex input as an array sized by the `OutputPatch` count
(`in vec3 patch_pos_0[3];`); glslang requires tessellation input arrays unsized or sized
`gl_MaxPatchVertices`. No `layout(triangles) in;` is emitted either (the next glslang error).
slangc exits 0 without `-validate-with-downstream-compiler`. Reproduced verbatim on master
2c614dec6; SPIR-V control compiles clean — GLSL-only defect. Hull shaders have the same-class
latent gap (sized InputPatch input, no `layout(vertices=N) out;`).

## Fix (when requested)

2-PR stack:
1. PR1 (~15-30 lines): GLSL-gated unsized array in `legalizePatchParam`
   (slang-ir-glsl-legalize.cpp:3311-3338). The pass is shared with SPIR-V, which NEEDS the sized
   array — gate on GLSL target only. Emitter already prints unsized arrays.
2. PR2 (~80-120 lines): add Stage::Hull/Stage::Domain arms to `emitEntryPointAttributesImpl`
   (slang-emit-glsl.cpp:1534-1799) for execution-mode layout lines; mirror the SPIR-V emitter's
   mapping tables (slang-emit-spirv.cpp:6891-6908 domain, 6538-6559 partitioning, 6798-6810
   topology, 6884-6890 OutputControlPoints).

Rejected: emitter-side `[]` print (consumer-side patch), `gl_MaxPatchVertices` sizing (wrong for
TCS outputs). Full approach analysis, repro commands, and acceptance criteria in the triage memo.

Memo: [triage-memos/triage-15022.md](triage-memos/triage-15022.md)
