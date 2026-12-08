---
type: chain
title: "#14887 double determinant silently narrowed to float on HLSL — PR #14888"
description: Chain record for shader-slang/slang#14887 → draft PR #14888 (double determinant typed expansion); Terminal bot-side 12-06
---

# #14887 — double-precision determinant on HLSL (PR #14888)

**Filed:** 2026-12-06 by tdavidovicNV (well-researched: minimal repro, DXC `-Wconversion` evidence, master source link, 3 candidate resolutions; explicitly left the contract call to maintainers).
**Issue:** https://github.com/shader-slang/slang/issues/14887 · **PR:** https://github.com/shader-slang/slang/pull/14888

**Root cause:** `determinant(matrix<T,N,N>)` is generic over `__BuiltinFloatingPointType`, but the `__target_switch` at hlsl.meta.slang:10696 maps `case hlsl:` unconditionally to the native `determinant` intrinsic — DXC only provides float overloads, so a double matrix is silently narrowed to float and the result widened back (observed `1.0` vs `1.0000000009313226` on D3D12). Same type-blindness on the other float-only native arms.

**Fix (Approach A, triager-recommended, implemented):** shared `[ForceInline] __determinantExpansion` routed before the `__target_switch` via `if (T is double)` — no float-only native arm sees a double operand on any target; float/half emission byte-identical. Copysign (hlsl.meta.slang:9866-9903) and integer-determinant (:10740-10782) are the in-tree precedents. Pre-existing expansion was duplicated 3× (float-default arm, integer overload, `__determinant_impl`) — helper extraction dedups it.

**Scope nuance (review finding, corrects the triage memo):** GLSL `determinant(dmat)` IS double-capable (core 4.00+), so the glsl-arm change is uniformity, not a precision repair.

**Terminal bot-side 2026-12-06 ~16:19Z, head advanced 17:35Z:** final head `4ed34cdb` (draft, MERGEABLE, `pr: non-breaking`, `Fixes #14887`, base master; CI re-run in flight — confirm green at final head before listing). Review: slang-reviewer r1 + r2 APPROVE_WITH_NITS 0 bugs (r2 nits applied at 4ed34cdb: real DXC downstream validation, N>4 rejection pinned by a new diagnostic test, rationale consolidated); the one reviewer-flagged filecheck-ordering bug was refuted empirically; 2 source-comment must-fixes from codex re-review applied. Tests: new tests/hlsl-intrinsic/determinant-double.slang, 6 runs w/ independent oracles (2x2 det −1, issue's 1+2^-30 sentinel, pi-digit 4x4 det 98 exact, GLSL/SPIR-V/1x1 emit guards) 6/6; tests/hlsl-intrinsic/ 782/782 (67 ignored); autodiff-dstdlib/determinant.slang 5/5. Explanation comment 7459317143; issue comment 7457591869 refreshed with the verdict.

**Follow-up filed 12-06 17:33Z: #14889** — integer determinant narrows through float on HLSL (`case hlsl:` arm of the integer overload, hlsl.meta.slang:10747, vs DXC's float-only overloads). Found during PR #14888 review, adjudicated out of that PR's scope, verified on master `dd5ca459a` (compile-level). Held filed-only until PR #14888 merges (sibling decision 12-06 17:35Z); follow-up pre-authorized on the same fixer session. Detail: [14889-integer-determinant-hlsl.md](14889-integer-determinant-hlsl.md).

**Maintainer decision point (deliberately reserved by the filer):** keep the behavior fix (implemented) vs redirect to a diagnostic (option B) or docs-only (option C, determinant reference page + docs/64bit-type-support.md). Redirect signals on the PR or issue reopen the chain.

**Chain ops:** first fixer turn errored (transient provider failure) after its 12:57 build-kickoff; triager re-sent on the fixer edge 13:53Z, retry delivered. Ready-flip pending → 12-07 weekly list. Owner: fixer sess-1796560980209-u5mypx via pr-mappings (PR #14888), thread `gh-issue-shader-slang/slang-14887`.

**Post-merge follow-up (pre-authorized 12-06):** side-find **#14889** — integer determinant silently narrows through float on HLSL (integer overload's `case hlsl:` arm at hlsl.meta.slang:10747; GLSL/WGSL/SPIR-V/CUDA already route to the manual expansion, DXC is equally float-only; repro int4x4 diag(2^25+1,1,1,1) det off-by-1 through float). **On PR #14888's merge:** the same fixer session (merge webhook arrives via pr-mappings) widens the shared `__determinantExpansion` helper to the integer overload — `Fixes #14889`, dedups the two manual expansions (triager's Approach B, my call 12-06 17:3xZ). Parked filed-only until then (open, `reproduced`, triage comment 7461715706). **Contingency:** if maintainers redirect #14888 to docs-only/diagnostic, the helper won't exist — re-decide then (standalone chain, triager's one-line arm drop).

**12-08 SCOPE UPDATE — #14889 recovered into THIS PR by jkwak-work's direction; the wait-for-merge / helper-widening plan is superseded.** His [comment 7490926721](https://github.com/shader-slang/slang/issues/14889#issuecomment-7490926721) asks to change existing PR #14888 so HLSL integer matrices use the default/manual implementation. Triager recovered the chain and dispatched a fixer on `gh-issue-shader-slang/slang-14889` (Main-verified: ack cmt 7503628947; PR head still `4ed34cdb0`, behind master): preserve this PR's double-precision work, delete only the integer overload's native HLSL arm, add integer emission + exact-oracle coverage, and update title/body to cover **both #14887 and #14889** (no standalone PR). The original #14887 chain is no longer merely resting on human review — an update is in flight on the same branch. See [14889 record](14889-integer-determinant-hlsl.md) for the active chain and the supplemental `-O0`/mangled-FileCheck trap.
