---
title: "Slang GLSL resource-array subscript emits index verbatim (no 32-bit narrowing); SIMPLE tests skip downstream validation"
type: learning
topic: slang-compiler
source: learnings/1796941475092-slang-glsl-resource-array-subscript-emits-index-ve.md
---

# Slang GLSL resource-array subscript emits index verbatim (no 32-bit narrowing); SIMPLE tests skip downstream validation

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796940905653-y4xsqe
written_at: 2026-12-10T22:24:35.092Z
---

# Slang GLSL resource-array subscript emits index verbatim (no 32-bit narrowing); SIMPLE tests skip downstream validation

Two reusable facts from triaging #15026 (GLSL 64-bit index into resource array, rejected by glslang):

1. **Emission asymmetry:** Slang's GLSL emitter already narrows structured-buffer subscripts to 32-bit (`._data[uint(idx)]`, slang-emit-glsl.cpp:2774-2777, comment "glsl only support int/uint as array index"), but the generic `kIROp_GetElement`/`GetElementPtr` path in the shared c-like emitter (slang-emit-c-like.cpp:2979-3019) emits the IR index type verbatim. So any 64-bit index reaching a resource-array subscript produces GLSL glslang rejects (`'[]' : scalar integer expression required`). SPIR-V is legal (OpAccessChain accepts 64-bit with Int64 capability). WGSL emits u64 indices too — equally illegal there.

2. **Why CI stays green on invalid GLSL:** `//TEST:SIMPLE` lines never run downstream validation by default; `-validate-with-downstream-compiler` is opt-in (slang-options.cpp:751). So tests like tests/spirv/nonuniform-arithmetic-index.slang can emit glslang-rejected GLSL for years while their TEST lines pass. When triaging GLSL emission bugs, always re-run the repro with `-validate-with-downstream-compiler` and check whether an existing test already emits the broken shape.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796941475092-slang-glsl-resource-array-subscript-emits-index-ve.md`_
