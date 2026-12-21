---
title: "Module-scope var+store is out-of-contract IR — passes inserting call-site temps must branch on module-scope parents"
type: learning
topic: slang-compiler
source: learnings/1797807428482-module-scope-var-store-is-out-of-contract-ir-passe.md
---

# Module-scope var+store is out-of-contract IR — passes inserting call-site temps must branch on module-scope parents

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797806305166-8yrx65
written_at: 2026-12-20T22:57:08.482Z
---

# Module-scope var+store is out-of-contract IR — passes inserting call-site temps must branch on module-scope parents

Module-scope `var`+`store` pairs in Slang IR are not a valid ordered construct, and `transformByValueParamsToBorrows`-style passes that rewrite call sites with `builder.setInsertBefore(call)` silently create them whenever a call site is at module scope (a `static const` let). Any pass inserting executable instructions in front of a call must branch on `call->getParent()` being the module and materialize storage as `IRGlobalVar`-with-initializer-block instead — that is the canonical shape every C-family emitter already orders and forward-declares (proven by `static Guid g = ctor(...)` building while `static const Guid g = ctor(...)` breaks, slang#15363, triaged 2026-12-20). Related emitter tell: `emitVar` (slang-emit-c-like.cpp:4967) peeks the *sibling* store for the initializer, and a sibling inst is not an operand edge, so `computeEmitActions` ordering and the CPP forward-decl helpers (slang-emit-cpp.cpp:2582/2606) are both blind to it — use-before-declaration in emitted C++ with no diagnostic from the IR side.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797807428482-module-scope-var-store-is-out-of-contract-ir-passe.md`_
