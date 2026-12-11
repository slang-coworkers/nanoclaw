---
type: triage
---
# Triage: shader-slang/slang#15012 — Constant propagation through field stores
Date: 2026-12-10 | bug | medium | P2 | IR (SSA promotion / SCCP); secondary: target-emit SPIR-V (spirv-opt preset)

## What's broken
At `-O1` (SLANG_OPTIMIZATION_LEVEL_DEFAULT) targeting SPIR-V, a local struct field stored as a
constant (`options.enabled = false;`) is never propagated to the branch that loads it
(`if (options.enabled)`), so the compiler cannot prove the guarded call tree is dead. spirv-opt's
DEFAULT preset then runs InlineExhaustive and expands the unreachable tree: 32,768 `Sin` extinsts,
2.12 MB binary, 1.21 s (vs 0 sins / 14.8 kB / 0.16 s with the branch `#ifndef`'d out).
**`-O2` and `-O3` produce 0 sins** — the perf spirv-opt preset cleans up; only the DEFAULT preset
is affected. Reproduced on master 2c614dec6 (Release slangc rebuilt 2026-12-10):
`slangc repro.slang -target spirv-asm -O1` → `grep -c "Sin" out.spvasm` = 32768.

## Root-cause chain (verified end-to-end)
1. `options.enabled = false` lowers to `store(get_field_addr(%options, %enabled), false)` — a
   partial store through a field-address chain.
2. `isPromotableVar` (source/slang/ir-passes/slang-ir-ssa.cpp:497) rejects any var whose
   FieldAddress/GetElementPtr chain ends in a STORE (`allUsesLeadToLoads`, :582). The gap is
   documented at :522-529: partial-store promotion "we do not yet implement... best if combined
   with scalarization." So `%options` stays memory (confirmed: `var %options : Ptr(%Options)`
   survives in the final pre-emission IR, along with the whole deadN call graph).
3. SCCP (source/slang/slang-ir-sccp.cpp:1246-1247) maps Store/Load/Alloca to `LatticeVal::getAny()`
   unconditionally — no memory-level/store-to-load forwarding. Branch never folds.
4. Slang's `performForceInlining` (slang-emit.cpp:1972) only inlines [ForceInline]/
   [__unsafeInlineEarly] callees — plain functions are NOT inlined by Slang (final IR still has
   main→grow6→…→evaluate→dead9 as real calls). The blowup is NOT in Slang's inliner.
5. Emission for SPIRV at -O1 runs spirv-opt via slang-glslang.cpp: the DEFAULT preset
   (source/slang-glslang/slang-glslang.cpp:366-390) orders DeadBranchElim at position 2 — BEFORE
   MergeReturn+InlineExhaustive (:369-370) — then ScalarReplacement(100)→CCP→Simplification→
   LocalAccessChainConvert→LocalSingleBlockLoadStoreElim→ADCE→VectorDCE, which fail to remove the
   inlined dead blocks. The HIGH/MAXIMAL preset (:470-503: adds LocalSingleStoreElim,
   LocalMultiStoreElim, RedundancyElimination, CombineAccessChains, LoopUnroll + a second
   DeadBranchElim) does clean up → -O2/-O3 are clean.

## Candidate approaches
### Approach A: partial-store promotion / aggregate scalarization in constructSSA (RECOMMENDED)
- Where: source/slang/ir-passes/slang-ir-ssa.cpp:497-597 (isPromotableVar/allUsesLeadToLoads) —
  implement the documented :522-529 option: scalarize the var into per-field SSA slots, or rewrite
  partial stores as load-update-full-store of an aggregate SSA value.
- Behaviour delta: `if (options.enabled)` folds in Slang IR; deadN tree dies in simplifyIR/DCE
  before emission; ALL targets benefit; spirv-opt receives no dead tree to inflate.
- Tradeoffs: principled root-cause fix per repo methodology; medium size (~150-300 lines + tests);
  must handle multi-level chains, debug decls, switch fall-through vars, aliasing conservatism.
- Risk: promotion correctness on edge shapes; mitigate with the existing promotability gate's
  conservative rejects + new regression tests.

### Approach B: store-to-load forwarding in SCCP/peephole
- Where: slang-ir-sccp.cpp:1246 or slang-ir-peephole.cpp — forward a dominating same-block field
  store constant into later loads of the same field.
- Behaviour delta: folds this repro's branch (store dominates load in one function); narrow.
- Tradeoffs: ~50-100 lines, cheaper; misses loops/phis/cross-block cases; leaves var in memory;
  a partial fix the methodology would call a band-aid if landed alone.
- Risk: low blast radius, but invites "why not the general fix" review pushback.

### Approach C: patch the spirv-opt DEFAULT preset
- Where: slang-glslang.cpp:366-390 — add the perf preset's cleanup passes after InlineExhaustive
  (LocalSingleStoreElim/LocalMultiStoreElim/second DeadBranchElim) or reorder
  ScalarReplacement+CCP+DeadBranchElim before inlining.
- Behaviour delta: SPIR-V -O1 output cleaned up post-hoc; Slang IR still carries the dead tree.
- Tradeoffs: ~5-15 lines, fast; SPIR-V-only; intersects #14752 (same preset's unbounded
  InlineExhaustive blowup behind specialization constants) — a preset change there may alter the
  picture; doesn't fix non-SPIRV targets.
- Risk: pass-order changes can regress other shaders' size/compile time; needs benchmarking.

## Recommended path
A — the code comment at slang-ir-ssa.cpp:522-529 already names it, and it is the phase that owns
the wrong shape. B only if A proves too invasive. C is an optional independent mitigation; leave
the inlining-policy question to #14752.
Repro: `slangc repro.slang -target spirv-asm -O1 | grep -c Sin` → expect 0 (accept when: 0 sins at
-O1 AND -DPRUNE_DEAD_PATH parity; new regression test under tests/; no SSA/SCCP test regressions).
Size: ~150-300 changed lines + tests (stack if it grows past ~200).

## Related issues (not duplicates)
- #14752 (OPEN, reproduced, SPIR-V): same DEFAULT-preset InlineExhaustive blowup, but the guard is
  `[vk::constant_id]` specialization constants — Slang cannot fold those; the fix there is
  inlining-policy/preset level. #15012's guard is a plain local constant store Slang CAN fold.
- #12787 (OPEN, RTG): "Promote small non-escaping fixed local arrays after specialization and loop
  unrolling" — sibling constructSSA promotion limitation (arrays vs struct partial stores).
- #14473 umbrella (constant folding) / #13994 (maintainer SCCP overhaul announced) — SCCP is
  SSA-only; this issue is store-to-load through memory, adjacent but not the umbrella's scope.

## Empirical data (master 2c614dec6, Release)
- -O1: 32,768 Sin extinsts, 3.98 MB spirv-asm (100,387 lines)
- -O1 -DPRUNE_DEAD_PATH: 0 Sin, 29 KB
- -O0: 2 Sin, 10 KB (no spirv-opt at O0)
- -O2 / -O3: 0 Sin, 18.9 KB
- -dump-ir at -O1: final pre-emission IR still contains `var %options`, the `ifElse` on the loaded
  field, and `call %dead9_` — Slang never folds the branch; expansion is spirv-opt's
  InlineExhaustive at the DEFAULT preset.
- Repro file: /workspace/agent/scratch/15012/repro.slang; dumps in the same dir.
