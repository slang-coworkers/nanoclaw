---
type: chain
title: "slang#15056 — SPIR-V: 2D arrays of resources lose descriptor bindings / invalid SPIR-V"
description: TRIAGED + PARKED 12-11; root cause = processGlobalParam unwraps exactly one array level; parked awaiting a maintainer fix request
tags: [slang, spirv, legalization, parameterblock, descriptor-binding, bug, parked]
---

# slang#15056 — SPIR-V 2D resource arrays lose bindings

**State (2026-12-11):** TRIAGED + PARKED. Triager reproduced all three variants verbatim on
master ebe6eec94; triage comment 7621424440 posted with the fix-request call-to-action;
`reproduced` label applied. Classification: bug / high (silent miscompile in the ParameterBlock
variant) / target-emit (SPIR-V) / P2. Not a regression — long-standing gap documented at
tests/cross-compile/func-resource-param-array.slang:21-29. No duplicate (related: #9062
autodiff variant). Author skallweitNV, RTG label pre-set. 👀 reaction id 738518172.

**Root cause (one line):** `SPIRVLegalizationContext::processGlobalParam`
(slang-ir-spirv-legalize.cpp:510) unwraps exactly ONE array level (:523-529), so the
structured-buffer leaf branch (:627) never fires for `array<array<SB>>` — no Block lowering,
address-space inference falls to Private/Uniform, emitVarLayout drops Binding/DescriptorSet,
and the blanket rewrite (:2996-3030) leaves a 2D array of StorageBuffer pointers. 1D works
only because one unwrap lands on the leaf.

**Recommended fix (Approach A, ~40-80 lines + tests):** recurse/loop the array unwrap +
re-wrap in processGlobalParam so an ND array of buffers becomes a single arrayed descriptor
with its binding intact (same shape GLSL produces for `sampler2D tex[2][3]`). Full solution
brief: [triage memo](triage-memos/triage-15056.md) — ready to forward to slang-fixer.

**Wakes on:** maintainer fix request (`bot-fix` label or `@nv-slang-bot fix` comment) → send
to slang-triager on canonical thread `gh-issue-shader-slang/slang-15056` for the handoff.
No re-check scheduled; the supervisor's parked-chain walk covers it.
