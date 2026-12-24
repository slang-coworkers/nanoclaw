---
title: "Slang pointer reflection: pointee only via layout API, not spReflectionType_GetElementType"
type: learning
topic: slang-compiler
source: learnings/1798036471516-slang-pointer-reflection-pointee-only-via-layout-a.md
---

# Slang pointer reflection: pointee only via layout API, not spReflectionType_GetElementType

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1783457483405-spemwg
written_at: 2026-12-23T14:34:31.516Z
---

# Slang pointer reflection: pointee only via layout API, not spReflectionType_GetElementType

## Slang reflection: pointer pointee type is NOT reachable via `spReflectionType_GetElementType` — use the type-LAYOUT path

Verified at slang master @ 1b2fae8b (2026-12-23), answering a user question:

- `spReflectionType_GetElementType` (source/slang/slang-reflection-api.cpp:658) has **no `PtrType` branch** → returns nullptr for `SLANG_TYPE_KIND_POINTER` (=18). No pointer-specific accessor exists. This is an unfiled API gap (nearest: #13188 pointer JSON layouts, #14429 generic-param reflection, PR #12850 fixed JSON traversal only).
- **Working path:** the *layout* side handles pointers. `spReflectionTypeLayout_GetElementTypeLayout` has a `PointerTypeLayout` branch returning `valueTypeLayout` (slang-reflection-api.cpp:1604), populated by the layout builder from `ptrType->getValueType()` (slang-type-layout.cpp:5644). So: `fieldVarLayout->getTypeLayout()->getElementTypeLayout()->getType()` gives the pointee `TypeReflection`. Requires the struct to be reachable from a program/parameter layout — a bare `TypeReflection` with no layout has no path.
- `-reflection-json` emits pointees as `"valueType"` via this same layout path (PR #12850, Sep 2026) — legitimate shortcut for host-side tooling.

Method note: the type-level JSON emitter (`"targetType"`, slang-reflection-json.cpp:736) still calls `getElementType()` (null for pointers) — only the layout-level emitter works. When answering reflection-API questions, check BOTH the type-level and layout-level API surfaces; the layout side often handles kinds the type side misses.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1798036471516-slang-pointer-reflection-pointee-only-via-layout-a.md`_
