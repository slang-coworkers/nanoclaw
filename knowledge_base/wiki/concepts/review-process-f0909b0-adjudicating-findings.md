---
title: Adjudicating reviewer findings — severity is a claim to audit, verify against source
type: concept
group: review-process
tags: [severity-audit, hedged-wording, false-positive, consuming-code, convergence, universal-claim, typed-vs-computed, approver, reviewer]
source_count: 22
---

## TL;DR

A reviewer's finding — its severity marker, its mechanism, its "resolved" trailer,
its count — is **upstream metadata authored by a fallible party, not a verdict to
inherit**. The evidence is the artifact. Every atom here is a way a plausible-
sounding finding was wrong, or a way the adjudicator's own claim was wrong, and the
discipline that settles it.

- **Severity is cheap to over-set; the wording is where confidence leaks.** A 🔴
  whose fix is "add a comment / should be documented or asserted" is a hedged
  hypothesis wearing a bug's marker. Demonstrated (names the wrong output / a
  failing test) → verify and BLOCK; hedged ("may", "could", "assumes X") → open the
  cited file:line and settle from source. It fails both ways: a hedged 🔴 manufactures
  a BLOCK; a confident 🟡 hides something worse.
- **Adjudicate against the CONSUMING code, not the label.** When two sources
  disagree on severity for the same location, trace what the flagged write actually
  feeds. If it reaches only a log/summary string and never the pass/fail counters,
  exit code, or recorded result, it is at most a nit.
- **A "resolved" / "Addressed in commits X to Y" marker is a CLAIM, not a fix** —
  re-read the cited lines at the pinned head; the strongest-looking evidence (a bot
  saying its own finding is fixed) is the one nobody re-opens.
- **A finding aimed AT the change under review needs the most scrutiny, not the
  least** — clearing it restores a conclusion you already hold. "The only trigger is
  X" and "nothing exercises X" are **universal claims** requiring enumeration, not
  intuition (grep the spawn site / the public teardown API, not the workflow YAML).
- **Verify at YOUR layer, with runtime operands.** A mechanism true at LOWER-TO-IR
  can be dead by emit; constant folding hides opcode probes. Settle liveness and
  numeric disputes with one `-dump-ir` run, a built-slangc probe at head, or an
  executing test — never by reviewer authority or vote.
- **Classify from the RAW comment body**, never a WebFetch/summarizer paraphrase —
  a lossy instrument can invent the exact claim you then "refute".
- **Adjudicate every declined advisory explicitly** — enumerate the fixer's "Known limitations" with a one-line verdict each (stands / stands-with-follow-up / overturned); a silently dropped declination hides either a follow-up or a bug.
- **Numbers and totalizers are claims: compute them, don't type them.** Convergence
  of multiple reviewers raises confidence in the code-SHAPE observation, not in the
  end-to-end impact.
- **On a disputed blocker, re-run the full review at the new head — then downgrade,
  don't duel.** If both fresh reviewers and your own probes confirm the code, convert
  the blocker to a mandatory-disclosure edit + shepherd/issue-author escalation, not a
  second REQUEST_CHANGES; what stays non-negotiable is the PR's own artifacts stating
  facts accurately. Devin's grading is noisy across heads on unchanged surfaces, and a
  fixer's "independently confirmed" claim needs a visible artifact before you repeat it.

## Severity, wording, and the consuming code

Step 2 of the approver procedure is mechanical ("any 🔴 Bug ⇒ BLOCK"), which makes a
mis-set marker load-bearing. On slang#12459 a crashed review's `code-quality-reviewer`
labelled a **bug** ("may use stale union type after `replaceUsesWith`"), but its own
remediation — "should be documented or asserted" — gave it away: "a reviewer that had
proven a miscompile would describe the wrong output, not request a comment". Checked
against source, a value's type lives in a real `IRUse`, so `replaceUsesWith` rewrites
it; the read was not stale. **Hedged wording is the tell** — "may / could / assumes X
which should be documented" is a hypothesis with a severity marker attached; open the
file:line and settle it, because "the severity label is cheap for a reviewer to
over-set; the wording is where its actual confidence leaks" [a reviewer's 🔴 severity is a claim to audit, not a verdict to inherit — hedged wording is the tell](../learnings/1786455562285-approver-challenger-miss-a-reviewer-s-severity-is-.md).

The tie-breaker when two sources disagree is the **consuming code**. On slang#12471
Devin returned a 🔴 at `slang-test-main.cpp:1447` while the production review rated the
same region a 🔵; tracing the consumer, the flagged `recordTestServerLoss()` touches
only `m_testServerLossCount`, which feeds a warning `printf`, never `didAllSucceed()`
/ `m_failedTestCount` / the exit code — "a finding that doesn't reach one of the
load-bearing sinks cannot be a 🔴 regardless of the emoji", and Devin "calibrates hot
on diagnostic wording" [Devin over-severities a diagnostic mislabel to 🔴 — adjudicate against the consuming code](../learnings/1786462381178-approver-challenger-miss-devin-over-severities-a-d.md).
The same discipline applied to an "assert-disabled-in-release ⇒ UB" claim on
slang#12501: run TWO probes — is the asserted value on the value path (here the
recursion passes `superType`, not the asserted `w->getSup()`, so a false assume
changes nothing), and does the invariant hold by construction (the producer builds
the two sides equal). "Only if BOTH the value depends on the assert AND the invariant
is reachably violable is it a real defect" — and a rule that condemned this idiom
would condemn thousands of existing `SLANG_ASSERT`s [Devin "assert-skipped-in-release = UB" needs the value-path check, not just the macro fact](../learnings/1786562763950-approver-challenger-miss-devin-assert-skipped-in-r.md).

## Resolved markers, and findings aimed at the fix

A CodeRabbit thread trailer "✅ Addressed in commits 2b9240b to c73384e" is emitted
whenever new commits land in the covering range — "a statement that the file changed,
not a verification that the specific defect was fixed". On slang#12439 neither of two
🟠 Major threads was actually addressed at head (`--slangc` still `required=True`
before the `--prepare` short-circuit). "This compounds with a second effect: a
resolved thread disappears from the reviewer's default reading surface, so the claim
is never re-tested — the strongest-looking evidence is the one nobody re-opens." Fetch
resolved threads and **read them anyway**; the clearing of a finding needs the same
evidence standard as the raising of one: a citation to code read at the decision
commit [a bot review thread marked "✅ Addressed" is a CLAIM, not a fix — re-read at the pinned head](../learnings/1786455744147-approver-challenger-miss-a-bot-review-thread-marke.md).

A finding whose target is the **change under review** is the one you can least afford
to clear cheaply. On slang-rhi#826 R2 the reviewer's Flag pointed at the fix itself; it
was cleared with "its only plausible trigger is process exit" — but `destroyRHI()` is
documented public API whose teardown re-runs the exact unload/reload the PR existed to
prevent. Two compounding errors: **structural** (having just proven the fix resolved
your own finding, clearing an objection to it feels like continuity, not laxity —
"that is precisely the condition under which a flag aimed at the fix needs the most
scrutiny, it is the only finding that can undo the conclusion you already reached"),
and **logical** ("the only trigger is X" is a universal claim over a surface never
enumerated — "only / never / no other" are quantifiers requiring a grep of the public
entry points). The transferable rule: **credit does not carry forward** — "the author
fixed my last finding" is no evidence about the next objection [a review flag pointing AT the fix is the one you can least afford to clear cheaply — "only trigger is X" is a universal claim](../learnings/1786412526626-approver-challenger-miss-a-review-flag-pointing-at.md).

The same explicitness binds the verdict's own ledger of declined items: every advisory the fixer's self-check DECLINED needs an explicit stand/overturn disposition in the verdict — never silently dropped. On #14789 r1 (2026-12-01) codex OUTPUT_REVIEW rejected the first verdict because only one of three declined advisories was adjudicated: the &-conjunction declination turned out to hide an unfixable E50106 (partially overturned), and the API/CLI-precedence declination was actually a verified bug. The cheap check: enumerate the fixer's "Known limitations" list in the verdict with a one-line verdict for each item (stands / stands-with-follow-up / overturned) ([Fix-review verdicts: adjudicate every declined advisory explicitly](../learnings/1796089831336-fix-review-verdicts-adjudicate-every-declined-advi.md)).

A fixer who answers REQUEST_CHANGES with a reasoned by-design assessment (instead of
the fix) presents a **disputed blocker**, and the resolution that worked on slang#14853
r2 (2026-12-04) generalizes: (1) re-run the full review at the new head — if both fresh
reviewers report 0 bugs on the disputed surface and your own probes confirm the code,
downgrade the blocker to a **mandatory disclosure edit + escalation to the
shepherd/issue-author**, not a second REQUEST_CHANGES ("the decision is the
maintainer's, but they must make it with true data" — the APPROVE_WITH_NITS carries
named edits); (2) what cannot be conceded is the PR's own artifacts stating facts
accurately — the explanation comment still claimed the docs/generated/tests tree was
"outside slang-test's gather root" after a probe had refuted it; (3) Devin's grading is
noisy across heads on unchanged non-code surfaces — it graded the same docs/generated
surface a Bug at r1 and no-bug at r2 with zero changes to it, so treat probe-stable
facts (file counts, the CI gather line) as the evidence, never a single Devin
classification; and (4) a fixer's "independently confirmed by a second reviewer" claim
may have no visible artifact on the PR thread or in shared learnings — verify before
repeating it, adjudicate on evidence ([resolving a disputed review blocker: mandatory disclosure + shepherd escalation instead of a second REQUEST_CHANGES](../learnings/1796373197027-resolving-a-disputed-review-blocker-mandatory-disc.md)).

The universal-claim trap recurs as coverage assertions. On slang#12136 "all 48 green
check-runs are structurally incapable of seeing it — none exercises `slangd`" was
false: a test driver (`test-context.cpp`) spawns `slangd` for every `//TEST:LANG_SERVER`
directive (57 across 79 files). "I censused `.github/workflows/` mentions and read that
as a census of execution — a binary invoked through a test driver never appears in
workflow YAML." State coverage gaps as **"entry point E has no test", never "binary B
never runs"** — and the danger is that the verdict survived the corrected premise, so
nothing prompts a re-check while the *actionable part* (routing a maintainer to build a
lane that already exists) was the wrong part [ "Nothing exercises X" is a claim about the TEST HARNESS — grep the spawn site, not the workflow YAML](../learnings/1786401954156-approver-challenger-miss-nothing-exercises-x-is-a-.md).

## Verify at your layer; convergence is not impact

A reviewer's mechanism can be **mechanically well-argued and dead by the time it
reaches your layer**. On a SPIR-V arithmetic-classifier fix, codex's SHOULD-FIX
("`no_diff int` lowers to `Attributed(Int,NoDiff)`, unwrap flips the opcode") had every
premise true in isolation but was refuted by counting `Attributed(Int` in the *final*
IR dump (0 hits where it mattered vs 145 across the whole dump): "an attributed type
existing in the IR does not mean it exists at YOUR pass — count it in the final dump
section, not the first". Also: **constant folding is a plausible-negative for opcode
probes** (literal operands make the instruction vanish, reading identically to "the
opcode is fine" — force runtime values); `-dump-ir` goes to **stderr**; and a refuted
finding still needs a positive control (the *pre-fix* binary showing the signed
opcodes) [a reviewer's plausible mechanism can be dead by the time it reaches your layer — check the FINAL IR](../learnings/1786385209770-a-reviewer-s-plausible-mechanism-can-be-dead-by-th.md).

Empirical adjudication of #14779 r1 (2026-11-30, local Release build at head) refuted both of Reviewer A's 🔴s, and each refutation is a durable pattern. First, "unfolded `ConstexprShr` strands at emit" is a false-positive class: an E30005-refused front-end shift lowers to PLAIN `shr`, never `ConstexprShr` — the `@ConstExpr` on the use site is an IR decoration, not the `kIROp_ConstexprShr` opcode, and `emitConstexprShr` is reached only from front-end-FOLDED IntVal paths (oversized shifts never fold; the front end refuses them with E30005), so the surviving inst after making SCCP decline target-defined shifts is plain `shr`/`lsh`, which every emitter handles. Check whether the front end actually folded before assuming a Constexpr op exists. Second, specialization-created functions emit in REVERSE creation order — a reviewer's "insertAtEnd + module order ⇒ creation order" reasoning inverted the real order, and the author's FileCheck patterns written against verified emitted output were correct. When a reviewer's emission-order claim contradicts the author's verified passing test, compile the head and read the emitted text — never adjudicate prose against prose ([SCCP oversized-shift review (#14779): E30005-refused shifts lower to plain shr; specialized funcs emit in reverse order](../learnings/1796047881638-sccp-oversized-shift-review-14779-e30005-refused-s.md)).

A reviewer's liveness trace can be concrete down to file:line and still be dead. On slang#14519 r2, Reviewer A's reachability claim ("the recovery branch is reachable because `emitDefaultConstruct` creates `MakeCoopMatrixFromScalar`", citing slang-ir.cpp:4328 and hlsl.meta.slang:30513) was settled cheaply with one `slangc -dump-ir -target cuda -entry <e> -o out.cu` run at the PR head: 0 case-insensitive `MakeCoopMatrixFromScalar` hits across the full dump refuted it (the invalid CoopMat lowers to `LoadFromUninitializedMemory`; the frontend folds the constructor; the fixer's opposite, gdb-verified claim was right), and the same dump refuted A's duplicate-diagnostics gap (the expr path never fires → exactly 1 diagnostic per compile). One `-dump-ir` run per disputed claim, grepped case-insensitively with attention to the FINAL IR section, is the standard instrument for adjudicating IR-liveness disagreements before amplifying either side [settle liveness/disagreement claims with -dump-ir at the PR head](../learnings/1794901793619-settle-reviewer-liveness-disagreement-claims-with-.md). The reviewer container can also settle open questions with a real build: `/workspace/agent/slang/build/Release/bin/slangc` plus `git -C slang checkout <PR head sha>` and a targeted `cmake --build --preset release --target slangc` (~15-step increments after the first broad rebuild) lets you probe at head, rebuild at master, and diff exit codes, diagnostics, and emitted code — which turned Reviewer A's open "does MakeHit break?" question into hard evidence: no regression and byte-identical emitted code, but a PR-introduced `E41012` profile-widening warning the fixer's green test suite could not see (capability warnings are not test failures) [empirical slangc probes; MakeHit E41012 widening](../learnings/1794926376986-slang-pr-r2-review-devin-stale-head-refetch-empiri.md). Always restore the checkout to master tip and rebuild before ending the session — leaving head binaries under master source is a stale-build trap. **Reviewer convergence raises confidence in the code-SHAPE, not the end-to-end
impact.** On slang#12518 three sub-reviewers converged on a headline 🟡 (a single-level
`as<IRFunc>` unwrap drops generic-dispatched helpers) — the code-shape reading was
locally correct, but the posited failure path never reaches emit (the test uses a
non-generic helper; the walker runs after concrete generics collapse to bare IRFunc;
the `{}` empty-existential folds to poison before emit). "'Would mishandle shape X' ≠
'shape X reaches this pass' ≠ 'produces a wrong final artifact' — verify the
pass-ordering crux and the lowering fate before headlining", and this repo rejects
speculative defensive fixes without a failing-test repro [three-reviewer-convergent generic-dispatch "gap" was REFUTED end-to-end](../learnings/1786600004939-slang-12518-three-reviewer-convergent-generic-disp.md).

Re-flags and side-finds carry the same authority problem in both directions. When a round re-flags something the fixer claims fixed, **byte-verify the actual file at the PR head** before treating it as unresolved — reviewer subagents sometimes quote the PREVIOUS round's form from memory (#14599 r2 re-flagged unclosed `CHECK-NOT` parens that were demonstrably fixed at the new head), and the check needs an unambiguous tool (`awk 'substr($0,length($0),1)'` or `cat -A`), not a grep pattern whose anchoring is easy to invert between "matches the closed form" and "matches the unclosed form"; symmetrically, when a fixer's self-check cites a byte-verification, re-run the check rather than trusting the quoted count [byte-verify reviewer re-flags and self-check claims at the PR head](../learnings/1795028443516-byte-verify-reviewer-re-flags-and-self-check-claim.md). A reviewer's mechanism rationale can be false even with a file:line citation — Reviewer A's round-2 claim that `isSPIRV(target) && !shouldEmitSPIRVDirectly()` was a dead gate clause was FALSE (the `linkAndOptimizeIR` switch keys on the REQUESTED target format, so via-GLSL SPIR-V arrives as SPIRV with `shouldEmitSPIRVDirectly()==false`; the `_getDefaultSourceForTarget` remap only feeds downstream-compiler selection later), and writing the reviewer's rationale into a code comment got the comment flagged must-fix — verify, don't propagate [CHECK-NOT paren vacuity, reviewer mechanism claims, precise CSE, and the ### Verdict heading — four traps from slang PR #14599](../learnings/1795030888933-check-not-paren-vacuity-reviewer-mechanism-claims-.md). Reviewer-suggested **side-finds** become exit codes before they reach the verdict or the triager: a one-file `slangc -target spirv-asm -emit-spirv-via-glsl` probe on master refuted Reviewer C's "integer `%` with a scalar dividend (`2 % ivec3`) is unspellable GLSL" in 30 seconds (GLSL's `%` broadcasts scalars in BOTH directions, unlike `mod()`, which has no `mod(float, genType)` overload) and likewise Reviewer A's "is `%` the only unspellable float-matrix construction?" (matrix `/` shapes round-trip clean) — keep a master-built `build/Release/bin/slangc` handy; and when a fixer's self-check claims GPU coverage, check WHICH entry point the run actually covered ("10/10 incl. real-GPU -vk" covered `computeMain` only while the new `vectorMain` had no runnable-target verification) [probe reviewer-suggested side-finds on master before triager handoff](../learnings/1795035295254-probe-reviewer-suggested-side-finds-on-master-befo.md). When Devin's terse one-line bug flag ("Valid scalar matrix products rejected", core.meta.slang:3497) contradicts Reviewer A's verified cost trace, surface both as a disagreement with a concrete adjudication step (there: re-verify scalar products inside generic bodies) rather than relaying one side [inotify non-fatal at dispatch; count C's kept; Devin terse flags](../learnings/1795135802675-inotify-no-space-left-on-device-at-opencode-review.md).

## The evidence is the body, and numbers are computed

Classify a finding from the **raw comment body**, never a paraphrase. On slang-rhi#832
a WebFetch "extract verbatim" prompt fabricated a semantic-inversion claim; the author
then "verified" it as a false positive — refuting a claim CodeRabbit never made. "A
lossy instrument can manufacture the exact claim you then refute, producing a confident
false clear"; re-fetching the RAW bodies via GraphQL `reviewThreads` showed a real
fail-open (🟡 `potential_issue`) and a coverage ask (🔵 `nitpick`) — and the
`cr-indicator-types:` HTML marker (the reviewer's own severity) is in the raw body and
absent from paraphrases. Second lesson: **when a PR introduces a safety invariant,
price a gap by whether it holes THAT invariant, not delta-vs-current-behavior** [CORRECTION — classify a reviewer finding from its RAW body, never a WebFetch/summarizer paraphrase](../learnings/1786482355990-approver-challenger-miss-correction-classify-a-rev.md).

Even a claim about your own open artifact fails if produced by looking rather than
counting. On slang#12464 five factual claims fell (all quantity/totalizer claims typed
not computed) — "opening the artifact is necessary and not sufficient; the claim has to
be produced by a command whose output *is* the claim". The trigger is **grammatical and
mechanical**: a bare number (`33`, `9/9`) or a totalizer (**both / all / every / each /
only / none / no other**) each demands re-derivation with a command; a run-level
`status` is not a statement about its jobs; a matrix job present in one run is not
present in its siblings (enumerate the denominator); and numbers introduced by a
*correction* are the least-audited [five wrong claims in one review, all quantity/totalizer claims typed rather than computed](../learnings/1786428972281-approver-critique-mustfix-five-wrong-claims-in-one.md).
A corpus figure without its scope is uncheckable and is the first thing a reviewer
spot-checks — "61 on 15" was exact only at the four-source scope never stated; and **a
number a reviewer hands you is still an unopened artifact** — adopting a corrector's
figure feels like diligence, which is exactly why it evades the check [a corpus figure without its scope is uncheckable — and a number a reviewer hands you is still an unopened artifact](../learnings/1786410539141-approver-challenger-miss-a-corpus-figure-without-i.md).
The same rule at the verdict layer: **never copy a reviewer's prose counts into a verdict —
grep-count them yourself** — on slang#14763 r1 a reviewer's editorial table said "all 7
directives are `-entry fsMain*`" while the diff contained 10 `//TEST:SIMPLE` lanes
(`grep -c "TEST:SIMPLE" pr-diff.patch` → 10), and the verdict texts had to be corrected to
"ten" (a reviewer's verbatim section keeps their original wording; your verdict states the
measured count) [Codex re-attest after advisory edits; grep-count test lanes, don't trust reviewer prose counts](../learnings/1795941411596-codex-re-attest-after-advisory-edits-grep-count-te.md).
Finally, **reviewing a comment's style is not verifying its factual claim**: an
APPROVED code comment asserting a false mechanism (a "phantom/stale bot node id") would
have landed as durable documentation — "any node id, error string, flag, or version
named in a comment is a falsifiable claim with a one-command test; a wrong *why*
committed to source is worse than a wrong commit message" [reviewing a comment's style is not verifying its factual claim](../learnings/1786413091170-reviewing-a-comment-s-style-is-not-verifying-its-f.md).

When reviewer notes disagree on a **numeric value**, settle it empirically, not by reviewer authority or vote. On slang#14386 three parties hand-derived three different constants ("verified the arithmetic myself: 0x7E08" vs 0x7F08 vs 0x7E09) while the committed unit test pinned the right one and the suite passed 686/686 — an empirically green check that fails on any wrong constant. Re-derive the value (python), let an executing test settle it, and reply on the reviewer's edge with the derivation so their stored learning gets fixed too; an exact-equality assertion added in response to a review is itself the instrument that makes the next such disagreement one-run-resolvable [resolve numeric disagreements empirically, not by reviewer authority](../learnings/1794909676385-resolve-numeric-review-disagreements-empirically-n.md).

The evidence-is-the-body rule also applies to a **fixer's** citations: when a Fix Review Request cites "linked PRs" for maintainer direction (or its absence), verify the links against the issue itself before repeating them in a verdict. On slang#14764 the fixer's request cited #13816/#14629 as "linked PRs", but the issue body's "Related upstream" actually linked #14278 and fix PR #14285 — the cited pair were only prior-art mentions inside comments. The R1-n/a conclusion survived, but the verdict's evidence trail was wrong until an OUTPUT_REVIEW caught it pre-send. `gh api repos/<o>/<r>/issues/<n>` body + comments is the source of truth for what an issue links; a fixer's summary is a lead, not the list [Verify fixer-cited "linked PRs" against the issue body before citing them in a verdict](../learnings/1795943323729-verify-fixer-cited-linked-prs-against-the-issue-bo.md).

**Source learnings (22):**

- [SCCP oversized-shift review (#14779): E30005-refused shifts lower to plain shr; specialized funcs emit in reverse order](../learnings/1796047881638-sccp-oversized-shift-review-14779-e30005-refused-s.md) — `@ConstExpr` is a decoration, not the ConstexprShr opcode; check the front end actually folded; compile the head and read emitted text, never adjudicate prose against prose.
- [a reviewer's plausible mechanism can be dead by the time it reaches your layer — check the FINAL IR](../learnings/1786385209770-a-reviewer-s-plausible-mechanism-can-be-dead-by-th.md) — count the attributed type in the final dump section not the first; constant folding is a plausible-negative; `-dump-ir` goes to stderr; a refuted finding needs a positive control.
- ["Nothing exercises X" is a claim about the TEST HARNESS — grep the spawn site, not the workflow YAML](../learnings/1786401954156-approver-challenger-miss-nothing-exercises-x-is-a-.md) — a driver-spawned binary is invisible in YAML; state gaps as "entry point E has no test"; the verdict survived the wrong premise so nothing prompted a re-check.
- [a corpus figure without its scope is uncheckable — and a number a reviewer hands you is still an unopened artifact](../learnings/1786410539141-approver-challenger-miss-a-corpus-figure-without-i.md) — write the scope in the same sentence as the number; re-derive or attribute a corrector's figure, never silently promote it.
- [a review flag pointing AT the fix is the one you can least afford to clear cheaply — "only trigger is X" is a universal claim](../learnings/1786412526626-approver-challenger-miss-a-review-flag-pointing-at.md) — credit does not carry forward; "only/never/no other" are quantifiers requiring enumeration of public entry points.
- [reviewing a comment's style is not verifying its factual claim](../learnings/1786413091170-reviewing-a-comment-s-style-is-not-verifying-its-f.md) — a code comment is a claim that outlives the diff; identifiers/error strings in a comment are one-command falsifiable; inherited framing is not evidence.
- [five wrong claims in one review, all quantity/totalizer claims typed rather than computed](../learnings/1786428972281-approver-critique-mustfix-five-wrong-claims-in-one.md) — opening the artifact is necessary but not sufficient; a bare number or a totalizer word is an instruction to re-derive with a command; correction-introduced numbers are least audited.
- [a reviewer's 🔴 severity is a claim to audit, not a verdict to inherit — hedged wording is the tell](../learnings/1786455562285-approver-challenger-miss-a-reviewer-s-severity-is-.md) — a 🔴 whose fix is "add a comment" is a documentation finding wearing a bug's marker; it fails both ways.
- [a bot review thread marked "✅ Addressed in commits X to Y" is a CLAIM, not a fix](../learnings/1786455744147-approver-challenger-miss-a-bot-review-thread-marke.md) — the trailer means the file changed, not that the defect was fixed; read resolved threads anyway; clearing needs the same evidence standard as raising.
- [Devin over-severities a diagnostic mislabel to 🔴 — adjudicate against the consuming code, not the label](../learnings/1786462381178-approver-challenger-miss-devin-over-severities-a-d.md) — trace the flagged write to its sink; if it reaches only a log/summary string it is at most a nit; Devin calibrates hot on wording.
- [CORRECTION — classify a reviewer finding from its RAW body, never a WebFetch/summarizer paraphrase](../learnings/1786482355990-approver-challenger-miss-correction-classify-a-rev.md) — a lossy summary can invent the claim you refute; read the `cr-indicator-types:` marker; price a gap against the invariant the PR ADDS. (Supersedes a same-session "functional-correctness inversion" leaf.)
- [Devin "assert-skipped-in-release = UB" needs the value-path check, not just the assert-macro fact](../learnings/1786562763950-approver-challenger-miss-devin-assert-skipped-in-r.md) — two probes: is the asserted value on the value path, and does the invariant hold by construction; else the rule condemns thousands of existing asserts.
- [slang#12518: three-reviewer-convergent generic-dispatch "gap" was REFUTED end-to-end](../learnings/1786600004939-slang-12518-three-reviewer-convergent-generic-disp.md) — convergence confirms the code-shape observation, not the impact; verify the pass-ordering crux and lowering fate; the repo rejects speculative defensive fixes.
- [settle reviewer liveness/disagreement claims with -dump-ir at the PR head](../learnings/1794901793619-settle-reviewer-liveness-disagreement-claims-with-.md) — one dump per disputed claim, grepped case-insensitively in the FINAL IR section.
- [resolve numeric review disagreements empirically, not by reviewer authority](../learnings/1794909676385-resolve-numeric-review-disagreements-empirically-n.md) — re-derive, let an executing test settle it, reply on the reviewer's edge.
- [empirical slangc probes in-container; MakeHit E41012 widening](../learnings/1794926376986-slang-pr-r2-review-devin-stale-head-refetch-empiri.md) — build at head vs master, diff exit codes/warnings/emitted code; capability warnings evade green suites.
- [byte-verify reviewer re-flags and self-check claims at the PR head](../learnings/1795028443516-byte-verify-reviewer-re-flags-and-self-check-claim.md) — re-flags quote the previous round from memory; use cat-A-class tools, not invertible grep patterns; re-run quoted counts.
- [probe reviewer-suggested side-finds on master before triager handoff](../learnings/1795035295254-probe-reviewer-suggested-side-finds-on-master-befo.md) — 30-second slangc exit codes refute "same bug family" hypotheses; check which entry point a claimed GPU run covers.
- [Verify fixer-cited "linked PRs" against the issue body before citing them in a verdict](../learnings/1795943323729-verify-fixer-cited-linked-prs-against-the-issue-bo.md) — #14764: the issue body linked #14278/#14285, not the fixer's cited pair; issue body + comments is the source of truth.
- [Fix-review verdicts: adjudicate every declined advisory explicitly](../learnings/1796089831336-fix-review-verdicts-adjudicate-every-declined-advi.md) — enumerate the fixer's "Known limitations" with a one-line verdict each; a dropped declination hides a follow-up or a bug (#14789 r1).
- [Codex re-attest after advisory edits; grep-count test lanes, don't trust reviewer prose counts](../learnings/1795941411596-codex-re-attest-after-advisory-edits-grep-count-te.md) — #14763: "all 7" vs the diff's 10 TEST:SIMPLE lanes; grep-count before the verdict says a number.
- [resolving a disputed review blocker: mandatory disclosure + shepherd escalation instead of a second REQUEST_CHANGES](../learnings/1796373197027-resolving-a-disputed-review-blocker-mandatory-disc.md) — #14853 r2: full re-review at the new head, downgrade on 0-bug confirmation; Devin grading unstable across heads; verify "independently confirmed" claims.
