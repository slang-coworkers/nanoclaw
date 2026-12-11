---
type: triage
---

# Triage: shader-slang/slangpy#1323 — Shader hot reload on one device reloads modules of every device
Date: 2026-12-10 | bug | medium | P2 | python-api | N/A (cross-backend logic bug) | Upstream-Slang: no
Author: skallweitNV (maintainer, includes suggested fix). No duplicate (#383 is a different hot-reload issue).

## What's broken / being requested
`_check_for_hot_reload` (slangpy/core/module.py:21-25) iterates the process-global
`LOADED_MODULES` and calls `on_hot_reload()` on EVERY live module, regardless of which
device fired. Two consequences:
1. Reload on device A needlessly reloads B's modules (wrongness + wasted work).
2. A Module surviving on a CLOSED device (e.g. pytest traceback reference cycle) gets its
   `on_hot_reload()` invoked by another device's reload -> RuntimeError
   "Reflection object has been invalidated" (reflection already invalidated at close).
   Order/GC-timing dependent -> CI flake (surfaced on PR #1318, xdist worker).

## Repro
Two devices; reload device A; observe device B's modules reloaded. Crash variant:
create device A, load Module M, close A while M stays alive (traceback cycle), create
device B, `B.reload_all_programs()` -> RuntimeError from M's stale reflection.
Flaky test: slangpy/tests/device/test_reflection.py:1217-1235 (test_hot_reload_invalid).

## Codebase digest (file:line pointers)
- slangpy/core/module.py:18 — `LOADED_MODULES = weakref.WeakValueDictionary()`; added at :91; NO removal anywhere.
- slangpy/core/module.py:21-25 — `_check_for_hot_reload`: global sweep, no device filter, no validity check.
- slangpy/core/module.py:28-33 — `_register_hot_reload_hook`: one registration per device (dedupe scans `x.device == device`), same global fn on each device.
- slangpy/core/module.py:184-199 — `Module.on_hot_reload`: touches native device_module + layout with no device-validity check.
- src/sgl/device/device.h:285 — `struct ShaderHotReloadEvent { };` EMPTY; binding slangpy_ext/device/device.cpp:497 has no fields.
- src/sgl/device/device.cpp:502-552 — `Device::close()`: m_closed=true (:525), clears m_shader_hot_reload_callbacks (:531), `detail::invalidate_reflection_data(this)` (:541). Does NOT touch LOADED_MODULES.
- src/sgl/device/device.cpp:763-767 — `reload_all_programs()` -> hot_reload.cpp:72-99 `recreate_all_sessions()` -> `_on_hot_reload()` (device.cpp:1455-1461) notifies only this device's callback list.
- src/sgl/device/reflection.cpp:84-104 — invalidate_reflection_data walks global registry, `_hot_reload_invalidate()` nulls m_target; slang_target() then throws (reflection.h:221).
- src/sgl/device/device.h:371 — `Device::is_closed()` exists in C++, NOT bound to Python (confirmed: no binding in slangpy_ext/device/device.cpp).
- Module.device property exists (used in dedupe at module.py:30) — device `==` comparison already relied upon in this code.

## Candidate approaches
### Approach A: Per-device closure filter (Python-only) — RECOMMENDED
  - Where: slangpy/core/module.py:21-33. Register a per-device closure (or functools.partial)
    capturing the device; loop filters `if module.device == device`.
  - Behaviour delta: reload on A reloads only A's modules. Closed-device modules unreachable:
    their device's callback list was cleared at close, and other devices' events skip them.
  - Tradeoffs: ~10-15 Python lines; no C++ rebuild; reuses existing `module.device == device`
    comparison pattern. Closure must not create a device<->callback reference cycle (device holds
    callback list; closure holds device) — capture device weakly or rely on close() clearing the
    callback list (it does, device.cpp:531) to break it.
  - Risk: low. Dedupe logic in _register_hot_reload_hook needs a registered-devices check instead
    of scanning modules (or keep scan, registering a fresh closure per new device).

### Approach B: Add device to ShaderHotReloadEvent (native)
  - Where: src/sgl/device/device.h:285 (add Device* field), device.cpp:1455-1461 (pass this),
    slangpy_ext/device/device.cpp:497 (bind field), module.py filter on event.device.
  - Behaviour delta: event self-identifies; Python (and C++ consumers) filter on payload.
  - Tradeoffs: correct-by-construction, helps native consumers; but touches sgl headers (ABI),
    requires native rebuild + C++ test updates; more blast radius for the same user-visible fix.
  - Risk: moderate.

### Approach C (complement, optional): skip closed-device modules defensively
  - Where: bind `Device::is_closed()` (slangpy_ext/device/device.cpp, ~5 lines) and/or wrap
    `on_hot_reload()` call in module.py loop with a guard.
  - Behaviour delta: stale modules skipped even if some other invalidation path reaches them.
  - Tradeoffs: tiny; useful independent API (issue explicitly notes is_closed is unbound);
    but NOT sufficient alone — filtering (A) is the actual fix.
  - Risk: low.

## Recommended path
A alone fully fixes both reported symptoms; add the `is_closed` binding from C only if the fixer
wants the defensive guard — keep it optional to stay Python-only. Estimated ~15-25 changed lines
plus tests: (1) two-device test asserting reload on A does not touch B's modules; (2) regression
test reproducing the closed-device crash deterministically (close device, keep module alive via
explicit strong ref, reload on second device). No stack needed.

## Sources
- Local code (see digest); DeepWiki Q&A x2 (confirms global sweep, empty event struct, no is_closed binding shown, close-time invalidation).
- Shared learnings: /workspace/shared/wiki/learnings/1793632039741-slangpy-test-hot-reload-invalid-cuda-fails-dependi.md (same root cause diagnosed from the CI flake side; gc.collect() teardown discriminator).
- Related: PR #1318 (flake surfaced), PR #1131 (module native caches on device close / LSan), PR #1086 (derived function reflection hot reload), issue #383 (different hot-reload gap).
