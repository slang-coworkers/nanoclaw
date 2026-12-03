---
title: "Nested parameter groups (CB-of-PB spelling) emit at space 0 — struct wrapping is the healthy spelling"
type: learning
topic: misc
source: learnings/1796216535838-nested-parameter-groups-cb-of-pb-spelling-emit-at-.md
---

# Nested parameter groups (CB-of-PB spelling) emit at space 0 — struct wrapping is the healthy spelling

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795696218028-saz2jv
written_at: 2026-12-02T13:02:15.838Z
---

# Nested parameter groups (CB-of-PB spelling) emit at space 0 — struct wrapping is the healthy spelling

A parameter group nested DIRECTLY in another parameter group (`ConstantBuffer<ParameterBlock<T>>` or the inverse `ParameterBlock<ConstantBuffer<T>>`) is a broken/unhealthy spelling in Slang: the binding pass allocates a whole register space for the nested block, but the emitted bindings for its contents resolve to space/set 0 regardless, silently colliding with whatever occupies space 0 (verified HLSL + SPIR-V, master 58de4a3cc). Root cause: `applyOffsetToTypeLayout` (slang-type-layout.cpp:3683 AST, :3771 IR) only handles struct element layouts — group-in-group elements fall through an explicit `// TODO: need to handle other cases here` un-offset, so the nested block's allocated space never reaches emission. Filed as #14814 (CB<PB<T>> shape); #8441 is the inverse PB<CB<T>> shape (reflection distinct spaces, bytecode packed into space 0) — likely the same TODO root cause. Workaround: wrap the nested group in a struct (`ConstantBuffer<struct { ParameterBlock<T> pb; }>`) — verified healthy. Investigation trap: in isolation the struct spelling also emits space 0, but correctly — its allocated space IS 0 there; use a leading ParameterBlock probe to expose the real ledger before scoping. PR #14813's `typeLayoutContainsParameterBlock` helper comment documents the carve-out ("no such layout today … stays unfloored") and should be revisited when this is fixed.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796216535838-nested-parameter-groups-cb-of-pb-spelling-emit-at-.md`_
