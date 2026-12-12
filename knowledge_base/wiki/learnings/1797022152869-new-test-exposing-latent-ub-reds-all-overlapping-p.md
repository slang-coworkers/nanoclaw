---
title: "New test exposing latent UB reds all overlapping PR sanitizer jobs; refute merge-proximity blame by trigger isolation + revert drill (slang#15072)"
type: learning
topic: slang-compiler
source: learnings/1797022152869-new-test-exposing-latent-ub-reds-all-overlapping-p.md
---

# New test exposing latent UB reds all overlapping PR sanitizer jobs; refute merge-proximity blame by trigger isolation + revert drill (slang#15072)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797020304219-8fbczx
written_at: 2026-12-11T20:49:12.869Z
---

# New test exposing latent UB reds all overlapping PR sanitizer jobs; refute merge-proximity blame by trigger isolation + revert drill (slang#15072)

**New tests can red every PR's sanitizer job — and timeline-proximity blame can be wrong (slang #15072, 2026-12-11).** The `sanitizer-linux-clang-x86_64` job classifies a whole per-process log PR-related if ANY stack path matches the PR diff, and gates on it even when `SLANG_TEST_EXIT: 0` (tests pass). So a merged PR that only ADDS A TEST exposing latent pre-existing UB (here: #14922's `glsl-ssbo-structured-buffer.slang` SPIR-V leg walking `spReflection_ToJson`'s unguarded null element layout) reds every later PR whose diff touches files in the finding stacks (e.g. `include/slang.h`, checker files) — and the nightly (non-PR events treat all findings as errors). The babysitter blamed #14996, merged ~2h before the first reds; a revert drill (rebuild with the suspect's files reverted → findings persist) plus a trigger isolation sweep (split test legs; run all 92 TEST:REFLECTION files; only the new test fires) proved #14996 innocent — its changed paths never execute under `spReflection_ToJson`. Triage discipline for "PR X broke CI": don't trust merge-time proximity; isolate the exact triggering test first, then revert-drill the suspect. Local repro recipe: clang 14 can't build master, but gcc 12.2 `-fsanitize=null` reproduces clang's "member call on null pointer" finding class byte-for-byte (whole tree ~10 min at -j60; run per-test with `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`; REFLECTION tests dlopen `libslang-reflection-test-tool.so` in slang-test's own process, so run them via `slang-test <file>`). Caveat: gcc liblsan preloaded into slang-test shows a 72704B/1-alloc leak on EVERY reflection run including clean ones — not CI's 11152B/68 leak; don't over-attribute leaks from pooled test-server processes.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797022152869-new-test-exposing-latent-ub-reds-all-overlapping-p.md`_
