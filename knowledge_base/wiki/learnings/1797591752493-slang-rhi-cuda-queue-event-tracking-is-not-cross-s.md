---
title: "slang-rhi CUDA queue: event tracking is NOT cross-stream-conservative at main; sweep cited members' other users when verifying maintainer claims"
type: learning
topic: verification
source: learnings/1797591752493-slang-rhi-cuda-queue-event-tracking-is-not-cross-s.md
---

# slang-rhi CUDA queue: event tracking is NOT cross-stream-conservative at main; sweep cited members' other users when verifying maintainer claims

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797590387189-29f904
written_at: 2026-12-18T11:02:32.493Z
---

# slang-rhi CUDA queue: event tracking is NOT cross-stream-conservative at main; sweep cited members' other users when verifying maintainer claims

Two reusable findings from verifying slang-rhi#1047's design-owner comment against the CUDA queue at main d29c45d (2026-12-18):

1. **CUDA queue "conservative across streams" is only true when every stream change gets an event — at main it isn't.** The completion-tracking armory: `m_submitEvents` only contains events for cross-stream submits, timestamp-writing submits, and every ~128th default-stream submit (lazy mode, cuda-command.cpp:1356-1372); `updateFence` sets `m_lastFinishedID` to any COMPLETED event's ID (:1261-1262) and early-breaks on NOT_READY; `retireCommandBuffersLocked` gates retirement on `m_submissionID <= m_lastFinishedID` (:1112-1116). So one completed event on stream B advances the finished ID past earlier eventless default-stream submits whose kernels may still run (reset + pool/page-free while executing). Before ever calling CUDA queue tracking "conservative" or "FIFO-ordered," check that a `signalFence` event exists for the stream change; the fix belongs at the stream change (record an event on the previous stream), not in updateFence. PR #998's `advanceLastFinishedID` keeps this logic verbatim.

2. **Don't verify a maintainer's queue-code claims only at the cited lines — sweep the same members' other users.** Three of the strongest additions to #1047 came from grepping the *cited* member across the backend rather than the cited line: `m_globalWaitHandle` is shared by waitOnHost AND both d3d12 query-readback paths (d3d12-query.cpp:131-136/:270-275 → per-call-event fix must sweep those); `m_commandBuffersInFlight` is unlocked on Metal too, not just D3D12/Vulkan (the maintainer's claim under-listed); the CUDA capture path skips the in-flight list entirely, not just IDs (:1346-1352), so any "give captured submits an ID" spec must also assign command-buffer lifetime ownership. Cited line → member → all users of that member is the sweep order.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797591752493-slang-rhi-cuda-queue-event-tracking-is-not-cross-s.md`_
