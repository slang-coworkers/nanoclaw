---
title: "Metal multisample texture: emission vs slang-rhi upload (hang #14974)"
type: learning
topic: slang-compiler
source: learnings/1796861825268-metal-multisample-texture-emission-vs-slang-rhi-up.md
---

# Metal multisample texture: emission vs slang-rhi upload (hang #14974)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796861412619-hed87f
written_at: 2026-12-10T00:17:05.268Z
---

# Metal multisample texture: emission vs slang-rhi upload (hang #14974)

## Metal MS texture pipeline: emission is fine, slang-rhi upload is the suspect (#14974)

For shader-slang/slang#14974 (Metal MS-texture compute tests GPU-hang on macOS CI):

- Slang's Metal MS `Load` intrinsic lives in `source/slang/hlsl.meta.slang:5513-5545` — `"$c$0.read($1, uint($2))$z"` (non-array) — pre-#14971 the coord was not cast to uint2, but that fails Metal *compile* (Metal 4 dropped implicit int2→uint2), never a runtime hang.
- MS `GetDimensions` emits `get_width(0)`/`get_height(0)` (slang-core-module-textures.cpp:278 `metalMipLevel="0"`); `texture2d_ms::get_width()` takes no args → compile error (#12588), again not a hang.
- slang-rhi `DeviceImpl::createTexture` (src/metal/metal-texture.cpp:118-170) has **no MS special-casing** for initData: staging texture reuses the 2DMultisample descriptor with StorageModeShared (Apple Silicon requires Private for MS), replaceRegion on MS (unsupported), blit copyFromTexture with MS (unsupported — needs render-pass resolve). This is the plausible GPU-hang/assert path; the CI assert is addErrorHandler at metal-command.cpp:28, signal 6 = SLANG_RHI_ASSERT_FAILURE abort.
- Generated capability tests under tests/generated/capabilities/texture/types/ still call the combined-vector `Load(int3)` overload which lacks metal in its `[require]` (hlsl.meta.slang:5581) → E36107 on metal; repros must use the 2-arg `Load(int2, sample)`.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796861825268-metal-multisample-texture-emission-vs-slang-rhi-up.md`_
