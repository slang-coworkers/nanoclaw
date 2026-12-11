---
type: triage
---

# Triage: shader-slang/slang#15007 — SPIR-V: a struct used as both a block and a buffer element creates a nested `Block`
Date: 2026-12-10 | bug | Severity: medium | Priority: P2 | Component: target-emit (SPIR-V)
State: TRIAGED, reproduced on master 2c614dec6 (v2026.23.1-71, exit=2 validator error; both default SPIR-V 1.4+ and `-profile spirv_1_3`). `reproduced` + Bug labels applied. Parked awaiting a maintainer fix request (triage comment id 7601295117 posted with the fix-request line). No fixer handoff.

## What's broken
`GLSLShaderStorageBuffer<Pair>` + `RWStructuredBuffer<Pair>` sharing element struct `Pair`: after buffer element-type lowering both globals share ONE storage struct `%Pair_std430`. `processGlobalParam`'s SSBO branch decorates that shared struct `Block` for the standalone-block role, while `lowerStructuredBufferType` nests the same struct as the runtime-array element inside the RWStructuredBuffer's wrapper `Block` → nested Block, validator rejects.

## Codebase digest (file:line pointers)
- `source/slang/ir-passes/slang-ir-spirv-legalize.cpp:649-664` — bug site, `processGlobalParam` SSBO branch.
- `:126-213` — `lowerStructuredBufferType`, the wrapper model.
- `source/slang/slang-emit.cpp:1193` — Khronos gate for the struct-like-SSBO→RWStructuredBuffer rewrite.

## Candidate approaches
- **A (recommended):** clone-then-decorate the element struct in the SSBO branch of spirv-legalize — targeted, ~50-80 lines + test.
- **B:** run the SSBO→RWStructuredBuffer rewrite for the SPIRV pipeline — canonical but reshapes all GLSL-SSBO SPIR-V output, high churn.
- **C (rejected):** emitter-side type split — consumer-side patch of a bad IR shape.

Nearest kin: closed #11008, different mechanism (no duplicate).

## Routing
Waiting for `github.fix_requested` on #15007 → then this chain's triager sends the `[Triage handoff]` to slang-fixer with approach A as the recommendation. Chain record: this file.
