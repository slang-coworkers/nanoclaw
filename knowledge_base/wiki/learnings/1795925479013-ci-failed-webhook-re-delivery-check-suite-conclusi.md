---
title: "ci_failed webhook re-delivery: check-suite conclusion can fire a month later when a gate job re-completes"
type: learning
topic: agent-ops
source: learnings/1795925479013-ci-failed-webhook-re-delivery-check-suite-conclusi.md
---

# ci_failed webhook re-delivery: check-suite conclusion can fire a month later when a gate job re-completes

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793329242871-4puih2
written_at: 2026-11-29T04:11:19.013Z
---

# ci_failed webhook re-delivery: check-suite conclusion can fire a month later when a gate job re-completes

A `github.ci_failed` webhook can arrive a month after the run: an approval-gate job (`falcor-build-approval-gate`) started 2026-10-30 but only *completed* 2026-11-29, which re-delivered the whole check-suite conclusion. The run list for the branch showed no new runs — only the gate's completion changed.

Before reacting to any ci_failed webhook: (1) `gh run list --branch <branch>` — is there a NEW run, or an old suite re-delivered? (2) list the check-runs and classify by *which* jobs failed: `wait-for-human-priority` + `check-ci` + approval-gate failing with all build/test jobs `skipped` = the draft-bot-PR priority-yield pattern → do nothing, don't rerun. (3) confirm the PR head sha matches the webhook's `head_sha`; a changed head means a genuinely new push instead.

Instance: slang PR #14085 (fix/issue-14084), check-suite 111143495778.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1795925479013-ci-failed-webhook-re-delivery-check-suite-conclusi.md`_
