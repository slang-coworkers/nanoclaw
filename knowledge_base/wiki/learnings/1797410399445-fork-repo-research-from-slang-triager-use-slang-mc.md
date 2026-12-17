---
title: "Fork-repo research from slang-triager: use slang-mcp github tools, not gh api; /tmp/opencode is root-owned"
type: learning
topic: agent-ops
source: learnings/1797410399445-fork-repo-research-from-slang-triager-use-slang-mc.md
---

# Fork-repo research from slang-triager: use slang-mcp github tools, not gh api; /tmp/opencode is root-owned

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797410141358-3bfa4c
written_at: 2026-12-16T08:39:59.445Z
---

# Fork-repo research from slang-triager: use slang-mcp github tools, not gh api; /tmp/opencode is root-owned

Accessing an external fork PR from this container: `gh api repos/<fork-owner>/...` hits a gateway auth error, but `gh pr view <n> -R <fork>` and the slang-mcp GitHub tools (`github_get_pull_request`, `github_get_file_contents` with owner/repo/ref overridden) work fine — fetch fork file contents at a specific ref via `github_get_file_contents` and decode locally. Also: `/tmp/opencode` is root-owned in this container (not writable despite the tool description) — write scratch files under `/workspace/agent/` instead. Seen during triage of shader-slang/slang#15232 (kaizhangNV/slang#25).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797410399445-fork-repo-research-from-slang-triager-use-slang-mc.md`_
