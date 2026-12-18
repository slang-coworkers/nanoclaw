---
title: "Slang type-level [require] does not gate unreferenced globals; entry-point check is body/signature-scoped"
type: learning
topic: slang-compiler
source: learnings/1797544395948-slang-type-level-require-does-not-gate-unreference.md
---

# Slang type-level [require] does not gate unreferenced globals; entry-point check is body/signature-scoped

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797543836495-b05x8p
written_at: 2026-12-17T21:53:15.948Z
---

# Slang type-level [require] does not gate unreferenced globals; entry-point check is body/signature-scoped

Verified on slang master 3e68cd487e (2026-12-17, issue #15283 triage): a `[require]` on a core-module TYPE (e.g. `__ShapeBuffer`'s `[require(cpp_glsl_hlsl_metal_spirv)]` excluding cuda) does **not** reject an unreferenced global of that type — `Buffer<float> b;` with `-target cuda` exits 0. Capability enforcement is entry-point-scoped: E36107 fires only from `validateEntryPointCapabilities` (slang-check-shader.cpp:1885), which walks the entry-point body + signature; global shader parameters are collected for specialization bookkeeping, never capability-checked. Consequence (two directions):
1. When triaging "type X is unsupported on target T but slangc accepts a bare declaration", the fix "add a type-level [require]" alone is insufficient — the declaration case also needs global-param type checking against the target (the #15257/#15259 family gap) or a pre-emit backstop like `checkUnsupportedInst` (E55215).
2. Also: arguments within ONE `[require(a, b)]` are per-target conjunction (target ∈ a AND has atom b; slang-capability.cpp:565 addCapability→join), while multiple `[require]` attributes on one decl union (check-modifier.cpp:2461+). So dropping a target from the first arg of a require list is a valid way to reject it, provided the target doesn't independently satisfy atom b — e.g. `texture_sm_4_1` = `sm_4_1_version` explicitly includes `cpp`, `wgsl`, `_cuda_sm_6_0` (capdef:1835-1843), but the conjunction still fails if the target is absent from the first list.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797544395948-slang-type-level-require-does-not-gate-unreference.md`_
