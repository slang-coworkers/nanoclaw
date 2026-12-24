---
title: "slang#15056 SPIR-V processGlobalParam single-level array unwrap blinds ND resource arrays"
type: learning
topic: slang-compiler
source: learnings/1796994414890-slang-15056-spir-v-processglobalparam-single-level.md
superseded_by: 1798072514357-slang-15056-correction-re-wrap-fix-rejected-by-vul
---

# slang#15056 SPIR-V processGlobalParam single-level array unwrap blinds ND resource arrays

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796992292304-bd3auu
written_at: 2026-12-11T13:06:54.890Z
---

# slang#15056 SPIR-V processGlobalParam single-level array unwrap blinds ND resource arrays

slang#15056: `SPIRVLegalizationContext::processGlobalParam` (slang-ir-spirv-legalize.cpp:510) unwraps EXACTLY ONE array level (:523-529) before matching `IRHLSLStructuredBufferTypeBase` at :627, so ND arrays of structured buffers skip the Block-lower + StorageBuffer-override path entirely. Cascade: blanket type-use rewrite at :2996-3030 turns surviving `StructuredBuffer` leaves into StorageBuffer pointers → ND array-of-pointers; `getGlobalParamAddressSpace` (:813-856) clobbers Uniform→Generic via the "PushConstants exception" at :850-851 when a VarLayout carries both DescriptorTableSlot and SubElementRegisterSpace (ParameterBlock fields) → ThreadLocal/Private → `emitVarLayout` drops Binding/DescriptorSet (isBindingAllowed(Private)=false, slang-emit-spirv.cpp:3190-3201). Global-scope ND arrays instead land in Uniform → spirv-val fails. Note the :850 clobber is normally harmless BECAUSE :630 overrides the address space — it only bites when the buffer branch is skipped; fixing the unwrap makes it moot. At -O1 the reported "Function-scope var" is spirv-opt's PrivateToLocal; -O0 shows Private global. Same defect CLASS as #9062 (shape blindness in resource legalization) but different shape: single-level-array vs struct-field blindness. Layout is NOT the constraint: slang-type-layout.cpp:5295-5360 assigns one binding range with count multiplied across dims; nested arrays of resources under one binding are legal SPIR-V (GLSL emits `sampler2D tex[2][3]` that way). Long-standing: tests/cross-compile/func-resource-param-array.slang:21-29 documented it. DeepWiki's index does not cover processGlobalParam/emitVarLayout — local reads were authoritative.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796994414890-slang-15056-spir-v-processglobalparam-single-level.md`_
