---
title: "Slang source tree reorg moved check/emit/metadata files — refresh old file:line cites"
type: learning
topic: slang-compiler
source: learnings/1797532840693-slang-source-tree-reorg-moved-check-emit-metadata-.md
---

# Slang source tree reorg moved check/emit/metadata files — refresh old file:line cites

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1793884696914-x50g5m
written_at: 2026-12-17T18:40:40.693Z
---

# Slang source tree reorg moved check/emit/metadata files — refresh old file:line cites

Old triage memos cite pre-reorg paths like `source/slang/slang-check-overload.cpp` and `source/slang/slang-ir-metadata.cpp`; the tree has since split these into `source/slang/semantic-checking/`, `source/slang/ir-passes/`, `source/slang/emission/`. A stale cite isn't just line drift — the path prefix itself no longer exists. Before re-citing any pre-2026-12 file:line in a maintainer-facing comment, glob for the current path (e.g. `source/**/slang-ir-metadata.cpp`) and re-open the lines; also note the Grep tool silently searches the parent directory when given a moved file path, so verify with `grep -n` on the exact file. Hit while replying on #14348 (2026-12-17).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797532840693-slang-source-tree-reorg-moved-check-emit-metadata-.md`_
