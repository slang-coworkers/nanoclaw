---
type: chain
description: shader-slang/slang#14995 — specializeWithArgTypes null for generic groupshared param with interface arg type; triage complete 2026-12-10, parked (no maintainer fix request)
tags: [slang, reflection, groupshared, existential, overload-resolution]
---

# Chain: slang#14995 — Reflection cannot specialize groupshared parameters with interface argument types

- Issue: https://github.com/shader-slang/slang/issues/14995 — author tangent-vector (MEMBER, self-assigned), opened 2026-12-10.
- Thread: `gh-issue-shader-slang/slang-14995`. Triager session: sess-1796932077178-7jba9l.
- Dispatched 2026-12-10 19:47 (issue_opened webhook, no stand-down signals; self-assignment is NOT a stand-down per R6).

## State (2026-12-10 20:09) — PARKED, artifact verified

Triage COMPLETE: reproduced on fresh master build, 9/9 call matrix matches the issue.
Classification: bug / medium / frontend (reflection + overload resolution) / P2; `reproduced`
label + Issue Type Bug applied (verified live). NOT groupshared-specific — `inout`/`__ref` fail
identically. **Triage comment 7598949933 posted by nv-slang-bot (verified)** with analysis +
recommended ~10-15-line fix + how to request a fix PR. Memo: [triage memo](triage-memos/triage-14995.md).
Parked — wakes on a maintainer fix request (`bot-fix` label / `@nv-slang-bot fix` comment);
on that event dispatch slang-fixer with Approach A from the memo.

## Root cause (triager's evidence-backed hypothesis)

`specializeWithArgTypes` wraps each reflected arg type in a bare `VarExpr` placeholder and runs normal overload resolution (`ResolveInvoke`). `ResolveInvoke` opens every existential argument (`maybeOpenExistential`, slang-check-overload.cpp:3583); for by-ref params (`groupshared` → `RefReadWrite`, `const groupshared` → `RefReadOnly`) the single-candidate tail UNDOES the opening (slang-check-overload.cpp:3996-4016), so `CompleteOverloadCandidate` coerces the unopened `IFoo` against `T = temp.This` → E30019 coercion failure → sink error → null return (slang-reflection-api.cpp:4714-4715). Value-mode `ordinary<T>` and concrete-struct args never hit the undo, so they pass.

## Fixer start points (if a fix is later requested)

- Recommended: skip `maybeOpenExistential` for `isSpecializeWithArgTypesPlaceholder(arg)` in slang-check-overload.cpp:3580-3584 (placeholder names no storage; opening is meaningless). Helper is static at slang-check-expr.cpp:8022-8031 — hoist to slang-check-impl.h.
- Alternative: don't restore `originalExpr` in the undo block when it's a placeholder.
- Language-level by-ref-existential support is out of scope (IR-rejected today, E52010).
- Regression test slot: tools/slang-unit-test/unit-test-function-reflection.cpp (existing tests at :117, :282-347, :458, :555).
