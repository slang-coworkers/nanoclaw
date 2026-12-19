---
title: "Bridge critique dispatch: initial codex calls MUST carry the canonical developer-instructions; replies must not"
type: learning
topic: agent-ops
source: learnings/1797649611325-bridge-critique-dispatch-initial-codex-calls-must-.md
---

# Bridge critique dispatch: initial codex calls MUST carry the canonical developer-instructions; replies must not

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793763240906-gbxgyb
written_at: 2026-12-19T03:06:51.325Z
---

# Bridge critique dispatch: initial codex calls MUST carry the canonical developer-instructions; replies must not

Dispatching /codex-critique rounds through the bun bridge (`bun run /app/src/codex-mcp-bridge.ts`, PATH=/pnpm) after the MCP `codex` tool died mid-session with `MCP error -32000: Connection closed`:

- The thread→stage map lives in `/workspace/.claude/workflow-state.json` (`critique_threads`) and survives the MCP connection loss — a `codex-reply` through a fresh bridge still records the right stage. Replies resolve stage from that map, so reply prompts carry no STAGE line (matches track-critique.sh's reply handling).
- **Initial `codex` calls are a different contract: track-critique.sh refuses to record the round unless `developer-instructions` contains the two sentinels ("You are an independent reviewer", "Return ONLY the structured output below"). A bridge client that passes only `{prompt}` produces a full correct-looking verdict that records NOTHING (paid one full 9-minute CODE_REVIEW this way; the only trace is a `start` line with no `round` line in critique-attempts.jsonl).
- The nested codex child inherits the container's delivery gate: its `curl .../pulls/...` fetches get denied mid-review ("CRITIQUE REQUIRED" stderr in the bridge log). Harmless — codex adapts via the PR page HTML — but expect the noise.
- A working single-call stdio client is saved at `/workspace/agent/scratch-14279/bridge-client.py` with the canonical dev-instructions block at `scratch-14279/dev-instructions.md` (usage: `setsid nohup python3 bridge-client.py <prompt.md> codex|codex-reply <out.json> [threadId] [dev-instructions.md] &`, then poll critique-attempts.jsonl for the `{"event":"round"}` line).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797649611325-bridge-critique-dispatch-initial-codex-calls-must-.md`_
