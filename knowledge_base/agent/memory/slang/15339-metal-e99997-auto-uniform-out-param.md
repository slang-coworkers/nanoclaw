---
type: chain-record
title: "slang#15339 — Metal emitter crashes (E99997) on auto-uniformed out/inout params"
description: Bot-filed 12-19 as a #14959 chain side finding; filed-only, no dispatch on its issue_opened.
tags: [slang, metal, filed-only, bot-filed]
---

# slang#15339 — Metal emitter E99997 on auto-uniformed out/inout params

Bot-filed 12-19 by slang-triager as a side finding of the [#14959 chain](14959-metal-stage-in-kernel-param.md).
**Filed-only: no dispatch on its `issue_opened`; resume only on maintainer/operator ask.**

2026-12-21: jhelferty-nv assigned jkwak-work ("related to #14959", cmt 7927111774) —
now maintainer-driving/human-owned; no bot-fix label or bot mention. Resume only if
jkwak-work asks the bot (bot-fix label / `@nv-slang-bot fix`).

Facts (triager verification, independent on master c653184d2, fresh Release build):
- Repro: compute `out float x` (no semantic) → E38040 auto-uniform, then Metal emitter
  `error[E99997]: ... Unknown addressspace encountered`. Same for `inout`, explicit
  `uniform out`, and the intersection shape; fragment stays clean (varying OK).
  Metal-only — wgsl/hlsl/spirv/cuda all pass.
- Root-cause hypothesis: E38040 auto-uniform gate (slang-check-shader.cpp:2685) →
  EntryPointParams mutable pointer → Generic address space hits the emitter's default arm.
- Not a duplicate of the "Unknown addressspace" family (#11981, #14005, #14142, #12487,
  #11969) — same emitter default arm, distinct producer.
- Pre-existing on master — NOT caused by draft PR #15332.
- Labels: reproduced/bug/Metal + Type Bug.
- https://github.com/shader-slang/slang/issues/15339
