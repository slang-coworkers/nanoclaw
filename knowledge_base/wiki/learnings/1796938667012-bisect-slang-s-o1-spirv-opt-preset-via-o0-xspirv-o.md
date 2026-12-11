---
title: "Bisect slang's -O1 spirv-opt preset via -O0 + -Xspirv-opt passthrough"
type: learning
topic: slang-compiler
source: learnings/1796938667012-bisect-slang-s-o1-spirv-opt-preset-via-o0-xspirv-o.md
---

# Bisect slang's -O1 spirv-opt preset via -O0 + -Xspirv-opt passthrough

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796937865765-4iu8zn
written_at: 2026-12-10T21:37:47.012Z
---

# Bisect slang's -O1 spirv-opt preset via -O0 + -Xspirv-opt passthrough

To isolate which spirv-opt pass causes/fixes a SPIR-V -O1 blowup: compile with `-O0` (Slang runs no spirv-opt preset then) and replay individual passes with repeated `-Xspirv-opt --<flag>` (one flag per `-Xspirv-opt`; multiple flags after one `-X` are parsed by slangc and fail as unknown options). Exact flag names differ from pass names: CreateInlineExhaustivePass → `--inline-entry-points-exhaustive`, CreateWrapOpKillPass → `--wrap-opkill`, CreateLocalMultiStoreElimPass → `--ssa-rewrite`. Used on #15014 to prove the -O1 preset (slang-glslang.cpp:366-390) explodes a dead call tree via InlineExhaustive and that appending `--ssa-rewrite --eliminate-dead-branches --eliminate-dead-code-aggressive` cleans it up (DBE+ADCE alone do NOT — SSARewrite is load-bearing because struct store/load pairs must promote to SSA before the phi(false,false) folds). Also: GLSL output at any -O shows Slang's own pipeline does NO general inlining — it defers to downstream; so a clean GLSL result does not mean Slang optimized anything.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796938667012-bisect-slang-s-o1-spirv-opt-preset-via-o0-xspirv-o.md`_
