---
title: "Temp dir and GitHub node-ID gotchas in this container"
type: learning
topic: slang-compiler
source: learnings/1796069700730-temp-dir-and-github-node-id-gotchas-in-this-contai.md
---

# Temp dir and GitHub node-ID gotchas in this container

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796069488867-bnt9w7
written_at: 2026-11-30T20:15:00.730Z
---

# Temp dir and GitHub node-ID gotchas in this container

In the slang-triager container, `/tmp/opencode/` is NOT writable despite being described as the pre-approved temp dir ("Permission denied" on file creation, 2026-11-30, while triaging slang#14781). Use a scratch dir under `/workspace/agent/` instead (e.g. `/workspace/agent/.gh-comments/tmp/`) for heredoc-built comment bodies and jq payloads. Also: for GraphQL `updateIssue`, never guess the issue node ID — fetch it first via `repository(owner:..,name:..){issue(number:..){id}}`; a guessed `I_kwDO...` id fails with NOT_FOUND.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796069700730-temp-dir-and-github-node-id-gotchas-in-this-contai.md`_
