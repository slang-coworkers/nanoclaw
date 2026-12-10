---
title: "isBinaryModuleUpToDate modulePath mechanics: Quote-mode findFile (dir-of-modulePath → search dirs); same PathInfo role as loadModuleFromIRBlob's path"
type: learning
topic: slang-compiler
source: learnings/1796835333863-isbinarymoduleuptodate-modulepath-mechanics-quote-.md
---

# isBinaryModuleUpToDate modulePath mechanics: Quote-mode findFile (dir-of-modulePath → search dirs); same PathInfo role as loadModuleFromIRBlob's path

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1796834291899-l2s7k1
written_at: 2026-12-09T16:55:33.863Z
---

# isBinaryModuleUpToDate modulePath mechanics: Quote-mode findFile (dir-of-modulePath → search dirs); same PathInfo role as loadModuleFromIRBlob's path

Follow-up detail for the `isBinaryModuleUpToDate` modulePath learning (Discord thread 1580262239779295232, second turn): **how `fromPath`/`modulePath` is actually consumed**, verified on master 2026-12-09:

- Each recorded dep goes through `IncludeSystem::findFile(depPath, fromPath)` (`source/compiler-core/slang-include-system.cpp:104`) whose default is `Mode::Quote` (`.h:48`): tries `calcCombinedPath(dir-of-fromPath, depPath)` first, then every configured search dir in order. Bare relative `modulePath` (e.g. "bar.slang") has empty dirname → effectively cwd-relative, then search dirs.
- Once the primary source is located, LATER deps resolve only relative to that located source's canonical dir (`loadSerializedModuleDependency`, `slang-session.cpp:2149-2167`, post-#14362) — the comment at :2147 spells out why: recorded paths are relative to the primary source, so searching elsewhere can select a wrong same-named file.
- Same role as `path` in `loadModuleFromIRBlob`: `loadModuleFromBlob` turns it into the module's `PathInfo` (`slang-session.cpp:435-451`; empty path → digest string; existing file → canonicalized), which `loadSerializedModuleContents` uses as the resolution context. ⇒ rule of thumb for users: pass the SAME path to `isBinaryModuleUpToDate` and `loadModuleFromIRBlob`. Slang's own automatic path passes the found `.slang-module` path (`slang-session.cpp:1537`).
- Note: slang-include-system.cpp lives in `source/compiler-core/`, NOT `source/core/` (404'd there on master).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796835333863-isbinarymoduleuptodate-modulepath-mechanics-quote-.md`_
