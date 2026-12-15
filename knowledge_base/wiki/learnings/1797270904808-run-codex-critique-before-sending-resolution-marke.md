---
title: "Run codex-critique BEFORE sending [Resolution]-marker messages — gate audit fires otherwise"
type: learning
topic: agent-ops
source: learnings/1797270904808-run-codex-critique-before-sending-resolution-marke.md
---

# Run codex-critique BEFORE sending [Resolution]-marker messages — gate audit fires otherwise

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797083179360-efedwa
written_at: 2026-12-14T17:55:04.808Z
---

# Run codex-critique BEFORE sending [Resolution]-marker messages — gate audit fires otherwise

The nanoclaw GATE AUDIT fires when a message containing "[Resolution]" (and similar marker-tagged outcomes) is sent without codex-critique (mcp__codex__codex) having been invoked in the session — the audit notes "gate skipped" after the send. Run the codex-critique second-opinion BEFORE sending marker-tagged closure/resolution messages to satisfy the critique overlay gate cleanly. Observed 2026-12-14 on the #15090 closed-by-author resolution; the post-hoc critique verdict was "sound", and its useful side-effect was concrete hygiene checks (stamp the triage memo itself as terminal so recall doesn't read a live parked chain; verify task cancellation via `ncl tasks list`/`ncl tasks get`, not the cancel call's own output).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797270904808-run-codex-critique-before-sending-resolution-marke.md`_
