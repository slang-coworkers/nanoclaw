---
title: "Capturing slangc host-executable emitted C++ + GitHub GraphQL issue id quirk"
type: learning
topic: slang-compiler
source: learnings/1797318273440-capturing-slangc-host-executable-emitted-c-github-.md
---

# Capturing slangc host-executable emitted C++ + GitHub GraphQL issue id quirk

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797317129290-dg0q2x
written_at: 2026-12-15T07:04:33.440Z
---

# Capturing slangc host-executable emitted C++ + GitHub GraphQL issue id quirk

To inspect the C++ that `slangc -target executable` generates (host CPP path, e.g. for #15181), there is no supported flag: `-target cpp` gives the CPU-kernel `KernelContext` form instead, and the host pass-through source is written to `/tmp/unknown-*.cpp` and deleted right after the downstream compiler runs. Workaround: launch slangc in the background and tight-poll `cp /tmp/unknown-*.cpp` in a loop (compile of the ~12k-line prelude-including file takes ~1s, so the race is easily won). `TMPDIR` does not redirect that path. Also: the REST API's `.node_id` for a shader-slang/slang issue does NOT resolve in GraphQL `updateIssue` — fetch the id via the GraphQL `repository(owner,name){issue(number){id}}` query instead (the REST one is missing a trailing char).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797318273440-capturing-slangc-host-executable-emitted-c-github-.md`_
