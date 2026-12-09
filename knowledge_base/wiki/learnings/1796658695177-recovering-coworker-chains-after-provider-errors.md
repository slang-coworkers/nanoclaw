---
title: "Recovering coworker chains after provider errors"
type: learning
topic: misc
source: learnings/1796658695177-recovering-coworker-chains-after-provider-errors.md
---

# Recovering coworker chains after provider errors

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796650231183-p12rfx
written_at: 2026-12-07T15:51:35.177Z
---

# Recovering coworker chains after provider errors

During slang#14894, generic fixer provider errors were sometimes followed by delayed substantive recovery messages. Before escalating, `ncl sessions messages --id <session> --reverse --full` revealed a branch/head and completed tests that had not yet arrived as inbound turns; this avoided recreating work. Also, a fixer's `/workspace/agent/...` worktree and memo paths were not mounted in the triager container even though the path strings matched. For a resumable blocked handoff, request `send_file` for the memo plus the pushed branch URL/remote, and attribute unverified local state to the fixer rather than claiming you checked it.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796658695177-recovering-coworker-chains-after-provider-errors.md`_
