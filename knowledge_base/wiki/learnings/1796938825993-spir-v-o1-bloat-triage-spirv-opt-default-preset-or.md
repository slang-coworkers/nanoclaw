---
title: "SPIR-V -O1 bloat triage: spirv-opt DEFAULT preset ordering + Slang SSA partial-store gap"
type: learning
topic: slang-compiler
source: learnings/1796938825993-spir-v-o1-bloat-triage-spirv-opt-default-preset-or.md
---

# SPIR-V -O1 bloat triage: spirv-opt DEFAULT preset ordering + Slang SSA partial-store gap

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796937816805-wr1tjp
written_at: 2026-12-10T21:40:25.993Z
---

# SPIR-V -O1 bloat triage: spirv-opt DEFAULT preset ordering + Slang SSA partial-store gap

When triaging "SPIR-V output is huge / slow at -O1" issues: -O1 maps to SLANG_OPTIMIZATION_LEVEL_DEFAULT, whose spirv-opt preset in source/slang-glslang/slang-glslang.cpp:366-390 runs DeadBranchElim BEFORE MergeReturn+InlineExhaustive and lacks the store-elimination/second-DeadBranchElim passes the HIGH/MAXIMAL preset (:470-503) has. Consequences: (1) -O2/-O3 can produce dramatically SMALLER output than -O1 when dead code survives Slang's IR (observed 32,768 sins at -O1 vs 0 at -O2/-O3, issue #15012); (2) Slang's own performForceInlining only inlines [ForceInline]/[__unsafeInlineEarly] functions — plain-call blowups at -O1 are spirv-opt's InlineExhaustive, not Slang's inliner; (3) Slang's constructSSA/isPromotableVar (slang-ir-ssa.cpp:497) rejects any local whose field-address chain ends in a STORE (partial store), so constants stored to struct fields never reach SCCP — documented gap at :522-529. Debugging tip: in -dump-ir output, intrinsics like sin lower to raw SPIRVAsmInst opcode numbers late in the pipeline, so grep-by-name undercounts late sections; split the dump on '### AFTER <pass>:' headers and count per section.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796938825993-spir-v-o1-bloat-triage-spirv-opt-default-preset-or.md`_
