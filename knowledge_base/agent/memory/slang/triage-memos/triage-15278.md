---
type: triage
title: "Triage: shader-slang/slang#15278 — Metal: loop with both continue and break computes wrong result"
description: "Emitted MSL verified correct by CPU execution; fault localized to Apple Metal toolchain on CI virtualized GPU (hypothesis, pending physical-GPU run)"
tags: [metal, miscompile, continue, break, loops, triage]
---

# Triage: shader-slang/slang#15278 — Metal: a loop whose body has both `continue` and `break` computes a wrong result
Date: 2026-12-17 | Category: bug | Severity: medium | Priority: P2 | Component: target-emit (Metal) — evidence points downstream

## What's broken / being requested
On the macOS `test-metal` CI jobs (macos-26-arm64, "Apple Paravirtual device" — GitHub runners have no real GPU), a
loop with BOTH `continue` and `break` computes a wrong result on Metal only. `bodyInsideIf` gave 0, `indexLoop` gave 4,
expected 4/4. cpu/vk correct; Debug and Release slangc identical output; only the continue+break combination fails;
hand-written `for(;;)` fails too (no for-in syntax involved); result flips correct with an extra unrelated statement
(row 9) or a duplicate loop (row 10). Blocks `tests/language-feature/enumerable/for-in-continue-break.slang` (#15256,
currently `targets=all-metal`).

## Repro
Issue's repro pair `bodyInsideIf`/`indexLoop` (values {1,2,3,4}, expected 1+3=4). Repro command (emission):
`slangc repro.slang -target metal -entry computeMain -stage compute -line-directive-mode none`
Runtime repro needs a Metal device — none available in this environment (Linux, NVIDIA L40S).

## Verified facts (not hypotheses)
1. Emitted MSL at HEAD 3e68cd487 is byte-identical to the snippet in the issue (my run, fresh slangc build).
2. The exact emitted MSL text (both functions) computes **4/4** when transliterated verbatim to C++ and executed
   (`g++ -O2`, /workspace/agent/scratch/t15278/msl_as_cpu.cpp) — the emitted text is functionally correct.
3. The emitted HLSL has the identical loop shape (`for(;;)`, default-init body temps, duplicated continue assignments,
   tail assignments) — shape is shared by all C-like targets; no Metal-specific loop emission exists.
4. The only Metal-only IR divergence point is the late pipeline (slang-emit.cpp:3113-3149: pointer-field lowering +
   force-inline + second eliminatePhis + second simplifyNonSSAIR); no pointer-in-buffer fields here, and any IR mangling
   would be visible in the emitted text — which is correct. Ruled out for this repro.
5. No duplicate issues (gh search).
6. The restructurer's continue-clause duplication at every continue site is documented design
   (slang-ir-restructure.cpp:425-479, sketched alternative: nested labeled loop).

## Mechanism (hypothesis)
The bad state is produced by the Metal toolchain on the Paravirtual virtualized GPU, not by Slang's emission: Slang's
MSL is valid and computes the right answer when executed as C++; the wrong result is context-sensitive (extra statement
or duplicated loop flips it) and was only ever observed on the virtual device. Deciding experiment: run the standalone
emitted repro.metal on a physical Apple GPU (or `xcrun metal` + execute on CI image) — needs a Mac.

## Candidate approaches
### Approach A: verify downstream + file Apple Feedback (recommended)
- Where: no Slang code change.
- Behaviour delta: confirmation that emitted MSL is correct on physical hardware → file Apple Feedback for the
  Paravirtual device; keep the test `targets=all-metal`.
- Tradeoffs: zero Slang risk; depends on Apple fixing the virtual-device stack; CI keeps skipping the test on Metal.
- Risk: if physical hardware ALSO fails, this becomes a Slang workaround question.
### Approach B: emitter workaround — nested labeled-loop continue scheme
- Where: slang-ir-restructure.cpp:453-479 (sketched design: `continue` → break from inner labeled loop; continue clause
  emitted once after inner loop), slang-emit-clike.cpp emitRegion/Flavor::Loop.
- Behaviour delta: no duplicated continue clause; different (also valid) shape that may not trip the Apple bug.
- Tradeoffs: changes emitted shape for ALL C-like targets (or adds Metal gating = complexity); perturbs many golden
  tests; accommodates a downstream bug rather than fixing a Slang defect.
- Risk: unproven that the new shape avoids the miscompile (no Metal device to test).
### Approach C: status quo stopgap
- Keep `for-in-continue-break.slang` on `targets=all-metal` (already done in #15256); no code change; track CI fidelity
  of virtual devices separately. Risk: Metal CI blind spot grows.

## Recommended path
Approach A — mechanism is a hypothesis whose deciding experiment (physical Apple GPU run of the emitted MSL) needs a
human with Apple hardware (csyonghe). Only if physical hardware also miscompiles does a Slang-side fix (B) make sense,
and B would be >100 lines → a stack. No fixer dispatch until A decides.

## Sources
- Issue body + 14-variant table (csyonghe); CI run of #15256 (50048007194).
- Local subagents: Metal emit path digest (eliminatePhis/fixValueScoping/restructure file:line map); IR pass pipeline
  digest (slang-emit.cpp:3084-3149 Metal-only tail; DSE back-edge walk slang-ir-redundancy-removal.cpp:572-638).
- DeepWiki Q&A: continue-clause duplication design + nested-loop alternative; Metal late pipeline semantics.
- Shared wiki: slang-backends-metal (per-target comparison discipline), #13412/#14345 wrong-result family (ruled out:
  emitted text verified correct).
