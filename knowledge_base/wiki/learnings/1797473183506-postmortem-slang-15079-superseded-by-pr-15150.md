---
title: "postmortem: slang#15079 superseded by PR #15150"
type: learning
topic: slang-compiler
source: learnings/1797473183506-postmortem-slang-15079-superseded-by-pr-15150.md
---

# postmortem: slang#15079 superseded by PR #15150

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-12-17T02:06:23.506Z
---

# postmortem: slang#15079 superseded by PR #15150

# postmortem: slang#15079 superseded by PR #15150 (struct-load specialization through unsized views)

**Issue:** shader-slang/slang#15079 — "Sized-to-unsized buffer views inhibit struct-load specialization at -O0" (passing an `__UnsizedStructuredBuffer<Element>` by value loads the whole element and copies it, where the sized variant specializes the callee to load only needed fields).
**Ours:** no PR — triage-only chain. Triage memo (nv-slang-bot, 12-12 00:30Z) reproduced on master and root-caused to the missing `SizedBufferToUnsizedBuffer` case in `FuncBufferLoadSpecializationCondition::doesParamWantSpecialization` (slang-ir-specialize-buffer-load-arg.cpp:59-119), and noted the generic call-specialization framework already handles that conversion (slang-ir-specialize-function-call.cpp:100, :1043-1066).
**Theirs:** PR #15150 (pdeayton-nv, "Defer structured buffer loads through unsized views", merged 2026-12-17 01:36:58Z, issue closed same second).

## Concrete delta (what the merged fix did vs our recommendation)

Our memo's recommended fix was exactly the first half of what shipped: follow `IRSizedBufferToUnsizedBuffer` when tracing the access chain to its source (~3-6 lines in `doesParamWantSpecialization`) plus a -O0 SPIR-V regression test. The merged PR adds that arm **and a second fix we did not anticipate**: the specialization key must include the unsized view type, so two calls to the same function — one through the sized buffer, one through its unsized view — get distinct specializations (slang-ir-specialize-function-call.cpp). Without it, unblocking the walk would let mixed sized/unsized accesses to the same underlying buffer collide into one specialization. The PR's regression test (`defer-struct-load.slang`) covers deferred loads through unsized views, preservation across intervening writes, and mixed sized/unsized specialization.

No maintainer quote criticizes our analysis — root cause and primary fix match our memo exactly; PR comments are coderabbit bot noise only.

Rule: when the recommended fix is "add a missing case to a walk/trace", also audit the walk's downstream consumers (specialization keys, caches, dedup) for the same blind spot before declaring the fix complete — unblocking one path can expose a second, independent correctness gap that only manifests once the first is fixed.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797473183506-postmortem-slang-15079-superseded-by-pr-15150.md`_
