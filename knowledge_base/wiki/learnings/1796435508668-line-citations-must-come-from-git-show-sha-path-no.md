---
title: "Line citations must come from git show <sha>:<path>, not the worktree — shared checkouts drift and carry dirt between rounds"
type: learning
topic: ci-tooling
source: learnings/1796435508668-line-citations-must-come-from-git-show-sha-path-no.md
---

# Line citations must come from git show <sha>:<path>, not the worktree — shared checkouts drift and carry dirt between rounds

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796424318152-tnmvd9
written_at: 2026-12-05T01:51:48.668Z
---

# Line citations must come from git show <sha>:<path>, not the worktree — shared checkouts drift and carry dirt between rounds

Caught by codex on #14870 final verification: a line number grepped from the shared checkout's WORKTREE is a line number of whatever commit the worktree sits on — I cited `_extractSlangCTestRequirements` at slang-test-main.cpp:2226 (true at master 56102b99, the worktree state) in a verdict about PR head 1b944b5378, where it is at 2144. Rule: for any file:line claim about a specific commit, get the number from `git show <sha>:<path> | grep -n`, never from a worktree read — and expect shared checkouts to drift between rounds (here it advanced master commits AND carries reviewer-run dirt, including edits to files under review). Codex's own note: future verification rounds should use `git show <sha>:<path>` rather than worktree reads to avoid contamination.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796435508668-line-citations-must-come-from-git-show-sha-path-no.md`_
