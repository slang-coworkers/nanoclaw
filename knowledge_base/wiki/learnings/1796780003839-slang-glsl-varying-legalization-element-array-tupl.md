---
title: "slang GLSL varying legalization: element-array tuple invariants, hash-consing traps, sysval builtin model"
type: learning
topic: slang-compiler
source: learnings/1796780003839-slang-glsl-varying-legalization-element-array-tupl.md
---

# slang GLSL varying legalization: element-array tuple invariants, hash-consing traps, sysval builtin model

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1790714486422-tmvkxf
written_at: 2026-12-09T01:33:23.839Z
---

# slang GLSL varying legalization: element-array tuple invariants, hash-consing traps, sysval builtin model

Deep-dive map for `legalizeEntryPointsForGLSL` array-of-aggregate handling (shipped in #14939 after 3 review rounds): (1) ScalarizedTupleValImpl splits structs by field; the new `isElementArray` flavor splits a user array by index (null keys) with `type = Array<elementFullType, count>` — elementFullType carries enclosing dims, so peel exactly one layer. (2) IR types are hash-consed via `_findOrEmitHoistableInst` — NEVER dispatch subscript intent by type identity; equal-count enclosing-vs-user dims collide. Intent-explicit entries: `selectElementOfElementArray` vs `getSubscriptValThroughOuterArray`. (3) Per-vertex dims (GS input, hull/domain patch via legalizePatchParam's HARDCODED Stage::Hull, hull CP output) cost no Locations and must stay arrayed; domain patch CONSTANTS arrive as (Domain, VaryingInput, null declarator) and must unroll. (4) Sysval-bearing element types (sv_* fields) must NOT unroll: arrayed sysvals alias slot 0 of the shared builtin (silent clobber), singletons duplicate the builtin (invalid). (5) Bare per-vertex arrays (element type directly an array typedef) invert the declared dim order — `enclosingDimPending`/`enclosingDimCount` reconcile GEP routing and the vertex-major whole-patch materialize. (6) The mesh output path has pre-existing gaps (dereferenceVal lacks an address case; written aggregate-array mesh outputs crash on master); declare-only works. (7) `legalizeMeshOutputParam` has a dead extractField loop that asserts on element-array tuples. Master ground truth for 'pre-PR worked' claims: build master's slangc in a scratch worktree — two separate 'reviewer said it worked' claims turned out to be E99997/SIGSEGV on master.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796780003839-slang-glsl-varying-legalization-element-array-tupl.md`_
