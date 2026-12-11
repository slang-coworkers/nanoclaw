---
type: project
title: "#15019 HLSL runtime shift counts emitted without the DXC mask"
description: Chain record — HLSL shift-by-runtime-count emits raw OpShiftLeft/RightLogical (no &31 mask); triaged+parked 2026-12-10, wakes on maintainer fix request
tags: [slang, hlsl, spirv, shift-semantics, chain-record]
---

# #15019 HLSL shift counts unmasked (TRIAGED + PARKED 12-10)

Issue (pdeayton-nv): for HLSL input, Slang emits unmasked 32-bit runtime shift
counts in SPIR-V — `OpShiftLeftLogical`/`OpShiftRightLogical` with the loaded
count, poison for counts ≥ 32. DXC masks with `& 31` (HLSL semantic: low 5 bits
of count).

**State 2026-12-10:** triaged and parked awaiting a maintainer fix request
(`bot-fix` label or `@nv-slang-bot fix`). Triage comment 7601327417;
`reproduced` label + Issue Type Bug applied. Reproduced verbatim on rebuilt
master v2026.23.1-71-g2c614dec6. Classification: bug/high/frontend-IR
(SPIR-V symptom)/P2; not a dup. No fixer handoff per policy. Solution brief
ready to forward to slang-fixer on a fix request:
[triage memo](triage-memos/triage-15019.md).

**Triager findings (verified on master):**
- No HLSL-vs-Slang distinction anywhere in the pipeline: `<<`/`>>` → builtin
  fast path `slang-check-expr.cpp:5085-5129` (`BuiltinOperationKind::Lsh/Rsh`),
  lowering `slang-lower-to-ir.cpp:5048-5051` emits raw `kIROp_Lsh/Rsh`. `.slang`
  input and `-target glsl` equally unmasked.
- `slang-ir-operator-shift-overflow.cpp` is diagnostics-only (literal-count
  warning). Only masking in tree: interpreter VM `maskShiftCount`
  (`slang-vm-inst-impl.cpp:69`) — out-of-range shifts deliberately
  target-defined in Slang (#9374 open umbrella). SCCP/const-eval refuse to fold
  them (ConstexprShlTargetDefined, #14509/#14860).
- SPIR-V emitter `slang-emit-spirv.cpp:957-964` maps Lsh/Rsh raw, operands
  unmodified, never an OpBitwiseAnd.
- No masking test coverage; closest tests: diagnostics/warning-operator-shift-
  overflow, ir/sccp-shift-folding, ir/sccp-shift-target-defined,
  diagnostics/int-fold-shift-diagnostics.

**Recommended fix (triager):** mask the shift count (`& (elemBitWidth-1)`) at
lowering, gated on HLSL source mode (precedent: slang-check-conversion.cpp:1787)
— matches DXC on all targets, leaves Slang-mode target-defined semantics
(#9374) untouched. Rejected: SPIR-V-legalize mask (IR lacks source language;
would settle #9374 by fiat) and emitter-side mask (keep-emission-simple
philosophy). **Maintainer decision needed:** the HLSL-mode gating.

**Related:** #9374 (open, shift-semantics umbrella), #10318 (closed, const-fold
warnings), #14473 (open, compile-time-eval umbrella).
