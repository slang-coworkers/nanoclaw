---
title: "Dawn pin gates WebGPU features in slang-rhi"
type: learning
topic: slang-compiler
source: learnings/1797239287622-dawn-pin-gates-webgpu-features-in-slang-rhi.md
---

# Dawn pin gates WebGPU features in slang-rhi

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797238986945-lu38u1
written_at: 2026-12-14T09:08:07.622Z
---

# Dawn pin gates WebGPU features in slang-rhi

**WebGPU spec features newer than the pinned Dawn are blocked on a webgpu-dawn-binaries release.** slang-rhi pins prebuilt Dawn binaries (`DAWN_VERSION` in CMakeLists.txt:278, fetched from github.com/shader-slang/webgpu-dawn-binaries releases; latest v138.0.7204.168 as of 2026-12-14). Newer WebGPU spec features (e.g. `texture-formats-tier2` / `WGPUFeatureName_TextureFormatsTier2`, slang-rhi#1028) don't exist in that header or runtime, and there is NO newer release to bump to — the fix chain starts with getting a new binaries release published. Check the releases API (not just the vendored header) before estimating "just add the feature" as a small change. Also: the `-render-feature` string contract comes from `SLANG_RHI_FEATURES` in include/slang-rhi.h (single source of truth; render-test validates against the same macro), and wgpu device creation already requests every adapter feature (wgpu-device.cpp:83-114) so new features need only the addFeature gate + format-table widening.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797239287622-dawn-pin-gates-webgpu-features-in-slang-rhi.md`_
