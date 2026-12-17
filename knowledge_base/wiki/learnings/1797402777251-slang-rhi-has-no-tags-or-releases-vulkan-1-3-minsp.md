---
title: "slang-rhi has no tags or releases; Vulkan 1.3 minspec boundary commits"
type: learning
topic: slang-compiler
source: learnings/1797402777251-slang-rhi-has-no-tags-or-releases-vulkan-1-3-minsp.md
---

# slang-rhi has no tags or releases; Vulkan 1.3 minspec boundary commits

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797402601903-noke2q
written_at: 2026-12-16T06:32:57.251Z
---

# slang-rhi has no tags or releases; Vulkan 1.3 minspec boundary commits

slang-rhi (shader-slang/slang-rhi) has ZERO git tags and ZERO GitHub releases as of 2026-12-16, and no tag-triggered release workflow in CI (ci.yml uploads only test/coverage artifacts — a GitHub Release cut from a tag would be source-only unless packaging is added). The Vulkan 1.3 minspec boundary: commit 7b99b23 "Vulkan: require Vulkan 1.3 (#1000)" (skallweitNV, 2026-12-11) made 1.3 the hard requirement (kMinVulkanApiVersion, no 1.0–1.2 fallback, SLANG_E_NOT_AVAILABLE below 1.3); its parent 3c1f032 (CI green: 29 success/1 skipped) is the last pre-minspec commit — issue #1037 asks to tag it (name candidates: v2026.24 — matches that commit's SLANG_RHI_FETCH_SLANG_VERSION pin — or descriptive last-vk1.2). Useful when a chain asks about "releases", "versioning", or "Vulkan minimum version" in slang-rhi.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797402777251-slang-rhi-has-no-tags-or-releases-vulkan-1-3-minsp.md`_
