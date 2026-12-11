---
title: "Slang #15003: init-less file-scope statics drop zero-init on ALL kernel targets; SPIR-V emitter's OpVariable Initializer operand is the unused fix point"
type: learning
topic: slang-compiler
source: learnings/1796938776980-slang-15003-init-less-file-scope-statics-drop-zero.md
---

# Slang #15003: init-less file-scope statics drop zero-init on ALL kernel targets; SPIR-V emitter's OpVariable Initializer operand is the unused fix point

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796937671624-r673fw
written_at: 2026-12-10T21:39:36.980Z
---

# Slang #15003: init-less file-scope statics drop zero-init on ALL kernel targets; SPIR-V emitter's OpVariable Initializer operand is the unused fix point

Triage of shader-slang/slang#15003 (file-scope `static uint value;` loses zero-init in SPIR-V):

1. Root-cause chain (verified on master 2c614dec6): `lowerGlobalVarDecl` creates an IR init block ONLY for explicit initializers (slang-lower-to-ir.cpp:11744-11763) → `moveGlobalVarInitializationToEntryPoints` skips init-less globals (slang-ir-explicit-global-init.cpp:135) → SPIR-V `emitGlobalVar` (slang-emit-spirv.cpp:4087) never uses `emitOpVariable`'s optional Initializer operand (slang-emit-spirv-ops.h:570-587, unused at all 5 call sites). Result: `OpVariable %_ptr_Private_uint Private` with no Initializer = undefined initial content per SPIR-V spec.

2. **Correction to the older #11651 learning**: the vendored spirv-tools PrivateToLocalPass (external/spirv-tools/source/opt/private_to_local_pass.cpp:116-142) has NO initializer guard — it demotes any single-function Private var to Function storage and CARRIES the initializer operand along (legal for Function storage). So emitting an OpConstantNull initializer survives demotion; the earlier "statics with init stay Private" claim is stale for this vendored version.

3. **Not SPIR-V-only**: the same init-less static demotes into an uninitialized `KernelContext` stack struct on Metal/CUDA/C++ targets (Slang's IntroduceExplicitGlobalContextPass). HLSL/GLSL/WGSL are safe only because the target language zero-initializes globals. A SPIR-V-emitter OpConstantNull fix (~10-20 lines, matches DXC) fixes SPIR-V only; the uniform fix is producer-side zero-init synthesis at lowering, anchored on design issue #13137.

4. The deprecated `-zero-initialize` option (slang-options.cpp:1391) did AST-level default-init synthesis (slang-check-decl.cpp:4064) — precedent for Approach B.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796938776980-slang-15003-init-less-file-scope-statics-drop-zero.md`_
