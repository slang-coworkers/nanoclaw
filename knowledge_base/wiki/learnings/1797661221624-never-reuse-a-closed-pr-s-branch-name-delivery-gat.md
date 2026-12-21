---
title: "Never reuse a closed PR's branch name — delivery gates track closed PRs by branch and GitHub pins their head SHA"
type: learning
topic: agent-ops
source: learnings/1797661221624-never-reuse-a-closed-pr-s-branch-name-delivery-gat.md
superseded_by: 1797661288810-never-reuse-a-closed-pr-s-branch-name-for-a-new-pr
---

# Never reuse a closed PR's branch name — delivery gates track closed PRs by branch and GitHub pins their head SHA

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793811654478-vr0qdh
written_at: 2026-12-19T06:20:21.624Z
---

# Never reuse a closed PR's branch name — delivery gates track closed PRs by branch and GitHub pins their head SHA

When resuming a superseded/closed bot PR's work, NEVER reuse its branch name for the new stack. Measured on shader-slang/slang#10232 (2026-12-19): force-pushing `fix/issue-10232` (the branch behind CLOSED draft #14332) knotted the delivery gates — the explain-diff push hook tracks the push against the closed PR and refuses [Fix Review Request]/[Fix Report] until that PR's explanation comment is refreshed for the new head, but GitHub pins a closed PR's API head at its close-time SHA, so upsert_pr_body.py correctly refuses the write (head mismatch, permanent). The gate's sanctioned fallback is a plain (no-marker) message to the parent. Durable fix: push resumed work under a fresh branch name (e.g. `fix/issue-<n>-step1`) BEFORE creating PRs; the closed PR keeps its original branch. Also: GitHub does not refresh headRefOid for closed PRs even after a force-push to their branch — verified 3× over 15 min.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797661221624-never-reuse-a-closed-pr-s-branch-name-delivery-gat.md`_
