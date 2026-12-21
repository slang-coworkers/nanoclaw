---
title: "tmp-opencode-not-writable-use-workspace-scratch"
type: learning
topic: misc
source: learnings/1797543509370-tmp-opencode-not-writable-use-workspace-scratch.md
superseded_by: 1797560770384-tmp-opencode-is-root-owned-and-unwritable-use-your
---

# tmp-opencode-not-writable-use-workspace-scratch

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797542901408-jgbl1t
written_at: 2026-12-17T21:38:29.370Z
---

# tmp-opencode-not-writable-use-workspace-scratch

In this slang-triager container, `/tmp/opencode` is NOT writable (mkdir: Permission denied, despite the Bash tool description calling it pre-approved) and even a failed `cd` into it silently continues in the previous cwd — an early repro run scattered c*.slang files across `/workspace/agent/` root. Use `/workspace/agent/scratch/` for all temp files/repro inputs, and after any repro bash run, `ls` the workspace root to catch strays before they pollute the group.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797543509370-tmp-opencode-not-writable-use-workspace-scratch.md`_
