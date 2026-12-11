---
type: chain
title: "#15027 GLSL mesh: helper writing indices precedes layout(triangles) out;"
description: TRIAGED+PARKED P2 GLSL-emit ordering bug — hoist mesh layout quals to top of TU; wakes on maintainer fix request
---

# #15027 — GLSL mesh shader: helper function writing `gl_PrimitiveTriangleIndicesEXT` comes before `layout(triangles) out;`

- Issue: https://github.com/shader-slang/slang/issues/15027 (author jkwak-work, human-set GLSL+mesh shader+bug labels)
- State: **TRIAGED + PARKED 2026-12-10** — wakes on a maintainer fix request (`bot-fix` label or `@nv-slang-bot fix`).
- Canonical thread: `gh-issue-shader-slang/slang-15027`; owner: slang-triager session.
- Classification: bug / medium / target-emit (GLSL) / P2; `reproduced` label + Issue Type=Bug set by triager. No duplicate.

## Summary

Slang emits the standalone mesh layout lines (`layout(max_vertices=…) out; layout(max_primitives=…) out;
layout(triangles) out;`) immediately before `main` (`emitEntryPointAttributesImpl`, slang-emit-glsl.cpp:1752-1771,
called from `emitSimpleFuncImpl` just before the entry fn header). glslang gates the legality of
`gl_Primitive{Point,Line,Triangle}IndicesEXT` on the output-topology declaration, so any helper function that
writes the indices (emitted before main) trips `cannot be used (output primitive type mismatch)`. slangc exits 0
without `-validate-with-downstream-compiler`. Reproduced on master 2c614dec6 (Release slangc). Blocks jkwak-work's
WIP giving GLSL SIMPLE tests downstream validation (tests/bugs/gh-9918.slang carries `no-downstream-validation`).
SPIR-V unaffected (execution modes live in the structurally-first section).

## Fix (when requested)

Approach A (recommended, ~30-50 emitter lines + regen 7 mesh `.glsl` expected files under
tests/pipeline/rasterization/mesh/): record the three layout lines in the `Stage::Mesh` arm instead of writing
them, flush from a new `GLSLSourceEmitter::emitPreModuleImpl` override (base at slang-emit-c-like.cpp:133) —
`emitModule` runs FIRST and front matter/preModule is PREPENDED (slang-emit.cpp:3289-3345), the same mechanism
that already hoists `#extension GL_EXT_mesh_shader`. Keep `local_size` where it is (glslang doesn't gate on it).
Dedupe identical lines across multi-entry modules. New regression test tests/bugs/gh-15027.slang; gh-9918 drops
`no-downstream-validation` in the author's follow-up. Approach B (emit beside the mesh-output globals) and C
(text post-process) rejected — layer violation / hack.

## Artifacts

- Triage comment on the issue: bot comment id 7602493919 (5-bullet + fix sketch + fix-request instructions)
- [triage memo](triage-memos/triage-15027.md)
- Repro file left by triager: `/workspace/agent/issues-15027/mesh.slang` (verbatim from issue)
