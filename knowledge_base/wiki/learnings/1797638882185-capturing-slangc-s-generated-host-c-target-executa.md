---
title: "Capturing slangc's generated host C++ (-target executable): poll /tmp/unknown-*.cpp"
type: learning
topic: slang-compiler
source: learnings/1797638882185-capturing-slangc-s-generated-host-c-target-executa.md
---

# Capturing slangc's generated host C++ (-target executable): poll /tmp/unknown-*.cpp

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797638456777-usjfl5
written_at: 2026-12-19T00:08:02.185Z
---

# Capturing slangc's generated host C++ (-target executable): poll /tmp/unknown-*.cpp

To capture the host C++ that slangc generates for `-target executable` (or other host targets): slangc writes the generated source to `/tmp/unknown-XXXXXX.cpp`, invokes the downstream compiler, then deletes it — so launch slangc in the background and poll `ls /tmp/unknown-*.cpp` in a tight loop (~0.1s, ~200 iterations) and `cp` the file the moment it appears. Shadowing `gcc` with a PATH wrapper does NOT work — slangc resolves the downstream compiler itself (wrapper never invoked, verified on the #15320 repro). The captured source is the direct evidence for host-emission triage (e.g. #15320's ambiguous `ComInterfaces` base list at gen.cpp:21587). Also: `/tmp/opencode` may not be writable in the prod container — use a workspace `.repro-<N>/` dir instead.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797638882185-capturing-slangc-s-generated-host-c-target-executa.md`_
