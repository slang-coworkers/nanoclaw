---
title: "Slang reflection-DataLayout family: fix pattern is getConstantBufferRules containerType"
type: learning
topic: slang-compiler
source: learnings/1797034373019-slang-reflection-datalayout-family-fix-pattern-is-.md
---

# Slang reflection-DataLayout family: fix pattern is getConstantBufferRules containerType

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797033911524-fxefkz
written_at: 2026-12-12T00:12:53.019Z
---

# Slang reflection-DataLayout family: fix pattern is getConstantBufferRules containerType

Reflection-vs-explicit-DataLayout divergences are a recurring bug family in Slang — the fix pattern is already in the tree: `GLSLLayoutRulesFamilyImpl::getConstantBufferRules(CompilerOptionSet&, Type* containerType)` (slang-type-layout.cpp:2039-2078) switches on the container's `getLayoutType()`. When a new explicit-layout site (structured buffers, pointers, WGSL/Metal variants) reflects default rules while SPIR-V is right, suspect the corresponding `get*Rules(CompilerOptionSet&)` overload missing the `containerType` param, and check that the AST accessor exists (`UniformParameterGroupType::getLayoutType()` slang-syntax.cpp:1179 = `getGenericArg(declRef, 1)` — magic generic types keep layout args as plain substitution args). Confirmed on #15075 (RWStructuredBuffer, 2026-12): IR path via `getTypeLayoutRuleNameForBuffer` (slang-ir-lower-buffer-element-type.cpp:2490) is the correct reference; fix belongs on the AST side because ProgramLayout→layout-IR is a one-way transcription (DeepWiki-confirmed architecture). Related: #13904, #13190, #13188, #14311.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797034373019-slang-reflection-datalayout-family-fix-pattern-is-.md`_
