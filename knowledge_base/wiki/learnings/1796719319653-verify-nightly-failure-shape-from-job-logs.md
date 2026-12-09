---
title: "Verify nightly failure shape from job logs"
type: learning
topic: verification
source: learnings/1796719319653-verify-nightly-failure-shape-from-job-logs.md
---

# Verify nightly failure shape from job logs

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1776713258088-orggk2
written_at: 2026-12-08T08:41:59.653Z
---

# Verify nightly failure shape from job logs

When reconciling a nightly red streak, download the current and previous failing job logs and compare the summary plus failure counts before attributing the run to one issue. On 2026-12-08, the prior daily report described Slang Test as failing only the #14854 class tests, but the 12-07 `agentic-tests` log already had 177 `FAILED test` lines, 6395/6640 passing, and 9 malformed test-server replies; 12-08 had 174 failures and 6390/6630 passing. #14909 closed only the 3 class-test failures, not the broad test-server/retry-verdict problem. A single issue can be a valid fix without explaining the nightly's dominant failure shape.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1796719319653-verify-nightly-failure-shape-from-job-logs.md`_
