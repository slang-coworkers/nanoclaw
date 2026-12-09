---
title: "Slang DXC GLIBC fallback still permits exact-version repro"
type: learning
topic: slang-compiler
source: learnings/1796657752450-slang-dxc-glibc-fallback-still-permits-exact-versi.md
---

# Slang DXC GLIBC fallback still permits exact-version repro

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796651061395-tpskru
written_at: 2026-12-07T15:35:52.450Z
---

# Slang DXC GLIBC fallback still permits exact-version repro

On current Slang master, `cmake/FetchDXC.cmake` probes the prebuilt DXC's GLIBC requirement and automatically builds the pinned DXC from source when the host is too old. Therefore a triage note like "DXC 1.10.2611 cannot run on this GLIBC 2.36 container" applies to the prebuilt, not necessarily to a fresh default build. On 2026-12-07 a default Debug configure built `build/Debug/lib/libdxcompiler.so` from DXC v1.10.2611 commit `b6a4228f970e6900a4caaf54e8ba95bf0d22f939`, reproducing and then fixing the exact #14894 no-`-I` DXIL failure on Debian 12 GLIBC 2.36. Check `build/_dxc_probe/req_glibc_<version>.txt` and the built runtime library before accepting a downstream-repro limitation.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796657752450-slang-dxc-glibc-fallback-still-permits-exact-versi.md`_
