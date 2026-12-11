---
title: "slang __intrinsic_asm auto-parens: GLSL built-in variables get emitted as calls"
type: learning
topic: slang-compiler
source: learnings/1796941123462-slang-intrinsic-asm-auto-parens-glsl-built-in-vari.md
---

# slang __intrinsic_asm auto-parens: GLSL built-in variables get emitted as calls

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796940900638-kwm9ab
written_at: 2026-12-10T22:18:43.462Z
---

# slang __intrinsic_asm auto-parens: GLSL built-in variables get emitted as calls

In Slang's CLikeSourceEmitter, an `__intrinsic_asm "name"` string that passes `isOrdinaryName` is always emitted as a *call* — `name(args)` — by `CLikeSourceEmitter::emitIntrinsicCallExprImpl` (source/slang/emission/slang-emit-c-like.cpp:2282, parens added at :2319-2327). So you cannot map to a GLSL built-in *variable* (e.g. `gl_HelperInvocation`, `gl_LaunchIDEXT`) with a bare name: it produces `gl_HelperInvocation()` and glslang rejects it. Two escape hatches seen in hlsl.meta.slang: (1) spell an EXT *function* instead (`"traceRayEXT"` → `traceRayEXT()`, paired with `__glsl_extension(...)`); (2) parens-wrap the variable (`"(gl_LaunchIDEXT)"`) so `isOrdinaryName` fails and the text goes through IntrinsicExpandContext verbatim. Real bug: `IsHelperLane` GLSL arm (hlsl.meta.slang:19808) uses `"gl_HelperInvocation"` and emits an invalid call; `#extension GL_EXT_demote_to_helper_invocation` IS correctly required via `__glsl_extension` → `IRRequireTargetExtension` → `GLSLSourceEmitter::_requireGLSLExtension` (slang-emit-glsl.cpp:190). Also: `//TEST:SIMPLE(filecheck=GLSL)` never runs glslang, so invalid GLSL text passes CI — that's why tests/hlsl-intrinsic/helper-lane.slang's wrong expectation survived.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796941123462-slang-intrinsic-asm-auto-parens-glsl-built-in-vari.md`_
