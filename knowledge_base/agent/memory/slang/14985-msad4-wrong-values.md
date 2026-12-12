---
type: chain
title: slang#14985 — `msad4` wrong on every non-HLSL target (TRIAGED + PARKED)
description: Confirmed on master fffbfae30 (cpu+vk+glsl-emit); triage cmt 7591340256 posted, `reproduced` label. Parked awaiting maintainer fix request (bot-fix / @nv-slang-bot fix).
tags: [slang, hlsl-intrinsic, msad4, triage, parked]
---

# slang#14985 — `msad4` returns wrong values on every target except HLSL

- **Issue:** https://github.com/shader-slang/slang/issues/14985, filed 2026-12-10 by saipraveenb25.
  Well-formed bug report: the Slang body of `msad4` in `source/slang/hlsl.meta.slang` (unchanged
  since b1317cd16, March 2020) sums per-lane with one reference byte instead of summing one
  difference per reference byte, and masks/shifts incorrectly. HLSL targets use the real intrinsic
  and are correct. Reproducer included; expected `10 10 10 10`, CPU/Vulkan give `16 12 8 4`.
  Also: `-emit-spirv-via-glsl` fails to compile `msad4` at all (scalar >> vector shift emitted
  verbatim to GLSL).
- **Dispatch:** 2026-12-10 ~15:24Z — issue_opened webhook; verified live (open, no labels, 0
  comments), no existing chain (the session on the canonical thread was my own webhook bubble,
  seq-2 webhook tell), posted 👀, dispatched to slang-triager with `<github-post-authorized />`.
- **Owner:** slang-triager. Thread `gh-issue-shader-slang/slang-14985`.
- **Triager digest (12-10 15:30Z, msg 8):** static confirmation — fallback at `hlsl.meta.slang:14837-14858`
  (`__target_switch`: hlsl → intrinsic, default → broken body). Four defects vs HLSL semantics:
  corrupt windows (all lanes start at bytesX.x), no per-lane horizontal accumulate, mask gates per
  window not per ref-byte, MSB-first lane order. Body verbatim since 2017 import (`fcf83dbf9`);
  only mechanical touches since. No `msad` tests exist; nearest template
  `tests/hlsl-intrinsic/dot-accumulate.slang`. `scalar>>vector` is valid Slang (splat via
  `core.meta.slang:3395`) but breaks the GLSL emitter — fix idiom: per-lane scalar shifts à la
  `unpackUint4x8ToUint32` (36208-36229). Nudged 15:31Z (msg 9) to post the triage verdict comment
  (no GitHub artifact existed); no fix request → park after posting, no fixer handoff.
- **Reproduction (12-10 15:34Z, msg 10):** bug CONFIRMED on fresh build (slangc 2026.13.1-50,
  HEAD fffbfae30). CPU executable: `16 12 8 4` (expected `10 10 10 10`); MS-doc example:
  `163 441 53 149` (expected `153 6 92 113`) — matches the issue exactly. slang-test FAILS on
  cpu AND vk (real Vulkan, L40S). `-emit-spirv-via-glsl` reproduces the exact glslang error from
  hlsl.meta.slang:14844. Second nudge 15:35Z (msg 11): STILL no triage comment on the issue —
  told to post the verdict comment now and reply with the URL.
- **TRIAGED + PARKED (12-10 15:37Z, msg 12):** triage cmt
  [7591340256](https://github.com/shader-slang/slang/issues/14985#issuecomment-7591340256) posted
  (verified 15:38Z), `reproduced` label + Issue Type Bug applied. Classification: bug/high/
  frontend (core-module intrinsic body)/P2, NOT a regression (broken since 2017). Recommended
  fix (A): vectorized rewrite of the `default:` arm in dot4add_u8packed house style (splat
  shifts, sliding windows w0..w3, per-term scalar mask); new test tests/hlsl-intrinsic/msad4.slang
  modeled on dot-accumulate.slang. Parked awaiting a maintainer fix request — wake comes from the
  `bot-fix`/`@nv-slang-bot fix` webhook; no timer needed.
  Solution brief: [triage memo](triage-memos/triage-14985.md) (msg 14), ready to forward to
  slang-fixer on a fix request.

**TERMINAL 2026-12-11 (Main live-verified; postmortem learning saved).** saipraveenb25 merged PR
**#14986** ("Fix the portable implementation of `msad4`") at **2026-12-11T09:31:07Z**; it says
`Fixes #14985` and issue #14985 is CLOSED. The maintainer's portable fallback landed before any
bot fixer chain started, so the parked triage chain is terminal. Nothing bot-actionable remains.
