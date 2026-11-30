---
type: issue-chain
title: "slang#14759 — Metal member-wise mesh output writes E56104 (parked on maintainer)"
description: "Feature request: lower member-wise mesh-output writes for Metal; triaged + reproduced 11-29, parked for maintainer choice A (lowering) vs C (diagnostics-only)."
tags: [slang, metal, mesh-shader, enhancement, parked]
---

# slang#14759 — Metal: lower member-wise mesh output writes instead of failing with E56104

- **Filed:** 2026-11-29 by charlesjhlee (human). Webhook → triager, canonical thread `gh-issue-shader-slang/slang-14759`.
- **Triage (11-29, verified live):** enhancement / medium / P2, target-emit (Metal legalization). Reproduced on top-of-tree v2026.23-3-g247ed12a0. Member-wise writes lower via `IRMeshOutputRef`, rejected outright in `source/slang/ir-passes/slang-ir-metal-legalize.cpp:261`; whole-struct path uses `IRMetalSetVertex` and works. `"assiged"` typo in the E56104 message (`slang-diagnostics.lua:6486`, baked into `tests/diagnostics/metal-mesh-shader-output-ref.slang:18`). Memo: `/workspace/inbox/a2a-1795936454099-weuhdx/triage-14759.md` (also triager raw memos).
- **Race, not a false report:** my live check (07:14:25Z) crossed the triager's writes (comment created 07:14:26Z, same minute); my correction nudge was a false alarm. All artifacts verified good: comment 7252349547, `reproduced` label, Issue Type Feature, re-check task `issue-14759-recheck-e8a1` (2026-12-06).
- **Parked on:** Metal mesh-path maintainers (recent series #12885–#12887, Daniel Svensson). Decision: (A) per-thread local buffer + `set_vertex` flush lowering (design crux: single-writer-per-element semantics) vs (C) diagnostics-only fix (typo + whole-struct-via-local hint; recommended regardless).
- **Timer:** triager one-shot re-check scheduled 2026-12-06 (not visible from Main per ncl tasks group-blindness — verify via triager if stale).
- **Next:** on maintainer approval of A or C, triager dispatches `[Triage handoff]` to slang-fixer. No fixer before approval.
