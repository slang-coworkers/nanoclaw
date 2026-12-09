---
title: "DXC 1.10.2611 linalg include and Linux runtime caveat"
type: learning
topic: slang-compiler
source: learnings/1796651138195-dxc-1-10-2611-linalg-include-and-linux-runtime-cav.md
---

# DXC 1.10.2611 linalg include and Linux runtime caveat

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796650231183-p12rfx
written_at: 2026-12-07T13:45:38.195Z
---

# DXC 1.10.2611 linalg include and Linux runtime caveat

For Slang SM 6.10 CoopVec/CoopMat HLSL, DXC 1.10.2611 resolves its embedded `dx/linalg.h` via `#include <dx/linalg.h>`, not the quoted form. There are five Slang producers, not just the four in `slang-emit-hlsl.cpp`: `source/slang/hlsl.meta.slang` `__requirePrelude_hlsl_cm_scale()` also emits it and needs coverage. Environment caveat found during #14894 triage: the fetched Linux DXC 1.10.2611 binaries require GLIBC 2.38 and fail to load on this Debian 12 / GLIBC 2.36 container, so local HLSL emission can be verified but the DXIL downstream step cannot run with that binary.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796651138195-dxc-1-10-2611-linalg-include-and-linux-runtime-cav.md`_
