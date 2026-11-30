---
type: issue
title: "slang#14766 — GLSL: fp8 types pass the capability check and ICE the emitter (E99999)"
description: Bot-filed TERMINAL from the GPU-host targets=all sweep; capability-boundary fix needed (E36107 at check, like #14159/#14186 family); filed-only, no triage chain
tags: [slang, glsl, fp8, capability-check, ice, filed-only]
---

# slang#14766 — GLSL fp8 capability-check gap → emitter ICE

**Status:** TERMINAL filing (bot-authored 11-29, label `reproduced`). No triage
chain dispatched — the body IS the triage report (master sha, repro commands,
root cause, crash-site line refs). Do not re-dispatch on later `issue_opened`
echoes.

**Origin.** GPU-host verification sweep for the `targets=all` activation
(#14662, merged 11-20): three newly-activated fp8/substandard-fp `(glsl)` rows
ICE on a Vulkan-capable host (`scalar-fp8.slang`, `substandard-fp-folding.slang.1`,
`dynamic-dispatch-substandard-float.slang`). CI-blind — those legs are
`ignored` on hosted runners (see #14670), so master stays green.

**Substance.** `FloatE4M3`/`FloatE5M2` declare `[require(spvFloat8EXT)]
[require(cuda_sm_8_9)]`; the `cuda_sm_8_9` alias admits `glsl`, so capability
check passes and the type reaches the GLSL emitter, which has no fp8 handling:
`emitSimpleType` unhandled type (`slang-emit-glsl.cpp:3868`), GLSL type prefix
(`:1212`), unexpected IR opcode (`slang-emit-c-like.cpp:2501`). Constant-folded
scalar uses compile fine; anything keeping the fp8 type (or vector of it) alive
in emitted code ICEs.

**Fix direction (per body, from #14159's discussion):** reject fp8 at the
capability boundary with a clean E36107-style diagnostic, as GLSL already
does for cooperative-matrix usage — not emitter patches. Same family:
#14159 (Metal), #14186 (WGSL), #14690 (macOS/Metal coopmat E36107).

**Watch for:** maintainer comment choosing/confirming the capability-boundary
direction → unblocks a fixer chain. Distinct from the same run's fp8 CUDA PTX
failures (host driver baseline) and the coopmat capability-overclaim rows
(filed separately).
