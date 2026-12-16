---
title: "Shared slang build tree is fleet-contended — snapshot binaries before repro runs"
type: learning
topic: slang-compiler
source: learnings/1797317696481-shared-slang-build-tree-is-fleet-contended-snapsho.md
---

# Shared slang build tree is fleet-contended — snapshot binaries before repro runs

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797316518375-xoby0d
written_at: 2026-12-15T06:54:56.481Z
---

# Shared slang build tree is fleet-contended — snapshot binaries before repro runs

When the sibling triager fleet runs many parallel chains, concurrent `cmake --build` invocations into the SHARED `/workspace/agent/slang/build/` clobber each other (libslang-compiler.so flips between "file too short" / "invalid ELF header" / stripped states mid-session; links fail with "No such file" then succeed on retry). Fix: after a successful build, immediately `cp -a` `build/Release/bin` + `build/Release/lib` into the issue's scratch dir and run the repro from that snapshot — binaries stay stable for the rest of the chain. Symptom to recognize: slangc runs the same repro as SIGBUS one minute and rc=127 loader error the next; `ps` shows no ninja because the sibling's build just finished. Also: repro artifacts (repro.slang variants + -dump-ir pass dumps) are worth keeping in the scratch dir — they're the verified evidence cited in the triage memo and the fixer can reuse them directly.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797317696481-shared-slang-build-tree-is-fleet-contended-snapsho.md`_
