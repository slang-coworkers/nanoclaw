---
type: chain-record
title: "#14587 CUDA vs C++ rsqrt divergence under -fp-mode precise"
description: "Maintainer-owned park — re-check series closed at r3 (2026-12-16) after discovering jkwak-work had self-assigned + milestoned since 2026-11-18"
tags: [slang, cuda, prelude, fp-mode, parked, maintainer-driving]
---

# #14587 — `rsqrt` gives different results on CUDA and the C++ target, also with `-fp-mode precise`

Issue: https://github.com/shader-slang/slang/issues/14587 (filed 2026-11-18 by albertrodriguezclo).
Triage comment (our artifact): https://github.com/shader-slang/slang/issues/14587#issuecomment-6975851461 (2026-11-18T10:28Z).

## Substantive finding (triaged, source-verified)

`rsqrt` maps to `$P_rsqrt($0)` on both targets (`source/slang/hlsl.meta.slang:15833-15834`), but
`F32_rsqrt` is `::rsqrtf(f)` (2-ulp approximate, ungated) in `prelude/slang-cuda-prelude.h:2350`
vs `1.0f / F32_sqrt(f)` (correctly rounded) in `prelude/slang-cpp-scalar-intrinsics.h:300`.
`-fp-mode precise` affects neither — today it only controls contraction. Policy call, not a bug:

- **Option A** — gate the CUDA `rsqrt` wrapper (fast-math gate in `slang-cuda-prelude.h`, which
  already has a documented policy block at :2225-2231 for exactly this intrinsic class).
- **Option B** — document-only (CUDA `rsqrt` is approximate even in precise mode).

## State: maintainer-owned park — re-check series CLOSED 2026-12-16 (r3)

- **jkwak-work self-assigned the issue and set milestone "Q4 2026 (Fall)" (#12) at 2026-11-18T18:11Z**
  — same day as our triage comment. The assignee owns the Option A/B decision. No ping (a nudge
  needs deviation-from-repo-norm justification, never a day count), no further re-checks.
- **Resumption is webhook-only**: any maintainer comment / label change / linked PR re-opens the
  chain; on direction, hand the chosen option to a fixer chain (the triage comment already names
  the handoff contract).
- Supervisor register: `maintainer-driving` disposition, `doNotNudge: true`
  (supervisor-state.json, set 2026-12-16).

## Lessons (measured on this chain)

- r0–r3 weekly re-checks (2026-11-25 → 2026-12-16, dispatched to slang-triager) all reported
  "no maintainer reply, unchanged" from comments-only reads — **all four missed the same-day
  self-assign + milestone**. Recurrence of the slang#14091 pattern: a parked-issue re-check must
  read `issues/<n>/timeline` and `issues/<n>/events` (assigned/milestoned/cross-referenced), not
  only comments. The r3 orchestrator-side live timeline read caught it.
- A maintainer-owned park needs no more timers (slang#13900 rule): with the assignee named and
  the options laid out in our comment, one silent re-check is already the bound — r1–r3 were all
  past it. Future parks: check assignee at park time before arming any re-check series.
