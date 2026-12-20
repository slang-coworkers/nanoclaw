---
type: issue
title: "Triage #15333 — [ForceInline] on recursive function never terminates on CPU/LLVM (no diagnostic)"
description: Side-find of the #14230 chain; filed + triaged, parked awaiting maintainer fix request (bot-fix)
tags: [slang, triage, forceinline, recursion, hang, cpu-target]
resource: https://github.com/shader-slang/slang/issues/15333
---

# Triage #15333 — [ForceInline] on recursive function hangs CPU/LLVM targets

Filed 2026-12-19 by the #14230 chain (side-find during PR #15328 review). Bot-authored with in-body verification — Terminal filing, no triage chain dispatched. Triage comment on issue: 7861590607.

## Problem
`[ForceInline]` on a recursive function makes `slangc -target cpp` / `-target llvm-ir` never terminate — no diagnostic, unbounded IR growth. Same source on `-target spirv-asm` errors cleanly with `E55201: recursion not allowed`.

Repro:
```slang
[ForceInline]
int sum(int n) { if (n <= 0) return 0; return n + sum(n - 1); }
export int run(int n) { return sum(n); }
```

## Mechanism (verified on master b657bfa72, fresh build)
- CPU targets deliberately skip the recursion diagnostic: `checkFunctionRecursion` runs only `if (!isCPUTarget(target))` (`slang-ir-check-recursion.cpp:121-138`) — correct, CPU code may recurse.
- `ForceInliningPass::shouldInline` force-inlines any callee carrying `IRForceInlineDecoration` with no recursion check (`slang-ir-inline.cpp:1240-1246`).
- The pass driver loops "until we run out of callees to inline" (`considerCallSiteInFunc`, `slang-ir-inline.cpp:45-68`): inlining `sum` into itself always yields a fresh call to `sum`, which again carries the decoration → fixpoint never reached.

## Fix directions
Either (a) force-inlining declines recursive call edges + diagnostic ("[ForceInline] has no effect on a recursive function"), or (b) E55201-style error for ForceInline-on-recursive on CPU/LLVM. A hang with no diagnostic is unacceptable.

## Status
Parked for maintainer direction — a maintainer `bot-fix` label or `@nv-slang-bot fix` comment triggers the fix chain. Interacts with PR #15328 (prototype spelling of this hang is currently masked by the #14230 decoration-drop bug; once that lands, the prototype spelling would hang too).

## Related
- #14230 / PR #15328 (prototype spelling masked by decoration-drop bug)
- Same fixpoint-never-terminates family: #15314 (`performTypeInlining`), #14794 (address-space worklist)
- #14340 (CPU recursion circularity abort, no ForceInline)
