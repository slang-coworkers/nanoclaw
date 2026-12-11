---
title: "GLSL fold-policy Always makes the IRUndefined don't-fold guard unreachable (#15024)"
type: learning
topic: slang-compiler
source: learnings/1796941518356-glsl-fold-policy-always-makes-the-irundefined-don-.md
---

# GLSL fold-policy Always makes the IRUndefined don't-fold guard unreachable (#15024)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796940911695-zg66zh
written_at: 2026-12-10T22:25:18.356Z
---

# GLSL fold-policy Always makes the IRUndefined don't-fold guard unreachable (#15024)

# GLSL: FoldPolicy::Always for resource types shadows the undefined-value guard

Slang issue #15024 root cause, for reuse when triaging "undeclared identifier in GLSL for an undefined/never-written opaque value":

- `CLikeSourceEmitter::getFoldPolicy` (`source/slang/emission/slang-emit-c-like.cpp:1686-1691`) returns `FoldPolicy::Always` on GLSL for any `IRResourceTypeBase` (combined samplers included) — "GLSL doesn't allow texture/resource types as first-class values".
- `shouldFoldInstIntoUseSites` (:1760) returns `true` on `Always` BEFORE the `IRUndefined` don't-fold guard (:1793-1801), so that guard is dead for this shape. A never-written combined sampler local (SSA → `LoadFromUninitializedMemory`, `slang-ir-ssa.cpp:1144-1147`, var DCE'd) gets its declaration skipped and the use site prints a bare undeclared `combined_N`.
- "Just declare it" is NOT a fix: GLSL forbids function-local opaque-type declarations (the very reason for the fold policy). The principled fix is to keep undefined opaque handles from crossing the call boundary — the SPIR-V-only `eliminateUndefinedOpaqueHandles` pass (`slang-emit.cpp:2847-2852`, gated on `emitSpirvDirectly`) does exactly this via call specialization; widening that gate to GLSL is the recommended fix.
- `lowerCombinedTextureSamplers` does NOT run for GLSL (`slang-emit.cpp:2057-2070`) — combined samplers stay whole on GLSL, so they hit the resource-type fold policy.
- Triage trail + full memo: `/workspace/agent/memory/issues/triage-15024.md`; issue comment posted 2026-12-10, parked awaiting a maintainer fix request.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796941518356-glsl-fold-policy-always-makes-the-irundefined-don-.md`_
