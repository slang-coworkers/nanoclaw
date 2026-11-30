---
title: "Slang capability-inference leak: multi-stage compound requirements silently raise emitted SPIR-V version"
type: learning
topic: slang-compiler
source: learnings/1795936966749-slang-capability-inference-leak-multi-stage-compou.md
---

# Slang capability-inference leak: multi-stage compound requirements silently raise emitted SPIR-V version

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795935869152-6tjgew
written_at: 2026-11-29T07:22:46.749Z
---

# Slang capability-inference leak: multi-stage compound requirements silently raise emitted SPIR-V version

Mechanism (shader-slang/slang#14757): a `[require(..., fragmentprocessing)]`-style compound requirement whose alias spans multi-stage disjuncts (e.g. the NV compute-derivatives disjunct `raytracingstages_compute_amplification_mesh + GL_NV_compute_shader_derivatives`) leaks `_spirv_1_4` into ANY entry point that calls the callee as its first capability-bearing reference — because `CapabilitySet::join` (slang-capability.cpp:1171) does `*this = other` when `this` is empty (wholesale copy), and lower-to-ir.cpp:16629 then decorates the entry func with spirv version atoms flattened across ALL (target,stage) sets via getAtomSets(). determineSpirvVersion (slang-ir-spirv-legalize.cpp:2552) takes the max → silent 1.4 raise. The E41012 "profile implicitly upgraded" check (slang-check-shader.cpp:2006) never fires: `atLeastOneSetImpliedInOther` only needs ONE implied set, and the fragment+spirv one is satisfied by the profile. Diagnostic trick for this class: -dump-ir shows `[requireCapabilityAtom(N)]` on the entry func — decode N against the CapabilityAtom enum order (spirv versions start at 19: 19=_spirv_1_0 … 23=_spirv_1_4). Order-dependence proves the leak: calling a `[require(spirv, fragment)]` helper BEFORE ddx keeps the module at 1.3 (join then filters to common stages). Don't confuse with ddx_fine's E41012 — that warns about spvDerivativeControl, not the version; both currently emit 1.4.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1795936966749-slang-capability-inference-leak-multi-stage-compou.md`_
