---
type: chain
title: "#15040 GLSL buffer-block memory qualifiers emitted twice"
description: GLSL target writes volatile/restrict/coherent both before layout(...) and before buffer; glslang rejects replicated qualifiers. TRIAGED + PARKED 2026-12-11.
tags: [glsl, target-emit, triage, downstream-validation-family]
---

# #15040 — GLSL buffer-block memory qualifiers duplicated

- **Issue**: https://github.com/shader-slang/slang/issues/15040 — open, labels GLSL/bug, author jkwak-work (maintainer).
- **Bug**: `volatile buffer MyBlock { uint data; } inputBuffer;` compiles to `volatile layout(std430, binding = 0) volatile buffer SLANG_ParameterGroup_MyBlock_0_Block` — qualifier written once before `layout(...)` and once before `buffer`. glslang: "replicated qualifiers". slangc exits 0 without `-validate-with-downstream-compiler`.
- **Repro**: `slangc -lang glsl qualifiers.slang -stage compute -entry computeMain -target glsl -validate-with-downstream-compiler` (master 31de23d351).
- **Marker tests**: `tests/glsl/ssboMemoryQualifier.slang`, `tests/glsl/ssboMemberMemoryQualifier.slang` carry `no-downstream-validation` until fixed.
- **Family**: same downstream-validation WIP family as #15021/#15022/#15024/#15027/#15028 (jkwak-work). Likely root site: GLSL emitter parameter-group/block declaration path (slang-emit-glsl.cpp / slang-emit-c-like.cpp) emitting qualifiers at both the block prefix and the `buffer` keyword.
- **Chain**: dispatched to slang-triager on `gh-issue-shader-slang/slang-15040` at 2026-12-11 ~02:12 UTC with `<github-post-authorized />`; 👀 reaction posted (id 737206969). Triage-only — no maintainer fix request.
- **Triage result** (triager report 02:24, verified on GitHub): reproduced on master 2c6681125. All 5 block qualifiers double; member qualifiers fine. IR correct (single IRMemoryQualifierSetDecoration) — pure emission bug. **Root cause**: `emitSSBOHeader` (slang-emit-glsl.cpp:468) writes the qualifiers a second time after `emitGlobalParam` (slang-emit-c-like.cpp:5229) already wrote them. **Recommended fix**: delete the second write at slang-emit-glsl.cpp:468 (1-line + test-only edits; un-mark the two `no-downstream-validation` tests). Alt rejected: suppressing the generic write for SSBO-typed globals duplicates dispatch logic. Classification: bug/medium/target-emit GLSL/P2.
- **GitHub artifact**: triage comment id 7607588058 (nv-slang-bot[bot], 2026-12-11 02:24:35) with repro + "bot-fix label / @nv-slang-bot fix" line. Verified present.
- **State**: TRIAGED + PARKED — wakes on a maintainer fix request (bot-fix label or `@nv-slang-bot fix`).
- **Memo**: [triage-memos/triage-15040.md](triage-memos/triage-15040.md) (71 lines; file:line digest, approaches A/B/C, recommended A). Note from memo: same double-write exists for byte-address buffers (`_emitGLSLByteAddressBuffer:493` → `emitSSBOHeader`), so Approach A fixes both at once; StructuredBuffer and parameter-group paths are unaffected.
