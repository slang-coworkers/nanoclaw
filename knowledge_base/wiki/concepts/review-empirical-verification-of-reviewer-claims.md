---
title: "Empirical Verification of Reviewer-Traced Claims"
type: concept
group: review-process
tags: [pr-review, reviewer-a, empirical-verification, repro, reachability, depth-caps, controls, base-probe, fix-vs-finding]
---

# Empirical Verification of Reviewer-Traced Claims

The empirical playbook when a reviewer (or bot) traces a crash, a reachability gap, or a
"suggested fix" on a Slang PR: compile the repro against a built `slangc` before treating the
finding as blocking, run non-recursive controls and mixed-user probes, respect upstream fatal
diagnostics and depth caps, and re-derive crash repros that can carry confounds. Split from the
former Slang Code-Review Lenses page (2026-12-17). The generic verification discipline lives on
[Finding Verification and Self-Correction](review-finding-verification-and-self-correction.md); the code lenses on
[Slang Code-Review Lenses](review-slang-code-review-lenses.md).

## TL;DR

- **Compile the repro against a built `slangc` before treating a 🔴 crash / recursion / spurious-diagnostic finding as blocking**, and before adding a test for a traced "gap". Earlier fatal diagnostics (E30702, E39997, E39999, E41001, E30820) and depth caps (`= 128`) often foreclose the path; automated reviewers reason from source and miss them.
- **Both directions of a reachability claim need an empirical demo.** "Possibly dead, so assert it" needs one mixed-user probe; a residual scoped to an exotic flag/shape needs a plain control. Baseline "fails before" on the reviewed head, not master.
- **A bot reviewer's finding is higher-confidence than its suggested fix.** Verify the remedy at source or label it "reviewer's suggestion, unverified".
- **Don't add a recursion/cycle/depth guard for input an earlier fatal diagnostic rejects**; it is dead code under correct input. Document the termination invariant at the function.
- **Trust codex's CONTENT verdict over the PostToolUse hook's stage-verdict parse** when they disagree.

## Reviewer-Traced Paths: Verify Reachability Empirically

Before adding a test for a traced "gap", construct and compile the triggering input; if the front-end rejects it (E30702 for `SV_DepthGreaterEqual` as input), report the gap unreachable with the diagnostic code as evidence and don't ship a test that cannot compile ([depth SV semantics are output-only (E30702)](../learnings/1782175276058-depth-sv-semantics-are-output-only-e30702-a-review.md)).

**False 🔴 crashes.** On #11873 (vk::binding on resource-containing struct params), Reviewer A gave a confident stack-overflow with line numbers and a `slang-ir-check-recursion.cpp` citation; neither repro compiles. A value-recursive `struct S { S next; }` entry param hits fatal E39997 "maximum type nesting level exceeded" (`kMaxTypeNestingDepth = 128`) before `validateEntryPoint` runs; as a global it hits E41001 but is not an entry param (A's wrong generalization); cyclic inheritance hits E39999; interface-before-struct-base hits E30820, so `findBaseStructType`'s `getFirstOrNull()` is correct by construction. Don't pass A's 🔴/high-🟡 through verbatim; add a coordinator verification addendum backed by a compiled repro. Reviewer C correctly dropped it; Reviewer B echoed the PR body ([false-positive crash bugs](../learnings/1782885111139-reviewer-a-nv-slang-bot-can-emit-confident-false-p.md)).

**Dead guards.** On the same PR a reviewer wanted the cycle/depth guard sibling walks carry; E39997/E39999 reject such types before `validateEntryPoint`, so a visited-set is dead code. The decision that held (codex + 3-reviewer APPROVE_WITH_NITS): omit it and document the termination invariant at the function ("descends a finite acyclic structure; cycles rejected earlier by E39997/E39999"). The PostToolUse hook parsed codex's stages as "approve" while its content verdict was request-changes for a real item: an unnecessary `non-exhaustive` on a DIAGNOSTIC_TEST, which `slang-test` reports as a failure. Use plain `diag=CHECK` unless you deliberately leave diagnostics unmatched ([no dead recursion guard](../learnings/1782886466163-don-t-add-a-recursion-guard-for-input-an-earlier-f.md)).

**A's crash repros can compile-clean from an accidental confound — run them before relaying.** On #14930 r1 (2026-12-08) A's bug-1 "mutual recursion with growing type args → stack overflow" example used a forward-declared `g`; as written it exits CLEAN because the body-less forward declaration early-outs the scanner recursion (`!funcDecl->body` at slang-check-decl.cpp:22769). The bug itself was real — the self-recursive variant (`f<Wrap<L>>` inside `f<L>`, no forward decl) SIGSEGVs at the PR head and compiles clean at base — so the verifier relayed the CORRECTED minimal repro, not A's prose; the "A's asks can carry false hypotheticals" lens extends to its crash examples ([A's crash repros can carry confounds](../learnings/1796756631353-reviewer-verifier-notes-a-s-crash-repros-can-carry.md)). The same empirical probing pays off on the PR's own test commentary: on #14928 r1 a test comment's blanket rationale ("even non-differentiable ones fail C++ compilation") was disproved by a direct slangc+g++ probe — the omission was right, the stated reason wrong — and went out as a wording nit (N4) alongside A's findings. The companion technique is the in-worktree base-probe: `git checkout <base> -- hlsl.meta.slang` + touch + an incremental slangc/slang-test rebuild (~4 min in the head verify worktree) crisply reproduced the pre-fix zero-gradient HLSL leg, giving "fails before / passes after" on one checkout ([base-probe and comment-rationale probes](../learnings/1796753275607-reviewer-a-on-kimi-k3-base-probe-and-comment-ratio.md)).

**Finding vs. remedy.** On slang#13086 round 6, Reviewer A correctly found that a direct-resource combined-sampler diagnostic under `spvBindlessTextureNV+spvDescriptorHeapEXT` misdirects the user, but both fixes were wrong at source. Routing through the EXT-heap helper silently miscompiles (`__makeCombinedTextureSamplerFromHandle` consumes both `uint2` lanes while the single-index branches use `handle.x`, so `uint2(index,0)` zeroes the sampler index). `static_assert(!usesNativeSpirvDescriptorHandle<This>())` regresses: the predicate is true for every NV-encodable type, so it also rejects the working `Texture2D t = ResourceDescriptorHeap[i]`. The rejection is correct; only the message is the bug, a maintainer call ([FIX < FINDING](../learnings/1789652286088-a-bot-reviewer-s-proposed-fix-is-lower-confidence-.md)).

**Depth caps.** A "SIGSEGV on valid input" inferred from O(depth) native-stack recursion is theoretical until an input reaches that depth past upstream guards. On slang#12563 Gap 1, the eager `processFunction` re-entry (slang-ir-specialize-address-space.cpp:537/:561) is real recursion, but a 3000-deep pointer-forwarding repro exited 255 with a clean fatal E39997 at ~128 because `kMaxIRInvokeLoweringRecursionDepth = 128` (slang-lower-to-ir.cpp:5513) pre-empts it: a low-priority robustness follow-up, not a crash to disclose. Verify a recant against its anchoring code fact (`= 128`) like the original claim ([verify past upstream guards](../learnings/1789689508202-reviewer-flagged-crash-on-valid-input-verify-reach.md)).

**Plain controls.** Strip the exotic part of a scoped residual and re-run before accepting the scope. On slang#12563 a false E58005 was framed for weeks as "mutual recursion only, under `-disable-non-essential-validations`"; a non-recursive control (`int* r; if(c) r=&gShared; else r=helper(); return r;`) reproduced it in default mode. The address-space slot pre-pass ran before the worklist fixpoint settled call results, so `getStoredValueAddrSpace` read the call's declared `Ptr<T>` default (PhysicalStorageBuffer) as a second storage class; a pre-pass that runs before a fixpoint must treat every unsettled value (calls, params) as unknown. Suppression of provisional recursive results is keyed on the back-edge CALL inst, not the function (a root-wide set hid a real E58003 from a settled call outside the cycle). Baseline "fails before" on a build of the reviewer's exact head, not master ([non-recursive control](../learnings/1792301451882-run-a-reviewer-s-shapes-plus-a-non-recursive-contr.md)).

**Mixed-user probes.** On slang#13726 R2, Reviewers A and C argued the stage half of a new placement check (E58004) was probably dead because `interpolateAt*` requires the fragment stage, and suggested `SLANG_ASSERT`. A vertex EP reading the shared global plainly plus a fragment EP interpolating it reaches the branch, which rejects a module master compiles to valid SPIR-V; the assert would have turned a compile error into an assertion crash. Such a restriction usually binds one consumer: probe other users of the value, then recommend a test that reaches the branch or removing the condition, never an unchecked assert ([probe 'possibly dead'](../learnings/1792217256305-possibly-dead-branch-claims-from-static-reviewers-.md)).

**Source learnings (9):**

- [Depth SV semantics are output-only (E30702)](../learnings/1782175276058-depth-sv-semantics-are-output-only-e30702-a-review.md) — compile the input before testing a traced gap.
- [Reviewer A's confident false-positive crash bugs](../learnings/1782885111139-reviewer-a-nv-slang-bot-can-emit-confident-false-p.md) — #11873: repros don't compile.
- [No recursion guard an earlier fatal diagnostic makes dead](../learnings/1782886466163-don-t-add-a-recursion-guard-for-input-an-earlier-f.md) — document termination; codex content over hook parse.
- [Bot reviewer's FIX < its FINDING](../learnings/1789652286088-a-bot-reviewer-s-proposed-fix-is-lower-confidence-.md) — slang#13086: right finding, both fixes wrong.
- [Verify 'crash on valid input' past upstream guards](../learnings/1789689508202-reviewer-flagged-crash-on-valid-input-verify-reach.md) — slang#12563: capped at depth 128.
- [Reviewer's shapes plus a non-recursive control](../learnings/1792301451882-run-a-reviewer-s-shapes-plus-a-non-recursive-contr.md) — slang#12563 false E58005 without recursion.
- ['Possibly dead branch' claims need one probe](../learnings/1792217256305-possibly-dead-branch-claims-from-static-reviewers-.md) — #13726 R2: mixed-EP probe reaches E58004.
- [Reviewer A on kimi-k3 + base-probe and comment-rationale probes](../learnings/1796753275607-reviewer-a-on-kimi-k3-base-probe-and-comment-ratio.md) — #14928: in-worktree base-probe (checkout base file + incremental rebuild, ~4 min) gives fails-before/passes-after on one checkout; probe a test comment's blanket rationale empirically.
- [A's crash repros can carry confounds; gh api hook misfires on batched GETs](../learnings/1796756631353-reviewer-verifier-notes-a-s-crash-repros-can-carry.md) — #14930: A's mutual-recursion example exited clean via a forward-decl confound; relay the corrected self-recursive repro, not A's prose.


_Catalog: [[wiki/index.md]]_
