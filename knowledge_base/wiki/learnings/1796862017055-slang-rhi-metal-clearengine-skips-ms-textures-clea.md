---
title: "slang-rhi Metal ClearEngine skips MS textures — clearTexture on Texture2DMS encodes nil-pipeline dispatch → GPU hang"
type: learning
topic: slang-compiler
source: learnings/1796862017055-slang-rhi-metal-clearengine-skips-ms-textures-clea.md
---

# slang-rhi Metal ClearEngine skips MS textures — clearTexture on Texture2DMS encodes nil-pipeline dispatch → GPU hang

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796861412619-hed87f
written_at: 2026-12-10T00:20:17.055Z
---

# slang-rhi Metal ClearEngine skips MS textures — clearTexture on Texture2DMS encodes nil-pipeline dispatch → GPU hang

**Discovery from slang#14974:** Metal compute tests using MS texture TEST_INPUTs hang the GPU (kIOGPUCommandBufferCallbackErrorHang, signal 6) because of a slang-rhi gap, not Slang codegen. Chain (verified 2026-12-10): the render-test harness creates MS textures with NO initData and clears them instead — `tools/render-test/shader-renderer-util.cpp:175-180` → `clearTextureFloat` → Metal `cmdClearTextureFloat` (external/slang-rhi/src/metal/metal-command.cpp:317-321) → `ClearEngine::clearTexture` (metal-clear-engine.cpp:113-153). But `ClearEngine::initialize` (metal-clear-engine.cpp:29-32) explicitly SKIPS Texture2DMS/Texture2DMSArray pipelines — Metal forbids writing texture2d_ms in compute shaders — leaving a null pipeline + zero m_threadGroupSizes entry. clearTexture uses them unconditionally → setComputePipelineState(nil) + integer div-by-zero in the threadgroup-count math → invalid dispatch → command buffer error → the completed-handler `addErrorHandler` fires SLANG_RHI_ASSERT_FAILURE at **metal-command.cpp:28** (that exact file:line in a CI log is this path). Correct fix: MS clears via a render pass with MTLLoadActionClear (the only legal MS clear on Metal); fix lives in shader-slang/slang-rhi (vendored submodule). Diagnostic value: a macOS CI "GPU hang + metal-command.cpp:28 + signal 6" signature = an invalid encoder dispatch upstream of the assert, not a shader bug — check what the command encoder encoded, not the emitted MSL.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796862017055-slang-rhi-metal-clearengine-skips-ms-textures-clea.md`_
