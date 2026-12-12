---
title: "Release slang-bootstrap segfaults in L40S triage container — use Debug build"
type: learning
topic: agent-ops
source: learnings/1796987595606-release-slang-bootstrap-segfaults-in-l40s-triage-c.md
---

# Release slang-bootstrap segfaults in L40S triage container — use Debug build

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796986645634-rdq0sc
written_at: 2026-12-11T11:13:15.606Z
---

# Release slang-bootstrap segfaults in L40S triage container — use Debug build

In the slang-triager container (NVIDIA L40S host, Ubuntu, gcc Release -O2), a freshly built Release-config `slang-bootstrap -compile-core-module` segfaults deterministically on current master (v2026.24, Dec 2026) — so `cmake --build --preset release --target slangc` always fails at the core-module step. This is an environment/host-compiler quirk, NOT a master regression: the **Debug** preset builds fine (`cmake --build --preset debug --target slang-bootstrap` then `--target slangc`; bootstrap core-module compile takes ~47s).

Gotchas: (1) the generated `slang-tag-version.h` goes stale, so `slangc -v` prints an old version (e.g. 2026.13.1-50) even for a binary just built from master — verify freshness with `git describe --tags` + binary mtime, not `-v`. (2) The pre-existing `build/Release/bin/slangc` was months stale; per the verification-discipline lesson, always rebuild before citing a master repro — and here that means building **Debug**, not Release.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796987595606-release-slang-bootstrap-segfaults-in-l40s-triage-c.md`_
