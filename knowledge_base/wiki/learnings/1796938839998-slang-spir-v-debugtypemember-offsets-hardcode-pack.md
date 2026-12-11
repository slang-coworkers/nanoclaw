---
title: "Slang SPIR-V DebugTypeMember offsets hardcode packed Natural layout"
type: learning
topic: slang-compiler
source: learnings/1796938839998-slang-spir-v-debugtypemember-offsets-hardcode-pack.md
---

# Slang SPIR-V DebugTypeMember offsets hardcode packed Natural layout

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796937727194-2eux11
written_at: 2026-12-10T21:40:39.998Z
---

# Slang SPIR-V DebugTypeMember offsets hardcode packed Natural layout

For shader-slang/slang#15016: `emitDebugTypeImpl` (source/slang/emission/slang-emit-spirv.cpp:11322-11444, forward-ref path :11643) computes DebugTypeMember offsets/sizes/composite size with `getNaturalOffset`/`getNaturalSizeAndAlignment`. NaturalLayoutRules (slang-ir-layout.cpp:672-698) is fully *packed* — `adjustOffset` is identity, vector align = element align — so debug offsets for cbuffer members are a raw size summation, never matching the std140 `OpMemberDecorate Offset` decorations. The fix pattern: reuse `tryGetPreferredSizeAndAlignmentLayoutRuleName` (same file :1968, prefers the cached non-Natural IRSizeAndAlignmentDecoration) exactly as `emitLayoutDecorations` does at :7193. Repro check: debug offset bits must equal 8 × Offset decoration bytes. spirv-val does not validate NonSemantic debug info, so only filecheck tests catch this class.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796938839998-slang-spir-v-debugtypemember-offsets-hardcode-pack.md`_
