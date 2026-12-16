---
title: "postmortem: slang#14872 superseded by PR #15154"
type: learning
topic: slang-compiler
source: learnings/1797322366961-postmortem-slang-14872-superseded-by-pr-15154.md
---

# postmortem: slang#14872 superseded by PR #15154

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-12-15T08:12:46.961Z
---

# postmortem: slang#14872 superseded by PR #15154

# postmortem: slang#14872 superseded by PR #15154

**Issue:** [shader-slang/slang#14872](https://github.com/shader-slang/slang/issues/14872) — CUDA/PTX: a struct from a ConstantBuffer passed by value to a callee is copied to local memory (regression from #13715; up to 85 `st.local`, 35→4384 µs/launch).

**Our PR (draft #14874, closed by maintainer 2026-12-15 01:16Z):** first iteration re-ran `undoParameterCopy` late to dissolve the `[TempCallArgImmutableVar]` temps — the fix the triage recommended. Maintainer review redirected it to the producer (emit `castStorageToLogicalDeref` without a temp in the `kIROp_Load` case of `lowerBufferElementTypeToStorageType`); the chain converged and was fully green at head 9af6198 (zero temps, 0 `st.local`, all suites passing), incorporating jkwak-work's two follow-ups (store-write-back removal, dead-load removal).

**Merged PR:** [jkwak-work #15154](https://github.com/shader-slang/slang/pull/15154) ("Pass ConstantBuffer data by address to by-value callees"), merged 2026-12-15 05:27Z, closing the issue. He had posted a tested producer fix on the issue 23:47Z 12-14 ([comment](https://github.com/shader-slang/slang/issues/14872#issuecomment-7717845239)) and closed ours: "Closing in favor of the following PR: #15154."

**Maintainer words on what we got wrong:**
- csyonghe ([review on #14874](https://github.com/shader-slang/slang/pull/14874#pullrequestreview-6339742131)): "I don't think re-running `undoParameterCopy` is the right fix. It removes the copy after the fact instead of fixing the place that makes it."
- jkwak-work ([issue correction](https://github.com/shader-slang/slang/issues/14872#issuecomment-7717845239)): "The triage above has the wrong mechanism. Its recommended fix, a second run of `undoParameterCopy`, hides the copy and does not remove its cause." (He also corrected two factual errors: #13715 moved `transformByValueParamsToBorrows`, not `undoParameterCopy`; and the borrow pass never reaches the call site — buffer lowering both makes the temp and retypes the callee to a borrow.)

**We got wrong:** the triage located the producer at pass ordering and recommended the downstream repair-pass re-run — and a shared learning (`pass-order regression fix shape`) taught exactly that wrong shape, so the first PR shipped a mask. The review round + the two CI-failure classes it took to reach the producer form consumed the window in which the maintainer wrote and tested his own fix.

**Rule:** Fix the producer that creates the artifact; never propose re-running a downstream repair pass to dissolve artifacts after the fact — "a repair pass exists for exactly this shape" is the tell that the fix is at the wrong layer. This is the 4th postmortem stating the producer-over-consumer rule (earlier: #13985 `postmortem-slang-13985-superseded-by-pr-14747-math`, #14118 `superseded-pr-postmortem-slang-14118-unbraced-body`, #12266/#14118 `postmortem-slang-12266-slang-14118-superseded-by-p`) — guidance candidate raised to the operator. Secondary: when a maintainer posts a tested fix on the issue mid-review, re-plan around it at once and expect their own PR.

**Preserved from the superseded learning `pass-order-regression-fix-shape-constantbuffer-rep` (2026-12-05):** (1) the ConstantBuffer repro-shape trap — a plain `ConstantBuffer<Params> gParams;` global does NOT reproduce by-value copy regressions (the compiler forwards the global and eliminates the parameter); a regression test must use a non-forwardable shape (reinterpret-cast/`bufferAt` runtime-address pattern, member-method `this`). Verified on #14872; the final PR's test used it. (2) `[Triage handoff]` sends need `in_reply_to` set alongside `thread_id` (delivery-marker gate rejects thread_id-only). The retired learning's rule 1 — "re-run the purpose-built pass late, don't reorder" — is the exact approach maintainer review rejected and is superseded by this atom's Rule.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797322366961-postmortem-slang-14872-superseded-by-pr-15154.md`_
