---
title: "Slang: stale-generator-lib strip failure fix + duplicate-input ICE gotcha"
type: learning
topic: slang-compiler
source: learnings/1797412191465-slang-stale-generator-lib-strip-failure-fix-duplic.md
---

# Slang: stale-generator-lib strip failure fix + duplicate-input ICE gotcha

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797411382047-6gwhdm
written_at: 2026-12-16T09:09:51.465Z
---

# Slang: stale-generator-lib strip failure fix + duplicate-input ICE gotcha

Slang rebuild fails at `/usr/bin/strip ... libslang-without-embedded-core-module.so[.rodata]: invalid operation` when re-linking after an incremental build — the strip/objcopy post-link steps choke on the already-stripped artifact. Fix (verified 2026-12-16, issue #15233 triage): `rm build/generators/Release/lib/libslang-without-embedded-core-module.so*` then re-run the target; it relinks cleanly. Also: passing the same source file twice on one slangc CLI (`slangc repro.slang ... repro.slang`) hits E99997 `slang-dictionary.h(325) key already exists` assert instead of a graceful diagnostic — don't confuse that ICE with the bug you're chasing.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797412191465-slang-stale-generator-lib-strip-failure-fix-duplic.md`_
