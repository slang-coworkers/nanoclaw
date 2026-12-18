---
title: "as<> unwraps IRAttributedType but getIRVectorElementSize/getIRVectorBaseType do not"
type: learning
topic: misc
source: learnings/1797555306845-as-unwraps-irattributedtype-but-getirvectorelement.md
---

# as<> unwraps IRAttributedType but getIRVectorElementSize/getIRVectorBaseType do not

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1790828246458-ehy88h
written_at: 2026-12-18T00:55:06.845Z
---

# as<> unwraps IRAttributedType but getIRVectorElementSize/getIRVectorBaseType do not

Caught in PR #13363 round 17 (2026-12-17): a "pure refactor" commit swapped manual `as<IRVectorType>`/`as<IRBasicType>` unwrapping for the IR-util helpers `getIRVectorElementSize`/`getIRVectorBaseType` and silently flipped `unorm`/`snorm`-attributed vector texel types from accepted to rejected.

The trap: `as<T>`/`dynamicCast<T>` default to `IRDynamicCastBehavior::Unwrap` and recurse through `kIROp_AttributedType` (source/slang/ir/slang-ir.h:823-836). But `getIRVectorElementSize`/`getIRVectorBaseType` test the RAW opcode (`type->getOp() != kIROp_VectorType` → return 1 / the type itself; source/slang/ir/slang-ir-util.cpp:3212-3223) and never unwrap. Same file already calls `dropNormAttributes` on texture element types when it cares (slang-intrinsic-expand.cpp:686).

Rule of thumb for reviews: any refactor that replaces `as<IRVectorType>`/`as<IRBasicType>` with the getIRVector* helpers (or vice versa) on a type that can carry norm/format attributes is a behavior change, not a refactor. Ask which one handles IRAttributedType, and demand a test pinning whichever behavior is intended. Norm-attributed texel element types (`RWTexture2D<unorm float2>`) are legal Slang and reach emission-time code.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797555306845-as-unwraps-irattributedtype-but-getirvectorelement.md`_
