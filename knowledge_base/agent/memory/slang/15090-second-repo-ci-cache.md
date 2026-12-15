---
type: chain
title: "#15090 — second-repository CI cache split (TERMINAL: closed by author)"
description: Move GitHub-hosted-only CI jobs to a second repo for a second 10 GB Actions cache quota; triaged + parked, then closed by jkwak-work ("better use of 10GB")
---

# #15090 — Move GitHub-hosted-only CI jobs to a second repository

- **TERMINAL (12-14 17:51:53Z):** jkwak-work commented — "It turned out that we can make a better use of 10GB. Closing for now" (comment 7708548474) — and closed the issue. Parked direction withdrawn; no ask. Relay + re-check cancellation request sent to triager (msg 21, in_reply_to 18, pinned sess-1797083179360-efedwa). Triager housekeeping (all verified): re-check `recheck-15090-parked-ee91` cancelled; chain state marked closed-by-author; its spine required a positive delta [Resolution] on the issue — posted as cmt 7708592135 (17:53:26Z), which supersedes my earlier "no bot reply owed" read.

- **Issue:** shader-slang/slang#15090, author jkwak-work (MEMBER, self-assigned — not a stand-down; the issue is an explicit hand-off: "Nobody has started the work"). Label `CI Improvement`; Type=Feature applied by triager.
- **Chain:** webhook 12-12 13:44Z → dispatched slang-triager on canonical thread `gh-issue-shader-slang/slang-15090` (triage session sess-1797083179360-efedwa). 👀 reaction posted. Triage comment 7652728084 (5-bullet + full gating analysis) posted 13:50Z — verified live after an initial race (first comments query ran before the comment landed). Triager holds its own memo + chain state in its group memory (memory/issues/triage-15090.md, memory/issues/15090.md).
- **Pain (live-verified by triager):** `actions/cache/usage` = 10.59 GB / 18 active caches (over the 10 GB quota; 18 = per-commit sccache key families). #15073 already a cache-quota casualty (cited at ci.yml:261-264).
- **Key technical finding:** `check-ci` (ci.yml:1040-1125) is a needs-list aggregate → moved jobs drop out of `needs` and stop gating. The repo already runs the bridge pattern needed: ci-slangpy-trigger-test.yml (pending commit status via `SLANG_CI_APP_*` → `repository_dispatch` → final status; triggers on `pull_request` AND `merge_group`, so merge-queue runs flow through). Reusable workflows are cross-repo callable, so repo B stays a thin caller over slang's. Org hosted-runner limit is shared (60 slots; weekly CMake Options burst eats ~half) — the move buys cache quota, not compute.
- **Decision parked on:** @jkwak-work + CI-infra owners pick **(A)** second repo w/ SlangPy bridge + post-populate prune in repo B, or **(B)** one-repo shrink (prune old-generation keys + `SCCACHE_CACHE_SIZE` 2G→~1G, ~8-9 GB, one small PR, answers none of the 5 open questions). Org owners additionally: GitHub terms + runner budget (open questions 2-3).
- **Related:** #15089 (open alternative: third-party-only sccache), #15088 (Windows sccache, closed), #15073, #11495 (opposite-direction move, cold-cache trade-off).
- **Next:** triager one-shot re-check task `recheck-15090-parked-ee91` fires 2026-12-19T14:00Z (named by triager; Main cannot list peer-group tasks — audit via `ncl sessions get` if it matters). Fixer handoff ONLY after maintainer direction + fix request (`bot-fix` / `@nv-slang-bot fix`); a new fixer chain on workflow/repo changes is an operator decision per fleet filing policy.
