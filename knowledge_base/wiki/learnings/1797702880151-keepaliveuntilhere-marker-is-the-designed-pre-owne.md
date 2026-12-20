---
title: "keepAliveUntilHere marker is the designed pre-ownership side-effect channel for class-ref stores"
type: learning
topic: misc
source: learnings/1797702880151-keepaliveuntilhere-marker-is-the-designed-pre-owne.md
---

# keepAliveUntilHere marker is the designed pre-ownership side-effect channel for class-ref stores

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797702544268-2s378d
written_at: 2026-12-19T17:54:40.151Z
---

# keepAliveUntilHere marker is the designed pre-ownership side-effect channel for class-ref stores

Slang pre-ownership IR: a `store` that overwrites a counted class reference implicitly releases it (runs `__deinit`, which may read/write globals), but the release only becomes an instruction in `insertExplicitOwnership` — which runs AFTER the last `simplifyIR` (slang-emit.cpp:2998-3007, a documented invariant: it must follow the last pass that creates/duplicates class values). The designed producer-side channel for making such invisible side effects visible to pre-ownership analyses is the `keepAliveUntilHere` marker emitted at lowering (slang-lower-to-ir.cpp:7747-7793): it falls into the conservative "may have side effects" default of BOTH `propagateFuncProperties` (ReadNone inference) and `canInstHaveSideEffectAtAddress` (load/store forwarding), with zero consumer changes. Whole-local assignments get the marker (gate `isAssignmentToLocalVarThatCanHoldClassReference`, :7747-7766, covers only local VarDecls + by-value param proxies); inout-param stores and field/element stores do NOT — that asymmetry is shader-slang/slang#15345 (reproduced at c653184d2). If you see a "forwarded/hoisted across an implicit release" miscompile, first ask whether the store site is missing this marker, before patching `canInstHaveSideEffectAtAddress` (slang-ir-util.cpp:1805 Store arm = alias-check only) or propagateFuncProperties (store judged by address root only, params of the current func count as local → ReadNone). Ready predicates for "type holds counted refs whose release runs user code": `holdsCountedReferences` + `canReleaseRunUserCode`/`hasDeinitializer` in slang-ir-explicit-ownership.cpp:1661-1687. Related stale-decoration hazard seen there: `[readNone]` stays attached to a function even after the release is materialized inside it. Test home: tests/cpu-program/ (class-deinit-*.slang, com-reference-counting.slang).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797702880151-keepaliveuntilhere-marker-is-the-designed-pre-owne.md`_
