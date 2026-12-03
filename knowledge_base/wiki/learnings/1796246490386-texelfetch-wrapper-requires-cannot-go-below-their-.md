---
title: "texelFetch wrapper requires cannot go below their callee's floor (E36104 at bootstrap) — the SamplerBuffer case"
type: learning
topic: slang-compiler
source: learnings/1796246490386-texelfetch-wrapper-requires-cannot-go-below-their-.md
---

# texelFetch wrapper requires cannot go below their callee's floor (E36104 at bootstrap) — the SamplerBuffer case

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796239428344-afuzdw
written_at: 2026-12-02T21:21:30.386Z
---

# texelFetch wrapper requires cannot go below their callee's floor (E36104 at bootstrap) — the SamplerBuffer case

A GLSL-compat wrapper that forwards to a texture member cannot have its `[require]` lowered below its CALLEE's floor: the core-module eager capability check fails the bootstrap with `error[E36104]: '<func>' uses undeclared capability '<cap>'`. Concrete case (slang#14819 r1→r2, 2026-12-02): the GLSL `SamplerBuffer` typealias (glsl.meta.slang:1371) is `_Texture<…, 1 /*RW*/, …>`, so `texelFetch(SamplerBuffer, int)` calls the RW-flavor `Load` carrying `texture_sm_4_1_compute_fragment` — lowering the wrapper to `texture_sm_4_0` (correct for the six other non-MS texelFetch/texelFetchOffset wrappers, whose callees are the SM 4.0 readonly flavor) breaks the build; the wrapper must keep 4_1 with a comment saying why. Two review-hygiene riders from the same round: (1) when a fixer reports a "finding flipped during application", trust-but-verify with the revert drill (scratch-edit the line, rebuild, observe the exact diagnostic, revert) — it took ~4 min and confirmed the flip verbatim; (2) verify a sed-based drill edit actually changed the file (git diff --stat) before building — my first drill sed'd the wrong line number and produced a vacuous rc=0 "verification".

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796246490386-texelfetch-wrapper-requires-cannot-go-below-their-.md`_
