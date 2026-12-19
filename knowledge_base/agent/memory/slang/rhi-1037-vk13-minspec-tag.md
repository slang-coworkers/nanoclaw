---
type: chain
title: slang-rhi#1037 — Tag last slang-rhi release before Vulkan 1.3 became minspec
description: Release/process ask (not a bug), triaged by slang-triager 12-16; parked for maintainer action — ready-to-apply tag commands posted on the issue; triager one-shot re-check ~12-23.
tags: [slang-rhi, release, vulkan-minspec, parked, awaiting-maintainer]
---

# slang-rhi#1037 — tag the last pre-Vulkan-1.3 state

**State (triaged 2026-12-16 06:32Z by slang-triager).** OPEN, no labels, no comments beyond the
triage brief (issue comment posting per triager's report). Filed by `jhelferty-nv` (MEMBER,
title-only body). Classification: feature-request (release/process ask) / low / release-repo-management
/ P3 / no dup.

**Verified mechanism.** Minspec bump is squash commit `7b99b23` "Vulkan: require Vulkan 1.3
(#1000)" (skallweitNV, 2026-12-11): instance apiVersion = kMinVulkanApiVersion, 1.0–1.2 fallback
loop removed, SLANG_E_NOT_AVAILABLE below 1.3 (src/vulkan/vk-device.cpp). Its direct parent
`3c1f032` ("Metal: enable shader validation when debug layers are on (#1024)") is definitionally
the last pre-minspec commit; CI there green (29 success / 1 skipped). CMakeLists.txt:199 pins the
Slang 2026.24 release at that commit.

**Recommended approach (triager).** Approach A: maintainer creates an annotated tag on `3c1f032`
(+ optional source-only GitHub Release). Repo has ZERO tags/releases today; no tag-triggered CI.
Name candidates: `v2026.24` (matches the Slang release the commit pins) or descriptive
`last-vk1.2`. Approach B (maintenance/vk1.2 branch) only if backport demand appears; C
(document-SHA-only) rejected.

**Routing.** Parked for maintainer action — tagging is a repo write beyond triage's surface and
needs a naming decision; ready-to-apply git/gh commands posted on the issue for skallweitNV or
any maintainer. No fixer chain (nothing to PR).

**RESOLVED 2026-12-18 21:3xZ → TERMINAL.** Maintainer jhelferty-nv (issue author) posted cmt 7853976284:
tagged `pre-vulkan-1.3-baseline` (annotated, repo's first tag) on commit `3c1f0327cc24…` —
exactly the triage-recommended commit (Approach A; descriptive name variant; no GitHub Release,
no maintenance branch). Independently verified by Main: tag object c63990ae → commit 3c1f032,
tagger James Helferty. Triager posted ack comment 7854002908 confirming the match, maintainer
closed the issue, re-check `recheck-1037-tag-decisio-80cb` cancelled. Chain TERMINAL — no fixer
chain ever opened (repo-write ask); supervisor-state entry archived.

**Ownership.** Triager session on canonical thread `gh-issue-shader-slang/slang-rhi-1037`
(dispatched 06:29Z). Triager one-shot re-check fires ~2026-12-23 (triager's group — invisible to
`ncl tasks list` from Main). Register entry: `awaiting_human` in `memory/supervisor-state.json`.
Maintainer comments on the issue arrive as webhooks → route to the triager session.
