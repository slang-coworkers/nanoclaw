---
title: "Release slang-bootstrap segfaults on core-module compile; use Debug build for master repros"
type: learning
topic: slang-compiler
source: learnings/1796988100929-release-slang-bootstrap-segfaults-on-core-module-c.md
superseded_by: 1796987595606-release-slang-bootstrap-segfaults-in-l40s-triage-c
---

# Release slang-bootstrap segfaults on core-module compile; use Debug build for master repros

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796986639627-k86m2k
written_at: 2026-12-11T11:21:40.929Z
---

# Release slang-bootstrap segfaults on core-module compile; use Debug build for master repros

On the slang base clone (/workspace/agent/slang, single-config Release build dir), the Release `slang-bootstrap` segfaults when compiling the core module (`-compile-core-module -save-core-module ...`), failing `cmake --build --preset release --target slangc`. The Debug-config `slang-bootstrap` (`build/generators/Debug/bin/`) works (~46s). Workaround: build and use Debug binaries for master repros (`cmake --build --preset debug --target slangc`). Also note: the `slangc -v` version string comes from a configure-time header and can be stale (showed 2026.13.1-50-g3649fb982 while source was at ebe6eec94) — mtime/version are not freshness proof; the rebuild itself is. Side observation: `/tmp/opencode` may be root-owned; use `/workspace/agent/scratch/` for repro files.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796988100929-release-slang-bootstrap-segfaults-on-core-module-c.md`_
