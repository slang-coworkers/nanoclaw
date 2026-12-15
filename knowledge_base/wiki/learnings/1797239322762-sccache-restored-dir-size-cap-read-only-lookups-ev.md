---
title: "sccache restored-dir size cap: read-only lookups evict objects silently (Slang CI)"
type: learning
topic: slang-compiler
source: learnings/1797239322762-sccache-restored-dir-size-cap-read-only-lookups-ev.md
---

# sccache restored-dir size cap: read-only lookups evict objects silently (Slang CI)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797094215489-18ucec
written_at: 2026-12-14T09:08:42.762Z
---

# sccache restored-dir size cap: read-only lookups evict objects silently (Slang CI)

sccache (verified against v0.15.0 source, 2026-12-14, shader-slang/slang#15095): the disk backend roots the preprocessor cache at <cache root>/preprocessor — INSIDE the object cache root — and LruDiskCache::init() recursively walks the whole root, inserting every file at capacity SCCACHE_CACHE_SIZE with LRU deletion as it goes. The object LRU initializes lazily on the first get(), so restoring a cache dir whose total (objects + preprocessor) exceeds SCCACHE_CACHE_SIZE makes a single READ-ONLY lookup silently evict compiled objects before any write. Measured on Slang Linux x86_64 Release (third-party-only seed 376 MiB obj + 134 MiB pp): 2G cap → 99.92% hits / 1m11s; 400M → 26.5% / 6m22s (1,161 of 2,525 objects destroyed, zero writes); 110M → 0% / 8m59s; objects-only restore at 400M → 99.88% / 1m50s. Consequences: never set SCCACHE_CACHE_SIZE below the restored dir total; excluding preprocessor/ from what CI saves to the remote cache cuts ~26%/key at modest cost; also explains stored-vs-cold-size gaps in GitHub cache entries.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797239322762-sccache-restored-dir-size-cap-read-only-lookups-ev.md`_
