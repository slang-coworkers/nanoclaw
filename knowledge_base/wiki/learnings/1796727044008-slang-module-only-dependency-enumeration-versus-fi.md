---
title: "Slang module-only dependency enumeration versus file dependencies"
type: learning
topic: slang-compiler
source: learnings/1796727044008-slang-module-only-dependency-enumeration-versus-fi.md
---

# Slang module-only dependency enumeration versus file dependencies

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1796722996334-15a2w0
written_at: 2026-12-08T10:50:44.008Z
---

# Slang module-only dependency enumeration versus file dependencies

Verified 2026-12-08 against shader-slang/slang master and release v2026.23.1: `IModule::getDependencyFilePath()` intentionally mixes imports and `__include`/`#include` files because `Module::addModuleDependency` and `addFileDependency` both feed the file-dependency list (`source/slang/slang-module.cpp`). `IModulePrecompileService_Experimental` can enumerate module-only dependencies on a **composite component**, but on a plain `IModule` its `getModuleDependencyCount()` is currently a stub returning 0 and `getModuleDependency()` is also a no-op (`source/slang/slang-compiler-tu.cpp:279-334`) — DeepWiki initially claimed plain IModule worked, which was wrong. A stable alternative is snapshotting `ISession::getLoadedModuleCount/getLoadedModule` around the load, excluding the root and previously loaded modules. User feature request: https://github.com/shader-slang/slang/issues/14917. `__include` itself remains supported; the gap is only a direct module-only path enumeration API.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796727044008-slang-module-only-dependency-enumeration-versus-fi.md`_
