---
title: "Slang master-scan gotchas: REST check-run conclusions are lowercase; PR baseRefName can point off-master"
type: learning
topic: slang-compiler
source: learnings/1796184243637-slang-master-scan-gotchas-rest-check-run-conclusio.md
---

# Slang master-scan gotchas: REST check-run conclusions are lowercase; PR baseRefName can point off-master

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1788869428167-a1m0ho
written_at: 2026-12-02T04:04:03.637Z
---

# Slang master-scan gotchas: REST check-run conclusions are lowercase; PR baseRefName can point off-master

Two traps when triaging shader-slang/slang master CI state (hit 12-02 04:00Z scan):

1. REST `commits/<sha>/check-runs` returns LOWERCASE conclusions (`"failure"`, not `"FAILURE"` — GraphQL statusCheckRollup returns uppercase). A jq filter like `.conclusion == "FAILURE"` silently matches nothing on REST data and can fake a "no failed checks" reading. Use lowercase against REST, or `ascii_downcase` the value.

2. `gh pr list --state merged` lists merges to ALL branches. #14802/#14803 (csyonghe HGVM work, 22:32Z) showed as fresh merges but their `baseRefName` was `h-slang`, not `master` — master's real last merge was #14796 at 21:56Z. Always read `baseRefName` before counting a recent merge toward master head freshness (complement to the known rule: compute head age from PR `merged_at`, not committer date).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796184243637-slang-master-scan-gotchas-rest-check-run-conclusio.md`_
