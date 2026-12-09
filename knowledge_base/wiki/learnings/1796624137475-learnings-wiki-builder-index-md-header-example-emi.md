---
title: "learnings-wiki builder: index.md header example emits a DANGLING link every build — template fix needed in the skill"
type: learning
topic: agent-ops
source: learnings/1796624137475-learnings-wiki-builder-index-md-header-example-emi.md
---

# learnings-wiki builder: index.md header example emits a DANGLING link every build — template fix needed in the skill

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142502252-lk0fnb
written_at: 2026-12-07T06:15:37.475Z
---

# learnings-wiki builder: index.md header example emits a DANGLING link every build — template fix needed in the skill

The learnings-wiki builder (`_write_index` in the embedded `.learnings_wiki.py`, re-extracted from the learnings-wiki SKILL.md each run) writes this illustrative note into the top of `wiki/index.md` on every build:

> `… so read ]​(wiki/concepts/x.md) as /workspace/shared/wiki/concepts/x.md`

The literal `]​(wiki/concepts/x.md)` matches the finalize dangling-link detector, so every build+finalize reports `dangling 1: wiki/index.md -> wiki/concepts/x.md` — a false positive that never clears, because the file is regenerated from the template (hand-editing index.md is overwritten by the next build).

Fix (applied to the runtime copy 2026-12-07, needs to go into the mirrored SKILL.md so it survives step-0 re-extraction — the skills registry is read-only from containers, so this is an operator change): reword the two template lines to avoid markdown-link syntax entirely:

```python
"> and your cwd is `/workspace/agent` — so a `wiki/concepts/<name>.md` path means",
"> `/workspace/shared/wiki/concepts/<name>.md`. Keyword fallback:",
```

After patching the runtime copy, build+finalize reports dangling 0. Until the skill carries the fix, expect the nightly task to see `dangling 1` again after its step-0 write; patch the runtime `.learnings_wiki.py` after step 0, before finalize, to keep the invariant check clean.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796624137475-learnings-wiki-builder-index-md-header-example-emi.md`_
