---
type: chain
title: "#15024 GLSL: never-written Sampler2D passed to a function used without a declaration"
description: TRIAGED+PARKED P2 GLSL-emit bug — ungate eliminateUndefinedOpaqueHandles for GLSL; wakes on maintainer fix request
---

# #15024 — GLSL: a never-written `Sampler2D` passed to a function is used without a declaration

- Issue: https://github.com/shader-slang/slang/issues/15024 (author jkwak-work, self-assigned — NOT a stand-down; human-set GLSL+bug labels)
- State: **TRIAGED + PARKED 2026-12-10** — wakes on a maintainer fix request (`bot-fix` label or `@nv-slang-bot fix`).
- Canonical thread: `gh-issue-shader-slang/slang-15024`; owner: slang-triager session.
- Classification: bug / medium / target-emit (GLSL) / P2; `reproduced` label applied by triager. Not a dup (related: #15005 SPIR-V uninitialized BAB, #13685 struct texture field, #14682 E56003 struct field).

## Summary

A never-written local `Sampler2D<float4>` passed to a `[noinline]` function warns correctly
(E41016) but the GLSL output passes `combined_1` at the call site with NO declaration anywhere —
glslang rejects (`'combined_1' : undeclared identifier`). Without
`-validate-with-downstream-compiler`, slangc exits 0 emitting invalid GLSL. Reproduced by the
triager on rebuilt master 2c614dec6; repro source = issue body =
`tests/ir/undefined-combined-texture-sampler-whole-value.slang` (carries `no-downstream-validation`
until fixed — part of jkwak-work's GLSL downstream-validation WIP, cf. gh-9918).

Root cause: SSA makes the never-written read a `LoadFromUninitializedMemory` (slang-ir-ssa.cpp:1144);
the GLSL fold policy (`CLikeSourceEmitter::getFoldPolicy`, slang-emit-c-like.cpp:1686-1691) returns
`FoldPolicy::Always` for any `IRResourceTypeBase`, so `shouldFoldInstIntoUseSites` (:1760-1767)
returns true before the `IRUndefined` don't-fold guard (:1793-1801) is reached; `_emitInst` skips
the statement and the use site prints the bare undeclared name. Approach B (don't fold, declare a
local) is non-viable: GLSL has no legal spelling of a local opaque-type variable.

## Fix (when requested)

Approach A (recommended, ~40-90 lines + test updates): widen the `emitSpirvDirectly` gate at
`slang-emit.cpp:2847-2852` to run `eliminateUndefinedOpaqueHandles` for the GLSL text target too —
the call-specialization half is target-independent IR (the SPIRVAsm rewrite half has no matches for
GLSL). The specialized callee clone owns a fresh undefined; the dead sample collapses to an
undefined non-opaque vec4 which the existing `_emitInstAsDefaultInitializedVar` path declares as a
temp. Matches the SPIR-V contract (#14342 precedent). Needs a careful audit that the pass's
resource-access recognition covers GLSL's regular-IR texture ops. Acceptance: glslang-clean output;
the test loses its `no-downstream-validation` marker; SPIR-V `tests/spirv/undefined-opaque-handle-*`
unchanged; E41016 still emitted. Approach C (diagnose-and-error for GLSL) is the fallback if the
audit rejects A.

## Artifacts

- Triage comment on the issue: bot comment id 7602497728
- [triage memo](triage-memos/triage-15024.md) (solution brief ready to forward to slang-fixer on a fix request)
