---
type: chain
title: "#15023 GLSL: IsHelperLane() emits gl_HelperInvocation(), and glslang rejects it"
description: Triaged 2026-12-10, parked awaiting maintainer fix request; recommended fix = one-line spelling change to helperInvocationEXT in hlsl.meta.slang:19808.
tags: [slang, triage, parked, glsl-emit]
---

# #15023 — GLSL: `IsHelperLane()` emits `gl_HelperInvocation()`, and glslang rejects it

- Issue: https://github.com/shader-slang/slang/issues/15023 (author jkwak-work, opened 2026-12-10)
- Canonical thread: `gh-issue-shader-slang/slang-15023`; triage chain owner: slang-triager.
- State: **parked for direction** — triage posted (issue comment 7602429407), Issue Type set to Bug (was blank), human labels (GLSL, bug) untouched, no fix request yet. A maintainer `bot-fix` label or `@nv-slang-bot fix` comment arrives as a webhook; no re-check scheduled.

## Triage result (slang-triager, 2026-12-10)

- Classification: bug / medium / target-emit (GLSL) / P2, not a duplicate.
- Reproduced on master 2c614dec6: GLSL output calls `gl_HelperInvocation()` — a reserved `gl_` name and actually a built-in fragment-input *variable*, not a function; glslang rejects it under `-validate-with-downstream-compiler`. The `#extension GL_EXT_demote_to_helper_invocation : require` line is already emitted correctly.
- Root cause: the GLSL arm of the decl spells `__intrinsic_asm "gl_HelperInvocation"` (hlsl.meta.slang:19808); `CLikeSourceEmitter::emitIntrinsicCallExprImpl` (slang-emit-c-like.cpp ~:2297-2327) appends `()` to ordinary asm names.
- Recommended fix (Approach A): change the spelling to `helperInvocationEXT` (glslang provides `helperInvocationEXT()` gated on exactly the already-required extension; matches `traceRayEXT`/`executeCallableEXT` precedent) + update the baked-in `//GLSL:` check at tests/hlsl-intrinsic/helper-lane.slang:12. ~2 lines. Repo-wide grep confirms those are the only two `gl_HelperInvocation` occurrences.
- Rejected: (B) emit bare `gl_HelperInvocation` variable (needs emitter change; not valid in desktop GLSL 450); (C) emitter-side special case (unprincipled consumer patch).

Raw triage memo (fixer handoff source): [15023-triage-memo.md](15023-triage-memo.md).
