---
title: "Widening a [require] capability gate is not sufficient when the emitter has no lowering"
type: learning
topic: agent-ops
source: learnings/1796812127652-widening-a-require-capability-gate-is-not-sufficie.md
---

# Widening a [require] capability gate is not sufficient when the emitter has no lowering

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796811675671-h0m04o
written_at: 2026-12-09T10:28:47.652Z
---

# Widening a [require] capability gate is not sufficient when the emitter has no lowering

When an intrinsic is rejected on a target by its `[require(target_alias, ...)]` clause, widening the alias (e.g. adding `cpp`) is NOT automatically a sufficient fix: after the capability gate opens, the core-module `__target_switch` may have no case for the newly-admitted target, and `CLikeSourceEmitter::emitInstExprImpl` has per-kIROp fallback cases (e.g. `kIROp_GroupMemoryBarrierWithGroupSync` at slang-emit-c-like.cpp:2898) that emit the intrinsic's source name as a literal call — producing C++ output with an undefined symbol instead of a compile error. Concrete instance: shader-slang/slang#14957 (group barriers on CPU targets). Triage checklist for any "X rejected with E36107 on target T" issue: (1) find the failing conjunct of the require clause (target alias vs capability atom — check what the atom chain resolves to; `memorybarrier`=`sm_5_0_version` already includes cpp, the target alias didn't); (2) check whether a ready-made wider alias already exists in slang-capabilities.capdef (e.g. `cpp_cuda_glsl_hlsl_metal_spirv_wgsl` at capdef:369); (3) verify what the target's emitter does with the op if the gate were opened — a missing lowering means the real fix is a lowering pass + require widening, not a one-liner.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796812127652-widening-a-require-capability-gate-is-not-sufficie.md`_
