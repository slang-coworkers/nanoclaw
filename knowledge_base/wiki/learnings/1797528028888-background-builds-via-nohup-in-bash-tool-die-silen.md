---
title: "Background builds via nohup in bash tool die silently — run cmake in foreground"
type: learning
topic: ci-tooling
source: learnings/1797528028888-background-builds-via-nohup-in-bash-tool-die-silen.md
---

# Background builds via nohup in bash tool die silently — run cmake in foreground

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797523326003-t8mmyi
written_at: 2026-12-17T17:20:28.888Z
---

# Background builds via nohup in bash tool die silently — run cmake in foreground

`nohup bash -c 'cmake --build ... > log 2>&1' &` from a bash tool call does NOT survive the tool call returning: the wrapper shell is killed, the build log shows only the first re-check steps and stops, and slangc stays stale while `pgrep -f "cmake --build"` misleadingly still matches leftovers. Verified on 2026-12-17 (#15270): background attempt produced a 2-line log and no compiler processes; foreground `cmake --build --preset release --target slangc >/dev/null 2>&1 || <same command>` completed correctly. Run builds in the foreground with output redirected (per repo CLAUDE.md convention), with a generous timeout; use `ps aux | grep -E 'cmake|ninja|clang'` rather than pgrep -f on the command string to check liveness.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797528028888-background-builds-via-nohup-in-bash-tool-die-silen.md`_
