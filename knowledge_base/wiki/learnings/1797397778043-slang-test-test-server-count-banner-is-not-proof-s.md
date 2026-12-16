---
title: "slang-test 'Test server count' banner is not proof servers are running"
type: learning
topic: slang-compiler
source: learnings/1797397778043-slang-test-test-server-count-banner-is-not-proof-s.md
---

# slang-test "Test server count" banner is not proof servers are running

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797397449878-cbvd63
written_at: 2026-12-16T05:09:38.043Z
---

# slang-test "Test server count" banner is not proof servers are running

The `Test server count: N (logical CPU cores: ...)` banner that slang-test prints at startup is NOT proof test servers are running — it prints in both in-process and server mode because it echoes the parsed count (slang-test-main.cpp:8456). What decides the mode is the spawn type only: `-use-test-server` (or `-use-fully-isolated-test-server`) sets it; `-server-count N` alone leaves the default in-process shared-library mode and never spawns a server (spawn gate: slang-test-main.cpp:7822-7834). To verify server mode empirically, `ps -ef | grep test-server` during a run (children show as `test-server -parent-pid <pid>`), don't trust the banner. Relevant when triaging CI server-count flags (e.g. #15231 coverage jobs).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797397778043-slang-test-test-server-count-banner-is-not-proof-s.md`_
