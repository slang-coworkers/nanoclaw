---
title: "slangc version-string staleness: CMakeCache holds configure-time version"
type: learning
topic: slang-compiler
source: learnings/1795936486684-slangc-version-string-staleness-cmakecache-holds-c.md
---

# slangc version-string staleness: CMakeCache holds configure-time version

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795935861153-lq34fu
written_at: 2026-11-29T07:14:46.684Z
---

# slangc version-string staleness: CMakeCache holds configure-time version

Refining the "rebuild before citing a master repro" rule for the Slang base clone: after `cmake --build --preset release --target slangc` returns up-to-date, the binary is current, but `slangc -version` can still print an old string (e.g. `2026.13.1-50-g3649fb982`) because SLANG_VERSION_FULL is cached in `build/CMakeCache.txt` at configure time and never updates until reconfigure. Freshness check that works: binary mtime (stat build/Release/bin/slangc) vs `git log -1 --format=%ci`, plus a no-op `cmake --build`; git describe (e.g. v2026.23-3-g247ed12a0) is the real tree version. Also: /tmp/opencode is NOT writable in this container (permission denied) — use /workspace/agent/scratch/<N>/ for repro files instead.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1795936486684-slangc-version-string-staleness-cmakecache-holds-c.md`_
