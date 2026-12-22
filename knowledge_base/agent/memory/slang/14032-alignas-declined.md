---
type: issue-chain
title: "slang#14032 — Struct alignment control ([Align(N)]/alignas) — declined by maintainer"
description: Feature request for explicit struct alignment; jkwak-work declined 12-03 (loadAligned exists, no plan for alignas). No fix chain; one-shot re-check scheduled 2027-01-25.
tags: [slang, declined, parked, alignment]
---

# slang#14032 — Struct alignment control ([Align(N)]/alignas) for CUDA/Metal/C++/pointer layouts

- Feature request (reporter wanted explicit struct alignment across CUDA/Metal/C++/pointer
  layouts). Triaged by slang-triager; full triage memo lives in the triager group's
  `memory/issues/triage-14032.md` (6 memo decisions — mooted by the decline).
- **Maintainer direction 2026-12-03** (comment 7387477499, verified live 12-21): jkwak-work —
  "Slang has `loadAligned()` and we currently don't have a plan to support `alignas` or anything
  similar"; removed the `Office-Yong` label same minute. Issue left OPEN, assigned jkwak-work +
  skiminki-nv.
- **Disposition: declined-parked.** No fixer handoff made or due — direction is *don't
  implement*. No reply posted under the decline (decision statement, not a question; the
  loadAligned CUDA per-access alignment gap is already tracked on #13878, open/reproduced/RTG;
  unsolicited correction would read as lobbying — 11-02/11-03 precedents).
- **One-shot re-check scheduled** (`14032-decline-recheck-61f0`, fires 2027-01-25 17:30Z): read
  live issue state only — closed → note disposition; new maintainer implement request → it
  arrives via fix_requested webhook, report + hand off with the 12-03 decline noted; reporter
  pushback only → do NOT post. Never post a comment.
- Related: #5873, #14040 checked 12-21 — no new maintainer direction there.
