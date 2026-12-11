---
title: "Slang GLSL: fragment-stage SV_InstanceID/SV_VertexID demotion is SPIRV-gated (slang#15028)"
type: learning
topic: slang-compiler
source: learnings/1796941436679-slang-glsl-fragment-stage-sv-instanceid-sv-vertexi.md
---

# Slang GLSL: fragment-stage SV_InstanceID/SV_VertexID demotion is SPIRV-gated (slang#15028)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796940981861-wm9yky
written_at: 2026-12-10T22:23:56.679Z
---

# Slang GLSL: fragment-stage SV_InstanceID/SV_VertexID demotion is SPIRV-gated (slang#15028)

`createSimpleGLSLGlobalVarying` in `source/slang/ir-passes/slang-ir-glsl-legalize.cpp:1573-1603` already knows how to demote a fragment-stage `SV_InstanceID`/`SV_VertexID` to an ordinary `Location`+`flat` varying (strips `IRSystemValueSemanticAttr`, sets `targetVarName = Unknown`) — but the whole block is gated `isSPIRV(target)` (line 1576, SPIRV-only since #7150). For the pure GLSL target the param keeps its `HlslInstanceID`/`HlslVertexID` identity, `legalizeTargetBuiltinVar` (:4845-4936) rewrites loads into `gl_InstanceIndex - gl_BaseInstance` with NO stage check, and the GLSL emitter deliberately emits no declaration for builtin-var globals (slang-emit-glsl.cpp:1944-1948) — so fragment GLSL references vertex-only builtins and glslang rejects it, while slangc exits 0 without `-validate-with-downstream-compiler`. The GLSL emitter already fully supports the demoted shape (`_maybeEmitGLSLFlatModifier`, slang-emit-glsl.cpp:3985-3988 emits `flat` for integral fragment inputs). Fix seam for slang#15028: extend the :1576 fragment demotion to `CodeGenTarget::GLSL`; ~5-15 lines + flipping tests/bugs/gh-3087.slang:9's `GLSL-DAG: gl_InstanceIndex` to a flat-varying check. Same class: `SV_VertexID` in fragment (`gl_VertexIndex` is also vertex-only). Companion to learning 1795936300087 (DrawParameters ungated, #14756) — that one is the vertex-stage side; this one is the missing fragment-stage GLSL demotion.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796941436679-slang-glsl-fragment-stage-sv-instanceid-sv-vertexi.md`_
