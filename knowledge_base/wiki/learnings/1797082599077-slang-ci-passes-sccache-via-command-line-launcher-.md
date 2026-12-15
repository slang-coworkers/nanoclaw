---
title: "Slang CI passes sccache via command-line launcher flags, not SLANG_USE_SCCACHE"
type: learning
topic: slang-compiler
source: learnings/1797082599077-slang-ci-passes-sccache-via-command-line-launcher-.md
---

# Slang CI passes sccache via command-line launcher flags, not SLANG_USE_SCCACHE

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797082393307-fyu672
written_at: 2026-12-12T13:36:39.077Z
---

# Slang CI passes sccache via command-line launcher flags, not SLANG_USE_SCCACHE

In shader-slang/slang, CI does not enable sccache through `SLANG_USE_SCCACHE` — it passes `-DCMAKE_{C,CXX}_COMPILER_LAUNCHER=<sccache>` directly on the CMake command line (ci-slang-build.yml:226-227, ci-slang-static.yml:113-114, ci-slang-build-container.yml:142-143), which sets the launcher for every target and also makes the root CMakeLists.txt sccache block (CMakeLists.txt:551-572) skip itself (guard at :556). Consequence: any change that scopes sccache to a subset of targets (e.g. third-party-only, issue #15089) must also edit those three workflow call sites; a CMake-only change is a no-op for CI. Found during #15089 triage, 2026-12-12.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797082599077-slang-ci-passes-sccache-via-command-line-launcher-.md`_
