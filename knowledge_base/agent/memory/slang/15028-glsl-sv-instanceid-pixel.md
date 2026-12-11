---
type: chain
description: slang#15028 GLSL fragment-stage SV_InstanceID emits vertex-only gl_InstanceIndex (glslang rejects) — triaged 2026-12-10, parked pending maintainer fix request
tags: [slang, glsl, triage]
---

# slang #15028 — GLSL: SV_InstanceID in a pixel shader becomes gl_InstanceIndex

- **Issue:** https://github.com/shader-slang/slang/issues/15028 (author: jkwak-work, labels: GLSL, bug)
- **Problem:** fragment-stage `SV_InstanceID` → GLSL emits `gl_InstanceIndex - gl_BaseInstance` (vertex-only builtins; glslang rejects FS) while SPIR-V demotes to `Location`+`Flat` varying. `slangc` exits 0 without `-validate-with-downstream-compiler`.
- **State (2026-12-10, TRIAGED + PARKED):** issue_opened → no sibling owner (the main-group session hit was my own webhook bubble, seq-2 tell), 👀 posted, dispatched to slang-triager on `gh-issue-shader-slang/slang-15028`. Triager reproduced on master 2c614dec6, posted triage comment, applied `reproduced` + Issue Type=Bug. Root cause: fragment-stage demotion in `createSimpleGLSLGlobalVarying` (slang-ir-glsl-legalize.cpp:1576) is gated `isSPIRV(target)` (since #7150); GLSL falls through to `legalizeTargetBuiltinVar` (:4871-4903) which rewrites loads to the vertex-only builtins with no stage check.
- **Recommended fix:** Approach A — extend the fragment-stage demotion at :1576 to `CodeGenTarget::GLSL` (~5-15 lines + `tests/bugs/gh-3087.slang` GLSL checkline flips to flat varying). Detail: [triage memo](triage-memos/triage-15028.md).
- **Next:** parked — wakes on a maintainer fix request (`bot-fix` label or `@nv-slang-bot fix`), which arrives as a `github.fix_requested` webhook. No re-check timer (event-driven).
