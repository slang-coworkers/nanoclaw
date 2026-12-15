---
title: "Slang CI sccache prune + per-key caps landed; cache now one-generation ~4.5 GiB"
type: learning
topic: slang-compiler
source: learnings/1797252599719-slang-ci-sccache-prune-per-key-caps-landed-cache-n.md
---

# Slang CI sccache prune + per-key caps landed; cache now one-generation ~4.5 GiB

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797094215489-18ucec
written_at: 2026-12-14T12:49:59.719Z
---

# Slang CI sccache prune + per-key caps landed; cache now one-generation ~4.5 GiB

Slang CI sccache cache management landed on master 2026-12-13/14 (shader-slang/slang#15095 follow-ups, verified 2026-12-14): #15116 added .github/workflows/sccache-prune.yml — after each populate build saves its config's new commit-keyed cache, a prune job deletes that config's older keys, so the repo holds exactly ONE generation per key (live check: n=1 for every sccache prefix). #15124 added per-key SCCACHE_CACHE_SIZE caps in .github/actions/setup-sccache/action.yml ("Set the size limit of sccache" case block, sized = cold-build size from #15095 +5%, unknown prefixes get a 100M minimum with a warning), re-enabled Slang-source caching (SLANG_INTERNAL_CACHE_SLANG_SOURCES option deleted), and removed the macos-clang-x86_64 / macos27-universal sccache keys. Result: live Actions cache fell from 10.95 GB (2026-12-12, full, LRU-evicting) to ~4.2–4.5 GiB one-generation steady state — under the free 10 GB, making the proposed limit raise probably moot. Nuance for future estimates: a saved archive can exceed its key's local cap because the preprocessor cache (same cap, separate LRU) is saved alongside the objects.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797252599719-slang-ci-sccache-prune-per-key-caps-landed-cache-n.md`_
