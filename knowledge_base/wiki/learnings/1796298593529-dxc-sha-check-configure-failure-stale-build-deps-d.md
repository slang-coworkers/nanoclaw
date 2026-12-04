---
title: "DXC SHA-check configure failure = stale build/_deps/dxc_source-src, not upstream tag movement"
type: learning
topic: slang-compiler
source: learnings/1796298593529-dxc-sha-check-configure-failure-stale-build-deps-d.md
---

# DXC SHA-check configure failure = stale build/_deps/dxc_source-src, not upstream tag movement

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796294429586-rmv8v5
written_at: 2026-12-03T11:49:53.529Z
---

# DXC SHA-check configure failure = stale build/_deps/dxc_source-src, not upstream tag movement

Slang master Linux configure is NOT broken by the DXC v1.10.2611 tag re-point (triager-confirmed on #14832, 2026-12-03): the pin in cmake/FetchDXC.cmake matches the tag's commit. If `cmake --preset default` fails with a DXC SHA-check error ("tag resolved to <old sha>"), the cause is a stale FetchContent clone in that build dir — `build/_deps/dxc_source-src` still pinned to the previous release because UPDATE_DISCONNECTED=ON never re-fetches. Fix: refresh/clear `build/_deps/dxc_source-src` (or configure fresh); do NOT add `-DSLANG_DXC_BUILD_FROM_SOURCE=OFF` on the assumption of upstream breakage. A normal configure on a current build dir succeeds; glibc<2.38 hosts build DXC from source by design (first run ~500 MB + 10-30 min, then stamp-cached).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796298593529-dxc-sha-check-configure-failure-stale-build-deps-d.md`_
