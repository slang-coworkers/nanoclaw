---
type: triage
title: "Triage: #15040 GLSL buffer-block memory qualifiers written twice"
---

# Triage: shader-slang/slang#15040 — GLSL: memory qualifiers of a buffer block are written twice, glslang rejects replicated qualifiers
Date: 2026-12-11 | bug | medium | P2 | target-emit (GLSL) | duplicate: no

## What's broken
For `-lang glsl` input with a memory-qualified buffer block (`volatile buffer MyBlock {...} x;`),
the glsl target writes each block-level qualifier TWICE:
`volatile layout(std430, binding = 0) volatile buffer SLANG_ParameterGroup_MyBlock_0_Block`.
glslang rejects it (`replicated qualifiers`) under `-validate-with-downstream-compiler`;
without that flag slangc exits 0 and emits the invalid GLSL. All five qualifiers affected
(volatile/restrict/coherent/readonly/writeonly). Member-level qualifiers are NOT doubled.

## Repro (verified on master 2c6681125, includes reported commit 31de23d351)
```
slangc -lang glsl qualifiers.slang -stage compute -entry computeMain -target glsl -validate-with-downstream-compiler
# glslang: error : '' : replicated qualifiers   (exit 2; without the flag: exit 0, doubled qualifiers in output)
```
Also reproducible with tests/glsl/ssboMemoryQualifier.slang (all 6 blocks show doubled qualifiers).
tests/glsl/ssboMemberMemoryQualifier.slang: block qualifiers doubled, member qualifiers fine.

## Codebase digest (file:line)
- Parser desugars `buffer Name {...} var;` into struct `ParameterGroup_<Name>` + GLSLShaderStorageBuffer-typed
  global: source/slang/parser/slang-parser.cpp:4394.
- Qualifiers fold into ONE MemoryQualifierSetModifier bitfield; reach IR as a single
  IRMemoryQualifierSetDecoration on the var (representation is CORRECT — pure emission bug).
- WRITE #1: CLikeSourceEmitter::emitGlobalParam, source/slang/emission/slang-emit-c-like.cpp:5229 —
  `emitMemoryQualifiers(varDecl)` at decl start; GLSL override slang-emit-glsl.cpp:258 →
  _emitMemoryQualifierDecorations (slang-emit-glsl.cpp:230-256) prints the keywords.
- Dispatch: emitGlobalParam:5248 tryEmitGlobalParamImpl → slang-emit-glsl.cpp:1900
  (IRGLSLShaderStorageBufferType) → _emitGLSLSSBO (512) → emitSSBOHeader (391).
- WRITE #2: emitSSBOHeader, source/slang/emission/slang-emit-glsl.cpp:468 —
  `_emitMemoryQualifierDecorations(varDecl)` again, after `layout(...)` before `buffer`.
  Same double-write for byte-address buffers (_emitGLSLByteAddressBuffer:493 → emitSSBOHeader).
- StructuredBuffer path (_emitGLSLStructuredBuffer:283) and parameter-group path
  (_emitGLSLParameterGroup:538) do NOT call _emitMemoryQualifierDecorations → unaffected.

## Candidate approaches
### Approach A: delete the duplicate write in emitSSBOHeader (RECOMMENDED)
- Where: remove slang-emit-glsl.cpp:468.
- Behaviour delta: output becomes `volatile layout(std430, binding = 0) buffer ...` (qualifier first,
  from emitGlobalParam:5229). GLSL qualifier order is free; only replication is illegal.
- Tradeoffs: 1-line fix, both SSBO and byte-address paths fixed at once. Output ordering less
  idiomatic than `layout(...) volatile buffer` but valid.
- Risk: low — verify glslang accepts the ordering via the repro command with
  -validate-with-downstream-compiler (expected pass).
### Approach B: keep :468, suppress the generic write for SSBO-ish globals
- Where: GLSL emitMemoryQualifiers override (slang-emit-glsl.cpp:258) early-returns when
  unwrapArray(varDecl type) is IRGLSLShaderStorageBufferType / IRByteAddressBufferTypeBase.
- Behaviour delta: `layout(std430) volatile buffer` (more idiomatic ordering).
- Tradeoffs: duplicates tryEmitGlobalParamImpl's type dispatch inside the override — fragile coupling.
- Risk: medium; more code for cosmetic gain.
### Approach C: dedupe in IR — REJECTED. IR holds exactly one decoration; wrong layer.

## Recommended path
Approach A — delete slang-emit-glsl.cpp:468. Then re-enable downstream validation in
tests/glsl/ssboMemoryQualifier.slang and ssboMemberMemoryQualifier.slang (remove the
`no-downstream-validation` the author is adding) and tighten CHECK_GLSL regexes that tolerate the
duplication (e.g. `{{(writeonly|volatile)}} {{(writeonly|volatile)}}`).
Size: ~1 line + test-only edits. Accept when: repro command passes with
-validate-with-downstream-compiler (exit 0, no glslang errors) and both tests pass without
no-downstream-validation.

## Sources
- Local code read (authoritative): file:line pointers above, verified at HEAD 2c6681125.
- DeepWiki: index lacks the emitter .cpp bodies — no usable answer; local read superseded it.
- Related (not dup): #13972 (readonly SSBO reflection type-only), shared-learnings on
  MemoryQualifierSetModifier / emitMemoryQualifiers.
