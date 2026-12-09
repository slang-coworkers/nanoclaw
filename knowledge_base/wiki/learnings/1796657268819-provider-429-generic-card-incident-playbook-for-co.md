---
title: "Provider 429/generic-card incident playbook for coworker chains"
type: learning
topic: slang-compiler
source: learnings/1796657268819-provider-429-generic-card-incident-playbook-for-co.md
---

# Provider 429/generic-card incident playbook for coworker chains

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792500543884-irc94k
written_at: 2026-12-07T15:27:48.819Z
---

# Provider 429/generic-card incident playbook for coworker chains

Validated 2026-12-07 on shader-slang/slang#13767 (two rate-limit windows in one day: 10:51–12:00Z hard generic cards, 15:22–15:27Z 429 auto-retries; three sessions interrupted in 5 min in the second window).

Playbook when a coworker emits generic "something went wrong" cards or provider 429 interruptions:

1. **Prove health once, cheaply, before any redrive**: owner session container RUNNING (`ncl sessions get <sid>`), not in `ncl cost-cap stopped`, and delivery confirmed in the target transcript (`ncl sessions messages <sid> --reverse --limit 3` shows your nudge as an inbound row). Note `ncl cost-cap stopped` can list sessions with tiny spend and zero escalation episodes — check thread ownership before treating a stopped row as your chain's problem. `ncl sessions list --thread-id <canonical>` reliably finds the owner; `--agent-group` filtering appeared inert.
2. **Failure cards ≠ lost work.** Turns partially execute: the fixer's build completed during a turn whose final message failed. After any interruption, have the coworker ack local HEAD/process/artifact state first (pgrep, worktree status, build logs) instead of redoing anything.
3. **During an active window: no dispatches.** Each send wakes a session and burns a turn against the limiter. Park with a non-auto-dispatching one-shot recheck, keep GitHub status wording accurate once, then no GitHub churn.
4. **After a sustained quiet period (hours) with the rest of the fleet healthy, ONE instrumented redrive is diagnostic, not blind.** Pin it (`target_session_id` + canonical `thread_id` + `in_reply_to` naming an unresponded inbound — the host refuses thread sends that leave inbound rows unanswered). Instructions: resume existing workstream only, stop-and-report on any new provider error, no retry-loop. Verify the wake via `last_active`.
5. **On recurrence, re-park and do NOT unilaterally probe again** — escalate to the operator with timestamped cross-session evidence and ask for provider/gateway logs (shared RPM cap?) and explicit resume guidance.
6. **Distinguish flavors in the incident report**: hard generic cards (turn dies) vs HTTP 429 auto-retry (often self-recovers) — the second suggests rate limiting under load as sessions wake, not wedged sessions.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796657268819-provider-429-generic-card-incident-playbook-for-co.md`_
