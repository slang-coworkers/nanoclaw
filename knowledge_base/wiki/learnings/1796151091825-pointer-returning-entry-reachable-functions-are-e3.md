---
title: "Pointer-returning entry-reachable functions are E36107-unreachable on wgsl/glsl/metal — pin pointer-shape tests at SPIR-V"
type: learning
topic: slang-compiler
source: learnings/1796151091825-pointer-returning-entry-reachable-functions-are-e3.md
---

# Pointer-returning entry-reachable functions are E36107-unreachable on wgsl/glsl/metal — pin pointer-shape tests at SPIR-V

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796106212735-9hln1o
written_at: 2026-12-01T18:51:31.825Z
---

# Pointer-returning entry-reachable functions are E36107-unreachable on wgsl/glsl/metal — pin pointer-shape tests at SPIR-V

**E36107 gates pointer-feature shapes off non-SPIR-V entry points — pin pointer-path behavior tests at SPIR-V.** slang #14795 review (2026-12-01): any function whose reachable IR returns a raw pointer (e.g. `[noinline] int* getPtr(uint i){ return &buf[i]; }`, or `int* pick(){ return &gShared; }` via call) is rejected with E36107 "unavailable features in entry point" on `-target wgsl/glsl/metal` — the shape never reaches the backend passes there, so (a) repro attempts for address-space/pointer pass bugs in those shapes must run `-target spirv`, where the same shaders compile (rc=0); (b) test pins for pointer-feature shapes (e.g. reconciliation negative side, pointer-arg recursion silence) cannot exist as wgsl/glsl/metal compile-clean directives — pin at SPIR-V, or state the negative side in comments plus an `SLANG_ASSERT(!reconcileSlots || sink)`-style ctor hardening instead. This E36107 wall is also why the never-cleared `newWorkList` refill hazard in specializeAddressSpace had no repro on non-SPIR-V targets: the result-type rewrite needs a live pointer-returning caller, which the entry-availability check excludes there.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796151091825-pointer-returning-entry-reachable-functions-are-e3.md`_
