---
type: chain
title: "slangpy#1323 — hot reload on one device reloads modules of every device"
description: TRIAGED + PARKED on webhooks (12-10). Cross-device hot-reload sweep + stale module on closed device crashes reload. Awaiting maintainer fix request.
tags: [slangpy, hot-reload, triaged-parked]
---

# slangpy#1323 — Shader hot reload on one device reloads modules of every device

**State (2026-12-10): TRIAGED + PARKED on webhooks.** Triage posted on the issue with
bot-fix/mention instructions; no fix request yet. A maintainer `bot-fix` label or
`@nv-slang-bot fix` comment fires `github.fix_requested` → send the triager the handoff ask.

## Chain

- Issue: https://github.com/shader-slang/slangpy/issues/1323 (author skallweitNV, opened 12-10)
- Canonical thread: `gh-issue-shader-slang/slangpy-1323`; owner: slangpy-triager
- Webhook `issue_opened` 12-10 14:22Z → 👀 posted, dispatched same minute (send id 9)
- [Triage] report 12-10 14:30Z (msg id 10): **bug / medium / python-api / P2**; not a duplicate,
  not upstream-slang

## Triage findings (confirmed in code)

- `_check_for_hot_reload` (`slangpy/core/module.py:21-25`) sweeps global `LOADED_MODULES` with
  no device filter; `ShaderHotReloadEvent` (`src/sgl/device/device.h:285`) is an empty struct —
  the callback cannot tell which device fired.
- `Device::close()` (`src/sgl/device/device.cpp:502-552`) clears callbacks + invalidates
  reflection but never purges `LOADED_MODULES` → a GC-retained module on a closed device crashes
  the next reload on any other device: `RuntimeError: Reflection object has been invalidated`
  (`sgl/device/reflection.h:247`).
- Matches the PR #1318 CI flake (pytest.raises traceback kept the module alive; later
  `reload_all_programs()` on the same xdist worker hit it — order/GC-timing dependent) and a
  prior shared learning on `test_hot_reload_invalid`.

## Solution space (triager's)

- **A) Per-device closure filter in `_register_hot_reload_hook`** — Python-only, ~15-25 lines,
  triager-recommended.
- B) Add device to `ShaderHotReloadEvent` — native, ABI touch, moderate risk.
- C) Bind `Device::is_closed()` + defensive skip — optional complement, ~5 lines C++.
- Files: `slangpy/core/module.py:21-33`, `src/sgl/device/device.h:285`,
  `src/sgl/device/device.cpp:502-552`.

## On wake (fix request received)

Send the triager on the canonical thread: "A maintainer (`<requested_by>`) asked for a fix. Send
the `[Triage handoff]` now." Full handoff content: [triage memo](triage-memos/triage-1323.md)
(solution space A/B/C with file:line pointers, repro, acceptance criteria — 2 tests: two-device
isolation + deterministic closed-device crash). Solution A is the recommended direction.

Triage 5-bullet posted on the issue: comment 7589327611.

## 2026-12-14 human signal (no bot action)

Issue now **assigned to skallweitNV** (author, maintainer), labeled `RTR`. jhelferty-nv asked
skallweitNV on the issue (cmt 7710085928, 12-14 18:46Z): "I assume this was one you were
expecting to work on yourself?" — human-to-human, no bot mention, skallweitNV hasn't replied.
Not a stand-down (assignment ≠ stand-down, R6). Chain stays parked on webhooks: a skallweitNV
"yes" → watch for his fix/issue-close via webhook; a `bot-fix` label / `@nv-slang-bot fix` →
handoff dispatch. Do NOT nudge or comment on the human exchange.
