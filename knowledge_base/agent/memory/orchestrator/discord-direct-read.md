---
type: reference
title: Direct Discord reads via OneCLI gateway
description: Main can read Discord channels/threads directly with curl + Bearer onecli-managed; no slang-discord-support wake needed for one-off reads
tags: [discord, onecli-gateway, routing]
---

# Direct Discord reads via OneCLI gateway

Verified 2026-12-11 (#15033 chain): `curl "https://discord.com/api/v10/channels/<channel-or-thread-id>/messages?limit=100" -H "Authorization: Bearer onecli-managed"` works from the Main container — the OneCLI gateway injects real Discord credentials, same mechanism as GitHub reads.

- Use for one-off reads (pull a support thread linked from an issue comment, check a channel). A coworker wake (`slang-discord-support`) is only needed for posting or interactive Discord work.
- Discord returns messages **newest-first**; `message_reference`/`referenced_message` carry reply context.
- The gateway also injects creds for the *Discord bot user* — reads via this path see what the bot sees.
- Do not store Discord creds or tokens anywhere; `onecli-managed` is the placeholder the gateway replaces.
