---
type: chain-record
title: "#15190 — slangi internal error on interface dynamic dispatch: VM emitter has no kIROp_Switch case"
description: "Triaged + parked 12-15: dynamic dispatch lowers to a tag Switch before VM emit; slang-emit-vm.cpp emitInst has no Switch case. Fix = Approach A, ~50-100 lines in one file. Awaiting maintainer bot-fix."
---

# shader-slang/slang#15190 — slangi: interface method call with two implementations → E99997

- **State:** TRIAGED + PARKED 2026-12-15. Filed by csyonghe (maintainer), label
  `heterogeneity`, found while working on #15110.
- **Classification:** bug / medium / target-emit (HostVM/`slangi` VM emitter) / P2 / no
  duplicate (gh search confirmed; sibling batch #15166/#15168/#15172/#15173/#15174/#15178
  are distinct failure modes).
- **Mechanism (triager-verified by repro + discriminating controls on rebuilt master
  12cd7048a, Release slangi, Linux):** the issue repro fails verbatim (exit 5), AND a
  plain `switch` on a `[noinline]` fn param with NO interfaces fails IDENTICALLY, while a
  constant-foldable switch passes (why existing byte-code tests never tripped it). Root
  cause is narrower than the title: `VMByteCodeEmitter::emitInst`
  (slang-emit-vm.cpp:688-1283) handles UncondBranch/Loop/IfElse/Call but has **no
  `kIROp_Switch` case anywhere** → `SLANG_UNIMPLEMENTED_X` :1282. Dynamic dispatch is
  already resolved before VM emit: `specializeModule(lowerWitnessLookups=true)`
  (slang-emit.cpp:1682-1685) → typeflow `createDispatchFunc`
  (slang-ir-lower-dynamic-dispatch-insts.cpp:274, `emitSwitch` :398/:464) synthesizes a
  tag dispatcher over concrete impls and force-inlines it into main (:302-303) — that
  `kIROp_Switch` is what kills the emitter. HostVM early-return (slang-emit.cpp:1998-2010)
  ruled out: all dispatch lowering runs before it. Not a regression (case never existed).
- **Recommended fix:** Approach A — add a `kIROp_Switch` case to `emitInst`, lowering each
  closed case to `tag==value` compare + existing `VMOp::JumpIf`/InstRelocationEntry
  machinery (~50-100 lines, single file; mirrors HLSL/GLSL/SPIR-V/Metal which emit switch
  natively). Must handle IRSwitch operand structure (condition, breakLabel, defaultLabel,
  case values/blocks) and synthesize a default fall-through to breakLabel for source
  switches without `default`. Ruled out: B (HostVM-only Switch→IfElse IR pass — emitter is
  the missing-feature layer), C (real `VMOp::Switch` jump table across emitter+runtime+
  validator — premature for an experimental VM).
- **Test gap:** tests/byte-code/ (20 files) has ZERO switch and zero interface usage.
  Acceptance: issue repro prints `9 10`; control2 prints `b`; new `//TEST:INTERPRET`
  tests covering (1) plain switch, (2) multi-impl dynamic dispatch pass under slang-test.
- **Chain:** triager session on canonical thread `gh-issue-shader-slang/slang-15190`;
  `reproduced` label + Issue Type Bug applied (additive; human's `heterogeneity` label
  untouched); verdict posted (cmt 7726686072) ending with the `bot-fix` /
  `@nv-slang-bot fix` line. Next-action owner: maintainer fix request — webhooks deliver
  it, no re-check timer.
- Full memo: [triage-memos/triage-15190.md](triage-memos/triage-15190.md)
