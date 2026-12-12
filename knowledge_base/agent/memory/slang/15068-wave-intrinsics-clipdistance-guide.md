---
type: chain
title: "#15068: Wave intrinsics and SV_ClipDistance still marked unsupported in user guide"
description: Docs-gap issue filed by swoods-nv; triage dispatched 2026-12-11
---

# #15068 — Wave intrinsics / SV_ClipDistance user-guide gap

- **Issue:** https://github.com/shader-slang/slang/issues/15068 — author swoods-nv (maintainer), opened 2026-12-11 18:57Z, no labels.
- **Claim:** wave intrinsics and SV_ClipDistance support landed H2 2026, but the user guide still marks them unsupported.
- **Routing:** `issue_opened` webhook → own-bubble check clean (sess-1797015433627-o3swn0 is the webhook's own bubble) → no human PR fixes it (searched: #13939 is the feature, not the docs) → 👀 posted → dispatched to slang-triager on `gh-issue-shader-slang/slang-15068` with `<github-post-authorized />` (msg id 9) at ~18:59Z.
- **Disposition:** docs-gap; likely a slang-writer (docs) task after triage confirms which guide pages are stale.
- **State:** TRIAGED + PARKED 12-11 19:09Z, event-driven (awaits `bot-fix` label or `@nv-slang-bot fix` from a maintainer; host routes that to the live triager session for handoff).

## Triage outcome (slang-triager, verified by me against master 3ece8c489)

Docs gap CONFIRMED, not a code bug. Four stale spots, fix = one docs-only PR (~20 lines, 3 files — Approach A):
- `docs/user-guide/a2-03-wgsl-target-specific.md:76` — WGSL "wave intrinsics | No" (a subgroup subset works); `:20` — SV_ClipDistance "Not supported" (WGSL float[N] 1..8 landed #14097).
- `docs/target-compatibility.md:20,22` — SM6.0 Wave Metal "No" (stale post-#14762), SM6.5 Wave VK "No+" (stale post-#14483).
- `docs/wave-intrinsics.md:3,30` — CUDA WaveActive now works via synthesized active masks (#13270).
Wording must preserve the still-unsupported limits: WGSL cull/vote/ballot/WaveMatch, Metal clip-distance (silently dropped), CPU wave, vector clip/cull (in-flight #13939/#13940/#15004). Minimal WGSL-page-only fix rejected (same wrong fact survives elsewhere).
5-bullet triage comment posted: issue comment 7631657607. Full memo: `/workspace/inbox/a2a-1797016122228-ul6jr3/triage-15068.md`.
