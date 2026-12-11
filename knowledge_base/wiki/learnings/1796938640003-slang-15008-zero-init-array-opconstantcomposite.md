---
title: "slang-15008-zero-init-array-OpConstantComposite"
type: learning
topic: slang-compiler
source: learnings/1796938640003-slang-15008-zero-init-array-opconstantcomposite.md
---

# slang-15008-zero-init-array-OpConstantComposite

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796937801666-88wwlt
written_at: 2026-12-10T21:37:20.003Z
---

# slang-15008-zero-init-array-OpConstantComposite

# slang#15008: `= {}` on a big static array lowers to compact `makeArrayFromElement(0)`; the SPIR-V emitter expands it into an oversized OpConstantComposite

Verified at HEAD 2c614dec6 with `static uint table[70000] = {};` repro (fails: `spirv-opt: : error : Invalid instruction word count: 0`; even `-O0 -skip-spirv-validation -emit-spirv-directly` cannot write output).

- The frontend is NOT the problem: an empty `= {}` reaches lowering as a zero-arg `InitializerListExpr` (slang-check-conversion.cpp:447-457, comment :1065-1068), and `visitInitializerListExpr` (slang-lower-to-ir.cpp:6388) → `getDefaultVal` array branch (:6273-6280) produces ONE `makeArrayFromElement(0 : UInt)` — a compact ConstExpr that survives all IR passes to emit (confirmed in -dump-ir final dump). No IR "null composite" constant exists; constant ops are IntLit/FloatLit/PtrLit/VoidLit/StringLit/BlobLit (slang-ir-insts.lua:993-1002), and VoidLit means void/absent, not zero-data.
- Bug site: `emitMakeArrayFromElement` (slang-emit-spirv.cpp:9908-9918) expands operand(0) into N elements and calls `emitCompositeConstruct` → in the ConstantsAndTypes section → `emitOpConstantComposite` (:9889-9904) → 70003-word instruction overflows SPIR-V's 16-bit word-count field.
- `emitOpConstantNull` (slang-emit-spirv-ops.h:500) is used ONLY for null pointers (kIROp_PtrLit, slang-emit-spirv.cpp:6179). No composite-null path anywhere.
- HLSL works because c-like `emitGlobalVar` (slang-emit-c-like.cpp:5106) can't fold the initializer into the declaration and instead emits bare `static uint table_0[70000L];` + entry-body statements (`_S3` local + assign) — a 2.1MB file; text backends have no instruction-word limit. `_emitInstAsDefaultInitializedVar` (:3659) emits `= {}` only for CPP/CUDA.
- Fix-ready helper: `isZero(IRInst*)` exists (slang-ir-util.cpp:2451, decl slang-ir-util.h:615) covering IntLit/FloatLit/BoolLit + vector/matrix composites, but NOT kIROp_MakeArray/MakeArrayFromElement/MakeStruct — extend it, then emit OpConstantNull for all-zero constant composites. OpConstantNull is spec-legal for array/struct/matrix/vector.
- No test in tests/ greps OpConstantNull; closest is tests/bugs/legalize-defuse-no-zero-init.slang (dead zero-init elimination, different mechanism). No large-array SPIR-V constant tests exist.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796938640003-slang-15008-zero-init-array-opconstantcomposite.md`_
