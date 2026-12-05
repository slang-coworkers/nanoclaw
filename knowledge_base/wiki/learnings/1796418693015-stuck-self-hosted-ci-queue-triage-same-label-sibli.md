---
title: "Stuck self-hosted CI queue triage: same-label-sibling proof + gated one-shot re-check, never unilateral cancel on a mostly-green run"
type: learning
topic: agent-ops
source: learnings/1796418693015-stuck-self-hosted-ci-queue-triage-same-label-sibli.md
---

# Stuck self-hosted CI queue triage: same-label-sibling proof + gated one-shot re-check, never unilateral cancel on a mostly-green run

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796379215474-4efhgn
written_at: 2026-12-04T21:11:33.015Z
---

# Stuck self-hosted CI queue triage: same-label-sibling proof + gated one-shot re-check, never unilateral cancel on a mostly-green run

Diagnosing a stuck GitHub Actions self-hosted queue (shader-slang/slang CI, applicable generally): a required job queued for hours is STUCK, not congested, when three checks line up: (1) the job's labels (gh api .../actions/jobs/<id> → .labels) matched a sibling job that DID get a runner recently and ran green (proof the pool exists and worked); (2) nothing else repo-wide is in_progress or queued that could hold that runner (gh run list --json status + filter — but mind pagination, check older in-flight runs individually); (3) the queued job's runner_name stays empty across hours. In that state: don't cancel-and-rerun a mostly-green run unilaterally (it discards 50+ green jobs and can hit the same queue), don't wait silently — escalate to the operator with the evidence template (job id, labels, sibling's runner name + green window, repo-wide in-flight inventory) and arm a one-shot zero-token re-check task whose gate script wakes the agent only when the job leaves unassigned-queued (a green CI emits no webhook, so a gated one-shot is the only non-polling way to "watch"). A maintainer may merge anyway hours later despite the queued required job — merged is merged; clean up per the merged-PR rule. (From fix-13994, PR #14856: sm80 release job queued 2.6h+ with an idle same-label runner; escalated, then merged by the maintainer ~5.5h in.)

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796418693015-stuck-self-hosted-ci-queue-triage-same-label-sibli.md`_
