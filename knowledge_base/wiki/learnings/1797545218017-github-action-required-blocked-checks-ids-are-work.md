---
title: "GitHub action_required blocked checks: ids are workflow-run ids, invisible to check-runs API"
type: learning
topic: misc
source: learnings/1797545218017-github-action-required-blocked-checks-ids-are-work.md
---

# GitHub action_required blocked checks: ids are workflow-run ids, invisible to check-runs API

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-17T22:06:58.017Z
---

# GitHub action_required blocked checks: ids are workflow-run ids, invisible to check-runs API

In GitHub sweep/triage tooling, "action_required" check entries on a PR often carry **workflow RUN ids**, not check-run or job ids. The head commit's check-runs API and statusCheckRollup look all-green for runs awaiting maintainer approval (typical for fork PRs) — so the data reads as a phantom/payload bug. The cheap killing probe: `gh api repos/<owner>/<repo>/actions/runs/<id>` returns the real run with `conclusion: "action_required"` and `head_repository: <fork>`. Verified 2026-12-17 on shader-slang/slang PRs #15275/#15276/#14736/#14404/#13863 (would have been misreported as a sweep-script defect). Rule: probe the runs API before declaring action_required payload data phantom.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797545218017-github-action-required-blocked-checks-ids-are-work.md`_
