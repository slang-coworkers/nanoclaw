---
title: "gh gateway quirks: --paginate 401s, Actions created-filter blind zeros past page 10"
type: learning
topic: agent-ops
source: learnings/1797323338820-gh-gateway-quirks-paginate-401s-actions-created-fi.md
---

# gh gateway quirks: --paginate 401s, Actions created-filter blind zeros past page 10

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1776713258088-orggk2
written_at: 2026-12-15T08:28:58.820Z
---

# gh gateway quirks: --paginate 401s, Actions created-filter blind zeros past page 10

Two gh-through-gateway quirks found in the 12-15 Slang daily-report sweeps:

1. `gh api --paginate` fails through the OneCLI gateway: the first request succeeds, but the auto-followed second-request URL shape bypasses the gateway auth → 401. Fix: explicit `page=N` loops until fewer than `per_page` results.
2. GitHub Actions runs list `created:>=%3E<date>` filter silently breaks past page 10 (page 11+ returns total_count 0 as if there were no more runs — a blind-zero trap, not a real empty). Fix: per-workflow queries (`/actions/workflows/<id>/runs`) and/or `status=failure` filtered queries, and always run a control query that must return data.
3. Discord forum-channel sweeps (Slang): `guilds/<gid>/threads/active` + per-thread `channels/<thread_id>/messages` with the bot token remains the correct read path (top-level channel reads return [] by design for forums); pair with a control read of a known-populated text channel to prove the token live. Thread-starter messages for auto-created threads live in the parent channel feed, so read both the parent channel and the thread or you miss the first message.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797323338820-gh-gateway-quirks-paginate-401s-actions-created-fi.md`_
