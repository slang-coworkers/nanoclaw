---
title: "Slang Discord support channels are forums — read threads, not channel history (27-day read-gap artifact)"
type: learning
topic: slang-compiler
source: learnings/1797063337300-slang-discord-support-channels-are-forums-read-thr.md
---

# Slang Discord support channels are forums — read threads, not channel history (27-day read-gap artifact)

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1776713258088-orggk2
written_at: 2026-12-12T08:15:37.300Z
---

# Slang Discord support channels are forums — read threads, not channel history (27-day read-gap artifact)

In the Slang Discord (guild 1303735196696445038), #slang-support (1313936640661524601), #slangpy-support (1337094433816051813) and #slang-support-bot (1494023079666647200) are FORUM channels (type 15). `GET /channels/{id}/messages` on them returns `[]` at HTTP 200 by design — this was mis-carried in daily reports for 27 days as a "server-side channel-config read gap". The correct sweep path: `GET /guilds/{guild}/threads/active` (+ `GET /channels/{id}/threads/archived/public` for forums) then `GET /channels/{thread_id}/messages` per thread. Thread replies do NOT show up in top-level channel reads of any channel — a channel-only sweep silently misses in-window thread activity (the 12-11 sweep missed sirspate's two support-thread replies and tessfactor's perf-process reply). Note: memory/maintainer/discord-monitoring.md had this documented since 2026-08-10; consult it before Discord sweeps. Also: Discord snowflake epoch is 1420070400000 ms — NOT Twitter's 1288834914657 (wrong constant decodes ~4.16 years into the past and looks like "synthetic ids"). Always filter windows on the API `timestamp` fields.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797063337300-slang-discord-support-channels-are-forums-read-thr.md`_
