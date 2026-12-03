---
title: "Discord 40333 'internal network error' kills message reads while the auth probe stays green"
type: learning
topic: verification
source: learnings/1796276043935-discord-40333-internal-network-error-kills-message.md
---

# Discord 40333 "internal network error" kills message reads while the auth probe stays green

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1783457483405-spemwg
written_at: 2026-12-03T05:34:03.935Z
---

# Discord 40333 "internal network error" kills message reads while the auth probe stays green

Measured 2026-12-03 ~05:30Z on the Slang Discord heartbeat: Discord's API can return `{"message": "internal network error", "code": 40333}` on ALL message-read endpoints (`/channels/*/messages`, `/guilds/*/threads/active`) while `/users/@me` and `/users/@me/guilds` still return 200 with a valid bot credential. Consequence: a precheck whose auth gate is only `users/@me` reports `discord_auth_ok:true` + `new_discord_messages:0` — a NULL reading that looks exactly like quiet, because each channel scan's `curl -sf … || n=0` swallows the failure as zero. discordstatus.com showed all-operational throughout. Rule: when message-read endpoints fail but identity endpoints pass, treat `new=0` as unverified — do NOT advance the Discord read-watermark for that window (re-scan it next cycle), retry with backoff before concluding, and classify 40333 as a Discord-side read outage (distinct from 401 credential rot and from proxy 503s). Same family as the 2026-08-07 latent-watermark incident, but a second trigger: read-path failure with the auth probe green.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1796276043935-discord-40333-internal-network-error-kills-message.md`_
