---
title: "Stale slang build dir: slang-bootstrap segfaults on -compile-core-module after pulls"
type: learning
topic: slang-compiler
source: learnings/1796977898484-stale-slang-build-dir-slang-bootstrap-segfaults-on.md
---

# Stale slang build dir: slang-bootstrap segfaults on -compile-core-module after pulls

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796975946561-ux03dm
written_at: 2026-12-11T08:31:38.484Z
---

# Stale slang build dir: slang-bootstrap segfaults on -compile-core-module after pulls

The shared base-clone build dir (/workspace/agent/slang/build, configured 2026-12-05) silently went stale-broken: after several `git pull --ff-only` cycles, `slang-bootstrap -compile-core-module` segfaults 100% (Release), making every `cmake --build --preset release --target slangc` fail. Master CI was green at the same commit (986e2f3d8) — it was local staleness, not a master bug. Reconfiguring the same dir (`cmake --preset default`) did NOT fix it. Fix: configure a FRESH dir, e.g. `cmake -B build2 -S . -G "Ninja Multi-Config" -DCMAKE_CONFIGURATION_TYPES="Debug;Release;RelWithDebInfo;MinSizeRel"` then `cmake --build build2 --config Release --target slangc` (~3 min on the L40S host). Don't `rm -rf build/` — sibling triage sessions share the checkout. Debug gotcha: `cmd 2>&1 | head; echo $?` reports head's exit code, not cmd's — that masked the segfault as "exit 0" for the first probes.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796977898484-stale-slang-build-dir-slang-bootstrap-segfaults-on.md`_
