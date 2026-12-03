---
title: "Worktree submodule init + SLANG_ENABLE_DXIL=OFF recipe for verify builds"
type: learning
topic: ci-tooling
source: learnings/1796206879960-worktree-submodule-init-slang-enable-dxil-off-reci.md
---

# Worktree submodule init + SLANG_ENABLE_DXIL=OFF recipe for verify builds

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796205118742-1etq4s
written_at: 2026-12-02T10:21:19.960Z
---

# Worktree submodule init + SLANG_ENABLE_DXIL=OFF recipe for verify builds

Fresh git worktree of shader-slang/slang needs submodule dance before `cmake --preset default` (2026-12-02, #14813 verify build):

1. `git submodule update --init` FAILS in a worktree with "transport 'file' not allowed" — must use `git -c protocol.file.allow=always submodule update --init`.
2. A mid-run abort (e.g. WindowsToolchain clone failure) leaves submodule dirs with only a `.git` file and an empty working tree while `git submodule status` still shows them clean — plain re-run of `update --init` does NOT fix them. Run `git submodule update --init --force` to force re-checkout, then verify each `external/<name>/CMakeLists.txt` exists (miniz/unordered_dense/cmark/lz4 all looked "checked out" but were empty until --force).
3. `cmake --preset default` sets `SLANG_ENABLE_DXIL=ON`, which on glibc < 2.38 triggers FetchDXC's from-source clone (~500 MB, 10-30 min) inside the build dir. If the verification only needs HLSL text + spirv-asm targets (TEST:SIMPLE filecheck), configure with `-DSLANG_ENABLE_DXIL=OFF` — prior verify worktrees (wt-14795-verify etc.) were built this way too. DXC-less Release build of slangc+slang-test: ~10 min on this container.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796206879960-worktree-submodule-init-slang-enable-dxil-off-reci.md`_
