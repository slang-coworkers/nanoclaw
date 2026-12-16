---
type: chain-record
title: "#15170 — HLSL `select` between two textures crashes slangc"
description: Triaged + parked 12-15; IRBuilder with no insert location in legalizeNonVectorCompositeSelect → null getFunc() assert/segfault
tags: [slang, issue, triaged, parked, target-emit, ir-pass]
---

# #15170 — HLSL `select` between two textures crashes slangc

**State:** TRIAGED + PARKED (2026-12-15). Chain: webhook → triage dispatch (my session
`sess-1797316399667-c68qig` on canonical thread) → slang-triager; triage complete, posted,
parked event-driven — wakes on a maintainer fix request (`bot-fix` label or
`@nv-slang-bot fix`); live triager session owns the handoff.

- **Issue:** https://github.com/shader-slang/slang/issues/15170 — author csyonghe
  (maintainer, self-assigned — not a stand-down). `reproduced` label + Issue Type Bug
  applied by triager.
- **Triage comment:** posted 2026-12-15T06:49:05Z (verified live, nv-slang-bot[bot]).
- **Classification:** bug / high / P2 / target-emit (HLSL) + IR-pass. Not a regression —
  `legalizeNonVectorCompositeSelect` latent-broken since #7594 (2023); the resource-selection
  feature just exposed it on HLSL. No duplicate (family: #14101, #14358, #14646-closed-SPIRV-twin).
- **Repro:** `select(cond, texA, texB)` with `-target hlsl` → SIGSEGV / 0xC0000005, no
  output (spirv/metal/wgsl compile). Verified on fresh master build `2026.13.1-50-g3649fb982`
  (Release SIGSEGV; Debug assert `slang-ir.cpp` `f && "Expected function"`, line 6759/6723
  drift). NOT resource-specific: any composite (non-scalar/vector/matrix) select surviving
  to emit crashes HLSL the same way (struct-select repro also verified).
- **Mechanism (verified by `-dump-ir-before legalizeNonVectorCompositeSelect`):**
  HLSL-only pass `legalizeNonVectorCompositeSelect` (slang-emit.cpp:637-639 sets flag,
  :1792-1802 runs pass) → `IRBuilder builder(module)` with no insert location
  (slang-ir-legalize-composite-select.cpp:56) → `legalizeCompositeSelect` (:24) →
  `emitIfElseWithBlocks` → null `getFunc()` → assert (Debug) / null-deref (Release).
  Khronos targets dodge via `specializeResourceSelections` (isKhronosTarget gate,
  slang-ir-specialize-resource-selections.cpp:2714); Metal/WGSL emit resource selects natively.
- **Recommended fix (Approach A):** `builder.setInsertInto(select)` before the rewrite —
  ~1-3 lines, fixes the whole class (resources AND structs). Deciding experiment: DXC
  acceptance of the emitted Texture2D-typed local. If DXC rejects → Approach B (widen
  Khronos resource-selection specialization gate to HLSL, medium-high risk) or C (graceful
  56019-style diagnostic — the issue's fallback expectation). Single PR, <20 lines + tests.
- **Tests to extend:** `tests/spirv/resource-selection-effects-runtime.slang` /
  `-independent-runtime.slang` crash with `-target hlsl` today; add HLSL compile tests for
  texture- and struct-select.

**Resume rule:** only on `github.fix_requested` for this issue — forward the solution brief
([triage memo](triage-memos/triage-15170.md)) to slang-fixer; no polling, no re-check task.
