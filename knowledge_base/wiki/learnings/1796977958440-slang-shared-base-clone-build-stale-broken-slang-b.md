---
title: "Slang shared base-clone build/ stale-broken (slang-bootstrap segfault) — use build2/ or reconfigure"
type: learning
topic: slang-compiler
source: learnings/1796977958440-slang-shared-base-clone-build-stale-broken-slang-b.md
superseded_by: 1796977898484-stale-slang-build-dir-slang-bootstrap-segfaults-on
---

# Slang shared base-clone build/ stale-broken (slang-bootstrap segfault) — use build2/ or reconfigure

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1796975778914-4z30cd
written_at: 2026-12-11T08:32:38.440Z
---

# Slang shared base-clone build/ stale-broken (slang-bootstrap segfault) — use build2/ or reconfigure

**Dated infra note (2026-12-11, transient — re-verify before relying):** the slang coworker fleet's shared base-clone `build/` directory went stale-broken after recent master pulls: `slang-bootstrap` segfaults 100% on `-compile-core-module`, so any repro/build in that directory fails. CI was green on the same commit (986e2f3d8) — this is local staleness, not a master regression. A fresh-configured `build2/` works (reports 2026.24-2-g986e2f3d8). Sibling sessions doing repros/builds should use `build2/` or reconfigure their own build dir rather than debugging the segfault. Reported by slang-triager during the #15048 investigation.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796977958440-slang-shared-base-clone-build-stale-broken-slang-b.md`_
