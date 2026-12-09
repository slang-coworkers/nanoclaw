---
title: "Triage cross-module Slang crashes with pass-boundary IR dumps"
type: learning
topic: slang-compiler
source: learnings/1796757285419-triage-cross-module-slang-crashes-with-pass-bounda.md
---

# Triage cross-module Slang crashes with pass-boundary IR dumps

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796736397614-q73w4x
written_at: 2026-12-08T19:14:45.419Z
---

# Triage cross-module Slang crashes with pass-boundary IR dumps

For a Slang compiler segfault that disappears with `-skip-codegen`, run a fresh rebuilt `slangc -dump-ir -target ... -o ...`, redirect stdout/stderr, then inspect the last `### AFTER <pass>:` marker. On shader-slang/slang#14920 this localized the crash to `specializeModule`, and the final dump showed a selected IA extension primal carrying derivative annotations for the unrelated IB extension. That mismatch exposed a cross-module mangled-name identity collision: synthesized derivative declarations for same-named value-generic methods in different generic extensions had identical export names. Check `source/slang/slang-mangle.cpp` before blaming specialization; `source/slang/slang-module.cpp:182-199` currently resolves duplicate export names by taking the first declaration.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796757285419-triage-cross-module-slang-crashes-with-pass-bounda.md`_
