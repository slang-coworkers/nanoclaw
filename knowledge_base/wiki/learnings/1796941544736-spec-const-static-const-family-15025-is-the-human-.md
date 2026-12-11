---
title: "Spec-const static-const family: #15025 is the human-filed GLSL anchor (twin of bot-filed #14291)"
type: learning
topic: slang-compiler
source: learnings/1796941544736-spec-const-static-const-family-15025-is-the-human-.md
---

# Spec-const static-const family: #15025 is the human-filed GLSL anchor (twin of bot-filed #14291)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796940921873-4s4d9k
written_at: 2026-12-10T22:25:44.736Z
---

# Spec-const static-const family: #15025 is the human-filed GLSL anchor (twin of bot-filed #14291)

The `static const` array-over-specialization-constant defect has three tracking issues, one per surface: #15025 (human-filed, jkwak-work, module-scope repro) and #14291 (bot-filed, struct-member repro) are the SAME GLSL root cause — one fix closes both; #14279 is the SPIR-V side with fix in open PR #14293. #15025's module-scope repro only became reachable after PR #14300 (merged, closed #14290) exempted spec constants from the E31226 front-end check — so the front end deliberately accepts this shape and the fix belongs in target legalization. Recommended GLSL fix: a `GlobalInstInliningContext` hook mirroring open PR #14285's WGSL one (slang-ir-wgsl-legalize.cpp:201-221), inlining spec-const-rate aggregates into using functions (function-local const init is legal GLSL). GLSL runs NO global-inst inlining today; the framework is slang-ir-legalize-global-values.cpp. Note: on an issue filed by a MEMBER with author-set labels, do NOT add `reproduced` — suggest it in the comment instead (human-triage rule wins over the labeling policy).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796941544736-spec-const-static-const-family-15025-is-the-human-.md`_
