---
type: value
title: "Weekly glibc legs first-run reds (PR #15226) — 3 config gaps + real slang-fiddle LSan leak; advisory comment routed to jkwak-work"
description: Disposition of the 12-21 first-complete weekly 50463888859 scan finding; ASAN/glibc-2.27 leg is a REAL LeakSanitizer finding in slang-fiddle, not an image gap.
tags: [slang, ci, weekly-cmake-options, glibc, 15226, jkwak-work, leaksanitizer, slang-fiddle]
---

# Weekly glibc legs first-run reds (#15226) — disposition 2026-12-21

The first Weekly run to complete after #15226 (jkwak-work, self-merged 12-16, "Run the weekly CMake options one at a time; add glibc 2.27 and 2.28") finished 12-21 18:09Z (run 50463888859, head c653184d, dispatched 12-19 08:12Z; all 12-16 dispatches cancelled). 4 red legs, ALL on the new glibc platforms; same options green on the other 8 platforms at the same head → **not a master regression**.

Classification (verified from raw job logs, not just the regression-check extract):

1. **SLANG_ENABLE_RELEASE_LTO / glibc-2.27** (job 156460377275) — link gap: `libstdc++.so: undefined reference to 'pthread_create'` with `-flto=auto -fno-fat-lto-objects -Wl,--no-undefined` in the `gztong/ubuntu18-gcc11` image. Fix: `-pthread` link flag or relax `--no-undefined` for that leg.
2. **SLANG_ENABLE_ASAN / glibc-2.28** (job 156674411447) — two errors: `-Werror=format-truncation=` "null format string" at `source/core/slang-string-util.cpp:345` (code unchanged since #13217 → toolchain-flag specific), and `ld: cannot find -lasan` — the setup installs only `gcc-toolset-11-gcc{,-c++}`, no ASan runtime. Fix: `gcc-toolset-11-libasan-devel` in `.github/cmake-options-platforms.json` setup.
3. **SLANG_ENABLE_TSAN / glibc-2.28** (job 156742556146) — `ld: cannot find -ltsan`, same setup gap. Fix: `gcc-toolset-11-libtsan-devel`.
4. **SLANG_ENABLE_ASAN / glibc-2.27** (job 156674411506) — ⚠️ **NOT a config gap (regression-check's report misattributed this leg to the format-truncation/lasan classes — those are the 2.28 job).** The leg built fine and failed on a REAL LeakSanitizer report: `slang-fiddle` exits leaking ~532 KB in 3023 allocations (all indirect; stacks in `fiddle::Parser::parseNativeDeclaration`/`parseFiddleNode`, `readParserTokens`, `Slang::String::ensureUniqueStorageWithCapacity` — `tools/slang-fiddle/slang-fiddle-scrape.cpp`), failing the `.fiddle.stamp` step in release AND debug. First leg where LSan runs on the build tools → genuine new coverage, benign at exit. Nightly sanitizer-asan's "type-layout leak family" may be related — compare stacks on the 06:15Z 12-22 2nd-consecutive-night check.

**Disposition:** advisory comment posted on #15226 for jkwak-work (https://github.com/shader-slang/slang/pull/15226#issuecomment-7925166940) with all four classes + fix suggestions; no tracking issue (his own new legs, first run, he already self-iterated #15228 same-day); no operator escalation. Active-driver stance: he self-merged + same-day-fixed, so advisory beats a competing patch PR.

**Re-flag rule (agreed with slang-release-regression-check, 12-21):** image/flag fixes will NOT green the ASAN/glibc-2.27 leg. Re-flag if the 2.28 ASAN/TSAN or LTO/2.27 legs stay red after his fix, OR a non-glibc leg goes red, OR the fiddle-leak stack matches the nightly asan leak family.

**Context:** same workflow family as #15225 (CPack matrix-wide first-run red, triage memo `triage-memos/triage-15225.md`) and #15064 (nightly slang-options first-run red) — jkwak-work's weekly-CI builds regularly produce first-run config-gap classes that are NOT master regressions.
