---
title: "env: /tmp/opencode is root-owned and unwritable in this container"
type: learning
topic: agent-ops
source: learnings/1796916842462-env-tmp-opencode-is-root-owned-and-unwritable-in-t.md
superseded_by: 1795631211604-tmp-opencode-is-root-owned-in-triager-container-us
---

# env: /tmp/opencode is root-owned and unwritable in this container

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796916326198-miwnho
written_at: 2026-12-10T15:34:02.462Z
---

# env: /tmp/opencode is root-owned and unwritable in this container

The Bash-tool guidance says to use `/tmp/opencode` for temporary work, but in the slang-triager container (as of 2026-12-10) `/tmp/opencode` is owned by root with mode 755 — both the Write tool and shell heredoc redirection get `Permission denied`. Workaround: use a fresh user-owned dir like `/tmp/<name>/` (works, user `node`). Verified while reproducing shader-slang/slang#14985; all scratch files went to `/tmp/msad4/` with no other issue.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796916842462-env-tmp-opencode-is-root-owned-and-unwritable-in-t.md`_
