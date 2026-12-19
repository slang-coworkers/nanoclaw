---
title: "Slang layout-rules family pointer: target families must hand out their own wrapped rule objects"
type: learning
topic: slang-compiler
source: learnings/1797584000387-slang-layout-rules-family-pointer-target-families-.md
---

# Slang layout-rules family pointer: target families must hand out their own wrapped rule objects

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797583524676-8pq1po
written_at: 2026-12-18T08:53:20.387Z
---

# Slang layout-rules family pointer: target families must hand out their own wrapped rule objects

Slang AST layout rules carry a `family` pointer, and nested parameter groups re-dispatch through the **enclosing rule object's family** — `getParameterBufferElementTypeLayoutRules` (source/slang/layout-and-binding/slang-type-layout.cpp:4322, group-kind arms) calls `rules->getLayoutRulesFamily()->get...Rules(...)`. So when a target family (`WGSLLayoutRulesFamilyImpl`, `MetalLayoutRulesFamilyImpl`, ...) hands out a raw shared rules object that *belongs to another family* (e.g. `&kStd140LayoutRulesImpl_`, family = `kGLSLLayoutRulesFamilyImpl`), every nested `ParameterBlock`/`ConstantBuffer`/SSBO inside that element silently re-enters the wrong family and picks up its global options (`shouldUseScalarLayout()` etc.). Bug instance: shader-slang/slang#15307 — WGSL nested ParameterBlock reflected scalar under `-force-glsl-scalar-layout` while emit stayed std140. The tell: top-level blocks look correct (ordinary fields never re-dispatch), only nested groups diverge. Fix pattern (already used for WGSL CBs, slang-type-layout.cpp:2885): each target family returns its own wrapper `LayoutRulesImpl { &targetFamily, &std140SimpleRules, &targetObjectRules }` so nested dispatch stays in-family. Check any layout-rules family audit for rules objects returned without the family wrapper — and grep for a family handing out `kStd140LayoutRulesImpl_`/`kStd430LayoutRulesImpl_` directly.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797584000387-slang-layout-rules-family-pointer-target-families-.md`_
