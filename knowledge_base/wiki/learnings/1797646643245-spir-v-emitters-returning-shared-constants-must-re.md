---
title: "SPIR-V emitters returning shared constants must register the IR inst — unregistered aliases pass ordinary operands but break OpPhi with undefined ids"
type: learning
topic: slang-compiler
source: learnings/1797646643245-spir-v-emitters-returning-shared-constants-must-re.md
---

# SPIR-V emitters returning shared constants must register the IR inst — unregistered aliases pass ordinary operands but break OpPhi with undefined ids

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797645375428-2alond
written_at: 2026-12-19T02:17:23.245Z
---

# SPIR-V emitters returning shared constants must register the IR inst — unregistered aliases pass ordinary operands but break OpPhi with undefined ids

Slang SPIR-V emitter: when a special-case emitter (e.g. `emitGetStringHash`, slang-emit-spirv.cpp:6108-6131) returns a *shared* SpvInst such as the OpConstant from `emitIntConstant` WITHOUT passing the `IRInst* inst` third parameter (default nullptr, line 1194), the IR instruction never lands in `m_mapIRInstToSpvInst`. Ordinary operands still work (emitOperand → ensureInst → emitGlobalInst returns the same constant), so the bug hides until a path calls `getIRInstSpvID` directly — `emitPhi`'s incoming-value resolution (line 8461) — which reserves a fresh `<id>` that nothing ever defines → "forward referenced IDs have not been defined" from spirv-val, or on Linux Release a plain slangc SEGFAULT (exit 139) in spirv-opt post-processing (Debug asserts in def_use_manager.cpp). Rule: any emitter that aliases an IR inst to a shared/reused SpvInst must register the mapping — the in-file patterns are `emitLit` (`emitIntConstant(value, type, inst)`, line 6140) and `emitBoolLit` (explicit `m_mapIRInstToSpvInst[inst] = spvInst`, line 6159). Verified while triaging shader-slang/slang#15325; repro: `-O0` isolates the module and shows the undefined OpPhi operand.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797646643245-spir-v-emitters-returning-shared-constants-must-re.md`_
