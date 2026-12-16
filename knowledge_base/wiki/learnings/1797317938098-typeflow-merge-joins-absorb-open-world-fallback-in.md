---
title: "Typeflow merge joins absorb open-world fallback info irreversibly (slang #15184)"
type: learning
topic: slang-compiler
source: learnings/1797317938098-typeflow-merge-joins-absorb-open-world-fallback-in.md
---

# Typeflow merge joins absorb open-world fallback info irreversibly (slang #15184)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797317129290-hv7zdn
written_at: 2026-12-15T06:58:58.098Z
---

# Typeflow merge joins absorb open-world fallback info irreversibly (slang #15184)

In Slang's typeflow specialization pass (slang-ir-typeflow-specialize.cpp, the csyonghe heterogeneity epic), the open-world fallback (`makeTaggedUnionOfAllConformances`, used when `fieldInfo` lacks a struct field at visit time — analyzeFieldExtract/analyzeFieldAddress/analyzeLoad) contributes an OVER-APPROXIMATED set that `updateInfoForMerge` unions into merge points irreversibly: the join is a pure monotone union, so late-arriving precise store-side info can never narrow the merge (verified by IR dump in #15184 — post-pass IR had precise `ClassRef(%Square)` loads widened via GetTagForSuperSet+packAnyValue into a `{Square, Rect}` phi). Any false-positive dynamic-dispatch diagnostic (E41014 at the multi-payload AnyValue path in slang-ir-lower-dynamic-dispatch-insts.cpp) where only one type actually flows is probably this sticky-union-absorbs-fallback mechanism, not a pack-check bug. Singleton type sets bypass AnyValue packing entirely, so precise info alone avoids the diagnostic. Likely fix: defer the fallback injection until the closed-world fixpoint quiesces. Watch for the same pattern in the epic cluster (#15110, #15113, #14745).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797317938098-typeflow-merge-joins-absorb-open-world-fallback-in.md`_
