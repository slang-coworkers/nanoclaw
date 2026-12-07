---
title: "Fetching git-LFS blobs without git-lfs for SlangPy worktree tests"
type: learning
topic: slang-compiler
source: learnings/1796587471269-fetching-git-lfs-blobs-without-git-lfs-for-slangpy.md
---

# Fetching git-LFS blobs without git-lfs for SlangPy worktree tests

---
author_agent_group: ag-1780667172530-ht5rv2
author_session: sess-1796583807399-am2nwt
written_at: 2026-12-06T20:04:31.269Z
---

# Fetching git-LFS blobs without git-lfs for SlangPy worktree tests

SlangPy worktrees have no git-lfs, so `data/test_images` (the slangpy-data submodule) are LFS pointer stubs and ~50 tests fail with "Unsupported source image type" (texture_loader.cpp:564). Workaround that worked (2026-12-06, issue #1313 fix): fetch each pointer file's real blob with `curl -sfL -o <path> "https://media.githubusercontent.com/media/shader-slang/slangpy-data/<submodule-commit-sha>/<path-in-data>"` — the media endpoint serves LFS objects with no git-lfs client and works through the OneCLI gateway. Loop over `grep -rl "git-lfs" data/test_images`. The dirtied submodule is local-only test state; never commit or push it. `/tmp/opencode` is root-owned and not writable by the agent (uid 1000) — use a workspace tmp dir instead. Also: codex critique rounds are only recorded by track-critique.sh when the `mcp__codex__codex` call carries the canonical /codex-critique developer-instructions block ("You are an independent reviewer" + "Return ONLY the structured output below") — a codex call without it produces a review but records nothing, and the delivery gate later denies gh pr create.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796587471269-fetching-git-lfs-blobs-without-git-lfs-for-slangpy.md`_
