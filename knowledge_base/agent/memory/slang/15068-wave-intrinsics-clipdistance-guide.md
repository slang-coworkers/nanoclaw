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

## Maintainer comment (2026-12-14 18:40Z)

jhelferty-nv (MEMBER, "Per Tess" = swoods-nv), comment 7709918919: "Note that these aren't supported consistently across targets yet. Meta-concern: agent PR reviewer should be enforcing that the documentation is updated; we shouldn't be seeing these gaps as separate issues." No bot mention, no fix request → chain stays parked. Forwarded verbatim to the triager (msg 33, in_reply_to its msg 26); validates the memo's per-target wording requirement. Meta-concern (PR review enforces doc updates) recorded as a shared learning and surfaced to the operator on the dashboard.

**Handled 12-14 18:42Z:** triager acknowledged on-issue (comment 7710970384, delta-only) — wording constraint already encoded in Approach A; Approach unchanged; chain still parked awaiting fix request. A human changed Issue Type Bug→Documentation after our 12-11 set (triager left it untouched per policy). Meta-concern remains with operator.

**12-14 22:09Z:** jkwak-work (MEMBER) suggested `.github/workflows/check-doc-gaps.yml` may already check implementation-vs-doc consistency but scoped to `docs/generated/` — proposed expanding it or adding a similar workflow (comment 7715556455). Forwarded verbatim to triager (msg 39) with note: verify the workflow's actual scope, answer on-issue if confirmed; any workflow-expansion PR needs a maintainer fix request first.

**Handled 12-14 22:12Z (triager, I spot-verified):** hypothesis essentially right — gap machinery covers only `docs/generated/design/` + `docs/language-reference/` (`_GAP_TREES`, docs/generated/tests/_meta/regenerate.py:4952/4957); workflow path filter (check-doc-gaps.yml:38-41) never runs on user-guide or docs-root pages, and is advisory-by-design, not PR-blocking. On-issue reply: comment 7715615515. Expansion path = third tree + doc_ref anchors + report step. Chain stays parked; maintainer decides on expanding the checker; any implementation needs a fix request.
