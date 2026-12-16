---
type: triage
---
# Triage: shader-slang/slang#15165 — Compiler crashes when a lambda captures a value of an interface type
Date: 2026-12-15 | Category: bug (compiler crash) | Severity: high | Priority: P2 | Component: frontend (checker; crash manifests in lower-to-ir) | Duplicate: no (related: #12923, closed, distinct failure mode)

## What's broken / being requested
`slangc` segfaults (Windows 0xC0000005 / Linux SIGSEGV 139) with no diagnostic when a lambda body
opens an existential — e.g. captures an interface-typed local and calls a method on it, or calls a
method on an interface-typed call result inside the body. Reported at master ee5122670, Windows.

## Repro (verified on top-of-tree HEAD 12cd7048a, Linux Release + Debug)
- `./build/Release/bin/slangc /tmp/t15165/repro.slang -target executable -o repro.exe` → SIGSEGV, all targets.
- `-no-codegen` exits 0 → crash is post-checker; `-dump-ir` emits zero `AFTER` headers → crash in generateIR (lower-to-ir).
- Differentials: concrete-typed capture OK (prints 10); interface local + method call with NO lambda OK;
  **interface-typed call opened INSIDE a lambda body with no capture ALSO crashes** (broader than the title);
  crash occurs even when the lambda is never invoked.

## Codebase digest (file:line)
- `visitLambdaExpr` slang-check-expr.cpp:~8910 — builds closure `LambdaDecl` (StructDecl), checks body in subcontext.
- `LambdaCaptureVisitor::maybeCaptureDecl` slang-check-expr.cpp:5764–5841 — capture field keeps interface type verbatim (:5813); body uses rewritten to `this.<field>`.
- `withParentLambdaExpr` slang-check-impl.h:~1543 — copies SemanticsContext **including `m_exprLocalScope`**: lambda body shares the enclosing expression-local scope (no fresh scope; confirmed via DeepWiki).
- `openExistential` slang-check-expr.cpp:~250 → bindings hoisted via `ExprLocalScope::addBinding` into the **enclosing** term, wrapping the closure ctor-invoke in `let fn = ...` (visitLambdaExpr:~9004–9008) — placing `this.<capture>` / opened temps outside the closure body.
- Lowering: `ExprLoweringVisitorBase::visitLetExpr` slang-lower-to-ir.cpp:~7741 → `visitMemberExpr` :6306 → `visitThisExpr` :6302 returns `context->thisVal` (null in main's scope) → `emitFieldExtract` on null base → SEGV at slang-ir.cpp:~5964 (verified by LD_PRELOAD SIGSEGV backtrace + addr2line at Debug build; fault addr 0x50).
- Tests: `tests/language-feature/lambda/` covers `this`-captures only; **no test captures an interface-typed local or opens an existential inside a lambda body** — coverage gap.

## Candidate approaches
### Approach A: Scope isolation in the checker (producer-side, root cause)
- Where: `visitLambdaExpr` (slang-check-expr.cpp:~8910) — check the lambda body in a fresh `ExprLocalScope` (mechanism exists: `withExprLocalScope(nullptr)`, cf. conditional-expression path), or make `withParentLambdaExpr` not share the scope.
- Behaviour delta: existential-opening LetExprs hoist into the closure's `operator()` body (where `this` is defined) instead of wrapping the enclosing initializer; both the capture and no-capture variants fixed.
- Tradeoffs: must confirm nothing else created during body checking relies on hoisting into the enclosing term (ctor argument conversion is checked after, in original context — should be unaffected).
- Risk: hoisting semantics for expression-local temps inside lambda bodies are subtle; needs full lambda + interface test sweeps.
### Approach B: Hardening in lowering (complementary, not a fix)
- Where: `visitThisExpr` lowering slang-lower-to-ir.cpp:~6302 — emit E99997 InternalError on null `thisVal` instead of returning null; `emitFieldExtract` null guard.
- Behaviour delta: future mis-scoped shapes fail loudly instead of SEGV.
- Tradeoffs: diagnostic-only; the valid program still fails to compile. Pair with A, never alone.
### Approach C: Reject with diagnostic
- Where: `maybeCaptureDecl` or `openExistential` under `m_parentLambdaExpr`.
- Behaviour delta: "capture of interface-typed value not supported" diagnostic (matches issue's expected-behavior option 2).
- Tradeoffs: forbids legitimate programs, doesn't fix the no-capture variant (3b), hides the real scoping bug. Not recommended.

## Recommended path
Mechanism: lambda body shares the enclosing `m_exprLocalScope` (`withParentLambdaExpr`, slang-check-impl.h:~1543), so `openExistential` bindings hoist into the enclosing term and wrap the closure ctor-invoke with expressions that belong inside `operator()`; lowering then derefs a null `thisVal`. Verified by: SIGSEGV repro on HEAD (`slangc repro.slang -target executable`), `-no-codegen` exit 0, zero `-dump-ir` headers, LD_PRELOAD backtrace → `emitFieldExtract` null base, and differential repros (crash with no capture; no crash without lambda).
Approach A (fresh ExprLocalScope for the lambda body in `visitLambdaExpr`), optionally paired with B's loud failure. Size ~40-80 lines incl. a new regression test.
Acceptance criteria: repro + 3b variant compile to executable printing 11 (capture variant) without crash; new tests for interface-typed capture and in-body existential opening; full `tests/language-feature/lambda/` and interface test sweeps pass; no regression in hoisted-temp reuse.

## Sources
- Local checkout HEAD 12cd7048a; explore subagent digest + LD_PRELOAD backtrace (Debug build 0c27bc309).
- DeepWiki Q&A: capture-field synthesis (same-type-field model, no existential special-case); `withParentLambdaExpr` scope-sharing confirmed (no lambda-specific fresh-scope isolation).
- Shared wiki: misc-f0909b3 crash-triage kit; #12923 lambda-capture family (1788770320317, 1788793839980).
