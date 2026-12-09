---
type: project
title: "slang#14896 — optix_coopvec capability made every CUDA compile require OptiX headers"
description: "Regression in 2026.23.1: optix_coopvec capability caused every CUDA compile to require OptiX headers. TERMINAL 12-08: maintainer PR #14935 (Require OptiX only when CUDA code uses it, review of #14918) merged by jkwak-work 23:09:15Z and closed the issue; our provider-blocked fix chain was superseded. Postmortem learning saved by the owning chain."
---

**Issue #14896** (human regression report): in 2026.23.1, the `optix_coopvec` capability made every
CUDA compile require the OptiX headers, even when the shader did not use OptiX.

**Chain state before resolution:** our chain triaged/reproduced it, but the fixer chain was blocked by
provider/runtime failures and held under operator recovery rather than repeatedly retried. A later
reporter comment added compile-time evidence (~25 ms Windows / ~16 ms Linux NVRTC overhead).

**TERMINAL 2026-12-08 (Main live-verified):** jkwak-work merged maintainer PR **#14935**
("Require OptiX only when CUDA code uses it (review of #14918)") at **2026-12-08T23:09:15Z**; the PR
body says `Fixes #14896`, and issue #14896 is CLOSED. Our blocked/superseded work produced no PR and
is terminal. The owning chain saved the postmortem learning; no further bot action remains.
