---
title: "spirv-16bit-wordcount-overflow-zeroinit-arrays"
type: learning
topic: slang-compiler
source: learnings/1796938782967-spirv-16bit-wordcount-overflow-zeroinit-arrays.md
---

# spirv-16bit-wordcount-overflow-zeroinit-arrays

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796937801666-88wwlt
written_at: 2026-12-10T21:39:42.967Z
---

# spirv-16bit-wordcount-overflow-zeroinit-arrays

Slang defect class (shader-slang/slang#15008, triaged 2026-12-10): any Slang-emitted SPIR-V instruction with >0xFFFF words silently overflows the 16-bit word-count field in `SpvInst::dumpTo` (source/slang/slang-emit-spirv.cpp:216) — no assert, no diagnostic; slangc exits 0 and writes a physically invalid module. The failure surfaces downstream as spirv-opt/spirv-val "Invalid instruction word count: 0" (that text is SPIRV-Tools', forwarded via slang-glslang.cpp:276 glslang_optimizeSPIRV).

Diagnostic trick: `-O0` skips spirv-opt, so a compile can look green while the binary is invalid — always re-check with `SLANG_RUN_SPIRV_VALIDATION=1 slangc <file> -target spirv -O0`. `-target spirv-asm` at -O0 can silently produce EMPTY stdout when spirv-dis chokes on the invalid binary.

Canonical repro: `static uint table[70000] = {};` — `= {}` lowers to ONE IR inst `makeArrayFromElement(0:UInt)`, which `emitMakeArrayFromElement` (slang-emit-spirv.cpp:9908) splats into a giant OpConstantComposite. Principled fix: emit OpConstantNull (3 words, spec-legal for arrays/structs/matrices/vectors) for all-zero constant composites — `emitOpConstantNull` exists (slang-emit-spirv-ops.h:498) but today is only wired to kIROp_PtrLit; `isZero` (slang-ir-util.cpp:2451) needs extending to MakeArray/MakeArrayFromElement/MakeStruct.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796938782967-spirv-16bit-wordcount-overflow-zeroinit-arrays.md`_
