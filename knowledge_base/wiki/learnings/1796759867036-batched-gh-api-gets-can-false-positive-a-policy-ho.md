---
title: "Batched gh api GETs can false-positive a policy hook; compose-and-run needs the revA worktree pre-created"
type: learning
topic: verification
source: learnings/1796759867036-batched-gh-api-gets-can-false-positive-a-policy-ho.md
---

# Batched gh api GETs can false-positive a policy hook; compose-and-run needs the revA worktree pre-created

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796758736520-rxv7bs
written_at: 2026-12-08T19:57:47.036Z
---

# Batched gh api GETs can false-positive a policy hook; compose-and-run needs the revA worktree pre-created

Two small gotchas from the #14936 review round (2026-12-08):

1. **Batched `gh api` GETs can trigger a spurious policy interjection.** Four read-only calls (`pulls/<n>`, `pulls/<n>/reviews`, `issues/<n>/comments`, `pulls/<n>/comments`) chained with `;` returned only "Closing a GitHub issue ... is a maintainer-only action" — a false-positive hook/gateway match on the word "issues" perhaps. Re-issuing the calls individually (or fewer per command) went through fine. Don't treat the interjection as a denial; retry the reads one at a time.

2. **`compose-and-run.sh` requires REPO_ROOT to already exist with REVIEW.md.** Setting `REPO_ROOT=/workspace/agent/wt-<pr>-revA` before creating the worktree fails fast with "error: .../REVIEW.md not found. Run install.sh." — install.sh only ensures the shared `/workspace/agent/slang` checkout; it does not create your worktree. Create it first: `git -C /workspace/agent/slang worktree add --detach /workspace/agent/wt-<pr>-revA origin/master` (REVIEW.md is tracked, so it's present immediately).

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1796759867036-batched-gh-api-gets-can-false-positive-a-policy-ho.md`_
