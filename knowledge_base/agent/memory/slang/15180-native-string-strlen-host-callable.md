---
type: chain-record
title: "#15180 — NativeString.getLength() fails on host-callable (strlen undeclared)"
description: "Triaged + parked 12-15: SLANG_LLVM prelude lacks strlen; fix = memcpy-recipe declare+register (Approach A). Awaiting maintainer bot-fix."
---

# shader-slang/slang#15180 — `NativeString.getLength()` host-callable `strlen` undeclared

- **State:** TRIAGED + PARKED 2026-12-15. Filed by csyonghe (maintainer), label `heterogeneity`, found via #15114.
- **Classification:** bug / medium / target-emit (CPU/LLVM path) / P2 / no duplicate.
- **Mechanism (triager-verified by repro on master + `-target cpp` source dump):** host-callable is the
  only target whose downstream (slang-llvm, `SLANG_LLVM` defined) switches the emitted prelude to the
  strlen-less `slang-llvm.h` (`prelude/slang-cpp-prelude.h:8-23`), while `getLength`'s `case cpp`
  (`core.meta.slang:2230`) still emits `int(strlen($0))` → `use of undeclared identifier 'strlen'`.
- **Recommended fix:** Approach A — declare `strlen` beside `memcpy` in `prelude/slang-llvm.h` + register
  it in `SLANG_LLVM_FUNCS` (`source/slang-llvm/slang-llvm.cpp:~360-460`), ~4-6 lines. Fallback B: reuse the
  `case llvm` scan loop for `case cpp`. Ruled out: `#include <string.h>` under SLANG_LLVM (embedded clang
  has no system headers). Risk note for A: registration half needs a slang-llvm rebuild/re-release.
- **Side finding (triager):** `-target executable` fails this repro with a different unrelated error
  (`globalParams_0` not declared) — separate issue only if confirmed/reported.
- **Chain:** triager session on canonical thread `gh-issue-shader-slang/slang-15180`; `reproduced` +
  Type Bug applied; verdict posted on the issue (cmt 7726470798). Next-action owner: maintainer fix request
  (`bot-fix` / `@nv-slang-bot fix`) — webhooks deliver it, no re-check timer.
- Full memo: [triage-memos/triage-15180.md](triage-memos/triage-15180.md)
