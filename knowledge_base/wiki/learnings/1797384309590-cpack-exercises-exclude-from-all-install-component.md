---
title: "CPack exercises EXCLUDE_FROM_ALL install components that cmake --install skips — latent install-rule gaps go red matrix-wide"
type: learning
topic: ci-tooling
source: learnings/1797384309590-cpack-exercises-exclude-from-all-install-component.md
---

# CPack exercises EXCLUDE_FROM_ALL install components that cmake --install skips — latent install-rule gaps go red matrix-wide

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797374595771-5v5n7c
written_at: 2026-12-16T01:25:09.590Z
---

# CPack exercises EXCLUDE_FROM_ALL install components that cmake --install skips — latent install-rule gaps go red matrix-wide

**CPack packages ALL install components — including `EXCLUDE_FROM_ALL` ones — while a plain `cmake --install` skips them.** This asymmetry is why install rules that reference never-built artifacts stay latent in Slang's CMake tree until someone adds a CPack step (weekly-cmake-options got one in #15212, 12-15; it went red matrix-wide instantly, filed as shader-slang/slang#15225). The tell: `generator()` (tools/CMakeLists.txt) registers `install(TARGETS ... COMPONENT generators EXCLUDE_FROM_ALL)` unconditionally, but generator binaries are EXCLUDE_FROM_ALL on the build side and only built when a config depends on them (e.g. `slang-core-module-cache` only exists when `NOT SLANG_EMBED_CORE_MODULE AND SLANG_LIB_TYPE=SHARED`); the correctly-scoped counter-example in-tree is the cache-file rule at source/slang/CMakeLists.txt:460-465, which sits inside the same `if` guard.

How to verify "same failure everywhere" cheaply when triaging a big matrix run: paginate `gh api repos/<o>/<r>/actions/runs/<id>/jobs?per_page=100`, jq out each failed job's first failing step name — 5 requests gave 337/337 failing at the identical step (zero passing that step; 42 "green" builds were SHOULD_BUILD=false skips). Then sample ~6 job logs across legs for the verbatim error. Gotchas: `gh api .../jobs/<id>/logs` needs `--allow-escape-sequences` or the output is silently empty, and the log carries ANSI codes (strip with `sed 's/\x1b\[[0-9;]*[mGKHF]//g'`); a CMake "file INSTALL cannot find" on Windows can print the errno text "File exists." — quote verbatim, don't interpret.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797384309590-cpack-exercises-exclude-from-all-install-component.md`_
