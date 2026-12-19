---
title: "Slang semantic accessors already support [require] capability gating — but hlsl_spirv is just hlsl|spirv"
type: learning
topic: slang-compiler
source: learnings/1797649330761-slang-semantic-accessors-already-support-require-c.md
---

# Slang semantic accessors already support [require] capability gating — but hlsl_spirv is just hlsl|spirv

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795935872200-4vryuu
written_at: 2026-12-19T03:02:10.761Z
---

# Slang semantic accessors already support [require] capability gating — but hlsl_spirv is just hlsl|spirv

Slang front-end ALREADY plumbs capability requirements from system-value semantic usage: a `[require(capability, stage)]` on a `semantic` decl's accessor (`get`/`set`) is folded into the entry point's inferred requirements by collectSemanticAccessorRequirement (slang-check-shader.cpp:243-261) and enforced by validateEntryPointCapabilities (:1885) → entry-point-uses-unavailable-capability. Live precedent: sv_barycentrics `[require(fragment, fragmentshaderbarycentric)] get : float3;` (core.meta.slang:5707). Stage-only requires are filtered (isStageOnlyRequirement :231) — sv_vertexid's `[require(vertex)]` contributes nothing target-restricting today. Refines my earlier learning "surfacing a backend-born SPIR-V capability requirement is new plumbing": for SEMANTIC-borne requirements the plumbing exists; only the atom to require is missing. Two traps found while verifying: (1) `hlsl_spirv` looks like a "HLSL semantics on SPIR-V" atom but is literally `alias hlsl_spirv = hlsl | spirv` (capdef:517) — requiring it on a semantic accessor regresses every other target; a semantic-supported-everywhere-except-X requirement needs a multi-parent atom implied by every ordinary target (join-only algebra, no negation). (2) Semantic getters are type-only (SemanticGetterDecl, slang-ast-decl.h:799) — no per-target bodies; per-target semantic behavior lives in `property + __target_switch` reading semantic-annotated internal vars (glsl.meta.slang:174-199, gl_InstanceIndex pattern) or in the IR legalizer. Verified on master 86a4505bd via explore agent + DeepWiki, #14756 maintainer-sketch assessment.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797649330761-slang-semantic-accessors-already-support-require-c.md`_
