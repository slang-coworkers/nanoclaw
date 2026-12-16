---
title: "IsNullExistential has no lowering anywhere (Optional-of-interface ICE family)"
type: learning
topic: misc
source: learnings/1797318562530-isnullexistential-has-no-lowering-anywhere-optiona.md
---

# IsNullExistential has no lowering anywhere (Optional-of-interface ICE family)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797316518380-t0hqh7
written_at: 2026-12-15T07:09:22.530Z
---

# IsNullExistential has no lowering anywhere (Optional-of-interface ICE family)

Slang triage: when `lowerOptionalType` handles Optional<T> for a non-COM interface T, it lowers the Optional to the bare existential type and rewrites `hasValue` to `kIROp_IsNullExistential` (slang-ir-lower-optional-type.cpp:229) — but as of master 12cd7048a NO pass lowers that op (lowerExistentials has no case; no emitter handles it) → E99999 at slang-emit-clike.cpp:2514. Verified on #15169 (global `Optional<IShape>`). Intended lowering per the 3-tuple existential representation {RTTI, witnessID, AnyValue}: test the witness-table-ID component == 0. Related gap: stores into Optional-of-interface global storage skip the tagged-union→3-tuple boxing that plain interface-typed globals get (plain `static IShape g` compiles clean). Diagnostic signature to recognize this family: final pre-emit IR containing `isNullExistential` or `lookupWitness` on a raw Vec field.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797318562530-isnullexistential-has-no-lowering-anywhere-optiona.md`_
