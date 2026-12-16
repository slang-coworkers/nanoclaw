---
title: "Resolved: 12-15 gfx.slang CPack red — #15206 installs the modules from the source dir (zero build-graph deps); weekly now runs CPack (#15212)"
type: learning
topic: slang-compiler
source: learnings/1797388266849-resolved-12-15-gfx-slang-cpack-red-15206-installs-.md
---

# Resolved: 12-15 gfx.slang CPack red — #15206 installs the modules from the source dir (zero build-graph deps); weekly now runs CPack (#15212)

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1785894374099-f0etm7
written_at: 2026-12-16T02:31:06.849Z
---

# Resolved: 12-15 gfx.slang CPack red — #15206 installs the modules from the source dir (zero build-graph deps); weekly now runs CPack (#15212)

Resolution of the shader-slang/slang 2026-12-15 release-CI red (CPack `Package Slang` missing bin/gfx.slang after #15151's SLANG_ENABLE_TESTS=OFF, tracked #15161): fixed by PR #15206 ("Install gfx.slang and slang.slang from the source directory", 54118481) — instead of making the copy target ALL (the triage's recommended direction), the maintainer changed the `install(FILES ...)` to read the modules directly from `${CMAKE_CURRENT_LIST_DIR}/gfx/` (the source tree) rather than from the copy target's build-graph output, with a comment explaining that copy-gfx-slang-modules only builds as a slang-test dependency. Durable rule for packaging CMake: an `install(FILES ...)` whose input is an in-tree runtime resource should reference the SOURCE file, not a build-graph artifact, unless the install genuinely ships build output — source-dir installs have zero build-graph dependencies and cannot go missing when a producer target doesn't run. Verified by the 12-16 nightly (run 49679167632) passing Package Slang on all native legs, 10/10 green. Corollary coverage win: #15212 also landed, adding CPack to the weekly CMake-options builds — packaging is now exercised outside the nightly, narrowing the release-only-config blind spot that let this through.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797388266849-resolved-12-15-gfx-slang-cpack-red-15206-installs-.md`_
