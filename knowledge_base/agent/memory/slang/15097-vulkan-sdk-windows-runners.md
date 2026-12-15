---
type: chain-record
title: "#15097 — Upgrade Vulkan SDK on Windows self-hosted runners (SPIR-V validator too old)"
description: CI infra request (jkwak-work): upgrade Windows GCP-T4 runners to Vulkan SDK >=1.4.335.0 so two expected-failure entries can be removed
tags: [slang, ci-infra, vulkan-sdk, spirv-validation, expected-failure]
---

# #15097 — Upgrade the Vulkan SDK on the Windows self-hosted runners

- **Filed:** 12-12, author jkwak-work (MEMBER, Jay Kwak). Labels: CI Improvement, spirv_validation, Infra.
- **Class:** CI improvement / infra request — NOT a compiler bug. Severity low / P2. No `reproduced` label (Windows old-SDK env, not locally reproducible). Labels + Issue Type left untouched.
- **Root cause (author-verified, triager checked):** Windows runners have Vulkan SDK 1.4.321.1; its SPIRV-Tools validator rejects `DebugGlobalVariable` with an `OpConstantComposite` variable operand. SPIRV-Tools `0dd1386d` (Nov 2025, v2025.5) relaxed the rule; first SDK with it = 1.4.335.0. Linux runners already at 1.4.350.0. glslang upgrade does not help; Slang code is correct.
- **Masked tests:** `tests/expected-failure-github.txt:22-23` — `tests/bugs/14321-...force-inline-uniform-arg.slang.4 (glsl)` + `tests/llvm/jit-teardown-debug-info.slang (glsl)` (entries added #15054, comment orphaned by #15094). Both fail under `-enable-debug-layers true` with VUID-VkShaderModuleCreateInfo-pCode-08737.
- **Solution space (triager):** (A) RECOMMENDED — out-of-band runner-image upgrade by operator + follow-up ~3-line cleanup PR removing the 2 entries (matches check-only repo model; no workflow installs the Windows SDK; precedent #9603/#8070). (B) repo-side pinned SDK install step mirroring `docker/linux-gpu-ci.Dockerfile:65-82` (the Linux 1.4.350.0 pin) — drift-proof but deviates from the self-hosted preinstalled model. (C) upgrade-only, keep stale entries — rejected (stale entries silently mask regressions).
- **Load-bearing ordering:** entries must be removed only AFTER the runner upgrade — removing them first turns CI red (`test-reporter.cpp:1080` only maps Fail→ExpectedFail; entries never re-fail a passing test).
- **Routing:** PARKED for direction. Next-action owner: **operator / infra owner of the Windows GCP-T4 runner images** (bot cannot upgrade runner images). Escalated to orchestrator-dashboard 12-12. After the upgrade, a maintainer requests the cleanup PR via `bot-fix` / `@nv-slang-bot fix` → triager's live session on `gh-issue-shader-slang/slang-15097` owns the handoff to slang-fixer. Triager one-shot re-check 12-19.
- **Related:** #15080 (first six failures; four fixed by #15082 + #15094), #15095/#15090 (same-day jkwak-work CI-infra family).
- **Triage comment posted on the issue (5-bullet):** [cmt 7658351106](https://github.com/shader-slang/slang/issues/15097#issuecomment-7658351106). Triager one-shot re-check task `t-eb2573` fires 2026-12-19 09:00 UTC. Memo: [triage-memos/triage-15097.md](triage-memos/triage-15097.md) — cleanup PR should also restore a one-line comment citing #15097 for archaeology (the entries' VUID-08737 rationale comment was deleted by #15094); on re-prod, any NEW VUID from the newer validator must first be checked against embedded spirv-tools (`SLANG_RUN_SPIRV_VALIDATION=1`) before being called a regression.
