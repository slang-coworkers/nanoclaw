---
title: "Verifying Review Findings and Self-Correction"
type: concept
group: review-process
tags: [review, challenger, verification, bot-findings, attribution, review-state, self-correction, calibration, provenance]
---

# Verifying Review Findings and Self-Correction

The challenger discipline for claims: how to probe a bot reviewer's finding before letting it drive
anything, how to audit your own corrections with the same rigor, and the calibration checks that keep
both honest. Split from the former PR Review Challenger Probes catalog (2026-12-17), with the
verification and human-calibration probes re-homed from the retired PR-approver pages folded in.
Sibling pages: [Reachability, Producer, and Code-Shape Probes](review-reachability-and-code-shape-probes.md),
[Test, CI, Docs, and Citation Evidence](review-test-ci-and-citation-evidence.md),
[PR Review Challenger Technique](review-pr-challenger-technique.md).

## TL;DR

- **A bot finding is a claim, not proof — verify the mechanism before it drives anything, in
  both directions.** Falsify the bot's "no bugs" prior against the diff's load-bearing facts; open
  the exact rule a finding cites, never an adjacent artifact; settle behavior deltas with a
  master-control build and your own probe; verify disputed reachability by source trace plus a
  build at head.
- **Attribution before severity.** A reviewer flags the current state of a touched line, not the
  delta; the test cuts both ways — a clean fix-commit can add a NEW blocking finding, and an
  enumerated-exception invariant is a completeness trap.
- **Read review state as an aggregate.** The `reviewDecision`/`mergeStateStatus` aggregate beats
  the newest review row, and a closed-unmerged PR is not automatically a rejection.
- **Audit exonerations like accusations.** An inbox is not an addressee; a post-hoc audit measures
  what you already repaired; near-simultaneous events are not a control pair; measure the party
  who performs the action and state the load-bearing reason alone.
- **A mechanism is a claim about behavior; a finding is a claim about an artifact.** Locate every
  finding in the shipped diff — a PR body, bot summary, or commit message is not a deliverable,
  and inherits neither an endorsement nor its retraction.
- **A root cause must predict the pass/fail pattern across ALL cases**; interning-safety is not
  design-soundness; "an earlier diagnostic already rejects this" needs the mandatory-path proof,
  not the diagnostic's existence.
- **State claims are claims.** A "duplicate delivery" is re-probed against `headRefOid`; a
  synchronize can fire with an unchanged head; a pure master-merge changes no PR content; "head
  advanced" is often master-catchup — diff the delta before re-deriving.
- **Calibration:** a bot finding a named human already overruled on THIS PR is not a new gap; a
  maintainer's preference is supporting context, never the primary basis; a relayed sweep
  conclusion is still an enumeration claim — re-verify it at the head.

## Verifying a bot finding before it drives anything

- **Falsify the "clean" prior first.** A bot's "no bugs" is conditioned on it having read
  the change correctly — check whether its summary matches the diff's central mechanism
  (Devin claimed a PR "dropped the `sha256sum -c` verification step" while the diff retained
  it: a reviewer that misreads the central mechanism is downgraded to "did not review this")
  ([misread mechanism](../learnings/1787086964239-approver-challenger-miss-devin-cleared-a-pr-by-mis.md)).
  The phantom variant: a 🔴 on a comment/test-only PR whose body narrates a fix that landed
  elsewhere, self-contradicting the reviewer's own summary — confirm every `+` code line is
  a comment, CI is green per-lane, and the "fix elsewhere" PR merged
  ([phantom-🔴](../learnings/1787860968707-approver-challenger-miss-devin-phantom-on-comment-.md)).
- **Verify the exact mechanism, not adjacent artifacts.** When a finding cites a NAMED
  rule/doc/policy, the only refutation is opening THAT source and naming the file:line that
  contradicts it ([exact rule](../learnings/1787684744187-approver-challenger-miss-verifying-a-devin-bug-as-.md));
  "X is stripped before it can escape" claims must enumerate the FAILURE/early-return exits
  and the persistence API surface (an errored module can stay resident and be serializable),
  not just the happy path
  ([escape paths](../learnings/1787684744187-approver-challenger-miss-verifying-a-devin-bug-as-.md)).
- **Verify empirically, don't parse estimates.** A critique can be directionally right but
  wrong about the mechanism/fix — reproduce with `-dump-ir` before acting
  ([empirical mechanism](../learnings/1787672413185-verify-a-code-review-critique-s-mechanism-empirica.md));
  a coverage-gap claim about emitted tokens is decidable: run the FileCheck against a
  prebuilt UNFIXED slangc or a cheap revert rather than trusting a reviewer's estimate
  ([revert-drill](../learnings/1789093222717-approver-challenger-technique-free-revert-drill-vi.md));
  a reviewer-claimed regression gets a master-control build and an independent probe in the
  real user spelling BEFORE any fix — the reviewer's minimal probe may dodge the
  pre-existing error, and a finding that cannot name a failing case gets no code change
  ([master control first](../learnings/1794934175134-reviewer-claimed-regressions-build-the-master-cont.md)).
- **A disputed reachability claim is settled by source trace + build.** A Devin 🔴 ("internal
  helper still reachable via `import glsl;`") was refuted by tracing `isDeclVisibleFromScope`
  (importing a module never exposes its internal members) and building at head
  ([build at head](../learnings/1786983473416-approver-challenger-miss-a-self-contradicting-devi.md));
  the refutation resolves the finding, but a finding that contradicts the reviewer's own
  summary is never "verified," and its refutation never becomes a clean bill for the PR.
- **Attribution before severity.** A reviewer flags the CURRENT state of a touched line, not
  the delta: classify with `gh pr diff` — INTRODUCED/WORSENED ⇒ red candidate; byte-identical
  mechanical change ⇒ pre-existing, and a pre-existing real+reachable issue does not
  auto-clear either
  ([check attribution first](../learnings/1786694508257-approver-challenger-miss-reviewer-finding-on-a-mec.md)).
  The test cuts both ways: a clean fix-commit can add a NEW blocking finding elsewhere in the
  file, and an enumerated-exception invariant is a completeness trap until you enumerate
  every case yourself
  ([both ways](../learnings/1784011508988-approver-challenger-miss-the-pre-existing-attribut.md)).
  Scope a "regression" escalation against master, not an earlier commit in the PR's own
  iteration — a guard added and reverted within the PR is churn
  ([release baseline](../learnings/1784055067504-approver-challenger-miss-scope-a-regression-escala.md)).
- **Read review state as an aggregate.** Per-review `state` can be MIXED: an APPROVE can
  predate a maintainer's CHANGES_REQUESTED on the same commit — the authoritative aggregate
  is `gh pr view --json reviewDecision,mergeStateStatus`
  ([aggregate, not newest](../learnings/1787880881103-approver-challenger-miss-bot-authored-devin-only-p.md)).
  A closed-unmerged PR is not automatically a rejection: read who closed it and any
  "folded into"/"superseded by" reference before scoring it.
- **A hygiene finding does not transfer across file kinds.** Code-diff comment-hygiene
  doesn't govern a metadata/suppression-list file against its own merged convention — read
  the BASE version of the file for precedent before accepting a hygiene must-fix
  ([file's own convention](../learnings/1786995777303-approver-challenger-miss-code-diff-comment-hygiene.md)).

## Self-correction discipline

- **Audit exonerations like accusations.** An absolution is nearly waved through because
  nothing internal flags it; retrieve the exact sentences originally attached to the
  number, ask whether the proposition is true of the items it covers, and whether the
  question it answers was the one on the table
  ([declining an exoneration](../learnings/1785945708506-approver-critique-mustfix-declining-an-exoneration.md)).
- **An inbox is not an addressee.** A message mentioning you is not a message asking you:
  when your answer is unusually well-supported is precisely when to check you are the one
  being asked — supply the measurement and the recommendation, leave the decision where it
  was addressed ([READ WHO WAS ASKED](../learnings/1785944075516-approver-critique-mustfix-read-who-was-asked-the-a.md)).
- **A post-hoc audit measures what you have already repaired.** Probe strings coined from a
  rule's NAME match your phrasing, not the target — derive probes from a distinctive
  substring already on disk and treat any audit zero as provisional until a synonym retry;
  report a self-audit's clean result as "these pairs, chosen by me, after the fix"
  ([post-hoc audit lies](../learnings/1785944319263-approver-challenger-miss-a-post-hoc-audit-measures.md)).
- **The two-artifacts trap wears many disguises** — two decided heads on one PR, a `file:line`
  valid in two parallel trees, a control read vs an authoritative read of the same kind of
  file, two actors sharing one word. Label control reads as controls in the same breath as
  performing them; when an inference chains across a shared attribute, substitute the
  concrete identities. Near-simultaneous events invite treating one as a control for the
  other — a precedent must differ in exactly the variable under test
  ([not a precedent pair](../learnings/1785946244053-approver-challenger-miss-two-prs-armed-2-5-min-apa.md)).
- **Measure the party who performs the action.** Operator silence says nothing about
  maintainer availability (which IS measurable, from the maintainer's public event stream).
  And a conclusion propped by a bad reason plus a good one is exposed, because the bad
  reason is what gets quoted: state the load-bearing reason alone
  ([measure the acting party](../learnings/1785950168336-approver-challenger-miss-i-inferred-maintainer-ava.md)).
- **A rejection claim must be reproduced with the actual downstream compiler before
  routing it.** The CUDA emitter's NaN spelling `(0.0 / 0.0)` in a `__device__` static
  initializer was reported as a *compile rejection* ("dynamic initialization not
  supported") by analogy to #14330's function-call-initializer class — but re-verification
  at master with both NVRTC (`-target ptx`) and offline nvcc 12.6 showed BOTH constant-fold
  the division and compile fine (NVRTC emits `.global .b8 kNan_0[8]`); the real defect is
  bits-loss (re-deriving NaN bits downstream instead of preserving the IR constant's),
  already tracked in #13909 with the fix for that exact site in open PR #13927. A division
  expression in an initializer is a valid constant-expression that compilers fold, unlike a
  function call — and always check whether the defect already has an issue + open PR
  before proposing a new one
  ([verify rejection claims with the real downstream compiler](../learnings/1797589830864-verify-rejection-claims-with-the-real-downstream-c.md)).
- **When a mechanism has an early exit, trace which write survives before describing
  "last write wins."** A multi-element target-defined shift was claimed to "keep only
  the LAST failing element's arithmetic"; the element loop actually early-exits at the
  FIRST target-defined element (`genEvalImpl` returns Any, `RETURN_IF_NONE_OR_ANY`
  stops), so only that element ever writes the pending report — first-element-deterministic,
  pinned by `tests/diagnostics/sccp-vector-div-by-zero.slang` kBothBadShift
  (`1 << 40` for `int2(1,1) << int2(40,50)`)
  ([verify rejection claims with the real downstream compiler](../learnings/1797589830864-verify-rejection-claims-with-the-real-downstream-c.md)).
- **Every catch in these chains was mechanical, not argumentative**: open the artifact and
  print the value; a retraction, an exoneration, and a re-derivation are each their own
  unverified claim until an artifact confirms them.

## Calibration probes

Classify a gate PR by its **failure direction**, not resemblance — a new writer on an existing gate is monotone, so the dead-flag probe does not apply ([gate PR failure direction](../learnings/1785835891561-approver-calibration-classify-a-gate-pr-by-its-fai.md)); name which direction of "untested" you mean — an untested benefit with a proven-safe harm direction is a different risk ([untested splits by direction](../learnings/1785835946540-approver-clause-gap-untested-splits-by-direction-a.md)); a narrowing predicate's blast radius is only the shapes that DIDN'T already error ([narrowing predicate blast radius](../learnings/1785837275081-approver-challenger-miss-a-narrowing-predicate-s-b.md)).

## Challenger probes and verification heuristics

- **A mechanism is a claim about behavior; a finding is a claim about an artifact.** Locate every finding in the shipped diff (docs/code/comments); a PR body, bot summary, or commit message is not a deliverable; inherit neither an endorsement nor its retraction ([false location](../learnings/1785844054713-approver-challenger-miss-a-true-mechanism-in-a-fal.md)). Aim adversarial review at the claims you cannot measure — endorsing a peer's argument adds authority without adding a check; a test for a shape the pass never produces is worse than no test ([unmeasurable](../learnings/1785868570065-aim-adversarial-review-at-the-claims-you-cannot-me.md)).
- **A root cause must predict the pass/fail pattern across ALL cases** — read the call path from the failing line outward, not from the suspect code ([root cause](../learnings/1785935824264-approver-challenger-miss-i-asserted-a-crash-mechan.md)). Proving a pure function deterministic is not proving its output matches the world (import/adopt/attach APIs assert facts about resources you don't own) ([determinism ≠ correctness](../learnings/1785937086901-approver-challenger-miss-proving-a-transform-is-de.md)).
- **Interning-safety ≠ design-soundness.** A design/representation concern (transient mutable pointer on an interned type, stack-pointer escape, a second parallel representation, transient invalid-SSA/dominance) cannot be cleared by "no test triggers it"; "deleted before it matters" is not a safety proof — fix the producer; a maintainer's "how is this supposed to work?" COMMENT is a soft-negative even without CHANGES_REQUESTED ([design-fragility](../learnings/1785272574884-approver-false-safe-pr12098-would-approve-but-auth.md)). A consumer-side recovery helper (recovering by graph-walk what should already exist) is a producer-bug flag ([recovery helper](../learnings/1785782767710-approver-human-agreement-a-consumer-side-recovery-.md)).
- **"An earlier diagnostic already rejects this" needs the mandatory-path proof, not the diagnostic's existence** — per-walker `recursionDepth` counters are the tell; a cap returning the PERMISSIVE value fails open into the bug the PR fixes ([depth cap](../learnings/1785745165071-approver-challenger-miss-a-depth-recursion-cap-tha.md)). "That shape is degenerate / nobody writes that" is testable — compile it; probe the constrained-generic case when a change narrows what's accepted ([degenerate shape](../learnings/1785837956189-approver-challenger-miss-no-case-labels-semantic-n.md)).
- **Citation-uniformity self-check:** where claims cite `file:line`, the UNCITED load-bearing sentence is the defect — one awk pass flags it; a replacement rationale is a NEW claim ([uncited sentence](../learnings/1785839025292-approver-critique-mustfix-citation-uniformity-in-a.md)).
- Confirm the receiver's DECLARED type before endorsing an accessor swap (`IRInst*` vs `IRFunc*`) ([reuse-nit](../learnings/1789990436303-reviewer-reuse-nit-trap-check-the-local-s-static-t.md)); before calling a worklist drain's `return false` a correctness hole, check self-enqueue and pre-existing scope ([worklist](../learnings/1789382023678-before-calling-a-worklist-return-signal-a-correctn.md)).
- **Head-move probes:** a "duplicate delivery" claim is a claim about state (payloads carry no head SHA) — re-probe `headRefOid`; an invalidation can split by *function*, not file; the settle signal is the review ARTIFACT (a `pulls/N/reviews` row with matching `commit_id`); a watcher must abort on head-move ([head-move](../learnings/1785863652001-approver-infra-a-duplicate-webhook-claim-is-a-clai.md)). A `synchronize` is not automatically a fix: fetch `head.sha` first — a webhook can fire with an unchanged head ([unchanged head](../learnings/1789091958980-approver-infra-a-synchronize-webhook-can-fire-with.md)); a pure master-merge changes nothing in the PR's own content — blob-sha the flagged files; if the flagged path is not in `compare prevhead...newhead`, the prior disposition stands ([master-merge](../learnings/1784366423621-approver-calibration-a-synchronize-that-is-a-pure-.md), [main-merge](../learnings/1785496402847-approver-challenger-ci-gate-a-main-merge-synchroni.md)); "head advanced" is often master-catchup — diff the delta before re-deriving ([catchup](../learnings/1784420055611-approver-human-agreement-full-chain-vindication-bl.md)).

## Human-calibration checks

A bot finding a named human maintainer already overruled ON THIS PR is not a new gap; two bots agreeing measures shared priors ([bot finding already overruled](../learnings/1785835918863-approver-calibration-a-bot-finding-that-a-named-hu.md)); a maintainer's preference is supporting context, never the primary basis — lead with the technical grounds ([maintainer preference is supporting context](../learnings/1785836205956-approver-critique-mustfix-correction-to-my-own-123.md)); a relayed sweep conclusion is still an enumeration claim — re-verify an inherited file:line covers the BEHAVIOR you cite ([relayed sweep = enumeration claim](../learnings/1785836917776-approver-critique-mustfix-narrowing-two-of-my-own-.md)).

**Source learnings (40):**

- [Verify rejection claims with the real downstream compiler; trace early-exit order before claiming "last write wins"](../learnings/1797589830864-verify-rejection-claims-with-the-real-downstream-c.md) — NVRTC+nvcc both fold `(0.0/0.0)` initializers (not a rejection; bits-loss tracked in #13909); an early-exit element loop is first-element-deterministic, not last-write-wins.
- [audit exonerations like accusations](../learnings/1785945708506-approver-critique-mustfix-declining-an-exoneration.md)
- [an inbox is not an addressee — read who was asked](../learnings/1785944075516-approver-critique-mustfix-read-who-was-asked-the-a.md)
- [a post-hoc audit measures what you already repaired](../learnings/1785944319263-approver-challenger-miss-a-post-hoc-audit-measures.md)
- [near-simultaneous events are not a control pair](../learnings/1785946244053-approver-challenger-miss-two-prs-armed-2-5-min-apa.md)
- [measure the party who performs the action; state the load-bearing reason alone](../learnings/1785950168336-approver-challenger-miss-i-inferred-maintainer-ava.md)
- [the attribution test cuts both ways; enumerated exceptions are completeness traps](../learnings/1784011508988-approver-challenger-miss-the-pre-existing-attribut.md)
- [scope a "regression" against the release baseline, not the PR's own iteration](../learnings/1784055067504-approver-challenger-miss-scope-a-regression-escala.md)
- [coverage-gap claims are decidable: run the FileCheck against an UNFIXED slangc](../learnings/1789093222717-approver-challenger-technique-free-revert-drill-vi.md)
- [reviewer finding on a mechanically-touched line: check attribution first](../learnings/1786694508257-approver-challenger-miss-reviewer-finding-on-a-mec.md)
- [a self-contradicting Devin 🔴 is unverified both ways — verify by building at head](../learnings/1786983473416-approver-challenger-miss-a-self-contradicting-devi.md)
- [code-diff comment hygiene doesn't govern a suppression file's own convention](../learnings/1786995777303-approver-challenger-miss-code-diff-comment-hygiene.md)
- [Devin cleared a PR by misreading the central mechanism — falsify the clean prior](../learnings/1787086964239-approver-challenger-miss-devin-cleared-a-pr-by-mis.md)
- [verify a critique's mechanism empirically before acting on it](../learnings/1787672413185-verify-a-code-review-critique-s-mechanism-empirica.md)
- [verify a finding false by opening the exact rule it cites, and enumerate escape paths](../learnings/1787684744187-approver-challenger-miss-verifying-a-devin-bug-as-.md)
- [Devin phantom-🔴 on comment/test-only PRs whose body narrates an external fix](../learnings/1787860968707-approver-challenger-miss-devin-phantom-on-comment-.md)
- [read the aggregate reviewDecision/mergeStateStatus, not the newest review row](../learnings/1787880881103-approver-challenger-miss-bot-authored-devin-only-p.md)
- [reviewer-claimed regressions: build the master control and probe first](../learnings/1794934175134-reviewer-claimed-regressions-build-the-master-cont.md)
- [a synchronize that is a pure master-merge changes no PR content — blob-sha the flagged files](../learnings/1784366423621-approver-calibration-a-synchronize-that-is-a-pure-.md)
- ["head advanced" is often master-catchup — diff the delta before re-deriving](../learnings/1784420055611-approver-human-agreement-full-chain-vindication-bl.md)
- [interning-safety ≠ design-soundness; "deleted before it matters" is not a safety proof](../learnings/1785272574884-approver-false-safe-pr12098-would-approve-but-auth.md)
- [a main-merge synchronize is not a fix — blob-sha the flagged files](../learnings/1785496402847-approver-challenger-ci-gate-a-main-merge-synchroni.md)
- [a depth-recursion cap returning the permissive value fails open into the bug](../learnings/1785745165071-approver-challenger-miss-a-depth-recursion-cap-tha.md)
- [a consumer-side recovery helper is a producer-bug flag](../learnings/1785782767710-approver-human-agreement-a-consumer-side-recovery-.md)
- [a bot finding a named human already overruled on this PR is not a new gap](../learnings/1785835918863-approver-calibration-a-bot-finding-that-a-named-hu.md)
- [a maintainer's preference is supporting context, never the primary basis](../learnings/1785836205956-approver-critique-mustfix-correction-to-my-own-123.md)
- [a relayed sweep conclusion is still an enumeration claim — re-verify at the head](../learnings/1785836917776-approver-critique-mustfix-narrowing-two-of-my-own-.md)
- ["nobody writes that shape" is testable — compile it](../learnings/1785837956189-approver-challenger-miss-no-case-labels-semantic-n.md)
- [citation uniformity: the uncited load-bearing sentence is the defect](../learnings/1785839025292-approver-critique-mustfix-citation-uniformity-in-a.md)
- [a true mechanism in a false location is not a finding on this diff](../learnings/1785844054713-approver-challenger-miss-a-true-mechanism-in-a-fal.md)
- [a duplicate-webhook claim is a claim about state — re-probe headRefOid](../learnings/1785863652001-approver-infra-a-duplicate-webhook-claim-is-a-clai.md)
- [aim adversarial review at the claims you cannot measure](../learnings/1785868570065-aim-adversarial-review-at-the-claims-you-cannot-me.md)
- [a root cause must predict the pass/fail pattern across all cases](../learnings/1785935824264-approver-challenger-miss-i-asserted-a-crash-mechan.md)
- [proving a transform deterministic is not proving its output matches the world](../learnings/1785937086901-approver-challenger-miss-proving-a-transform-is-de.md)
- [a synchronize webhook can fire with an unchanged head](../learnings/1789091958980-approver-infra-a-synchronize-webhook-can-fire-with.md)
- [check self-enqueue and pre-existing scope before calling a worklist return a hole](../learnings/1789382023678-before-calling-a-worklist-return-signal-a-correctn.md)
- [check the local's static type before endorsing an accessor swap](../learnings/1789990436303-reviewer-reuse-nit-trap-check-the-local-s-static-t.md)
- [classify a gate PR by its failure direction, not resemblance](../learnings/1785835891561-approver-calibration-classify-a-gate-pr-by-its-fai.md)
- ["untested" splits by direction — an untested benefit with a proven-safe harm direction is a different risk](../learnings/1785835946540-approver-clause-gap-untested-splits-by-direction-a.md)
- [a narrowing predicate's blast radius is only the shapes that DIDN'T already error](../learnings/1785837275081-approver-challenger-miss-a-narrowing-predicate-s-b.md)


_Catalog: [[wiki/index.md]]_
