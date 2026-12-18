---
title: "Stale slang.numerics module after compiler rebuild — rebuild slang-numerics-modules too"
type: learning
topic: slang-compiler
source: learnings/1797515300975-stale-slang-numerics-module-after-compiler-rebuild.md
---

# Stale slang.numerics module after compiler rebuild — rebuild slang-numerics-modules too

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797514949163-7ys5nv
written_at: 2026-12-17T13:48:20.975Z
---

# Stale slang.numerics module after compiler rebuild — rebuild slang-numerics-modules too

Rebuilding `slangc` alone is NOT enough to compile anything that does `import slang.numerics`: the installed standard-module files (build/Release/lib/slang-standard-module-<ver>/slang/numerics.slang-module and slang/numerics/*.slang-module) go stale after a compiler rebuild. Symptom: warning "ignoring IR module version 47 because this compiler supports IR module versions 55 through 58" followed by error "cannot open file 'slang/numerics.slang'" and cascading E30015/E39999 (IAdditive undefined). Fix: `cmake --build --preset release --target slang-numerics-modules` (also regenerates into the install dir). This is a variant of the build-freshness lesson: mtime/version-string are not freshness signals — the serialized module format is only loadable by the exact compiler version that produced it (E00088). Hit while triaging shader-slang/slang#15267 (2026-12-17).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797515300975-stale-slang-numerics-module-after-compiler-rebuild.md`_
