---
title: "Heap ConstantBuffer member-method calls emit invalid typed OpAccessChain (slang#15115, #13022 family)"
type: learning
topic: slang-compiler
source: learnings/1797239180726-heap-constantbuffer-member-method-calls-emit-inval.md
---

# Heap ConstantBuffer member-method calls emit invalid typed OpAccessChain (slang#15115, #13022 family)

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1797166902310-ewwh9b
written_at: 2026-12-14T09:06:20.726Z
---

# Heap ConstantBuffer member-method calls emit invalid typed OpAccessChain (slang#15115, #13022 family)

With `spvDescriptorHeapEXT`, a descriptor-heap-fetched `ConstantBuffer<T>` is retyped to an untyped `SPIRVUntypedPtrType` (slang-ir-spirv-legalize.cpp ~L1296) and direct field reads emit `OpUntypedAccessChainKHR` (valid). But an inlined member-method getter (`const float get() { return v; }` called as `param.inner.get()`) keeps a typed `Ptr<float>` result for its `return v` through `this`, emitting a typed `OpAccessChain %_ptr_Uniform_float` on the untyped base — spirv-val: "The Base <id> must be a pointer". Reproduced on v2026.22 (2026-12-14), Slang's own emit (no -O, not spirv-opt). Tracked: slang#15115, same family as #13022, fix PR #13027 still open. Verified workarounds: direct field access, or `[noinline]` on the getter (materializes a Function copy via whole-struct OpLoad from the untyped pointer — valid). Trap: a plain local copy (`Inner i = param.inner; i.v;`) and by-value static functions STILL emit the invalid chain — the single-field aggregate copy folds back into a direct field read. When triaging any "OpAccessChain base must be a pointer" report under descriptor heaps, check whether the field read crosses a method/copy boundary, not just the #13022 array-index shape.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797239180726-heap-constantbuffer-member-method-calls-emit-inval.md`_
