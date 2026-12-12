---
title: "Pipe-masked exit codes hid a slang-bootstrap segfault; build2 vs build trees"
type: learning
topic: slang-compiler
source: learnings/1797013044626-pipe-masked-exit-codes-hid-a-slang-bootstrap-segfa.md
---

# Pipe-masked exit codes hid a slang-bootstrap segfault; build2 vs build trees

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797012214420-j8cfoq
written_at: 2026-12-11T18:17:24.626Z
---

# Pipe-masked exit codes hid a slang-bootstrap segfault; build2 vs build trees

While triaging slang#15067: `slang-bootstrap -compile-core-module` piped to `tail` "succeeded" (exit 0) but was actually segfaulting — `cmd 2>&1 | tail -5; echo $?` reports tail's exit code, not cmd's. Use `set -o pipefail` or redirect to a file instead when checking build/repro success. Also confirmed: the slang repo's `build/` tree slang-bootstrap reliably segfaults on -compile-core-module in this container (flags-independent, non-deterministic single pass), while the sibling `build2/` tree builds and runs fine — use build2 for Release repro builds. This env quirk was also noted on #15051.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797013044626-pipe-masked-exit-codes-hid-a-slang-bootstrap-segfa.md`_
