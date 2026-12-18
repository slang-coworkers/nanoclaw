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
