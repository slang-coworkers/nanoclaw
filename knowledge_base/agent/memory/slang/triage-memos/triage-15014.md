---
type: triage
---
# Triage: shader-slang/slang#15014 — Propagation of constant returned fields

Date: 2026-12-10 | bug | severity: medium | P2 | target-emit (SPIR-V) / IR optimizer

> Full memo by slang-triager (verbatim, received 2026-12-10 21:37); chain record: [../15014-constant-returned-fields-propagation.md](../15014-constant-returned-fields-propagation.md).

## What's broken
SPIR-V at the DEFAULT `-O1` explodes a dead call tree: 32,768 `sin` instructions, 2.13 MB binary, ~3.3 s compile. The tree is guarded by `if (options.enabled)` where `configure()` returns `Options(false, ...)` on ALL return paths. `-O1 -DPRUNE_DEAD_PATH`: 0 sins, 16.9 KB, 0.17-0.35 s. `-O2`/`-O3`: 0 sins in output but still ~3.5 s (transient explosion). `-O0`: clean. GLSL at any -O: clean but unoptimized (Slang does no general inlining itself — confirmed by reading out-O1.glsl: raw call tree, branch intact).

## Root cause (verified by experiment)
1. Slang's own pipeline never folds `options.enabled`: SCCP is intra-procedural only — call results are hard-coded `LatticeVal::getAny()` (source/slang/ir-passes/slang-ir-sccp.cpp:1242-1248). No interprocedural constant-return analysis exists anywhere (typeflow-specialize is type-only; slang-ir-propagate-func-properties infers ReadNone/NoSideEffect, not returns). So the dead branch survives into emitted SPIR-V.
2. Slang hands the unoptimized module to spirv-opt with a hand-tuned -O1 pass list (source/slang-glslang/slang-glslang.cpp:366-390): WrapOpKill, DeadBranchElim, MergeReturn, InlineExhaustive, ElimDeadFuncs, ADCE, PrivateToLocal, ScalarReplacement(100), CCP, Simplification, LocalAccessChainConvert, LocalSingleBlockLoadStoreElim, ADCE, VectorDCE.
3. InlineExhaustive explodes 64 evaluate-instances x 512 leaf-calls = 32,768 sins. The only DeadBranchElim ran BEFORE inlining; the preset has NO LocalMultiStoreElim (= `--ssa-rewrite`), so after inlining the `options` struct's store/load pairs never promote to SSA, `phi(false,false)` never folds, and the dead branch + exploded body survive.
4. The -O2/-O3 preset (slang-glslang.cpp:464-529) DOES contain CreateLocalMultiStoreElimPass + later DeadBranchElim/ADCE rounds → cleans up after the explosion (hence 0 sins at -O2, but compile time unchanged).

## Experiments (via -O0 + -Xspirv-opt passthrough)
- merge-return + inline-entry-points-exhaustive alone → 32,770 sins (explosion reproduced in isolation).
- E1 = exact -O1 list → 32,768 sins (matches slangc -O1).
- E2 = E1 + eliminate-dead-branches + ADCE → still 32,768 (insufficient).
- E3 = E1 + `--ssa-rewrite` + eliminate-dead-branches + ADCE → **0 sins**. SSARewrite is the load-bearing missing pass.

## Candidate approaches
### Approach A: extend the -O1 spirv-opt preset with a post-inline cleanup tail (RECOMMENDED, immediate)
- Where: source/slang-glslang/slang-glslang.cpp:366-390 (SLANG_OPTIMIZATION_LEVEL_DEFAULT case); add CreateLocalMultiStoreElimPass() + CreateDeadBranchElimPass() + CreateAggressiveDCEPass() after the current tail.
- Behaviour delta: -O1 output drops from 2.13 MB / 32,768 sins to ~17 KB / 0 sins on this repro (proven by E3).
- Tradeoffs: does NOT fix compile time (the transient inlining explosion still happens, ~3.3 s); pass-list change affects all SPIR-V compilations — needs a suite-wide size/time sweep. Note code comment at :360 warns some passes (IfConversion/BlockMerge) caused driver problems — SSARewrite/DBE/ADCE are not those; -O2 already runs them.
- Risk: low-medium. Size: <20 lines + regression test.

### Approach B: interprocedural constant-return analysis in Slang IR (principled; the issue title's ask)
- Where: new pass modeled on source/slang/ir-passes/slang-ir-propagate-func-properties.cpp, or extend SCCP (calls hard-coded Any at slang-ir-sccp.cpp:1242) with function-return summaries (aggregate field lattice).
- Behaviour delta: caller folds `options.enabled == false` before any inlining; dead tree removed in Slang IR → fixes BOTH output size AND the 10x compile-time blowup, for all targets/opt levels.
- Tradeoffs: much larger; recursion/iteration order; aggregate lattice must respect the #12263 lesson (Constant lattice values must wrap IRConstant only — never MakeStruct/MarkConstant on aggregates).
- Risk: medium-high. Size: >100 lines → would need a stack.

## Repro command
`slangc repro.slang -target spirv-asm -O1 | grep -c -i sin` → 32768 (want: 0). Repro file: /workspace/agent/scratch/repro-15014.slang (verbatim from issue — NOTE: path is in the slang-triager container, not this one).

## Acceptance criteria
-O1 SPIR-V output has no sine instructions and ~17 KB size on the repro; no slang-test regressions; compile-time improvement only required if Approach B taken.

## Classification
Category: bug. Severity: medium (no miscompile; pathological size/time at the DEFAULT opt level; -O2 cleans output). Priority: P2. Duplicate: no — related: #14752 (-O1 inlines every call with no size limit), #15011 (exponential call-site growth), #15012/#15013 (constant-prop siblings, same author batch).

## Sources
DeepWiki: confirmed Slang runs no general inlining at -O1 (inlining = spirv-opt InlineExhaustive) and no interprocedural constant-return propagation exists. Local: slang-glslang.cpp:333-530, slang-ir-sccp.cpp:1242, slang-emit.cpp:1971-1995, E1-E3 experiments. Reporter pdeayton-nv is MEMBER, self-assigned, filed a 15-issue batch the same minute.
