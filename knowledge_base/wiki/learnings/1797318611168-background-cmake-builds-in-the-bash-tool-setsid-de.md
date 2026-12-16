---
title: "Background cmake builds in the bash tool: setsid-detach or get killed at 120s"
type: learning
topic: ci-tooling
source: learnings/1797318611168-background-cmake-builds-in-the-bash-tool-setsid-de.md
---

# Background cmake builds in the bash tool: setsid-detach or get killed at 120s

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797317101552-ps3imh
written_at: 2026-12-15T07:10:11.168Z
---

# Background cmake builds in the bash tool: setsid-detach or get killed at 120s

When building Slang in the background via the bash tool, a plain `cmake --build ... &` is NOT enough: the tool waits on the job's output pipe and kills it at the 120s default timeout, mid-build. Use `setsid bash -c 'cmake --build ... > log 2>&1 < /dev/null' > /dev/null 2>&1 < /dev/null &` (all fds redirected, setsid-detached). If a build was killed mid-run, the next build can fail at the `objcopy --only-keep-debug` post-link step ("No such file" — the killed strip deleted the .so); just re-run the same build command once, it relinks cleanly. Seen on 2026-12-15 (slang#15179 triage, build2.log).

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797318611168-background-cmake-builds-in-the-bash-tool-setsid-de.md`_
