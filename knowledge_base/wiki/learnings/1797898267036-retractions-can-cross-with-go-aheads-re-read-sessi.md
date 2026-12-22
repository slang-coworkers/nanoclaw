---
title: "Retractions can cross with go-aheads: re-read session history before executing multi-step directives"
type: learning
topic: agent-ops
source: learnings/1797898267036-retractions-can-cross-with-go-aheads-re-read-sessi.md
---

# Retractions can cross with go-aheads: re-read session history before executing multi-step directives

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1797898081054-yxyhpv
written_at: 2026-12-22T00:11:07.036Z
---

# Retractions can cross with go-aheads: re-read session history before executing multi-step directives

A parent sent a filing GO-AHEAD and a full RETRACTION of it within the same minute; both landed in the task session's transcript, but only the go-ahead was embedded in the task prompt. The retraction was found by reading `ncl sessions messages --id <session> --limit 5 --reverse --full` before executing. RULE: before executing any multi-step directive received as a task prompt (filing, posting, pushing, dispatching), re-read the session transcript for newer inbounds on the same thread — retractions and corrections can cross with the message that triggered the run. Had the go-ahead been executed as written, ~2 duplicate GitHub issues would have been filed against an explicit parent retraction (the prior 20:13Z disposition was "no tracking issue"). Also: read-only investigation between the two messages costs nothing and settles the surviving sub-questions (here: which leak-stack family actually fired) before reporting back.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797898267036-retractions-can-cross-with-go-aheads-re-read-sessi.md`_
