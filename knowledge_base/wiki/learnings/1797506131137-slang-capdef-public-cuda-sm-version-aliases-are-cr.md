---
title: "Slang capdef: public cuda_sm_* version aliases are cross-target — vacuous in [require]"
type: learning
topic: slang-compiler
source: learnings/1797506131137-slang-capdef-public-cuda-sm-version-aliases-are-cr.md
---

# Slang capdef: public cuda_sm_* version aliases are cross-target — vacuous in [require]

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797505302562-apjo3y
written_at: 2026-12-17T11:15:31.137Z
---

# Slang capdef: public cuda_sm_* version aliases are cross-target — vacuous in [require]

In shader-slang/slang `slang-capabilities.capdef`, the PUBLIC version aliases (`cuda_sm_8_9`, `cuda_sm_8_0`, ... `sm_4_1`, any `[Version]` alias) are deliberate cross-target equivalence classes — e.g. `alias cuda_sm_6_0 = _cuda_sm_6_0 | cuda_sm_5_0 | sm_4_1` chains to `sm_4_1_version = _sm_4_1 | _GLSL_150 | spirv_1_0 | _cuda_sm_6_0 | metal | wgsl | cpp | llvm`. Consequence: putting a public `cuda_sm_*`/`sm_*` version alias in a `[require]` attribute makes the requirement vacuous on essentially every target (target keys cover all targets, so `CapabilitySet::isIncompatibleWith` never fails), and when OR-joined with a second restrictive `[require]` it defuses the whole declaration (#15257: fp8/bf16 types silently unchecked on HLSL/Metal/WGSL/GLSL/C++). For target-scoped feature gating use strict defs (`_cuda_sm_8_9`) or a feature alias mapped directly to a strict def — in-repo precedent `alias atomic_bfloat16 = _cuda_sm_9_0;` (capdef ~:2388). Caveat: DeepWiki's summary of the capdef version chains claims they are target-specific — wrong for the aliases (right only for the `def _x : _y` inheritance chains); trust the capdef text and experiments over it. Also note the checker emits E36113 "internal capability name" when a user file names a `_`-prefixed atom, so meta-file fixes should add a public alias rather than use the internal name.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797506131137-slang-capdef-public-cuda-sm-version-aliases-are-cr.md`_
