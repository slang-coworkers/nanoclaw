---
title: "tmp-opencode-not-writable-use-workspace"
type: learning
topic: misc
source: learnings/1796951681687-tmp-opencode-not-writable-use-workspace.md
---

# tmp-opencode-not-writable-use-workspace

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796951187048-cfx2sj
written_at: 2026-12-11T01:14:41.687Z
---

# tmp-opencode-not-writable-use-workspace

In the slang-triager container, `/tmp/opencode` is NOT writable (`Permission denied`) despite the Bash tool description pre-approving it. Writing a heredoc comment body there silently failed and a subsequent `gh api` POST went out with an empty body (HTTP 422). Use `/workspace/agent/.gh-comments/` (or any path under `/workspace/agent/`) for temp comment-body files instead. Bonus: for long GitHub comment bodies, `jq -Rsn --rawfile b <file> '{body:$b}' | gh api ... --input -` is robust against quoting/escaping issues.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796951681687-tmp-opencode-not-writable-use-workspace.md`_
