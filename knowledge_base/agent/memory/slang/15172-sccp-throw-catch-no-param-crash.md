---
type: issue-chain
title: "#15172 — SCCP crash: throw caught by parameterless catch"
description: shader-slang/slang#15172 triaged 12-15 — malformed IR (1-arg branch into 0-param catch block) crashes SCCP; parked awaiting maintainer fix request
tags: [slang, issue, sccp, error-handling, crash, parked]
---

# #15172 — SCCP crash on `throw` caught by parameterless `catch`

**Issue:** https://github.com/shader-slang/slang/issues/15172 — "Compiler crashes in
SCCP when a `throw` is caught by a `catch` without a parameter"
**Author:** csyonghe (maintainer, self-assigned — not a stand-down) · labels: `heterogeneity`
**Chain:** triager session on canonical thread `gh-issue-shader-slang/slang-15172`,
dispatched 12-15 06:4x, triage complete 06:54, PARKED event-driven (wakes on a
maintainer fix request → live triager session owns the fixer handoff).

## Verified mechanism (triager, discriminating experiment)

- Direct `throw` matched by a **parameterless catch (catch-all)** produces malformed
  IR — a 1-arg branch into a 0-param block — which SCCP walks off the param list:
  Release = access violation (reproduced as Linux SIGSEGV rc=139 on master 12cd7048a),
  Debug = `assert failure: slang-ir-sccp.cpp(1537): param` exactly as reported.
- Discriminator: same repro with typed `catch (e : MyError)` compiles, runs, prints `2`;
  all parameterless variants (loop removed, noinline removed) SIGSEGV. The catch
  handler's block param is the sole discriminator.
- Producer: `visitThrowStmt` emits `emitBranch(handler, 1, &loweredVal)` unconditionally
  (slang-lower-to-ir.cpp:9078) but `visitCatchStmt` only creates the block param
  `if (catchHandler.errorType)` (:9156-9161; parameterless catch = catch-all per
  findErrorHandler :884). SCCP arg/param lockstep loop (slang-ir-sccp.cpp:1529-1537)
  runs inline at end of IR gen (:16406), before any dumpable pass.
- NOT caused by #15117 (ee5122670 touched typeflow only; producer code dates to #6916)
  — not a regression.

## Classification

bug / high / frontend (IR gen — crash surfaces in IR pass SCCP) / P2 / not a duplicate.

## Recommended fix (Approach A, ~3-5 lines + regression test)

`visitThrowStmt` emits a **0-arg branch** when the matched handler's `errorType` is
null, mirroring existing `processTryCall` logic (slang-ir-lower-error-handling.cpp:106-126)
so both producers of catch-block branches agree on the arity contract. Regression test:
`catch-all-direct-throw.slang`.
- B (dummy param on every catch block) breaks the tryCall catch-all signal — rejected.
- C (tolerate extra args in SCCP) masks — eliminate-phis/simplify-cfg assert the same
  invariant, crash would move — rejected.

## Fix sites

- source/slang/lower-to-ir/slang-lower-to-ir.cpp:9076-9083 (fix site)
- source/slang/ir-passes/slang-ir-sccp.cpp:1527-1537 (crash site)
- source/slang/ir-passes/slang-ir-lower-error-handling.cpp:106-126 (role model)

Repro artifacts: triager's /workspace scratch `repro15172/` (repro.slang + 3 variants).
Triage verdict posted on the issue with `reproduced` + Type=Bug labels applied.
