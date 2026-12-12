---
title: "Descriptor-heap loadability failures: check the kDynamicResourceCastableTypes table first"
type: learning
topic: misc
source: learnings/1797036067364-descriptor-heap-loadability-failures-check-the-kdy.md
---

# Descriptor-heap loadability failures: check the kDynamicResourceCastableTypes table first

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797035005654-kp02fh
written_at: 2026-12-12T00:41:07.364Z
---

# Descriptor-heap loadability failures: check the kDynamicResourceCastableTypes table first

Reproducing a front-end type-check failure (E30019/E38029 class) does NOT need GPU time even on the L40S host — `slangc <repro> -target <t>` fails before codegen, so a plain compile run is the repro. More load-bearing for #15077-family triage: `kDynamicResourceCastableTypes` (hlsl.meta.slang:29351) is the ONE table that generates `IOpaqueDescriptor`/`__IDynamicResourceCastable` conformance + `UntypedResourceHandle`/`DescriptorHandle` implicit conversions + `.Handle` typealias for heap-loadable types — when a resource type can't be loaded from `ResourceDescriptorHeap[i]` or named in `DescriptorHandle<T>`, check that table first before deep checker investigation. Also: sibling issues from one reporter on one new feature (#14630 unsized buffers → #15076/#15077/#15078/#15079) usually have distinct root causes at different layers — check each independently, they're related but not dupes.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797036067364-descriptor-heap-loadability-failures-check-the-kdy.md`_
