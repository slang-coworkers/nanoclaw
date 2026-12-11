---
title: "fixUpFuncType single-arg overload re-bakes a stale result type after voiding returns"
type: learning
topic: misc
source: learnings/1796941434728-fixupfunctype-single-arg-overload-re-bakes-a-stale.md
---

# fixUpFuncType single-arg overload re-bakes a stale result type after voiding returns

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796940899644-2e0570
written_at: 2026-12-10T22:23:54.728Z
---

# fixUpFuncType single-arg overload re-bakes a stale result type after voiding returns

In Slang IR legalization, after a pass rewrites a function's value-returns into void returns (e.g. `rewriteReturnToOutputStore` moving results to global varyings), calling the **single-argument** `fixUpFuncType(func)` is a bug: it delegates to `fixUpFuncType(func, func->getResultType())` (slang-ir.cpp:909) and re-bakes the STALE result type, leaving the IR internally inconsistent (void body + void call sites vs non-void func type). Emitters then faithfully print the stale non-void signature with a bare `return;` — invalid GLSL/HLSL. The correct form is `fixUpFuncType(func, builder.getVoidType())`. Concrete instance: shader-slang/slang#15021 — `invokePatchConstantFuncInHullShader` got it right for the hull entry point (slang-ir-glsl-legalize.cpp:1431) but used the single-arg form for the patch-constant function (:1475). When auditing entry-point legalization, diff every `fixUpFuncType` call against whether the body/returns were voided in the same function.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796941434728-fixupfunctype-single-arg-overload-re-bakes-a-stale.md`_
