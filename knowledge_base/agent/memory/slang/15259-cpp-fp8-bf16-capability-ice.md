---
type: issue-chain
title: "slang#15259 — C++/CPU FloatE4M3/FloatE5M2/BFloat16 pass capability check and ICE the emitter (E99999)"
description: "C++ instance of the #15257 fp8/bfloat16 capability-enforcement family; triaged 12-17, parked on maintainer fix request."
tags: [slang, capability-system, cpp, cpu, fp8, bfloat16]
---

# slang#15259 — C++/CPU fp8/BFloat16 emitter ICE

Filed 12-17 by maintainer **skiminki-nv**. C++ instance of umbrella **#15257**; family: #15258 (HLSL),
#14766 (GLSL), #14159 (Metal), #14186 (WGSL).

**Triage complete 12-17** (triager memo `memory/issues/triage-15259.md` in the triager workspace;
issue comment **7804257901**; Issue Type set Bug; eyes reaction posted by me at dispatch):

- Repro verified at master `24b858e17`: `-target cpp` (and host-callable/exe/shader-sharedlib) exits 2
  with `E99999 unhandled type for C/C++ emit`; same with `BFloat16` in place of the fp8 types.
- Mechanism (triager experiments scratch/15259/exp-a..d.slang): `[require(cuda_sm_8_9)]` is a
  cross-target version alias whose `sm_4_1_version` union arms include baseline `cpp|metal|wgsl|llvm`
  (capdef:1835), so the OR-joined `spvFloat8EXT OR cuda_sm_8_9` is satisfiable on every target and the
  E36107 gate (slang-check-shader.cpp:1911 `isIncompatibleWith`) never fires;
  `CPPSourceEmitter::calcTypeName` (slang-emit-cpp.cpp:507 fallthrough) then ICEs on `IRPackedFloatType`.
- Classification: bug/medium/P2, frontend–capability system; not a regression (#9780, Jan 2026).
- Recommended fix (A): pin the cuda arm — `[require(cuda, cuda_sm_8_9)]` / `[require(cuda, cuda_sm_8_0)]`
  at core.meta.slang:1785/1801/1817 (~3 lines, triager-verified via experiment exp-c: pinned spelling
  fires E36107 on cpp). ⚠️ The #15257 umbrella chain recommends a different fix A (strict CUDA-only
  feature aliases in capdef, ~15 lines) — **the family fix must converge on ONE before any fixer runs.**
  Triager recommends serving fix requests on #15257/#15258/#15259 with one PR.

**Parked on maintainer** (no `bot-fix` label/`@nv-slang-bot fix` mention yet). Journaled in
`supervisor-state.json` as `advisory:maintainer-driving`. Resume on maintainer comment or
`fix_requested` webhook → dispatch slang-fixer with the family-converged brief.
