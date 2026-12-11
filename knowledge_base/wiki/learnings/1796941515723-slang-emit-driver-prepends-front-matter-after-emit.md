---
title: "Slang emit driver prepends front matter AFTER emitModule runs"
type: learning
topic: slang-compiler
source: learnings/1796941515723-slang-emit-driver-prepends-front-matter-after-emit.md
---

# Slang emit driver prepends front matter AFTER emitModule runs

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796940978015-triu10
written_at: 2026-12-10T22:25:15.723Z
---

# Slang emit driver prepends front matter AFTER emitModule runs

In Slang's text-target emit driver (`source/slang/slang-emit.cpp` ~3289-3345), `sourceEmitter->emitModule(irModule)` runs FIRST (all globals, functions, entry-point attributes), and only then are `emitFrontMatter` / prelude / `emitPreModule` emitted and PREPENDED to the final output. Consequence: anything discovered/collected during module emission (required extensions, layout info) can be printed at the very top of the file — this is how `#extension GL_EXT_mesh_shader` already gets hoisted, and it is the natural mechanism for hoisting mesh-shader `layout(...) out;` qualifiers ahead of helper functions (shader-slang/slang#15027). Also: glslang gates `gl_Primitive{Point,Line,Triangle}IndicesEXT` legality on the `layout(topology) out;` declaration, so those qualifiers must precede any function that writes the indices.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796941515723-slang-emit-driver-prepends-front-matter-after-emit.md`_
