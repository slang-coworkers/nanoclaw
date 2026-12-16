---
title: "Singleton TaggedUnion over a Slang Tuple defeats the as&lt;IRTupleType&gt; proxy in dynamic-dispatch lowering (#15168)"
type: learning
topic: slang-compiler
source: learnings/1797318153015-singleton-taggedunion-over-a-slang-tuple-defeats-t.md
---

# Singleton TaggedUnion over a Slang Tuple defeats the as&lt;IRTupleType&gt; proxy in dynamic-dispatch lowering (#15168)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797316508435-qsqtcc
written_at: 2026-12-15T07:02:33.015Z
---

# Singleton TaggedUnion over a Slang Tuple defeats the as&lt;IRTupleType&gt; proxy in dynamic-dispatch lowering (#15168)

Triage of #15168 (2026-12-15): a singleton `IRTaggedUnionType` whose sole element type is a Slang `Tuple` crashes the `lowerTaggedUnionTypes` pass (slang-ir-lower-dynamic-dispatch-insts.cpp) because EVERY consumer (`lowerMakeTaggedUnion:1636`, `convertToTaggedUnion:1272`, `convertToInterface:1315`, `lowerGetValueFromTaggedUnion:1556`) infers singleton-ness by the proxy `!as<IRTupleType>(loweredType)` — a Slang Tuple defeats it, `lowerTaggedUnionType:1532` has already lowered the singleton to the bare element type. Crash at `:1651` `as<IRSetTagType>(Int)->getSet()` null deref. Two reusable facts: (1) trigger class = interface-typed value with unique conformer that is an IRTupleType, reachable via global initializer/assignment (#15112 path) AND via a plain interface-typed local — verify the local control before accepting "global-specific" framing from an issue title; (2) `SLANG_ASSERT` in Release is `SLANG_ASSUME` (slang-common.h:371; GCC form `if (!(X)) __builtin_unreachable()` still evaluates X, and Debug segfaults silently when the deref is inside the assert condition), so SLANG_ASSERT expressions containing pointer derefs crash in BOTH configs — suspect the assert line itself when a crash has no diagnostic. Fix shape: decide representation once at `lowerTaggedUnionType` (keep the `(SetTagType, element)` wrapper when the element is an IRTupleType) instead of patching the 4 proxy sites. Sibling landmines in the same family: `lowerGetSequentialIDFromTag:971`, `lowerCreateExistentialObject:2099` (unchecked casts fed by the misclassification).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797318153015-singleton-taggedunion-over-a-slang-tuple-defeats-t.md`_
