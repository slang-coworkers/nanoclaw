---
type: triage
title: "Triage: shader-slang/slang#15286 — missing return warns in Slang but downstream compilers reject"
---

# Triage: shader-slang/slang#15286 — A missing return in a non-void function: Slang warns, but FXC, DXC and MSVC reject the generated code

Date: 2026-12-17 | Category: bug (fix requires a design decision) | Severity: medium | Priority: P2 | Component: IR (missing-return) + target-emit (HLSL, C++, CUDA, Metal)

## What's broken
A non-void function with no return on every path gets only warning E41010 on hlsl/cpp/cuda/metal (pre-202c). The emitted function body contains **no return statement at all** (the `IRMissingReturn` terminator is silently dropped by the C-like emitter), so downstream compilers that reject missing returns — FXC (sm ≤ 5.1), DXC (sm ≥ 6.0), MSVC — fail; g++ 12 and NVRTC accept with a warning. Slang exits 0 unless `-validate-with-downstream-compiler` is passed.

## Repro (verified on master today, `build/Release/bin/slangc`, rebuilt/incremental-verified vs HEAD 3e68cd487; note the binary's embedded version string `2026.13.1-50-g3649fb982` is a stale generated tag header — behavior matches HEAD source line-for-line, incl. the post-#12264 E40025 diagnostic)
`slangc mr.slang -entry computeMain -stage compute -target <t>`:
- `hlsl`: E41010, exit 0; emitted `uint func_0()\n{\n\n#line 3\n}` — empty body, no return (exact grep from output).
- `cpp`: E41010, exit 0; emitted `static uint32_t func_0() { }`; g++ 12.2 compiles it with `-Wreturn-type` warning only.
- `spirv`: E41010 + E41009 error, exit 2 (Khronos gate).
- `-std 202c` on hlsl: E40025 `MissingReturnNotAllowedInSlang202c`, exit 2 — #12264 behavior intact.

## Mechanism (verified in source + emitted output)
1. Lowering emits `IRMissingReturn` as a placeholder terminator when a value-returning function falls through — `slang-lower-to-ir.cpp:15173-15178`.
2. `doesTargetAllowMissingReturns` (`slang-ir-missing-return.cpp:18-26`): false only for Khronos/WGPU (their downstream rejects); true for hlsl/cpp/cuda/metal → those get E41010 warning only (line 40-45). The comment says "errors out downstream" — FXC/DXC/MSVC also error out, so the list contradicts its own comment; but the *real* mismatch is that the answer is per-downstream-compiler, not per-target (g++ accepts, MSVC rejects, same target).
3. Emit-time: the C-like terminator switch (`slang-emit-c-like.cpp:3766-3780`) has arms only for Return/Discard; `IRMissingReturn` hits `default: // Don't do anything` → the emitted function body just ends. SPIR-V emitter skips it too but is unreachable (Khronos already errored). LLVM maps it to `unreachable` (`slang-emit-llvm.cpp:2208-2210`).
4. No pass anywhere converts `IRMissingReturn` into a value return — the shape is produced and never completed.

## Candidate approaches (author's 5 options, assessed)
- **A. Option 1 — keep warning, document.** No code change; trap remains; the two `no-downstream-validation` opt-outs in `tests/diagnostics/missing-return-target.slang:6-7` (hlsl) and `:9` (cpp) must stay. Tradeoff: zero effort, zero fix.
- **B. Option 2 — add hlsl/cpp to disallowed targets.** Wrong for g++/NVRTC (they accept); breaking pre-202c; `doesTargetAllowMissingReturns` takes only `CodeGenTarget`, cannot see the FXC-vs-DXC profile split. Rejected: over-restrictive and still inaccurate.
- **C. Option 3 — capability atom "target accepts missing returns".** The lattice can express sm_5_1(FXC-era) vs sm_6_0(DXC-era) (capdef :227-242; precedent `supportsSwitchFallThrough` keys off ProfileVersion, emit-hlsl.cpp:1720), but no atom names a downstream compiler, and cpp's compiler identity is deliberately outside caps (PassThroughMode/options, slang-pass-through.h:51-69). A new axis of dubious semantics; high plumbing cost. Rejected as over-engineered for this problem.
- **D. Option 4 — keep warning, synthesize an explicit return of an unspecified value on the missing path.** Verified feasible with **no emitter changes**: `initializeLocalVariables` (slang-ir-init-local-var.cpp:12-70) shows the idiom; a small IR pass (registered in the same target switch as `checkForMissingReturns`, slang-emit.cpp:1845-1873, gated on `doesTargetAllowMissingReturns(target)`) replaces each `IRMissingReturn` with `emitReturn(emitDefaultConstruct(resultType))`. The C-like default-init machinery already emits compilable text (`T _S1;` / `= {}` on cpp) for such values (emit-c-like.cpp:3397-3404, 3620-3637, 3431-3438). Output becomes valid for every downstream compiler; warning still tells the user the source is wrong; non-breaking; also fixes Metal (untested downstream) and the #14738 `__target_switch` empty-body case's output validity. ~50-100 lines + test updates (drop the two `no-downstream-validation` opts).
- **E. Option 5 — error everywhere pre-202c.** Reverses #12264's deliberate version-gating; breaking for C/C++-style code that g++ accepts. Rejected.

## Recommended path (pending maintainer decision — this is a design fork, not a mechanical fix)
- Mechanism: `IRMissingReturn` is produced at lowering and never completed into a value return; the C-like emitter's `default` arm drops it (verified by emitted `uint func_0() { }` with no return + slang-emit-c-like.cpp:3768).
- Recommended: **Option 4** — new IR legalization pass replacing `IRMissingReturn` with `return defaultConstruct(resultType)` on targets where `doesTargetAllowMissingReturns` is true; keep E41010; update the pass's stale comment. Size ~50-100 lines, single PR.
- Accept when: repro emits a function whose body ends in a real return statement on hlsl/cpp/cuda/metal; E41010 unchanged; E40025/202c unchanged; E41009 on Khronos unchanged; the two `no-downstream-validation` lines removed from `tests/diagnostics/missing-return-target.slang` and the test passes with downstream validation on.
- The decision (which option) belongs to a maintainer — the issue author explicitly asks for that decision first; parked awaiting direction.

## Sources
- Local source digests (3 subagents): slang-ir-missing-return.cpp:1-103; slang-lower-to-ir.cpp:15173-15178, 16541-16595; slang-emit.cpp:631-633, 1845-1873; slang-emit-c-like.cpp:3397-3404, 3431-3438, 3620-3637, 3766-3780; slang-emit-llvm.cpp:2208-2210; slang-ir-init-local-var.cpp:12-70; slang-capabilities.capdef:227-242; slang-emit-hlsl.cpp:1720-1734; slang-pass-through.h:51-69.
- DeepWiki: missing-return is a diagnostic policy, not a codegen decision; no return-value synthesis precedent for missingReturn; legalization precedent exists (Poison/defaultConstruct for uninitialized/empty-array).
- Shared wiki: #12264 prior triage (missing-return severity target-gated; 202c proposal); "front-end warning is not the end of a compile" methodology lesson.
- Related: #14738 (empty-body via unmatched __target_switch), #13555, #15059/#15279 (slang-test downstream validation — source of the two opt-out lines).
