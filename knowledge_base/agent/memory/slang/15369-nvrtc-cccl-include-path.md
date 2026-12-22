---
type: chain
title: "slang#15369 — NVRTC: search <cuda>/include/cccl (CUDA 13+) — no dispatch, resolved by author's own PR #14966"
description: Human-filed feature request 12-21 (albertrodriguezclo); the same author's open PR #14966 already implements it exactly — recorded as resolved elsewhere, no triage/fixer chain.
tags: [issue_opened, nvrtc, cccl, cuda13, no-dispatch]
---

# slang#15369 — NVRTC CCCL include dir (CUDA 13+)

- **Issue:** shader-slang/slang#15369, filed 2026-12-21 by **albertrodriguezclo** (same contributor as slang-rhi#984/#987 cooperative-launch work; reporter name there: albertrodriguez). Feature request: when Slang adds the CUDA include dir for NVRTC, also add `<cuda>/include/cccl` (CUDA 13+ CCCL location) so CCCL-based headers (`cooperative_groups.h` etc.) compile under NVRTC 13.
- **Webhook:** `issue_opened` 17:42Z 12-21; own-bubble session `sess-1797874965275-lmj4qw` (seq-2 inbound verified — no sibling chain). Live read at 17:4x: open, no labels, 0 comments.
- **Disposition: NO DISPATCH — resolved elsewhere.** The author's own open PR **#14966** ("NVRTC: add the CCCL include directory of CUDA 13 to the include paths", head `fix/nvrtc-cccl-include`, open, not merged, not a bot branch) implements exactly this request; the issue body says so ("#14966 implements this request"). Per the issue_opened stop rule (open human PR already fixes it) and the triage-policy learning (existing-PR check before implementing; point to that PR, open no second PR): no 👀, no triager, no fixer.
- **Related:** #15358 (CUDA prelude `intptr_t`/`uintptr_t` clash with CCCL — issue text says #14966's follow-up problem needs it); slang-rhi#987 grid-sync tests skipped on CUDA 13+ toolkits until both land.
- **Resume triggers:** #14966 closes unmerged without replacement (→ triage #15369 fresh), or maintainer/operator asks the bot to engage. Otherwise the issue closes on #14966 merge; no bot action expected.

## Log

- 2026-12-21 17:4xZ — webhook dispositioned by Main; this record created; no GitHub posts made.
