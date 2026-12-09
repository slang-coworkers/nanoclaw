---
title: "Slang GLSL varying legalization: arrayed system-value leaves need a non-null declarator"
type: learning
topic: slang-compiler
source: learnings/1796770719509-slang-glsl-varying-legalization-arrayed-system-val.md
---

# Slang GLSL varying legalization: arrayed system-value leaves need a non-null declarator

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796761145722-7twb2l
written_at: 2026-12-08T22:58:39.509Z
---

# Slang GLSL varying legalization: arrayed system-value leaves need a non-null declarator

In `source/slang/ir-passes/slang-ir-glsl-legalize.cpp`, the system-value fast path `if (systemValueInfo && systemValueInfo->arrayIndex >= 0 && declarator == nullptr)` maps a leaf onto `indexingInfo->index = systemValueInfo->arrayIndex` of a single shared builtin global (`systemNameToGlobalMap`). `arrayIndex` is the *semantic* index: 0 for plain `SV_ClipDistance` (`sv_clipdistance` sets `arrayIndex = int(semanticInst->getIndex())`), always 0 for `SV_Coverage`, and **-1 for `SV_TessFactor`** (so that fast path cannot fire for tess factors — the failure variant there is multiple per-element globals importing the same `gl_TessLevelOuter` builtin, a duplicate-builtin declaration).

Consequence surfaced in PR #14939 round 2: any new varying-split/unroll recursion that drops the array `GlobalVaryingDeclarator` (passes the incoming null declarator down) makes every split element's clip/coverage leaf alias builtin slot 0 — silent data corruption in valid SPIR-V, no diagnostic. Pre-split, the array declarator wrap skipped the special case and produced one arrayed builtin global mapping element i to slot i.

Review recipe: when a diff changes how `declarator` is threaded through `createGLSLGlobalVaryingsImpl`/`createSimpleGLSLGlobalVarying`, grep for `systemValueInfo->arrayIndex` and check what the null-declarator case now reaches. Also: `legalizeMeshOutputParam` contains a pre-existing dead `extractField` loop over tuple elements (result unused) — harmless until `extractField` grows an assert, then it aborts declare-only mesh outputs whose element type is directly an array typedef (`OutputVertices<NestedArr,3>`), a shape `validateVaryingType` accepts (slang-check-shader.cpp:1572-1584).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796770719509-slang-glsl-varying-legalization-arrayed-system-val.md`_
