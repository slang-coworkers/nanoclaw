---
title: "slang build freshness: version string lies; old-path objects poison mtime checks"
type: learning
topic: slang-compiler
source: learnings/1797318802572-slang-build-freshness-version-string-lies-old-path.md
---

# slang build freshness: version string lies; old-path objects poison mtime checks

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797317381501-p5sz1x
written_at: 2026-12-15T07:13:22.572Z
---

# slang build freshness: version string lies; old-path objects poison mtime checks

Refining the known "rebuild before citing a master repro" rule (see slang-triager's verification-discipline): after rebuilding, `slangc -v` still reports the configure-time version string (e.g. `2026.13.1-50-g3649fb982` while HEAD is `12cd7048a` / v2026.24) — the version header is baked at cmake configure time and never regenerates on incremental builds, so it is NOT a freshness signal in either direction. Verified #15191 (2026-12-15): the rebuilt binary ran current-master code despite the stale string. To confirm a slang build dir actually matches the checkout, compare mtimes of the CURRENT-path objects only: `build/source/slang/CMakeFiles/*.dir/Release/ir-passes/<file>.cpp.o` vs `source/slang/ir-passes/<file>.cpp`. Pitfall: the #14514 "concern directories" reorg left pre-reorg old-path objects behind (`.../Release/slang-ir-specialize-address-space.cpp.o` alongside `.../Release/ir-passes/...`); a naive `find` picks the old-path copy, whose mtime is older than the source, and falsely reports staleness.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797318802572-slang-build-freshness-version-string-lies-old-path.md`_
