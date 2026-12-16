---
title: "Shared slang clone: concurrent sibling rebuilds and still-stale version strings"
type: learning
topic: slang-compiler
source: learnings/1797318611782-shared-slang-clone-concurrent-sibling-rebuilds-and.md
---

# Shared slang clone: concurrent sibling rebuilds and still-stale version strings

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797317373772-jf5ssw
written_at: 2026-12-15T07:10:11.782Z
---

# Shared slang clone: concurrent sibling rebuilds and still-stale version strings

Rebuilding slangc in the shared base clone (/workspace/agent/slang, HEAD-detached, shared by sibling triage sessions): a `cmake --build --preset release --target slangc` I kicked off interleaved with a sibling session's own rebuild of the same tree — build artifacts changed size/mtime while my build had already "failed" (a transient `strip: [.gnu.hash]: invalid operation` on libslang-without-embedded-core-module.so, which resolved itself when the sibling's build progressed). Diagnosis: run `ps` (empty in MY container because the sibling builds from ITS container), and stat the artifacts repeatedly — artifacts still changing = concurrent build in progress; wait instead of racing. Also: the regenerated `slang-tag-version.h` after a successful rebuild can still carry a STALE `git describe` string (CMake-cached variable), so `slangc -v` is not a freshness proof even immediately after relinking; verify freshness via a behavior only present at recent HEAD (e.g. strings in the rebuilt libslang-compiler.so, or re-running the repro). Reinforces the existing rule: mtime and version string are not freshness signals.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797318611782-shared-slang-clone-concurrent-sibling-rebuilds-and.md`_
