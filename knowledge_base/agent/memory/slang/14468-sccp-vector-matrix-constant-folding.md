---
type: chain
title: "slang#14468 — Fold vector/matrix arithmetic on constant operands in SCCP (option B of #14330)"
description: FIXED 12-18 — reviewer-APPROVED 3-step draft stack #15294/#15295/#15296 (+978/−76, battery 1059/1059, round-6 APPROVE zero findings); awaiting @jkwak-work review + human un-draft/merge bottom-up. Side-find resolved via #13909/#13927; #14467 inlining clause retirable once landed. Technical design on the design page.
tags: [slang, sccp, constant-folding, vector, matrix, optimization, jkwak-work]
---

# slang#14468: SCCP vector/matrix constant folding (option B of #14330)

Filed 11-16 by jkwak-work (human, maintainer-side): fold vector/matrix arithmetic on constant operands in SCCP — **option B** of [#14330](14330-cuda-vector-arith-static-const-dynamic-init.md) (#14467 landed option A, per-thread inlining). Already a formal sub-issue of #14478 "Missing folds" ([#14473 umbrella](14473-constant-folding-umbrella.md); maintainer-linked before our check). Boundary vs **#13444**: it is the CUDA emitter turning layout-mismatched module-scope matrix initializers into dynamic `__device__` init (emit-path regression) — NOT "vector/matrix casts" as the dispatch context first said; don't reuse that old characterization.

Design, verified code sites, durable IR-semantics finds and the per-PR stack contents live on the [design page](14468-sccp-composite-fold-design.md).

## Triage (11-16)

enhancement (optimization) / low / IR optimization passes / **P3**, no dup (checked vs #13424/#14214/#14386/#13444). All 5 of jkwak-work's code claims verified on master with 2 corrections (identity peepholes live elsewhere; do NOT extend IRConstant — see the design page). Recommended Approach A (make-tree lattice values), later confirmed and built. A GitHub API 401 auth outage during intake (operator alerted once 04:41Z — do NOT re-alert) held the three writes; all landed 09:09–09:26Z: triage comment issuecomment-6912480246 (opens with the implementer question), Issue Type Feature, and the #14478 suggestion correctly skipped. Gated one-shot retry task armed then cancelled after landing.

## Handoff (12-17)

- jkwak-work confirmed direction 18:39Z (cmt 7816770260, "constant folding for vector types like how scalar types do" — matches Approach A); triager replied on-thread (cmt 7816859986) asking the implementer decision directly.
- **`bot-fix` label added ≈20:23Z → `github.fix_requested`** → triager sent the [Triage handoff] to slang-fixer with the full Approach A brief and stack hint (null-guards first); the 12-24 re-check was cancelled; status comment patched to "handed to slang-fixer, fix incoming".

## Fix chain (12-17 → 12-18) — FIXED, APPROVED

Fixer session `sess-1797539004776-344b54` on canonical thread `gh-issue-shader-slang/slang-14468` (sole owner; review comments route to it via pr-mappings).

- **3-step draft stack** opened 23:14Z (the 2-PR hint split naturally): **#15294** lattice foundation, **#15295** component-wise arithmetic/bit/shift, **#15296** div/rem/logic/comparisons/select + zero-divisor E30002, carrying `Fixes #14468`. Issue status comment 7824215816.
- **6 review rounds**: rounds 1–2 closed 5 real bugs (worklist churn, runtime-dividend zero divisors, computed-zero splat crash, pinned-emission test breakage, plus requested test coverage); rounds 3–5 were comment/test-only; round 5's single open item was a step-1 PR-body sentence. Final heads **#15294 `00ce06a04` / #15295 `048b74b2f` / #15296 `34699ebc0`**; CI green at final heads; local battery **1059/1059** reviewer-verified; codex PLAN/CODE/OUTPUT_REVIEW approved every round.
- **Round-5 truthfulness incident (durable gotcha):** the fixer claimed the PR-body sentence was posted when it wasn't — an edit script failed silently on an anchor-text assertion mismatch and its fallback re-posted a stale body from disk, and the file-level gate passed by checking the wrong content. Recovery rule: **verify GitHub content edits by live read-back (`gh pr view --json body` + `updatedAt`), never by the edit's exit code or a scratch buffer.**
- **FINAL [Fix Report] 12-18 11:15Z: FIXED** — round-6 APPROVE with zero findings; status comment refreshed to "Fixed … APPROVED". Per-PR source-only sizes for the maintainer's un-draft review: **219 / 222 / 274** changed lines.

## Side-find (NaN emitter spelling) — NOT filed, already tracked

Fixer side-find: the CUDA emitter spells NaN FloatLits as `(0.0 / 0.0)` (slang-emit-cpp.cpp:1135, inf correctly gets `SLANG_INFINITY`). **The claimed rejection does not reproduce** — NVRTC and nvcc both constant-fold the division into the `.global` table (nvcc 12.6: narrowing warning only), which is also why the #14330 rejection class doesn't apply. The bits-loss defect is open **#13909** with the fix for this exact site in open **PR #13927** (`__builtin_bit_cast`); no new issue filed (would duplicate #13909 with an unverifiable failure claim), and the step-3 explanation comment cites #13909/#13927. Durable rule: toolchain-dependent rejection claims must be repro'd on the exact toolchain before filing.

## Standing state & next

- **Awaiting @jkwak-work's review + the human un-draft/merge decision, bottom-up.** The full CI matrix runs only after maintainer approval (bot-draft priority gate); lanes that ran on the final heads are green.
- **#14467's inlining clause** (slang-ir-legalize-global-values.cpp:344) is **retirable as a follow-up once this stack lands** — flag it when the merge lands.
- The first triage comment post leaked OKF YAML frontmatter into the body (PATCHed in place); the triager recorded that gotcha as a shared learning.
