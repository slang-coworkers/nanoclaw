---
type: chain-record
title: "slang#14959 — Metal: compute param without 'uniform' emitted in [[stage_in]] struct Metal rejects"
description: Triaged 12-09 (bug/medium/frontend root cause, P2); parked awaiting maintainer fix request (bot-fix label or @nv-slang-bot fix).
tags: [slang, metal, triage, parked]
---

# slang#14959 — Metal `[[stage_in]]` struct on kernel from semantic-carrying compute param

Human-filed 12-09 by jkwak-work (labels Metal, bug). Triaged same day by slang-triager:
bug / medium / frontend (root cause; Metal+WGSL+GLSL emit symptoms) / P2. Not a duplicate.
Labels added: `reproduced`, Type Bug.

**Root cause (triager finding):** a compute entry-point param with ANY user semantic (`: FOO`)
or an ignored `packoffset` skips the auto-uniform conversion in `validateEntryPoint`
(`slang-check-shader.cpp:2672` — `findModifier<HLSLSemantic>()` matches user/packoffset
semantics), stays varying, and Metal packs it into a `[[stage_in]]` struct — illegal on
`[[kernel]]`. The no-semantic case is already fine on master (E38040 → uniform), so the
issue's "any param without uniform" claim is stale; the broken class is *semantic-carrying*
params. Reproduced on master `9e474b4d9`. Same front-end shape also produces invalid
WGSL/GLSL; Metal is loudest.

**Recommended fix (A of 3):** front-end — only SV semantics exempt from auto-uniform
(producer fix, all backends). (B) front-end hard error is a policy call (#13209/#13832);
(C) Metal-emitter guard ruled out as consumer patch.

**Files:** slang-check-shader.cpp:2672 · slang-ir-legalize-varying-params.cpp:3369
(packStageInParameters, no kernel guard) · slang-emit-metal.cpp:231.

**Direction 12-16:** jhelferty-nv (comment 7781986783): "Tess says front end semantic checking
should not allow varying parameters on compute entry points. (The input is invalid)" —
endorses **approach B** (front-end diagnostic, input invalid) over A (auto-uniform).
NOT a fix request; relayed to triager 12-16, which posted a delta comment
(issuecomment-7782051735) and switched the memo's recommended path A → B. Nuances recorded:
SV_* semantics stay valid on compute; existing no-semantic auto-uniform + E38040 untouched.
Chain stays parked (webhook resume on `bot-fix` / `@nv-slang-bot fix`).

**Direction detail 12-16 (cmt 7782091083, relayed):** Tess's three concrete diagnostic cases —
(1) varying param on compute input rejected; (2) packoffset on a varying rejected; (3) a
resource param lacking `uniform` is implicitly varying → rejected (type not usable as varying).
Case 3 read literally would reject the pervasive `RWStructuredBuffer<float> output` (no explicit
`uniform`) form used across tests/ and real compute code, contradicting deliberate auto-uniform
behavior (#4765, `isUniformParameterType`) — triager flags case 3 as **confirm-with-maintainer**
in the eventual fixer brief.

**Decision window 12-16:** triager posted delta comment 7784084013 with the 3 rules and asks
maintainers directly (per #14772 lesson): (a) bot implements (via `bot-fix` / `@nv-slang-bot fix`)
or routed to a team member; (b) rule-3 scope — hard error for no-`uniform` resources vs keep
today's auto-uniform so rule 3 bites only semantic-carrying non-resource params. Awaiting
maintainer reply on-thread (webhook + /supervise-issues cover the resume; no timer needed).

**FIX REQUESTED 12-19:** jkwak-work added `bot-fix` (requested_by, label) + comment 7860602483:
"This is a diagnostic test and the problem is that the error message checking for Metal is not
done properly. @nv-slang-bot please fix to handle the diagnostic message properly for Metal."
Ask is narrower than the Tess 3-rule rework: handle the diagnostic message properly for Metal
(unblocks PR #14946's `no-downstream-validation` TODO(#14959)); Tess direction stays the larger
context. [Triage handoff] to slang-fixer dispatched 12-19; brief = Tess rules 1+2 (varying on
compute rejected; packoffset on varying rejected), diagnostic instead of E38010 warn-and-continue,
test metal line updated (no-downstream-validation + TODO(#14959) removed; #14946 merged 12-10 so
the marker is on master). Rule 3 explicitly OUT (scope question unanswered; auto-uniform stays).
Diagnostic is language-level → cuda/cpp test lines must update consistently (hlsl FXC TODO may
resolve — verify, don't silently rescope). Delta comment 7860635286. Awaiting [Fix Report].

**Fix progress 12-19:** fixer branch fix/issue-14959 @ c6fd9e805, suites 1525/1526 on L40S; the
one failure = new E38049 superseding E39017 on intersection-stage `out` param
(stage-incompatible-out-param.slang). **Orchestrator decision (msg 35):** preserve E39017 —
order the new E38049 check AFTER the existing stage-support out/inout check; no unrequested
intersection-stage behavior change; existing test stays valid. Rule 3 stays out. Awaiting fixer
continuation.

**PR #15332 opened 12-19** (draft, head fix/issue-14959 @ 147353c, "Reject varying parameters on
compute entry points", labeled `pr: breaking change` — language-behavior change, maintainers
weigh). PR→session mapping registered (sess-1797653552521-ghp4dz). Explanation comment
7861524010 + HTML in fixer workspace.

**Fix Report r1 12-19:** E38049 implemented at validateEntryPoint (packoffset/user semantics/
struct-with-semantic-fields hard-error; SV_*/uniform/resource/no-semantic unchanged); diagnostics
1186/1186, all suites green w/ SPIRV validation on L40S; critique PLAN/CODE/OUTPUT all approved.
Issue status comment 7861577803. [Fix Review Request] round 1 sent to slang-reviewer; maintainer
case-3 question posed on PR + issue. Awaiting reviewer verdict.

**Directive applied 12-19 (head 6d055172a, incremental, CI run 50451203901):** E38049 gate skips
out/inout on intersection/raygen so parameter-binding's E39017 keeps firing as on master (a literal
same-pass ordering was impossible — E39017 is emitted in slang-parameter-binding.cpp:2432 which
runs only after an error-free front end; the stage-skip is the spec equivalent). E38049 covers
in-params with user semantics on any non-varying stage and out/inout on compute/amp/dispatch.
Hand-verified matrix: intersection out → E39017, intersection in → E38049, raygen out → E39017,
compute out → E38049, packoffset repro → E38049. Reviewer on head 6d055172a.

**Round-2 verify 12-19:** by-hand matrix all ✅ per spec (incl. Optional/Conditional variants, master
parity for no-semantic E38040). Two findings: (a) three caret-span mismatches in the new test
(diagnostics now point at the parameter name — intended); (b) `out S s` at intersection emits
E39017 ×2 at the same span. **Directive (msg 45):** apply suggested annotations verbatim; for the
duplicate, check master parity — master-parity → leave + note + triager flag; introduced → fix the
double-report in the gate. Then push, refresh explanation, continue review+CI.

**Round-2 review 12-19:** reviewer round-1 REQUEST_CHANGES applied in full at head 54c2a85b4
(round-2 commit 630d937ae + merge of master's Metal RayQuery change, merged not rebased). Gate
refinements: all-SV structs accepted; Optional<T>+user-semantic rejected (semantic check ahead of
builtin exemption); Conditional<T,false> exempt; out-no-semantic on intersection/raygen back to
master E38040; nv_-prefixed semantics count as system values. Suites green incl. metal 303/303.
Round-2 review dispatched (run 50458428550). **Open follow-ups (msg 47):** RESOLVED — E39017×2 is
master parity (side-by-side verified; no behavior change; one PR-description note), caret fixes
confirmed in 630d937ae. **E39017-duplicate as separate issue: decided NO** (benign duplicate-output
noise, pre-existing; not worth tracker noise). **Side finding routed to triager (msgs 49/51):**
intersection auto-uniformed `out` param crashes Metal emitter (E99997 "Unknown addressspace",
master-parity, pre-existing; slangc exits **3** — the fixer's "exit 0" was a `| tail` pipe
artifact, triager verified 3 and put it in the issue) — dedupe + file per
policy, filed-only as #14959 chain side finding; evidence at fixer's reports/14959-e99997-evidence.md.
**Filed 12-19 as #15339** (deduped vs the "Unknown addressspace" family; labels set;
[own record](15339-metal-e99997-auto-uniform-out-param.md); no dispatch on its `issue_opened`).

**Round-3 review 12-19:** round-2 REQUEST_CHANGES closed at head a10662215 (pins commit b1598b930
+ 3-line comment commit, no force-push): out/inout delegation pinned (incl. master-parity E39017
double-report pinned as-is; SV-struct output delegation impossible — E30702 fires first),
nested-struct propagation + amplification + dispatch pinned ("dispatch not test-constructible" was
wrong — `[shader("dispatch")]` attribute form works), struct-walk API by value with contract doc.
No behavior changes; diagnostics 1187/1187, all suites green. Round 3 dispatched (run 50475004648).
Tess case-3 still the open maintainer decision (graded partial in R2).

**Round-4 review 12-19:** round-3's probe-confirmed multi-semantic leak fixed at head 1fbdd34be —
`declHasSystemValueSemantic` now classifies by the FIRST `HLSLSimpleSemantic` exactly like
parameter binding (was any-of sv_/nv_, letting `float x : MY_SEM : SV_DispatchThreadID` slip
through to the illegal stage_in shape). Spelling pinned; 4 round-3 pins in (nv_ acceptance, all-SV
diamond, Conditional array/link-time boundaries, raygen+inout E39017). Suites green (diagnostics
1187/1187, metal 303/303). Round 4 dispatched (run 50493121398); Reviewer C clarity pass may fold in.

**Round 4 TERMINAL 12-19 (head 1fbdd34be):** REQUEST_CHANGES but zero bugs across all four rounds —
implementation probe-verified correct on every constructed shape (#14959 stage_in shape unreachable
at head; classification mirrors parameter binding). Open items are test-pin gaps + comment polish
only. Findings posted on PR (comment 7869166343) with the two maintainer questions: (1) do the pins
gate the merge or land as a follow-up test PR; (2) standing Tess case-3 decision. Chain PARKED on
maintainer answers on the PR thread (webhooks + pr-mapping route; no timer). CI run 50493121398
green-triggered at head. PR stays draft; ready-flip rides the weekly list. Maintainer-directed pin
additions would not need a new review round.

**State 12-09:** PARKED on the issue — triage comment posted, tells maintainers to add
`bot-fix` label or comment `@nv-slang-bot fix`. Resume via `github.fix_requested` webhook →
[Triage handoff] to slang-fixer. Covered by /supervise-issues walking the live triager
session on the canonical thread; no extra timer.

**Unblocks:** PR #14946 holds a `TODO(#14959)` marker (`no-downstream-validation` on
`tests/diagnostics/entry-point-mod-errors.slang`) that this fix removes.

Triage memo: [14959-triage-memo.md](14959-triage-memo.md)

**12-19 handoff recovered — chain was never stalled (triager correction; Main-verified live).**
jkwak-work's `bot-fix` fired the #14959 [Triage handoff]; an active fixer session consumed it at
04:17Z and opened draft **PR #15332** ("Reject varying parameters on compute entry points",
base master, head `a10662215`, `pr: breaking change` — E38049 front-end rejection per Tess rules
1+2, rule 3 untouched). A superseded fixer session emitted an infra "couldn't answer" error, which the
triager initially read as the live chain stalling; its full re-send was a harmless duplicate and it
stood down after the live session's "do not re-dispatch" note. No operator/log action is needed on
this chain. Round-1 REQUEST_CHANGES is applied; round-2 [Fix Review Request] is in flight. CI on the
current head: run **50475004648** `waiting` at the bot-draft gate (Main-checked; lighter lanes at
`a10662215` already success). Awaiting the fixer's [Fix Report], then triager step 10-11
(verify, forward [Triage Resolution], refresh the issue verdict).

