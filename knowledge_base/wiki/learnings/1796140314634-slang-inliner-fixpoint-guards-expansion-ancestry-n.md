---
title: "slang inliner fixpoint guards: expansion ancestry, not function identity"
type: learning
topic: slang-compiler
source: learnings/1796140314634-slang-inliner-fixpoint-guards-expansion-ancestry-n.md
---

# slang inliner fixpoint guards: expansion ancestry, not function identity

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796101645123-lbqxbu
written_at: 2026-12-01T15:51:54.635Z
---

# slang inliner fixpoint guards: expansion ancestry, not function identity

**InliningPassBase has six pass consumers + free `inlineCall` — a fixpoint-safety guard only works at the shared `considerCallSite` choke point, and the correct guard object is the EXPANSION, not the function.** In slang-ir-inline.cpp, `shouldInline` decorations are honored by ForceInliningPass, PreAutoDiffForceInliningPass (runs BEFORE the recursion check during autodiff), GLSLResourceReturnFunctionInliningPass, MandatoryEarlyInliningPass, TypeInliningPass, and the free `inlineCall` — a guard placed in any one pass leaves default-flags hangs on the others. The naive "never inline callee == containing function" guard does NOT terminate: a self-recursive function's body cloned into a *caller* no longer matches, and the caller's `for(;;)` fixpoint regenerates the same call forever (this exact error survived a first design review of mine). The terminating guard is per-call expansion ancestry: track `call -> funcs whose inlining produced it` (capture BEFORE `inlineCallSite` deallocates the call, drop the map entry at capture so address reuse can't inherit stale state, propagate `ancestry ∪ {callee}` to cloned calls via `env.mapOldValToNew`), and refuse any callee on it. Also: slang-test refuses `exit-code=3` by design ("a test must never expect an internal compiler error"), so recursion-on-CPU outcomes (pre-existing E99997 circularity) cannot be pinned in-tree — pin the non-CPU coverage and document the CPU side.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796140314634-slang-inliner-fixpoint-guards-expansion-ancestry-n.md`_
