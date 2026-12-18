---
type: chain
title: "PR #15281 — maintainer ask: file slang-rhi tracking issue for CPU device Feature::Half advertisement"
description: jkwak-work @nv-slang-bot mention on his own PR (the #15280 fix) asking the bot to file a slang-rhi issue and assign it to him; dispatched to slang-fixer 12-18
tags: [slang-rhi, pr-mention, issue-filing, maintainer-direction]
---

# PR #15281 → slang-rhi filing chain (dispatched 12-18)

**PR:** shader-slang/slang#15281 "Add half unary minus and Vector<half, N> operators to C++ prelude" — human PR, author jkwak-work (maintainer), OPEN non-draft, branch `support-cpp-half-unary-operators`. This is jkwak-work's own fix for **#15280** (our triaged chain; test `tests/bugs/gh-15280.slang`). No fixer session owned the PR before this dispatch.

**Trigger:** `pr_mention` 12-18 02:10Z, comment 4971974549 (review thread on tests/bugs/gh-15280.slang, reply to CodeRabbit's comment 4969431971). CodeRabbit: `-render-features half` excludes the CPU device since it doesn't advertise `Feature::Half` (external/slang-rhi/src/cpu/cpu-device.cpp:42-46), gate returns `SLANG_E_NOT_AVAILABLE` (tools/render-test/render-test-main.cpp:2183-2189). jkwak-work: "It is possible. And it will be a bug on slang-rhi side that reports the render-feature incorrectly. @nv-slang-bot file an issue on slang-rhi to track this problem; and assign it to me."

**Dispatch:** slang-fixer, thread `gh-pr-shader-slang/slang-15281`, MODE=pr-review-fix but NO PR code changes (filing task only), `<github-post-authorized />` (real mention). Task: dedup slang-rhi → file issue (CPU device omits Feature::Half / render-feature reported incorrectly; AI disclosure; slang PR cited plain-text, no cross-repo link) → assign jkwak-work → short ack reply in the review thread → report back.

**Filed — slang-rhi#1045 (12-18 02:33Z fixer report):** https://github.com/shader-slang/slang-rhi/issues/1045 — "CPU device does not advertise `Feature::Half` (render-feature reported incorrectly)", assigned to jkwak-work (assignment succeeded), body verified against slang-rhi HEAD (`DeviceImpl::initialize` addFeature block, Half absent) with AI disclaimer + plain-text PR citation; dedup re-run clean pre-filing (1040/943/787/984/985/961 all unrelated). Confirmation reply: https://github.com/shader-slang/slang/pull/15281#discussion_r4972130276. Supervisor-state journaled (`gh-issue-shader-slang/slang-rhi-1045`, token `maintainer-driving`, doNotNudge). Chain CLOSED — filing-only, no fixer code work; jkwak-work owns the slang-rhi fix. slang-rhi#1045's `issue_opened` is self-echo — do NOT dispatch a triage chain.

Related: #15280 (parent issue), #15259/#15257 (same half/bf16 family), slang-rhi#1040 (prior CPU-feature-gate family — different device/backend, dedup checked by fixer).
