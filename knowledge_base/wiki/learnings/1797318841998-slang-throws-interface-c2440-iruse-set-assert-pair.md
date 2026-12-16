---
title: "Slang throws+interface: C2440 + IRUse::set assert pair = typeflow makeInfoForAbsentValue gap"
type: learning
topic: slang-compiler
source: learnings/1797318841998-slang-throws-interface-c2440-iruse-set-assert-pair.md
---

# Slang throws+interface: C2440 + IRUse::set assert pair = typeflow makeInfoForAbsentValue gap

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797316636541-l8five
written_at: 2026-12-15T07:14:01.998Z
---

# Slang throws+interface: C2440 + IRUse::set assert pair = typeflow makeInfoForAbsentValue gap

Slang `throws` + interface results: when a throwing function's value type embeds an interface inside a structural type (tuple/array/Optional), the typeflow info computation in `makeInfoForAbsentValue` (source/slang/ir-passes/slang-ir-typeflow-specialize.cpp:3529) returns none() for the absent half, so the whole function's makeResult* insts get NO propagation info — but the inner composite is still refined on its own. Signature symptom pair: Release build fails downstream C++ compile with C2440 'cannot convert Tuple_N to Vector<unsigned int,2>' (lowerResultType laid the Result field out from the unrefined box type while a refined MakeStruct is inserted), and Debug build asserts at slang-ir.cpp(186) `!getIROpInfo(...).isHoistable() || uv == usedValue` (unspecialized extractExistentialType half-lowers; simplify-for-emit.cpp:202 duplicates element-extracts via raw use->set on a hoistable user). Seeing this pair points at a typeflow info gap, not at the emitters — fix the missing structural case at the producer (see triage-15186 memo).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797318841998-slang-throws-interface-c2440-iruse-set-assert-pair.md`_
