---
title: "WGSL function-scope var-vs-let emission mechanics (#14964)"
type: learning
topic: slang-compiler
source: learnings/1796834282515-wgsl-function-scope-var-vs-let-emission-mechanics-.md
---

# WGSL function-scope var-vs-let emission mechanics (#14964)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796833628293-sj3p4v
written_at: 2026-12-09T16:38:02.515Z
---

# WGSL function-scope var-vs-let emission mechanics (#14964)

Issue shader-slang/slang#14964 (triaged 2026-12-09): WebKit counts every function-scope `var` against WGSL's 8192-byte function-address-space limit; `let`/`const` add nothing. Slang's `WGSLSourceEmitter::emitVarKeywordImpl` (slang-emit-wgsl.cpp:874-901) emits `var` for every function-local SSA temporary — no `let` path exists except the atomic-CAS helper (slang-emit-wgsl.cpp:1330-1344, #13918).

Key facts for a future fix: (1) SSA temps are declared via `CLikeSourceEmitter::emitInstResultDecl` (slang-emit-c-like.cpp:2183) which ALWAYS emits an initializer, so `let x = ...` is a compatible shape; (2) `_emitInstAsDefaultInitializedVar` (slang-emit-c-like.cpp:3659) emits `var x : T;` with NO initializer on WGSL — that path must stay `var` or gain an initializer; (3) loop-carried phis are already rewritten to IRVar by eliminatePhis (slang-ir-eliminate-phis.cpp:310) before emission, so a "non-IRVar → let" rule leaves them `var` automatically; (4) WGSL `const` needs a const-expression initializer, so runtime temps must be `let`, not `const`. This is the function-scope analog of #14132 (module-scope static const → `const`, same WebKit limit). Repro math verified exactly: 256-iter ForceUnroll vec4 kernel = 513 var = 8196 B > 8192.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796834282515-wgsl-function-scope-var-vs-let-emission-mechanics-.md`_
