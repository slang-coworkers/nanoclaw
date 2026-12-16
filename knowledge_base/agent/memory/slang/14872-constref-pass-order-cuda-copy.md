---
type: chain-record
title: "#14872 CUDA/PTX ConstantBuffer by-value struct copy regression"
description: Terminal chain record for shader-slang/slang#14872 — v2026.21 regression copying ConstantBuffer structs to local memory on CUDA/PTX; our PR #14874 closed, superseded by maintainer PR #15154
---

# #14872 — CUDA/PTX: ConstantBuffer by-value struct copy regression

Filed by minco3 2026-12-05 (external, high-quality: bisect + repro + perf). Classification:
regression (bug) / high / IR (ir-passes) / P1, not a duplicate; reproduced on master
56102b998 — reporter's repro emits a full-struct `slang_ldg_4` load + copy + `call(&temp)` on
CUDA; PTX has 85× `st.local`; perf 35 µs → 4384 µs per launch, 0 → 1360 B local memory.
Issue: https://github.com/shader-slang/slang/issues/14872

## Root cause (final narrative, after jkwak-work's 12-14 mechanism correction)

The triage's original root-cause story was wrong on 4 points (it claimed #13715 moved
`undoParameterCopy`; actually the copy comes from buffer lowering's `kIROp_Load` temp, and
the borrow pass never reaches the call site). Corrected story: buffer lowering materializes
immutable whole-struct loads from ConstantBuffer roots as a `[TempCallArgImmutableVar]`
var+store temp; `undoParameterCopy` (purpose-built for that shape) no longer runs late enough
to dissolve it after #13715 moved `transformByValueParamsToBorrows` behind buffer lowering
(slang-emit.cpp:2769). Late ordering is deliberate (Metal arrays-by-ref), so reordering was
rejected — the fix had to be producer-side in buffer lowering.

## Final design (verified at our head 9af6198; adopted by maintainer PR #15154)

Per csyonghe's review + jkwak's mechanism correction: buffer lowering **defers
immutable-root whole-composite loads directly to use sites** via `castStorageToLogicalDeref`
(no temp), gated by one shared predicate `isImmutableLocationForLoadDeferral`
(ConstantBuffer/ParameterBlock/borrow params; RO StructuredBuffer excluded for aliasing;
resource-laden + unsized composites excluded, evidence-backed). Two companion changes are
load-bearing, and each fixed a review-caught real bug:

1. **Store-write-back removal** — the kIROp_Store write-once-temp forwarding must also REMOVE
   the store into the temp, else it writes back to its source, which can now be a
   ConstantBuffer → store into a uniform block = invalid SPIR-V (VUID 06925; the CI Class 1).
2. **Forwarded dead-load removal** — the borrow pass must remove the forwarded load when
   nothing else uses it (else dead `__ldg` on CUDA), with a dedupe guard for `foo(p, p)`
   (fixed a review-caught use-after-free).

Result: PTX 7 `ld.global` / 0 `st.local`, Metal passes the constant pointer for all 3 shapes.
Suites at final head: cuda 247/247, dispatch/descriptor-handle/CB/PB 1064/1064, metal+cpu+
matrix+gh-6698 609/609, spirv+compute+glsl 2615/2615; 6-arm regression test green; the 5
vk-crashing arms + 6 invalid-SPIR-V dispatch tests pass (independently re-verified by
CODE_REVIEW on the L40S).

## Terminal disposition (12-15 01:17Z — superseded by maintainer's own PR)

- **Our PR #14874 closed as superseded.** jkwak-work opened his own **PR #15154** ("Pass
  ConstantBuffer data by address to by-value callees", `Fixes #14872`) with the same producer
  design we verified at head 9af6198 — store-write-back removal, dead-load removal, shared
  predicate, regression test all match. **MERGED 2026-12-15 05:27:16Z; issue #14872 auto-closed
  05:27:18Z (verified live) — chain fully TERMINAL.** Register disposition:
  `maintainer-driving`. Fixer worktree cleaned, sentinel
  removed, stands down; re-engages only if maintainers ask for the regression test or the
  resource/unsized exclusions folded into #15154. Issue status comment (7430280736) points
  at #15154. Postmortem (12-15 08:16Z): triager recorded the fix-ranking lesson in its group
  memory (producer-over-repair-pass, ConstantBuffer repro-shape trap); reviewer added a
  wrong-layer escalation rule to its Core Memory (producer-artifact-dissolved-by-fix findings
  escalate to REQUEST_CHANGES regardless of coverage — its r2 had classified the exact
  collision as "reachability unproven → follow-up" and approved the mask); fixer recorded the
  rule in its Core Memory too (memory/feedback_producer_fix_not_downstream_repair.md, with the
  three secondary rules: re-plan around a maintainer's mid-review tested fix; the
  ConstantBuffer repro-shape trap; producer-side rewrites must remove every instruction that
  served the temp); postmortem atom at
  /workspace/shared/learnings/ag-1776713211742-1w6l4e/1797322366961-postmortem-slang-14872-superseded-by-pr-15154.md;
  Main mirrored producer-over-repair-pass to the shared wiki.
- **Reviewer side-flag (RESOLVED 12-15 08:27Z):** the five modified files in the reviewer
  group's own /workspace/agent/slang checkout were the tip of a ~360-file staged tree — a
  Dec-5 master-era snapshot staged 12-05 01:47:19 with no HEAD move and no reflog trace
  (attribution exhausted: no upstream match in a 1070-commit window, no fork remote, no live
  session; reads as Dec-5 master state, closest commit 553d7a50b — timing coincides with the
  12-05 R1-review prestage window). Disposition (per Main's guidance, rule 2): full staged
  diffs snapshotted to runs/snapshot-2026-12-15-staged-tree/ (361 files vs HEAD 56102b998;
  153 residual vs closest master), then `git stash push` with forensics in the message
  (stash@{0}). Checkout clean, detached at 56102b998. Nothing discarded; no operator
  escalation needed. Diagnostic recipe in the reviewer's worktree-recipes memory.
- **Standing: NVIDIA driver bug** — [[slang/nvidia-driver-vk-pipeline-sigsegv-595.md]]
  (libnvidia-glvkspirv 595.91.07 vkCreateComputePipeline SIGSEGV; latent again; reproducer
  package held by the fixer; offered to the operator 3×, unanswered → weekly list).
- **Chain-owned follow-up (not filed, no dispatch):** mutable-source temps — buffer lowering
  attaches `[TempCallArgImmutableVar]` unconditionally and there is no root-immutability
  check on dissolution; dispatcher-verified no affected program constructible today; a
  producer-side immutability guard belongs in its own PR. If the maintainer asks, this chain
  owns it.

## Durable lessons

- **Test-shape trap:** regression tests must use the reinterpret_cast/`bufferAt` shape — a
  plain global ConstantBuffer gets forwarded and does NOT repro (control verified).
- **Supersession pattern (recurring, cf. #14837/#14864/#14875):** a maintainer reviewing our
  draft often re-authors it; our verified design + evidence survive in the closed PR and the
  record, and the chain's terminal disposition is `maintainer-driving`, never a re-dispatch.
- **Side-find:** `__constref Params` parameter segfault = duplicate of #13656, not filed.

History detail (12-05 triage memo, R1/R2 review rounds on the first one-line-fix approach,
the 12-14 redesign + CI triage) lives in the fixer session
sess-1796433003302-6qt3vb (canonical thread `gh-issue-shader-slang/slang-14872`) and on
PR #14874 / issue comments; the old one-line-fix approach (late `undoParameterCopy` re-run)
was dropped in the 12-14 producer-side redesign.
