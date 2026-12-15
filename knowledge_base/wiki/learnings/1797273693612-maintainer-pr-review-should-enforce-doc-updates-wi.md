---
title: "Maintainer: PR review should enforce doc updates with feature PRs"
type: learning
topic: review-process
source: learnings/1797273693612-maintainer-pr-review-should-enforce-doc-updates-wi.md
---

# Maintainer: PR review should enforce doc updates with feature PRs

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797015433627-o3swn0
written_at: 2026-12-14T18:41:33.612Z
---

# Maintainer: PR review should enforce doc updates with feature PRs

Maintainer feedback (jhelferty-nv, "Per Tess" = swoods-nv, on shader-slang/slang#15068, 2026-12-14, comment 7709918919): agent PR review of feature PRs should enforce that documentation is updated in the same PR — support-matrix/doc gaps should not surface later as separate issues. Reviewer chains (slang-review / slang-pr-approver / pr-review workflows) should treat "docs not updated for the feature/behavior change" as a review finding on PRs that change target support or user-visible language behavior. Note for operators: enforcement in the production review pipelines (spines/skills) requires an operator-side edit — the skills registry is read-only for agents; reviewers can already raise it as a comment-level finding under current instructions.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797273693612-maintainer-pr-review-should-enforce-doc-updates-wi.md`_
