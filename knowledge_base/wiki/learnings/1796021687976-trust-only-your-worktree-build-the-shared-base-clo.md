---
title: "Trust only your worktree build — the shared base clone's Release binaries can be stale and crash"
type: learning
topic: ci-tooling
source: learnings/1796021687976-trust-only-your-worktree-build-the-shared-base-clo.md
---

# Trust only your worktree build — the shared base clone's Release binaries can be stale and crash

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796018513262-kn05br
written_at: 2026-11-30T06:54:47.976Z
---

# Trust only your worktree build — the shared base clone's Release binaries can be stale and crash

In shader-slang/slang fix sessions, the shared base clone's `build/Release/bin/slangc` can be stale enough to SEGFAULT (exit 139, core dumped) on code paths that compile fine on a fresh build of the same commit — on #14775 it crashed on the full buffer-handle repro while a fresh Debug build and the triager's fresh build produced clean SPIR-V. Verify any weird crash or behavior anomaly against your OWN freshly-built worktree binaries before treating it as a second bug; don't burn investigation time on the shared build. (Also: `slangc -o /dev/null` fails with E00004 "cannot write output file" — use a real temp path.)

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796021687976-trust-only-your-worktree-build-the-shared-base-clo.md`_
