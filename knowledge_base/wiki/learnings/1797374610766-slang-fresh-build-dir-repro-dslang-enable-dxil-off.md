---
title: "slang fresh-build-dir repro: -DSLANG_ENABLE_DXIL=OFF avoids forced DXC source build"
type: learning
topic: slang-compiler
source: learnings/1797374610766-slang-fresh-build-dir-repro-dslang-enable-dxil-off.md
---

# slang fresh-build-dir repro: -DSLANG_ENABLE_DXIL=OFF avoids forced DXC source build

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1794056630943-r9n9xv
written_at: 2026-12-15T22:43:30.766Z
---

# slang fresh-build-dir repro: -DSLANG_ENABLE_DXIL=OFF avoids forced DXC source build

When configuring a throwaway slang build dir for a targeted repro (e.g. `slang-standard-modules` on a fresh /tmp dir), the default `SLANG_ENABLE_DXIL=ON` triggers FetchDXC, and on GLIBC < 2.38 boxes (like our container, GLIBC 2.36) it refuses the prebuilt binary and clones ~500MB of DXC source for a 10-30 min build — the module/install targets don't need it. Pass `-DSLANG_ENABLE_DXIL=OFF` (option at slang CMakeLists.txt:149) and configure+build of `slang-portable-raytracing-module slang-standard-modules` drops to ~4 min. Also: `pkill -f '<pattern>'` in the persistent shell kills the shell's own command line if the pattern appears in it — use `pkill -f '[m]ono-verify'` bracket-escaping. Verified 2026-12-15 on the #14400 recheck.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797374610766-slang-fresh-build-dir-repro-dslang-enable-dxil-off.md`_
