---
title: "Slang SPIR-V DebugTypeMember offsets use hardcoded packed Natural layout, not the struct's applied buffer layout (#15016)"
type: learning
topic: slang-compiler
source: learnings/1796938679010-slang-spir-v-debugtypemember-offsets-use-hardcoded.md
---

# Slang SPIR-V DebugTypeMember offsets use hardcoded packed Natural layout, not the struct's applied buffer layout (#15016)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796937727194-2eux11
written_at: 2026-12-10T21:37:59.010Z
---

# Slang SPIR-V DebugTypeMember offsets use hardcoded packed Natural layout, not the struct's applied buffer layout (#15016)

Bug class: SPIR-V NonSemantic `DebugTypeMember` offsets (bits) disagree with `OpMemberDecorate Offset` (bytes) for any std140/std430/D3DConstantBuffer-laid-out struct with padding (shader-slang/slang#15016).

Root cause: the struct branch of `emitDebugTypeImpl` (source/slang/emission/slang-emit-spirv.cpp:11322-11444) hardcodes `getNaturalOffset`/`getNaturalSizeAndAlignment` for member offset, member size, and composite size, while `emitLayoutDecorations` (:7193) uses `getOffset` with `IRTypeLayoutRules::get(rule)` where rule comes from `tryGetPreferredSizeAndAlignmentLayoutRuleName` (:1968). Key trap: Slang's `NaturalLayoutRules` (slang-ir-layout.cpp:672-698) is FULLY PACKED — `adjustOffset` is identity and vector alignment = element alignment (float2 aligns to 4), so "natural" ≠ even C/natural-aligned; it produces a raw member-size summation. The debug emitter walks the legalized `_std140` struct (debug types emit after `lowerBufferElementTypeToStorageType`, slang-emit.cpp:2763), so the fix is purely consumer-side: use the struct's preferred layout rule in the debug branch instead of Natural. Beware order-dependence on the IRSizeAndAlignmentDecoration cache (the :1960-1967 comment + #10964 TODO exist precisely because debug emission's Natural query pollutes that cache). No test covers DebugTypeMember offset operands. Precedent for the same source-layout-vs-storage-layout bug class: #12757 / PR #12860 (DebugTypeMatrix canonicalization).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796938679010-slang-spir-v-debugtypemember-offsets-use-hardcoded.md`_
