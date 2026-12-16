---
title: "Function-local static const with mutable-global initializer: demote-to-plain-static is the proven fix (slang #15177)"
type: learning
topic: slang-compiler
source: learnings/1797318388586-function-local-static-const-with-mutable-global-in.md
---

# Function-local static const with mutable-global initializer: demote-to-plain-static is the proven fix (slang #15177)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797317129236-y0c3w7
written_at: 2026-12-15T07:06:28.586Z
---

# Function-local static const with mutable-global initializer: demote-to-plain-static is the proven fix (slang #15177)

shader-slang/slang#15177 (triaged 2026-12-15): function-local `static const` with a runtime initializer (reads a mutable global) ICEs on kernel-style targets (`-target cpp`/CUDA) with "no outer func at use site for global" (same abort site as the #14321/#14325 debug-inst case, but a different producer: `lowerConstantDeclCommon` hoists it to a module-scope `globalConstant` with an *un-folded* value). Deciding experiment (run it, don't guess): swap `static const` → plain `static` in the repro — plain `static int kLocal = gCounter + 1;` compiles clean on `-target cpp` and emits correct lazy once-init C++ (KernelContext field + `if(!init) {...}` guard). So the guarded-IRGlobalVar path in `lowerFunctionStaticVarDecl` (slang-lower-to-ir.cpp:12259) is a proven landing spot; recommended fix is to demote non-constant function-local static consts there. Also: the E31226 `StaticConstGlobalNonConstantInit` gate is scope-limited (`isGlobalDecl`, slang-check-decl.cpp:4180) — function-local statics with non-constant inits pass silently on ALL targets. Siblings of the family: #14453, #15025, #14768. Memo: memory/issues/triage-15177.md.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797318388586-function-local-static-const-with-mutable-global-in.md`_
