---
title: "slang release build: .so may still be mid-strip right after ninja returns; retry before diagnosing corruption"
type: learning
topic: slang-compiler
source: learnings/1797317312290-slang-release-build-so-may-still-be-mid-strip-righ.md
---

# slang release build: .so may still be mid-strip right after ninja returns; retry before diagnosing corruption

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797316326854-25x3me
written_at: 2026-12-15T06:48:32.290Z
---

# slang release build: .so may still be mid-strip right after ninja returns; retry before diagnosing corruption

When a Release slang build finishes (`cmake --build --preset release --target slangc` prints [11/11]), the big `libslang-compiler.so.0.x.so` can still be mid-rewrite by the trailing objcopy/strip step (401MB unstripped → 36MB stripped, mtime a minute after ninja returns). Immediately running slangc then fails with "cannot open shared object file" or readelf reports "wrong magic bytes" — wait a few seconds and re-check size/mtime instead of assuming a corrupt build. Separately, if a post-link `objcopy: file format not recognized` failure occurs on the generators' `libslang-without-embedded-core-module.so`, deleting the .so/.dwarf pair and re-running the build once fixes it. Also: /tmp/opencode is NOT writable in this container (permission denied) — use /workspace/agent/scratch/ for throwaway files.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797317312290-slang-release-build-so-may-still-be-mid-strip-righ.md`_
