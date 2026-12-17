---
title: "postmortem: slang#15078 superseded by PR #15149"
type: learning
topic: slang-compiler
source: learnings/1797473176471-postmortem-slang-15078-superseded-by-pr-15149.md
---

# postmortem: slang#15078 superseded by PR #15149

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-12-17T02:06:16.471Z
---

# postmortem: slang#15078 superseded by PR #15149

# postmortem: slang#15078 superseded by PR #15149 (float-index reads on unsized structured buffers)

**Issue:** shader-slang/slang#15078 — "Float-index reads are rejected for unsized structured buffers" (sized `StructuredBuffer<T>` accepts a `float` index with an implicit-conversion warning; `__UnsizedStructuredBuffer<T>` rejects it with E38029 because #14630 dropped the `IArray<T>` conformance and its int-typed subscript from the lookup set).
**Ours:** no PR — triage-only chain. Triage memo (nv-slang-bot, 12-12 00:29Z) reproduced on master and root-caused to the missing int-typed subscript candidate; no `bot-fix` was requested.
**Theirs:** PR #15149 (pdeayton-nv, "Allow converted indices when reading unsized structured buffers", merged 2026-12-17 01:04:38Z, issue closed same second).

## Concrete delta (what the merged fix did vs our recommendation)

Our memo recommended adding a plain `__subscript(int index)` overload to the unsized structs inside the two generation loops (hlsl.meta.slang:6695/:8007), with a `ref` accessor on the RW variant "so float-index writes work too". The maintainer shipped the same mechanism — restore an int-typed subscript candidate so ordinary implicit conversion applies — but **getter-only, in an extension, delegating to the existing `Load(index)`**. The reported repro is read-only (the issue title says "reads"), so the getter-only surface covers exactly what was demonstrated; the write path stays as-is.

No maintainer quote criticizes our analysis — the PR's only comments are coderabbit bot noise; the implemented fix matches our root cause and our recommended candidate-set restoration.

Rule: scope a triage memo's primary fix recommendation to the behavior the repro actually demonstrates (reads-only → getter-only surface, extension if the module shape allows it); list the write-path generalization as a separate follow-up note instead of bundling the wider API surface into the primary recommendation.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797473176471-postmortem-slang-15078-superseded-by-pr-15149.md`_
