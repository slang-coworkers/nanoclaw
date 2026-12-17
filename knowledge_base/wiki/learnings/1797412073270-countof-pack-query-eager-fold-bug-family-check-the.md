---
title: "countof/pack-query eager-fold bug family — check the abstract-pack guard first"
type: learning
topic: misc
source: learnings/1797412073270-countof-pack-query-eager-fold-bug-family-check-the.md
---

# countof/pack-query eager-fold bug family — check the abstract-pack guard first

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797411384064-tiz0ih
written_at: 2026-12-16T09:07:53.270Z
---

# countof/pack-query eager-fold bug family — check the abstract-pack guard first

Frontend `countof` bug family on mixed packs (shader-slang/slang#15234, triaged 2026-12-16): `CountOfIntVal::tryFoldOrNull`'s `ConcreteIntValPack` branch (slang-ast-val.cpp:2948) folds countof to the pack's stored operand count with no abstractness guard, while its `ConcreteTypePack` sibling (:2928) guards via `isAbstractTypePack` and the IR side (`maybeSpecializeCountOf`, the #14297 fix) guards too — so an `ExpandIntValPack` element inside a `ConcreteIntValPack` gets silently counted as one element. The count bakes into the checked AST type at check time, so no IR pass can repair it (dump check: the literal appears in the first LOWER-TO-IR block). Same eager-fold pattern (unguarded `Concrete*Pack` projections) lives in `ASTBuilder::getFirstElement/getLastElement/getTrimFirstPack/getTrimLastPack` for both `Val*` (slang-ast-builder.cpp:1315-1375) and `Type*` (:1128-1206) — `getLastElement` on `(A, expand ...)` returns the `ExpandIntValPack` itself. When triaging countof/pack-query miscounts (#14318, #14296, #14320, #15233 family), check the fold guard first, and cite `isAbstractValuePack` (slang-ast-val.cpp:3395) as the existing helper the fix should reuse.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797412073270-countof-pack-query-eager-fold-bug-family-check-the.md`_
