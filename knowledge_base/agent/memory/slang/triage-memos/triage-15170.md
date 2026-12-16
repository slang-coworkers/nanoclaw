---
type: triage
---
# Triage: shader-slang/slang#15170 — HLSL: `select` between two textures crashes the compiler
Date: 2026-12-15 | Category: bug | Severity: high | Priority: P2 | Component: target-emit (HLSL) / IR-pass
Reproduced on master 2026.13.1-50-g3649fb982 (Release SIGSEGV exit 139; Debug assert `slang-ir.cpp:6723 f && "Expected function"` — line numbering drifts from the reporter's 6759, same assert). Not a regression: `legalizeNonVectorCompositeSelect` dates to #7594 (2023); the resource-selection feature (#14358/#14649) just exposed the latent path on HLSL. Duplicate: no (related family: #14101, #14358, #14646-closed-SPIRV-twin, #14214, #14102).

## What's broken
`select(cond, textureA, textureB)` on `-target hlsl` crashes slangc with an access violation (0xC0000005 / SIGSEGV), no output. SPIR-V, Metal, WGSL compile the same file. Any composite (non-scalar/vector/matrix) `select` surviving to emit on HLSL crashes — not resource-specific (verified with a StructuredBuffer struct-select repro).

## Repro
`slangc repro.slang -target hlsl -entry computeMain -stage compute` (repro in the issue). Verified matrix: hlsl=SIGSEGV, spirv-asm/metal/wgsl=exit 0. Also Debug: assert slang-ir.cpp(6759/6723).

## Mechanism (verified by `-dump-ir-before legalizeNonVectorCompositeSelect`)
The IR dump right before the pass shows `let %texture : TextureType(Vec(Float,4), TextureShape2DType, ...) = select(%chooseTextureA, %textureA, %textureB)`. Then:
1. slang-emit.cpp:637-639 sets `nonVectorCompositeSelect` for any non-scalar/vector/matrix `kIROp_Select`.
2. slang-emit.cpp:1792-1802 runs `legalizeNonVectorCompositeSelect` for CodeGenTarget::HLSL only.
3. slang-ir-legalize-composite-select.cpp:56 builds `IRBuilder builder(module)` with NO insert location; `legalizeCompositeSelect` (:24) calls `emitIfElseWithBlocks`, which calls `getFunc()` on the null location → `SLANG_ASSERT(f && "Expected function")` slang-ir.cpp:6759 (Debug) / null-deref (Release).
Khronos targets avoid it: `specializeResourceSelections` (slang-ir-specialize-resource-selections.cpp:2714, gated `isKhronosTarget`, called from slang-ir-specialize-resources.cpp:1588) eliminates resource selects first; Metal/WGSL emitters emit resource-typed `select` natively. The HLSL emitter could emit the select itself (slang-emit-hlsl.cpp:1290-1310) but never sees it.

## Candidate approaches
### Approach A: set the builder's insert location (recommended)
- Where: slang-ir-legalize-composite-select.cpp:54-75 (e.g. `builder.setInsertInto(select)` before `legalizeCompositeSelect`, or at top of the helper).
- Behaviour delta: `emitIfElseWithBlocks` attaches the true/false/after blocks to the select's containing function; pass then completes as designed (if/else + block param; `eliminatePhis` later turns the param into a local + branch assignments).
- Tradeoffs: ~1-3 lines; fixes the crash for the whole class (resources AND structs). Open question: emitted HLSL will contain a `Texture2D`-typed local — DXC acceptance is the deciding experiment (Slang deliberately excludes HLSL source output from resource-local diagnostics, slang-ir-check-unsupported-inst.cpp:188-197, "downstream compiler to check").
- Risk: if DXC rejects texture-typed locals, follow-up needed (B or C).
### Approach B: route HLSL resource selects through `specializeResourceSelections`
- Where: slang-ir-specialize-resource-selections.cpp:2714 (widen the `isKhronosTarget` gate).
- Behaviour delta: same lowering as SPIR-V — selector carried as ordinary value, resource ops dispatched per concrete resource; no resource-typed local.
- Tradeoffs: consistent cross-target handling; but the pass carries Khronos assumptions (descriptor arrays/heaps, warnings 56020/56021) and larger blast radius. Also leaves the struct-select crash (still needs A).
- Risk: medium-high; needs its own design pass.
### Approach C: graceful diagnostic for HLSL resource selects
- Where: resource-selection diagnostics (slang-ir-resource-selection-diagnostics.cpp, 56020/56021; or 56019-style).
- Behaviour delta: clean "target cannot choose between resources at run time" error instead of crash — the issue's fallback expectation.
- Tradeoffs: limitation not a fix; issue author prefers compiling; doesn't fix struct selects (still needs A).
- Risk: low, but least satisfactory.

## Recommended path
Mechanism: `legalizeNonVectorCompositeSelect` builds a builder with no insert location and calls `emitIfElseWithBlocks`, whose `getFunc()` is null → assert/segfault (verified by `-dump-ir-before legalizeNonVectorCompositeSelect` + Debug assert + Release SIGSEGV).
**Approach A** — `builder.setInsertInto(select)` before the rewrite in slang-ir-legalize-composite-select.cpp. Deciding experiment while DXC acceptance is unproven: apply A, compile repro with `-target hlsl`, feed emitted HLSL to DXC.
Repro: `slangc repro.slang -target hlsl -entry computeMain -stage compute`
Accept when: exit 0; struct-select variant also exits 0; emitted HLSL accepted by DXC (Windows/DXC check needed); existing resource-selection tests (tests/spirv/resource-selection-*-runtime.slang) unchanged on their targets. If DXC rejects the texture local → escalate to B (preferred) or C.
Size: <20 changed lines + tests (add `-target hlsl` compile tests for texture- and struct-select) — single PR, no stack.

## Sources
- Local verification: Debug assert + Release SIGSEGV matrix + IR dump (2026-12-15, slang 2026.13.1-50-g3649fb982).
- DeepWiki Q&A: per-target resource-select architecture (specializeResourceSelections Khronos-only; Metal native select; block param → eliminatePhis → local + branch assignments; HLSL source output excluded from resource-local diagnostics).
- Related: #7594 (pass origin, 2023), #7566, #14358/#14649 (resource selection feature), #14101, #14646 (closed SPIR-V twin), #14214, #14102 (open SPIR-V variants).
