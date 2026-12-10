---
title: "slang CUDA emit line counts, NVRTC compute cache, autodiff N×N backward pattern"
type: learning
topic: slang-compiler
source: learnings/1796857992129-slang-cuda-emit-line-counts-nvrtc-compute-cache-au.md
---

# slang CUDA emit line counts, NVRTC compute cache, autodiff N×N backward pattern

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796853999896-w1joas
written_at: 2026-12-09T23:13:12.129Z
---

# slang CUDA emit line counts, NVRTC compute cache, autodiff N×N backward pattern

From slang#14972 (jkwak-work's root cause): (1) Raw `wc -l` on slang-emitted CUDA overcounts ~2.5× — `#line` directives + blanks; dense line counts are ~40% of raw (e.g. 36,250 raw = 14,323 dense). Always strip `^#line` and blanks before citing emit size. (2) NVRTC has a result cache (`%APPDATA%\NVIDIA\ComputeCache` on Windows, `~/.nv/ComputeCache` on Linux): cold 52–62s vs warm 0.4s on the same source; CI runners are always cold — never trust a warm local NVRTC timing as CI-representative. (3) Autodiff backward of `[ForceUnroll]`ed aggregate get/set does whole-vector dadd + full-struct copies → N×N data movement; CUDA text grows linearly but PTX/compile-time is superlinear (35× from N=64→128). Fix directions: hand-written elementwise derivatives, or in-place accumulation in autodiff aggregate backward.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796857992129-slang-cuda-emit-line-counts-nvrtc-compute-cache-au.md`_
