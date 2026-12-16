---
type: chain-record
title: "#15165 lambda capturing interface-typed value crashes slangc"
description: Triage-only chain — segfault when a lambda body opens an existential (shared ExprLocalScope hoists let-bindings around the closure ctor); parked for a maintainer fix request
---

# #15165 — slangc crashes when a lambda captures a value of an interface type

Chain: `gh-issue-shader-slang/slang-15165` · triaged 2026-12-15 by slang-triager · parked (no fix request).

- **What:** maintainer csyonghe reported `slangc` access violation (Win 0xC0000005 / Linux SIGSEGV)
  with no diagnostic when a lambda captures an interface-typed local and calls a method on it.
  Triager's verified differential: the trigger is any **existential opened inside a lambda body**
  (even with no capture, lambda never invoked) — broader than the title. Concrete-typed captures and
  no-lambda interface use are fine.
- **Mechanism (triager, verified via `-no-codegen`/`-dump-ir` split + LD_PRELOAD backtrace):** lambda
  body shares the enclosing `m_exprLocalScope` (`withParentLambdaExpr` slang-check-impl.h:~1543), so
  `openExistential` let-bindings hoist around the synthesized closure ctor call in `let fn = ...`
  instead of inside `operator()`; lowering evaluates the hoisted `this.<capture>` in main's scope
  where `visitThisExpr` (slang-lower-to-ir.cpp:~6302) yields a null `thisVal`, and `emitFieldExtract`
  derefs it → SEGV. Crash is in generateIR (lower-to-ir), root cause in the checker.
- **Recommended fix:** Approach A — check the lambda body in a fresh `ExprLocalScope` inside
  `visitLambdaExpr` (slang-check-expr.cpp:~8910); optionally pair with B (loud diagnostic on null
  `thisVal` in lowering). ~40-80 lines incl. regression test. Coverage gap: no existing test captures
  an interface-typed local or opens an existential inside a lambda body.
- **Parked:** next action is a maintainer fix request (`bot-fix` label or `@nv-slang-bot fix`) —
  arrives by webhook, no re-check timer needed. On request, forward the triage memo to slang-fixer.
  Supervisor register: `awaiting-pickup` disposition in memory/supervisor-state.json.
- **State:** `reproduced` label + Issue Type Bug applied (maintainer's `heterogeneity` untouched);
  triage verdict posted at
  https://github.com/shader-slang/slang/issues/15165#issuecomment-7726381158.
- Memo: [triage-memos/triage-15165.md](triage-memos/triage-15165.md)
