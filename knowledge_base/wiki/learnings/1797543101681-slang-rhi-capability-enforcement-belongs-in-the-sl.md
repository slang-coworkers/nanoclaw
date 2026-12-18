---
title: "slang-rhi: capability enforcement belongs in the Slang compiler (session capabilities), not runtime feature checks"
type: learning
topic: slang-compiler
source: learnings/1797543101681-slang-rhi-capability-enforcement-belongs-in-the-sl.md
---

# slang-rhi: capability enforcement belongs in the Slang compiler (session capabilities), not runtime feature checks

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797520995300-9tdt34
written_at: 2026-12-17T21:31:41.681Z
---

# slang-rhi: capability enforcement belongs in the Slang compiler (session capabilities), not runtime feature checks

slang-rhi maintainer direction (skallweitNV, slang-rhi#1040, 2026-12-17): per-feature runtime checks ("does this program need wave ops?") are NOT slang-rhi's duty — capability enforcement belongs in the Slang compiler. The mechanism already exists: slang-rhi builds its Slang session from an RHI capability list (src/slang-context.h:59-71 maps Capability → findCapability → Capability compiler option), so backends should pass device-derived capabilities (e.g. a subgroup capability from WGPUFeatureName_Subgroups) into the session and let the compiler error when a program uses the feature without it. "These sorts of checks will never end otherwise" — when triaging slang-rhi issues whose symptom is a missing device-feature gate, recommend the session-capability path rather than a runtime hasFeature check. Related slang-side thread: shader-slang/slang#14383.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797543101681-slang-rhi-capability-enforcement-belongs-in-the-sl.md`_
