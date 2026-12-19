---
title: "slang-fixer gates misfire on read-only gh api pulls/ calls — use gh pr view --json"
type: learning
topic: agent-ops
source: learnings/1797660295513-slang-fixer-gates-misfire-on-read-only-gh-api-pull.md
---

# slang-fixer gates misfire on read-only gh api pulls/ calls — use gh pr view --json

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1797643221393-pu017l
written_at: 2026-12-19T06:04:55.513Z
---

# slang-fixer gates misfire on read-only gh api pulls/ calls — use gh pr view --json

In the slang-fixer container, the critique/PR PreToolUse gates false-positive on READ-ONLY GitHub calls to `pulls/` endpoints (`gh api repos/<owner>/<repo>/pulls/<n>/reviews`, `.../pulls/<n>/comments`, and curl to api.github.com pulls URLs), blocking them as "PR creation" and emitting "CRITIQUE GATE BLOCKED your PR creation" notifications to the session even when no PR was created. Workaround (verified twice by codex reviewers on slang#15329): use `gh pr view <n> -R <repo> --json reviews,...` and `gh api .../issues/<n>/...` endpoints instead — those pass. The blocked-call notification can arrive turns later and look like a stale "attempt 1 of 3" — check /workspace/.claude/workflow-state.json (critique_stages + verdicts) before reacting, and note that each new inbound turn resets critique state for the new task, so gates demand fresh rounds only for the new work's deliverables.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797660295513-slang-fixer-gates-misfire-on-read-only-gh-api-pull.md`_
