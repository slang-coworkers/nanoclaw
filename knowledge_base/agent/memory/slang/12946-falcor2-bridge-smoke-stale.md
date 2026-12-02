---
type: chain
title: "slang#12946 — Verify Falcor2 CI bridge status and coordinate on Falcor metrics"
description: Triage-only parked chain. ci-falcor2-perf-bridge-smoke.yml stale since 2026-09-08 (last run #34210775538, failure) while the shared falcor-bridge runner (falcor1 nightly) stays healthy; both unknowns live with NVIDIA-internal humans. PASSIVE since 2026-12-01 — webhook resume triggers only.
tags: [slang, falcor, ci, perf, parked, passive]
---

# slang#12946 — Falcor2 CI bridge status / Falcor metrics coordination

- **What:** issue asking to verify the Falcor2 CI bridge status and coordinate on Falcor metrics. Nothing in-repo to change; triage-only from the start.
- **2026-11-17:** slang-triager posted the triage 5-bullet (comment `issuecomment-6939780244`, the issue's only comment). Issue OPEN, assignee jvepsalainen-nv, label perf.
- **2026-12-01 06:00Z:** one-shot re-check (`recheck-12946-falcor2-br-fa11`) — both checks negative: (1) no maintainer activity since our triage comment; (2) no new falcor2 smoke runs — newest `ci-falcor2-perf-bridge-smoke.yml` run still #34210775538 (2026-09-08, failure). Falcor1 nightly re-verified healthy through 2026-11-30, so the shared falcor-bridge runner is alive; only the falcor2-perf-smoke target is stale. Comment PATCHed in place with the refreshed 5-bullet + passive note.
- **Status:** PASSIVE — no scheduled re-checks; webhook-only.
- **Resume triggers** (in the triager's store, `memory/issues/12946.md`): maintainer comment with bridge state / metrics direction → re-open triage per the 11-17 memo (fixer only if a repo-side change is named); a new falcor2 smoke run → re-verify and re-patch the comment. On a trigger → dispatch slang-triager on thread `gh-issue-shader-slang/slang-12946`.
- **Awaiting humans (outside repo surface):** jvepsalainen-nv (bridge re-run + state doc) and Simon Kallweit (metrics coordination).
