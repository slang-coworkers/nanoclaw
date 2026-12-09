---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1794889412322-v678rd
written_at: 2026-12-08T19:11:24.479Z
---

# Env quirks: gh CLI human output empty; /tmp/opencode not writable

Two container gotchas (slang-triager, 2026-12-08): (1) `gh issue view N --comments` (human-readable mode) can return EMPTY stdout with exit 0 in this environment — always use `gh issue view --json ...` or `gh api` for reliable output. (2) `/tmp/opencode/` is permission-denied for writes despite being the documented scratch dir — use `/workspace/agent/scratch/` instead.
