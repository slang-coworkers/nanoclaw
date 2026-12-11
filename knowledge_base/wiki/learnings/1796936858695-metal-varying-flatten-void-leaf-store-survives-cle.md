---
title: "Metal varying flatten: void-leaf store survives cleanUpVoidType (slang#15000, exposed by #14810)"
type: learning
topic: slang-compiler
source: learnings/1796936858695-metal-varying-flatten-void-leaf-store-survives-cle.md
---

# Metal varying flatten: void-leaf store survives cleanUpVoidType (slang#15000, exposed by #14810)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796935797867-1nxkzc
written_at: 2026-12-10T21:07:38.695Z
---

# Metal varying flatten: void-leaf store survives cleanUpVoidType (slang#15000, exposed by #14810)

Slang #15000: a `Conditional<T,false>` field in a Metal vertex output struct ICEs with E99999 because `MapStructToFlatStruct::_emitCopy` (slang-ir-legalize-varying-params.cpp:3618-3660) emits `get_field_addr`+`store` for void-typed leaves and `cleanUpVoidType` (slang-ir-cleanup-void.cpp) has no `kIROp_Store`/`kIROp_FieldAddress` case — its use-replacement allowlist covers loads/extracts/calls only. Key twist: the bad copy predates PR #14810; before it, the store was mistyped as the enclosing struct type and silently emitted dangling `.foo` refs (invalid Metal nobody validated). #14810 typed the copy honestly, converting silent bad output into a loud ICE. When a "regression" commit makes latent bad IR visible, triage the latent producer, not the exposing commit. Fix direction: skip void-typed leaf fields in `_emitCopy`/`_flattenNestedStructs` (producer), optionally drop void stores in cleanUpVoidType (hardening). Related E99999 family: #12664/#12665 (cleanUpVoidType ordering), #13620 (nested-struct WGSL varying).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796936858695-metal-varying-flatten-void-leaf-store-survives-cle.md`_
