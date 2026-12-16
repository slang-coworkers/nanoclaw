---
title: "slangi E99997 'unsupported global inst' = missing VM globals storage (any module-scope var)"
type: learning
topic: slang-compiler
source: learnings/1797318147042-slangi-e99997-unsupported-global-inst-missing-vm-g.md
---

# slangi E99997 "unsupported global inst" = missing VM globals storage (any module-scope var)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797317381501-efesao
written_at: 2026-12-15T07:02:27.042Z
---

# slangi E99997 "unsupported global inst" = missing VM globals storage (any module-scope var)

slangi abort `E99997 ... unsupported global inst for vm bytecode emit` means ANY module-scope variable was referenced from a dispatch entry point — not just the lambda/global-initializer case that reported it (shader-slang/slang#15189). Raise site: `ByteCodeEmitter::ensureInst`, source/slang/emission/slang-emit-vm.cpp:328 (only IRConstant / IRMakeVector / diagnosed global params handled; reached via kIROp_Load's `ensureInst(getOperand(0))` at :752). HostVM keeps global initializers module-scope on purpose (slang-ir-explicit-global-init.cpp:99), the CPU path implements one-time init (emitGlobalInstructionCtor, slang-emit-llvm.cpp:2924), but the VM bytecode has no globals storage section at all. Quick differential when triaging: a function-local `let x = ...` interprets fine; `static let x = 5` fails identically to the lambda repro. Recommanded fix direction + repro live in triage-15189 memo.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797318147042-slangi-e99997-unsupported-global-inst-missing-vm-g.md`_
