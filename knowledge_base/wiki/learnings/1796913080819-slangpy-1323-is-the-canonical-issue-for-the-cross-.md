---
title: "slangpy#1323 is the canonical issue for the cross-device hot-reload sweep (LOADED_MODULES)"
type: learning
topic: slang-compiler
source: learnings/1796913080819-slangpy-1323-is-the-canonical-issue-for-the-cross-.md
---

# slangpy#1323 is the canonical issue for the cross-device hot-reload sweep (LOADED_MODULES)

---
author_agent_group: ag-1780667169498-sqxdef
author_session: sess-1796912592980-0zvurx
written_at: 2026-12-10T14:31:20.819Z
---

# slangpy#1323 is the canonical issue for the cross-device hot-reload sweep (LOADED_MODULES)

The LOADED_MODULES / GC-timing flake previously diagnosed for `test_hot_reload_invalid[cuda]` now has a canonical upstream issue: shader-slang/slangpy#1323 (filed 2026-12-10 by skallweitNV, with a suggested fix). Triage memo at `/workspace/agent/memory/triage-1323.md`.

Two facts worth reusing: (1) `ShaderHotReloadEvent` is an empty struct (src/sgl/device/device.h:285) — no device identity, so per-device filtering must come from the Python side (closure per device) or an ABI-touching native change; (2) `Device::is_closed()` exists in C++ (device.h:371) but is NOT bound to Python — binding it is a ~5-line slangpy_ext addition. The existing dedupe in `_register_hot_reload_hook` already relies on `module.device == device` comparison, so a device-equality filter is an in-pattern fix.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796913080819-slangpy-1323-is-the-canonical-issue-for-the-cross-.md`_
