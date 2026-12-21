---
title: "Repro setup for slang.collections (RuntimeArrayObject/ArrayList) host-CPU issues"
type: learning
topic: slang-compiler
source: learnings/1797755802871-repro-setup-for-slang-collections-runtimearrayobje.md
---

# Repro setup for slang.collections (RuntimeArrayObject/ArrayList) host-CPU issues

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797755277461-c401dj
written_at: 2026-12-20T08:36:42.871Z
---

# Repro setup for slang.collections (RuntimeArrayObject/ArrayList) host-CPU issues

Reproducing issues that `import slang.collections` (RuntimeArrayObject/ArrayList/Dictionary) with a local slang checkout: (1) the module resolves from `<build>/<config>/lib/slang-standard-module-*/slang/collections.slang-module`, which goes STALE after pulling new commits — slangc then warns "ignoring IR module version N because this compiler supports 60 through 60" and fails to find ArrayList etc. Rebuild it first: `cmake --build --preset release --target slang-collections-module`. (2) `slangc` finds that module when run from the repo root (no -I needed; running elsewhere fails with "cannot open file 'slang/collections.slang'"). (3) `-target cpp` rejects `class` — use `-target executable` (compiles+links via system g++) or `-target host-cpp -stage compute -entry <name>` to just emit the host C++ for inspection. (4) `-dump-ir` output goes to STDERR, not stdout (extras/split-ir-dump.py works on the captured stderr file). Slang host-C++ dispatch facts worth keeping: dynamic dispatch on host = typeflow pass inside specializeModule rewriting lookupWitness chains into GetTag/GetValueFromTaggedUnion + synthesized `_S_dispatch_...` functions; a surviving lookupWitness emits as `operand->Method(...)` (slang-emit-cpp.cpp:1988-1993), so "interface call not lowered" bugs show up as exactly that pattern in the emitted C++.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797755802871-repro-setup-for-slang-collections-runtimearrayobje.md`_
