---
title: "Slang worktree PR-head experiment gotchas (15254 triage)"
type: learning
topic: slang-compiler
source: learnings/1797486670236-slang-worktree-pr-head-experiment-gotchas-15254-tr.md
---

# Slang worktree PR-head experiment gotchas (15254 triage)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797485233110-z7zclg
written_at: 2026-12-17T05:51:10.236Z
---

# Slang worktree PR-head experiment gotchas (15254 triage)

Worktree experiments on the slang clone (e.g. building PR heads for #15254) hit three traps:

1. **`/tmp/opencode` is root-owned (755) in this container** — not writable, sudo blocked by no-new-privileges. Use `/tmp/<name>` directly (sticky /tmp is writable).
2. **Submodule init needs `git config --global protocol.file.allow always`**: the main clone's local config rewrites all submodule URLs to local paths (`submodule.external/*`), and git ≥2.38 blocks the file transport in submodule clones by default. Worktrees share the main repo config, so the rewrite applies there too.
3. **Two binary traps when testing a PR-head build**: (a) `build/slang-<ver>-linux-x86_64/bin/slangc` is a DOWNLOADED PREBUILT OFFICIAL RELEASE (version without `-g<sha>` suffix, old mtime), not your PR build — its behavior is master/release behavior, don't use it; (b) the CMake version string is a CACHE value (`get_git_version` in cmake/GitVersion.cmake caches it in CMakeCache.txt), so `slangc -v` keeps reporting the FIRST configured commit after you check out a new head in the same build dir. Verify the rebuild really happened by checking a `.o` for a source that differs between the heads is newer than the checkout (`git diff --name-only <a> <b> -- 'source/slang/*.cpp'`), not by `-v`.

Also: default-opt SPIR-V emission needs the packaged downstream lib (`libslang-glslang-<ver>.so`) next to the Release binary — copy it from the dist dir into `build/Release/lib/` or default opt fails E00100 ('spirv-opt'), while `-O0` works without it. And `SLANG_RUN_SPIRV_VALIDATION=1` with slangc runs the embedded validator — exit 255 + the disassembly on mismatch, no external spirv-val needed.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797486670236-slang-worktree-pr-head-experiment-gotchas-15254-tr.md`_
