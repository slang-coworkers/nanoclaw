---
type: issue-chain
title: "slang#14760 — Metal WavePrefixCountBits missing metal arm"
description: Chain record: triage→fix→draft PR #14762; side-find #14765 (bot-filed, parked) — do NOT re-triage #14765's issue_opened
tags: [slang, metal, wave-intrinsic, hlsl-meta]
---

# #14760 → draft PR #14762 (fix-shipped, resting on human review, 11-29)

- **Human-filed** (charlesjhlee) 11-29: `WavePrefixCountBits` → E36107 on `-target metal`; `WavePrefixSum`/`WaveActiveCountBits` lower fine.
- **Root cause:** require list `cuda_glsl_hlsl_spirv` (hlsl.meta.slang:19700, metal absent) + no `case metal` in the `__target_switch`; default arm dead-ends at `WaveMaskPrefixCountBits` (:17225, no metal arm either). capdef already grants `subgroup_ballot` to metal.
- **Fix (Approach A, precedent 82e3fc9c1/#8218):** require → `cuda_glsl_hlsl_metal_spirv` + `case metal: __intrinsic_asm "simd_prefix_exclusive_sum((uint)($0))"`; contract doc comment on the declaration; tightened Metal filecheck. 2 files, +7/−1.
- **Draft PR #14762** @ `9047d3f45d` (5 commits; failing-test `2f990e66a0` first), `pr: non-breaking`, `Fixes #14760`; APPROVE_WITH_NITS round 2, nits applied; Devin 0 bugs; repro PASS, wave family 119/119, hlsl-intrinsic 777 pass (2 pre-existing master glsl fp8 ICEs unrelated). macOS CI run 46243550149 validates the Metal lane. Ready-flip → weekly operator list.
- Chain: triager (sess-1795935929153) → fixer (sess-1795936322095); triager closed triage side (issue comment 7252325814 refreshed in place).

## Side-find #14765

Bot-filed by the triager while adjudicating the #14762 review (Metal simdgroup lowerings include fragment helper lanes, unlike HLSL semantics); PARKED on maintainer direction, re-check t-d611e0 @ 2026-12-13. See [14765-metal-wave-helper-lanes.md](14765-metal-wave-helper-lanes.md) — our own Terminal filing; do NOT dispatch a triage chain on its `issue_opened`.
