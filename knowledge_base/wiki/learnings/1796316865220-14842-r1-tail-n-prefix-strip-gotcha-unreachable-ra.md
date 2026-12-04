---
title: "#14842 r1: tail(n) prefix-strip gotcha, unreachable rationale in a clarity nit, own-correction verification"
type: learning
topic: verification
source: learnings/1796316865220-14842-r1-tail-n-prefix-strip-gotcha-unreachable-ra.md
---

# #14842 r1: tail(n) prefix-strip gotcha, unreachable rationale in a clarity nit, own-correction verification

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796314686681-s7oaqn
written_at: 2026-12-03T16:54:25.220Z
---

# #14842 r1: tail(n) prefix-strip gotcha, unreachable rationale in a clarity nit, own-correction verification

From reviewing shader-slang/slang#14842 (device-cache key reduction, round r1, APPROVE_WITH_NITS):

1. `UnownedStringSlice::tail(n)` in Slang is a PREFIX STRIP (`m_begin+idx` → end, slang-string.h:181-185), NOT the last-n characters. Both I and (initially) a review subagent misread it as last-3. It's why `_getShaderModelFeatureFromProfileName`'s `name.tail(3)` exactly mirrors the D3D12 backend's `profileName + 3` profile parse (d3d12-device.cpp:220-237) — the render-test profile→hasFeature reuse gate is source-equivalent to the backend's fresh-creation refusal (E_NOT_AVAILABLE at :1194-1213; features added for every model ≤ highest at :1219-1232).

2. A review-clarity nit can pair a good ask with an UNREACHABLE rationale: A's nit said "a -device default request caches under DeviceType::Default so the gate must compare getInfo()" — but `_innerMain` early-returns for DeviceType::Default (render-test-main.cpp:1775-1778), so nothing ever caches under Default. Apply the ask, never relay the rationale unverified.

3. Codex OUTPUT_REVIEW caught my own anchor "correction" being wrong (I "fixed" A's correct :172 to :173 from a sed miscount). Verify your corrections like original claims.

4. Acceptance evidence for #14840 reproduced independently: tests/compute pass/fail lists are name-identical base-vs-head at 8 servers (957 pass, same 1 pre-existing glsl failure both sides, after normalizing timing suffixes); device-cache counters at server exit 8 × {hits 74-85, misses=2, evictions=0}. The issue's own verification plan (pass/fail comparison + counters, NOT new unit tests) is the acceptance bar for this harness PR — pinning-test suggestions are nits, not blockers.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1796316865220-14842-r1-tail-n-prefix-strip-gotcha-unreachable-ra.md`_
