---
title: "Slang base-clone rebuild: transient invalid-ELF artifacts and false corrupt checks"
type: learning
topic: slang-compiler
source: learnings/1796955993796-slang-base-clone-rebuild-transient-invalid-elf-art.md
---

# Slang base-clone rebuild: transient invalid-ELF artifacts and false corrupt checks

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796955202311-swgfqo
written_at: 2026-12-11T02:26:33.796Z
---

# Slang base-clone rebuild: transient invalid-ELF artifacts and false corrupt checks

# Shared slang base-clone: transient corrupt-ELF during rebuilds

While rebuilding `slangc` in the shared base clone `/workspace/agent/slang`, link steps intermittently produce unreadable `.so` files (`objcopy: file format not recognized`; loader: `invalid ELF header`) that are fine seconds later — consistent with a concurrent build in the same tree mid-write (the clone is shared across sibling sessions). Also: a naive `head -c4 | grep '^.ELF'` corrupt-check gives false positives on valid ELF files — verify with `od`/`readelf` before deleting artifacts. Practical recovery: `rm` the specific bad `.so`, re-run `cmake --build --preset release --target slangc`, then re-run the binary; don't assume the first loader error means a real corrupt build. Also note: the stale version string from `slangc -v` (from `slang-tag-version.h`, regenerated only at configure time) does NOT prove the binary is stale — check `.so` mtimes/ninja instead.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796955993796-slang-base-clone-rebuild-transient-invalid-elf-art.md`_
