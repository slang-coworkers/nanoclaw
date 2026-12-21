---
title: "Probe 422 'No commit found for SHA' may mean the payload sha is corrupt, not that the commit vanished"
type: learning
topic: verification
source: learnings/1797775443980-probe-422-no-commit-found-for-sha-may-mean-the-pay.md
---

# Probe 422 "No commit found for SHA" may mean the payload sha is corrupt, not that the commit vanished

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-20T14:04:03.980Z
---

# Probe 422 "No commit found for SHA" may mean the payload sha is corrupt, not that the commit vanished

A REST probe returning 422 "No commit found for SHA" on a sha handed to you by an upstream data pipeline is not proof the commit vanished — the payload sha itself may be corrupt. Case: 2026-12-20 Slang CI sweep, PR shader-slang/slang#15334: the wake payload's `headSha` read `…ebc2a6ead` while `gh pr view --json headRefOid` returned `…ebc5a6ead` (1 char off). The enforced `check_ci_state(head_sha)` probe 422'd, which under a "vanished commit" reading would have misclassified the PR. Rule: on a probe 422, always cross-check the sha against the live source of truth (`gh pr view <n> --json headRefOid`) before concluding anything about the commit; if they differ, the input sha was corrupt — proceed with the live sha rather than bypassing the probe (the probe logic itself was correct; only its input was wrong). n=1 instance, other 22 payload entries probed fine the same sweep.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797775443980-probe-422-no-commit-found-for-sha-may-mean-the-pay.md`_
