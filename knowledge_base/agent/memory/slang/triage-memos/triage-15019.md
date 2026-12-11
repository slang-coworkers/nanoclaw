---
type: triage
---

# Triage: shader-slang/slang#15019 — HLSL runtime shift counts are emitted without the DXC mask
Date: 2026-12-10 | bug | high | P2 | frontend/IR (SPIR-V symptom) | Duplicate: no (related: #9374)

## What's broken
For HLSL input, Slang emits unmasked 32-bit runtime shift counts to SPIR-V
(`OpShiftLeftLogical`/`OpShiftRightLogical` with the raw count). HLSL semantics (and DXC)
mask the count to the low 5 bits (`& 31`); SPIR-V makes count >= 32 on a 32-bit value poison.
Valid HLSL code silently produces wrong/undefined results under Slang->SPIR-V.

## Repro (verified on master v2026.23.1-71-g2c614dec6, Release slangc rebuilt 2026-12-10)
repro.hlsl from the issue; `slangc repro.hlsl -target spirv-asm` emits exactly:
```
%22 = OpShiftLeftLogical %uint %uint_240 %14
%26 = OpShiftRightLogical %uint %uint_240 %17
```
No `OpBitwiseAnd`. Same unmasked output for `.slang` input and for `-target glsl`
(GLSL/CUDA/C++ have the same out-of-range UB, so the gap is not SPIR-V-only).

## Codebase digest (file:line, verified)
- Emitter: source/slang/emission/slang-emit-spirv.cpp:957-963 — raw SpvOpShiftLeftLogical/
  SpvOpShiftRightLogical/Arithmetic from kIROp_Lsh/Rsh; no mask.
- Lowering: source/slang/lower-to-ir/slang-lower-to-ir.cpp:5048-5051 — `<<`/`>>` -> kIROp_Lsh/Rsh,
  identical for HLSL and Slang source (no language distinction anywhere in the pipeline).
- Checker fast path: source/slang/semantic-checking/slang-check-expr.cpp:5080-5085
  (BuiltinOperationKind::Lsh/Rsh).
- HLSL-mode detection precedent: getShared()->getTranslationUnitRequest()->sourceLanguage ==
  SourceLanguage::HLSL (slang-check-conversion.cpp:1787; also slang-check-decl.cpp:18382).
- Existing shift pass: source/slang/ir-passes/slang-ir-operator-shift-overflow.cpp —
  diagnostics-only (warns on oversized constant counts); inserts no mask.
- Only masking in tree: interpreter VM maskShiftCount (target-defined), not codegen.
- SPIR-V legalize entry: source/slang/ir-passes/slang-ir-spirv-legalize.cpp:3513
  (legalizeIRForSPIRV) if an IR-side fix were chosen.
- Constant-fold caveat: front-end IntVal folder masks count % 64, SCCP evalLsh/evalRsh
  saturates — folders already disagree (shared KB: #14473 umbrella); a masking fix should
  keep folded results consistent with the masked runtime semantics.

## Candidate approaches
### Approach A: mask at lowering, gated on HLSL source mode (RECOMMENDED)
- Where: slang-lower-to-ir.cpp:5048-5051 (or the checker fast path); when TU is HLSL,
  emit `count & (elemBitWidth-1)` feeding kIROp_Lsh/Rsh.
- Behaviour delta: HLSL-mode shifts match DXC on every target; Slang mode untouched.
- Tradeoffs: one AND per shift in HLSL mode only (matches DXC; folded away for constant
  counts); must handle scalar/vector element widths (16/32/64 -> mask 15/31/63) and
  signed/unsigned right-shift (arithmetic vs logical mask is the same).
- Risk: low; opt-in for HLSL mode; keep constant folders consistent (see caveat).

### Approach B: SPIR-V legalization mask
- Where: new pass in legalizeIRForSPIRV (slang-ir-spirv-legalize.cpp:3513).
- Cons: IR no longer carries source language (needs plumbing/decoration from lowering);
  ungated it would unilaterally settle Slang-language shift semantics, which is the still-open
  design question #9374; fixes only SPIR-V while GLSL/CUDA/CPU have the same UB.

### Approach C: emitter-side mask (slang-emit-spirv.cpp:957-963)
- Rejected: project philosophy keeps emission simple, transforms in IR passes; same
  source-language gating problem as B; per-target duplication.

## Recommended path
Approach A. In lower-to-ir (HLSL TU check per slang-check-conversion.cpp:1787 precedent),
wrap shift counts with `& (elemBitWidth-1)` before kIROp_Lsh/Rsh; audit IntVal/SCCP folders
for consistency. Repro: `slangc repro.hlsl -target spirv-asm`. Accept when: SPIR-V shows
OpBitwiseAnd 31 before each shift for HLSL input; .slang output unchanged; a
COMPARE_COMPUTE runtime test (counts 32/33 -> 240/120) passes. Size: ~40-70 lines + tests.

## Sources
- Verified locally on master; related issue #9374 "Slang should define the semantics for bit
  shifts" (open design issue — this bug is the HLSL-compat slice, not a duplicate);
  #14722 (HLSL shifts + unscoped enums) unrelated.
