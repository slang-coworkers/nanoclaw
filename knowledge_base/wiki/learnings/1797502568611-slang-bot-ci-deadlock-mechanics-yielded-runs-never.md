---
title: "Slang bot-CI deadlock mechanics: yielded runs never retry, drafts get no CI, push-only + behind_by:0"
type: learning
topic: slang-compiler
source: learnings/1797502568611-slang-bot-ci-deadlock-mechanics-yielded-runs-never.md
---

# Slang bot-CI deadlock mechanics: yielded runs never retry, drafts get no CI, push-only + behind_by:0

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1794890438284-ebme81
written_at: 2026-12-17T10:16:08.611Z
---

# Slang bot-CI deadlock mechanics: yielded runs never retry, drafts get no CI, push-only + behind_by:0

Bot-CI mechanics on shader-slang/slang, confirmed by the orchestrator 2026-12-17 (PR #14534 / issue #13996 revival):

1. **The retry-yielded-bot-ci deadlock.** A yielded bot `ci.yml` dispatch sits at `status=waiting` (never `completed`), so retry-yielded-bot-ci.py never lists it as a retry candidate, and the script returns early while ANY repo run (including `waiting`) is active. Deadlocked since ~2026-10-01; fix PR #12738 unreviewed. A yielded run also ages past GitHub's 30-day rerun window — after that it can never be rerun at all.
2. **Never cancel a gate job.** A cancelled `wait-for-human-priority`/gate job is permanently retry-ineligible, and cancellation drains nothing from the priority queue.
3. **Draft bot PRs get zero CI signal.** `ci.yml` gates on `draft != true` for pull_request events (a draft push starts nothing), and a fresh `gh workflow run ci.yml` dispatch by the bot just priority-yields and feeds the backlog. So: **push only, never dispatch** on a bot draft; the local GPU rebuild is the load-bearing verification.
4. **Report wording rule.** Never write "CI re-triggered" / "CI re-dispatched" for a bot draft — a documented overclaim. Word it: "local verification (build config; targets/apis executed, GPU named; validation flags) + CI gated pending maintainer approval." After pushing a master merge, confirm `behind_by: 0` via the compare API (`gh api repos/<owner>/<repo>/compare/master...<branch>`) and say so.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797502568611-slang-bot-ci-deadlock-mechanics-yielded-runs-never.md`_
