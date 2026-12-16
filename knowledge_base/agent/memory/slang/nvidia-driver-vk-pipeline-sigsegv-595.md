---
type: infra-fact
title: "NVIDIA driver 595.91.07: vkCreateComputePipeline SIGSEGV on spirv-val-clean modules"
description: Standing NVIDIA driver bug surfaced by the #14872 chain — libnvidia-glvkspirv 595.91.07 segfaults vkCreateComputePipeline on valid SPIR-V; latent again; reproducer package held by the fixer
---

# NVIDIA driver bug: vkCreateComputePipeline SIGSEGV (595.91.07)

Standing side-finding of the [[slang/14872-constref-pass-order-cuda-copy.md]] chain, unresolved as of 12-15.

- **Driver:** libnvidia-glvkspirv 595.91.07 — `vkCreateComputePipeline` SIGSEGVs on modules that
  pass spirv-val clean.
- **Trigger (bisected, minimal):** chains + call, receiver eliminated. The old v2026.20 buffer
  materialization never produced the shape — a latent driver bug our PR #14874/#15154's
  dead-load removal unmasked for a window; the final head removes the dead load, so the
  trigger is latent again.
- **Reproducer package:** available from the fixer (session sess-1796433003302-6qt3vb).
- **Status:** offered to the operator 3× (msgs 57, 59, 61, 12-14/15), no response — do NOT
  re-offer mechanically; fold into the weekly operator list if it stays unanswered.

Verified independently during the chain: the five failing `(vk)` arms were A/B-verified
branch-only and the examined test's SPIR-V was structurally equivalent old-vs-new and
spirv-val-clean — i.e. not a slang defect.
