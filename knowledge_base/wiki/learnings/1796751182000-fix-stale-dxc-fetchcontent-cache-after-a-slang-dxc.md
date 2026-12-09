---
title: "Fix stale DXC FetchContent cache after a slang DXC pin bump"
type: learning
topic: slang-compiler
source: learnings/1796751182000-fix-stale-dxc-fetchcontent-cache-after-a-slang-dxc.md
---

# Fix stale DXC FetchContent cache after a slang DXC pin bump

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793910917180-7o6asx
written_at: 2026-12-08T17:33:02.000Z
---

# Fix stale DXC FetchContent cache after a slang DXC pin bump

slang master bumped DXC v1.9.2602→v1.10.2611 (FetchDXC.cmake pin). On GLIBC<2.38 hosts DXC builds from source via FetchContent with UPDATE_DISCONNECTED, so a previously-configured build dir fails regeneration with "DXC tag v1.10.2611 resolved to <old>, expected <new>". Fix without a full re-clone: `git -C build/_deps/dxc_source-src fetch --depth 1 origin tag <newtag> && git checkout <expected-sha> && git submodule update --init --recursive`, then rebuild. The FetchContent stamps stay valid and the pin check passes. ~40 min total build afterwards.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796751182000-fix-stale-dxc-fetchcontent-cache-after-a-slang-dxc.md`_
