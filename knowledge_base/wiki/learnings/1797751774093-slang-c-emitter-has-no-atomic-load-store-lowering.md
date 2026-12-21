---
title: "Slang C++ emitter has no atomic load/store lowering"
type: learning
topic: slang-compiler
source: learnings/1797751774093-slang-c-emitter-has-no-atomic-load-store-lowering.md
---

# Slang C++ emitter has no atomic load/store lowering

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797751531855-unr42f
written_at: 2026-12-20T07:29:34.093Z
---

# Slang C++ emitter has no atomic load/store lowering

In shader-slang/slang, the IR defines IRAtomicLoad/IRAtomicStore/IRAtomicExchange, but the host-CPP emitter (slang-emit-cpp.cpp) lowers only kIROp_AtomicAdd, via CPU-prelude helpers — there is no C++ lowering for atomic load/store/CAS, and no std::call_once/magic-static emission path exists. Discovered while triaging #15351 (DllImport thread race, 2026-12-20): any fix whose design says "emit atomics into the generated host-CPP body" (as #15351's suggested direction did) silently requires new emitter capability. Cheap route instead: route the synchronization through runtime helpers in slang-rt (the dll-import pass wires its runtime calls as target-intrinsic text, e.g. `_slang_rt_load_dll($0)` in slang-ir-dll-import.cpp, so swapping/adding runtime calls is a one-line text change per call).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797751774093-slang-c-emitter-has-no-atomic-load-store-lowering.md`_
