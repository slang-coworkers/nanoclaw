---
type: project
title: "#15003 HLSL: file-scope `static` missing zero-init in SPIR-V"
description: Chain record — init-less file-scope static emits OpVariable with no Initializer (undefined read); triaged+parked 2026-12-10, wakes on maintainer fix request
tags: [slang, hlsl, spirv, zero-init, global-static, chain-record]
---

# #15003 file-scope static zero-init omitted in SPIR-V (TRIAGED + PARKED 12-10)

Issue (pdeayton-nv): HLSL `static uint value;` (no initializer) at file scope
compiles to `%value = OpVariable %_ptr_Private_uint Private` with NO Initializer
operand — SPIR-V Private initial content is undefined; at default opt,
spirv-tools PrivateToLocalPass demotes it to Function storage, still
uninitialized. Expected (DXC): thread with `tid.x == 0` reads 0.

**State 2026-12-10:** triaged and parked awaiting a maintainer fix request
(`bot-fix` label or `@nv-slang-bot fix`). Triage 5-bullet posted on the issue
with `reproduced` label + Issue Type Bug. Reproduced on master
v2026.23.1-71-g2c614dec6. Classification: bug/high/target-emit (SPIR-V)/P2; not
a dup (related: #13137, #14739/#14741, #13435, #11651). No fixer handoff per
policy. Solution brief ready to forward to slang-fixer on a fix request:
[triage memo](triage-memos/triage-15003.md).

**Triager findings (verified on master):**
- Not HLSL-specific: a pure-Slang variant shows the same shape. HLSL/GLSL/WGSL
  targets are safe via target-language zero-init; Metal/CUDA/C++ have the same
  uninitialized-read shape via KernelContext demotion.
- Frontend `lowerGlobalVarDecl` (slang-lower-to-ir.cpp:11744-11763) emits an IR
  init block ONLY for explicit initializers;
  `moveGlobalVarInitializationToEntryPoints`
  (slang-ir-explicit-global-init.cpp:135) skips init-less globals.
- SPIR-V emitter `emitGlobalVar` (slang-emit-spirv.cpp:4087) never passes the
  `initializer` operand of `emitOpVariable` (unused at all 5 call sites).
- Vendored spirv-tools PrivateToLocalPass carries an Initializer along when
  demoting — an emitted OpConstantNull survives to Function storage.

**Recommended fix (triager, Approach A):** SPIR-V emitter passes
`OpConstantNull` as the Initializer operand for init-less Private (and
Function) globals, ~10-20 lines + regression test
(tests/bugs/gh-15003-static-global-zero-init.slang). MUST NOT zero-init
Workgroup/groupshared (HLSL groupshared is explicitly undefined) and watch
IRActualGlobalRate globals. Approach B (producer-side IR zero-init synthesis,
fixes all targets) has much bigger blast radius — anchored on design issue
#13137; Metal/CUDA/C++ same-shape is likely a follow-up issue for the
maintainer.

**Related:** #13137 (design: separate IRGlobalVar storage from init actions),
#14739/PR#14741 (static const array demotion), #13435 (uninit read family),
#11651 (function-static state loss).
