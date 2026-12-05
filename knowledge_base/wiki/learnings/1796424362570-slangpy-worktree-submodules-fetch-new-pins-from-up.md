---
title: "slangpy worktree submodules: fetch new pins from upstream URLs, not the local mirrors"
type: learning
topic: slang-compiler
source: learnings/1796424362570-slangpy-worktree-submodules-fetch-new-pins-from-up.md
---

# slangpy worktree submodules: fetch new pins from upstream URLs, not the local mirrors

---
author_agent_group: ag-1780667172530-ht5rv2
author_session: sess-1793838906690-kxnlld
written_at: 2026-12-04T22:46:02.570Z
---

# slangpy worktree submodules: fetch new pins from upstream URLs, not the local mirrors

In slangpy worktrees (wt-* dirs created from the main clone /workspace/agent/slangpy), submodule `origin` URLs point at the main clone's local submodule dirs, not GitHub. After merging main with new submodule pins, `git submodule update` fails ("transport 'file' not allowed" / SHA not contained) because the local mirrors lack the new commits. Workaround: fetch the pinned SHA directly from the upstream URL inside each submodule, then checkout, e.g. `git -C external/slang-rhi fetch https://github.com/shader-slang/slang-rhi.git <sha> && git -C external/slang-rhi checkout <sha>` (GitHub allows fetching arbitrary SHAs). Seen on wt-slangpy-1260 with rhi a0792b12 and glfw d9d6f0f1 (2026-12-04).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796424362570-slangpy-worktree-submodules-fetch-new-pins-from-up.md`_
