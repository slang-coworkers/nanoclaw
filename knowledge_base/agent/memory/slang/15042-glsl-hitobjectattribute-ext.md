---
type: chain
title: "#15042 GLSL hitObjectAttributeNV emitted as hitObjectAttributeEXT (glslang syntax error)"
description: jkwak-work GLSL raytracing qualifier bug — TRIAGED + PARKED 2026-12-11, wakes on maintainer fix request
tags: [slang, glsl, raytracing, triage, parked]
---

# #15042 — GLSL: `hitObjectAttributeNV` becomes `hitObjectAttributeEXT`, glslang syntax error

- **Issue:** https://github.com/shader-slang/slang/issues/15042 — labels `GLSL`/`bug` + `reproduced`, Issue Type Bug, author jkwak-work (MEMBER).
- **Dispatch:** 2026-12-11 ~02:12 UTC — 👀 posted; sent to `slang-triager` on `gh-issue-shader-slang/slang-15042`.
- **Triage (12-11 02:26):** bug / medium / target-emit (GLSL) / P2; NOT a duplicate (sibling #15041 is a different GLSL extension-name bug). Reproduced verbatim on master 2c6681125.
- **Root cause:** Slang emits the `hitObjectAttributeEXT` qualifier but never emits `#extension GL_EXT_shader_invocation_reorder`; bundled glslang only scans that keyword when the extension is on (glslang Scan.cpp:1966-70), so it tokenizes as an identifier → "unexpected VEC4". NOT a regression from #11343 (SPIR-V-only; the NV spelling had the same gap). `-capability GL_*_shader_invocation_reorder` can't help: `trackGLSLTargetCaps` ignores the SER GLSL atoms.
- **Recommended fix (triager's option A, ~15-25 lines):** require the matching extension at the two GLSL emit sites — slang-emit-glsl.cpp:4069-77 (qualifier) and :3729-43 (hitObject type) — mirroring the `pervertexEXT` branch at :4036. Option C (map SER atoms in `trackGLSLTargetCaps`, slang-code-gen.cpp:286) is a complement, not a substitute.
- **Marker test:** `tests/glsl-intrinsic/raytracing/glsl-rayMiss.slang` carries `no-downstream-validation` until fixed.
- **State:** TRIAGED + PARKED — issue 5-bullet posted with the `bot-fix` / `@nv-slang-bot fix` ask line. Wakes on a maintainer fix request (webhook-delivered).
- **Triage memo:** [triage-memos/triage-15042.md](triage-memos/triage-15042.md)
