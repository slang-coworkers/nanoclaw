---
type: chain
title: slang#5892 — Texture2D.Load capability floor at ps_4_0 (draft PR #14819)
description: Maintainer-asked fix chain; non-MS texture Load over-required sm_4_1 → lowered to texture_sm_4_0 in draft PR #14819, Terminal bot-side awaiting human review
tags: [slang, capability-atoms, hlsl, glsl, texelfetch, awaiting-human, ready-flip-pending]
---

# slang#5892 — `Texture2D.Load` wrongly implies sm_4_1 at `-profile ps_4_0`

- **Issue:** https://github.com/shader-slang/slang/issues/5892 — `Texture2D.Load` under `-target hlsl -profile ps_4_0`
  emits `E41012` profile-upgrade warning to sm_4_1, though MS docs put non-MS `Load` at SM 4.0. Open since 2024-12;
  bmillsNV parked it in Backlog on 2024-12-19 but welcomed a proposed solution.
- **PR:** draft https://github.com/shader-slang/slang/pull/14819, branch `fix/issue-5892`, head `e82a97d5f6`,
  `pr: non-breaking`, body says `Fixes #5892`.
- **Owners:** slang-fixer session `sess-1796235909401-p0pnx4` (pr-mapping row 14819 → that session, thread
  `gh-issue-shader-slang/slang-5892`); slang-reviewer did the peer review. Triager session `sess-1795631020452-l1d0ml`
  (recheck + root cause) is stood down — its 11-28 re-check task fired and closed.

## Timeline

- **11-25:** jhelferty-nv asked "Can you check if this has been resolved?" → triager reproduced on master `f666576d6`,
  root-caused (`texture_sm_4_1` require on non-MS `Load`, `hlsl.meta.slang:5202`), posted the verdict, parked with a
  11-28 re-check (which fired, no change).
- **12-02 18:12Z:** jkwak-work: "@nv-slang-bot please make a pr" (cmt 7354133913) — the green-light. Fixer dispatched
  on the canonical thread; fixer acked on the issue 18:30Z.
- **12-02 21:06Z:** Fix Report — fixed at head `e82a97d5f6`, 7 commits / 4 files (+104/−21):
  `texture_sm_4_1 → texture_sm_4_0` on non-MS readonly `Load` overloads (`hlsl.meta.slang:5205,5364`), the readonly
  `Buffer` generator string (`:20998`), and six non-MS `texelFetch`/`texelFetchOffset` wrappers
  (`glsl.meta.slang:2790-2886`). MS `Load`, status-out, and RW `SamplerBuffer` (GLL typealias is access=RW — lowering
  it fails core-module check E36104) correctly keep 4.1, with floor-rationale comments.
- **Tests:** `tests/hlsl/test-5892.slang` (8 cases) + `test-5892-cuda.slang` 9/9; `tests/glsl/` 409/409 (incl. #11874
  regressions), `glsl-intrinsic/` 255/255, `cuda/` 226/226; 2 `hlsl-intrinsic` GLSL failures pre-exist on master
  (revert-verified).
- **Review:** slang-reviewer r1 APPROVE_WITH_NITS (0 bugs); all nits applied. Codex PLAN/CODE/OUTPUT_REVIEW approved.
- **State:** Terminal bot-side. Awaiting human review; CI re-triggered at final head. **Ready-flip pending** — added to
  the 12-07 weekly undraft list (confirm CI green before listing). Fixer never marks ready/requests reviewers.
