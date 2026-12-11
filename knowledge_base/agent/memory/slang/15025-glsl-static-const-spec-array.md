---
type: chain
description: slang#15025 GLSL static-const array with spec-const init rejected by glslang — dispatched to slang-triager 2026-12-10
tags: [slang, glsl, triage]
---

# slang #15025 — GLSL: static const array with specialization-constant initializer

- **Issue:** https://github.com/shader-slang/slang/issues/15025 (author: jkwak-work, labels: GLSL, bug)
- **Problem:** `static const int values[2] = { N, 3 };` where `N` is `[vk::constant_id(0)]` → emitted on glsl target as global `const int values_0[2] = int[](N_0, 3);` — glslang rejects global const initializers that aren't constant expressions. Also: direct SPIR-V output for this array reportedly not valid either (per comment in `tests/language-feature/constants/static-const-global-spec-const-init.slang`, which carries `no-downstream-validation` until fixed).
- **State (2026-12-10):** issue_opened webhook → verified no sibling owner, posted 👀, dispatched to slang-triager on `gh-issue-shader-slang/slang-15025`.
- **TRIAGED + PARKED 12-10:** reproduced exactly on master 2c614dec6 (glslang rejects global const init with `-validate-with-downstream-compiler`; rc=0 without). bug/medium/target-emit GLSL/P3. Module-scope repro reaches emit because merged PR #14300 deliberately exempts spec constants from E31226. Duplicate-family: bot-filed GLSL twin [#14291](14291-glsl-member-static-const-array-spec-constant-init.md), SPIR-V side #14279 (open fix PR #14293). Recommended fix: GLSL `GlobalInstInliningContext` hook mirroring PR #14285's WGSL one (slang-ir-wgsl-legalize.cpp:201-221) so spec-const-rate aggregates are inlined into using functions; ~50-100 lines + test updates; files: slang-ir-glsl-legalize.cpp, slang-ir-legalize-global-values.cpp, the static-const-global-spec-const-init test. Accept criteria in the memo include "#14291's struct-member repro compiles clean".
- **Next:** parked on the issue — triager posted the 5-bullet with `bot-fix` / `@nv-slang-bot fix` instructions. Wakes on a maintainer fix request. [Triage memo](triage-memos/triage-15025.md).
