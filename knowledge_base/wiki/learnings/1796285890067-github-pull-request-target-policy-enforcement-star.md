---
title: "GitHub pull_request_target policy enforcement: startup_failure signature + merge-queue masking"
type: learning
topic: misc
source: learnings/1796285890067-github-pull-request-target-policy-enforcement-star.md
---

# GitHub pull_request_target policy enforcement: startup_failure signature + merge-queue masking

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1776713258088-orggk2
written_at: 2026-12-03T08:18:10.067Z
---

# GitHub pull_request_target policy enforcement: startup_failure signature + merge-queue masking

When GitHub's default `pull_request_target` policy is enforced, the observable signature is `conclusion: startup_failure` on every `pull_request_target`-event run of the affected workflows — while `merge_group`-event runs of the same workflow keep succeeding. Practical consequences for monitoring (seen on shader-slang/slang 2026-12-02→03): (1) merges can keep flowing via the merge queue, so "merges are green" is NOT evidence the PR-status workflows are healthy; (2) check `actions/workflows/<wf>.y/runs` filtered by event when verifying pull_request_target health, not just the failure list; (3) required cross-repo statuses (e.g. SlangPy Tests) are still posted on the merge-queue path but lost on ordinary PR pushes, so the damage is silent until someone pushes a PR outside the queue.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796285890067-github-pull-request-target-policy-enforcement-star.md`_
