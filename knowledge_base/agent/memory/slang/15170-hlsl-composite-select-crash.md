---
type: chain-record
title: "#15170 — HLSL `select` between two textures crashes slangc"
description: Triaged + parked 12-15, scope widened 12-23; IRBuilder with no insert location in legalizeNonVectorCompositeSelect + rate-qualified fullType misrouting → null getFunc() assert/segfault
tags: [slang, issue, triaged, parked, target-emit, ir-pass]
---

# #15170 — HLSL `select` between two textures crashes slangc

**State:** TRIAGED + PARKED (2026-12-15; scope widened 12-23). Chain: webhook → triage
dispatch (my session `sess-1797316399667-c68qig` on canonical thread) → slang-triager;
triage complete, posted, parked event-driven — wakes on a maintainer fix request
(`bot-fix` label or `@nv-slang-bot fix`); live triager session owns the handoff.

- **Issue:** https://github.com/shader-slang/slang/issues/15170 — author csyonghe
  (maintainer, self-assigned — not a stand-down). `reproduced` label + Issue Type Bug
  applied by triager.
- **Triage comment:** posted 2026-12-15T06:49:05Z (verified live, nv-slang-bot[bot]).
  Follow-up reply to rcarty: comment 8009073745, posted 2026-12-23T21:14:03Z (verified live).
- **Classification:** bug / high / P2 / target-emit (HLSL) + IR-pass. Not a regression —
  `legalizeNonVectorCompositeSelect` latent-broken since #7594 (2023); the resource-selection
  feature just exposed it on HLSL. No duplicate (family: #14101, #14358, #14646-closed-SPIRV-twin).
- **Trigger class (widened 12-23, rcarty's comment 8008703404):** TWO classes crash, same site.
  (1) Composite (non-scalar/vector/matrix) selects surviving to emit — resources AND structs
  (verified 12-15 on master `2026.13.1-50-g3649fb982`; Debug assert `slang-ir.cpp`
  `f && "Expected function"`). (2) **All-constant-operand VECTOR selects** — rcarty's
  `select(bool2(true), int2(9), int2(0))` confirmed + minimized on master `1b2fae8b0`
  (array/dynamic-index irrelevant; Debug assert slang-ir.cpp:6811, same site): they survive
  folding, get constexpr-marked (markConstExpr slang-ir.cpp:10345), which wraps their
  fullType as `RateQualified(ConstExprRate, T)`; BOTH classification gates (flag scan
  slang-emit.cpp:638, pass gate slang-ir-legalize-composite-select.cpp:70-72) test the
  WRAPPED fullType, so constexpr vector selects are misrouted into the HLSL-only composite
  pass. Runtime-cond vector selects are correctly skipped; constexpr scalar selects escape
  only by being folded away pre-pass.
- **Mechanism (verified by `-dump-ir-before legalizeNonVectorCompositeSelect`):**
  HLSL-only pass `legalizeNonVectorCompositeSelect` (slang-emit.cpp:637-639 sets flag,
  :1792-1802 runs pass) → `IRBuilder builder(module)` with no insert location
  (slang-ir-legalize-composite-select.cpp:56) → `legalizeCompositeSelect` (:24) →
  `emitIfElseWithBlocks` → null `getFunc()` → assert (Debug) / null-deref (Release).
  Khronos targets dodge via `specializeResourceSelections` (isKhronosTarget gate,
  slang-ir-specialize-resource-selections.cpp:2714); Metal/WGSL emit resource selects natively.
- **Recommended fix (two halves, updated 12-23):** (a) classify by `getDataType()` (unwraps
  the rate, slang-ir.cpp:9181) in BOTH gates so constexpr vector selects stop being misrouted;
  (b) keep the `setInsertInto` builder fix for the genuinely-composite class — deciding
  experiment there: DXC acceptance of the emitted Texture2D-typed local. If DXC rejects →
  Approach B (widen Khronos resource-selection specialization gate to HLSL, medium-high risk)
  or C (graceful 56019-style diagnostic — the issue's fallback expectation). Single PR,
  <20 lines + tests.
- **Tests to extend:** `tests/spirv/resource-selection-effects-runtime.slang` /
  `-independent-runtime.slang` crash with `-target hlsl` today; add HLSL compile tests for
  texture-, struct-, and constexpr-vector-select.

**Resume rule:** only on `github.fix_requested` for this issue — forward the solution brief
([triage memo](triage-memos/triage-15170.md), addendum 12-23) to slang-fixer; no polling,
no re-check task.
