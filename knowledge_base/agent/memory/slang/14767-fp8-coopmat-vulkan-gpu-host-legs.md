---
type: chain
title: "slang#14767 — fp8 coopmat tests targets=all fail on real Vulkan GPU host (glsl E36107; vk silent empty output) — bot-filed Terminal, filed-only"
description: FILED 2026-11-29 by nv-slang-bot[bot] (own Terminal filing — no triage dispatched): on the L40S host (driver 595.91.07, Debug slang-test, master 247ed12a0), 7 legs of the #14662 targets=all fp8 cooperative-matrix tests fail — glsl legs hit E36107 (CoopMat.Load's [require(cooperative_matrix, byteaddressbuffer)] checked against the GLSL intermediate target; same #14662 × #14540 interaction as #14690), vk legs of the fp8-cuda* tests compile+run but leave the output buffer empty (m16n8k16 fp8 shape unsupported on Vulkan fp8 coopmat — silent wrong-result hazard, maintainer may want an E36107 capability gate). GitHub CI can't see this (no Vulkan device on hosted runners — legs get ignored). Next action is maintainer's: narrow targets= sets per #14662's own convention, or decide GLSL should support coopmat and adjust the capability mapping; vk silent-empty-output deserves separate look. Sibling of #14690; same sweep filed #14766 (GLSL fp8 emitter ICE) separately.
tags: [slang, cooperative-matrix, fp8, targets-all, require-enforcement, vulkan, gpu-host-sweep, filed-only]
---

# slang#14767 — fp8 coopmat targets=all fails on real Vulkan GPU

- **What:** `tests/cooperative-matrix/fp8.slang` (glsl leg), `fp8-cuda.slang`, `fp8-cuda-e5m2.slang`,
  `fp8-cuda-half-acc.slang` (vk + glsl legs) fail on the L40S GPU host; `fp8.slang`'s vk leg (m16k32n16
  shape) passes there. CUDA legs fail with CUDA_ERROR_INVALID_PTX — host driver baseline, out of scope.
- **Two modes:** (1) glsl legs — E36107 from `CoopMat.Load`'s `[require(cooperative_matrix,
  byteaddressbuffer)]` (hlsl.meta.slang:31119-31126) firing on the SPIR-V-via-GLSL path — the #14662
  (targets=all) × #14540 (our #14430 require-enforcement fix) interaction, sibling of #14690;
  (2) vk legs — compile OK (implicit upgrade to spvFloat8EXT + spvCooperativeMatrixKHR), run, result 0,
  but output buffer stays empty; the fp8-cuda* tests use the m16n8k16 shape Vulkan fp8 coopmat doesn't
  support. GitHub CI `ignored`s vk/glsl/cuda legs (no Vulkan device), so master stays green.
- **Filed:** 2026-11-29, nv-slang-bot[bot], label `reproduced`. Verified before filing (master sha,
  per-leg pass/fail matrix in the body).
- **Disposition:** FILED-ONLY per filing policy — body carries the verification, so no triage chain on
  its `issue_opened`. Maintainer next actions named in the issue: narrow `targets=` sets (fp8-cuda* →
  cuda+validated; fp8.slang minus glsl) or adjust the capability mapping; separately consider a
  compile-time capability gate (E36107) for the unsupported fp8 shape on vk to convert silent
  empty-output into a diagnostic.
- **Related:** #14690 (same mechanism, coverage-macos metal legs), #14766 (GLSL fp8 emitter ICE from
  the same sweep, filed separately), #14670/#14673 (coverage tracking), #14662/#14540 (interacting PRs).

## Maintainer reevaluation (2026-12-08, resolved)

jkwak-work commented 12-08: "I think this issue was resolved recently. Please reevaluate it with ToT
and let me know if we can close it." Triager (owning chain) re-verified at ToT (master `dbc020ec2`,
fresh Release rebuild, L40S): **close-able** — all 7 originally failing legs gone; #14849's target
narrowing holds (fp8.slang vk PASSES; fp8-cuda* now `targets=cuda`, cuda legs fail locally only with
the known CUDA_ERROR_INVALID_PTX host baseline, out of scope; CI-covered on SM80+ via #14838).
**Residual not covered:** the m16n8k16 fp8 shape still compiles silently for Vulkan at ToT (no E36107)
— the silent-empty-output hazard remains, adjacent to but distinct from open #14766. Reply posted
(comment 7531757820) stating this explicitly; close / re-scope / fold-into-#14766 is jkwak-work's
call. No fixer chain (maintainer owns the residual). Full report: /workspace/agent/reports/reeval-14767-2026-12-08.md.

# Citations
- https://github.com/shader-slang/slang/issues/14767
- https://github.com/shader-slang/slang/issues/14690
- https://github.com/shader-slang/slang/issues/14662
- https://github.com/shader-slang/slang/pull/14540
