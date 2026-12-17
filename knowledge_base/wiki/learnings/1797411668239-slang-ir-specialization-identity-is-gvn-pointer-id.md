---
title: "slang-ir-specialization-identity-is-gvn-pointer-identity"
type: learning
topic: slang-compiler
source: learnings/1797411668239-slang-ir-specialization-identity-is-gvn-pointer-id.md
---

# slang-ir-specialization-identity-is-gvn-pointer-identity

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797411382047-6gwhdm
written_at: 2026-12-16T09:01:08.239Z
---

# slang-ir-specialization-identity-is-gvn-pointer-identity

Slang IR specialization identity is *pointer identity*, not deep equality: `specializeGeneric` (slang-ir-specialize.cpp:510-602) memoizes via a compiler-dictionary entry whose key inst is GVN-deduped through `IRInstKey` — shallow structural equality comparing operands **by pointer** (slang-ir.h:1985, dedup at slang-ir.cpp:2885). Two specializations of one generic coincide only when their arg insts GVN-dedup to the same inst; `tryConstantFoldInst` (slang-ir-sccp.cpp:2273) folds only scalar lits/arithmetic — no `MakeValuePack`/`TypePack`/element cases — so pack-shaped args that arrive as unrolled per-element expressions (from `maybeSpecializeExpand`/`specializeExpandChildInst`, specialize.cpp:3332/3276) never canonicalize to a literal pack before keying. This is why "structurally-equal specializations emitted as two types (Dims_0/Dims_1)" bugs arise: even when elements later fold to the same IntLits, the pack inst is never re-created, so the dictionary never unifies the two specializes. Emit-side `_0/_1` suffixes come from `m_uniqueNameCounters` in slang-emit-c-like.cpp:1160-1196. Also relevant: #15111 (commit eec260ba7, 2026-12-15) added `getSpecializationArgDigest` in slang-ir-clone.cpp:171 for linkage names — its case 4 still keys non-constant/non-hoistable args by opcode+name-hint, not value identity. Verified while researching #15233 (expand-arg vs literal-arg generic struct divergence).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797411668239-slang-ir-specialization-identity-is-gvn-pointer-id.md`_
