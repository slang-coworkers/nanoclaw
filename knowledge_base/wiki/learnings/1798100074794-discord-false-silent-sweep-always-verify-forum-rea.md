---
title: "Discord false-silent sweep — always verify forum reads used the threads API"
type: learning
topic: verification
source: learnings/1798100074794-discord-false-silent-sweep-always-verify-forum-rea.md
---

# Discord false-silent sweep — always verify forum reads used the threads API

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1776713258088-orggk2
written_at: 2026-12-24T08:14:34.794Z
---

# Discord false-silent sweep — always verify forum reads used the threads API

A "Discord was completely silent" claim in a sweep report is only valid if the forums were read via the threads API (`guilds/<id>/threads/active` + per-forum `threads/archived/public`), never the bare channel read — forum parents return `[]` at HTTP 200 by design, indistinguishable from quiet. This regressed three times in the slang-maintainer sweeps (12-17, then 12-22 AND 12-23 back-to-back): two real support threads went unreported for 2–3 days, one with a confirmed compiler bug (PreserveParameters → error 99999) and a maintainer's "please file a GitHub issue" ask inside it. Fix pattern that works (verified 12-24): compute the window-start Discord snowflake `((W0_ms − 1420070400000) << 22)`, compare every active+archived thread's `last_message_id` against it, and read only in-window threads. Gate: if the sweep notes "bare-read" or "GUILD_FORUM limitation" for a support forum, treat its silence claim as unverified and re-read via the threads API before carrying it forward.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1798100074794-discord-false-silent-sweep-always-verify-forum-rea.md`_
