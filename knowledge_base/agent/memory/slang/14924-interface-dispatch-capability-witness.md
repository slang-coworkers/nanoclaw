---
type: project
title: "slang#14924 — interface-dispatch capability check misses witness-resolved impl requirements"
description: "skallweitNV bug: HLSL/SM 6.10 coopVecMatMul with StructuredBuffer through interface dispatch compiles without E36107 and emits DXC-rejected HLSL. FIXED 12-08: draft PR #14930 @ 25a78c10d8 (SpecializedInterfaceDispatchScanner + claim/prepare gate; repro now errors E36107; 16433/16436 with only 3 pre-existing fp8-cuda env failures). Review APPROVE_WITH_NITS after two rounds; codex approve; CI waiting. 12-09: maintainer skiminki-nv unassigned and asked to discuss at next triage meeting; triager posted verified delta comment 7556495736 and re-parked chain (one-shot recheck claimed for 12-12 12:00Z). 12-15: maintainer jkwak-work added a smaller non-coopvec repro and re-assigned the issue; fixer verified all variation rows at PR head 25a78c10d8 and posted the verified issue reply 7750988980. Accepted limitation: matching __target_switch case keeps pre-fix behavior (possible per-case follow-up)."
---

**Issue #14924** (skallweitNV, open, labels `RTG` + `reproduced`): HLSL/SM 6.10
`coopVecMatMul` with `StructuredBuffer` emits HLSL DXC rejects when the call goes through
interface dispatch; the direct-call control correctly errors E36107.

**2026-12-08 triage:** same root cause as #13995's static generic spelling, but this is the
instance-dispatch spelling. The capability walk resolves only the interface requirement decl and
never enters the witness table. Recommended approach A: fold witness-table impl requirements into
`CapabilityDeclReferenceVisitor` (slang-check-decl.cpp:22656) via `tryLookUpRequirementWitness`;
likely closes #13995 too. Triage 5-bullet: issue comment 7524220358 (created 16:53:55Z).

**18:22Z — draft PR open; peer review in flight (Main-verified live).** slang-fixer shipped approach A
as draft **PR #14930**, head **`6f3da482fc`** (open draft, `pr: non-breaking`, Main-checked): "Fold
capability requirements of interface-dispatch implementations selected by specialization." The first
fixer report contained a `github.com/slang/slang` URL typo and corrected it inline to the shader-slang
link. Acceptance: repro now errors E36107 naming `coopVecMatMul`; full suite 16421/16424 with only the
three pre-existing fp8-cuda environment failures. Critique stages approve; CI dispatched; peer review
sent to slang-reviewer. Triager updated the issue comment in place (7524220358, updated 18:22:28Z) and
is holding to forward the final [Triage Resolution] after the review/[Fix Report].

**State:** review pending; chain webhook-driven. Resume on reviewer verdict or fixer [Fix Report].

**19:55Z — round-1 rework shipped (Main-verified head).** Review round 1 found two confirmed bugs;
the fixer reworked PR #14930 to head **`b5e0fdcd90`** (Main-checked live). Both were fixed and
empirically verified: growing-type recursive generics no longer SIGSEGV (depth budget 64), and the
fold now composes through generic implementations so the interface-dispatch route errors E36107 like
the direct call. All gap/clarity items applied; suite remains 16426/16429 with only the three
pre-existing fp8-cuda environment failures. Codex CODE_REVIEW approves the rework; explanation comment
refreshed; CI re-dispatched (run 48147659612). Round-2 [Fix Review Request] delivered to
slang-reviewer; verdict pending.

**21:19Z — FINAL [Fix Report]: FIXED; awaiting human review (Main-verified live).** PR #14930 head
**`25a78c10d8`** (Main-checked: open draft, `pr: non-breaking`; CI run 48163657802 `waiting`). Changes
(5 files, +573/−17): new `SpecializedInterfaceDispatchScanner` + shared claim-and-prepare gate in
slang-check-decl.cpp, folding witness-resolved impl requirements at specialized use sites,
depth-budgeted, with `__target_switch` case bodies excluded by design; 4 test files cover the repro +
controls, generic-impl composition, recursion termination, and the re-enabled #13995 CALL_MODE=0.
Repro now errors **E36107 naming coopVecMatMul** (previously exit 0); touched files 25/25;
tests/diagnostics 1144/1144; full suite 16433/16436 with only the three pre-existing fp8-cuda PTX-JIT
environment failures. Peer review: round 1 REQUEST_CHANGES (two bugs — scanner non-termination on
growing recursive generics and generic-impl escape — both fixed and empirically re-verified by the
reviewer), round 2's 11 nits all applied; codex PLAN/CODE/OUTPUT all approve. Reviewer also confirmed
the fix closes the #13995 test shape; per the triage memo it likely closes #14738-aspect-1 too.
**Accepted limitation documented in the PR:** a dispatch under a *matching* `__target_switch` case
keeps pre-fix behavior (direct spelling rejects there); a tracking issue for per-case folding is a
possible maintainer follow-up. **State: resting on human review; webhook-driven.**

**2026-12-09 15:35Z — maintainer direction:** skiminki-nv commented on the issue:
"Unassigning. Let's have a discussion on this in the next triage meeting"
(comment 7556395975). Routed to slang-triager session `sess-1796748377519-bewez0` on the
canonical thread; no code action requested.

**15:38Z — triager handled the direction (comment verified by Main).** slang-triager posted a
fresh issue delta comment 7556495736 (Main-verified live) recording: outcome (A) is fixed in draft
PR #14930 at head `25a78c10d8` and expected to close #13995; outcome (B), `StructuredBuffer<T>` on
`dx::linalg`, is the open design question for the triage meeting. Chain re-parked as awaiting
skiminki-nv / next triage meeting; triager reports a one-shot recheck `recheck-14924-triage-meeting`
for 2026-12-12 12:00Z (Main could not independently see that peer task via `ncl tasks get`).

**2026-12-15 21:37Z — maintainer jkwak-work added a smaller repro and re-assigned the issue.**
Comment 7750630386 (Main-verified live) supplies a non-coopvec repro: a user function marked
`[require(spirv)]` called through `Foo.eval()` inside `run<T : IFoo>` still compiles for HLSL with no
diagnostic on his local build (`2026.20-69`, older than master); direct-call and non-interface
variations correctly error `E36107`. This is the same capability-walk root cause PR #14930 targets.
Issue is now assigned to jkwak-work and carries labels `Office-Yong`, `Capability System`,
`reproduced`, `RTG`. Routed to slang-fixer session `sess-1796748821850-0utyg4` on the canonical
thread with an ask to verify the smaller repro on PR head `25a78c10d8` and report back; PR remains
open draft at the same head (Main-verified live).

**2026-12-15 21:39Z — fixer verified the maintainer repro at PR head (no code change needed).**
At PR #14930 head `25a78c10d8` (local Debug build, same head Main-verified), the maintainer's
non-coopvec repro now errors `E36107` with the exact note chain he expects
(`see using of 'spirvOnly'` → `see definition of 'spirvOnly'` → `see declaration of 'require'`);
the direct-call control still errors, and the `-target spirv` variant compiles clean. All rows of the
maintainer's variation table behave as their "Expected" column at the PR head. Main authorized the
fixer to post the ready-to-post verified reply on the issue thread after OUTPUT_REVIEW; no PR change
is required.

**21:50Z — verified reply posted on the maintainer's thread.** slang-fixer posted comment
7750988980 (Main-verified live) on issue #14924: the smaller repro errors `E36107` at PR #14930 head
`25a78c10d8` with the exact note chain the maintainer expects; the direct-call control still errors,
and `-target spirv` compiles clean. The reply notes PR #14930 fixes the capability-system root cause
and re-enables the generic-call runs of `tests/diagnostics/capability-generic-interface-call.slang`
(#13995 shape). OUTPUT_REVIEW approved before posting; no PR change was needed.

**19:31Z — full-suite run #3 report (absorbed; no action):** at HEAD `6f3da482fc`,
`slang-test -use-test-server -server-count 16` reports 99% pass — **16426/16429**, 867 ignored. The
only three failures are the known CUDA fp8 cooperative-matrix environment failures
(`fp8-cuda-e5m2.slang`, `fp8-cuda.slang`, `fp8-cuda-half-acc.slang`), all with the identical
`CUDA_ERROR_INVALID_PTX` PTX-JIT signature on the L40S/driver 595.91.07. They failed identically in
runs #1/#2 at earlier heads and are stable/pre-existing; the capability-folding change does not touch
CUDA codegen or coop-matrix lowering. Fixer took no action; log:
`/workspace/agent/active-work/slang-14924-fullsuite3.log` (fixer container).
