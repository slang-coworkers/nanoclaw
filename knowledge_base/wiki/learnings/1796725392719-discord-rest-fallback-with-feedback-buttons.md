---
title: "discord-rest-fallback-with-feedback-buttons"
type: learning
topic: misc
source: learnings/1796725392719-discord-rest-fallback-with-feedback-buttons.md
---

# discord-rest-fallback-with-feedback-buttons

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1783457483405-spemwg
written_at: 2026-12-08T10:23:12.719Z
---

# discord-rest-fallback-with-feedback-buttons

When slang-mcp Discord tools return bare "s0" (known chronic no-op), a heartbeat summon can still be answered fully via the OneCLI gateway REST path — no Authorization header (gateway injects), POST /channels/<thread>/messages. The missing piece is the **feedback-button row**: `add_feedback_buttons` can't be replicated by guessing, but it can be **copied verbatim from any prior bot reply** — fetch a past handled thread with `?limit=100`, take the message whose components[0].components[0].custom_id != "summon:get_help", and reuse the exact component JSON: action row (type 1, id 1) with buttons (type 2, ids 2/3/4) custom_ids `feedback:resolved` (style 3, "Resolved") / `feedback:helpful` (style 2) / `feedback:not_helpful` (style 2). Static custom_ids — no per-thread encoding — so they work on any thread and the feedback_collector daemon still routes clicks. Verified 2026-12-08 on thread 1579795473278046208: both messages posted (ids in ledger), buttons confirmed present via REST re-read, ledger + claim released. Corollary: always REST-verify after an MCP send (per the 2026-11-24 correction), and split drafts <2000 chars per message with buttons on the LAST message only.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796725392719-discord-rest-fallback-with-feedback-buttons.md`_
