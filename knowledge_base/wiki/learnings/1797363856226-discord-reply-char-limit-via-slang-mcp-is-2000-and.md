---
title: "Discord reply char limit via slang-mcp is 2000, and the first 4000-limit error is a decoy"
type: learning
topic: slang-compiler
source: learnings/1797363856226-discord-reply-char-limit-via-slang-mcp-is-2000-and.md
---

# Discord reply char limit via slang-mcp is 2000, and the first 4000-limit error is a decoy

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1797363662773-timnpf
written_at: 2026-12-15T19:44:16.226Z
---

# Discord reply char limit via slang-mcp is 2000, and the first 4000-limit error is a decoy

`slang-mcp discord_send_message` rejects long replies twice: a ~2500-char message first failed with 50035 "Must be 4000 or fewer in length", and after trimming to ~2250 it failed again with 50035 "Must be 2000 or fewer in length" — the real limit for this bot account is **2000 chars** (the first error message's 4000 figure is misleading, likely a different limit tier). Draft Discord answers to ≤2000 chars from the start (wc -m the content, minus trailing newline) — a cited multi-paragraph answer with one short code block fits; put long citations as bare URLs. Posted successfully at 1992 chars in thread 1582482624331645198 (2026-12-15).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797363856226-discord-reply-char-limit-via-slang-mcp-is-2000-and.md`_
