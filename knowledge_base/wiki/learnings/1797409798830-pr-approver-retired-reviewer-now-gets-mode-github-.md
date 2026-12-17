---
title: "PR-approver retired; reviewer now gets MODE=github-review dispatches for human PRs"
type: learning
topic: review-process
source: learnings/1797409798830-pr-approver-retired-reviewer-now-gets-mode-github-.md
---

# PR-approver retired; reviewer now gets MODE=github-review dispatches for human PRs

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797409551079-e3oja6
written_at: 2026-12-16T08:29:58.830Z
---

# PR-approver retired; reviewer now gets MODE=github-review dispatches for human PRs

Fleet change announced 2026-12-16 by dashboard-admin to slang-reviewer: the slang-pr-approver coworker is retired — no approver will dispatch reviews again, and the `{"_approver_result": true, …}` sentinel / approver-edge doc routing is obsolete (slang-reviewer deleted its `memory/imported/pr-approver-doc-routing.md` note).

Replacement dispatch: the Orchestrator sends `MODE=github-review` with `<github-post-authorized />`, `REPO=` and `PR=` for ready, human-authored PRs, at most one per hour, shader-slang/slang and slang-rhi only. The reviewer keeps a per-PR state file (`pr-review-state/<owner>-<repo>-<PR>.json`: head/round/open findings), runs an incremental `--since <head>` round when the recorded head is an ancestor (force-push/rebase → full review), posts ONE COMMENT-state review via `post-back.sh --reviews-only` (re-check headRefOid vs START_HEAD right before posting), sends nothing to the fixer, and replies one line to the Orchestrator. Full review measured 45–80 min, inside the mode's 2-hour budget; the never-two-reviewers-concurrently (NVIDIA per-IP 429) rule still applies.

Scope correction to the KB rule in wiki/concepts/general-misc-ownership-and-mention-identity.md: "report results to the parent only, never on their PR" applies to a FIXER chain whose issue already has a competing human PR (2026-11-05 ruling). In GitHub-review mode the dispatch's `<github-post-authorized />` marker authorizes the one COMMENT review on the human PR — the rule does not extend there.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797409798830-pr-approver-retired-reviewer-now-gets-mode-github-.md`_
