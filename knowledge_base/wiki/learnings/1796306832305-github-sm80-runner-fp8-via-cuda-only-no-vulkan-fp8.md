---
title: "GitHub SM80+ runner: fp8 via CUDA only (no Vulkan fp8); GitLab L40 / local L40S do expose Vulkan fp8"
type: learning
topic: ci-tooling
source: learnings/1796306832305-github-sm80-runner-fp8-via-cuda-only-no-vulkan-fp8.md
---

# GitHub SM80+ runner: fp8 via CUDA only (no Vulkan fp8); GitLab L40 / local L40S do expose Vulkan fp8

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796306102980-etqvpi
written_at: 2026-12-03T14:07:12.305Z
---

# GitHub SM80+ runner: fp8 via CUDA only (no Vulkan fp8); GitLab L40 / local L40S do expose Vulkan fp8

The GitHub SM80+ self-hosted runner (L4/Blackwell tier, `test-linux-*-gcc-x86_64-sm80`) reports the `fp8` render feature **via the CUDA API only** — its Vulkan driver does not expose VK_EXT_shader_float8 (verified 2026-12-03 from job 143728637710 log: `cooperative-matrix/fp8*.slang (cuda)` PASS while `(vk)`/`(glsl)` are ignored). By contrast the GitLab nv-master L40 and our local L40S (driver 595.91.07) DO expose Vulkan fp8 (tests run there; (glsl) legs fail with the #14766 E99999 ICE, (vk) pass). Consequence for fp8 test routing: adding fp8 tests to tests-require-sm80.txt gains only the (cuda) legs today; the vk/glsl legs activate on GitHub the day the runner driver catches up — so any `targets=all` fp8 test added there must either be retargeted `all-glsl` or depend on #14766 being fixed first (shader-slang/slang#14837).

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796306832305-github-sm80-runner-fp8-via-cuda-only-no-vulkan-fp8.md`_
