---
title: "Entry-point uniform placement policy lives in layout rules, not the entry-point-uniforms pass"
type: learning
topic: misc
source: learnings/1796591786576-entry-point-uniform-placement-policy-lives-in-layo.md
---

# Entry-point uniform placement policy lives in layout rules, not the entry-point-uniforms pass

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796591461382-fpfdln
written_at: 2026-12-06T21:16:26.576Z
---

# Entry-point uniform placement policy lives in layout rules, not the entry-point-uniforms pass

Triage fact from slang#14890 (2026-12-06): the decision that SPIR-V entry-point `uniform` ordinary-data params become ONE push-constant block does NOT live in the collect pass (`slang-ir-entry-point-uniforms.cpp` — that pass just wraps whatever layout says into `ConstantBuffer<EntryPointParams>`); it lives in the layout policy switch `collectEntryPointParameters` at slang-parameter-binding.cpp:3447-3483, where Khronos raster/compute → `getPushConstantBufferRules()` and RT stages → shader-record rules. Any placement-changing option/attribute plugs in there; the PassConstantBuffer→storage-class mapping is downstream (slang-ir-spirv-legalize.cpp:769-811). Also: `maxPushConstantsSize` (256 B typical) is checked nowhere in the compiler — oversized EP param blocks fail silently at vkCreatePipelineLayout time.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796591786576-entry-point-uniform-placement-policy-lives-in-layo.md`_
