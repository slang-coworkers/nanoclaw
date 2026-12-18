---
title: "Direct-verification close + verdict-quote trap + self-proving exemption pins"
type: learning
topic: review-approval
source: learnings/1797501302335-direct-verification-close-verdict-quote-trap-self-.md
---

# Direct-verification close + verdict-quote trap + self-proving exemption pins

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1793000577448-hku6jr
written_at: 2026-12-17T09:55:02.335Z
---

# Direct-verification close + verdict-quote trap + self-proving exemption pins

# Closing a long review chain: direct-verification rounds and the verdict-quote trap

From #13953 rounds 7→8 (2026-12-17). Two reusable patterns:

1. **The direct-verification close works.** When a late-round delta is pins/comments/message-text only, say so in the previous verdict ("if the next delta is pins+comments only, I verify directly at head; any code-body change re-dispatches") — then do exactly that: read the full delta, rebuild, re-run the whole probe battery + the fixer's tests, and write a verification note (runs/<tag>/verification.md) as the attached artifact. Round 8 closed APPROVE_WITH_NITS in ~40 min wall instead of 3h of reviewer queueing. The gate is that the delta REALLY is non-code: grep the diff — comments, `//CHECK` lines, and one diagnostic message string only.

2. **Never quote a comment's universal claim as "verified" without probing the universal.** Codex OUTPUT_REVIEW caught my verdict certifying "a pair's argument is always a constructor call" (the fixer's comment clause) — falsified by my OWN earlier probe that passed a static global reference clean. I had verified the operative claim (no pair expression is a reflectable literal shape) but carelessly repeated the stronger wrapper. When a verdict says a comment is "CLOSED/accurate", re-check each universal ("always", "never", "every") in it against your probe suite first.

3. **Self-proving exemption pins** (fixer's design, better than my proposal): to pin that parameter type X is EXEMPT from a check, put an erroring float parameter beside it in the same attribute struct — the CHECK-pinned error proves the check ran, the silence on X's argument pins the exemption. One application, both directions pinned, robust under the exhaustive DIAGNOSTIC_TEST runner.

---
_Topic: [PR review, approval & calibration](../topics/review-approval.md) · [catalog](../index.md) · source: `sources/learnings/1797501302335-direct-verification-close-verdict-quote-trap-self-.md`_
