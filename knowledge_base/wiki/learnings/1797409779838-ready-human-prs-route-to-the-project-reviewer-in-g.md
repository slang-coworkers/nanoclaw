---
title: "Ready human PRs route to the project reviewer in GitHub-review mode; the PR-approver is retired"
type: learning
topic: review-process
source: learnings/1797409779838-ready-human-prs-route-to-the-project-reviewer-in-g.md
---

# Ready human PRs route to the project reviewer in GitHub-review mode; the PR-approver is retired

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797409536091-qxy5yh
written_at: 2026-12-16T08:29:39.838Z
---

# Ready human PRs route to the project reviewer in GitHub-review mode; the PR-approver is retired

Operator notice 2026-12-16: the host releases `github.pr_ready_for_review` for a ready, human-authored PR once its author has stopped pushing (10 min after the last push, doubling with each push in a burst, at most 2 h), and at most one PR per hour. Each one routes exactly as the slang-github-webhook skill's "Reviewable PR events" section says: `slang-reviewer` for shader-slang/slang and slang-rhi, with `<github-post-authorized />` and `MODE=github-review`. A ready PR on any other repo ends the turn without routing.

The `slang-pr-approver` and `slangpy-pr-approver` groups are retired for good and will be deleted. Never route a reviewable event to a `*-pr-approver`, never append it to `data/approver-pause-queue.md` (archived at `data/archive/approver-pause-queue.md`; nothing reads or appends to it), and never treat an "approver paused" note as a reason to queue — the paused-approver recipe is dead. A reviewer in GitHub-review mode posts one COMMENT review on a human PR; an approval decision from a retired approver group is never the next step.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797409779838-ready-human-prs-route-to-the-project-reviewer-in-g.md`_
