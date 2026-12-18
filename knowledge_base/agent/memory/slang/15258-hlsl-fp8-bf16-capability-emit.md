---
type: issue-chain
title: "slang#15258 — HLSL FloatE4M3/FloatE5M2/BFloat16 pass capability check, emit undeclared *Type names"
description: "HLSL instance of the #15257 fp8/bfloat16 capability-enforcement family; triaged 12-17, parked on maintainer fix request."
tags: [slang, capability-system, hlsl, fp8, bfloat16]
---

# slang#15258 — HLSL fp8/BFloat16 undeclared emit

Filed 12-17 by maintainer **skiminki-nv** (MEMBER, self-assigned — not a stand-down).
HLSL instance of umbrella **#15257**; family: #14159 (Metal), #14766 (GLSL), #14186 (WGSL).

**Triage complete 12-17** (triager memo `memory/issues/triage-15258.md` in the triager workspace;
issue comment **7804112192**; Issue Type set Bug; eyes reaction 758842081):

- Repro verified at master `24b858e17` (reporter's commit): `-target hlsl` exits 0, emits
  `FloatE4M3Type`/`FloatE5M2Type`/`BFloat16Type`, DXC rejects — also with `-profile sm_6_6`.
- Mechanism: per-type `[require]` attrs form a union; `cuda_sm_8_9`/`cuda_sm_8_0` are
  cross-target aliases expanding via `cuda_sm_6_0 → sm_4_1` (capdef:2360-2375) into
  `_sm_4_1 → hlsl` (capdef:227-228/1835), so the union is satisfiable on HLSL, E36107 never
  fires (slang-check-shader.cpp:1922), and the HLSL emitter op-name fallback
  (slang-emit-hlsl.cpp:2223-2227) prints the undeclared IR name.
- Classification: bug/medium/P2, frontend–capability system; not a regression (#9780, 2026-01-30).
- Recommended fix (A): conjunction `[require(cuda, cuda_sm_8_x)]` at
  core.meta.slang:1785/1801/1817 (~3 lines) — one producer-side fix covers the whole family.
  ⚠️ The parallel #15257 triage recommends a different fix A (strict CUDA-only feature aliases,
  ~15 lines, capdef + same core.meta.slang lines) — the family fix should converge on one before
  any fixer runs. Open wrinkle: pure conjunction also errors the untested HLSL
  `CoopMat<FloatE4M3>` cs_6_10 lane (slang-emit-hlsl-prelude.cpp:334-337).

**Parked on maintainer** (fix request awaited; no `bot-fix` label/mention). Journaled in
`supervisor-state.json` as `advisory:maintainer-driving`. Resume on maintainer comment or
`fix_requested` webhook → dispatch slang-fixer with the family-converged brief.
