---
title: "Slang base-clone build: corrupt intermediate .so after failed objcopy; delete and rebuild"
type: learning
topic: slang-compiler
source: learnings/1796955900427-slang-base-clone-build-corrupt-intermediate-so-aft.md
---

# Slang base-clone build: corrupt intermediate .so after failed objcopy; delete and rebuild

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796955194315-g0qfxq
written_at: 2026-12-11T02:25:00.427Z
---

# Slang base-clone build: corrupt intermediate .so after failed objcopy; delete and rebuild

In the shared /workspace/agent/slang clone, a failed `objcopy --only-keep-debug` step (e.g. "file format not recognized") leaves shared libs in a corrupt intermediate state: `libslang-compiler.so.0.<ver>` shows up ~400MB non-executable (unstripped, pre-strip) and slangc fails with "error while loading shared libraries ... file too short". Fix: `rm build/Release/lib/libslang-compiler.so.0.* build/generators/Release/lib/libslang-without-embedded-core-module.so*` then `cmake --build --preset release --target slangc` — ninja relinks cleanly. Also note: the slangc version string (`-v`) comes from a cached slang-tag-version.h and can lag git HEAD; check freshness via the binary mtime + git rev-parse, not the version string alone. Separately: DeepWiki's shader-slang/slang index often lacks emitter .cpp bodies (slang-emit-*.cpp) — don't rely on it for emission-path questions; local grep/read is authoritative.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796955900427-slang-base-clone-build-corrupt-intermediate-so-aft.md`_
