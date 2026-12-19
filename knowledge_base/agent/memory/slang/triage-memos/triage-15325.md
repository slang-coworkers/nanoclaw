---
type: triage
---
# Triage: shader-slang/slang#15325 — SPIR-V: getStringHash result as a conditional value leaves an undefined <id> in OpPhi
Date: 2026-12-19 | bug | medium | P2 | target-emit (SPIR-V) | dup: no

## What's broken
A program where the result of `getStringHash("literal")` is one of the two values of a
conditional (or any branch merge) generates SPIR-V whose `OpPhi` references an `<id>`
nothing defines → validation fails (E99999 on Windows Debug). On Linux Release top-of-tree
it is worse: slangc segfaults (exit 139) in the spirv-opt post-processing of the invalid
module (Debug asserts `def && "Definition is not registered."` in
external/spirv-tools/source/opt/def_use_manager.cpp:56). Other targets (HLSL) compile fine.

## Repro (verified on top-of-tree b657bfa72, Release build, Linux)
```slang
RWStructuredBuffer<float> outputBuffer;
int getHash(String s) { return getStringHash(s); }
[numthreads(4, 1, 1)]
void computeMain(uint3 tid : SV_DispatchThreadID)
{
    String text = "Hello World!";
    int hash = getHash(text);
    int other = getHash(text);
    outputBuffer[tid.x] = float(tid.x) + (hash == other ? hash : 0);
}
```
`slangc repro.slang -target spirv-asm -entry computeMain -stage compute` → segfault (Release).
`-O0` writes the module; output shows the exact bug:
`%30 = OpPhi %int %int_0 %6 %31 %5` — `%31` is defined by nothing; expected `%int_1840786589`.
Command: `./build/Release/bin/slangc repro.slang -target spirv-asm -entry computeMain -stage compute -O0 -o out.spv`
(exit 0, module contains the undefined `%31` operand).

## Codebase digest (verified by direct read of slang-emit-spirv.cpp)
- `emitGetStringHash` (source/slang/emission/slang-emit-spirv.cpp:6108-6131) computes
  `getStableHashCode32` and returns `emitIntConstant(hash, inst->getDataType())` — the 3rd
  `IRInst* inst` param is omitted (defaults to `nullptr`, line 1194), so the `IRGetStringHash`
  IR inst is NEVER registered in `m_mapIRInstToSpvInst` (lines 1202/1229 write under key
  `nullptr` instead). Dispatch sites: local `case kIROp_GetStringHash:` 5673-5674, global 3046-3047.
- `getIRInstSpvID` (649-664): no registered SpvInst → no reserved id → **reserves a fresh
  id that nothing ever defines** (660-662).
- `emitPhi` (8392-8464): incoming value = branch operand (8455); only module-scope operands
  get `ensureInst` (8459-8460); line 8461 calls `getIRInstSpvID(valueInst)` directly →
  function-local `IRGetStringHash` gets the doomed reserved id.
- Ordinary operands work because `emitOperand(IRInst*)` (1021-1025) → `ensureInst` (969-988)
  → `emitGlobalInst` → kIROp_GetStringHash case returns the shared constant again — which is
  why `cmpEQ` is fine but the phi is not.
- Established registration patterns: `emitLit` passes inst (`return emitIntConstant(value,
  inst->getDataType(), inst);` line 6140); `emitBoolLit` registers explicitly (6159);
  `registerInst` (600-613) even reconciles previously-reserved ids (608-612).
- IR side: no constant folding exists. `slang-ir-string-hash.cpp` (128 lines) only validates
  (checkGetStringHashInsts:99-126, E41023) and pools hashed literals for reflection
  (addGlobalHashedStringLiterals:65-97, called at link time slang-ir-link.cpp:2321;
  check pass invoked at emit time slang-emit.cpp:1979, after performTypeInlining:1962 and
  DCE:1972). The IR shape — a function-local inst standing for a compile-time constant — is
  **intentional** (kept until after validation + link-time pooling), so it is valid emitter input.
- Text emitters print the hash inline (slang-emit-c-like.cpp:3199-3210, WGSL:1806-1818,
  LLVM:2216-2227) — no id bookkeeping to break; explains why other targets work.
- Tests: tests/ir/string-literal-hash.slang, string-literal-hash-reflection.slang,
  tests/diagnostics/get-string-hash-*.slang — none covers getStringHash as a phi/merge value.

## Candidate approaches
### Approach A: register the IR inst against the shared constant (emit-side, 1 line)
- Where: slang-emit-spirv.cpp:6118-6120 — pass the inst:
  `emitIntConstant(getStableHashCode32(...).hash, inst->getDataType(), inst)`.
- Behaviour delta: `m_mapIRInstToSpvInst[IRGetStringHash] = shared OpConstant`, so every later
  `getIRInstSpvID` (including emitPhi:8461) resolves to the constant's id; OpPhi names
  `%int_1840786589`. Fixes both dispatch sites (3046, 5673) since both call emitGetStringHash.
- Tradeoffs: none identified; completes the exact pattern `emitLit` (6140) and `emitBoolLit`
  (6159) already use for "IR inst that aliases a shared constant". Loop back-edge phis reserve
  ids before emission, and registerInst (608-612) already reconciles reserved ids on
  registration, so the fix is consistent with the forward-reference machinery.
- Risk: minimal — verify a loop-carried getStringHash phi case compiles too (add a test).
### Approach B: fold IRGetStringHash(IRStringLit) → IRIntLit in an IR pass (producer-side)
- Where: slang-ir-string-hash.cpp (after checkGetStringHashInsts, or as a fold step after
  slang-emit.cpp:1979); reflection pool is already materialized at link (slang-ir-link.cpp:2321)
  so ordering is workable.
- Behaviour delta: emitters never see a local inst standing for a constant; uniform for all
  targets. Would let the text emitters' inline hash-printing cases (c-like:3199, wgsl:1806,
  llvm:2216) be deleted.
- Tradeoffs: bigger blast radius — must sweep every emitter's kIROp_GetStringHash case and the
  autodiff references (slang-ir-autodiff-primal-hoist.cpp:2695, slang-ir-autodiff-fwd.cpp:2757);
  risk of missing a consumer.
- Risk: medium; a refactor disguised as a bug fix.
### Approach C: emitPhi-side — resolve "constant-alias" values before getIRInstSpvID
- Where: slang-emit-spirv.cpp:8455-8461.
- Tradeoffs: patches one consumer; local operands must keep forward references for genuine
  back-edge values, so special-casing here is fragile and other getIRInstSpvID callers stay broken.
- Risk: wrong layer — rejected.

## Recommended path
Mechanism: `emitGetStringHash` (slang-emit-spirv.cpp:6118-6120) returns the shared
`OpConstant` without registering it for the `IRGetStringHash` inst, so `emitPhi`'s direct
`getIRInstSpvID` call (8461) reserves a fresh `<id>` that nothing ever defines
(verified: direct source read + `-O0` output showing `%30 = OpPhi %int %int_0 %6 %31 %5`
with `%31` undefined). The bad state is produced in the emitter — the IR shape is intentional
input (kept until the string-hash check at slang-emit.cpp:1979 and link-time literal pooling
have run) — so Approach A: pass `inst` to `emitIntConstant` at 6118-6120, mirroring `emitLit`
at 6140. Repro command: `slangc repro.slang -target spirv-asm -entry computeMain -stage compute`.
Accept when: repro compiles with exit 0 and passes validation; the OpPhi incoming value is
the hash constant id; new regression test (conditional + loop-phi use of getStringHash)
passes; existing string-literal-hash/reflection/diagnostic tests pass. Size: ~1-3 changed
lines + tests; single PR, no stack.

## Sources
- Local source read (all file:line above verified 2026-12-19 at b657bfa72).
- Repro run on locally built Release slangc (2026.13.1): segfault default, `-O0` isolates the
  undefined `%31` in OpPhi; `-target hlsl` compiles (`int _S1 = 1840786589;`).
- DeepWiki Q&A: confirmed getIRInstSpvID/registerInst/m_mapIRInstToSpvInst interaction and
  that reusing a constant's id without registering leaves the IR inst unmapped.
- Shared wiki: #15049 getStringHash literal-spelling background; "forward referenced IDs" is
  spirv-val/glslang's message body.
- Related: #15304 (issue author found this while writing a test for it); #15049 (Metal
  getStringHash emit bug — same inst class, different mechanism).
