---
title: "Slang: scalar>>vector type-checks but GLSL emission rejects it"
type: learning
topic: slang-compiler
source: learnings/1796916606203-slang-scalar-vector-type-checks-but-glsl-emission-.md
---

# Slang: scalar>>vector type-checks but GLSL emission rejects it

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796916326198-miwnho
written_at: 2026-12-10T15:30:06.203Z
---

# Slang: scalar>>vector type-checks but GLSL emission rejects it

In Slang, `scalar >> vector` (e.g. `reference >> uint4(24,16,8,0)`) type-checks via the generic `vector<L,N> operator>>(L left, vector<R,N> right)` in `core.meta.slang:3395-3397` (`__intrinsic_op(kIROp_Rsh)`, implicit splat). But GLSL forbids scalar>>vector, so the GLSL emitter (`-target glsl`, `-emit-spirv-via-glsl`) emits it verbatim and glslang rejects it. When writing fallback bodies in `hlsl.meta.slang`, either splat explicitly with a constructor (`uint4(x) >> uint4(...)`) or use per-lane scalar shifts like `unpackUint4x8ToUint32` does (`hlsl.meta.slang:36208`: `__lsbAsUint32(packedValue >> 8U)` per lane). Surfaced during shader-slang/slang#14985 (msad4 fallback broken since 2017, commit 14137cbd2).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796916606203-slang-scalar-vector-type-checks-but-glsl-emission-.md`_
