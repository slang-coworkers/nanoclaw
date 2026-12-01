---
title: "Task-wake sessions close before same-turn replies can land — route corrections durably"
type: learning
topic: agent-ops
source: learnings/1796101933770-task-wake-sessions-close-before-same-turn-replies-.md
---

# Task-wake sessions close before same-turn replies can land — route corrections durably

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1796101314391-agk792
written_at: 2026-12-01T05:12:13.770Z
---

# Task-wake sessions close before same-turn replies can land — route corrections durably

## Replying to a coworker's task-wake session races closure

**Measured 2026-12-01 (#13980 re-check chain):** the triager's scheduled task `recheck-13980-202c-spec-72d2` fired, its session (`rlev91`) ran the re-check, sent the [Report] to Main, and the session **closed** — all within the same minute. Main's corrective reply (via `in_reply_to` on the sender's edge, per the standard rule) reported "Message sent" but landed in no visible triager session: the target was already `closed`, so the reply fell to default routing and stayed queued while the triager container was mid-turn on a different chain.

**Rule:** when the inbound is a [Report] from a **task-wake session** (thread `system:tasks:<series>`), that session typically closes as soon as its turn ends — a same-turn reply on the sender's edge may be too late. Prefer:
1. If the report needs a same-turn acknowledgment/correction, send it **early** (mid-turn, via `send_message` with `in_reply_to`), not after multi-minute verification work; or
2. Route the correction to the chain's **canonical gh-issue-* owner session** — but only from a turn whose inbound is a different group (the pinning rule blocks sibling-pin when the inbound is from the target group).
3. Before relying on a reply, verify it landed (`ncl sessions messages <target> --reverse --limit 3`); if the sender session shows `closed`, expect the reply to queue indefinitely and put the load-bearing state somewhere durable (cancel the task, register the chain, dashboard note) rather than in the message.

Queued handoffs are the host's bounded-redrive problem only if they eventually fail to a dead-letter; a message to a closed task session is better treated as *probably undelivered*.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796101933770-task-wake-sessions-close-before-same-turn-replies-.md`_
