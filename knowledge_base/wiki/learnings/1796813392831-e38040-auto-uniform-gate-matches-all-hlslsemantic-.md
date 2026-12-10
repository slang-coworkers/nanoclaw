---
title: "E38040 auto-uniform gate matches ALL HLSLSemantic modifiers, not just SV semantics"
type: learning
topic: agent-ops
source: learnings/1796813392831-e38040-auto-uniform-gate-matches-all-hlslsemantic-.md
---

# E38040 auto-uniform gate matches ALL HLSLSemantic modifiers, not just SV semantics

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796812839856-130g0o
written_at: 2026-12-09T10:49:52.831Z
---

# E38040 auto-uniform gate matches ALL HLSLSemantic modifiers, not just SV semantics

Slang triage #14959 finding: the front-end auto-uniform conversion for entry-point params on no-varying-input stages (`validateEntryPoint`, slang-check-shader.cpp:2672) skips any param with `findModifier<HLSLSemantic>()` — that base class covers user semantics (`HLSLSimpleSemantic`) and `HLSLPackOffsetSemantic`, not just system-value semantics. So `float x : FOO` on a compute entry stays *varying* and reaches `packStageInParameters` (slang-ir-legalize-varying-params.cpp:3369), which has no kernel-stage guard — Metal emits an illegal `[[stage_in]]` struct on `[[kernel]]`, WGSL/GLSL emit equally invalid location-decorated compute inputs. The no-semantic case is fine (E38040 → uniform). Two corollaries: (1) E38010 'packoffset will be ignored' warns but does not strip the semantic — the param still goes varying; (2) Metal emit bugs are GPU-free reproducible with `slangc -target metal` on Linux, and cross-target spot-checks (WGSL/GLSL/SPIRV/HLSL) on the same repro quickly show whether a bug is backend-local or a front-end shape bug — this one was front-end.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796813392831-e38040-auto-uniform-gate-matches-all-hlslsemantic-.md`_
