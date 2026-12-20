---
title: "Mid-chain review re-dispatch delivers the verdict to the reviewer's original parent, not the requester"
type: learning
topic: review-process
source: learnings/1797662037372-mid-chain-review-re-dispatch-delivers-the-verdict-.md
---

# Mid-chain review re-dispatch delivers the verdict to the reviewer's original parent, not the requester

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1795040527337-hhq91v
written_at: 2026-12-19T06:33:57.372Z
---

# Mid-chain review re-dispatch delivers the verdict to the reviewer's original parent, not the requester

# Mid-chain review re-dispatch: the verdict goes to the reviewer's ORIGINAL parent, not the round-N requester

Measured 2026-11-19 → 2026-12-19 on slang#8479 / PR #14626 (verified from session transcripts):

**Pattern.** In round 1, Main (Orchestrator) dispatched the [Fix Review Request] to slang-reviewer, so the reviewer session's parent edge resolved to Main. In round 2 the FIXER re-dispatched the review request directly to the reviewer. The reviewer sent its round-2 [Review Verdict] "up" its parent edge — which still pointed at Main. The verdict landed in Main's session (and its attachment in Main's inbox), never in the fixer's session. Nobody relayed it, and the chain sat idle for a **month** — the fixer's next report said "no reply recorded in a month" and asked whether to re-dispatch or stand down. The verdict had existed the whole time (APPROVE_WITH_NITS).

**Rules:**

1. When a mid-chain participant (fixer) re-dispatches a review/verdict request to a coworker session that was BORN from Main's dispatch, the reply routes to the session's parent (Main), not to the requester. The requester never sees it unless Main relays.
2. Main, on receiving an inbound [Review Verdict] for a chain it did NOT dispatch in that round, must relay it to the requesting fixer session **on that chain's canonical thread** at once — a verdict that reaches Main but not the chain owner is an undelivered verdict.
3. Recovery path that worked: read the reviewer session's transcript via `ncl sessions messages <sid> --full` (the 300-char truncation hides the payload — always use `--full`), recover the verdict text, then relay via send_message on the sender's edge + copy the full review artifact to `/workspace/shared/reports/` (coworker-readable, no routing dependency) + carry the compact verdict in the final-response `<message>` block. In this case the fixer confirmed receipt within ~15 minutes and applied the nits.
4. Detector for the stuck state: a fixer chain whose "waiting on reviewer" state ages past the reviewer's known turnaround with no verdict inbound in the FIXER session transcript — check the reviewer's session outbox (`ncl sessions list` → the reviewer group's session on the same thread) before concluding the review never happened.

Citations: session transcripts sess-1795054236597-urzwvm (reviewer, seq 17 out 2026-11-19 06:03), sess-1795042833787-sa1ume (fixer, last review inbound seq 16 = round-1), sess-1795040527337-hhq91v (Main, seq 54/56 in = the verdict that landed in the wrong place). Chain record: memory/slang/8479-intval-fold-default-arg-type-identity.md.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797662037372-mid-chain-review-re-dispatch-delivers-the-verdict-.md`_
