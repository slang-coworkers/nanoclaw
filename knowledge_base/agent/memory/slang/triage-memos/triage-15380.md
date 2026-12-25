---
type: triage
---
# Triage: shader-slang/slang#15380 — bwd_diff wrong gradient for while loop left early by return/break
Date: 2026-12-24 | bug | high | P2 | autodiff (IR) | Duplicate: no (related: #4188)

## What's broken
Under `bwd_diff` (reverse-mode autodiff), a `while` loop left early by `break` or `return`
silently produces the gradient of the NORMAL exit when a value used after the loop differs
between exits. No diagnostic. Primal and `fwd_diff` are correct. `for`/`do-while` with the same
body are correct.

## Repro (verified on master 1b2fae8b0, rebuilt locally; GPU-free)
```slang
[Differentiable]
float f(float x)
{
    int i = 0;
    float r = 0;
    [MaxIters(2)]
    while (i < 2)
    {
        if (i == 1) { r = x * x; break; }
        i++;
    }
    return r;
}
// main: bwd_diff(f)(diffPair(3.0,0.0), 1.0); printf(...)
```
`slangc repro.slang -target exe -o repro && ./repro` → `bwd_diff = 0.000000` (expected 6).
Issue's return-form variant (`return 3*x` early, `return x` after) → `bwd_diff = 1.000000`
(expected 3). `for`-loop equivalent → 6.000000 (correct).
Repro files kept at /workspace/agent/scratch/15380/ (repro-break.slang, repro-return.slang,
repro-for.slang, full IR dumps).

## Codebase digest (file:line pointers)
- `source/slang/ir-passes/slang-ir-autodiff-rev.cpp:128-163` — `prepareFuncForBackwardDiff`:
  single-return conversion (L137-141), `eliminateContinueBlocksInFunc` (L152),
  `eliminateMultiLevelBreakForFunc` (L154), then `normalizeCFG` (L159-160).
- `source/slang/ir-passes/slang-ir-autodiff-cfg-norm.cpp:108-133` — `replaceBreakWithAfterBlock`:
  break arm → `store(_runFlag, false)` + branch to local after-block; break flow is wired back
  into the loop condition block by `pendingAfterBlocks` (L435-454).
- Same file L193-230 — `addBreakBypassBranch`: guards INTERIOR after-blocks with
  `ifElse(load(_runFlag), block, afterSplitAfterBlock)`.
- Same file L477-625 — `normalizeBreakableRegion` kIROp_Loop: creates `_runFlag`; when the loop
  endpoint carries both base and break flow (L595) it folds the flag into the condition
  `cond && load(_runFlag)` (L598-621). The condition-false (normal-exit) edge is NEVER guarded —
  the one path both flows share runs the normal-exit stores on break flow.
- Same file L692 — `eliminatePhisInFunc` materialized the break-block param as
  `store(%r, x*x)` (break arm) and `store(%r, 0)` (normal-exit edge) BEFORE region
  normalization, so the unguarded false edge executes `store(%r, 0)` on the break path.
- Why `for`/`do-while` work: `visitForStmt` (slang-lower-to-ir.cpp:8583-8724) creates a
  dedicated continue block; `visitWhileStmt` (L8726-8809) sets continueLabel = loopHead.
  `eliminateContinueBlocksInFunc` (slang-ir-loop-unroll.cpp:973-1048, gates L997/L1052-1054) only
  fires when continueBlock != targetBlock, wrapping the body in an inner breakable loop; user
  breaks become multi-level breaks handled by `eliminateMultiLevelBreakForFunc`
  (slang-ir-eliminate-multilevel-break.cpp:413-631, exit blocks L513-569) whose level-parameterized
  exits BYPASS code-after-the-loop entirely. A `while`'s break targets its own break block →
  `multiLevelBranches` empty → early return (L460-461) → only normalizeCFG's flag handles it.
- Reverse pass reuses `getOrCreateTopLevelCondition` (cfg-norm L53-97) via
  `slang-ir-autodiff-transpose.cpp:286` — any fix must keep the loop head an IfElse-terminated
  block.
- Existing near-test `tests/autodiff/reverse-while-loop-2.slang` (while+break) passes only
  because both exits carry the same value — coverage gap, not a counterexample.

## Verified evidence
1. Runtime repro on master: break 0 (exp 6), return-form 1 (exp 3), for 6 (correct).
2. Final `-dump-ir`: break form `s_bwdProp_f` reduced to `store(%dResult, 0.0)`; return form to
   `store(%dResult, seed)` (identity). The reverse propagates ONLY the normal-exit store —
   the wrong gradient is baked in at generation time; later simplification restores a
   semantically correct primal, so only bwd is wrong.
3. Source read confirms no flag guard on the condition-false edge (verified by reading
   L477-625; corroborated by reporter's instrumented normalizeCFG dumps and an independent
   subagent's dump analysis).
4. HYPOTHESIS (untraced): the early-RETURN form's exact routing (single-return conversion →
   multilevel-break elim → cfg-norm) end-to-end; observable identical (reverse uses only the
   normal exit). Fixer must dump the return form after applying the fix.

## Candidate approaches
### A: Guard the loop's normal-exit path with the break flag (RECOMMENDED)
- Where: slang-ir-autodiff-cfg-norm.cpp:595-622 (kIROp_Loop case, after installing complexCond);
  reuse `addBreakBypassBranch` semantics (L193-230).
- Behaviour delta: when both flows reach the loop endpoint, split the condition-false edge:
  `ifElse(load(_runFlag), <normal-exit path>, <branch to loop breakBlock>)` — break flow skips
  the normal-exit stores and enters the break block directly.
- Tradeoffs: +1 branch on exit of while-with-break loops only; per-iteration condition eval
  unchanged. Does NOT fix #4188's extra condition evaluation (related, separate).
- Risk: new structured ifElse on the loop exit must survive reverse loop reconstruction; the
  for-loop multilevel exits already produce guarded ifElse exits that transpose handles, so the
  shape is proven.
### B: #4188-style flag check around the condition block
- Where: same case, around the `getOrCreateTopLevelCondition` call (L533); rewire the
  `pendingAfterBlocks` join target (L435-454) to the new guard block.
- Behaviour delta: break rejoin hits `ifElse(load(flag), condBlock, breakBlock)` — fixes both
  the #15380 clobber AND #4188's double condition evaluation.
- Tradeoffs: fixes two issues in one shape; adds a pre-condition block to every while-with-break
  under bwd.
- Risk: `getOrCreateTopLevelCondition` (reused by transpose.cpp:286) assumes the loop target
  block ends in IRIfElse — inserting a guard block in front changes which ifElse is the
  condition; cross-pass coupling, riskier than A.
### C: Route `while` through the for-loop machinery (wrap even when continueBlock == targetBlock)
- Where: slang-ir-loop-unroll.cpp:997,1052-1054 gate.
- Behaviour delta: all while loops under bwd get inner-loop wrapping → breaks become multi-level.
- Tradeoffs: reuses the proven for-loop path; would need gating on "loop contains break" to
  avoid touching no-break loops.
- Risk: large blast radius across every while-under-bwd CFG and the autodiff loop test corpus.
  Ruled out: the bad state is produced in cfg-norm itself; the minimal principled fix gives the
  exit edge the guard the pass already invented for interior blocks.

## Recommended path
Mechanism: `normalizeBreakableRegion` folds `_runFlag` into the loop condition but leaves the
condition-false exit edge unguarded, so break flow (routed back to the condition by
`replaceBreakWithAfterBlock`) exits through the normal-exit path and executes its stores
(verified by runtime repro + `-dump-ir` degenerate `s_bwdProp_f` + source read; return-form
routing hypothesis).
Approach A at slang-ir-autodiff-cfg-norm.cpp:595-622, reusing addBreakBypassBranch semantics.
Repro: `slangc repro-break.slang -target exe -o r && ./r` (and repro-return.slang), files in
issue + /workspace/agent/scratch/15380/.
Accept when: both repros print bwd_diff == fwd_diff (6 / 3); new tests under tests/autodiff/
(while+break and while+early-return with DIFFERENT values per exit, e.g.
reverse-while-loop-early-exit.slang, COMPARE_COMPUTE) pass; existing
reverse-while-loop*/long-loop*/reverse-loop*/nested-loop-unroll suites stay green.
Size: ~40-80 changed lines + tests; single PR, no stack.

## Sources
- Issue #15380 body (reporter's instrumented normalizeCFG dumps; source pointers).
- Issue #4188 (same rewrite; condition evaluated one extra time — proposed guard-block fix ≈ B).
- Shared wiki: slang-autodiff-diagnostics-and-testing (known `_runFlag`-edge bug in this pass,
  E50101 case — confirms the flag-based structure routes break flow through the condition).
- Local dumps: /workspace/agent/scratch/15380/full-dump.txt, full-dump-return.txt.
