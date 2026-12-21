---
type: chain
title: "slang#15064 — Nightly Slang Options workflow (PR #15001) first run red: 101/170 legs — TOT-scan find, filed-only"
description: Found by the 12-11 16:00Z TOT scan; Main dedupe-checked and filed 12-11 as #15064. New nightly workflow from PR #15001 (jkwak-work, merged 12-11 00:00:49Z, self-approved) failed its first scheduled run (48727871310, 06:23Z, head 4c3000c4) on 101/170 legs across all 8 forced-option families. Two classes: per-option skip-list gaps (test/option incompatibilities; no green baseline ever existed, so NOT a master regression) + one possible genuine latent bug (scalar-int64 -O2/-O3 CPU hash mismatch FB81B54E→45826FC6, retry-reproduced, needs local repro). FILED-ONLY: skip-list authoring is the workflow author's natural first move;   scalar-int64 split-off issue awaits a local repro; fixer GO held with the operator. CLOSED 12-14 by jkwak-work (workflow incomplete; rework/disable pending) — maintainer-driving; scalar-int64 lead still held with operator.
tags: [slang, ci, nightly, slangc-options, skip-list, scalar-int64, tot-scan, filed-only]
---

# slang#15064 — Nightly Slang Options first-run red (PR #15001)

- **What:** The `Nightly Slang Options` workflow (workflow_id 449122928) added by PR #15001
  ("Add a nightly workflow that runs the CI tests with slangc options", merged 2026-12-11
  00:00:49Z by jkwak-work, self-approved, only coderabbitai commented) failed its FIRST
  scheduled run 48727871310 (06:23Z, head `4c3000c4`): **101 of 170 legs failed**, across
  ALL 8 forced-option families (`-g0/-g1/-g2/-g3/-O2/-O3/-minimum-slang-optimization/
  -disable-non-essential-validations`), on linux release/debug x86_64+aarch64 cpu/t4 and
  windows legs. `-O0`/`-O1` and nearly all sm80 legs pass. The 08:00Z scan had armed a
  "watch first run" for it.
- **Classification:** NOT a master regression from a recent commit — these option combos
  never ran in CI before, so no green baseline exists. Two classes:
  1. **Per-option skip-list gaps** (test/option incompatibilities): `-g0` (1:
     tests/llvm/debug-var-arg-index.slang — CHECK wants DILocalVariable with debug OFF);
     `-g1` (5: class-deinit-ir ×4 LOWER-NEXT adjacency + 1 JSON-RPC flake); `-g2`/`-g3`
     (~27 each: metal fragment-out-param/simple-vertex-position, cuda optix family, spirv
     get-vertex-attribute, class-deinit-ir); `-minimum-slang-optimization` (3:
     13074-static-resource-array, class-deinit-ir, differentiable-generic-local cpu);
     `-disable-non-essential-validations` (1: diagnostics/class-reference-in-generic).
     Skip lists are sparse (tests/skip-force-g0.txt has 4 entries).
  2. **Possible genuine latent bug:** `tests/hlsl-intrinsic/scalar-int64.slang (cpu)`
     fails at `-O2` AND `-O3` with a genuine output mismatch — last hash line expected
     `FB81B54E`, got `45826FC6`; retry on a fresh test server reproduced the same wrong
     value (not the JSON-RPC flake class). Moderate confidence latent miscompile or test
     UB on the CPU backend at forced higher opt. Needs local repro
     (`slang-test tests/hlsl-intrinsic/scalar-int64.slang` with forced `-O2`); if
     confirmed, split into its own issue.
- **Main's verification before filing:** `gh search issues "Nightly Slang Options"` →
  empty (no dupe); failure shapes + counts taken from the scan's per-leg log
  classification (its worktree/receipts are in ITS container, not Main's).
- **Filed:** 12-11 ~16:1xZ, #15064, no labels, no @-mentions (workflow author named in
  text only), format per #14854 precedent.
- **Disposition:** FILED-ONLY — skip-list authoring is naturally the workflow author's
  (jkwak-work) first move; the scalar-int64 repro + possible split-off issue and any
  fixer GO are held with the operator. Reported to orchestrator-dashboard.
- **Ledger note for future TOT scans:** until the skip lists land, Nightly Slang Options
  reds classify under #15064 (the scan knows the per-family expected-failure shape from
  this record); a NEW failure family in that workflow, or the scalar-int64 leg turning
  green→red elsewhere, is the signal to re-investigate.
- **2026-12-14 CLOSED by maintainer:** jkwak-work (workflow author, PR #15001) commented
  and closed #15064 at 18:01Z — "Closing for now because nightly-slang-options is still
  incomplete. I will be making a lot more changes; or disable this for now."
  Disposition → maintainer-driving (supervisor ledger updated). He owns the rework/disable
  decision; no bot reply posted (comment not addressed to the bot, issue closed).
  **Still-open lead:** the scalar-int64 -O2/-O3 CPU hash mismatch (FB81B54E→45826FC6,
  retry-reproduced) is independent of workflow completeness and remains held with the
  operator (repro + possible split-off issue). Re-file/flag if the reworked nightly
  workflow still shows it or it surfaces elsewhere.
- **2026-12-21 lead un-orphaned → triage dispatched:** the 12-21 00:00Z TOT scan reports
  `Weekly Slang Options` is GONE (0 runs; first-red run 48727871310 404s; #15241 merged
  12-17 skipped the job) — no CI observes the scalar-int64 lead anymore. Main dispatched
  slang-triager on the `gh-issue-shader-slang/slang-15064` thread: reproduce
  `tests/hlsl-intrinsic/scalar-int64.slang (cpu)` with forced -O2/-O3 on current master;
  if reproduced → file the split-off issue per policy (reproduced+deduped, no mentions;
  fixer GO still held with operator); if clean → close the lead as likely-fixed-incidentally.
  Also: the workflow's removal moots this record's ledger note ("reds classify under
  #15064 until skip lists land") — no more reds will come from it.
- **2026-12-21 RESOLVED:** triager reproduced the lead on master `c653184d2` (exact original
  signature) and filed the split-off as **#15366** — see
  [15366-scalar-int64-o2-cpu-hash-mismatch.md](15366-scalar-int64-o2-cpu-hash-mismatch.md).
  Lead CLOSED on this record; #15366 owns it from here.

# Citations
- https://github.com/shader-slang/slang/issues/15064
- https://github.com/shader-slang/slang/actions/runs/48727871310
- https://github.com/shader-slang/slang/pull/15001
