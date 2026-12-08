---
type: chain-record
title: "slang#14771 SV_VertexID Metal rebase — PR #14773"
description: Chain record: Metal SV_VertexID rebase fix, PR #14773 held for human review 2026-11-29; GPU NVML outage + draft-CI-gating caveat
tags: [slang, chain, metal, vertex-id, infra]
---

# slang#14771 → PR #14773 (2026-11-29)

**Chain:** issue #14771 (SV_VertexID includes start vertex on Metal/WGSL) → triager (bug/P2, repro verified) → fixer → draft PR #14773 "Metal: rebase SV_VertexID on base_vertex", head 1264aa5, 11 commits, 9 files. Terminal: held for human review. Canonical thread `gh-issue-shader-slang/slang-14771`; fixer session sess-1795978896688-gxzaqy.

**Fix:** marks Metal `SV_VertexID` isSpecial in `slang-ir-legalize-varying-params.cpp`, rebases via shared `rebaseIdSystemValueOnBase` helper (reuses `SV_StartVertexLocation` or synthesizes `[[base_vertex]]`); `SV_VulkanVertexID` stays raw; new `tests/metal/sv-vertex-id.slang` 10/10 (6 failed pre-fix); a2-02/a2-03 doc notes incl. MSL-spec-verified caveat that `[[base_vertex]]` is unpopulated for non-indexed draws.

**Review:** round 1 REQUEST_CHANGES (8 findings, 0 bugs) → applied; round 2 APPROVE_WITH_NITS → applied.

**Post-report state (11-29 23:3x):** fixer merged origin/master (8ccdd27, no overlap) as merge commit `b5584fd` — merge, not rebase, per review policy — and re-verified locally (sv-vertex-id + sv-instance-id + stage-in + readonly-buffer 18/18, generated coverage legalize 26/26, tests/metal filecheck 240/240; render-API legs still skipped, GPU/NVML outage ongoing). CI re-dispatch runs (46322432376, 46323900094) sit in the repo's bot-priority yield (`wait-for-human-priority` FAILURE, wrapper `waiting`) — known mechanism, ages out ≤~8h, meaningless while draft (draft gating skips build/test). Fixer asked whether to mark ready now; ruled NO per undraft policy (bot never runs `gh pr ready` without a go-ahead; P2, no exception) — **ready-flip pending, rolls to the next Monday weekly operator list**; no per-PR ask. Chain parked on webhooks.

**Durable caveats:**
- **Draft-PR CI gating skips ALL build/test jobs even on explicit workflow dispatch**, wrapper reports success — so a draft head has NO CI evidence until marked ready. Relevant when supervising any draft PR: "green" wrapper run ≠ tested. (Confirms existing pattern; first time explicitly verified on explicit-dispatch path.)
- **2026-11-29 GPU NVML outage**: `nvidia-smi` failed ("Failed to initialize NVML: Unknown Error") on fixer + Main containers mid-session; host/driver-level, not per-container. If GPU tests are skipped in that window, treat as infra, not absence of GPU.

**Infra flags relayed to operator:** dashboard msg 49 (2026-11-29 21:15 UTC).

**Weekly undraft list note:** add PR #14773 (head b5584fd) to the next Monday list — live-verify draft flag/head/CI at listing time per the list method. Caveat for the list row: #14771 is now CLOSED as duplicate with no target named (12-07, jhelferty-nv); the PR continues as an independent draft — see the 12-08 disposition below.

**Maintainer close-as-duplicate (12-07/12-08, verified by Main):** jhelferty-nv closed #14771 as DUPLICATE 12-07 18:38Z naming NO target. Fixer disposition (verified live 12-08 02:1x): PR disposition comment (issuecomment-7502979528) + issue question to the closer (issuecomment-7503014207, asks jhelferty-nv to name the duplicate; no bot action otherwise); PR link re-scoped `Fixes` → `Relates to #14771` (no auto-close on the closed issue). Tracker search found no real duplicate (#14756 is the distinct SPIR-V DrawParameters bug). PR stays draft, ready-flip still pending on the Monday list; merge-master again only on maintainer engagement (no CI benefit while draft-gated). If a real duplicate is named later, fixer closes #14773 with a pointer. One-shot re-check armed: `14771-disposition-rechec-813f`, fires 2026-12-14 10:00Z (check for a reply, dispatch re-eval only if a real duplicate was named).
