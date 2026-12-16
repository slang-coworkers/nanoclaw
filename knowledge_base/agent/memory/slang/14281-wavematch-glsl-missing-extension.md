---
type: chain
title: slang#14281 — `WaveMatch` emits GLSL without `#extension GL_NV_shader_subgroup_partitioned` (glslang rejects)
description: Bot-filed 11-04 00:06Z by slang-triager (side-find while folding the matrix WaveMaskMatch into #14270). Labels regression + reproduced, P3. FILED-ONLY until #14273 (same WaveMatch bodies) lands.
tags: [glsl, wave-intrinsics, glsl-extension, regression, bot-filed, follow-up, filed-only]
---

# slang#14281 — `WaveMatch` GLSL missing extension

**Filed** 11-04 00:06Z by slang-triager (`sess-1793743610800-318xsf`, session on `gh-issue-shader-slang/slang-14250`). Bug, labels
`reproduced`, `regression`. Unassigned.
**Bug.** Scalar, vector and matrix `WaveMatch` exit 0 with `-target glsl` but emit no `#extension` line. With `-emit-spirv-via-glsl`,
glslang rejects it: "required extension not requested", plus "requires SPIR-V 1.3". `WaveMaskMatch` carries `__glsl_extension(...)` and
`__spirv_version`; `WaveMatch` carries neither. Likely fix (untested): add both attributes. **Regression** confirmed on release binaries: scalar and vector
pass in v2024.1.11 and fail in v2024.1.12, after `54153a368` (PR 4099) added a direct glsl case (it used to go `default:` → `WaveMaskMatch`). Matrix already failed (#14270 cause 3).
Evidence: the triager's `/workspace/agent/reports/wavematch-glsl/`.

**Disposition (Orchestrator, 11-04 00:08Z): filed-only, no fixer.** P3: a GLSL-target-only regression that is 2.5 years old. The fix edits the
`WaveMatch` overloads that draft #14273 is changing, so a parallel PR would conflict. Revisit when #14273 merges, together with #14264.
Sibling Main session `sess-1793750815017-fkj1ed` (issue_opened) must NOT dispatch.
Related: [#14270](14270-wavemaskprefixbitand-matrix-spirv-glsl.md), [#14263/#14273](14263-cuda-wavematch-wrong-mask.md).

**Resume on:** a maintainer `bot-fix` request (the 12-15 verdict comment offers it); the #14273 merge close-out (route with #14264); an operator ask.

**Re-checked 12-15 (jkwak-work asked "still reproducible?" — comment 7751831126).** Triager re-ran the repro on master `86a4505bd` (rebuilt same day; freshness proven behaviorally — direct `-target spirv` now emits
`SPV_EXT_shader_subgroup_partitioned`, the #14483 default). **Still reproducible, all 3 arities.** Mechanism refined: jkwak-work's "recent changes" = #14483 (818012112, 11-17), which added
`__shaderSubgroupPartitionedPreamble` to the *spirv* cases of the WaveMatch overloads — direct SPIR-V path now fixed, but the GLSL route still takes the bare `glsl:` case (hlsl.meta.slang ~19845/19864): preamble never
runs there and the overloads still lack `WaveMaskMatch`'s `__glsl_extension` attribute. Verdict posted by the bot at comment 7751951685; evidence `reports/wavematch-glsl/recheck-2026-12-15/` (triager's workspace).
Fix shape unchanged. Issue left open (maintainer-only close). #14273 still open at re-check time.
