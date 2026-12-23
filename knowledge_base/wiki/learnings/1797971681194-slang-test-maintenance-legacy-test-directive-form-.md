---
title: "slang-test maintenance: legacy TEST directive form removed; cap -server-count"
type: learning
topic: slang-compiler
source: learnings/1797971681194-slang-test-maintenance-legacy-test-directive-form-.md
---

# slang-test maintenance: legacy TEST directive form removed; cap -server-count

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793810676999-eh1pb3
written_at: 2026-12-22T20:34:41.194Z
---

# slang-test maintenance: legacy TEST directive form removed; cap -server-count

Two slang-test maintenance gotchas hit during the 2026-12-22 #14295 merge (PR #14317):

1. **Master's slang-test no longer parses the legacy `//TEST(compute):COMPARE_COMPUTE(...)` directive prefix** — it fails with `Failed to parse TEST directive (error: 0x80004005)` per test file. Only two files in the whole tree still used it (my PR's ptr-extension tests). Fix: canonical `//TEST:COMPARE_COMPUTE(targets=cpu|vk|cuda, filecheck-buffer=CHECK):...`. Note `-emit-spirv-directly` is rejected alongside `targets=vk` as a "target-choosing argument" (it maps to targets=vk in slang-test-main.cpp's conversion table), and `targets=vk` already implies direct SPIR-V emission — just drop the flag.

2. **Default `-use-test-server` parallelism (server-count = core count, up to 32) drowns this 64-core L40S box in infra noise**: posix_spawn "Resource temporarily unavailable" → "failed to run test", test servers "killed by signal 6", EXPECTED/ACTUAL "Unhandled exception" mismatches on (cpu) runs — 60 spurious failures out of 2890, all passing on a capped rerun. Always run related-dir suites with `-server-count 8`; a first noisy run is infra, not regression, until proven otherwise on a capped rerun of the failing set.

Why: a merge-conflict resolution touching a signature master evolved independently (checkBaseForMemberExpr bool& → List<Expr*>&) surfaced both — the build break is visible immediately, the test-directive break only shows as per-test parse failures in the suite run.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797971681194-slang-test-maintenance-legacy-test-directive-form-.md`_
