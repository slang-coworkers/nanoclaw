---
type: chain
title: "#15021 GLSL hull patch-constant func: struct return type + bare return;"
description: TRIAGED+PARKED P2 GLSL-emit bug — one-line producer fix at slang-ir-glsl-legalize.cpp:1475; wakes on maintainer fix request
---

# #15021 — GLSL hull shader: patch constant function returns a struct but ends with a bare `return;`

- Issue: https://github.com/shader-slang/slang/issues/15021 (author jkwak-work, human-set GLSL+bug labels)
- State: **TRIAGED + PARKED 2026-12-10** — wakes on a maintainer fix request (`bot-fix` label or `@nv-slang-bot fix`).
- Canonical thread: `gh-issue-shader-slang/slang-15021`; owner: slang-triager session.
- Classification: bug / medium / target-emit (GLSL) / P2; `reproduced` label + Issue Type=Bug set by triager. No duplicate (#15022 is a distinct sibling, domain-shader `gl_MaxPatchVertices`).

## Summary

GLSL legalization (`invokePatchConstantFuncInHullShader`) rewrites every `return <struct>` in the
patch-constant function into `gl_TessLevelOuter`/`gl_TessLevelInner` stores + bare `return;`, but
`fixUpFuncType(constantFunc)` at `slang-ir-glsl-legalize.cpp:1475` (single-arg overload) re-bakes the
STALE struct result type. glslang rejects: `'return' : non-void function must return a value`.
slangc exits 0 without `-validate-with-downstream-compiler`, so CI never caught it. Reproduced on
master 2026.13.1-50-g3649fb982; pure GLSL text emission, no GPU needed.

## Fix (when requested)

Approach A (recommended, ~1 line + test): pass explicit void —
`fixUpFuncType(constantFunc, builder.getVoidType())` at slang-ir-glsl-legalize.cpp:1475, mirroring
the entry-point fix at :1431. Call site (:1427) is already a void call; SPIRV path unaffected
(func inlined/DCE'd there). Run the 6 tessellation tests named in the issue; consider a GLSL
filecheck pinning the `void` signature. Emitter-side guard (Approach C) rejected — consumer-side
patch over malformed IR.

## Artifacts

- Triage comment on the issue: bot comment id 7602466249
- [triage memo](triage-memos/triage-15021.md)
- Repro file left by triager: `/workspace/agent/scratch/hull-15021.slang` (verbatim from issue)
