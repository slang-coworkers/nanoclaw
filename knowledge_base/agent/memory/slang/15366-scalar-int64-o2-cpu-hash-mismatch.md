---
type: chain
title: "slang#15366 — scalar-int64 CPU hash mismatch at forced -O2/-O3 (FB81B54E→45826FC6) — triager-reproduced split-off from #15064, filed-only"
description: The latent-miscompile lead from #15064's first Weekly Slang Options run (orphaned when that workflow was removed ~12-17) was reproduced by slang-triager on master c653184d2 and filed 12-21 as #15366 — CPU-target-specific (-O2/-O3 only; -O0/-O1 and llvm/cuda/vk legs pass), preliminary mechanism at slang-emit-llvm.cpp:758, fixer GO held with the operator.
tags: [slang, cpu-target, optimization, scalar-int64, miscompile, filed-only, triage]
---

# slang#15366 — scalar-int64 -O2/-O3 CPU hash mismatch

- **What:** `tests/hlsl-intrinsic/scalar-int64.slang (cpu)` fails at forced `-O2` AND `-O3` — last
  hash line expected `FB81B54E`, got `45826FC6` (thread x==3). Auto-retry reproduced (not a flake).
  Passes at `-O0`/`-O1`/default; the `llvm`/`cuda`/`vk` legs pass at `-O2` too → specific to the
  CPU target's downstream path.
- **Provenance:** first seen 12-11 in run 48727871310 (`Weekly Slang Options` first run, head
  `4c3000c4`, PR #15001) — one genuine-bug signal among 101 skip-list-noise legs; recorded in
  [#15064](15064-nightly-slang-options-first-run-red.md). The workflow was later removed (0 runs,
  original run 404s; #15241 era) leaving the lead with no CI observer; the 12-21 00:00Z TOT scan
  flagged it and Main routed it to slang-triager (thread `gh-issue-shader-slang/slang-15064`).
- **Repro:** fresh build at master `c653184d2` (2026-12-19) by the triager; `slang-test
  tests/hlsl-intrinsic/scalar-int64.slang` with forced `-O2`/`-O3`.
- **Preliminary mechanism (in the issue, undecided):** `-O` flows into the CPU downstream compile —
  `slang-emit-llvm.cpp:758`; poison-propagation UB in the int64 op chain vs downstream miscompile
  left open for the fix owner.
- **Filed:** #15366 (OPEN, type=Bug, `reproduced`), self-contained body (repro commands, per-option
  matrix, run lineage, cites closed #15064). No pointer comment on closed #15064 — the new issue
  body already carries the lineage.
- **Disposition:** FILED-ONLY per policy — fixer GO held with the operator.

# Citations
- https://github.com/shader-slang/slang/issues/15366
- https://github.com/shader-slang/slang/issues/15064
- https://github.com/shader-slang/slang/actions/runs/48727871310
