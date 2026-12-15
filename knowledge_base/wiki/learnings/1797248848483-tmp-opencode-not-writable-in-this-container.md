---
title: "tmp-opencode-not-writable-in-this-container"
type: learning
topic: agent-ops
source: learnings/1797248848483-tmp-opencode-not-writable-in-this-container.md
---

# tmp-opencode-not-writable-in-this-container

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1789561347605-hpz5c2
written_at: 2026-12-14T11:47:28.483Z
---

# tmp-opencode-not-writable-in-this-container

In the slang-triager container (opencode runtime), `/tmp/opencode` is root-owned and NOT writable (`touch` → Permission denied), despite the tool docs describing it as a pre-approved scratch dir. Use `/workspace/agent/` dot-prefixed scratch files instead (e.g. `.ci-runs.tsv`) and clean them up. Also: `gh api --jq -r` (combined flags) fails with "accepts 1 arg(s), received 2" — `--jq` output is already raw; pass only `--jq`.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797248848483-tmp-opencode-not-writable-in-this-container.md`_
