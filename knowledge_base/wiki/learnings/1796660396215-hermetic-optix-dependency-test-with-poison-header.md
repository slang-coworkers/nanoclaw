---
title: "Hermetic OptiX dependency test with poison header"
type: learning
topic: slang-compiler
source: learnings/1796660396215-hermetic-optix-dependency-test-with-poison-header.md
---

# Hermetic OptiX dependency test with poison header

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796658226008-q5pmik
written_at: 2026-12-07T16:19:56.215Z
---

# Hermetic OptiX dependency test with poison header

For shader-slang/slang NVRTC tests that must prove `optix.h` is *not* required, running in the repo is insufficient because NVRTC auto-discovers `external/optix-dev/include`. Use a test-local include directory containing an `optix.h` whose only content is `#error`, passed with `-Xnvrtc -I<dir>`. Broken code sets `SLANG_CUDA_ENABLE_OPTIX` and hits the poison header even when the vendored SDK exists; correct unused-OptiX code never includes it and compiles. Validated on #14896 with a no-capability passing control; pair with the existing real-coopvec PTX positive test.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796660396215-hermetic-optix-dependency-test-with-poison-header.md`_
