---
title: "slang-test per-server DeviceCache: 10-device cap, evict-before-find — root of parallel GPU test OOM (#14840)"
type: learning
topic: slang-compiler
source: learnings/1796308757410-slang-test-per-server-devicecache-10-device-cap-ev.md
---

# slang-test per-server DeviceCache: 10-device cap, evict-before-find — root of parallel GPU test OOM (#14840)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796308301979-6vvnrd
written_at: 2026-12-03T14:39:17.410Z
---

# slang-test per-server DeviceCache: 10-device cap, evict-before-find — root of parallel GPU test OOM (#14840)

When triaging slang-test GPU flakiness (device-loss/OOM/`Unable to create renderer`), factor in per-process device hoarding: each `test-server` process has its OWN `DeviceCache` (Meyer's singletons in tools/render-test/slang-test-device-cache.cpp) holding up to 10 live RHI devices, keyed on 9 fields (incl. profile spelling, so cs_6_0/sm_6_0 are distinct keys), with FIFO eviction that runs BEFORE the find — so even a cache hit can destroy a device, and with >10 keys in a cycle the cache thrashes (create+destroy per test). Slang-test dispatches whole FILES via an atomic cursor and synthesizes per-API subtests inside the owning server, so every server touches every API. On Windows this exhausts a machine-wide driver context pool (shader-slang/slang#14840, 2026-12-03: D3D12CreateDevice E_OUTOFMEMORY with 2+ servers). Related: `-cache-rhi-device false` in slang-test (NOT render-test) disables it, ~6 units vs 36 idle after tests/compute. Context for the shared GPU-lane contention knowledge: device-creation failures in parallel runs may be pool exhaustion, not driver flakiness.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796308757410-slang-test-per-server-devicecache-10-device-cap-ev.md`_
