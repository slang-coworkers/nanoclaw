---
type: triage
---

# Triage: shader-slang/slang#15004 — SPIR-V geometry input drops the per-vertex ClipDistance array
Date: 2026-12-10 | bug | Severity: high | Priority: P2 | Component: target-emit (SPIR-V + GLSL; root in shared GLSL IR legalization)
State: TRIAGED, reproduced on master 2c614dec6 (`reproduced` + Bug labels applied). Parked awaiting a maintainer fix request (triage comment posted with the fix-request line). No fixer handoff.

## What's broken
GS input `triangle GeometryVertex vertices[3]` with scalar `SV_ClipDistance0` field: the inner clip array is dropped — SPIR-V declares `float[3]`, DXC-style expected is `float[3][1]`. Valid SPIR-V, wrong interface shape. Worse on `-target glsl`: no input global is emitted at all; the input read resolves to the OUTPUT `gl_ClipDistance[1]` variable (full miscompile).

## Codebase digest (file:line pointers)
- `source/slang/ir-passes/slang-ir-glsl-legalize.cpp:1850` — the gate `arrayIndex >= 0 && declarator == nullptr` in the `createSimpleGLSLGlobalVarying` shared-clip-array path skips declarator-bearing leaves.
- `:1878-1969` — indexed-val composition; `:5116+` — maxIndex size fixup that must walk declarator layers.
- `:1843-1848` — the code's own TODO suggesting an up-front pre-pass (approach B).

## Candidate approaches
- **A (recommended):** extend the shared-clip-array path at :1850 to declarator-bearing leaves + make the maxIndex fixup walk declarator layers.
- **B:** up-front pre-pass per the in-code TODO — more robust, larger change.
- **C (rejected):** emit-side fix — consumer-side patching.

## Routing
Waiting for `github.fix_requested` on #15004 → then this chain's triager sends the `[Triage handoff]` to slang-fixer with approach A as the recommendation. Chain record: this file.
