---
type: triage
title: "Triage #14974 — Metal MS-texture compute tests hang GPU on macOS CI"
description: Root cause traced to slang-rhi Metal ClearEngine skipping MS pipelines; nil-pipeline/zero-threadgroup dispatch poisons the command buffer.
---

# Triage: shader-slang/slang#14974 — Metal: compute tests for multisample textures hang the GPU on macOS CI

Date: 2026-12-10 | Category: bug | Severity: high | Priority: P2 | Component: slang-rhi Metal backend (runtime), surfaced via target-emit(Metal) generated tests

## What's broken
Four generated Metal compute tests (`gen-types-metal-texture2dms{,array}.slang`, `gen-types-metal-depthtexture2dms{,array}.slang`) hang the GPU on macOS CI (`test-macos-debug-clang-aarch64`): `kIOGPUCommandBufferCallbackErrorHang` (00000003), then `SLANG_RHI_ASSERT_FAILURE` at `metal-command.cpp:28` → abort, test server killed by signal 6. SIMPLE compile tests of the same files pass; other Metal texture compute tests pass. Author: jkwak-work (MEMBER). On master all three TEST lines of the color tests are `DISABLE_TEST:` (8457); depth tests have compute disabled. Open PR #14971 (jkwak) fixes the #8457 signed-coord compile defect and re-gates the four compute tests as `disableComputeTest(14974)` — this issue is the remaining runtime blocker.

## Repro
On a Mac with GPU: `./build/Release/bin/slang-test tests/generated/capabilities/texture/types/gen-types-metal-texture2dms.slang` with the COMPARE_COMPUTE line enabled. NOT reproducible in our container (Linux + L40S, no Metal) — `reproduced` label NOT applied per policy; analysis is static.

## Codebase digest (all verified by reading source)
Chain: harness `tools/render-test/shader-renderer-util.cpp:175-180` — for MS inputs (`sampleCount=two`): `createTexture(textureDesc)` with NO initData, then `clearTexture(...)` → `commandEncoder->clearTextureFloat` (:255) → Metal `CommandRecorder::cmdClearTextureFloat` (`external/slang-rhi/src/metal/metal-command.cpp:317-321`) → `ClearEngine::clearTextureFloat` → `clearTexture` (`metal-clear-engine.cpp:113-153`).
1. `ClearEngine::initialize` (`metal-clear-engine.cpp:29-32`) explicitly `continue`s over `TextureType::Texture2DMS` and `Texture2DMSArray` — no clear pipeline, zero `m_threadGroupSizes` entry. (Why: its clear kernels in `clear-texture.metal` write via compute; Metal forbids writing `texture2d_ms` in compute — DeepWiki corroborates, RWTexture2DMS Metal tests expect E41404.)
2. `clearTexture` uses them unconditionally: `setComputePipelineState(m_clearPipelines[MS][Float].get())` = nil (:122), `threadGroupSize` = {0,0,0} (:126), then `(params.width + 0 - 1) / 0` = integer div-by-zero UB (:145-150), `dispatchThreadgroups` with nil pipeline / zero sizes.
3. Poisoned command buffer errors at execution; completed-handler `addErrorHandler` (`metal-command.cpp:17-31`) prints "Metal command buffer error: …" and `SLANG_RHI_ASSERT_FAILURE` at **line 28** — exact match with the CI log — then abort → signal 6.
Texture creation itself is legal: `metal-utils.cpp:191-193` maps MS types, storage Private. The emission side is fine at runtime: MS `Load` emits `$0.read($1, uint($2))` (`hlsl.meta.slang:5513-5545`); its known defects (signed coord #8457/#12587, `get_width(0)` #12588) are COMPILE-time only and cannot hang a GPU.

## Candidate approaches
### Approach A: slang-rhi Metal — render-pass clear for MS textures (RECOMMENDED)
- Where: `external/slang-rhi/src/metal/metal-command.cpp` (cmdClearTextureFloat/Uint/Sint + DepthStencil route) and/or `metal-clear-engine.cpp`.
- Behaviour delta: clearTexture* on MS types begins a render encoder with `MTLLoadActionClear` (color/depth attachments) instead of the compute ClearEngine; compute clear keeps non-MS types.
- Tradeoffs: fixes the whole class for any rhi client; Metal-correct (only legal MS clear). Fix lands in shader-slang/slang-rhi, then submodule bump in slang. Must respect encoder-boundary discipline (end compute encoder, open render encoder).
- Risk: moderate — encoder state management; validation needs macOS CI.
### Approach B: slang-rhi — guard MS clear with a clean error
- Where: `metal-clear-engine.cpp:113` / command layer. Return SLANG_FAIL / assert with a clear message instead of encoding the nil-pipeline dispatch.
- Behaviour delta: hang → clean, diagnosable failure. Does NOT make tests pass; complement to A or C.
- Risk: low.
### Approach C: harness-side — avoid clearTexture for MS on Metal
- Where: `tools/render-test/shader-renderer-util.cpp:175-180`.
- Behaviour delta: for Metal+MS, fill via an alternate path (e.g. render-pass clear through rhi render encoder, or resolve from a staging texture). Skipping the clear outright breaks `content=one` (expected 12346 needs texel 1.0).
- Tradeoffs: small blast radius, unblocks only these tests; papers over the rhi footgun — any other client clearing MS on Metal still hangs. And a render-pass fill in the harness is basically A done in the wrong layer.
- Risk: low-medium.

## Recommended path (solution brief)
- **Hypothesis**: the hang is not in the emitted MSL but in slang-rhi's Metal texture clear: the harness clears MS textures via compute ClearEngine, which has no MS pipelines, encoding a nil-pipeline/zero-threadgroup dispatch that poisons the command buffer (assert fires at metal-command.cpp:28 as in the CI log).
- **Suspected files**: `external/slang-rhi/src/metal/metal-clear-engine.cpp:29-32,113-153`; `external/slang-rhi/src/metal/metal-command.cpp:17-31,317-321`; harness `tools/render-test/shader-renderer-util.cpp:175-180,214-260`.
- **Repro command**: on macOS+GPU, re-enable COMPARE_COMPUTE in gen-types-metal-texture2dms.slang, run `./build/Release/bin/slang-test tests/generated/capabilities/texture/types/gen-types-metal-texture2dms.slang`.
- **Acceptance criteria**: the four MS Metal compute tests pass on `test-macos-*` CI with their DISABLE_ markers removed; no GPU hang; ideally a clean error (not a hang) for any unsupported clear.
- **Recommended**: Approach A — render-pass (MTLLoadActionClear) clear for MS textures in slang-rhi Metal; only correct-by-construction fix for the whole class. Add B's guard as a complement. C only if a fast CI unblock is wanted before A lands.
- Note for fixer: PR #14971 (open) already flips these tests to the 2-arg `Load(int2, sample)` form and gates compute behind `disableComputeTest(14974)` — coordinate with it; and the fix repo is slang-rhi (vendored submodule), not slang itself.

## Sources
- Local code (all file:line verified by direct read, 2026-12-10).
- DeepWiki: Metal forbids compute writes to MS textures (RWTexture2DMS tests expect E41404); MS Load intrinsic `$0.read($1, uint($2))` forwards signed coord (#8457 compile defect).
- Related: #8457 (OPEN, coord-type compile bug), #12587 (OPEN, reproduced, fixed by open PR #14971), #12588 (OPEN, GetDimensions lod arg, slang-core-module-textures.cpp:278), #8786 (GLSL/vk MS compute disabled), #14125 (GLSL GetSamplePosition), #14946 (PR: validate Metal SIMPLE with Metal compiler).
- Generator: `extras/test-generators/generate-tests-capabilities-texture-types.py:199-210` (`.bug(8457)` / `.disableComputeTest(8457)`), no 14974 marker on master yet (comes with #14971).
