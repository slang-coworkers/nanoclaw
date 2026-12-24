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

**Addendum (2026-12-24, comment 8014601166 by g-whiz):** NOT a fix request (no bot mention
in the live comment, no `fix_requested`). Triage-update pass COMPLETE (triager, verified on
master; delta comment 8014712968 posted confirming g-whiz, first triage comment left intact):
- Scope WIDENED: ND arrays of structured buffers AND textures (VUID 04655, `UniformConstant`
  array-of-arrays; Slang's embedded validator catches it) AND ConstantBuffers (array-of-arrays
  of `Uniform` pointers, fails even spv1.5 — the #4472 case; its old assert was silently
  defused into invalid output by the blanket type-use rewrite) all miscompile. 1D passes.
- **Approach A (re-wrap) WITHDRAWN** — Vulkan VUID-StandaloneSpirv-Uniform-06807 caps arrays
  around Block/opaque types at ONE level (arr<arr<Block,2>,2> rejected for vulkan1.2/1.3,
  accepted spv1.5). **Flatten path (former Approach B, csyonghe's #4472 suggestion) is now
  recommended:** ND→1D + combined linear indices, SPIR-V-scoped, all resource leaf kinds,
  ~100-200 lines, likely 2-step stack (buffers → textures/cbuffers). Layout needs no change.
Forwarded to the triager (msg 17); triager verified + corrected the public record and the
shared learning. Memo revised in place (memory/slang/triage-memos/triage-15056.md). Chain
remains parked — wakes on a maintainer fix request.
