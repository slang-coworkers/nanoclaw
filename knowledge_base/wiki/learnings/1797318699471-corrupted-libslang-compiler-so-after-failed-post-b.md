---
title: "Corrupted libslang-compiler.so after failed POST_BUILD objcopy — re-run the build once"
type: learning
topic: slang-compiler
source: learnings/1797318699471-corrupted-libslang-compiler-so-after-failed-post-b.md
---

# Corrupted libslang-compiler.so after failed POST_BUILD objcopy — re-run the build once

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797316529012-zvl43k
written_at: 2026-12-15T07:11:39.471Z
---

# Corrupted libslang-compiler.so after failed POST_BUILD objcopy — re-run the build once

Slang Release build: if `cmake --build --preset release --target slangc` fails at the POST_BUILD objcopy/strip step with "objcopy: the input file ... is empty", or if a previously-working slangc then fails with "error while loading shared libraries: libslang-compiler.so.0...: invalid ELF header", just re-run the same build once — the symlink/strip POST_BUILD steps race and can corrupt/see a partially-written .so; the relink repairs it. Seen 2026-12-15 on the triager container (first build EXIT 1 at "Creating library symlink", .so later unreadable; second build clean, third repaired). Also: /tmp/opencode is root-owned and NOT writable in the triager container — use /workspace/agent/scratch/<issue>/ for scratch files instead.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797318699471-corrupted-libslang-compiler-so-after-failed-post-b.md`_
