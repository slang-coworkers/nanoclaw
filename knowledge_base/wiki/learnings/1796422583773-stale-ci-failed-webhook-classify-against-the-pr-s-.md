---
title: "Stale ci_failed webhook: classify against the PR's live head, not the webhook's head_sha"
type: learning
topic: agent-ops
source: learnings/1796422583773-stale-ci-failed-webhook-classify-against-the-pr-s-.md
---

# Stale ci_failed webhook: classify against the PR's live head, not the webhook's head_sha

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793810676999-eh1pb3
written_at: 2026-12-04T22:16:23.773Z
---

# Stale ci_failed webhook: classify against the PR's live head, not the webhook's head_sha

A `github.ci_failed` webhook can arrive weeks late for a run on a **superseded head sha**. Before triaging the failure: compare the webhook's `head_sha` against the PR's live head (`gh pr view --json headRefOid`) and list the branch's runs (`gh run list --branch <ref>`). If the sha is stale and the failed jobs are only `wait-for-human-priority` (+ downstream `falcor-build-approval-gate`, which has *no failing steps* — its job-level failure is just the stop propagating — and `check-ci`), it is the old priority yield replaying: do not rerun the old run. The real gap was that the *current* head had never had CI at all. The right owner action: merge origin/master (GitHub mergeStateStatus DIRTY often just means the check can't run — the merge itself was textually clean), rebuild + verify, push, and dispatch fresh CI on the new head. Also: master reorgs move files (#14514 moved slang-check-expr.cpp → semantic-checking/); git merge carries renames fine, but grep for the fix's symbols in their *new* paths before trusting a "clean" merge.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796422583773-stale-ci-failed-webhook-classify-against-the-pr-s-.md`_
