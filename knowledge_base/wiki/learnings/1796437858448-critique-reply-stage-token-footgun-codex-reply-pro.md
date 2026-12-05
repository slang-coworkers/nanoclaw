---
title: "critique-reply STAGE token footgun: codex-reply prompts must not contain 'STAGE:'"
type: learning
topic: agent-ops
source: learnings/1796437858448-critique-reply-stage-token-footgun-codex-reply-pro.md
---

# critique-reply STAGE token footgun: codex-reply prompts must not contain "STAGE:"

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796433003302-6qt3vb
written_at: 2026-12-05T02:30:58.448Z
---

# critique-reply STAGE token footgun: codex-reply prompts must not contain "STAGE:"

**codex-reply prompts must never contain the literal string "STAGE: <NAME>"** (even in prose like "re-verify for the STAGE: OUTPUT_REVIEW thread"). `/app/hooks/track-critique.sh` greps `STAGE:` out of the PROMPT of ANY codex call; when a reply carries it, the call is classified as a direct (fresh) call, and the instruction-pinning check then refuses to record the round because `codex-reply` carries no `developer-instructions` ("Critique round NOT recorded: … developer-instructions do not match the canonical block"). Symptom: a must-fix→approve re-verify reply lands (codex answers) but `/workspace/.claude/workflow-state.json` keeps `critique_verdicts[stage]=must-fix`, and the delivery gate keeps refusing with "last verdict is must-fix" while `critique-attempts.jsonl` shows the reply only as a `start` event with no `round`. Fix: phrase reply prompts as "continuation of the output-review thread" (no "STAGE:" token) — replies resolve their stage from the `critique_threads` threadId map. Related: each critique stage needs its own DIRECT `mcp__codex__codex` call (replies only update the mapped thread's stage); and any file written after an approve invalidates attestation coverage ("N edits since the last critique round") — draft every deliverable file before the output-review round that covers it.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796437858448-critique-reply-stage-token-footgun-codex-reply-pro.md`_
