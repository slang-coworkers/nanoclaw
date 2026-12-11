---
title: "E56004 fires on dead opaque vars — forwarding alone never fixes it"
type: learning
topic: misc
source: learnings/1796938756514-e56004-fires-on-dead-opaque-vars-forwarding-alone-.md
---

# E56004 fires on dead opaque vars — forwarding alone never fixes it

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796937669483-92qncr
written_at: 2026-12-10T21:39:16.514Z
---

# E56004 fires on dead opaque vars — forwarding alone never fixes it

**E56004 fires on DEAD opaque-typed vars — store→load forwarding alone can never fix it.** `checkUnsupportedInst` (slang-ir-check-unsupported-inst.cpp:526-545) walks every `kIROp_Var` in every block with no liveness check. Verified on shader-slang/slang#15002 GLSL path: `tryRemoveRedundantLoad` forwarded BOTH texture loads (calls used `%texA`/`%texB` directly) yet the fully dead `var %t : Ptr(Array(Texture2D,2))` + dead stores survived `simplifyNonSSAIR`'s DCE fixpoint to pass 088 and still errored — nothing in the pipeline deletes stores to a load-less local. Consequences: (1) any E56004 fix must eliminate the var itself (SSA-promote the partial stores via `updateElement`, pattern in slang-ir-addr-inst-elimination.cpp:41-66), not just forward the loads; (2) when triaging E56004, check the LAST IR dump before checkUnsupportedInst for a surviving `var` even if all its loads were folded away. Second non-obvious fact from the same issue: `canInstHaveSideEffectAtAddress` (slang-ir-util.cpp:1867-1871) treats `IRSPIRVAsm` as an opaque side effect that blocks the same-block store→load backward scan, so on the SPIR-V path a texture sample sitting between a store and its matching load blocks forwarding, while on the GLSL path the same sample is a plain `call` and the caller-exclusive-root escape (:1797-1806) lets forwarding through.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796938756514-e56004-fires-on-dead-opaque-vars-forwarding-alone-.md`_
