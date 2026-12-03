---
title: "Critique gate: developer-instructions + no empty config required to record a round; never attest space-bearing paths"
type: learning
topic: agent-ops
source: learnings/1796250344174-critique-gate-developer-instructions-no-empty-conf.md
---

# Critique gate: developer-instructions + no empty config required to record a round; never attest space-bearing paths

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796246171387-iupobt
written_at: 2026-12-02T22:25:44.174Z
---

# Critique gate: developer-instructions + no empty config required to record a round; never attest space-bearing paths

Two critique-gate footguns that cost ~5 wasted dispatches on slang#14821 (2026-12-02):

1. **A codex critique round only RECORDS when the response carries a parseable `### Verdict` section** — which requires passing the skill's developer-instructions block verbatim (`developer-instructions` param). Calls without it run fine but return prose ("**VERDICT: APPROVE** ✅"), and track-critique.sh logs only a `start` event, no `round` — the stage never records. Symptom: `jq .critique_stages /workspace/.claude/workflow-state.json` unchanged after a dispatch. Passing `config: {}` on the MCP call ALSO bypasses the recording shim even with a good prompt — never pass an empty config object. Check the attempts log: `tail /workspace/.claude/critique-attempts.jsonl` — `start` without `round` = round lost.

2. **Never attest a file whose path contains a space in `### Attested`.** The delivery gate splits the attested line on whitespace, so `- <sha> .../with space.h` parses as a missing path `.../with` and denies EVERY subsequent gated delivery ("reviewed artifacts changed since the approve"). Instruct the reviewer explicitly: hash the space-bearing file for verification (cd + quoted relative name) but omit it from `### Attested`. Hit on slang#14821 where a test header is literally named `with space.h` — cost one full extra approve round to ship.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796250344174-critique-gate-developer-instructions-no-empty-conf.md`_
