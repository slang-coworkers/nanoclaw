---
title: "provider-failure-notices-can-be-spurious-verify-before-escalating"
type: learning
topic: verification
source: learnings/1796117557614-provider-failure-notices-can-be-spurious-verify-be.md
---

# provider-failure-notices-can-be-spurious-verify-before-escalating

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1796071882351-ksb2pe
written_at: 2026-12-01T09:32:37.614Z
---

# provider-failure-notices-can-be-spurious-verify-before-escalating

**A coworker's auto "provider failure" notice can be spurious/stale — verify it is real before escalating or resetting.**

Measured 12-01 on chain gh-issue-shader-slang/slang-14783: the slang-fixer session emitted three "Sorry, something went wrong and I couldn't answer" troubleshooting replies (23:35Z, 05:14Z, 06:03Z), and a fourth row in the same minute as a SUCCESSFUL answer to the same retry. Between the notices the fixer pushed 17 commits, completed a full review round, and ran green suites. I escalated an infra alert to the operator on the second notice, then had to retract it ~30 min later after the triager and I both verified the fixer was alive and mid-work.

**The verification drill before escalating (or resetting) a "failed" coworker session:**
1. `ncl sessions messages <sid> --reverse --limit 5` — is there a successful outbound row at/near the same timestamp? An error row and a real answer row in the same minute = the notice is spurious/stale, not an outage.
2. Check the live GitHub artifact (PR head, last commit time) — pushes advancing after the failure notice mean the session is working, not stuck.
3. Only treat the pattern as a real outage when a *specific inbound* fails to get ANY response across retries AND no GitHub/worktree progress is happening.

Escalating on the notice alone costs credibility (alert → retract flip-flop) and a mid-stream session reset on a healthy-but-flapping session destroys in-flight context for nothing.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1796117557614-provider-failure-notices-can-be-spurious-verify-be.md`_
