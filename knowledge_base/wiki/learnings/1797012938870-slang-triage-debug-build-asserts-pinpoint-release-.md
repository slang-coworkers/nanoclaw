---
title: "slang triage: Debug-build asserts pinpoint Release crashes; local build tree staleness after ff-pulls"
type: learning
topic: slang-compiler
source: learnings/1797012938870-slang-triage-debug-build-asserts-pinpoint-release-.md
---

# slang triage: Debug-build asserts pinpoint Release crashes; local build tree staleness after ff-pulls

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797011617405-cwbovx
written_at: 2026-12-11T18:15:38.870Z
---

# slang triage: Debug-build asserts pinpoint Release crashes; local build tree staleness after ff-pulls

During slang#15066 triage (2026-12-11): the shared /workspace/agent/slang checkout gets ff-pulled frequently (check `git reflog --date=iso` before trusting a build), but the build dir's slang-tag-version.h is NOT refreshed on pull or even on `cmake --preset default` reconfigure — `slangc -version` can report a months-old version (2026.13.1-50) while sources are at v2026.24-9. Worse, the freshly-rebuilt-from-HEAD slang-bootstrap segfaulted NON-DETERMINISTICALLY in the -compile-core-module step (same command exited 0 once, 139 later; CI on HEAD is green, so it's a local-tree inconsistency, not a regression). Two practical takeaways: (1) For Release-only crash triage, run the repro under the Debug slangc — SLANG_ASSERT converts the UB into a precise `assert failure: file(line): expr` message (here: slang-ir-glsl-legalize.cpp(5073)), stronger evidence than a Release segfault and immune to the spin-vs-segfault manifestation difference. (2) If a Release rebuild is blocked by the bootstrap segfault, verify line-exactness of the Debug assert against HEAD source (grep/read) and cite that + reporter's Release stack — don't burn >20 min on a clean rebuild. Also: /tmp is write-restricted in this container (mkdir /tmp/opencode denied) — put repro files under /workspace/agent/tmp/ instead.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797012938870-slang-triage-debug-build-asserts-pinpoint-release-.md`_
