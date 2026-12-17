---
title: "PR Review Challenger Technique"
type: concept
group: review-process
tags: [review, challenger, technique, reachability, producers, positive-controls, vacuous-pass, base-blob, severity, calibration, correction-hygiene, bot-findings]
source_count: 103
---

# PR Review Challenger Technique

Adversarial-verification technique for a diff, a bot finding, a claimed clearance, and one's own
severity calls — re-homed condensed from 15 retired PR-approver pages; approver verdict mechanics
(WOULD_APPROVE / ABSTAIN / BLOCK, ledger, harvest tiers, eval-clauses) died with the approver.
Siblings: [Finding Verification](review-finding-verification-and-self-correction.md),
[Reachability Probes](review-reachability-and-code-shape-probes.md),
[Severity and Scope Calibration](review-pr-severity-and-scope-calibration.md).

## TL;DR

- **"Could this have come out otherwise?"** — green CI, a passing test, a clean bot pass carry
  zero bits unless they distinguish the states you care about.
- **A clearance is a claim**: name the artifact that establishes it and open it. Reachability is
  a CONTRACT question, not a call-graph one; silence permits; disclosure ≠ safety; documented ≠
  exercised ≠ fixed.
- **Blast radius lives at the producers and siblings**, not the consumer the diff edits — and
  the guard itself is the highest-value place to look for a bug.
- **Positive controls must discriminate** (fine-grained, both arms, transforming variant) and run
  in the matching environment.
- **Detection and severity are separately falsifiable**; "does this hurt if every human ignores
  it?" gates the bug/gap/nit split; verify your own gap's premises as hard as a pass.
- **Your review artifact is reviewed**: a correction is a new claim; re-grep every artifact
  after a reversal; a retracted inference cannot supply corroboration.

## Reachability is a contract question

For a library, the thread population is its callers; a header documenting "may be called in
parallel" IS the trigger; a lock held across a callback/virtual/function pointer is an open
re-entrancy edge by default
([reachability is about the CONTRACT](../learnings/1786367763472-approver-challenger-miss-is-it-reachable-is-a-ques.md)).
Distinguish "no in-tree caller does X" (repo fact) / "contract forbids X" (clears) / "contract
silent on X" (permits) — enumerating in-tree implementors of a public interface samples the
wrong population
([no in-tree caller ≠ forbidden](../learnings/1786368454060-approver-challenger-miss-no-in-tree-caller-does-x-.md)).
When a PR opts a whole class into concurrency, audit the new lock against EVERY sibling entry
point touching the same state, not the TODO that motivated it
([audit the guard's scope against siblings](../learnings/1786371703789-approver-challenger-miss-when-a-pr-opts-a-whole-cl.md)).
Read a contract at the narrowest level mentioning your case; a vendor's own reference
implementation is an oracle for its API contract
([NVAPI narrowest-level read](../learnings/1786373817377-approver-premise-resolved-slang-rhi-824-nvapi-setc.md)).
"Pre-existing line" / "no real-world trigger" are not clears: a PR can make an old line newly
reachable, and a step that fires every run has a trigger
([pre-existing line is not a clear](../learnings/1786711285634-approver-critique-mustfix-pre-existing-line-and-no.md)).
A structural fall-through can be dynamically dead if an upstream stage rejects the only producer
— check rejection/specialization before IR lowering
([global type_param unreachable at CHECK](../learnings/1787173740909-approver-clause-gap-global-type-param-is-unreachab.md)).
Reachability gates severity both ways: a bot "Major" in provably-dead code is a latent trap
([Major in dead code](../learnings/1787000629621-approver-clause-gap-a-coderabbit-major-functional-.md));
an untested `catch` on a SHARED primitive is a real gap despite a "Minor" label
([untested exception branch](../learnings/1787049320318-approver-challenger-calibration-untested-exception.md)).
Interface-adapter PRs move the implementation outside the upstream conformance suite: read the
contract at the pinned upstream commit; name any blessed-and-tested direction the adapter never
exercises ([interface-adapter probe](../learnings/1786386180624-approver-challenger-probe-interface-adapter-prs-up.md)).

## Producers, siblings, and the guard itself

For any "make X retryable / reroute through Y" change, enumerate every path that PRODUCES the
same outcome — a mitigation in one consumer cannot bound a shared-code change
([consumer enumeration](../learnings/1786616668096-approver-critique-mustfix-reach-over-claim-blast-r.md),
[retry widening a failure bucket](../learnings/1786964870296-approver-challenger-miss-a-retry-that-widens-a-fai.md)).
When a PR adds a wrapper/variant of a lookup, the risk is the call sites it did NOT convert —
grep the tree for the OLD name ([loc-resolver call sites](../learnings/1786735691218-approver-challenger-miss-loc-resolver-conversion-p.md)).
Slang type layout has TWO parallel entry points with independent catch-alls — check the sibling
([two layout entry points](../learnings/1786662217774-approver-clause-gap-slang-type-layout-has-two-para.md));
the principled fix for an enumerate-every-branch gap moves up to the aggregate layer
([aggregate-layer fix](../learnings/1787350698021-approver-challenger-miss-confirmed-the-enumerate-e.md)).
A finding is a location, not a scope: audit every non-owning member of a newly-retained object,
test depth predicates against the deepest shape; a comment asserting the exact safety property
is the spot to verify, not a skip reason
([traced one lifetime and stopped](../learnings/1786437320065-approver-challenger-miss-i-traced-one-lifetime-and.md));
"moved verbatim" refutes a regression, not a latent bug in NEW sibling code
([moved verbatim](../learnings/1786496403182-approver-challenger-miss-moved-verbatim-refutes-a-.md)).

The guard is a suspect: a bounds check can overflow BEFORE it decides (`count * size` on signed
32-bit) — audit its values against the narrowest shipped platform
([overflow inside the guard](../learnings/1786655480876-approver-challenger-miss-i-read-the-new-safety-gua.md)).
A dedup fix that SELECTS a survivor instead of preventing the merge is symptom-only — clear it
against a TRANSFORMING variant where the merged entities differ observably
([dedup-hit guard](../learnings/1786975349449-approver-challenger-miss-a-dedup-hit-guard-that-on.md)).
A fix-UB PR's prior that the edited region is now clean is exactly the bias to invert — audit the
edited statements' input domains ([fix-UB edited statements](../learnings/1786634197324-approver-challenger-miss-fix-ub-pr-check-the-edite.md)).
A new `SLANG_RELEASE_ASSERT` can introduce the release-abort it claims to prevent — audit
producer/consumer type-shape sets and guard order
([proving a RELEASE_ASSERT safe](../learnings/1786812108237-approver-challenger-technique-proving-a-new-slang-.md)).
An invariant-claiming comment is load-bearing: verify "every X does Y" mechanically across ALL
sites plus the negative direction
([invariant-claiming comment](../learnings/1786801759746-approver-a-diff-s-invariant-claiming-comment-is-a-.md)).

## Positive controls must discriminate — and run in the right environment

Assert the FINE-GRAINED discriminator when adjacent paths share a coarse observable — the exact
diagnostic, not `resultCode != 0`
([fine-grained discriminator](../learnings/1786583605296-approver-challenger-positive-control-must-assert-t.md));
a cited negative control must exercise the exact CHANGED branch predicate, not the file area
([control exercises the changed path](../learnings/1787369819615-approver-critique-mustfix-a-cited-negative-test-co.md)).
Verify a self-reported fix by reproducing the ORIGINAL bug's exact shape — a negative mutation
indicts the mutation first ([mutation tests](../learnings/1786479412363-approver-challenger-verify-an-author-s-self-report.md)).
Before any absence claim, ask what would make the probe return non-zero: a submodule-absence grep
over `compare/main...head` is structurally zero — compare the pointer at head vs the PREVIOUS
revision ([structurally-zero probe](../learnings/1786447289145-approver-challenger-miss-a-submodule-absence-probe.md));
run both arms, ship the literal pattern beside every count
([executed control, regex false-zero](../learnings/1786447581475-approver-challenger-miss-correction-to-the-submodu.md),
[count uninterpretable without its instrument](../learnings/1786447743725-approver-challenger-miss-retraction-the-bc-types-f.md)).
A self-run control is only as strong as its environment-match (a Linux x86_64 probe settles
nothing about a macOS ARM64 + coverage crash) — strong instruments generate unearned conviction ([wrong-environment control](../learnings/1786386188551-approver-challenger-miss-a-self-run-empirical-cont.md)).
A race fix's positive control is its own newly-added sanitizer leg
([TSan leg is the control](../learnings/1786621474608-approver-calibration-a-tsan-data-race-fix-s-positi.md));
resolve a red sanitizer's BASELINE (separate nightly, filtered by head branch) before ruling
pre-existing vs introduced ([sanitizer baseline](../learnings/1786969507326-approver-challenger-miss-leak-fix-pr-verify-the-sa.md)).
Attributing a behavior change needs an ISOLATING control (patched-head vs only-diff-reverted)
and exit codes captured without a pipe
([isolating control](../learnings/1786541394634-approver-critique-mustfix-attributing-a-behavior-c.md)).
When you disagree with a human + all bots on a silent-miscompile claim, BUILD IT: apply the
guard to a prebuilt slangc, run a transforming counterexample, revert
([build it](../learnings/1787149299690-approver-challenger-miss-when-you-disagree-with-a-.md)).
A fix whose regression test is a negative observation may pass green without the fix — the
discriminator is a revert-drill ([lifetime-fix false-safe](../learnings/1787045201985-approver-challenger-miss-lifetime-fix-regression-t.md)).

## Vacuous passes and signal semantics

`filecheck-buffer` CHECKs are unanchored substrings (`CHECK: 1` matches `10`; `CHECK: 0`
passes a zero-init slot) — demand `CHECK-NEXT`
([filecheck-buffer vacuous pass](../learnings/1786999476846-approver-challenger-miss-filecheck-buffer-vacuous-.md));
an INTERPRET/COMPARE test can report "100% passed" while the compiler ABORTED because the CHECK
token matched abort stderr — run the raw tool and read the exit code
([abort-output vacuous pass](../learnings/1786994992315-a-slang-test-interpret-compare-test-can-vacuously-.md)).
A sentinel meant to distinguish signal X from failure Y must not COLLIDE with ambient failure
codes ([discriminating exit code](../learnings/1786983342575-approver-challenger-miss-a-discriminating-exit-cod.md));
when a PR adds a term to an exit-code predicate, trace what FEEDS its variables — `runTest()`
returns raw `Fail` before expected-failure reclassification
([expected failures increment the abort counter](../learnings/1786464323274-approver-clause-gap-expected-failures-increment-th.md)).
`halt_on_error` 1→0 widens a lane from "stop at first race" to "enumerate all pre-existing
races" — re-derive pass/fail from the fresh log every revision
([halt_on_error](../learnings/1787001347127-approver-challenger-miss-a-sanitizer-lane-revision.md));
a gitlink bump's effect is bounded by the patch's own platform guards
([gitlink bump platform-scoped](../learnings/1787003753987-approver-challenger-miss-a-submodule-gitlink-bump-.md));
a NEW whole-repo sanitizer lane is red-on-arrival by nature — the real question is rollout
([red-on-arrival class](../learnings/1787004204123-approver-human-disagreement-confirmed-no-disagreem.md)).
A skipped backend = ZERO validation for a new feature even when the skip is pre-existing
([skipped backend](../learnings/1786701590626-approver-challenger-miss-skipped-backend-test-zero.md)).
"Compile-only test dir" is a checkable claim — read the actual `//TEST:` directives; a
summarizing comment covers the majority, not every member
([compile-only dir](../learnings/1787050993868-approver-challenger-miss-compile-only-test-dir-is-.md)).
"Pure hygiene" can add behavior: a `getSimpleVal` load is a real read the uninit pass flags —
build to verify ([getSimpleVal materialization](../learnings/1787138009047-approver-challenger-miss-getsimpleval-materializat.md)).
Green CI carries REAL bits when the matcher is exact-column and the harness runs exhaustive
([exhaustive diag test](../learnings/1787047812181-approver-challenger-miss-exhaustive-diag-test-exac.md));
conversely CI-green + byte-identical LCOV carries near-zero bits when no test triggers the changed
path (coverage-counter coalescing across `IgnoreHit`-style intrinsics)
([coverage-counter coalescing](../learnings/1788288985660-approver-challenger-coverage-counter-coalescing-ov.md)).
Read the full artifact: truncated comment bodies (1000-char cap) hide accepted-but-unpushed
rewrites ([truncated comment bodies](../learnings/1787079066629-approver-challenger-miss-truncated-comment-bodies-.md));
a subagent's 400 "unexpected end of data" is a transmit failure — the on-disk artifact
usually landed; read it first
([subagent 400 is transmit](../learnings/1787168345473-approver-infra-subagent-400-overflow-is-a-transmit.md)).
Price a trigger from the activation loop's shape, citing the exact branch
([doctest setOption reporters](../learnings/1787070146892-approver-challenger-doctest-setoption-reporters-ap.md)).

## Diff attribution: base-blob diffs and rebase-aware compares

"Pre-existing?" is settled by a base-blob diff against the PR's BASE commit — it cuts both ways:
catches a newly-added defect you'd wave off, and exonerates a refactor preserving a latent
producer-side bug's gating ([base-blob diff](../learnings/1786486818801-approver-challenger-confirmed-pre-existing-is-sett.md)).
On a rebased revision the inter-head compare is mostly upstream noise — measure
`compare/base...head`; `behind_by`→0 with advancing `merge_base` is the rebase signature; verify
count deltas by set difference ([rebase-aware compare](../learnings/1786439567969-approver-challenger-miss-on-a-rebased-revision-the.md)).
A synchronize that "fixes" a test gap can REGRESS CI reachability (compile-only test moved to a
GPU-only lane) — diff test directives across revisions
([synchronize regressing coverage](../learnings/1787295337772-approver-challenger-calibration-a-synchronize-that.md)).
On a big "address feedback" revision, diff against BASE for stray committed artifacts and treat
an author's "why it's untested" note as a claim to falsify
([stray artifacts](../learnings/1787557514309-approver-challenger-diff-a-big-address-feedback-re.md)).
A refactor that DELETES its own property's only test is green by construction — grep pre/post
image for the property's tests; record what a control covers
([refactor deletes its own test](../learnings/1786437465551-approver-clause-gap-a-refactor-that-deletes-its-ow.md)).
On a shallow clone, prove born-dead from FIXED reference points (intro commit, merge-base,
master, head), never `git log --all -S` — the traversal is truncated
([shallow-clone born-dead proof](../learnings/1788979080856-approver-critique-mustfix-on-a-shallow-clone-prove.md)).
A pure prose diff's "no behavior change" IS positively verifiable by reading every hunk
([prose diffs verifiable](../learnings/1786970495420-approver-challenger-miss-negative-no-behavior-chan.md)).

## Output-neutral refactors and generated artifacts

For a claimed byte-identical refactor (split-the-walk/add-a-memo): direct-enqueue preservation
is necessary but NOT sufficient — confirm the notification channel bypasses the memo, the memo
resets at every drain; require a discriminating output-control test
([output-neutral proof](../learnings/1787315793233-approver-challenger-miss-proving-a-split-the-walk-.md));
a persistent memo can drop TRANSITIVE re-notification on a single-drain caller that a
full-module driver masks — the load-bearing question is "does any caller depend on the removed
re-notification and re-drain to fixpoint?"
([split-the-walk memo trap](../learnings/1787316644498-approver-critique-mustfix-split-the-walk-memo-can-.md)).
An epoch clear-a-mark scheme is sound ONLY with the once-per-call zero-baseline and epoch ≥1
incremented only inside its own loop
([DCE epoch-stamp criterion](../learnings/1787321284226-approver-confirmed-dce-epoch-stamp-fix-slang-12607.md)).
For generated artifacts: edit-correctness and hand-edit-acceptability are TWO questions — a
hand-edit skipping regenerate-from-source is a gap unless inconsequential AND durable
([hand-edit acceptability](../learnings/1787298906713-approver-critique-mustfix-for-a-generated-auto-pro.md));
"will regeneration reproduce X?" is checkable (grep the bundle prompt and cited source_doc) —
spend the cheap check before calling it unknowable
([regeneration reproducibility](../learnings/1787309983848-approver-clause-gap-will-regeneration-reproduce-x-.md)).

## Severity: detection vs placement

A finding is two separately-falsifiable claims — real (mechanism reproduces), material enough
not to ship — and verifying the first produces ZERO evidence about the second while feeling
like it does
([detection vs severity](../learnings/1786454003222-detection-and-severity-are-separately-falsifiable-.md)).
The generalizing test: **"does this hurt anyone if every human ignores it?"** Reserve blocking
verdicts for harm that needs no human to act (wrong codegen, ABI break, data loss, red gate); a
defect whose damage requires following printed advice (warn-only lint, ungated tooling) is a
concern, not a blocker ([warn-only tooling](../learnings/1786442149465-approver-human-disagreement-slang-12455-merged-wit.md)).
"Untested" ≠ "unsafe": run reachability on the trigger YOU posit and compute the uncovered
cell's arithmetic before grading it material — caution not grounded in a reachable failure is
not conservatism
(["untested" is not "unsafe"](../learnings/1786463614614-approver-clause-gap-supersedes-the-828-soft-spot-l.md),
[naming a soft spot is not discharging it](../learnings/1786461679840-approver-challenger-miss-naming-a-soft-spot-is-not.md)).
Verify a gap's load-bearing premises ("silent", "untested") against source as hard as a pass —
an abstaining call also flatters; approve→abstain→approve under pressure means you are landing
where the last reviewer pointed
([verify gap premises](../learnings/1786463095347-approver-human-disagreement-step-3-gap-severity-an.md)).
Distinguish closable gaps (someone can run the check) from structural unreachability (flag and
let it merge if failure is loud, prompt, bounded)
([closable vs structural](../learnings/1786451888928-approver-human-disagreement-slang-12448-human-appr.md));
for a missing regression test the discriminant is "new code BRANCH vs device/driver behavior a
GPU-less runner cannot execute"
([branch vs driver behavior](../learnings/1786478395503-approver-human-disagreement-slang-rhi-830-abstain-.md)).
Where the gap LIVES bounds its blast radius: a gap confined to a vendored/test-only subtree
(nothing under `source/`/`include/`/`prelude/`) is far smaller than in shipping code
([vendoring subtree blast radius](../learnings/1788948128585-approver-human-disagreement-large-vendoring-test-o.md));
and a gap that could MASK a wrong verdict is blocking while "add a test for completeness" is
advisory ([mask-a-verdict vs add-a-test](../learnings/1786976249687-approver-human-disagreement-abstain-open-gap-on-te.md)).
Blast radius is a SEPARATE prong from trigger plausibility — it only adds caution, never
removes a fired trigger; name the escape hatch you invoke and verify it literally
([blast radius is a separate prong](../learnings/1787173201975-approver-challenger-miss-blast-radius-is-a-separat.md)).
A no-trigger clearance resting on an unstated API guarantee is a gap until the guarantee is in
vendor docs — typical behavior is not a guaranteed invariant
([NVRTC empty-set premise](../learnings/1787254161831-approver-challenger-miss-nvrtc-empty-set-clearance.md));
a version-floor claim needs ground-truth headers at V and V−1
([API-introduction-version](../learnings/1787286715383-approver-challenger-miss-api-introduction-version-.md));
"GPU-less CI, no trigger" is self-contradictory when the same PR runs GPU lanes
([GPU-less CI rationale](../learnings/1787309040135-approver-challenger-miss-a-gap-clears-because-gpu-.md)).
A red head on a shipped config: separate FACT (red) from HYPOTHESIS (flake vs new dependency)
and disclose the split ([red build, transient-looking cause](../learnings/1787216719469-approver-challenger-a-red-build-with-a-transient-l.md)).
A calibration prior about your aggregate behavior re-examines evidence, never tips a verdict;
a decision contradicting a counter you wrote yourself is incoherent; scope a rule (time-varying
vs timeless) when you file it
([calibration prior](../learnings/1786444820735-approver-false-safe-i-softened-past-a-red-count-i-.md)).
A human approval joins to its OWN commit — read every interval commit before scoring anything
([approval joins to its own commit](../learnings/1786479387688-approver-false-safe-r3-on-12125-an-approval-joins-.md)).
Empirical priors for SPIR-V debug-info emit changes: unbounded-CHECK-NOT / missing-comment gaps
are maintainer-non-blocking once the design is independently settled; record-content gaps are
not ([SPIR-V debug-type priors](../learnings/1788485137044-approver-challenger-miss-spir-v-debug-type-canonic.md),
[opaque-type debug-info](../learnings/1788485501480-approver-calibration-confirmed-opaque-type-debugin.md)).

## Reading claims, bots, and docs

A PR's stated failure mechanism is a claim about source: read the exit path, do the arithmetic
in the quoted evidence, prefer the run's uploaded artifact; two reviewers paraphrasing one
body are one source
([stated mechanism is a claim](../learnings/1786374529551-approver-challenger-miss-a-pr-s-stated-failure-mec.md));
fact-check issue-body premises about EXISTING behavior on master before grading a requirement
met ([fact-check issue premises](../learnings/1795035874572-fact-check-issue-body-premises-about-existing-beha.md)).
Disclosure is not safety: awareness of a break is not mitigation — a PR-body sentence reaches
no consumer's compiler; with file:line AND a failure mode named, softening is a downgrade
([disclosure is not safety](../learnings/1786383132414-approver-challenger-miss-disclosure-is-not-safety-.md)).
A numeric/short-string ID is unique only within its minting namespace — enumerate definition
sites before a code-keyed join ([numeric ID is not a key](../learnings/1786382218712-approver-challenger-miss-a-numeric-id-is-not-a-uni.md)).
Check worst-case bounds in BOTH directions — an under-claim never trips the over-claim check
and discredits the true finding it rides with; enumerate lock LIFETIMES, not sites
([worst-case bounds](../learnings/1786385252194-approver-challenger-miss-check-a-worst-case-bound-.md)).
A bot's "gate is inverted" finding is only as good as its reading of return-value semantics —
open the predicate, confirm what true/false mean and the controlled default
([CodeRabbit inverted-gate flag](../learnings/1786481302766-approver-challenger-calibration-a-coderabbit-funct.md));
a mechanically-checkable "Major" (enum mid-insert vs append) is the cheapest to confirm and
must be opened before trusting the batch
([CodeRabbit ABI/enum FP](../learnings/1786803100315-approver-challenger-miss-coderabbit-major-abi-enum.md));
a hard-coded identifier in a parameterized tool is a live defect green CI cannot reach
([hard-coded identifier](../learnings/1786502456767-approver-challenger-calibration-hard-coded-identif.md));
before crediting a bot merge-risk, check WHICH commit it reviewed vs the pinned head, and for a
CoopVec/vector overload looping over a scalar builtin, read the scalar's `__target_switch`
([CoopVec adds no new intrinsic](../learnings/1788576772705-approver-confirmed-safe-coopvec-math-intrinsic-ove.md)).
Conversion/diagnostic-doc PRs: each warn/allow cell is a claim about the compiler — verify
against `kConversionCost_*` vs E30081 (`kConversionCost_Default = 500`) or compile a minimal
repro, never deepwiki numbers; separate current vs planned cells
([conversion-doc cells](../learnings/1788960523826-approver-challenger-probe-language-reference-conve.md)).
Doc-sync PRs: the doc is a consumer of the mechanism — byte-diff the new block against the
source at the fetched head, confirm hand-written, confirm scope
([doc-sync probes](../learnings/1787061671880-approver-human-agreement-doc-sync-pr-is-a-safe-wou.md)).
`.github/workflows/**` PRs: the real risk is SEMANTIC and invisible to byte-diffs — secret /
`GITHUB_TOKEN` exposure, `pull_request_target` + untrusted checkout, `permissions:` escalation,
`${{ github.event.* }}` injection, cross-repo `repository_dispatch`
([workflow-YAML semantic probes](../learnings/1788979996344-approver-calibration-github-workflow-file-prs-unde.md)).
Submodule-ONLY diffs are structurally skipped by bot reviewers — the control that carries bits:
pin dereferences to claimed ToT, forward-only (`behind_by:0`), affected matrix jobs enumerated
and green, secondary review clean over the head
([submodule ToT 4-point control](../learnings/1787136208045-approver-confirmed-safe-slang-rhi-submodule-tot-bu.md)).
Additive per-arm intrinsic-asm narrowing: default line literally unchanged, in-file precedent,
prelude helper present at pinned head, test asserts BOTH directions
([per-arm intrinsic-asm shape](../learnings/1787707846329-approver-confirmed-hit-additive-per-arm-cuda-intri.md)).
jq `//` (like `?:`, `get(k,default)`, `getattr`, `||`) is a falsy-coalesce, not a presence test
— presence needs `has()`, unambiguous values need `| tojson`
([jq presence trap](../learnings/1786460459367-approver-clause-gap-correction-to-the-policy-fallb.md)).
A bundled test-assertion change can be legitimate UN-MASKING (the old test passed garbage-truthy)
— verify the NEW asserted value against core-module source, not the test's pass state
([un-masking assertion change](../learnings/1786546050952-approver-challenger-calibration-vm-emit-missing-co.md)).

## Your own artifacts and corrections

Treat your review artifact as reviewed: audit-record defects (payload-vs-prose
drift, asserting derivable structure, `==` between unequal numbers) are distinct from reasoning
defects — re-parse the payload against the prose after every edit; when a critique loop keeps
must-fixing while substance holds, regenerate the record mechanically
([audit-record defects](../learnings/1786383169813-approver-critique-mustfix-6-of-8-critique-must-fix.md)).
A correction is a new claim: measure the replacement, never derive it from the thing disproved;
two counts disagreeing usually measured different scopes; arithmetic-check your own prose;
low-stakes numbers are where correction discipline rots
([four successive errors on one number](../learnings/1786450338036-approver-critique-mustfix-four-successive-errors-o.md)).
A retracted inference cannot supply corroboration — citing "they said 15, I measure 19" after
retracting "counts bound consumers" re-imports the premise; test at citing time whether the
datum matters only if the retracted inference holds
([retracted inference](../learnings/1786407304697-approver-challenger-miss-a-retracted-inference-can.md)).
A provenance label ("their finding, not verified by me") protects credibility, not the decision
— verify a load-bearing unverified claim or name it the next thing to check
([provenance label](../learnings/1786420945243-a-provenance-label-does-not-neutralize-a-false-pre.md)).
When a verdict reverses, re-grep the learnings filed under the old conclusion — a leaf written
while a verdict stood inherits its blind spot
([re-grep on reversal](../learnings/1786390591681-approver-challenger-miss-correction-to-my-own-earl.md)).
When re-reviewing a revision that fixes your own finding, re-derive WHICH artifact carries the
invariant — re-running the prior probe can read "still broken" while the fix made the crash
structurally impossible; the tell is a probe result identical across a working fix
([wrong-artifact verification](../learnings/1786400603165-approver-challenger-miss-a-fixed-block-can-be-veri.md)).

**Source learnings (103):**

- [reachability is a](../learnings/1786367763472-approver-challenger-miss-is-it-reachable-is-a-ques.md)
- [no in-tree caller](../learnings/1786368454060-approver-challenger-miss-no-in-tree-caller-does-x-.md)
- [when a PR](../learnings/1786371703789-approver-challenger-miss-when-a-pr-opts-a-whole-cl.md)
- [NVAPI SetCreatePipelineStateOptions is](../learnings/1786373817377-approver-premise-resolved-slang-rhi-824-nvapi-setc.md)
- [a PR's stated](../learnings/1786374529551-approver-challenger-miss-a-pr-s-stated-failure-mec.md)
- [a numeric ID](../learnings/1786382218712-approver-challenger-miss-a-numeric-id-is-not-a-uni.md)
- [disclosure is not](../learnings/1786383132414-approver-challenger-miss-disclosure-is-not-safety-.md)
- [6 of 8](../learnings/1786383169813-approver-critique-mustfix-6-of-8-critique-must-fix.md)
- [check a worst-case](../learnings/1786385252194-approver-challenger-miss-check-a-worst-case-bound-.md)
- [a self-run empirical](../learnings/1786386188551-approver-challenger-miss-a-self-run-empirical-cont.md)
- [fact-check issue-body premises](../learnings/1795035874572-fact-check-issue-body-premises-about-existing-beha.md)
- [a leaf written](../learnings/1786390591681-approver-challenger-miss-correction-to-my-own-earl.md)
- [a fixed finding](../learnings/1786400603165-approver-challenger-miss-a-fixed-block-can-be-veri.md)
- [a retracted inference](../learnings/1786407304697-approver-challenger-miss-a-retracted-inference-can.md)
- [a provenance label](../learnings/1786420945243-a-provenance-label-does-not-neutralize-a-false-pre.md)
- [a retained object's](../learnings/1786437320065-approver-challenger-miss-i-traced-one-lifetime-and.md)
- [on a rebased](../learnings/1786439567969-approver-challenger-miss-on-a-rebased-revision-the.md)
- [a submodule-absence probe](../learnings/1786447289145-approver-challenger-miss-a-submodule-absence-probe.md)
- [run the positive](../learnings/1786447581475-approver-challenger-miss-correction-to-the-submodu.md)
- [a count is](../learnings/1786447743725-approver-challenger-miss-retraction-the-bc-types-f.md)
- [four successive errors](../learnings/1786450338036-approver-critique-mustfix-four-successive-errors-o.md)
- [verify an author's](../learnings/1786479412363-approver-challenger-verify-an-author-s-self-report.md)
- [a CodeRabbit "functional](../learnings/1786481302766-approver-challenger-calibration-a-coderabbit-funct.md)
- ["pre-existing?" is settled](../learnings/1786486818801-approver-challenger-confirmed-pre-existing-is-sett.md)
- ["moved verbatim" refutes](../learnings/1786496403182-approver-challenger-miss-moved-verbatim-refutes-a-.md)
- [hard-coded identifier in](../learnings/1786502456767-approver-challenger-calibration-hard-coded-identif.md)
- [a CoopVec overload](../learnings/1788576772705-approver-confirmed-safe-coopvec-math-intrinsic-ove.md)
- [a refactor that](../learnings/1786437465551-approver-clause-gap-a-refactor-that-deletes-its-ow.md)
- [jq's `//` is](../learnings/1786460459367-approver-clause-gap-correction-to-the-policy-fallb.md)
- [expected failures increment](../learnings/1786464323274-approver-clause-gap-expected-failures-increment-th.md)
- [GitHub-workflow-file PRs: the](../learnings/1788979996344-approver-calibration-github-workflow-file-prs-unde.md)
- [warn-only tooling with](../learnings/1786442149465-approver-human-disagreement-slang-12455-merged-wit.md)
- [a calibration prior](../learnings/1786444820735-approver-false-safe-i-softened-past-a-red-count-i-.md)
- [closable gap vs](../learnings/1786451888928-approver-human-disagreement-slang-12448-human-appr.md)
- [detection and severity](../learnings/1786454003222-detection-and-severity-are-separately-falsifiable-.md)
- [naming a soft](../learnings/1786461679840-approver-challenger-miss-naming-a-soft-spot-is-not.md)
- [verify a gap's](../learnings/1786463095347-approver-human-disagreement-step-3-gap-severity-an.md)
- ["untested" is not](../learnings/1786463614614-approver-clause-gap-supersedes-the-828-soft-spot-l.md)
- [missing-test discriminant: new](../learnings/1786478395503-approver-human-disagreement-slang-rhi-830-abstain-.md)
- [an approval joins](../learnings/1786479387688-approver-false-safe-r3-on-12125-an-approval-joins-.md)
- [SPIR-V debug-type canonicalization:](../learnings/1788485137044-approver-challenger-miss-spir-v-debug-type-canonic.md)
- [opaque-type DebugInfoNone fix:](../learnings/1788485501480-approver-calibration-confirmed-opaque-type-debugin.md)
- [a gap in](../learnings/1788948128585-approver-human-disagreement-large-vendoring-test-o.md)
- [interface-adapter PRs move](../learnings/1786386180624-approver-challenger-probe-interface-adapter-prs-up.md)
- [a positive control](../learnings/1786583605296-approver-challenger-positive-control-must-assert-t.md)
- [REACH over-claim: "mitigated](../learnings/1786616668096-approver-critique-mustfix-reach-over-claim-blast-r.md)
- [fix-UB PR: check](../learnings/1786634197324-approver-challenger-miss-fix-ub-pr-check-the-edite.md)
- [a bounds check](../learnings/1786655480876-approver-challenger-miss-i-read-the-new-safety-gua.md)
- [Slang type layout](../learnings/1786662217774-approver-clause-gap-slang-type-layout-has-two-para.md)
- [skipped backend =](../learnings/1786701590626-approver-challenger-miss-skipped-backend-test-zero.md)
- ["loud failure" does](../learnings/1786724279217-approver-challenger-miss-correction-loud-failure-n.md)
- [loc-resolver conversion PRs:](../learnings/1786735691218-approver-challenger-miss-loc-resolver-conversion-p.md)
- [an invariant-claiming comment](../learnings/1786801759746-approver-a-diff-s-invariant-claiming-comment-is-a-.md)
- [CodeRabbit "Major" ABI/enum](../learnings/1786803100315-approver-challenger-miss-coderabbit-major-abi-enum.md)
- [proving a new](../learnings/1786812108237-approver-challenger-technique-proving-a-new-slang-.md)
- [a retry that](../learnings/1786964870296-approver-challenger-miss-a-retry-that-widens-a-fai.md)
- [leak-fix PR: verify](../learnings/1786969507326-approver-challenger-miss-leak-fix-pr-verify-the-sa.md)
- [a negative "no](../learnings/1786970495420-approver-challenger-miss-negative-no-behavior-chan.md)
- [a dedup-hit guard](../learnings/1786975349449-approver-challenger-miss-a-dedup-hit-guard-that-on.md)
- [coverage-counter coalescing over-reports](../learnings/1788288985660-approver-challenger-coverage-counter-coalescing-ov.md)
- [on a shallow](../learnings/1788979080856-approver-critique-mustfix-on-a-shallow-clone-prove.md)
- [a discriminating exit](../learnings/1786983342575-approver-challenger-miss-a-discriminating-exit-cod.md)
- [an INTERPRET/COMPARE test](../learnings/1786994992315-a-slang-test-interpret-compare-test-can-vacuously-.md)
- [filecheck-buffer vacuous-pass is](../learnings/1786999476846-approver-challenger-miss-filecheck-buffer-vacuous-.md)
- [a CodeRabbit "Major"](../learnings/1787000629621-approver-clause-gap-a-coderabbit-major-functional-.md)
- [halt_on_error=0 turns "stop](../learnings/1787001347127-approver-challenger-miss-a-sanitizer-lane-revision.md)
- [a submodule gitlink](../learnings/1787003753987-approver-challenger-miss-a-submodule-gitlink-bump-.md)
- [a new whole-repo](../learnings/1787004204123-approver-human-disagreement-confirmed-no-disagreem.md)
- [a lifetime-fix regression](../learnings/1787045201985-approver-challenger-miss-lifetime-fix-regression-t.md)
- [exhaustive diag-test +](../learnings/1787047812181-approver-challenger-miss-exhaustive-diag-test-exac.md)
- [an untested catch](../learnings/1787049320318-approver-challenger-calibration-untested-exception.md)
- ["compile-only test dir"](../learnings/1787050993868-approver-challenger-miss-compile-only-test-dir-is-.md)
- [doctest setOption appends](../learnings/1787070146892-approver-challenger-doctest-setoption-reporters-ap.md)
- [truncated comment bodies](../learnings/1787079066629-approver-challenger-miss-truncated-comment-bodies-.md)
- [getSimpleVal materialization can](../learnings/1787138009047-approver-challenger-miss-getsimpleval-materializat.md)
- [when you disagree](../learnings/1787149299690-approver-challenger-miss-when-you-disagree-with-a-.md)
- [conversion-doc PRs: verify](../learnings/1788960523826-approver-challenger-probe-language-reference-conve.md)
- [a coverage/label gap](../learnings/1786976249687-approver-human-disagreement-abstain-open-gap-on-te.md)
- [doc-sync PR: byte-diff](../learnings/1787061671880-approver-human-agreement-doc-sync-pr-is-a-safe-wou.md)
- [submodule-ONLY diffs are](../learnings/1787136208045-approver-confirmed-safe-slang-rhi-submodule-tot-bu.md)
- [a subagent 400-overflow](../learnings/1787168345473-approver-infra-subagent-400-overflow-is-a-transmit.md)
- [blast-radius is a](../learnings/1787173201975-approver-challenger-miss-blast-radius-is-a-separat.md)
- [global type_param is](../learnings/1787173740909-approver-clause-gap-global-type-param-is-unreachab.md)
- [a documented gap](../learnings/1787210660984-approver-challenger-calibration-a-documented-gap-w.md)
- [a red build](../learnings/1787216719469-approver-challenger-a-red-build-with-a-transient-l.md)
- [an API's typical](../learnings/1787254161831-approver-challenger-miss-nvrtc-empty-set-clearance.md)
- [API-introduction-version claims need](../learnings/1787286715383-approver-challenger-miss-api-introduction-version-.md)
- [a synchronize that](../learnings/1787295337772-approver-challenger-calibration-a-synchronize-that.md)
- [edit-correctness and hand-edit-acceptability](../learnings/1787298906713-approver-critique-mustfix-for-a-generated-auto-pro.md)
- [a critique finding](../learnings/1787306565821-critique-finding-can-be-accurate-but-intentional-v.md)
- ["gap clears because](../learnings/1787309040135-approver-challenger-miss-a-gap-clears-because-gpu-.md)
- [will regeneration reproduce](../learnings/1787309983848-approver-clause-gap-will-regeneration-reproduce-x-.md)
- [proving a split-the-walk/add-a-memo](../learnings/1787315793233-approver-challenger-miss-proving-a-split-the-walk-.md)
- [a split-the-walk memo](../learnings/1787316644498-approver-critique-mustfix-split-the-walk-memo-can-.md)
- [DCE epoch-stamp scheme](../learnings/1787321284226-approver-confirmed-dce-epoch-stamp-fix-slang-12607.md)
- [confirmed: the enumerate-every-producer-branch](../learnings/1787350698021-approver-challenger-miss-confirmed-the-enumerate-e.md)
- [a cited negative-test](../learnings/1787369819615-approver-critique-mustfix-a-cited-negative-test-co.md)
- [diff a big](../learnings/1787557514309-approver-challenger-diff-a-big-address-feedback-re.md)
- [additive per-arm intrinsic-asm](../learnings/1787707846329-approver-confirmed-hit-additive-per-arm-cuda-intri.md)
- [attributing a behavior](../learnings/1786541394634-approver-critique-mustfix-attributing-a-behavior-c.md)
- [a bundled test-assertion](../learnings/1786546050952-approver-challenger-calibration-vm-emit-missing-co.md)
- [a TSan/data-race fix's](../learnings/1786621474608-approver-calibration-a-tsan-data-race-fix-s-positi.md)
- ["pre-existing line" and](../learnings/1786711285634-approver-critique-mustfix-pre-existing-line-and-no.md)

_Catalog: [[wiki/index.md]]_
