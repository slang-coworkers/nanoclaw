---
type: project
title: "#15278 Metal continue+break loop wrong result — triaged, parked on maintainer hardware experiment"
description: Metal-only miscompile for loops with both continue and break; triager exonerated Slang emission; parked awaiting csyonghe physical-GPU repro
---

# #15278 — Metal: loop with both `continue` and `break` computes wrong result

**Status (12-17): TRIAGED + PARKED** on the deciding experiment, which needs Apple hardware
this fleet lacks (Linux/NVIDIA). Triager one-shot re-check fires 2026-12-24.

- Filed by csyonghe (`heterogeneity`), from the #15256 (`for (x in values)`) CI run —
  that PR's test `tests/language-feature/enumerable/for-in-continue-break.slang` runs
  `targets=all-metal` because of this.
- Symptom: on the CI "Apple Paravirtual device" (macos-26-arm64, no real GPU), only loops
  with BOTH `continue` AND `break` compute wrong; cpu/vk correct; result flips with
  unrelated surrounding code (duplicate loop = correct) — all data compile-time known.
- Triager's finding (stated as triager's, receipts in its triage comment): Slang's emitted
  MSL at HEAD 3e68cd487 is byte-identical to the issue snippet and computes 4/4 when
  executed verbatim as C++ (`g++ -O2`); same shape emitted for HLSL/CPU; the only
  Metal-only IR divergence (slang-emit.cpp:3113-3149, late pipeline) cannot matter since
  emitted text is correct. Hypothesis: Apple's Metal toolchain on the virtualized GPU
  miscompiles the valid loop shape.
- Routing: bug/medium/target-emit Metal/P2, Issue Type Bug; no `reproduced` label (no
  Metal device in fleet — limitation noted on the issue). Solution space: (A, recommended)
  maintainer runs emitted repro.metal on a physical Apple GPU, files Apple Feedback if
  virtual-only, keeps test off Metal meanwhile; (B) emitter workaround via nested
  labeled-loop continue scheme sketched at slang-ir-restructure.cpp:453-479, only if
  physical hardware also fails; (C) status quo.
- No fixer chain (no bot-fix / fix request). Next-action owner: maintainer with Apple
  hardware — csyonghe. Parked; triager re-check 12-24; wakes on maintainer comment/
  fix request via webhook.
- Shared-wiki context at dispatch: Metal-only symptom ≠ at-fault layer identified; closest
  wrong-result analog family (#13412/#14345) had IR-pass root cause (redundant load
  forwarding / DSE in simplifyForEmit) — triager checked and excluded the Slang side.
