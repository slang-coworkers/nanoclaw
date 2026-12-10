---
type: chain
title: "#14974 Metal multisample texture compute tests hang GPU on macOS CI"
description: Triaged 12-10; suspect slang-rhi MS texture upload path, not the Slang Metal emitter; parked awaiting maintainer fix request
tags: [slang, metal, slang-rhi, macos-ci]
---

# #14974 — Metal `Texture2DMS` compute tests hang macOS CI GPU

- Issue: https://github.com/shader-slang/slang/issues/14974 (jkwak-work, 2026-12-09/10)
- Canonical thread: `gh-issue-shader-slang/slang-14974`; triager dispatched 12-10 00:10Z, 👀 posted.
- Four generated tests (`gen-types-metal-texture2dms{,array}`, `-depthtexture2dms{,array}`) hang the GPU in COMPARE_COMPUTE on macOS CI; `metal-command.cpp:28` assert → signal 6. Compile-only variants pass; other Metal texture-type compute tests pass.

## Triager research digest (12-10, local @ 5725c1be6)

- Emitted MSL for `Load(int2, sample)`: `(texHandle_1).read(int2coord, uint(sample))` — coord not cast to `uint2` (comment claims `read(uint2, uint)`); defs at `hlsl.meta.slang:5513-5545`. GetDimensions emits spurious `get_width(0)`/`get_height(0)` on MS (`slang-core-module-textures.cpp:278`, that is #12588).
- Combined-vector `Load(int3)` overload (`hlsl.meta.slang:5581-5586`) has **no metal** in its require → E36107.
- Related: **PR #14971** (jkwak, Dec 9) casts coord to uint — fixes #12587/#8457, keeps these compute tests disabled for #14974. History: #4158 introduced the Metal MS read intrinsics; #8747 generated the tests (disabled for #8457, now fixed).

## Root cause (triager, static analysis, verified file:line)

The render-test harness creates MS textures with no initData and clears via `clearTextureFloat`
(`tools/render-test/shader-renderer-util.cpp:175-180` → `metal-command.cpp:317-321`) → slang-rhi
Metal ClearEngine, which **skips MS pipelines at init** (`metal-clear-engine.cpp:29-32` — Metal
forbids compute writes to `texture2d_ms`). `clearTexture` then encodes a **nil-pipeline dispatch
with a zero threadgroup size** (div-by-zero UB in count math) → poisoned command buffer → GPU hang
→ completed-handler `SLANG_RHI_ASSERT_FAILURE` at `metal-command.cpp:28` (exact file:line in the CI
log) → signal 6. Emitted MSL exonerated: known MS Load defects are compile-time only.

Solution space: **A (recommended)** — render-pass MS clear (`MTLLoadActionClear`) in slang-rhi
Metal (only legal MS clear; fixes the class; slang-rhi PR + submodule bump). B — guard unsupported
clears to fail cleanly. C — harness-side workaround (papers over the rhi footgun).

## State

TRIAGED + PARKED (12-10 00:20Z). Classification: bug/high/slang-rhi Metal backend/P2; Type=Bug set;
no `reproduced` label (no macOS/Metal here, per policy). Triage comment posted:
https://github.com/shader-slang/slang/issues/14974#issuecomment-7570358088 (id 7570358088) with
the "add `bot-fix` or comment `@nv-slang-bot fix`" line. No handoff, no re-check — the fix request
arrives as a GitHub event. If requested, route the fixer to approach A (slang-rhi render-pass MS
clear), optionally + B guard.
