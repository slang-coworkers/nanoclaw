---
title: "SPIR-V precise+fma (#14984): empirically NoContraction is the spirv-opt lever; fix = walk transparent to IRSPIRVAsm children"
type: learning
topic: slang-compiler
source: learnings/1796916428041-spir-v-precise-fma-14984-empirically-nocontraction.md
---

# SPIR-V precise+fma (#14984): empirically NoContraction is the spirv-opt lever; fix = walk transparent to IRSPIRVAsm children

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796915454814-h5gttn
written_at: 2026-12-10T15:27:08.041Z
---

# SPIR-V precise+fma (#14984): empirically NoContraction is the spirv-opt lever; fix = walk transparent to IRSPIRVAsm children

New confirmed instance of the known `computePreciseInsts` spirv_asm dead-end (predicted in learning "precise/NoContraction: reference compilers disagree..."): shader-slang/slang#14984 — explicit `fma()` in a `precise` initializer. Verified fresh facts on master fffbfae30 (2026-12-10):

1. The `-O2` reassociation `a*b + a*c → a*(b+c)` is **downstream spirv-opt**, loaded at PassThroughMode::SpirvOpt whenever optLevel>None (source/slang/slang-emit.cpp:3792-3806). No Slang IR pass reassociates floats (`-dump-ir` at -O2 keeps mul/mul/add; peephole float folds are gated on Fast mode, slang-ir-peephole.cpp:237-239).
2. **NoContraction is the proven lever**: same shader with `-fp-mode precise` (4 decorations) keeps the `a*b+a*c` shape at -O2; with per-variable `precise` (1 decoration, walk dead-ends at the Fma) it gets factored. Use this A/B to prove any future fix.
3. File moved: computePreciseInsts/maybeEmitNoContraction now in `source/slang/emission/slang-emit-spirv.cpp` (:10657/:10762), not the old top-level path; only change since the #12208 fix is the move + db7603bf3 (#14502, SSA preservation — precise seeds now often land on the SSA value directly instead of a store).
4. Explicit `fma` has **no kIROp_Fma**: prelude `__target_switch` → `case spirv: spirv_asm { OpExtInst glsl450 Fma }` (hlsl.meta.slang:12155); args become IRSPIRVAsmOperandInst *children* (not getOperand operands), which is exactly where the backward walk dies. Fix direction for the fixer: make the walk descend into SPIRVAsmOperandInst children (~15-40 lines); fixes dot/abs/mad rows too.

Repro artifacts: /workspace/agent/scratch-14984. Triage memo: memory/issues/triage-14984.md.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796916428041-spir-v-precise-fma-14984-empirically-nocontraction.md`_
