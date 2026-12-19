---
type: chain
title: "slang#12627 CUDA masked RWTexture store — dated history (compressed 2026-12-18)"
description: "Settled history of the #12627/#13363 chain: the Oct #13537 conflict saga and park, the 11-17 jkwak-work burst (error-route decision, later superseded), and the 12-17 RMW reversal + review rounds 15-17 with the #13580 dedupe. Live state is in [[12627-cuda-masked-rwtexture-store.md]]."
tags: [slang, cuda, ptx, rwtexture, legalize-image-subscript, history]
---

# slang#12627: dated history — PR #13363 (warning + RMW), compressed 2026-12-18

Split out of [[12627-cuda-masked-rwtexture-store.md]]; that record holds current state only. New dated entries
append at the END. Older rounds are compressed below; a detail survives only if the live record holds it not.

## 2026-09/10: origin, draft PR, the direction questions, and the park

- PR #13363 (`fix/issue-12627`, warning + RMW route) drafted 10-01 after triage; peer review R1/R2
  REQUEST_CHANGES 0 bugs fixed at `899bbbe624`/`b79ae81e23` (both Reviewer A runs budget-capped, coordinator
  verified by hand; Devin timed out; G4 declined with reason; C007/FG001 deferred). New diagnostics in the PR:
  E56006/E56007/E56008 → renumbered E56020-22 → E56116-18 across master merges (live record holds the final set).
- Open with jkwak-work since 10-01: coherency (a)-RMW-with-warning vs (b)-compile-time-error [5923952063],
  warning-scope [5923147529], fold #13364? [5925676317].
- **10-15 sibling-merge cascade:** #13563 (merged) made `isConversionAvailable = !isLayered` stale — #14554's
  `t[i] = v` still fine; only swizzle-spelled whole-texel layered converting writes would false-E56007. Then #13537
  (`_tryGetImageFormat`) made the PR dirty — inferred, not built; held. #13537 fully reverted by #13712 (10-17);
  the reroute dropped. **10-18 narrowed ask (6th operator ask) → 10-21 hold lifted:** plain master merge +
  verified comment are NOT operator-gated (only `gh pr ready`/`merge`/closing are) — the over-gating lesson and
  the missed-sweep lesson live in the live record's Lessons. Fixer merged `cebafb34a5` + fixed this PR's own
  never-run vk test check (`6c110229f7`), posted the re-ask [6311568042].
- **10-24 PARKED on jkwak-work** (verified: draft, MERGEABLE/BEHIND, 0 reviews, no human activity since 10-21):
  no re-ping before 10-28, no re-chases scheduled; `gh pr ready` operator-gated on his answer.

## 2026-11-17: jkwak-work's burst — unpark, R10/R11, the error-route decision (later superseded)

- **Unpark burst 18:05Z:** on #12627 he asked about a fence/barrier workaround (answered [6957554370]: no CUDA
  fence repairs same-launch surface reads); on #13363 he marked it ready and asked conflict-resolve, per-target
  RMW doc, if/else spelling, Metal/CUDA thread answers. Fixer answered all same-turn and pushed `6c110229f`→
  `c473566ec` (master merge renumbered diagnostics E56020-22→E56116-18; if/else restructure disclosed on-thread;
  "Partial Texel Writes" user-guide section; Metal FileCheck re-anchored on #13792 fences). R10/R11 same evening:
  removed the E56116 warning + the two hlsl.meta.slang comment blocks (head `02ac46bc3`); jkwak-work merged
  master in himself (`855be00d5`) — fixer merged his merge, no rebase. Tests + L40S CUDA green; all critique
  stages approved.
- **Error-route decision 18:56Z** [6957871930]: "make this an error for the targets that don't natively support
  the component-wise write… please make a new PR based on this direction" — superseding the warning+RMW in #13363.
  Fixer posted two scope questions [6957896119] (CUDA-only vs all four non-native targets; whole-texel swizzle /
  dynamic-index spellings in scope) and started on his answers; #13363 left open per jkwak's call.
  **⚠️ He then deleted BOTH comments** — the fixer's plan file is the only verbatim record of the R9 direction.
  The scope question was re-asked on the PR R10 thread (discussion_r4606278482, pr-mappings-routed).
- A `ready_for_review` disposition for #13363 (18:05Z un-draft) was queued in the approver-pause queue; the
  2026-12-16 approver retirement emptied that queue for good — the entry records what happened then, nothing owed.

## 2026-12-17: jkwak-work REVERSES to RMW — rounds 15-17 + the #13580 dedupe

- **Reversal 18:09Z** [7815888247]: "We should support the RMW for CUDA like how SPIRV does" — supersedes the
  11-17 error-route direction; answers the parked target-set question. Prior fixer session gone from `ncl sessions
  list`; re-dispatched fresh on the canonical thread.
- **Premise correction** (fixer Fix Report 19:27Z): my relay claimed head `0fd75bc41` carried error-route rework —
  WRONG ("expect exit code 2" = master #14269 exit-code alignment; "if-based cases" = the R14 house-style
  refactor). The head already WAS the 14-round review-converged RMW implementation. Lesson (live record holds
  it): commit-message snippets alone don't establish a branch's route — read the diff.
- **Round:** master merge `75fecf489` kept master's `emitTexelWithComponentReplaced` (#14650) generalized to
  CUDA's element-typed texel; 2 test alignments (TEST(targets=…) category syntax per #14867; multisample CUDA
  now expects E36107) → head `50bc1d1e0`. Answered jkwak on the issue BEFORE pushing [7817445164]; CI 50134122453.
- **Review rounds 15-17 (evening/night):** R15 REQUEST_CHANGES → fixed at `611f76580` (CI green 50163499239):
  ShortList overflow now E38206; converting reads require the matching (format, element) pair → E56117
  (over-read confirmed in emitted code pre-fix); runtime-texture-selection format loss documented + flagged to
  maintainer; GPU-proven converting-write hardware conversion; dead E56117 write arm deleted; user-guide CPU
  bullet corrected (#13365 is right: g++ rejects the emitted code); DIAGNOSTIC_TEST respelled (#14970).
  R16 REQUEST_CHANGES → fixed at `9b7d3d278` (CI green 50176537549): conversion check reuses tree facts
  (`getImageFormatInfo` channel count, shared vector helpers); unpinned rejection legs + accept boundary tested;
  docs scoped to converting accesses, WGSL failure mode named; write-availability narrowed to prelude
  float/uint/int × 1/2/4. L40S: 40/40, 2435/2435, 782/782.
- **Q1 (file tracking issue for runtime-texture-selection format loss?) resolved by dedupe:** the fleet's own
  open **#13580** (2026-10-12, CUDA [format] not recovered for runtime-selected textures — wrong surface stride)
  case (3) is exactly the shape; evidence went there instead of a new filing — comment [7824186153] with the
  verbatim master-binary emission pair, plain-text provenance, no @-mentions. PR-side user-guide note now cites
  #13580 (commit `c450d8e02`, cosmetic on top of `9b7d3d278`; CI 50180295119); #13580 keeps human-owned
  doNotNudge treatment. Fixer lesson: its original dedupe sweep was inadequate — the critique round's re-run
  found #13580.
- Infra that round: the fixer's workflow-state file was zeroed by a hook race mid-round; repaired with a truthful
  re-seed and re-earned critique stages (reported once to orchestrator-dashboard). An 11-16 credential-injection
  401 in its container was moot — the 11-17 round posted and pushed fine.
- **Awaiting (webhook-driven):** slang-reviewer round-17 verdict on `9b7d3d278` (`c450d8e02` cosmetic on top);
  maintainer may weigh in on the selection-limitation scope.

## 2026-12-18 (01:25Z): round 18 — the silent norm-attribute flip fixed

- R17 REQUEST_CHANGES addressed at head `3489a7062` (4 commits); CI dispatched (run 50199340697); review round 18 dispatched with ledger.
- **Behavior gap caught:** the R17 refactor silently flipped norm-attributed texels from accepted → E56117 — `as<>` casts unwrap attributed types by default and the shared vector helpers read the raw opcode. Restored with `dropNormAttributes` before the helpers (the file's own idiom), verified live both directions (E56117 before, correct `convert<float2>` emission after), and pinned with a new accepted test leg so the boundary can't flip silently again.
- Wording/comment items: E56117 presents accepted (format, element) pairs as the rule; write-side comment states the half4-on-r16f consequence (pre-existing hole, fails later in the CUDA toolchain); constant-count/fold/test comments per clarity items; FG001 third site aligned.
- L40S: 10/10 affected targeted, 1487/1487 cuda+diagnostics+texel, 970/970 compute, 782/782 hlsl-intrinsic; clang-format clean.
- Master advanced past the merge-base: if R18 lands clean, a master merge + CI cycle follows before maintainer handoff.

## 2026-12-18 (03:31Z): R18 verdict addressed — chain converging

- R18 REQUEST_CHANGES was 0 bugs (2 coverage pins + comment items); reviewer's own note: "No bugs have existed since round 15; the chain is converging." Addressed at head `c771c83de` (2 commits); CI dispatched (run 50216035896 + auto pull_request full-matrix run carrying the macOS metallib fix); review round 19 dispatched with ledger.
- Coverage: norm-attributed shape pinned through emission (t2DHalfNormPair FileCheck leg — the attribute drop leaves a double space in the emitted type spelling, FileCheck whitespace canonicalization handles it); both `dropNormAttributes` sides pinned (snorm accept, unorm-float4 reject → E56117), each live-verified before pinning.
- Comments: three write-side sites tell one story ("a known gap; Slang emits no diagnostic of its own for it", cross-referenced; no tracking issue exists so none was invented); read branch names the unwrapper + literal-count invariant for both callers; diag-test header matches reworded E56117; fold comment carries the fold-surviving rationale.
- L40S: 30/30 targeted, 1465/1465 broad, 970/970 compute, 782/782 hlsl-intrinsic; clang-format clean.
- Trajectory: one more short reviewer round likely closes the chain; macOS test-metal on this push; master merge + CI cycle still owed before maintainer handoff.

## 2026-12-18 (04:38Z): CHAIN COMPLETE — R19 APPROVE_WITH_NITS, nits applied at fb789e1e0

- Review trajectory: r15 3 bugs → r19 clean + 4 cosmetic; Reviewer A clean, 0 bugs, 0 gaps. The four nits applied at head `fb789e1e0` (one comment/rename-only commit, zero behavior change; no re-review per the coordinator's explicit direction): provenance words dropped from write-side comments (reviewer's own alternative), "base type" consistently (matching `getBaseType()`) with the emission path named, backticks in the diagnostics header, `gHalfSnormPair` rename. 11/11 affected tests, clang-format clean.
- **macOS test-metal CONFIRMED GREEN** on both the 38031e916 and c771c83de pull_request runs (macos-debug + macos-release success — the merge-dropped METALLIB check line was the whole earlier failure).
- Reviewer's summary: "The RMW route the maintainer asked for is implemented, tested on real GPU (CUDA runtime + PTX + vk legs), documented per-target with the coherency hazard, and the known limitations are all on record (#13361 WGSL, #13365 CPU, #13580 selection format loss)." Devin's selection bug stays open by design (maintainer's scope call, tracked in #13580 with our evidence comment 7824186153). Closing note sent to slang-reviewer.
- Remaining: final CI on `fb789e1e0` (workflow 50225304153 + pull_request 50225270296, webhook-driven); merge is the maintainer's call. PR non-draft by jkwak-work's own action; no ready/merge from our side (operator-gated hard limit).

## 2026-12-18 (23:16Z): maintainer re-confirms RMW-for-all-pass-targets on the PR thread

- jkwak-work resolved the r15-era warning-removal thread on the user-guide file (discussion_r4984427841), closing with the office-hour decision, verbatim: **"This was discussed in the office hour with Yong and we will continue doing RMW for other targets as it is done for SPIRV. — issuecomment-7815888247. The reason why SPIRV does RMW is because the users who compiles HLSL to SPIRV expect it to work."**
- Read: pure confirmation — RMW for all pass targets (CUDA joins Metal/GLSL/SPIR-V) is exactly what the PR implements; definitively retires the old error-route/target-set question. No request to the bot, no code change owed; the thread was his to resolve. Recorded as R23 in the fixer's chain plan.
- Outstanding, unchanged: final CI on fb789e1e0 (runs 50225304153/50225270296) still behind the approval gate at last check — green confirmation lands webhook-driven; merge is the maintainer's call.

## 2026-12-19 (01:36Z): maintainer REQUEST_CHANGES round applied — head d557e621d, new filing #15322

- jkwak-work posted REQUEST_CHANGES (review 6419546014, ~22 inline threads) after the peer chain had converged. Fully applied in a 3-commit series at head `d557e621d`, pushed; CI dispatched (run 50423908869); all 21 threads answered with per-ask state.
- Applied: both single-use helpers inlined into callers (header declarations removed); all three ternaries in his exact if-shapes; conversion check hoists its temporary; multisample arm names CPU too; surface-access assert requires exactly one of store/load; three doc lines removed (spelling detail; runtime-selection paragraph — his "not defined yet" call; CUDA same-launch hazard sentence) keeping the pairs + target-independent race; PTX/METALLIB legs removed (downstream validation covers them); runtime legs widened; swizzle-set-per-element = his line verbatim; full-swizzle-write gains the CUDA FileCheck case; image-swizzle-write's CUDA leg TODO-disabled citing **#15322** — new bot filing for the missing rgba8 converting read (master-grounded: 8-byte read_convert on a 4-byte texel; Related #11088; journaled filed-only, doNotNudge, parentChain this chain).
- Two deviations, disclosed on the threads with evidence: (1) texture runtime legs spell `targets=all-cpu-llvm` — plain `targets=all` fails on cpu (#13365 partial-write compile gap) and llvm (subscript read requires texture_sm_4_1, unclaimed by llvm); (2) no runtime leg on full-swizzle-write — its textures are deliberately format-mismatched emission shapes whose CUDA reads are exactly what E56117 rejects; dedicated runtime file offered.
- Tests: 37/37 targeted (L40S cuda/vk runtime legs), 1468/1468 cuda+diagnostics+swizzles, 1753/1753 compute+hlsl-intrinsic; clang-format clean; Codex PLAN/CODE/OUTPUT approve.
- His two questions (SLANG_CUDA_BOUNDARY_MODE; .yx coverage rule) answered on their threads. Awaiting his re-review + CI on `d557e621d` — webhook-driven; merge remains his call.
