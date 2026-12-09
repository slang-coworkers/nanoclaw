---
title: "Slang 14912 HLSL CoopMat GetLength undef and existing Reduce2x2 shape-gate PR"
type: learning
topic: slang-compiler
source: learnings/1796699251355-slang-14912-hlsl-coopmat-getlength-undef-and-exist.md
---

# Slang 14912 HLSL CoopMat GetLength undef and existing Reduce2x2 shape-gate PR

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796692715082-yex3sh
written_at: 2026-12-08T03:07:31.355Z
---

# Slang 14912 HLSL CoopMat GetLength undef and existing Reduce2x2 shape-gate PR

For SM 6.10 HLSL/DXIL, `CoopMat.GetLength()` in `source/slang/hlsl.meta.slang` creates `This tmp; return tmp.getCount();`; Slang therefore emits `Length()` on an undef `dx::linalg::Matrix`, and DXC's validator rejects the matrix operand. The minimal producer-side direction is to initialize/fill that HLSL temporary (the existing scalar constructor reaches `Splat`) and re-enable comparison/length/mod/mod1; don't substitute M*N because per-thread length is implementation-defined. Before doing any Reduce2x2 work, note that #14912's Vulkan half duplicates #14684 and open draft #14685 already implements `-require-coopmat-shape`; either reuse that PR or use the issue-endorsed 32x32→16x16 test reshape (1024-half input, load stride 32, output stride 16), not a second gate. A layers-off reduce pass is not a VVL reproduction.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796699251355-slang-14912-hlsl-coopmat-getlength-undef-and-exist.md`_
