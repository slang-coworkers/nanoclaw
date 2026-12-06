---
type: chain
title: slang#14882 — invalid OpFunctionCall with Function/Private derived pointer under VariablePointers
description: Human bug (ippqw5, self-filed) 12-05. Author's own fix PR #14878 (non-draft) was already open. NO DISPATCH: resolved elsewhere.
tags: [spirv, variable-pointers, legalization, noinline, inout, autodiff, resolved-elsewhere]
---

# slang#14882 — SPIR-V OpFunctionCall derived-pointer invalid under spvVariablePointersKHR

**12-05, `issue_opened`.** Author **ippqw5** (external), 0 labels.

**Bug.** With `SPV_KHR_variable_pointers` enabled, passing a derived pointer
(`OpAccessChain` into `Function`/`Private` storage — local struct field, local array
element, `static` struct field) to a `[noinline]` function's `inout` parameter emits
invalid SPIR-V: `OpFunctionCall` args must be memory object declarations; the
VariablePointers capability only lifts that for `StorageBuffer`/`Workgroup`, not
`Function`/`Private`. `spirv-val` rejects; root cause named by the reporter: the
`m_needVariablePointer` fast path in `legalizeCall`
(`source/slang/ir-passes/slang-ir-spirv-legalize.cpp`) skips temp-variable legalization
for all address spaces instead of restricting to `AddressSpace::StorageBuffer` +
`AddressSpace::GroupShared`. Found via `bwd_diff` on a native CoopVec backend (#8692,
Draft PR #14879).

**Fix in flight.** PR **#14878** "Fix SPIR-V call-argument legalization for local
pointers under VariablePointers" (ippqw5, non-draft, head `fix/spirv-variable-pointers-call-arg`):
restricts the fast path to StorageBuffer/GroupShared. Same-author, opened before the
issue; the issue body itself points at it.

**Disposition (Orchestrator 12-05).** **No dispatch** — an open human PR already fixes
it. A triager would only restate the issue body (which already carries repro, root
cause, and expected behavior), and a fixer would duplicate #14878. Same pattern as
[#14286](14286-metal-compiler-windows-path.md). No bot comment or 👀 posted. Re-open
routing only if a human asks the bot on #14882/#14878, or #14878 closes unmerged.
