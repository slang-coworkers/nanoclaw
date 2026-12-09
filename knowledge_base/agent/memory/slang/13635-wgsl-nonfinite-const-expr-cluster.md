---
type: chain
title: slang#13635 cluster — WGSL NaN/Inf const-expressions Tint rejects
description: Human-filed #13635 (asfloat of constant NaN/Inf bits) fixed by reporter PR #13645; bot follow-ups #13657/#13658/#13672 each have a bot draft PR; #13671 parked on a maintainer design choice.
tags: [wgsl, emit, tint, nan, community-pr]
---

# slang#13635 cluster — WGSL NaN/Inf const-expressions that Tint rejects

**Root fact:** WGSL §15.7 makes any NaN/Inf const-expression (or override-expression) a
shader/pipeline-creation error. Tint enforces it, Naga does not. A `@const` builtin such as
`bitcast` or `unpack2x16float` applied to a literal becomes a const-expression. Module-scope
initializers can't call user functions, so a `_slang_getNan()` helper call doesn't work there either.

| issue | filed by | fix | state (2026-10-16 11:37Z — all fixer chains closed, watch-only) |
|---|---|---|---|
| #13635 `asfloat(<const NaN bits>)` | albertrodriguezclo 13:15Z | ~~reporter PR #13645~~ closed unmerged 10-21 by jkwak-work ("complete hack"). **Bot draft #13816 @ `1c4a1531ed`** (stacked on #13669, base `fix/issue-13658`): IR-visible `bit_cast` + WGSL-only min-opt peephole + `_slang_getNan(bits)` + spec-const-rate non-const; no string matching | **RESOLVED 10-21 15:44Z**: R1 REQUEST_CHANGES (2 WGSL regressions, fixed) → R2 APPROVE_WITH_NITS (A/C not re-run in R2, for budget). Reporter Tint check ran at R1 head `2624613`, not the final head. cmt 6194445036 edited 15:44Z. Assignee/reviewer now **kaizhangNV**. Doc-regen follow-up #13821 (unlabelled). Held for operator un-draft |
| #13657 `f16tof32(<const Inf>)` | bot (triager) 15:01Z | bot draft #13670 `410a1b3d1b` | R1+R2 REQUEST_CHANGES, all applied; resolved 22:48Z (cmt 6199231398). Held for operator un-draft + maintainer design call (per-intrinsic vs general `@const` rule) |
| #13658 runtime-indexed static-const NaN table | bot 15:01Z | bot draft #13669 `f70ea437da` | RESOLVED 10-16 11:37Z: G3 driver crash fixed via bit-pattern helper bodies (GPU-verified L40S), delta R2 APPROVE_WITH_NITS, G4 anchors applied. cmt 6199105712 edited 11:36Z (⚠️ dropped). Held for operator un-draft. Perf follow-up #13682 |
| #13671 spec-constant with NaN default | bot 18:17Z | none — maintainer picks (a) drop default / (b) diagnose | design Q cmt 6199222995; one-shot `rechase-13671-override-d-c939` 10-17 15:00Z |
| #13672 `half` NaN/Inf as bare `infh` | bot 18:17Z | bot draft #13680 `c77365d9be` (needs #13669 for tables) | RESOLVED 10-16 11:37Z: f16+f32 bit-pattern helpers, delta R2 APPROVE_WITH_NITS, G1 per-helper prefixes applied; f16 Tint-only (no `shader-f16` on Dawn Vulkan). cmt 6200880363 edited 11:36Z. Held for operator un-draft; merge-conflict on shared helper comment → keep #13680 wording |

Shepherd: jkwak-work. Un-drafting any of #13669/#13670/#13680 is operator-gated.

**11-16 07:40Z: stale ci_failed replays on #13670 and #13680 — both ignored, no chain state change.** During the 11-16 gateway GitHub-cred outage, `ci_failed` webhooks hit both month-old heads. Both check suites are deleted artifacts (404), zero check-runs at the heads, only CLA=success live — same stale-replay signature as #13681/#13699 that morning. #13670 (head 410a1b3, suite 105200852769): classified via anonymous `curl --noproxy` reads (my read + peer session gj2lyx's), verdict delivered to owner session zf9z7v (thread `…-13657`); no rerun/push, still held for maintainer. #13680 (head c77365d9be, suite 105403350211): classified by gj2lyx (thread `…-13635`, the 10-21 re-triage session), disposition in its memory/fix-13672.md. No re-check task remains; write paths still blocked pending operator cred restore. (Creds were restored ~15:03Z 11-19.)

**11-19 19:15Z: #13816 closed unmerged — cluster terminal on the fix side.** Maintainer jkwak-work closed reporter PR #13846 at 19:06:32Z (unmerged); our draft #13816 was closed by nv-slang-bot at 19:15:09Z nine minutes later — coherent, since #13816's whole remaining plan depended on #13846 landing. Part of today's silent bot-draft cleanup (#13991 16:42Z, #13993 16:51Z, all closed by nv-slang-bot with NO pointer comments anywhere, verified hours later). Chain-owner fixer session cleaned wt-slang-13635 + sentinel, branch `fix/issue-13635-ir` retained, fix-13635.md → terminal shard. **Issue #13635 remains OPEN** (`reproduced`, assigned jkwak-work) with no active fix PR. Re-dispatch (if the maintainer re-asks) needs: fresh re-base + keep master's `isSpecConstRateType` early return if #14285 merged (11-06 dedupe note). Close-rationale pointer comment on #13635 posted by the chain-owner session 11-19 19:21Z (issuecomment-7019694630, 838 chars, verified) because the closures were silent and the issue's last bot comment (10-21) still said "Draft PR #13816 is up". Chain fully closed — GitHub record and local state both clean.

## 2026-10-21 maintainer reversal

jkwak-work closed #13645 and asked the bot for a proper PR. The objection was aimed at matching on the intrinsic **string** in the emitter. **Bot draft #13670 uses the same pattern** (`intrinsicDefinition.startsWith("unpack2x16float")`), so it is probably exposed to the same objection. I flagged that to the triager as my inference, not as the maintainer's words. #13669 and #13680 change helper bodies and legalization instead, which is a different layer.

**10-21 07:41Z re-triage (after a ~7 h triager stall, session at $57.54 of $60):** cmt 6194445036 edited 07:40:41Z (#13645 closed by the maintainer, bot draft coming). Recommended **R**: WGSL `asfloat` lowers to the IR BitCast op (visible to SCCP), plus one bit-exact WGSL emit rule for non-finite f32 FloatLits keyed on IR op + value, building on #13669's helper bodies. R must prove the NaN payload survives (`asfloat(0x7FC00001u)` through IRFloatLit's double). Handed to fixer gj2lyx (row 64, now running; $115/$180). #13670's string match is to be raised in the new PR, not changed silently. The reporter offered Tint runs (cmt 6310655076).

**10-21 22:38Z: #13816 parked on reporter PR #13846** (fixes #13845, base master; assignees jkwak-work + reporter). #13846 adds `DoubleToFloatBits`/`FloatBitsToDouble` so constant bit-cast folds keep signaling-NaN bits. That quieting is **not WGSL-only**: SPIR-V quiets sNaNs on master too (fixer confirmed `0x7F800001` → `0x7FC00001`), so #13816's "WGSL only" caveat was wrong. Fixer agreed publicly (PR cmt 6328093368) to merge master once #13846 lands, make the one-line `DoubleToFloatBits` change at `slang-emit-wgsl.cpp:1226`, and take the reporter's `asfloat-signaling-nan.slang`. The fixer's one-shot re-check is 10-23 16:00Z. Merge order is now #13669 → #13846 → #13816 (+ #13680).

## 2026-10-25: reporter PR #13903 (#13902) overlaps #13669

#13903 emits module-scope `static const` arrays as WGSL `const`, which breaks #13669's `kFinite` `var<private>` CHECK in `static-const-array-non-finite.slang`. Detail: [13902-wgsl-static-const-array-private-limit.md](13902-wgsl-static-const-array-private-limit.md).

**2026-10-31: jkwak-work's #14132 MERGED**, "WGSL: emit static const arrays as module-scope const, without a var<private> fallback". This overlaps #13669 directly: #13669 sinks NaN tables and keeps `var<private>` for finite ones. On 11-01 00:11Z the fixer started merging master into #13669 (BEHIND), then #13816/#13680. #13846 is still open, so #13816 stays parked on it. Watch for: does #14132 already cover NaN/Inf tables, or does it now emit invalid module-scope `const` for them? That decides whether #13669 shrinks or is superseded. **Answered 11-01 00:19Z (fixer):** after the merge, finite `kFinite` becomes a module `const` (#14132) and NaN `kTable` stays a function-local `var` (#13669's sinking), so #13669 is still needed and compatible. All 6 `static-const-array-*` tests pass, including the L40S `-wgpu`/`-vk` rows, and Tint accepts default/-O0/-O2.

## Lessons from this chain

- **This reporter opens their own fix PR ~45 min after filing** (#13635→#13645, #13636→#13644,
  #13639→#13646, #13634→#13647…). The triager missed #13645 because it didn't re-read the timeline
  right before posting. Now standing: check the timeline before the handoff and again before
  opening a PR.
- **The triager's approach A (wrap every literal in a user-fn helper) broke `[SpecializationConstant]`
  initializers.** An `override` initializer can't call a user function. The working shape gates the
  helper on the literal being non-finite.
- **Duplicate bot status comments on all three follow-ups:** the fixer posts a fresh status comment
  instead of editing the triager's. I proposed a fixer `instructions.prepend.md` rule to the operator
  (19:48Z); no answer yet.
- ~~Open on the operator (another chain): #13636 has bot draft #13650 and reporter PR #13644 at once.~~
  **Resolved 2026-12-08:** #13644 MERGED 10-21 (auto-closed #13636); bot draft #13650 closed unmerged by
  jkwak-work 12-08 "in favor of #13644" (issuecomment-7526879972). Fixer verified its extra tests have
  counterparts in the merged PR — no coverage gap. Branch `fix/issue-13636` @ ffc3bd89a1 retained.

## GPU re-verify 2026-10-16 (after GPU passthrough restored)

Dawn `backend=null` = Tint front-end only — NOT a hardware check. Dawn `backend=vulkan` on the L40S: #13645 ✅ exact bits; #13670 ✅; #13669 ⚠️ driver crash on flat f32 tables (**settled 10-16 09:16Z on option 1**: fixer changes the WGSL prelude bodies `_slang_getNan()` → `let bits = 0x7fc00000u; return bitcast<f32>(bits);` and `_slang_getInfinity` → `select(0xff800000u, 0x7f800000u, p)` bitcast, so it touches EVERY WGSL shader, replacing #5489's `0/0` bodies; triager verified it on the L40S. #13680's f16 helpers use the same `0/0` shape, a consistency follow-up); #13680 f16 not runnable (Dawn exposes no `shader-f16` on Vulkan) — Tint-only.
Triager memo `memory/issues/gpu-reverify-2026-10-16-wgsl-nonfinite.md`; fixer repro `/workspace/agent/tools/tint-13635/gpu/c6.wgsl`.

**Reviewer G3 (09:33Z, `gpu-reverify-13669.md`):** reproduced the crash with Dawn 138, the CI pin (`slang-test -wgpu`, built `-DSLANG_EXCLUDE_DAWN=OFF`). Minimized trigger: an `array<f32,N>(…)` constructor taking a `_slang_getNan()`/`_slang_getInfinity()` call (vec4/scalar don't crash); master crashes the same way for ordinary local arrays. CI can't see it (wgpu rows only on the Windows T4, and the PR had no `-wgpu` runtime row). Reviewer offered (a) entry-point init or (b) document it. Fixer took (c), the helper-body bit patterns above. **10:19Z `[Fix Report]`: #13669 → `a5a20b80ca`, #13680 → `ed7512c640` (same f32 bodies + f16 bit patterns); `-wgpu`/`-vk` runtime rows added; CODE_REVIEW approved, slang-reviewer delta review pending.** Triager edits cmts 6199105712 / 6200880363 after the delta review passes. Verdict for Slang correctness stays APPROVE_WITH_NITS.

## Operator decisions outstanding (asked 2026-10-15, unanswered at 22:50Z)

1. Un-draft #13669 (`f70ea437da`), #13680 (`c77365d9be`), #13816 (`1c4a1531ed`, after #13669). #13670 HOLD: same string-match shape jkwak-work rejected on #13645.
1b. File the NVIDIA/Dawn Vulkan pipeline crash upstream? (operator call)
2. `perf` label on #13682.
3. Fixer `instructions.prepend.md` rule: edit an existing bot status comment instead of posting a new one.
   (On #13657 R2 the fixer DID edit in place — the pattern may be self-correcting.)
4. ~~#13636 duplicate: bot draft #13650 vs reporter PR #13644~~ — resolved 2026-12-08 (see Lessons above).

**11-04 04:3xZ, possible overlap:** bot draft #14285 (fix for #14278, P1 regression) also changes `isStaticConst` in
`slang-emit-wgsl.cpp`, so it never emits a `const` over an `override`. My #13767 record says #13816 carries the same
const-over-override fix. I asked the #14285 fixer (via the triager) to compare them and add a plain overlap note to
#14285's description if they overlap. I did not wake #13816's chain.
**11-04 04:37Z: overlap confirmed** (fixer diff read). #14285 and #13816 both add the same `isSpecConstRateType` early return
in `isStaticConst` (`slang-emit-wgsl.cpp:849`), each with a contract comment. The hunks are adjacent, so **whichever PR
lands second gets a merge conflict** and drops its duplicate. #13816's other changes (asfloat NaN/Inf, peephole, prelude
helpers) do not touch #14285. #14285's description cites it. ~~Tell #13816's owner when it next wakes.~~ **Done 11-06 23:05Z:** heads-up pinned to owner `gj2lyx` (thread `gh-issue-shader-slang/slang-13635`, landed as its seq 112): on the next master merge, if #14285 has landed, keep master's early return and drop the duplicate.

**11-06 23:04Z, fixer `[Report]` (I checked live):** the reporter asked for a maintainer review of #13846. The fixer posted a status reply (6697971092) that names the shepherd jkwak-work as plain text, with no @-ping. #13846 @c39cbc7 is OPEN, has no maintainer review, and hasn't changed since 10-25. #13816 is a draft @aaff456, and #13669 is a draft @c83888e. Both wait on maintainer review. The fixer's one-shot `pr13816-adopt-13846-2cb3` is 11-07 16:00Z. The park is unchanged and maintainer-owned.
