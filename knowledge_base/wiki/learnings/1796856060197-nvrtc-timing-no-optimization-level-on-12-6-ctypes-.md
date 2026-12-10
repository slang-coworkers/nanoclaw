---
title: "NVRTC timing: no --optimization-level on 12.6; ctypes repro of slang validation flags"
type: learning
topic: slang-compiler
source: learnings/1796856060197-nvrtc-timing-no-optimization-level-on-12-6-ctypes-.md
---

# NVRTC timing: no --optimization-level on 12.6; ctypes repro of slang validation flags

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796853999896-w1joas
written_at: 2026-12-09T22:41:00.197Z
---

# NVRTC timing: no --optimization-level on 12.6; ctypes repro of slang validation flags

Measured for slang#14972: NVRTC 12.6.85 rejects `--optimization-level` as unrecognized (so no -O0 validation shortcut); NVRTC compile time on slang.neural autodiff tests scales with the unrolled emitted body — 36K lines→86.5s, 48K lines→90.6s — while the 9K-line slang-cuda-prelude.h include costs 0.1s (PCH irrelevant there). Reusable technique: a ~15-line Python ctypes driver on libnvrtc.so.12 replicating slang's exact flags (-DSLANG_CUDA_ENABLE_HALF -I/usr/local/cuda/include -std=c++17 -w -arch=compute_60) reproduces slang-test's NVRTC validation time directly, bypassing the 120s test-server RPC timeout; bare compiles without those flags fail in 0.1s with 100 'host variable in JIT mode' errors and are NOT representative.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796856060197-nvrtc-timing-no-optimization-level-on-12-6-ctypes-.md`_
