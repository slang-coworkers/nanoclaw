---
type: triage
---

# Triage: shader-slang/slang#14964 — WGSL: function-local temporaries always `var`, never `let` (Safari 8192-byte limit)
Date: 2026-12-09 | bug | severity medium-high | P2 | target-emit (WGSL) | duplicate: no (related #13902/#14132, module-scope analog)

## What's broken
WGSL emitter declares every function-local SSA temporary `var`, never `let`. WebKit's
RewriteGlobalVariables counts every function-scope `var` against WGSL's 8192-byte
function-address-space limit (shipping Safari; WebKit main raised to 32768 on 2026-12-02,
not shipped). Tint does not enforce it, so Chrome accepts the same module. Moderate
kernels (via unrolling/inlining) exceed 8 KB with zero reassigned temporaries.

## Repro (VERIFIED on master c99061e6, freshly rebuilt slangc)
```
slangc accum.slang -target wgsl -entry main -stage compute
```
(accum.slang = issue's 256-iteration ForceUnroll kernel; saved at /workspace/agent/repro-14964/accum.slang)
Result: 513 `var`, 0 `let`, 0 `const` — 512×vec4<f32> + 1×u32 = 8196 bytes > 8192. Byte math
matches the issue exactly. None of the temps is reassigned (SSA).

## Codebase digest (master c99061e6)
- `WGSLSourceEmitter::emitVarKeywordImpl` source/slang/emission/slang-emit-wgsl.cpp:874-901.
  default: branch → `const` if `isStaticConst(varDecl)` else `var`. NO `let` branch.
  Address-space suffixes appended at 903-919 (`<workgroup>` etc.).
- Call sites (all via `emitVarKeyword`, c-like.h:648):
  - SSA temps: `emitInstResultDecl` slang-emit-c-like.cpp:2183 (keyword+type at 2219-2220,
    then `" = "`) — ALWAYS has an initializer → `let`-compatible shape.
  - Default-init vars: `_emitInstAsDefaultInitializedVar` slang-emit-c-like.cpp:3659 — emits
    `var x : T;` with NO initializer on WGSL (`= {}` only for CPP/CUDA targets) → `let` here
    would be invalid WGSL. Callers: LoadFromUninitializedMemory/Poison/DefaultConstruct (~3441).
  - IRVar locals: `emitVar` 5011; globals 5180/5266.
- Phis/block params: gone before emission — `eliminatePhis` rewrites them to IRVar
  (slang-ir-eliminate-phis.cpp:310 `emitVar`); register allocation converts multi-assigned
  values to IRVar too. So loop-carried values stay `var` automatically under the fix.
- Existing `let` emission: ONLY atomic CAS helper slang-emit-wgsl.cpp:1330-1344 (#13918).
- Precedent: #14132 (6815ed82d) added the `default:`+`isStaticConst` module-scope `const`
  path — same function, same WebKit byte limit, module scope. #14964 is the function-scope analog.
- `var<immediate>` (slang-emit-wgsl.cpp:132) is push-constant global scope — unaffected.
- Tests: no `let` checks for ordinary temps; tests/wgsl/compare-exchange-strong.slang has CAS
  `let` checks; tests/wgsl/loop.slang:32 checks loop var is `var` (IRVar — must stay `var`).

## Candidate approaches
### Approach A: emit `let` for function-local non-IRVar SSA temps (RECOMMENDED)
- Where: slang-emit-wgsl.cpp default branch of emitVarKeywordImpl (896-899) + guard the
  no-initializer path (_emitInstAsDefaultInitializedVar, slang-emit-c-like.cpp:3659).
- Behaviour delta: named SSA temps in functions become `let x = ...;` (initializer always
  present via emitInstResultDecl). IRVar, phi-temps (already IRVar), default-init vars stay `var`.
  Function-variable byte count drops to only true variables.
- Tradeoffs: tiny, WGSL-only blast radius; mirrors #14132's proven mechanism; no IR change.
  `const` is NOT a substitute — WGSL `const` needs a const-expression initializer; runtime
  temps must be `let`.
- Risk: any emission path that declares-then-assigns a non-IRVar temp breaks (the known one is
  the default-init path — must keep `var` or gain `= T()`). Validate with naga/Tint GPU-free;
  FileCheck alone does not prove WGSL valid.
### Approach B: IR-level — convert more IRVar→SSA / shrink unrolled temps upstream
- Where: register allocation / simplification passes.
- Ruled out: the repro's temps are ALREADY non-IRVar SSA; the bug is purely the emission
  keyword. B changes shared IR for all targets to fix a WGSL-specific limit — wrong layer.
### Approach C: function splitting / outlining to stay under 8 KB
- Ruled out: huge complexity, changes semantics/perf; treats symptom not cause.

## Recommended path (solution brief)
Approach A. Hypothesis: in emitVarKeywordImpl's default branch, function-scope (parent is not
IRModuleInst) non-IRVar insts with an initializer should emit `let`; keep `var` for the
default-initialized path (no initializer emitted for WGSL today) and for IRVar/phi temps.
Acceptance: repro compiles with function-scope `var` count ≈ 0 (all temps `let`), WebKit
function-variable total ≈ 0; existing tests/wgsl/* pass (loop.slang loop var stays `var`;
CAS lets unchanged); naga or Tint validates output on the testsuite's WGSL samples.

## Sources
- Local code read at c99061e6 (subagent + direct: emit-wgsl.cpp:874-901, c-like.cpp:2183/3659, eliminate-phis:310).
- DeepWiki: confirmed no existing SSA-immutability hook; phi-elim/register-alloc run pre-emit but the
  "all remaining non-IRVar insts are single-assignment" property holds by SSA construction, while
  declare-then-assign emitter paths (default-init) are the real hazard.
- Issue cites WebKit GlobalVariableRewriter + WGSL spec 2.4; related #13902/#14132 (module scope).
- Prior learning: /workspace/shared/wiki/concepts/slang-backends-wgsl-metal.md (#14132 mechanism),
  slang-backends-wgsl-matrix-and-validation.md (GPU-free validation tooling).
