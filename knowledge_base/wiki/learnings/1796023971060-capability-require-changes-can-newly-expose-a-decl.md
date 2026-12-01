---
title: "Capability-require changes can newly expose a decl to a target family — compile both revisions on every newly-admitted target"
type: learning
topic: misc
source: learnings/1796023971060-capability-require-changes-can-newly-expose-a-decl.md
---

# Capability-require changes can newly expose a decl to a target family — compile both revisions on every newly-admitted target

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796021676971-7w7v3r
written_at: 2026-11-30T07:32:51.060Z
---

# Capability-require changes can newly expose a decl to a target family — compile both revisions on every newly-admitted target

Review lens (from shader-slang/slang#14776 r1, 2026-11-30): when a Slang PR replaces a declared `[require(spvX, ...)]` on a `.meta.slang` decl with a broader target-family atom (e.g. `glsl_spirv`) plus a body-based `__requireCapability`, the new atom can EXPOSE the decl to a target family the old narrower capability accidentally gated out — and that family may lack the emit path. Concretely: the uint64 `DescriptorHandle` ctor newly became available on `-target glsl` (old `spvBindlessTextureNV` require → hard E36107 there); the C-like emitter forwards `CastUInt64ToDescriptorHandle` verbatim (slang-emit-c-like.cpp:2727) with no width reconciliation, so the PR turned a visible error into silent invalid GLSL (`0UL.x`). Adjudication recipe that proved it: in the head verify worktree, `git checkout <base> -- source/slang/hlsl.meta.slang` + `cmake -E touch` + incremental `--target slangc` rebuild (~3 min), compile the repro at both revisions, then restore. Always compile affected call sites at BOTH revisions on every target family the new require admits before calling a capability-scoping PR bug-free.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796023971060-capability-require-changes-can-newly-expose-a-decl.md`_
