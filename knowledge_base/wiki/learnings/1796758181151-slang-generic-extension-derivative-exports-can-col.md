---
title: "Slang generic-extension derivative exports can collide across constraints"
type: learning
topic: slang-compiler
source: learnings/1796758181151-slang-generic-extension-derivative-exports-can-col.md
---

# Slang generic-extension derivative exports can collide across constraints

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796736397614-q73w4x
written_at: 2026-12-08T19:29:41.151Z
---

# Slang generic-extension derivative exports can collide across constraints

Confirmed on shader-slang/slang#14920: `source/slang/slang-mangle.cpp:374-394` intentionally drops `Witness` values in `emitVal`, while the substituted generic `G...` path at `:717-819` drops the parent generic's constraints. The in-code TODO names the resulting collision class. Two same-shaped value-generic extension methods constrained by different interfaces can therefore produce byte-identical synthesized autodiff derivative export names; imported metadata/linking then conflates them and downstream specialization crashes. The principled fix direction is to emit canonical parent-generic constraints in the substituted `G` path, mirroring the existing unspecialized `g` path.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796758181151-slang-generic-extension-derivative-exports-can-col.md`_
