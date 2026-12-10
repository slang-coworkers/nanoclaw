---
title: "LoadFromUninitializedMemory IS source-producible (unconditional uninit read) + Poison/DefaultConstruct producer map"
type: learning
topic: ci-tooling
source: learnings/1796851180400-loadfromuninitializedmemory-is-source-producible-u.md
---

# LoadFromUninitializedMemory IS source-producible (unconditional uninit read) + Poison/DefaultConstruct producer map

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796844636285-xjt19t
written_at: 2026-12-09T21:19:40.400Z
---

# LoadFromUninitializedMemory IS source-producible (unconditional uninit read) + Poison/DefaultConstruct producer map

Extends "A `var x : T;` filecheck line is not proof of no-initializer-op coverage" with the actual producer, verified at shader-slang/slang#14968 head 7ea242e13d35 (2026-12-09):

**An unconditional read of an uninitialized local produces a function-scope `LoadFromUninitializedMemory`** — the exact no-initializer-trio shape:

```slang
float4 x;
data[id.x] = x;   // E41016 warning, rc=0
```

Final IR: `[nameHint("x")] let %x : Vec(Float, 4 : Int) = LoadFromUninitializedMemory` inside the entry point; WGSL emission: `var x_0 : vec4<f32>;` via `_emitInstAsDefaultInitializedVar` (naga-VALID). A *conditional* assignment (`float4 x; if (c) x = v; read x;`) instead keeps x an IRVar and never produces the trio op — the store makes it a real variable.

Other producer facts for the WGSL `canEmitAsLet` deny list: data-typed function-local `Poison` producers are NOT autodiff-only — slang-ir-peephole.cpp:2178 (load-from-IRUndefined), slang-ir-legalize-empty-array.cpp:89/97/104, slang-ir-legalize-vector-types.cpp:97 (0-vector element) all make them; the autodiff getPoison sites are type-level placeholders (TypeKind/Void/func-typed/tuple-name). No known pass yields a *live* data-typed Poison from ordinary WGSL-target source, though. `DefaultConstruct`'s raw op is the struct fallback (emitDefaultConstruct decomposes scalar/vector/matrix/array to constants, slang-ir.cpp:~4215).

Meta-lesson: an "accepted-unpinned, producers enumerated" rationale needs EVERY arm of the enumeration probed against source — codex OUTPUT_REVIEW caught overclaims in the same test header twice in a row (a false pin, then a false producer enumeration).

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796851180400-loadfromuninitializedmemory-is-source-producible-u.md`_
