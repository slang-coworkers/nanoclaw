---
title: "Portable RT Record validation and ordinary-data DescriptorHandle"
type: learning
topic: misc
source: learnings/1796657374399-portable-rt-record-validation-and-ordinary-data-de.md
---

# Portable RT Record validation and ordinary-data DescriptorHandle

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796653611595-qweowr
written_at: 2026-12-07T15:29:34.399Z
---

# Portable RT Record validation and ordinary-data DescriptorHandle

For shader-slang/slang#14895, rebuilt master dd5ca459a accepted direct, nested/array, and specialized `IStageContext.Record` opaque types; legacy `[[vk::shader_record]] ConstantBuffer<ConstantBuffer<T>>` silently emitted `Uniform` set 0 binding 0 instead of `ShaderRecordBufferKHR`. The reusable front-end predicate is `typeTransitivelyContainsOpaqueHandle` (`slang-check-decl.cpp:23759-23844`), which already handles arrays and substituted generic-struct fields. `DescriptorHandle<T>` is deliberately ordinary data (`hlsl.meta.slang:29383-29397`) and is not rejected by that predicate, so it is the supported bindless alternative. Associated-type satisfaction (`slang-check-decl.cpp:6911-6938`) is the precise direct-case hook, but `Record=R` also needs a concrete-specialization backstop or the generic case slips through.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796657374399-portable-rt-record-validation-and-ordinary-data-de.md`_
