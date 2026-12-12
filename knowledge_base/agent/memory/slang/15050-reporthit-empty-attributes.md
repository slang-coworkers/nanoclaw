---
type: chain-record
title: "#15050 Internal error (slang-intrinsic-expand.cpp argIndex assert) on empty ReportHit attributes, HLSL/DXIL"
description: Empty struct as ReportHit hit attributes aborts HLSL/DXIL codegen; triaged + parked 2026-12-11
tags: [hlsl, dxil, ray-tracing, reporthit, target-emit, triage, empty-payload-family]
---

# #15050 — Internal error when an empty struct is passed to ReportHit on HLSL/DXIL

- **Issue:** https://github.com/shader-slang/slang/issues/15050 (open, label RTG)
- **Author:** skallweitNV (NVIDIA engineer). Member of the empty-payload family: #12718 / #12731 / #13106 (CallShader fixes), #8837 (brace-init ReportHit, different error). slang-rhi works around with a dummy field in `tests/test-ray-tracing-hitobject-intrinsics.slang`.
- **Canonical thread:** `gh-issue-shader-slang/slang-15050`
- **2026-12-11:** `issue_opened` webhook → checks clean (no memory hits; the session-list hit was my own webhook bubble; live read: open, no `no-bot`, 0 comments). 👀 posted. Dispatched to `slang-triager` on the canonical thread with `<github-post-authorized />`.
- **2026-12-11 (triage back, TRIAGED + PARKED):** bug/high/IR ray-tracing legalize + target-emit HLSL-DXIL/P2 (dummy-field workaround exists). NOT a regression (2026.23.1 also affected). No duplicates — #13654/#12529 share the assert, different causes. Repro CONFIRMED on master ebe6eec94 (fresh Debug slangc): HLSL hits the exact assert at slang-intrinsic-expand.cpp:376; SPIR-V compiles; DXIL untestable in container (no dxc) but shares the HLSL intrinsic-expand path. Root cause confirmed: `legalizeD3DCall`'s ReportHit arm (slang-ir-ray-tracing-legalize.cpp:437-452) skips the empty-struct dummy substitution CallShader/TraceRay got in #12723/#13256 (`needsForcedStructWrapper` :89-91 is false for empty struct → early return); `legalizeCall` then drops the empty attr arg (`LegalType::none`, LegalCallBuilder::addArg :232-233), and HLSL `__intrinsic_asm "ReportHit($0,$1,$2)"` (hlsl.meta.slang:21654) indexes $2 of a 2-arg call → `SLANG_RELEASE_ASSERT(0 <= argIndex && argIndex < m_argCount)`. Recommended fix = Approach A: mirror the CallShader empty-payload dummy substitution in the ReportHit arm (~15-30 changed lines + test `tests/vkray/report-hit-empty-attributes.slang`); fixer should also sanity-check CUDA (`ReportHitOptix`) for the same hole. Rejected: bounds-guard in intrinsic-expand (band-aid); placeholder slots in LegalCallBuilder (blast radius). Triage comment 7618782883 posted with analysis + bot-fix call-to-action. Parked — wakes on a maintainer fix request (`bot-fix` label / `@nv-slang-bot fix`). [triage memo](triage-memos/triage-15050.md) (solution brief ready to forward to slang-fixer on a fix request)
- **Infra note (2026-12-11):** triager reports Release-config slang-bootstrap segfaults compiling the core module on its box (Debug works); likely stale build dir, unrelated to #15050. No fleet action taken.
