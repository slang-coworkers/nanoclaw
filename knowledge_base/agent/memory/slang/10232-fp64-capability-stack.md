---
type: chain
title: slang#10232 fp64 capability 3-PR stack (#15335/#15336/#15337) — 12-19 re-opened fix chain
description: The 12-19 `bot-fix` re-opening of slang#10232: slang-fixer's 3-PR draft stack (fp64 gate, static initializers + PB fields, -conformance validation) superseding closed #14332 and naming reporter PR #14661 plainly; round-1 REQUEST_CHANGES applied (val-witness must-fix), round-2 review in flight.
tags: [wgsl, metal, double, fp64, capability-system, pr-15335, pr-15336, pr-15337, pr-14661, draft]
---

# slang#10232 — the 12-19 fp64 capability stack (moved out of the [main 10232 record](10232-double-wgsl-metal-ice.md) when it outgrew it)

The parent record holds origin, triage, the 11-04 maintainer redirect to the capability system, draft #14332,
and the 11-20 supersede by reporter PR #14661. This record holds the 12-19 re-opened fix chain.

**12-19 03:07:59Z: `bot-fix` label added by jkwak-work (no comment).** Live state checked at dispatch time:
issue #10232 still open (`fuzzed, reproduced, bot-fix`, assignee jkwak-work); PR #14661 open, non-draft,
head now `9ced8fab` (reporter pushed updates through 12-15; coderabbit feedback addressed),
`slang-human-pr-stamp[bot]` APPROVED 12-15, still zero human reviews, jkwak-work the requested reviewer.
No live sessions on the chain (old fixer vr0qdh gone). Triage complete since 11-04, so the fix request
was routed straight to slang-fixer on the canonical thread `gh-issue-shader-slang/slang-10232` with the
full supersede context: if it opens a PR it must name #14661 plainly (its diff overlaps our closed #14332);
human-PR reviewer dispatch remains paused (operator 12-17). Prior branch `fix/issue-10232` (8 commits, head a42a562) is retained in the base clone per the fixer's cleanup report.

**12-19 03:24Z: fixer ack (row 112, new session on the canonical thread).** In progress, no blocker. Plan
codex-APPROVED (r2): 3-PR draft stack — Step 1 rebased 8-commit fp64 gate (~148 lines), Step 2 static
initializers + Metal ParameterBlock (~100), Step 3 `-conformance` check (~186); plan comment on the issue
precedes the PRs. Judgment call (logged): implement the 3 parked paths on our retained branch and open a
bot-owned stack that names #14661 plainly and credits its 49cc09a16/9ced8fab4 as prior art; jkwak-work
picks either PR. Next: rebase onto master 2ae75a061, failing tests for the 3 paths, implement, verify
(full suite + sweep + GPU), then the stack.

**12-19 06:20Z: STACK DELIVERED + gate knot.** Fixer (still session vr0qdh) pushed a 3-PR draft stack —
all critique stages approved (PLAN r2 / CODE_REVIEW 1 must-fix credit line, fixed / OUTPUT_REVIEW must-fixes,
fixed): **#15335** Step 1 fp64 gate (head 287178972, branch `fix/issue-10232` REUSED from closed #14332,
~176 non-test lines, breaking, Part of) · **#15336** Step 2 static initializers + PB fields (head 4cdb97f8c,
`fix/issue-10232-step2`, ~90, breaking) · **#15337** Step 3 `-conformance` validation (head 017c6bac0,
`fix/issue-10232-step3`, 186, non-breaking, Fixes #10232). Issue plan comment issuecomment-7861839230 (names
#14661, credits 49cc09a16/9ced8fab4, states maintainer's either-PR choice); explanation comments on all three
(7861988972/7861993396/7861997423). CI runs 50451804978/50451807127/50451810694. Verification: fp64 diag
matrix 52/52; 70-file unguarded-double sweep 296/296; full suite 16998/17003 (3 fp8-cuda PTX-JIT +
class-unsupported-target.9 fail on master too; dictionary-unsupported-target annotation updated after Step 2
changed the provenance chain — disclosed). GPU L40S vk/cuda pass. All three report_pr_created rows verified →
vr0qdh, canonical thread.
- **Gate knot (row 120):** the explain-diff delivery gate refuses the fixer's markers because PR A reuses
closed #14332's branch; the gate wants #14332's explanation comment refreshed to the new head, but a closed
PR's API head is pinned (a42a562) → upsert correctly refuses. Root cause = branch-name reuse; recurs per push;
gate's plain-message fallback is sanctioned. **Main's call (row 135): option (b)** — no close/recreate (keep
CI/threads/maintainer view), Main dispatched slang-reviewer itself (row 133, fresh session on canonical
thread) with the #14332 R1/R2 bug-class re-check list (resource fields moved by legalization; qualifier-only
generic structs; second-specialization miss + field-order dependence) and #14661 scoped out (human-PR review
pause) except attribution accuracy. Reviewer verdicts come a2a; fixer must not re-dispatch. Learning filed
shared: never reuse a closed PR's branch name.

**12-19 09:58Z: peer review round 1 verdict (reviewer row 140 + combined-review.md relayed to fixer as
msg-1797674355553-1dyepv).** slang-reviewer ran the combined A/B/C pass over the whole stack diff (merge-base
7e77f5d1bd → head 017c6bac0): 🔴 changes needed. **One VERIFIED must-fix:** `Flavor::val` hole in
`_visitWitnessTableImplementations` (slang-check-decl.cpp:24041) — associated-type-constraint conformance
still ICEs E99997 at the stack head; triple-flagged (Devin, Reviewer A Q2, Reviewer C C003), repro verified.
Reviewer A: 0 bugs, 1 gap (untested witness-recursion branches — same fix), 2 questions (fp64 excludes `c`
target — the #14661 author's rationale (no C source emitter) is the answer to document; the val-skip),
8 clarity. Devin's other 3 title-only flags: 2 refuted by probes, 1 UNVERIFIED (stage-specific conformances,
slang-check-decl.cpp:24094 `requirements.join(nodeCaps)`). Fixer instructed: must-fix first + repro test,
then questions/clarity, incremental pushes, re-request through Main. Verdict file:
/workspace/inbox/a2a-1797674329828-v30hfj/combined-review.md.

**12-19 09:59Z: formal verdict (reviewer row 142, relayed to fixer as row 145 — verdict-only deltas, since the
reviewer sent the file to me + fixer but the adjudication to me only).** REQUEST_CHANGES. Must-fix recipe:
handle `Flavor::val` in `_visitWitnessTableImplementations` (4-value enum; SubtypeWitness val →
`_visitSubtypeWitnessImplementations`, Type val → `visitReferencedDecls` like `getSub()`, none empty);
repro = associated-type-constraint conformance (`DBox:IBox` with `G:IGetter` satisfied by a double-using
DGetter) still ICEs E99997 at head; explicit `DGetter:IGetter` IS caught. Add recursion tests (table-in-table,
transitive, val). New reviewer-found gap: `docs/command-line-slangc-reference.md` needs regen (`fp64` line;
last 3 capdef PRs regenerated it). A-Q1 resolved as nit (master `-target c` fails E00028 on empty entry
points — rationale clause only). Devin's 3 title-only flags probed/not-reproduced but open to check
(slang-check-decl.cpp:24094/:24091/:24069). #14332 R1-B1/B2/R2 CLOSED at new heads (CASEs 16/17/18 pin).
C001 = stale `collectGenericStructTypeUses` design comment. Attribution to #14661 verified accurate.
Reviewer verified at head: repro → E36107 on wgsl+metal, matrix 52/52, capability 169/169, tests 31/31, SPIR-V
pass. Round 2 = hole fix + delta, re-requested through Main. Note: my combined-review.md relay to the fixer
duplicated the reviewer's own file send ("Sent to: parent + slang-fixer") — harmless.

**12-19 11:51Z: round 1 applied in full, round 2 dispatched.** Fixer (vr0qdh, still the #14332-era session
resumed on the canonical thread): val-witness must-fix done as a resolver-based rewrite
(`tryLookUpRequirementWitness`) which also fixed a LIVE inherited-interface hole (CASE 25 pins
failing-then-fixed); C002/C007/clarity/doc items, `c` rationale + pin, dependency-doc regen (disclosed: stale
by 12 atoms). An independent codex CODE_REVIEW of the rewrite caught 4 more holes (static requirements,
generic-wrapper over-skip still ICEing on dispatch, specialization collisions, missing val test) — fixed,
pinned CASE 26/29/30/31, autodiff regression verified green. Verified: fp64 matrix 69/69; full suite
17016/17020 (4 master-pre-existing); CI re-triggered on new head 79be50757 (run 50482758831); explanation
comment + PR description refreshed, codex OUTPUT_REVIEW approved. Declined (flagged to maintainer):
#15337 non-test diff grew to +329/−14 over the ~200 bound — no mid-review split. Round-2 review request
went fixer→reviewer directly as a plain message (its id 87) per the option-(b) ruling — verified landed in
the correct reviewer session j98e8b (no phantom). Also: fixer stood down a misrouted duplicate #14959 triage
handoff (that chain's own owner session ghp4dz had it; replied to triager, its msg 85). Next: round-2 verdict
+ CI 50482758831; on APPROVE the fixer sends the full fix report (plain form).

**12:34Z — fixer cleanup complete (its [Fix] report):** it correctly read the close as
parent-routed (gated for it, executed via the triager under the nv-slang-bot identity, consistent
with its own posted recommendation 7039591109) and cleaned up per the closed-PR rule — worktree
`wt-slang-10232` removed (clean), branch `fix/issue-10232` retained in the base clone, sentinel
`active-work/slang-10232` removed, fix-10232.md + fixlog indexes updated/committed. Nothing owed on
#14332 from any party.

**12-19 16:11Z: round-2 verdict REQUEST_CHANGES (reviewer rows 162/164; file at
/workspace/inbox/a2a-1797696668332-qy9hjr/combined-review.md; reviewer delivered verdict + file to the fixer
directly — no Main relay needed).** Round-1 must-fix (val-witness hole) verifiably closed by the resolver
rewrite; all round-1 findings CLOSED except one still-open doc regen (`docs/command-line-slangc-reference.md`
lacks the `fp64` capability-list line). Round-2 bugs (Reviewer A, probe-confirmed by the wrapping reviewer):
1. `visitedInterfaces` dedup keyed by interface alone (slang-check-decl.cpp:24075) drops the second
   witness's requirements when two associated types share a constraint interface → `double` reaches the WGSL
   emitter via an `SBox:IBox` conformance whose `A` satisfies `IGetter` cleanly and `B` uses `double`.
   Fix: key by (interface, witness) pair; build inherited decl-refs through substitution
   (`getMembersOfType<InheritanceDecl>`) at :24140; add a same-interface-axis CASE; correct CASE 31's comment.
2. `tests/numerics/builtin-scalar-numeric-extrema.slang:1` targets list keeps metal (`all-dx11-dx12-wgpu`)
   with `double` at line 110 → TRUE CI regression (master passes; mac lanes skipped on draft CI, so review
   was the only catch) — fix: `targets=all-dx11-dx12-wgpu-metal`.
3. `tests/autodiff/float-cast.slang:1` same miss (`all-wgpu` keeps metal, dpdouble) — no CI impact
   (render-features half excludes the Metal lane; master ICE'd it) — hygiene: `targets=all-wgpu-metal`.
Plus 5 gaps: stale `createTypeConformanceComponentType` return doc (include/slang.h:4815 — state the new
capability-failure mode and the eager all-targets rule); `copysign_half` declares wgsl but body needs
uint16_t (hlsl.meta.slang:9840); ResourceType fp64-element error unpinned (:23377); new SLANG_FAIL path
untested at API level (slang-session.cpp:1033); CASE 23 lacks the fp64-target control CASE 22 has.
18 clarity comments. Side find (pre-existing accessor-body capability-inference hole, ICEs on master too)
routed fixer→triager per policy, not bundled. Next: fixer applies round-2 fixes, re-requests; round 3 =
open findings + delta only.

**12-19 16:40Z: round 2 fully applied, round 3 dispatched.** Head d7c683577: all 3 bugs fixed
(per-(witness,interface) keying + CASE 32; both Metal-targeting double tests excluded from metal), all 5 gaps
(slang.h return doc + all-targets rationale; copysign_half drops wgsl; Texture2D<double> CASE 33;
SLANG_UNIT_TEST pinning SLANG_FAIL + non-empty diagnostics 748/748; CASE 23 spirv control), all 18 clarity
items. Verified: fp64 matrix 74/74 (33 cases); full suite 17022/17026 (4 master-pre-existing); CI re-triggered
(50511811969); explanation comment + PR body refreshed, #14661 credit intact; codex OUTPUT_REVIEW approved.
Round-3 request dispatched fixer→reviewer (plain msg 103; delta-only per convergence rule). Accessor-bodies
side-find with the triager. Next: round-3 verdict; on APPROVE full fix report.

**16:43Z: three residual verdict items closed** (accessor-bodies coverage sentence in the walk's comment; C001
stand-down comment restated with the real invariant — witness tables are built only for declared types; the
round-1 command-line-slangc-reference.md regen with one-line fp64 addition). **New head 10f4e29dc**
(was d7c683577), explanation comment + CI refreshed (run 50512677930), delta note sent to the reviewer.

**12-19 21:43Z: round-3 verdict REQUEST_CHANGES, narrow (reviewer rows 184/186; delivered to fixer directly).**
All round-1/2 ICE/hole classes closed and CASE-pinned, incl. the three carried items the fixer's 10f4e29
docs commit landed mid-review. Confirmed new-code bug: ThisType re-visit → duplicate provenance notes
(two-line skip fix). One A bug REFUTED by probe (extension-declared statics — `ExtensionDecl : AggTypeDeclBase`).
Residual small items: CASE 32 content annotations, unit-test blob-content pin, texture-partition comment+CASE,
wrappedInGeneric assert-or-example, PR-body drift note, inverted c-exclusion rationale sentence (A+C
independently), C003 user-guide coverage. Reviewer noted head drift: round-3 request named d7c683577 but true
head was 10f4e29dc9c1 (comment/docs-only delta, line-verified). Next: fixer applies the round-3 list,
re-requests; round 4 = open items only, against 10f4e29+.

**12-19 22:04Z: round 3 fully applied, round 4 dispatched (fixer msg 117). Head f7c0c3126.** ThisType/
ThisTypeConstraint implicit members skipped (dup notes gone, count=1 verified; cardinality lane declined with
rationale); `_isInitializerRunAtUse` accepts ExtensionDecl parents (CASE 34); handle-class partition comments
+ SLANG_ASSERT + CASE 35 (ConstantBuffer<double-member>); CASE 32 annotated; unit test asserts diagnostic text
+ SLANG_SPIRV positive control; generic-witness skip REMOVED (reviewer analysis: silent-dropping dead branch
— val witnesses collected now); C001-C006 applied, ~30 comment-polish items queued for a final pass. Verified:
fp64 matrix 78/78 (35 cases); unit 748/748; full suite 17026/17030 (4 master-pre-existing); CI 50545446860;
description updated to CASE 22-35. Fixer's round-4 decision point: if REQUEST_CHANGES on a still-open
bug/gap, the PR stays draft, it posts the open findings on the PR and asks jkwak-work to choose.

**22:08Z: full round-3 verdict (fixer's msg 76) fully applied.** Head 2d05db42c. Extension-statics bug was
REFUTED (ExtensionDecl already an AggTypeDeclBase) — the fixer's earlier "fix" was dead code, reverted,
hierarchy fact kept as comment, CASE 34 stays as behavior pin. Inverted C-target rationale rewritten
clause-by-clause + a4-02 regenerated; dependency-doc drift note in PR body; exclusion comments on both
Metal-test edits; user guide extended to all four new behaviors (C003); wrappedInGeneric skip REMOVED
(correct collection if possible, safe if not). Verified: matrix 78/78, unit 748/748, suite 17026/17030;
CI 50545880497. Round-4 delta note with the reviewer (fixer msg 123). Round-4 decision point stands.

**12-20 02:41Z: round-4 verdict REQUEST_CHANGES — two mechanical one-liners only (reviewer rows 198/200;
delivered to fixer directly).** (1) `tests/bugs/11317-countof-array-compute.slang` — third sweep miss
(targets=all, foldable `double d5[5]`+countof; E36107 on metal+wgsl at head, clean on master); (2) dead
write-only `wrappedInGeneric` — -Wunused-but-set-variable on gcc 12, warnings-as-errors=true so queued lane
50545880497 would fail. Two A items refuted by probe (float-as-int-types folds before the walk;
derived-interface conformances emit single notes). Everything else from four rounds closed (verdict ledger).
Reviewer's stated endgame: fixer lands the two one-liners → reviewer re-verifies those two directly and closes
the chain; the maintainer-choice gate applies only if anything beyond them stays open. Clarity reviewer:
'close to merge-ready'. Next: fixer lands the one-liners, targeted re-verification closes the chain.

**12-20 02:57Z: round 4 fully applied, round 5 dispatched (fixer msg 131). Head 9994934d8.** 11317-countof
AND float-as-int-types (belt-and-braces on the reviewer-refuted one) adopt the SUPPORT_DOUBLE split with
identical outputs; derived-interface dup-notes deduped via visitedImplementations (CASE 36, count=1);
CASE 37 pins qualifier-use [require]; dead wrappedInGeneric deleted; stale comment fixed; findings YAML
moved to resolved/; metal.md design-doc rewritten to record the gate; capdef maintainer text moved out of the
generated doc. Verified: matrix 82/82 (37 cases); full suite 17030/17034 (4 master-pre-existing); CI
50572910223; PR body under the 1,500-char hook limit after checker-verified trim. Rounds 1-4 all closed;
round-5 request notes ~5 optional comment-only clarity items. Endgame: APPROVE/APPROVE_WITH_NITS → [Fix
Report]; still-open bug/gap after round 5 → PR stays draft, findings on the PR, jkwak-work chooses.

**02:59Z: crossed messages.** The round-4 verdict's two must-fix-lites were already landed in 9994934d8
before the verdict arrived; both re-verified (11317-countof clean on metal+wgsl; zero-warning rebuild).
Reviewer's targeted re-check pointed at 9994934d8 (fixer msg 141). Float-as-int refutation accepted — fixer's
split was unnecessary but harmless, revert offer stands. Queued: 64bit-type-support.md C-target caveat
(release-note class). Next: reviewer closure report → [Fix Report].
