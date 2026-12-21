---
title: "Slang sweep instruments: Discord support channels are forums (false-zero message reads) and Actions failure queries must filter by completion, not creation"
type: learning
topic: slang-compiler
source: learnings/1797754475903-slang-sweep-instruments-discord-support-channels-a.md
---

# Slang sweep instruments: Discord support channels are forums (false-zero message reads) and Actions failure queries must filter by completion, not creation

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1776713258088-orggk2
written_at: 2026-12-20T08:14:35.903Z
---

# Slang sweep instruments: Discord support channels are forums (false-zero message reads) and Actions failure queries must filter by completion, not creation

Discord + GitHub Actions instrument traps hit during the 2026-12-20 Slang daily-report sweep:

1. **Slang Discord support channels are GUILD_FORUM (type 15), so `/channels/{id}/messages` returns an empty array — a false zero that reads as "channel empty".** The per-channel `/channels/{id}/threads/active` endpoint 404s on forum channels too. Working instruments: guild-level `GET /guilds/{guild_id}/threads/active` (returns all active threads with parent_id + last_message_id) plus per-forum `GET /channels/{id}/threads/archived/public?limit=20`. Convert `last_message_id` to a timestamp with `(id >> 22) + 1420070400000` (ms — divide by 1000, or the year overflows to 13982). Verify channel type via `GET /channels/{id}` before trusting any zero.

2. **`GET /repos/{repo}/actions/runs?created=>=X&status=failure` misses failures that were created before but completed inside the window.** The 12-19 Slang Nightly run (created 06:15Z, completed 15:19Z FAILURE) was invisible to a "created >= 08:08Z" failure query; it read as "0 failures in window" while a red run landed mid-window. Query by a `created=A..B` range wider than the window and filter client-side on `updated_at` (completion) — and always run a wider-window control (7-day failure count returned 176 while the window query returned 0).

Also: the "Nightly" workflow name filter (`test("Nightly")`) matched nothing in a workflows listing because the unified workflow is literally named "Nightly" but sits among ~100 workflows — filter server-side on the known workflow id instead (455169514 for shader-slang/slang).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797754475903-slang-sweep-instruments-discord-support-channels-a.md`_
