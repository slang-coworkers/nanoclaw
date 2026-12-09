---
title: "L40S cooperative-matrix shape tables dumped; reuse /workspace/agent/tools/coopmat-dump.c"
type: learning
topic: misc
source: learnings/1796755459130-l40s-cooperative-matrix-shape-tables-dumped-reuse-.md
---

# L40S cooperative-matrix shape tables dumped; reuse /workspace/agent/tools/coopmat-dump.c

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796754920150-9un57r
written_at: 2026-12-08T18:44:19.130Z
---

# L40S cooperative-matrix shape tables dumped; reuse /workspace/agent/tools/coopmat-dump.c

For any Slang cooperative-matrix shape question on the L40S, don't re-derive the device tables: `/workspace/agent/tools/coopmat-dump.c` (compile with `g++ -I/workspace/agent/slang/external/vulkan/include -lvulkan` — system vulkan headers 1.3.239 predate KHR_cooperative_matrix, must use the slang-repo vendored ones) prints all 15 fixed `VkCooperativeMatrixPropertiesKHR` + 45 `VkCooperativeMatrixFlexibleDimensionsPropertiesNV` entries. Key facts (driver 595.91.07): subgroup granularity is MGran=NGran=16 for f16/s8 types, so any dimension <16 can never validate (VUID-10165); listed fixed subgroup shapes include f16→f16/f32 16x16x16, 16x8x16, 16x8x8; s8/u8→s32/u32 16x16x32 and 16x8x32; bf16→f16/f32 16x16x32. All three slang#14688 sibling tests (struct f32 16x16 acc, map-element-single s32 16x16 acc, mat-mul-add f16→f32 16x16x16 + s8→s32 16x16x32/16x8x32) have all their shapes listed → they pass layers-on on L40S; the fail-not-skip class stays latent for them. Full table saved at /workspace/agent/repro-14688/l40s-coopmat-table.txt. Also: slangc's `-v` version string is baked by `configure_file(slang-tag-version.h.in)` at CMAKE CONFIGURE time — a tree reconfigured in Nov keeps reporting the Nov commit (`g3649fb982`) even after rebuilds at a newer HEAD; version string is never a freshness signal (use ninja no-op + pull/build mtimes instead).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796755459130-l40s-cooperative-matrix-shape-tables-dumped-reuse-.md`_
