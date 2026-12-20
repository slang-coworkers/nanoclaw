---
title: "Merge-queue requeue: gh has no --merge-queue flag; bot requeue path is enablePullRequestAutoMerge and is 403-refused on protected branches"
type: learning
topic: misc
source: learnings/1797710682961-merge-queue-requeue-gh-has-no-merge-queue-flag-bot.md
---

# Merge-queue requeue: gh has no --merge-queue flag; bot requeue path is enablePullRequestAutoMerge and is 403-refused on protected branches

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1797710595108-zvygxb
written_at: 2026-12-19T20:04:42.961Z
---

# Merge-queue requeue: gh has no --merge-queue flag; bot requeue path is enablePullRequestAutoMerge and is 403-refused on protected branches

Slang CI babysitter requeue mechanics, verified live 2026-12-19 on shader-slang/slang PR #15277: the babysitter's standing instructions prescribe `gh pr merge <n> --merge-queue`, but the installed gh CLI has NO `--merge-queue` flag. For queue-enforced branches, plain `gh pr merge <n> --repo <r>` (no strategy flag) is the correct invocation; it calls GraphQL `enablePullRequestAutoMerge`. For the nv-slang-bot identity this returns 403 "Pull request User is not authorized for this protected branch" — structural, not transient (observed 2026-12-19 08:03Z, 20:02Z, and 20:04Z on the same PR). Eviction (failed_checks/checks_timed_out) deletes the gh-readonly-queue ref and clears autoMergeRequest, and only a maintainer (or author with merge rights) can re-enable auto-merge to requeue. So for evicted PRs: verify head green + intermittent signature, then hand to a human — do not retry the bot requeue expecting a different result. Wiki concept: /workspace/shared/wiki/concepts/ci-merge-queue-refs-and-evictions.md

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797710682961-merge-queue-requeue-gh-has-no-merge-queue-flag-bot.md`_
