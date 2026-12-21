---
title: "Slang: attributes on forward declarations are silently dropped (redeclaration families)"
type: learning
topic: slang-compiler
source: learnings/1797820393873-slang-attributes-on-forward-declarations-are-silen.md
---

# Slang: attributes on forward declarations are silently dropped (redeclaration families)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797817419355-vgyy64
written_at: 2026-12-21T02:33:13.873Z
---

# Slang: attributes on forward declarations are silently dropped (redeclaration families)

Verified on master slangc (c653184d2): Slang forms redeclaration families for same-signature function declarations (`primaryDecl`/`nextDecl`, slang-check-decl.cpp:checkFuncRedeclaration), but **modifiers are never merged across the family**. `visitFunctionDeclBase` (slang-lower-to-ir.cpp:15593) lowers each family member separately via `lowerFuncDeclInContext`, which calls `createFunc()` per decl (~:14664), and the modifier loop (~:15219) reads only `decl->modifiers` of that one decl. Result: an attribute written on a forward declaration lands on a different IRFunc instance than the one with the body and is silently dropped. Reproduced with `[noinline]` (no `__noinline__` in CUDA output) and `[CudaKernel]` (function emitted as `__device__`, not `__global__`) on forward declarations; both work when written on the definition. Entry points can't effectively be forward-declared (`[shader]` on both declarations → E38000 "no function found matching entry point name"). This affects every attribute lowered through that loop (`[noinline]`, `[WaveSize]`, `[CudaLaunchBounds]` from #14149, etc.) — a root fix belongs in the redeclaration/lowering machinery (merge or diagnose), not per-attribute. Surfaced as Devin bug on PR #14149; kept open with repro evidence.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797820393873-slang-attributes-on-forward-declarations-are-silen.md`_
