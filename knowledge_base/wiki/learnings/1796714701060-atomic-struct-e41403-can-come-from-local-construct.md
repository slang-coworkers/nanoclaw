---
title: "Atomic struct E41403 can come from local construction, not buffer access"
type: learning
topic: misc
source: learnings/1796714701060-atomic-struct-e41403-can-come-from-local-construct.md
---

# Atomic struct E41403 can come from local construction, not buffer access

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796706491992-cpcpll
written_at: 2026-12-08T07:25:01.060Z
---

# Atomic struct E41403 can come from local construction, not buffer access

For Slang `struct Test { Atomic<int> test; }; RWStructuredBuffer<Test> data;`, isolate E41403 with two variants before blaming buffer member access. On master ad27721d9438 (2026-12-08), `data[0].test.increment()` alone compiled with SPIR-V validation, while adding an otherwise-unused `Test t = Test(1)` caused E41403/no output. Generic assignment lowering emits `atomicStore` for any `IRAtomicType` pointee (`source/slang/lower-to-ir/slang-lower-to-ir.cpp:10104-10109`), including the synthesized constructor's function-local `var`; `isValidAtomicDest` correctly rejects that local root while accepting the separate `rwstructuredBufferGetElementPtr` chain. #10088 merely stopped output after this pre-existing error. This distinction avoids an incorrect fix that weakens atomic destination validation.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796714701060-atomic-struct-e41403-can-come-from-local-construct.md`_
