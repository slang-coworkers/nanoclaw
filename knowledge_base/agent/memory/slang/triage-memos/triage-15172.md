---
type: triage
title: "Triage: slang#15172 — SCCP crash on throw caught by parameterless catch"
description: "Direct throw into a catch-all produces branch(1 arg)→block(0 params); SCCP walks past params and crashes. Fix: visitThrowStmt emit 0-arg branch for catch-all handlers."
tags: [slang, triage, sccp, error-handling, heterogeneity, crash]
---

# Triage: shader-slang/slang#15172 — Compiler crashes in SCCP when a `throw` is caught by a `catch` without a parameter
Date: 2026-12-15 | bug | severity: high | priority: P2 | component: frontend (IR gen) | duplicate: no

## What's broken / being requested
`slangc repro.slang -target executable` crashes: Release = access violation (Windows 0xC0000005,
Linux SIGSEGV), Debug = `InternalError assert failure: slang-ir-sccp.cpp(1537): param`.
Trigger: a direct `throw MyError.Fail;` whose best-matching handler is a parameterless `catch {}`.
Found via random-program testing alongside #15117 (unrelated — confirmed below).

## Repro
- Original (do/while + [noinline]): `/workspace/agent/scratch/repro15172/repro.slang` — Release rc=139 (SIGSEGV).
- Variant A (loop removed): still SIGSEGV — loop incidental.
- Variant C ([noinline] removed): still SIGSEGV — noinline incidental.
- Variant B (typed `catch (e : MyError)`): compiles, runs, prints `2` — the discriminator is the
  catch handler's block param, nothing else.
- Repro command: `/workspace/agent/slang/build/Release/bin/slangc repro.slang -target executable -o repro.exe`

## Codebase digest (verified at master 12cd7048a)
- `source/slang/lower-to-ir/slang-lower-to-ir.cpp:9076-9083` `visitThrowStmt`: matched handler →
  `builder->emitBranch(handler.errorHandler, 1, &loweredVal)` at :9078 — ALWAYS 1 arg.
- `:879-890` `findErrorHandler`: matches `!handler->errorType || handler->errorType == type` at
  :884 — a parameterless catch is a catch-ALL and matches any throw.
- `:9136-9161` `visitCatchStmt`: catch block gets an `IRParam` ONLY `if (catchHandler.errorType)`
  (:9156-9161); `errorType` is null exactly when `stmt->errorVar` is null (:9137-9138).
  ⇒ parameterless catch ⇒ handler block with 0 params. Branch(1 arg) → block(0 params) = malformed
  IR, born at IR gen.
- `source/slang/ir-passes/slang-ir-sccp.cpp:1527-1537` SCCP executes an `IRUnconditionalBranch` by
  walking args and params in lockstep: `for (aa=0; aa<argCount; ++aa, pp=pp->getNextParam())` with
  `SLANG_ASSERT(param)` at :1537. With 1 arg, 0 params: pp walks off the param list — Debug asserts,
  Release reads garbage → crash. SCCP runs inline at end of IR gen
  (`slang-lower-to-ir.cpp:16406`), before any dumpable named pass, which is why `-dump-ir` dies with
  empty output (stdout buffering; SCCP is not a wrapped pass).
- The tryCall path handles the same case CORRECTLY:
  `source/slang/ir-passes/slang-ir-lower-error-handling.cpp:106-126` `processTryCall` branches to
  the fail block WITH the error arg only `if (failBlock->getFirstParam())`, else plain branch —
  the fix's role model.
- DeepWiki confirms the malformed shape also breaks `eliminate-phis` and `simplify-cfg`
  (both assert arg/param equality) — patching SCCP alone just moves the crash.
- Tests: `tests/language-feature/error-handling/` covers catch-all only via `try`-call failures
  (catch-all.slang etc.); NO test does a direct `throw` into a parameterless catch. Stale gitignored
  leftovers `catch-all-direct-throw.slang.actual` (Aug 5, older tree) show `sccp.cpp(1289): param` —
  same bug hit before via a since-deleted test; first filed report is #15172.
- Not caused by #15117/#15113: `ee5122670` touched only typeflow files
  (slang-ir-typeflow-set.cpp/specialize.cpp); producer code dates to #6916 (57c3f9382), SCCP
  assert to #671 (c9ad36868). Not a regression — never worked.

## Candidate approaches
  ### Approach A (RECOMMENDED): producer-side — emit 0-arg branch for catch-all handlers
    - Where: `source/slang/lower-to-ir/slang-lower-to-ir.cpp:9076-9079` (`visitThrowStmt`)
    - Behaviour delta: when the matched handler's `errorType` is null (catch-all), emit
      `builder->emitBranch(handler.errorHandler)` with no args; keep the 1-arg branch for typed
      handlers. Mirrors the existing `processTryCall` logic (lower-error-handling.cpp:106-126),
      so both producers of catch-block branches then agree on the arity contract.
    - Tradeoffs: none of substance — restores the IR invariant (branch args == block params) at
      its source; no consumer changes.
    - Risk: near zero; the catch-all handler ignores the thrown value by construction, so dropping
      the arg changes no semantics.
  ### Approach B: always create a dummy param on the catch block (visitCatchStmt :9156)
    - Where: `source/slang/lower-to-ir/slang-lower-to-ir.cpp:9156-9161`
    - Behaviour delta: catch-all block gets an unnamed param.
    - Tradeoffs: BREAKS the tryCall path — `processTryCall` uses `failBlock->getFirstParam()`
      as its "fail block carries error value" signal (:106); a dummy param would flip catch-all
      tryCall failures into the typed path. Also needs a name-less temp binding. Ruled out.
    - Risk: high — changes existing catch-all behavior (tests catch-all.slang etc.).
  ### Approach C: make SCCP tolerate extra args (consumer-side, sccp.cpp :1529)
    - Where: `source/slang/ir-passes/slang-ir-sccp.cpp:1529-1537`
    - Behaviour delta: clamp the loop to the param list.
    - Tradeoffs: masks malformed IR; `eliminate-phis` and `simplify-cfg` assert the same invariant,
      so the crash moves, not dies. Violates repo methodology (never patch consumers for bad
      producer shapes). Ruled out.
    - Risk: hides future producer bugs.

## Recommended path
  Mechanism: `visitThrowStmt` unconditionally passes the thrown value as a branch argument
  (slang-lower-to-ir.cpp:9078) to a handler block that has no parameter when the catch is
  parameterless (visitCatchStmt :9156-9161, matched by findErrorHandler :884) —
  VERIFIED by the discriminating experiment: variantB (`catch (e : MyError)`) compiles+prints 2,
  variantA (same minus the catch param) SIGSEGVs; loop and `[noinline]` proven incidental.
  Approach A: in `visitThrowStmt`, emit the error arg only when `handler.errorType` is non-null
  (~3 lines in one file) + regression test
  `tests/language-feature/error-handling/catch-all-direct-throw.slang` (name matches the existing
  stale .actual leftovers). Accept when: original repro compiles with `-target executable` and
  prints `2`; variant A compiles; variant B unchanged; full
  `slang-test tests/language-feature/error-handling/` passes. Size: ~3-5 changed lines + test.
  No stack needed.

## Sources
- Local code reading (2 explore subagents + direct file reads at 12cd7048a; all file:line above re-verified by direct read).
- DeepWiki Q&A: throw/catch lowering semantics (search e438f69e) and SCCP arg/param assumptions (search dedce4bd).
- Live experiments: Release slangc (current working tree) — repro SIGSEGV; variants A/B/C as above.
- Related: #14067 (same getSuccessors/Throw blind-spot family, different site), #14893 (SCCP lattice pitfalls, unrelated mechanism), #15117/#15113 (reporter context, not causal).
