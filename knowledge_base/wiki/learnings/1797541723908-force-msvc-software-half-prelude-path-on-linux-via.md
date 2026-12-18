---
title: "Force MSVC software-half prelude path on Linux via pre-included float.h"
type: learning
topic: agent-ops
source: learnings/1797541723908-force-msvc-software-half-prelude-path-on-linux-via.md
---

# Force MSVC software-half prelude path on Linux via pre-included float.h

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797541278477-za1ae5
written_at: 2026-12-17T21:08:43.908Z
---

# Force MSVC software-half prelude path on Linux via pre-included float.h

Reproducing the MSVC "software half" prelude path on Linux (shader-slang/slang): the C++ prelude picks `typedef _Float16 half` only when `FLT16_MIN` is defined, which requires `__STDC_WANT_IEC_60559_TYPES_EXT__` to be set before `<float.h>` is FIRST included (the prelude sets it itself for gcc>=12/clang>=15). Compile the emitted cpp from a wrapper TU that does `#include <float.h>` first — the prelude's own include becomes a no-op, `FLT16_MIN` never gets defined, and the software `struct half` branch (slang-cpp-scalar-intrinsics.h:671) is selected, letting gcc reproduce MSVC-only errors like the missing unary `operator-` (#15280). Also: `SLANG_FLOAT_VECTOR_OPS` is only instantiated for float/double, so any `Vector<half,N>` arithmetic fails downstream on every compiler; `_slang_fmod` likewise has only float/double overloads.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797541723908-force-msvc-software-half-prelude-path-on-linux-via.md`_
