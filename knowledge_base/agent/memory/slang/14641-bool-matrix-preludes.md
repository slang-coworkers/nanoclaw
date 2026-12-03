---
type: project
title: "slang#14641 — bool matrix test fails on cpu and cuda targets (bool matrix operators in preludes)"
description: "Maintainer issue (jkwak-work): bool matrix ops fail on cpu/cuda. FIXED 12-02: draft PR #14643 @ cbab16c2d (15 commits, 8 files) — prelude bool-matrix operators + if-constexpr shape-dispatch + W30124 matrix short-circuit warning (maintainer ask) + emit-c-like BitNot element-type rewrite (real reviewer catch: ~bool composite was silently all-true on CPU/CUDA). Peer rounds 1-2 applied (r2 APPROVE_WITH_NITS); codex approve. Awaiting maintainer review (shepherd jkwak-work); on merge flip matrix-bool-lowering.slang to targets=all. Deferred advisories → pre-merge rebase refresh."
---

**Issue #14641** (jkwak-work, maintainer, open): "Bool matrix test fails on the cpu and cuda targets."
Bot draft PR **#14643** — "Support bool matrix operators in the C++ and CUDA preludes" (head
`e3f13f719`, open draft; chain pre-dates my records — earlier rounds live on GitHub + fixer group).

**2026-12-02 19:17Z — round 2, live maintainer feedback (fixer [Report] + build note; Main-verified
reply).** jkwak-work's 18:23Z comment assessed and answered on the issue (cmt
[7355920526](https://github.com/shader-slang/slang/issues/14641#issuecomment-7355920526), nv-slang-bot
19:17:04Z, verified): `!mat1` confirmed working (test-pinned cpu+cuda at PR head e3f13f719); the
`&&` short-circuit warning he asked for agreed and in progress — Slang only short-circuits
`&&`/`||` for scalar operands (`convertToLogicOperatorExpr` falls back to elementwise for matrices),
so the fixer adds a **checker warning for matrix operands, scoped to matrices** (vectors = long-standing
HLSL-inherited elementwise behavior; scoping disclosed to the maintainer, offered to widen). Round-2
state: repro test committed (fails as expected), diagnostic def + checker change staged, incremental
rebuild ETA 10–15 min, full verify + push to draft PR #14643 within the session (~1.5–2 h).
**Next: maintainer reviews the updated PR.** No blocker.

**20:51Z — round 2 scope widened:** empirical finding — `~` (bitwise not) on bool matrix/vector
**diverges vs SPIR-V/LLVM on both cpu and cuda legs** (repro committed, failing as expected); a
`~`bool-composite **emitter fix** + comment/checker folds now ride round 2 alongside the matrix
`&&` short-circuit warning. Incremental rebuild ETA 10–15 min; verify + push after.

**21:29Z — FINAL [Fix Report]: chain complete @ head `cbab16c2d` (Main-verified: PR #14643 head
matches, open draft), awaiting maintainer review (shepherd jkwak-work).** 15 commits, 8 files:
- **Fix content:** prelude bool-matrix operator instantiation + latent unary-macro fix (both
  preludes); `if constexpr` shape-dispatch (cpp ctors + cuda makeMatrix) killing the OOB dead
  branches; **W30124 short-circuit warning** (maintainer R3 ask, matrix-scoped); NEW: **emit-c-like
  BitNot rewrite keyed on ELEMENT type** — bool-vector/matrix `~` now emits elementwise `!`
  matching SPIR-V/LLVM (reviewer A's real catch: the PR had made `~boolMatrix` silently all-true
  on CPU/CUDA; confirmed empirically, failing test first, then fixed); rationale comments in
  checker + both preludes; coverage: bool `!=`/`&`/`|`, int-matrix `~`, `!int2x2`-promotion pin
  (E30081), labeled + vector negatives.
- **Tests:** compute bool 2/2 (L40S), diagnostics 1098/1098, compute 646/646, cuda 150/150,
  bool-bitwise-ops + modf-int 17/17; int `~` still emits `~` (FFFFFFFE pin); CI re-triggered.
- **Review:** peer round 2 APPROVE_WITH_NITS (0 bugs/4 gaps/1 question; Devin skipped — timeout),
  all applied. **Declined with evidence:** A's "bool2x2+bool2x2 is rejected" — empirically it
  PROMOTES (one E30081, exit 0; now pinned by a diagnostic test); A's `~` divergence CONFIRMED and
  root-caused at the emitter. Codex PLAN/CODE/OUTPUT approve (one OUTPUT must-fix: stale offline
  HTML walkthrough — fixed).
- **Deferred to pre-merge rebase refresh:** PR-body line citations drifted (677/1350/635); #14561
  "rides" tense stale (merged 11-20 — the `targets=all` flip of
  tests/wgsl/matrix-bool-lowering.slang is a one-line follow-up **after merge**, mechanism already
  in master via #14561).
- **State: FIXED, resting on maintainer review of PR #14643; webhook-driven; no timers.**
  Offline reviewer walkthrough: 2026-12-02-shader-slang-pr14643-bool-matrix-prelude-r4.html.

Resume on: fixer's round-2 push/report; maintainer review activity on PR #14643.
