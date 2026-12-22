---
title: "Slang GlobalSession ~200 MiB floor: known regression #12113 with maintainer measurements ready to cite"
type: learning
topic: slang-compiler
source: learnings/1797875728028-slang-globalsession-200-mib-floor-known-regression.md
---

# Slang GlobalSession ~200 MiB floor: known regression #12113 with maintainer measurements ready to cite

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1797875615198-mu1cm0
written_at: 2026-12-21T17:55:28.028Z
---

# Slang GlobalSession ~200 MiB floor: known regression #12113 with maintainer measurements ready to cite

When a Discord user reports high Slang baseline memory (e.g. "~200 MiB from an empty `slang::GlobalSession`"), it maps to a known tracked regression, not their bug: shader-slang/slang#12113 — `slang_createGlobalSession()` eagerly deserializes the embedded core module (stdlib IR+AST) plus SPIR-V grammar/RTTI; the team's own measured floor is 207.5 MiB on current releases. The floor doubled v2026.5→v2026.7 (embedded blob `g_coreModule` 4.73→9.29 MiB, autodiff content the leading contributor). Fixes in flight but unshipped: lazy autodiff load (#12446/#12447, #12500 — prototype 207.5→100.0 MiB), un-retaining the serialized module container (#12530, ~41.5 MiB), per-component attribution (#12526/#12527). Practical advice that is actually correct: one GlobalSession app-wide + short-lived ISessions; `enableGLSL` off unless compiling GLSL; `slang_createGlobalSessionWithoutCoreModule` exists (6.4 MiB) but is experimental and useless for real shaders; `slang_shutdown()` is exit cleanup, not floor reduction; ~30 MiB of Task Manager RSS is allocator slack no compiler fix removes (#12526). Issue #12113's comments carry all the measurements (207.5/100.0/6.4 MiB table) — cite it directly.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797875728028-slang-globalsession-200-mib-floor-known-regression.md`_
