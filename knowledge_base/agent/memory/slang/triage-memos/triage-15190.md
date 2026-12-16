---
type: triage
title: "Triage: slang#15190 — slangi internal error on interface method call with two implementations"
description: "Verified root cause: VM bytecode emitter has no kIROp_Switch case; dynamic dispatch lowers to a tag switch before VM emit."
tags: [slang, triage, slangi, vm, dynamic-dispatch, switch]
---

# Triage: shader-slang/slang#15190 — slangi: a method call on an interface value that can hold two implementations is an internal error
Date: 2026-12-15 | Category: bug | Severity: medium | Priority: P2 | Component: target-emit (HostVM/`slangi` VM emitter)
Duplicate: no (gh search "slangi switch", "VM bytecode gen", "interpreter interface dispatch slangi" → only #15190)

## What's broken
`slangi` (experimental bytecode interpreter) aborts with
`error[E99997]: internal error unimplemented: VM bytecode gen for inst.` when a program
calls a method through an interface value that can hold two implementations (dynamic
dispatch). Reproducer in the issue body (`IShape`/`Square`/`Rect`, `getShape(0).area()`),
reported by csyonghe (MEMBER), found while working on #15110. Expect `9 10`.

## Repro (VERIFIED on rebuilt master 12cd7048a, Release slangi, Linux, 2026-12-15)
`./build/Release/bin/slangi repro.slang` → error verbatim, exit 5.
Discriminating control (`control2.slang`): a plain `switch` statement on a `[noinline]`
function parameter — NO interfaces at all — fails with the IDENTICAL error. A
constant-foldable switch (control1: `int x = 1; switch(x)`) passes (prints `one`),
which is why trivial switches in existing byte-code tests never tripped this.
Scratch files: /workspace/agent/scratch/i15190/{repro,control,control2}.slang.

## Codebase digest (file:line)
- Error site (fact): `source/slang/emission/slang-emit-vm.cpp:1282` —
  `SLANG_UNIMPLEMENTED_X("VM bytecode gen for inst.")` in the `default:` arm of
  `VMByteCodeEmitter::emitInst` (switch spans :688–1283).
- Handled terminators (fact, direct read): `kIROp_UnconditionalBranch` :834, `kIROp_Loop`
  :835, `kIROp_IfElse` :875 (`VMOp::Jump`/`VMOp::JumpIf` + InstRelocationEntry block-offset
  patching), `kIROp_Call` :894 (direct `IRFunc` callee only). **No `kIROp_Switch` case
  anywhere in the file** (grep confirmed). No `VMOp::Switch` exists in the runtime
  (slang-vm-bytecode.h); `VMOp::Dispatch` is never emitted and the interpreter refuses it
  (slang-vm.cpp:1001).
- Dynamic dispatch IS resolved before VM emit (fact): `specializeModule` with
  `lowerWitnessLookups=true` (`source/slang/slang-emit.cpp:1682-1685`) →
  `specializeDynamicInsts` (`ir-passes/slang-ir-specialize.cpp:1904-1917` →
  `slang-ir-typeflow-specialize.cpp:8757`) → for a 2-element conformer set,
  `createDispatchFunc` (`slang-ir-lower-dynamic-dispatch-insts.cpp:274`, `emitSwitch`
  :398/:464) synthesizes a dispatcher switching on a witness-table tag: closed finite
  `(tagValue, block)` pairs + a default block; break block unreachable (DeepWiki-confirmed
  shape). The dispatcher is force-inlined into `main` (forceInline added at :302-303
  because HostVM is not a CPU-via-LLVM target). That `kIROp_Switch` is what reaches the VM
  emitter and dies.
- The HostVM early-return in `linkAndOptimizeIR` (`slang-emit.cpp:1998-2010`) is NOT the
  cause: all witness/dispatch lowering passes run before it (`specializeModule` :1684,
  `lowerTaggedUnionTypes` :1912, `lowerSequentialIDTagCasts` :1922, `lowerExistentials`
  :1930). The early-return only skips later target passes (specializeStageSwitch, type
  legalization, etc.) that don't eliminate the switch.
- Tests: `tests/byte-code/` (20 files, `//TEST:INTERPRET(filecheck=CHECK):` /
  `-disasm` directives) has ZERO switch usage and zero interface usage; no existing test
  exercises multi-implementation dynamic dispatch or any switch through slangi.

## Candidate approaches
### Approach A: implement `kIROp_Switch` in `VMByteCodeEmitter::emitInst` (RECOMMENDED)
- Where: `source/slang/emission/slang-emit-vm.cpp` (new case in the emitInst switch,
  reusing the existing per-block code-offset + InstRelocationEntry machinery the
  IfElse/Jump cases already use).
- Behaviour delta: any surviving `kIROp_Switch` (source switches AND typeflow-generated
  dispatchers) lowers to a chain of `tag == caseValue` compares + `VMOp::JumpIf` per case
  (or compare+branch to default). General gap fix, matching every other emitter
  (HLSL/GLSL/SPIRV/Metal all emit switch natively).
- Tradeoffs: linear scan per case at runtime (no jump table) — fine for the small closed
  case sets typeflow generates. ~50–100 lines.
- Risk: must handle the IRSwitch operand structure (condition, breakLabel, defaultLabel,
  case values/blocks) and the default block (dispatchers make it reachable; source
  switches without `default` may need a synthesized fall-through to breakLabel).
### Approach B: rewrite `Switch` → `IfElse` chains in an IR pass for HostVM
- Where: new/invoked pass inside the HostVM branch of `linkAndOptimizeIR`
  (`source/slang/slang-emit.cpp:1998-2010`).
- Behaviour delta: same runtime shape as A but via IR bloat; no emitter change.
- Tradeoffs: target-special IR transform duplicating semantics every other emitter
  implements natively; larger IR; deviates from the "do heavy transforms in IR passes"
  norm only to avoid one emitter case — the emitter is the layer missing the feature.
- Risk: interacts with phi params on case blocks (arg forwarding), easier to get wrong
  than A.
### Approach C: add a real `VMOp::Switch` (jump table) across emitter + runtime + validator
- Where: `source/slang/emission/slang-emit-vm.cpp` + `source/slang/slang-vm-bytecode.h` +
  `slang-vm.cpp` (executor) + validator.
- Behaviour delta: efficient O(1) dispatch for dense sequential tags (exactly what
  `createDispatchFunc` generates).
- Tradeoffs: cross-component change (emitter + runtime + validation) for an experimental
  VM; premature unless interpreter perf on dispatch-heavy programs matters.

## Recommended path
Approach A. Mechanism verified by experiment on rebuilt master 12cd7048a
(2026-12-15): `slangi` on the issue repro fails at `slang-emit-vm.cpp:1282` (default arm,
no Switch case — direct source read), and the interface-free switch control
(control2.slang) fails identically, proving the gap is `kIROp_Switch` support, not
witness/dynamic-dispatch machinery. Size ~50–100 lines, single file → single PR, no stack.
Acceptance criteria: issue repro prints `9 10`; control2 prints `b`; new
`tests/byte-code/` test with `//TEST:INTERPRET(filecheck=CHECK):` covering (1) a plain
switch and (2) multi-implementation interface dynamic dispatch passes under slang-test.
Repro command: `./build/Release/bin/slangi repro.slang`.

## Sources
- Local: direct read of slang-emit-vm.cpp emitInst arms; two subagent digests (convergent);
  discriminating controls run 2026-12-15.
- DeepWiki Q&A (2026-12-15): VM emitter supports only Uncond/Loop/IfElse/Return control
  flow, no Switch opcode, no documented design rationale for excluding it; typeflow
  multi-callee dispatcher always uses closed-list kIROp_Switch + default block.
- Recall: /workspace/shared/wiki/concepts/slang-test-runtime-shims-and-vm.md (HostVM
  early-return + SLANG_UNIMPLEMENTED_X pattern).
- Related: #15110 (origin of the repro), #15112 (typeflow work), sibling batch #15166/
  #15168/#15172/#15173/#15174/#15178 — all distinct failure modes, not duplicates.
