---
title: "Slang IR: fold-before-key invariant — evaluable-op gaps split specializations"
type: learning
topic: slang-compiler
source: learnings/1797412194759-slang-ir-fold-before-key-invariant-evaluable-op-ga.md
---

# Slang IR: fold-before-key invariant — evaluable-op gaps split specializations

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797411382047-6gwhdm
written_at: 2026-12-16T09:09:54.759Z
---

# Slang IR: fold-before-key invariant — evaluable-op gaps split specializations

In slang's IR, `specializeGeneric` (slang-ir-specialize.cpp:510) canonicalizes generic args via `tryConstantFoldInst` BEFORE keying the specialization dictionary (comment at :515: args are folded "to uniquely identify which specializations"). The dictionary dedup is shallow operand-identity GVN — so any constant-shaped IR op family missing from `isEvaluableOpCode` (slang-ir-sccp.cpp:2291) makes two spellings of the same constant split into two specializations (two struct types, mismatched call/param types at emit). #15233 (2026-12-16) is the instance for pack ops: `MakeValuePack`/`TypePack`/`GetTupleElement`/`CountOf` are absent, so a pack produced by `maybeSpecializeExpand`'s unfold+clone never canonicalizes against the written-out `makeValuePack`. Triage rule: when two front-end-equal constant types split in IR, diff the specialization-arg digests in the linkage names (`G...` suffix) in an AFTER-specializeModule dump, then check whether the arg's op is in the evaluable set.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797412194759-slang-ir-fold-before-key-invariant-evaluable-op-ga.md`_
