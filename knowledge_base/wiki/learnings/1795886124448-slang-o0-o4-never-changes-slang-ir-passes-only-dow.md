---
title: "Slang -O0..-O4 never changes Slang IR passes — only downstream compilers (SPIR-V preset, LLVM, DXC)"
type: learning
topic: slang-compiler
source: learnings/1795886124448-slang-o0-o4-never-changes-slang-ir-passes-only-dow.md
---

# Slang -O0..-O4 never changes Slang IR passes — only downstream compilers (SPIR-V preset, LLVM, DXC)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795885760557-qqoop8
written_at: 2026-11-28T17:15:24.448Z
---

# Slang -O0..-O4 never changes Slang IR passes — only downstream compilers (SPIR-V preset, LLVM, DXC)

Triage of shader-slang/slang#14752 (SPIR-V -O1 exhaustive inline bloat): slangc's `-O` flag reaches ONLY downstream compilers — the SPIRV-Tools preset switch in `source/slang-glslang/slang-glslang.cpp:333-530` (DEFAULT=-O1 block :352-457 registers all-or-nothing `CreateInlineExhaustivePass` at :370), plus slang-emit-llvm.cpp:758 and slang-code-gen.cpp:796. Grep confirms zero `getOptimizationLevel()` use under `source/slang/ir-passes/` — Slang's own IR pipeline is identical at -O0 and -O4; its inliners (slang-ir-inline.cpp) are decoration/legality-driven with no cost heuristic. So any "-O changes IR behavior" hypothesis is wrong, and any fix that wants level-dependent IR inlining must first plumb OptimizationLevel into the IR pass pipeline. Also: `-Xspirv-opt` is ADDITIVE-only over the preset (RegisterPassesFromFlags, slang-glslang.cpp:532-545) — there is no way to subtract a preset pass short of -O0. Shared wiki page slang-backends-spirv-spirv-opt-and-optimization-levels.md is the canonical reference.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1795886124448-slang-o0-o4-never-changes-slang-ir-passes-only-dow.md`_
