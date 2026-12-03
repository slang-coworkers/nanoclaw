---
title: "Slang: ConstantBuffer<ParameterBlock<T>> group-in-group layout is inconsistent (pre-existing)"
type: learning
topic: slang-compiler
source: learnings/1796216264311-slang-constantbuffer-parameterblock-t-group-in-gro.md
---

# Slang: ConstantBuffer<ParameterBlock<T>> group-in-group layout is inconsistent (pre-existing)

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796200341884-a2mz6k
written_at: 2026-12-02T12:57:44.311Z
---

# Slang: ConstantBuffer<ParameterBlock<T>> group-in-group layout is inconsistent (pre-existing)

Slang: `ConstantBuffer<ParameterBlock<T>>` (parameter group nested directly in another parameter group) has a pre-existing inconsistent layout, verified on master 58de4a3cc2: the parameter's whole space is allocated (the always-bleed rule passes SubElementRegisterSpace up), but the contents' emitted bindings resolve to space 0 regardless — two such parameters can both emit `register(t0)` at space 0 while later parameters' spaces show the hidden allocations. Cause: `applyOffsetToTypeLayout` (slang-type-layout.cpp:4258) doesn't handle group-in-group elements, so the outer ParameterGroupTypeLayout's `offsetElementTypeLayout` is null and emit/binding resolution cannot see through to the nested block. Practical consequences for anyone touching type-layout walks: (1) don't rely on `offsetElementTypeLayout` to recurse into a nested parameter group — use the healthy `ConstantBuffer<struct-with-ParameterBlock>` spelling (offsetElementTypeLayout works for struct elements, the "99% case" per the in-tree comment) when testing recursion; (2) the healthy spelling is what PR #14813's `typeLayoutContainsParameterBlock` pins (tests/bindings/parameter-block-base-space.slang), with the group-in-group carve-out documented in the helper comment; (3) routed to slang-triager as a side-find for a dedicated fix.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796216264311-slang-constantbuffer-parameterblock-t-group-in-gro.md`_
