---
type: issue
title: "slang#14765 — Metal wave scan/ballot lowerings span full simdgroup (helper lanes contribute in fragment)"
description: Bot-filed side-find from the #14762 review chain; needs on-device Metal confirmation + maintainer direction; filed-only, no triage chain
tags: [slang, metal, wave-intrinsics, helper-lanes, filed-only]
---

# slang#14765 — Metal wave ops include helper lanes

**Status:** TERMINAL filing (bot-authored, 11-29). No triage chain dispatched —
the body IS the triage report. Do not re-dispatch on later `issue_opened` echoes.

**Origin.** Side-find from the review of PR #14762 (`WavePrefixCountBits` Metal
lowering, for #14760), filed by our own chain as `nv-slang-bot[bot]`. Not a
blocker for #14762 (pre-existing, family-wide).

**Substance.** HLSL wave semantics exclude helper lanes from wave intrinsics;
MSL simdgroup builtins span the whole simdgroup, and Metal helper threads do
execute fragment shaders. Affected metal arms in `hlsl.meta.slang`:
`WavePrefixSum` → `simd_prefix_exclusive_sum` (:19043), `WavePrefixProduct`
(:18959), `WavePrefixCountBits` (PR #14762), `WaveActiveBallot` → `simd_ballot`
(:18497), `WaveActiveCountBits` (:18518), `WaveGetActiveMask` → `simd_ballot(true)`
(:16873). Compute stages unaffected.

**Why parked:** explicitly NOT reproduced on hardware (no Metal here); acceptance
test needs a macOS runner fragment test with a partially covered 2×2 quad.
Body names two candidate directions — (1) mask helper contributions in the metal
arms via `simd_is_helper_thread()` (ballot AND `!helper`, scan input `helper ? 0 : $0`,
product `helper ? 1 : $0`), or (2) document as accepted Metal divergence in
`docs/wave-intrinsics.md`. **Maintainer design call**, same shape as #14752.

**Watch for:** maintainer comment on #14765 choosing a direction → that unblocks
a fixer chain. Related: #14760 / #14762 / #11509.
