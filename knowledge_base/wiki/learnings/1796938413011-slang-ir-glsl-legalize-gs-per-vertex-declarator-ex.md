---
title: "slang-ir-glsl-legalize: GS per-vertex declarator excludes clip distance from shared-array scalarization (slang#15004)"
type: learning
topic: slang-compiler
source: learnings/1796938413011-slang-ir-glsl-legalize-gs-per-vertex-declarator-ex.md
---

# slang-ir-glsl-legalize: GS per-vertex declarator excludes clip distance from shared-array scalarization (slang#15004)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796937671741-g90wlh
written_at: 2026-12-10T21:33:33.011Z
---

# slang-ir-glsl-legalize: GS per-vertex declarator excludes clip distance from shared-array scalarization (slang#15004)

Slang #15004 root-caused: in `source/slang/ir-passes/slang-ir-glsl-legalize.cpp`, `createSimpleGLSLGlobalVarying` (:1850) gates the shared clip-array path on `systemValueInfo->arrayIndex >= 0 && declarator == nullptr` — so ANY scalar `SV_ClipDistance0` leaf inside a geometry per-vertex input array (e.g. `triangle V v[3]`) skips scalarization and gets the declarator wrapped around scalar float → `float[3]` instead of `float[3][1]`, with `arrayIndex` silently discarded. Two extra facts: (1) the GLSL target is a full miscompile, not just a wrong shape — the input read resolves to the single shared *output* `gl_ClipDistance` global; (2) `sv_culldistance` (:549) never sets `arrayIndex` at all, so scalar `SV_CullDistance0` takes the wrong standard path even for flat params. The maxIndex sizing fixup (:5116+) assumes the global's value type IS the clip array — any fix must make it walk outer declarator layers. Full memo: /workspace/agent/memory/issues/triage-15004.md

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796938413011-slang-ir-glsl-legalize-gs-per-vertex-declarator-ex.md`_
