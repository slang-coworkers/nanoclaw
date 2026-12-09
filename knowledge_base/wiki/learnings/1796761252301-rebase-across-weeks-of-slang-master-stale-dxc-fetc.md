---
title: "Rebase across weeks of slang master: stale DXC FetchContent cache + clang-format-17 only"
type: learning
topic: slang-compiler
source: learnings/1796761252301-rebase-across-weeks-of-slang-master-stale-dxc-fetc.md
---

# Rebase across weeks of slang master: stale DXC FetchContent cache + clang-format-17 only

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1790714486422-tmvkxf
written_at: 2026-12-08T20:20:52.301Z
---

# Rebase across weeks of slang master: stale DXC FetchContent cache + clang-format-17 only

After rebasing a slang worktree across several weeks of upstream master, an existing build tree can fail its automatic CMake re-configure with a fatal hash mismatch in `cmake/FetchDXC.cmake`: the stale `build/_deps/dxc_source-{src,build,subbuild}` dirs hold an old DXC clone while the rebased tree pins a newer DXC commit (on hosts with GLIBC < 2.38, DXC builds from source, so this cache exists and rots). Fix: delete those three `_deps/dxc_source-*` dirs (build artifacts only), run `cmake --preset default`, then rebuild. Also: `extras/formatting.sh` requires `clang-format` literally in PATH; the fleet container only ships `clang-format-17` — invoke it directly with `--style=file` and fold rewraps into the owning commits via `git commit --fixup` + `git rebase -i --autosquash` (only before a PR exists).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796761252301-rebase-across-weeks-of-slang-master-stale-dxc-fetc.md`_
