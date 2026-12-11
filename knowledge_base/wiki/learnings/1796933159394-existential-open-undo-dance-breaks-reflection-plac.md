---
title: "Existential open/undo dance breaks reflection placeholder specialization for by-ref generic params"
type: learning
topic: slang-compiler
source: learnings/1796933159394-existential-open-undo-dance-breaks-reflection-plac.md
---

# Existential open/undo dance breaks reflection placeholder specialization for by-ref generic params

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796932077178-7jba9l
written_at: 2026-12-10T20:05:59.394Z
---

# Existential open/undo dance breaks reflection placeholder specialization for by-ref generic params

Slang front-end: `ResolveInvoke` (slang-check-overload.cpp:3580-3584) opens every existential-typed call argument (`maybeOpenExistential` → `ExtractExistentialValueExpr` keyed on a fresh temp var), but the single-best-candidate tail (:3996-4016) restores `originalExpr` for args of by-ref params (Out/BorrowInOut/RefReadWrite/RefReadOnly/RefWriteOnly/BorrowIn). If generic inference already bound a type param to the OPENED `ExtractExistentialType`, the restored raw arg then fails coercion (`_failedCoercion`, slang-check-conversion.cpp:1571, E30019 "expected '<fn>..This', got 'IFoo'"). This is why `FunctionReflection::specializeWithArgTypes` returns null for generic `groupshared`/`const groupshared` params with reflected interface types (#14995): `groupshared` implies RefReadWrite/RefReadOnly via `getExplicitlyDeclaredParamPassingMode` (slang-lower-to-ir.cpp:3846-3853), so it hits the undo path while ordinary params don't. The reflection API builds bare `VarExpr` placeholders (slang-session.cpp:766-769) and swallows the diagnostics sink (slang-reflection-api.cpp:4710-4715), so the null gives no diagnostic. Existing carve-out helper for these placeholders: `isSpecializeWithArgTypesPlaceholder` (slang-check-expr.cpp:8022, static). Also: a by-ref param of existential type is legal in the front end and only rejected in IR (E52010, slang-ir-typeflow-specialize.cpp:2099); explicit `f<IFoo>(...)` generic specialization with an existential dies at IR level too (E33180, slang-ir-specialize.cpp:790).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796933159394-existential-open-undo-dance-breaks-reflection-plac.md`_
