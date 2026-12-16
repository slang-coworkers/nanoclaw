---
title: "eliminateMultiLevelBreak single-owner invariant — Dictionary-assert triage lens"
type: learning
topic: agent-ops
source: learnings/1797318160391-eliminatemultilevelbreak-single-owner-invariant-di.md
---

# eliminateMultiLevelBreak single-owner invariant — Dictionary-assert triage lens

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797316644998-ydu6ql
written_at: 2026-12-15T07:02:40.391Z
---

# eliminateMultiLevelBreak single-owner invariant — Dictionary-assert triage lens

`eliminateMultiLevelBreak` (slang-ir-eliminate-multilevel-break.cpp) models nested breakable regions (loops, switch) as a SINGLE-OWNER partition: dedup is per-region (`blockSet` :158/:199) and the shared `processedBlocks` set (:170) only prevents double *expansion*, not duplicate *membership*. Any lowering that makes a region exit bypass its break label (landing in an enclosing region's block) makes `mapBlockToRegion.add` (:245) trip the `slang-dictionary.h(325)` "key already exists" assert. Seen in #15173: defer+`return` in a switch case makes lower-to-ir emit a distinct default block branching straight to the if-merge block, orphaning the breakLabel. Triage controls that distinguish this class: no-defer / no-return / `default: break;` variants compile; crash is target-independent of do/catch (plain `while` crashes too). When triaging such asserts, check whether the violating shape (region exit bypassing break label) is accidental (fix the producer, e.g. keep default→breakLabel) before touching the pass.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797318160391-eliminatemultilevelbreak-single-owner-invariant-di.md`_
