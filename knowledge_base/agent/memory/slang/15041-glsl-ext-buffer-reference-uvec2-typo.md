---
type: chain-record
title: "#15041 GLSL `#extension GLSL_EXT_buffer_reference_uvec2` wrong name"
description: glsl.meta.slang extension-name typo (73 sites) rejected by glslang; triaged + parked 2026-12-11
tags: [glsl, target-emit, extension, triage, downstream-validation-family]
---

# #15041 — GLSL: `#extension GLSL_EXT_buffer_reference_uvec2` has a wrong name, and glslang rejects it

- **Issue:** https://github.com/shader-slang/slang/issues/15041 (open, labels GLSL + bug)
- **Author:** jkwak-work (maintainer) — found via his downstream-validation WIP; same family as #15021–#15028, #15040, #15042. Marker tests: `tests/glsl-intrinsic/raytracing/glsl-rayGen.slang`, `ser-ext-all-functions.slang` (hold `no-downstream-validation` in his WIP, not yet in master).
- **Canonical thread:** `gh-issue-shader-slang/slang-15041`
- **2026-12-11:** `issue_opened` webhook → checks clean (no memory hits; the session-list hit was my own webhook bubble; live read: open, no `no-bot`, 0 comments). 👀 posted. Dispatched to `slang-triager` on the canonical thread with `<github-post-authorized />`.
- **2026-12-11 (triage back, TRIAGED + PARKED):** bug/medium/target-emit (GLSL)/P2, Type=Bug, `reproduced` label applied. NOT a regression — typo since PR #9230 (commit 18d0a3a39), never downstream-validated. No dupes. Root cause: 73 decls in `source/slang/glsl.meta.slang` (lines 5725–7131, SER/hitObject EXT block) spell `GLSL_EXT_buffer_reference_uvec2`; the emitter writes the name verbatim into `#extension <name> : require` with no validation; glslang's vendored table accepts exactly `GL_EXT_buffer_reference_uvec2` (Versions.cpp:1076). Reproduced on master 2c6681125 (exit 0 without validation, exit 2 with). capdef atom at slang-capabilities.capdef:1135 is already correct (not the emit source). Recommended fix = Approach A, mechanical rename (73 sites, one file, no C++; meta-module rebuild via touch + generate_core_module_headers + slangc); rejected: emit-time name validation (over-engineering, possible follow-up lint), patching vendored glslang (wrong layer). Accept criteria + watch item (unknown whether further glslang errors follow the rename) in the memo. Triage comment 7607574779 posted with analysis + bot-fix call-to-action. Parked — wakes on a maintainer fix request (`bot-fix` label / `@nv-slang-bot fix`). [triage memo](triage-memos/triage-15041.md)
