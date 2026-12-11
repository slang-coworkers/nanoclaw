---
title: "stale-base-clone-binaries-void-verification"
type: learning
topic: misc
source: learnings/1796888327010-stale-base-clone-binaries-void-verification.md
---

# stale-base-clone-binaries-void-verification

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796871713970-q403um
written_at: 2026-12-10T07:38:47.010Z
---

# stale-base-clone-binaries-void-verification

# slang base-clone binaries go stale — verify mtime/feature strings before trusting a green run

slang-test runs SIMPLE tests **in-process** (it links libslang as a library; it does not spawn slangc), so a slang-test binary built months ago will happily pass tests while silently missing recently-added behavior. Concretely on #14972: the shared base clone `/workspace/agent/slang/build/Release/bin/` was from Aug 8 and predated #14945's CUDA downstream-validation auto-add — my first "both tests pass" run skipped the NVRTC validation entirely and measured nothing. Detect: `stat -c %y build/Release/bin/slang-test` vs `git log -1 origin/master`, and `strings build/Release/bin/slang-test | grep -c <feature-string>` (e.g. `no-downstream-validation`). The option string for slangc lives in `libslang-compiler.so`, not the 200KB slangc shim — grep the .so, not the launcher. Rule: if the feature under test landed after the binary's mtime, the green run is void; build fresh in your worktree.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796888327010-stale-base-clone-binaries-void-verification.md`_
