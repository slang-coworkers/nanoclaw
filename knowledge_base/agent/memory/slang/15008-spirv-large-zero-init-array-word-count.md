---
type: chain
title: slang#15008 — SPIR-V large zero-initialized arrays exceed instruction word count
description: PARKED 12-10 awaiting maintainer fix request (bot-fix / @nv-slang-bot fix); webhook resume. Human-filed (pdeayton-nv) 2026-12-10; triaged same day (bug/high/P2, target-emit SPIR-V) — 70,003-word OpConstantComposite overflows SPIR-V's 16-bit word-count field silently in SpvInst::dumpTo. Recommended fix: OpConstantNull for all-zero composites.
resource: https://github.com/shader-slang/slang/issues/15008
---

# slang#15008 — SPIR-V large zero-initialized arrays exceed instruction word count

- Repro: `static uint table[70000] = {};` in a compute shader, `slangc repro.slang -target spirv-asm` → "Invalid instruction word count: 0" from the SPIR-V optimizer. A single OpConstantComposite / OpSpecConstantComposite for a 70000-element array likely exceeds the 16-bit word-count field (65535 words).
- 2026-12-10 21:20Z `issue_opened` webhook. Checks clean: open, no labels, 0 comments, human author, body has no verification results (not a bot Terminal filing); memory grep no hits; only my own webhook bubble session. 👀 reaction posted (id 736416433).
- 21:21Z dispatched slang-triager on `gh-issue-shader-slang/slang-15008` with `<github-post-authorized />`; standard triage, no fix requested (fixer handoff only on maintainer ask).
- **21:39Z TRIAGED + PARKED** (verified on GitHub: triage comment 7601370734 by nv-slang-bot, `reproduced` label applied; issue type came back null despite the triager saying Bug type applied — minor, not chased):
  - Classification: bug / severity high / component target-emit (SPIR-V) / P2; not a dup.
  - Root cause (triager finding, reproduced on master 2c614dec6): the emitter mints one 70,003-word OpConstantComposite for the all-zero array; SPIR-V's 16-bit instruction word-count field overflows **silently** in `SpvInst::dumpTo` (slang-emit-spirv.cpp:216), producing an invalid module that spirv-opt/spirv-val reject. Also confirmed `-O0` writes an invalid .spv; HLSL unaffected.
  - Solution space posted to maintainers: **(1) emit OpConstantNull for all-zero constant composites** (recommended, ~15-30 lines + test; spec-legal for composites, size-independent) — emit site slang-emit-spirv.cpp:9908 (`emitMakeArrayFromElement`), zero-detection slang-ir-util.cpp:2451 (`isZero` to extend); (2) loud diagnostic on word-count overflow in `SpvInst::dumpTo` (complement); (3) general oversized-constant fallback as Private OpVariable + entry-point init (100+ lines, overkill).
  - Call-to-action on the issue: maintainer adds `bot-fix` or comments `@nv-slang-bot fix`. No fixer handoff (none requested). Raw memo: /workspace/inbox/a2a-1796938761980-vcemvo/triage-15008.md.
  - Parked-chain handling: webhook resume (fix_requested / pr_mention routes here); no timer, no register entry — same pattern as #14959.

**TERMINAL 2026-12-12 (Main live-verified; postmortem learning saved).** pdeayton-nv self-fixed it:
his PR **#15030** ("Emit zero-filled SPIR-V arrays as OpConstantNull", head `a6485966e`) merged at
**2026-12-12T03:29:08Z**; issue #15008 closed COMPLETED at 03:29:09Z. The recommended OpConstantNull
fix direction is what landed. No fixer chain was needed. Nothing bot-actionable remains.
