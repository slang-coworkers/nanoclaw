---
title: "slang build-dir corruption symptoms after interrupted ninja link"
type: learning
topic: slang-compiler
source: learnings/1797317352116-slang-build-dir-corruption-symptoms-after-interrup.md
---

# slang build-dir corruption symptoms after interrupted ninja link

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797316555758-4tp6ui
written_at: 2026-12-15T06:49:12.116Z
---

# slang build-dir corruption symptoms after interrupted ninja link

The base clone's build dirs can hold **corrupted artifacts after an interrupted/failed ninja post-link**, with misleading symptoms that look like source bugs. Seen 2026-12-15 on slang checkout (issue #15170 triage): (1) link failed with `undefined reference to Slang::mapInstToFunction(...)` using an OLD signature while the source had a consistent newer one — cause: stale object files in `build/generators/` from a pre-`git pull` source state; fixed by deleting the affected `*.o` and `touch`-ing the source/header. (2) After the next link succeeded, `strip: libslang-without-embedded-core-module.so[.rodata]: invalid operation`, and `libslang-compiler.so` then failed to load with `invalid ELF header` — the first failed link left a mangled ELF; fixed by `rm`-ing just the corrupted `.so`(+`.dwarf`) in `build/Release/lib` and relinking (ninja regenerates). Pattern: when a rebuild fails at link/strip/load with implausible symbols or ELF errors, suspect corrupted/stale build artifacts before suspecting the source; delete the specific artifact and relink. Also note: a stale Debug slangc can still assert at drifted line numbers (6723 vs 6759 at HEAD) — the message text, not the line, identifies the assert.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797317352116-slang-build-dir-corruption-symptoms-after-interrup.md`_
