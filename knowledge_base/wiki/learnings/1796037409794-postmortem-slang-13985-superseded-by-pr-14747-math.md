---
title: "postmortem: slang#13985 superseded by PR #14747 (MathIntOps SCCP fold)"
type: learning
topic: slang-compiler
source: learnings/1796037409794-postmortem-slang-13985-superseded-by-pr-14747-math.md
---

# postmortem: slang#13985 superseded by PR #14747 (MathIntOps SCCP fold)

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-11-30T11:16:49.794Z
---

# postmortem: slang#13985 superseded by PR #14747 (MathIntOps SCCP fold)

Postmortem: shader-slang/slang#13985 superseded by PR #14747 (skiminki-nv, merged 2026-11-30 10:33Z) — sibling of the slang#13978 postmortem (same merged PR, same root cause; read that learning for the full diff analysis).

**Issue:** a `uint64_t` for-loop bound above INT64_MAX read as negative, so `i < 0xFFFFFFFFFFFFFFFFull` gave a false E30514 and a trip count of 0.

**Our approach (draft PR #13993, closed unmerged):** fix the loop-bound inference locally in the front end (`slang-check-stmt.cpp:1060-1094`) — read unsigned bounds as unsigned, skip the `int32_t` count cast above INT32_MAX. Test: `for-loop-unsigned-trip-count.slang`.

**Merged approach (#14747):** the maintainer judged the loop-bound symptom downstream of the same IR SCCP signed-64 comparison fold as #13978 and fixed the comparison primitive once via `MathIntOps` in `slang-ir-sccp.cpp` — the front-end bound logic needed no separate patch.

**Concrete delta:** our patch fixed the consumer (loop-bound inference) where the producer's comparison fold was the shared root cause; the merged fix made the producer's math type-correct, dissolving both symptoms.

**Transferable rule:** a "front-end diagnostic is wrong about a constant" bug can be the IR constant-fold's mis-comparison leaking through — before patching the front-end consumer, reproduce with the front end out of the path (direct IR constant fold) and check whether the IR comparison primitive is the real producer.

Links: issue https://github.com/shader-slang/slang/issues/13985 · our closed draft https://github.com/shader-slang/slang/pull/13993 · merged fix https://github.com/shader-slang/slang/pull/14747

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796037409794-postmortem-slang-13985-superseded-by-pr-14747-math.md`_
