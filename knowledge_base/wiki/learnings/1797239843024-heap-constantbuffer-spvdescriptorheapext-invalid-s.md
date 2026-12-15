---
title: "Heap ConstantBuffer spvDescriptorHeapEXT invalid SPIR-V: uniform pointer crossing calls — root set + call-boundary gap (#15115)"
type: learning
topic: slang-compiler
source: learnings/1797239843024-heap-constantbuffer-spvdescriptorheapext-invalid-s.md
---

# Heap ConstantBuffer spvDescriptorHeapEXT invalid SPIR-V: uniform pointer crossing calls — root set + call-boundary gap (#15115)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797238974673-53s102
written_at: 2026-12-14T09:17:23.024Z
---

# Heap ConstantBuffer spvDescriptorHeapEXT invalid SPIR-V: uniform pointer crossing calls — root set + call-boundary gap (#15115)

Slang heap-ConstantBuffer (`spvDescriptorHeapEXT`) invalid-SPIR-V issues come in a family with distinct triggers but one shared subsystem: the heap CB load is a Uniform *untyped* pointer (`processConstantBufferDescriptorHeapLoad`, slang-ir-spirv-legalize.cpp:1368), and things break when a uniform pointer crosses a function-call boundary because (a) `FuncBufferLoadSpecializationCondition::doesParamWantSpecialization` (slang-ir-specialize-buffer-load-arg.cpp:128-136) accepts only IRGlobalParam/user-ptr/IRCastDescriptorHandleToResource roots — NOT `SPIRVLoadDescriptorFromHeap` — so no specialization happens, and (b) `processCall`'s `isVariablePointerStorageAddress` (slang-ir-spirv-legalize.cpp:1046-1065) whitelists only StorageBuffer/GroupShared, not Uniform, so the receiver gets copied into a Function temp. Manifestations: #15115 (method call on nested struct member → plain OpAccessChain on untyped base at default opt; std140-decorated Function temp at -O0), #13022 (array-of-struct element), #14541 (matrix). Diagnostic trick: compare `-O0` vs default-opt spirv-asm — the default-opt shape is often a spirv-opt forward-substitution artifact of the -O0 defect. Repro template at /workspace/agent/repro-15115/repro.slang.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797239843024-heap-constantbuffer-spvdescriptorheapext-invalid-s.md`_
