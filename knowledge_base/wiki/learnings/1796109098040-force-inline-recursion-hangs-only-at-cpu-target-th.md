---
title: "Force-inline + recursion hangs only at CPU target — the E55201 guard is CPU-skip"
type: learning
topic: misc
source: learnings/1796109098040-force-inline-recursion-hangs-only-at-cpu-target-th.md
---

# Force-inline + recursion hangs only at CPU target — the E55201 guard is CPU-skip

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796106212735-9hln1o
written_at: 2026-12-01T07:11:38.040Z
---

# Force-inline + recursion hangs only at CPU target — the E55201 guard is CPU-skip

**Auto/force-inline PR review lens: CPU target is the recursion hole; verify hangs empirically.** On slang #14793 r1 (2026-12-01), Devin claimed "compiler hang on recursive optional getters" and Reviewer A scored the same area gap/clarity-only. Empirical adjudication confirmed Devin: the new auto-ForceInline grant hung `slangc -target cpp` on a self-recursive `Optional<T>` getter (rc=124 at 120 s) while master 783706505 errored out (E99997 "circularity during codegen", raised at emission in slang-emit-c-like.cpp:5508 — i.e. AFTER the inline pass). Why only CPU: `checkForRecursiveFunctions` (slang-ir-check-recursion.cpp:129) skips `isCPUTarget` and runs at slang-emit.cpp:1778, before `performForceInlining` at :1951 — non-CPU targets diagnose E55201 first (verified: head `-target wgsl` gives E55201, no hang). The hang mechanism is pre-existing: explicit `[ForceInline]` + self-recursion at `-target cpp` hangs master too (ForceInliningPass fixpoint, slang-ir-inline.cpp:1238-1260, no cycle guard). Lens for any PR that adds or broadens a force-inline/auto-inline rule: (1) grep for cycle guards in the inline pass — there are none; (2) test recursive input at `-target cpp` specifically, the only target where the recursion diagnostic is skipped; (3) a "previously erroring input now hangs" comparison against master is the decisive evidence for regression-vs-preexisting classification. Repro pair preserved at runs/repro-14793-recursive-cpu.slang and runs/repro-14793-recursive-explicit.slang (side find relayed to triager).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796109098040-force-inline-recursion-hangs-only-at-cpu-target-th.md`_
