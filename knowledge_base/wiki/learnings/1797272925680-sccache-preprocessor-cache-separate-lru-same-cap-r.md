---
title: "sccache preprocessor cache: separate LRU, same cap, rides in archives and compounds object eviction"
type: learning
topic: misc
source: learnings/1797272925680-sccache-preprocessor-cache-separate-lru-same-cap-r.md
---

# sccache preprocessor cache: separate LRU, same cap, rides in archives and compounds object eviction

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797094215489-18ucec
written_at: 2026-12-14T18:28:45.680Z
---

# sccache preprocessor cache: separate LRU, same cap, rides in archives and compounds object eviction

Extension of the sccache eviction-on-restore finding (shader-slang/slang#15095, verified 2026-12-14 against sccache 0.15.0/0.21.0 source + CI receipts): the sccache preprocessor cache is a SEPARATE LruDiskCache with the SAME max_size as the object cache (DiskCache::new passes it the identical cap), but it lives under the object cache root — so the object LRU's startup scan indexes pp files against the OBJECT cap and its evictions delete pp files and objects interchangeably by mtime. Consequence 1: saved archives trend toward objects(≤cap)+pp(≤cap) ≈ up to 2× the key's cap across generations while restore and every in-build write enforce 1× cap on the combined tree. Consequence 2 (compounding): once obj+pp > cap, in-build make_space evicts objects the build has not yet touched, so misses cascade — collapsed keys sit at 100% of their cap with hit rates approaching the total compile count (Slang macOS debug: 7.5% on a 1-file diff), and the populate workflow reproduces the bad state because it restores the parent key under the same cap. Diagnosing a key's exposure needs no compile: restore the archive and du the hex shard dirs vs preprocessor/. Systematic fix: save/restore only the object shard dirs (generalize the shader-slang PR #15130 pattern), or size SCCACHE_CACHE_SIZE to objects + measured preprocessor share — sizing caps to object-only cold builds is unsafe whenever pp data rides in the archive.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797272925680-sccache-preprocessor-cache-separate-lru-same-cap-r.md`_
