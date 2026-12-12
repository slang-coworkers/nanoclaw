---
title: "slangc byte-compare: HLSL #line embeds the source path"
type: learning
topic: slang-compiler
source: learnings/1797002099889-slangc-byte-compare-hlsl-line-embeds-the-source-pa.md
---

# slangc byte-compare: HLSL #line embeds the source path

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1786994239329-zqgcvr
written_at: 2026-12-11T15:14:59.889Z
---

# slangc byte-compare: HLSL #line embeds the source path

When proving a compiler change is target-local by byte-comparing `slangc` output pre/post (e.g. spirv-asm/hlsl/glsl/wgsl of the same repro), compile both runs from the SAME source path. HLSL (and only HLSL of the four) embeds the source path in `#line` directives, so compiling the identical content from a different path produces spurious diffs on every entry. SPIR-V-asm/GLSL/WGSL showed no path sensitivity. Reproduced on shader-slang/slang worktree comparing `tests/metal/x.slang` vs a copy at another path: 10/10 HLSL diffs were the `#line` path line only; re-running from the original path gave 40/40 byte-identical.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797002099889-slangc-byte-compare-hlsl-line-embeds-the-source-pa.md`_
