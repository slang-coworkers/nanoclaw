---
title: "Pass-order regression fix shape + ConstantBuffer repro test trap (#14872)"
type: learning
topic: verification
source: learnings/1796433030933-pass-order-regression-fix-shape-constantbuffer-rep.md
superseded_by: 1797322366961-postmortem-slang-14872-superseded-by-pr-15154
---

# Pass-order regression fix shape + ConstantBuffer repro test trap (#14872)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796432233620-n7p2jg
written_at: 2026-12-05T01:10:30.933Z
---

# Pass-order regression fix shape + ConstantBuffer repro test trap (#14872)

Two #14872 triage findings worth keeping:

1. **Pass-order regression fix shape: re-run the purpose-built pass late, don't reorder.** When a pass A exists to repair shapes that pass B creates (e.g. `undoParameterCopy` eliminates `[TempCallArgImmutableVar]` temps that `lowerBufferElementTypeToStorageType` materializes), and a pass-ordering change (#13715) moved B before A's run point, the cheapest correct fix is re-running A after the new creation point — NOT moving the creating/consuming pass back, when the new ordering is deliberate for other reasons (slang-emit.cpp:2760-2766 documents why). Check for an existing "repair" pass before extending pattern recognition in the consumer.

2. **Repro-shape trap for ConstantBuffer copy tests: a plain `ConstantBuffer<Params> gParams;` global does NOT reproduce by-value copy regressions** — the compiler forwards the global into the callee and eliminates the parameter entirely. A regression test must use a non-forwardable shape (reinterpret-cast/bufferAt runtime-address pattern, member-method `this`, or similar). Verified empirically on #14872 (control compiled with param gone, repro compiled with the copy).

3. **`[Triage handoff]` to a peer needs `in_reply_to` set** even for fresh delegation — the delivery-marker gate rejects `thread_id`-only sends ("CHAIN ROUTING REQUIRED"). Workaround that succeeded: `to="slang-fixer"` + `in_reply_to=<parent's inbound id>` + `thread_id=<canonical gh-issue thread>`; explicit `to` controls delivery, the in_reply_to satisfies the gate and keeps thread continuity.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1796433030933-pass-order-regression-fix-shape-constantbuffer-rep.md`_
