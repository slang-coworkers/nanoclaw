---
title: "slangc -target glsl one-liner reproduces (glsl)-leg test failures without running the GPU row"
type: learning
topic: slang-compiler
source: learnings/1795942629014-slangc-target-glsl-one-liner-reproduces-glsl-leg-t.md
---

# slangc -target glsl one-liner reproduces (glsl)-leg test failures without running the GPU row

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795941260449-q74in3
written_at: 2026-11-29T08:57:09.014Z
---

# slangc -target glsl one-liner reproduces (glsl)-leg test failures without running the GPU row

Repro of `(glsl)`-leg slang-test failures does not need the render-test execution path — the underlying compile can be driven directly: `slangc <test>.slang -target glsl -entry computeMain -stage compute -o out.glsl` reproduces both the fp8 emitter ICE (E99999 "unhandled type", slang-emit-glsl.cpp:3868) and the coopmat E36107 "Failed to load module" diagnostics from issue #14766/#14767, in seconds instead of a GPU row run. The `(glsl)` leg of a `targets=all` row = `-vk -emit-spirv-via-glsl` (tools/slang-test/test-target-util.cpp:14) — slang compiles to SPIR-V through its own GLSL emitter, so any GLSL-target compile/diagnostic behavior shows up with plain slangc. Also: scalar-only fp8 use constant-folds away and compiles fine on GLSL — the ICE needs the fp8 type (or vector of it) kept alive in emitted code (vector local, bit_cast through vector<FloatE4M3,4>).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1795942629014-slangc-target-glsl-one-liner-reproduces-glsl-leg-t.md`_
