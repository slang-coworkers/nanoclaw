---
type: triage
---

# Triage: shader-slang/slang#15013 — Specialization for constant call arguments
Date: 2026-12-10 | Category: enhancement (compile-quality bug impact) | Severity: high | Priority: P2 | Component: target-emit SPIR-V (downstream spirv-opt pass list) / IR optimization
Author: pdeayton-nv (MEMBER, NVIDIA). Related: #14752 (same -O1 exhaustive-inline blowup, spec-constant angle), #15014 (companion, same author: struct-field constant propagation), #13994 (maintainer-announced SCCP overhaul), #14473/#14478 (constant-folding umbrella).

## What's broken / being requested
`slangc repro.slang -target spirv(-asm) -O1` (the DEFAULT opt level) fully inlines a 15-deep undecorated call tree and leaves 32,768 OpExtInst Sin in dead blocks (2.11 MB SPIR-V, ~1 s), even though the `enabled` guard is literal `false` at the top call. -O2/-O3 emit 0 sins (~3 KB); -O1 -DPRUNE_DEAD_PATH 0 sins (4.5 kB); -O0 keeps the call tree (17 functions). Asks for constant-argument specialization so the known-false prunes before expansion.

## Repro (verified on master 2c614dec6, rebuilt slangc)
```
slangc repro.slang -target spirv-asm -O1   # -> 32768 'OpExtInst ... Sin', ~3.9 MB asm
slangc repro.slang -target spirv-asm -O2   # -> 0 sins   (also -O3)
```
Full repro source: issue body; my copy at /workspace/agent/scratch-15013/repro.slang (+ repro-small.slang = grow3/dead3, 64 sins).

## Root cause (experimentally established, not hypothesis)
- Slang IR has NO interprocedural constant propagation and NO general inliner: SCCP is intraprocedural (IRCall -> lattice Any, slang-ir-sccp.cpp:1242-1248); inlining is decoration-driven only (slang-ir-inline.cpp; considerCallSiteInFunc fixpoint :45-77, shouldInline default false :178). `if(enabled)` cannot fold inside evaluate until the literal crosses the call boundary. Final Slang IR still has the call tree (12 calls in the last -dump-ir section).
- The blowup happens DOWNSTREAM: at opt level != None slangc runs spirv-opt via slang-glslang (slang-emit.cpp:3790-3804 needsOptimization gate). The DEFAULT (-O1) pass list at source/slang-glslang/slang-glslang.cpp:338-395 runs DeadBranchElim (:367) BEFORE InlineExhaustive (:370); after CreateCCPPass (:379) / CreateSimplificationPass (:380) nothing removes unreachable blocks, so the inlined dead chain survives. AggressiveDCE does not remove unreachable blocks.
- The HIGH/MAXIMAL list (same file :466+) already runs CreateDeadBranchElimPass AFTER CreateCCPPass (:495/:498) — which is why -O2/-O3 are clean. `spirv-opt -O` (RegisterPerformancePasses) on the -O0 binary also yields 0 sins.
- Verified: replaying the exact -O1 pass sequence on the -O0 binary with spirv-opt reproduces the blowup (64 sins on small); adding `--eliminate-dead-branches` after `--ccp` fixes it (0 sins; full repro: 0 sins, 11.5 KB binary).
- CCP alone after inlining does NOT fold the bool branch (64 sins, 9 OpBranchConditional remain) — DBE does the branch fold + block removal.
- Other targets unaffected: -target cuda -O1 emits 1 sin (no general inlining in Slang emitters; HLSL/GLSL leave calls for the downstream compiler).

## Candidate approaches
### Approach A: add DeadBranchElim after CCP in the -O1 (DEFAULT) spirv-opt list — RECOMMENDED
  - Where: source/slang-glslang/slang-glslang.cpp, DEFAULT case, after CreateCCPPass() at :379 (mirror the HIGH/MAXIMAL pattern at :495-:498).
  - Behaviour delta: -O1 SPIR-V output prunes branches made dead by constant call arguments after exhaustive inlining; matches -O2/-O3 on this repro (0 sins).
  - Tradeoffs: 1-line change, empirically verified on both repro sizes; cheap pass. Affects every -O1 SPIR-V compile (extra pass runtime only). Does NOT give the titular cross-target "specialization" feature; doesn't help #14752's spec-constant case (values driver-side).
  - Risk: low; mirrors existing Maximal list. Needs a slang-test or SPIR-V-output regression test.
### Approach B: constant-argument function specialization in Slang IR (the titular feature)
  - Where: source/slang/ir-passes/slang-ir-specialize-function-call.cpp — specializeFunctionCalls (:1362), canSpecializeCall (:225), FunctionCallSpecializeCondition (slang-ir-specialize-function-call.h:14-22). Add a condition firing when an arg is IRBoolLit/IRIntLit/IRFloatLit AND the param feeds a conditionalBranch; clone via generateSpecializedFunc (:1129) + simplifyFunc (:1304) folds the branch pre-inlining.
  - Behaviour delta: prunes at IR level for ALL targets; enables further intra-procedural folding in the clone.
  - Tradeoffs: principled, cross-target, matches issue title; but needs a bloat guard (specialize only when the constant prunes control flow), interacts with six existing type/resource-driven conditions, ~100-200 lines + tests. Overlaps maintainer SCCP overhaul (#13994) and #14473 umbrella — coordinate first.
  - Risk: medium (clone-explosion heuristics; lattice semantics).
### Approach C: interprocedural SCCP (IPSCCP) in slang-ir-sccp.cpp
  - Most general; largest blast radius; explicitly deferred — maintainer overhaul of SCCP announced in #13994 comments, and #14752 is tracking the broader -O1 inlining policy.

## Recommended path
A now (verified one-line pass-list fix, fixes this issue's repro exactly); B as the follow-up feature if maintainers want cross-target constant-arg specialization (this issue's title), coordinated with the SCCP overhaul. Fix size for A: ~2 lines + regression test (no stack).

## Acceptance criteria for A
`slangc repro.slang -target spirv-asm -O1` emits 0 Sin instructions and ~KB-size output (parity with -O2); existing SPIR-V tests unaffected; add a slang-test that compiles the small repro at -O1 and filechecks absence of sin/dead chain.

## Sources
- Local: slang-glslang.cpp pass lists (lines above); slang-ir-inline.cpp :45-77/:178; slang-ir-sccp.cpp :1242-1248, :2031-2046; slang-ir-specialize-function-call.cpp :225/:1129/:1362; slang-emit.cpp :3790-3804; slang-lower-to-ir.cpp :15800-15920 (pre-link simplify).
- Experiments: /workspace/agent/scratch-15013/ (repro.slang, repro-small.slang, small-o0.spv, small-slangO1seq.spvasm [64 sins], small-fix1.spvasm [0 sins], full-fix.spv [11.5 KB, 0 sins]).
- Shared wiki: slang-compiler-constant-folding-umbrella.md (#14473/#14478/#14479, #13994 overhaul); slangc-wave-vm-and-inliner.md (inliner choke point; spirv-opt owns -O1+).
- Related issues: #14752 (OPEN, reproduced, SPIR-V; -O1 no-cost-limit inlining), #15014 (OPEN, reproduced; struct-field companion).
