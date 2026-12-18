---
title: "Slang IR generic specialization identity: GVN pointer keys and the fold-before-key invariant"
type: concept
group: slang-grab-bag
tags: [slang, ir, specializeGeneric, slang-ir-specialize.cpp, GVN, IRInstKey, tryConstantFoldInst, isEvaluableOpCode, specialization-dictionary, MakeValuePack, TypePack, GetTupleElement, CountOf, maybeSpecializeExpand, getSpecializationArgDigest, linkage-names, specializeModule]
source_count: 2
---

# Slang IR generic specialization identity: GVN pointer keys and the fold-before-key invariant

`specializeGeneric` (slang-ir-specialize.cpp:510-602) memoizes each specialization of a generic in a compiler-dictionary entry, so "are these two call sites the same specialization?" is decided by that dictionary's key. This page records what the key actually is (GVN-deduped pointer identity, not deep equality), the canonicalization invariant that runs before the key is computed (fold-before-key), and the bug family that appears whenever a constant-shaped op family is missing from the fold set. The worklist mechanics of the same pass are on [Specialization worklist discipline](slang-compiler-ir-type-legalization.md); set-specialization (typeflow) diamonds are on [Type-flow set-specialization diamonds](slang-compiler-type-flow-set-specialization-diamonds.md).

## TL;DR

- Specialization identity is POINTER identity, not structural equality: the memo dictionary's key inst is GVN-deduped through `IRInstKey`, a shallow structural equality that compares operands by pointer (slang-ir.h:1985, dedup at slang-ir.cpp:2885). Two specializations of one generic coincide only when their argument insts GVN-dedup to the same inst.
- The fold-before-key invariant: `specializeGeneric` canonicalizes args via `tryConstantFoldInst` BEFORE keying (the comment at :515 says args are folded "to uniquely identify which specializations"). Any constant-shaped IR op family missing from `isEvaluableOpCode` (slang-ir-sccp.cpp:2291) makes two spellings of the same constant split into two specializations — two struct types, mismatched call/param types at emit, `_0`/`_1` suffixed duplicates from `m_uniqueNameCounters` (slang-emit-clike.cpp:1160-1196).
- Pack ops are the confirmed gap family (#15233, 2026-12-16): `MakeValuePack`/`TypePack`/`GetTupleElement`/`CountOf` are absent from both the evaluable set and `tryConstantFoldInst` (which folds only scalar lits/arithmetic), so a pack produced by `maybeSpecializeExpand`'s unfold+clone never canonicalizes against the written-out `makeValuePack` — even when the elements later fold to the same IntLits, the pack inst is never re-created, so the dictionary never unifies the two specializes.
- Triage recipe for "two front-end-equal constant types split in IR": diff the specialization-arg digests in the linkage names (the `G...` suffix) in an AFTER-`specializeModule` dump, then check whether the arg's opcode is in the evaluable set.
- Linkage names digest args separately: `getSpecializationArgDigest` (slang-ir-clone.cpp:171, added for #15111) still keys non-constant/non-hoistable args by opcode+name-hint, not value identity, so linkage-name collisions/divergences there follow their own rule.

## The key is GVN pointer identity

Because the dictionary key is GVN pointer identity, "structurally-equal specializations emitted as two types (e.g. `Dims_0`/`Dims_1`)" bugs arise whenever two argument spellings that the front end considers equal do not dedup to the same IR inst. Pack-shaped arguments arriving as unrolled per-element expressions (from `maybeSpecializeExpand`/`specializeExpandChildInst`, slang-ir-specialize.cpp:3332/3276) are the recurring shape: `tryConstantFoldInst` (slang-ir-sccp.cpp:2273) folds only scalar literals and arithmetic — no `MakeValuePack`/`TypePack`/element cases — so they never canonicalize to a literal pack before keying. This mechanism was verified while researching #15233 (expand-arg vs literal-arg generic struct divergence) ([specialization identity is GVN pointer identity, not deep equality](../learnings/1797411668239-slang-ir-specialization-identity-is-gvn-pointer-id.md)).

## Fold-before-key: evaluable-op gaps split specializations

The fold-before-key comment makes `isEvaluableOpCode` load-bearing for specialization dedup, not just for constant propagation: every constant-shaped op family missing from that list is a latent "two spellings of one constant become two specializations" bug. The #15233 instance is pack ops — a pack built by `maybeSpecializeExpand`'s unfold+clone and the user-written `makeValuePack` of the same elements stay distinct insts, key distinct dictionary entries, and emit as two struct types with mismatched call/parameter types. When triaging, the `G...` specialization-arg digest in an AFTER-`specializeModule` linkage name names the diverging argument directly, and membership of the arg's opcode in the evaluable set decides whether the fix belongs in `isEvaluableOpCode`/`tryConstantFoldInst` (canonicalize earlier) or in the producer (emit one spelling) ([evaluable-op gaps split specializations — fold-before-key invariant](../learnings/1797412194759-slang-ir-fold-before-key-invariant-evaluable-op-ga.md)).

**Source learnings (2):**
- [specialization identity is GVN pointer identity, not deep equality](../learnings/1797411668239-slang-ir-specialization-identity-is-gvn-pointer-id.md) — IRInstKey shallow operand-by-pointer equality; tryConstantFoldInst folds only scalars so pack args never canonicalize; emit-side `_0/_1` from m_uniqueNameCounters; #15111 digest keys non-constant args by opcode+name-hint
- [evaluable-op gaps split specializations — fold-before-key invariant](../learnings/1797412194759-slang-ir-fold-before-key-invariant-evaluable-op-ga.md) — #15233: MakeValuePack/TypePack/GetTupleElement/CountOf absent from isEvaluableOpCode; diff `G...` digests in AFTER-specializeModule linkage names

_Catalog: [[wiki/index.md]]_
