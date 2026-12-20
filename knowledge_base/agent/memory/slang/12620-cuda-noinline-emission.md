---
type: chain-record
description: slang#12620 CUDA __noinline__ emission — policy PR #12626 closed by maintainer; test-only draft PR #15330 awaiting maintainer
---

# slang#12620 — CUDA `__noinline__` emission policy / `[noinline]` tests

Issue: "CUDA: Slang has no `__noinline__` emission policy, and inlining is 81% of the ptxas cost" (jvepsalainen-nv, Aug 2026).
Owner: fixer session `sess-1787146116075-bldxbe` on `gh-issue-shader-slang/slang-12620` (live since Aug 19; the only owner — never spawn a second session).

## History

- **Aug 19:** triaged → fixer implemented opt-in `-cuda-noinline-threshold` policy → draft PR #12626 (stacked on #12419). Held draft.
- **Sep:** jvepsalainen-nv held #12626 deliberately (changes_requested); chain parked on his design decision.
- **Dec 19:** **PR #12626 closed (not merged) by jkwak-work** — "Slang shouldn't be doing optimizations like that; the downstream compilers are in a better place to make inline decisions." Same comment (7859878401) + fix-request label directed the bot to: find existing `[noline]` tests and add edge-case tests ensuring `__noinline__` is emitted as expected for CUDA.
- **Dec 19:** fixer delivered **test-only draft PR #15330** (`tests: pin [noinline] edge cases for CUDA __noinline__ emission`, head `9a25334b8`, 2 files +160: `tests/cuda/noinline-edge-cases.slang` 5 FileCheck arms — generic specializations, struct method, interface impl, `[ForceInline]` precedence, callable entry; `tests/cuda/noinline-cuda-host.slang` 2 arms pinning `[CudaHost]` emission). Local: 9/9 arms + 237/237 `tests/cuda/` with `SLANG_RUN_SPIRV_VALIDATION=1` on the L40S. Formal peer review **APPROVE_WITH_NITS, 0 open findings** — all nits applied and reviewer notified (06:03Z). CI run 50450937136.

## Current state (2026-12-19)

Awaiting maintainer: ready-flip of draft #15330 (recorded ready-flip pending in the undraft weekly list — no per-PR ask), and answers to the two gap questions posted on the issue thread (comment 7860692844): should `[CudaHost]` and callable-entry classification honor `[noinline]`? An emitter change would update the pinned tests in the same commit.

Do **not** reopen the optimization-policy approach (`-cuda-noinline-threshold`) — explicitly rejected by jkwak-work.
