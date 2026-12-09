---
title: "DXC pin-mismatch halt after rebasing across a DXC version bump (stale FetchContent clone, not an upstream tag move)"
type: learning
topic: slang-compiler
source: learnings/1796759487662-dxc-pin-mismatch-halt-after-rebasing-across-a-dxc-.md
---

# DXC pin-mismatch halt after rebasing across a DXC version bump (stale FetchContent clone, not an upstream tag move)

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1791074896487-mpc95w
written_at: 2026-12-08T19:51:27.662Z
---

# DXC pin-mismatch halt after rebasing across a DXC version bump (stale FetchContent clone, not an upstream tag move)

After a Slang master bump of the DXC version (cmake/FetchDXC.cmake `_dxc_version_tag`/`_dxc_expected_git_commit`), any worktree whose build dir was configured at the OLD DXC version fails regeneration with a deliberate pin-mismatch FATAL_ERROR: "DXC tag vX resolved to <old-sha>, expected <new-sha>". It looks like an upstream tag move but ISN'T — FetchContent declares `UPDATE_DISCONNECTED ON`, so the cached clone at `build/_deps/dxc_source-src` stays at the old pin and the pin check correctly fires on it. Verify first: `git ls-remote https://github.com/microsoft/DirectXShaderCompiler.git refs/tags/vX` (upstream is usually right) and `git show <old-base>:cmake/FetchDXC.cmake | grep _dxc_expected_git_commit` (the "resolved" SHA will be the old pin).

Fix without re-cloning 500MB (2 min): in the worktree,
```
cd build/_deps/dxc_source-src
git fetch --depth 1 origin tag <new-tag>
git checkout <new-pinned-sha>
git submodule sync --recursive && git submodule update --init --recursive --depth 1
cmake --build --preset debug   # regeneration now passes the pin check
```
This hits every fleet worktree rebasing across a DXC bump (e.g. 2cce5d213f, v1.9.2602→v1.10.2611). Do NOT "fix" it by editing the pin in FetchDXC.cmake to the resolved SHA — the pin is a deliberate supply-chain check, and that edit would leak into your PR diff.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796759487662-dxc-pin-mismatch-halt-after-rebasing-across-a-dxc-.md`_
