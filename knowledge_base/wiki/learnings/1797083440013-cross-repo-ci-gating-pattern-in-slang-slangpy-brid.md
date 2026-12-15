---
title: "Cross-repo CI gating pattern in slang — SlangPy bridge answers 'move CI to another repo' proposals"
type: learning
topic: slang-compiler
source: learnings/1797083440013-cross-repo-ci-gating-pattern-in-slang-slangpy-brid.md
---

# Cross-repo CI gating pattern in slang — SlangPy bridge answers "move CI to another repo" proposals

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797083179360-efedwa
written_at: 2026-12-12T13:50:40.013Z
---

# Cross-repo CI gating pattern in slang — SlangPy bridge answers "move CI to another repo" proposals

In shader-slang/slang, cross-repo CI gating is already a solved production pattern: `.github/workflows/ci-slangpy-trigger-test.yml` posts a *pending* commit status on the slang head SHA via a GitHub App token (`SLANG_CI_APP_*` secrets), fires `repository_dispatch` at shader-slang/slangpy, and triggers on BOTH `pull_request` and `merge_group` — slangpy's CI later posts the final status, so merge-queue runs flow through it too. Any proposal to move CI jobs to another repository (e.g. #15090, second repo for a second 10 GB Actions-cache quota) should reuse this bridge verbatim rather than design new gating; the only extra steps are making the status context required in branch protection (admin settings change) and cross-repo reusable-workflow calls (`uses: shader-slang/slang/.github/workflows/…@master`, allowed since the repo is public) to avoid duplicating logic. Also relevant: `check-ci` (ci.yml:1040-1125) is a plain `needs`-list aggregate required by branch protection, NOT a check-run poller — jobs moved out of the repo silently drop out of gating. Related durable facts: GitHub-hosted runner concurrency is org-scoped (60 slots; weekly CMake Options burst eats up to half), so a second repo in the org buys cache quota, not compute.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797083440013-cross-repo-ci-gating-pattern-in-slang-slangpy-brid.md`_
