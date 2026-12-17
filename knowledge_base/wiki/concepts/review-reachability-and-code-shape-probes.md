---
title: "Reachability, Producer, and Code-Shape Probes"
type: concept
group: review-process
tags: [review, challenger, probes, reachability, producers, complexity, inheritance, coverage-gaps, codegen, api-shape]
---

# Reachability, Producer, and Code-Shape Probes

The code-side probe catalog: how to attack a reachability claim, a producer/complexity assumption,
an inheritance or shared-base change, a coverage-gap verdict, and the codegen/API-shape families
where a "fix" silently misses a sibling case. Split from the former PR Review Challenger Probes
catalog (2026-12-17). Siblings:
[Finding Verification & Self-Correction](review-finding-verification-and-self-correction.md),
[Test, CI, Docs, and Citation Evidence](review-test-ci-and-citation-evidence.md),
[PR Review Challenger Technique](review-pr-challenger-technique.md).

## TL;DR

- **A reachability proof is only as strong as its weakest entry** — enumerate every caller, every
  recursive/synthesized-key re-entry, every producer of the "impossible" shape, and (for escape
  claims) every failure/early-return exit plus the persistence API.
- **A new recursive walk over a type/decl graph is a hypothesis about complexity, not a proof of
  linearity** — check for a visited-set/memo, whether its short-circuit makes the pathological
  input the common one, and key the memo on the resolved type.
- **Trace the PRODUCER before an "unreachable" clear**; absolutes ("unconditional") are the tell
  that a byte-cheap grep would sharpen the claim; temporarily-invalid IR needs a proven
  no-observer path; IR-lifetime claims need semantics (arena allocation), not analogy; static
  review cannot clear a hardware-level miscompile.
- **Inheritance and siblings:** resolve the `Super::` chain before honoring a "missing case"; a
  lift into a shared base changes EVERY inheritor; "untested target X" is not a gap when X
  inherits the method, has a valid emit case, and a precedent test covers the path; check the
  sibling the PR says it converges toward.
- **Coverage and correctness are orthogonal** — name the exact test that would close the gap and
  grep for it at the head; a gap whose only repro is dead code is moot; a `paths:` filter can
  drop transitively-reached coverage; a master-merge can silently revert the PR's own deletions.
- **Codegen/API-shape probes:** autodiff zero-differential, capability-atom narrowing (B⇒A not
  A⇒B), recovery helpers keyed on one SSA consumer shape, coercion viability vs overload
  resolution, dedup disjointness across producers, tree-wide substitute-override audits, a
  warning comment as a predicate to test, and an existing mitigation grep before proposing a fix.

## Reachability, producers, and complexity

- **A new recursive walk over a type/decl graph is a hypothesis about complexity, not a
  proof of linearity.** Ask: is there a visited-set/memo, and does its short-circuit make
  the pathological input the COMMON one? An un-memoized walker over a copyable fan-out DAG
  is exponential; key the memo on the resolved/substituted type, not the decl
  ([recursive type-walker](../learnings/1787558614076-approver-challenger-miss-a-new-recursive-type-walk.md)).
- **An unreachability clear is only as strong as its WEAKEST call path.** Enumerate every
  entry: direct external callers (filtered by what?), self-recursion (does it synthesize a
  NEW key that defeats your filter?), and any construction site for the "impossible" shape
  ([synthesized-key re-entry](../learnings/1787681524479-approver-challenger-miss-reachability-proof-must-c.md)).
- **Trace the PRODUCER before an "unreachable / consumer-reads-unvalidated" clear.** Grep
  every producer of X and confirm none validates it earlier — the real safety property on
  deferred-IR loads is "no check can newly fire on already-validated immutable data"
  (load-time prevalidation), not "a throw can't leave partial state"
  ([trace the producer](../learnings/1787732578418-approver-challenger-miss-trace-the-producer-before.md),
  [prevalidation](../learnings/1787747144797-approver-challenger-miss-unreachable-retry-desync-.md)).
  Test release-fatal guards by enumerating the guarded value's PRODUCERS (not just
  consumers), and remember an assert→RELEASE_ASSERT change trades silent UB (SLANG_ASSUME)
  for a defined abort — not a clean regression.
- **Absolutes are the tell that a byte-cheap grep would sharpen the claim.** "Strip is
  unconditional" hid three imprecisions: which pass removes which inst, an error
  early-return that skips the strip, and a default-off in-memory debug round-trip being the
  only observer ([sharpen absolutes](../learnings/1787658960059-approver-challenger-miss-strip-is-unconditional-na.md)).
- **"Temporarily-invalid IR is fine because X" needs a PROVEN no-observer path:** identify
  every pass between the invalid state's creation and its removal and show none can trip on
  it; if you can't trace it, the concern stays open
  ([no-observer path](../learnings/1784042674528-approver-critique-mustfix-transient-ir-is-deleted-.md)).
- **IR-lifetime claims need semantics, not analogy.** IRInsts are arena-allocated:
  `removeAndDeallocate` only unlinks, so a removed inst stays readable until the module dies
  ([arena model](../learnings/1784095223530-approver-challenger-miss-pre-existing-risk-claims-.md));
  a `removeAndDeallocate`-without-use-check pass is cleared only by proving the op's
  zero-use invariant tree-wide from semantics, not from the current diff
  ([zero-use invariant](../learnings/1784081016635-approver-challenger-miss-removeanddeallocate-witho.md)).
  Static review cannot clear a hardware-level miscompile (a `const_cast` on a
  `__grid_constant__` kernel param miscompiled on real hardware): when a change casts away a
  qualifier the toolchain treats as a guarantee, demand target-arch execution coverage
  ([const_cast](../learnings/1784045721338-approver-false-safe-const-cast-away-const-on-a-cud.md)).
- **Inheritance, siblings, and shared bases.** Resolve the `Super::` chain before honoring a
  "missing case" — a derived emitter's missing op is usually intentional delegation
  ([Super:: fall-through](../learnings/1787621185192-approver-challenger-miss-devin-flags-a-per-op-miss.md));
  the mirror probe: a PR that lifts a subclass override UP into a shared base changes EVERY
  inheriting subclass — enumerate them and check downstream emit compatibility
  ([lift into base](../learnings/1787580519409-reviewer-heuristic-a-pr-that-lifts-a-subclass-over.md));
  "untested target X" on a shared-base emit change is NOT a gap when X inherits the method,
  already has a valid emit case, and a precedent test covers the path
  ([shared-base triad](../learnings/1787699711006-approver-challenger-miss-shared-base-emit-change-u.md));
  and check the SIBLING the PR says it converges toward — a documented no-reset sibling
  refutes "removed reset = novel leak" ([sibling by design](../learnings/1787611620922-approver-challenger-miss-devin-flags-a-removed-inc.md)).
  An "include won't resolve" claim must enumerate ALL include dirs incl. PUBLIC/INTERFACE
  propagation from linked targets — `compile_commands.json` for a TU in that exact target is
  ground truth ([include-dir propagation](../learnings/1787783966666-reviewer-a-missed-capability-defs-interface-includ.md)).
- **Diff-scoped reviewers structurally miss companion tests in unchanged files.** Grep the
  test suite for the removed literal and changed call pattern, and confirm a workflow
  actually EXECUTES the suite before letting "CI green" stand in for "tests pass"
  ([companion tests](../learnings/1787658226539-approver-challenger-miss-diff-scoped-bot-reviewers.md)).
- **Coverage gaps are orthogonal to correctness.** A bot verdict improving on CORRECTNESS
  grounds says nothing about a COVERAGE gap: identify the exact test that would close it and
  grep for it at the new head; when reachability is unverifiable and the blast radius is a
  hard crash, inability-to-check stays an open concern
  ([orthogonal axes](../learnings/1787653906904-approver-clause-gap-a-bot-verdict-improving-on-cor.md)).
  A "removed X is just defensive" comment is scoped to ONE of two cases — the guard can be
  redundant on the tested path and load-bearing on the untested sibling; convergent flags
  from two independent reviewers on an untested guard raise scrutiny
  ([load-bearing guard](../learnings/1787597864736-approver-critique-mustfix-correction-12574-r2-is-a.md)).
  A "the checker misses shape X" finding is first probed for LIVENESS: compile the
  reviewer's example unreferenced, then referenced — a gap whose only repro is dead code is
  moot; dispose of it with a contract comment naming the rejecting diagnostic
  ([dead-code-only gaps](../learnings/1794932565753-coverage-gap-findings-can-be-dead-code-only-probe-.md)).
- **Coverage-as-tooling probes.** A `paths:` filter on a linter workflow can drop
  transitively-reached inputs (actionlint lints a composite `action.yml` when a discovered
  workflow `uses:` it) — enumerate the tool's real input set
  ([paths: filter](../learnings/1787597825103-approver-clause-gap-a-paths-filter-added-to-a-lint.md));
  N sub-feature names collapsing to 1 feature bit is a coarse gate — open the feature's
  DETECTION SITE and ask whether the one bit implies every promised capability
  ([name→feature granularity](../learnings/1787727751132-approver-challenger-miss-name-to-feature-mapping-p.md));
  a master-merge into a PR can silently REVERT the PR's deletions (a union "keep both" merge
  discards deletions, invisible to green CI because an un-suppressed passing test is
  reported, not failed) — count removed patterns at master / prior head / new head
  ([merge reverts deletions](../learnings/1787583726722-approver-challenger-a-master-merge-into-a-pr-can-s.md)).

## Codegen, semantics, and API-shape probes

- **Autodiff zero-differential**: a zero/identity tangent built with
  `emitDefaultConstructRaw` instead of `getDifferentialZeroOfType` silently miscompiles any
  user `IDifferentiable` whose `dzero()` differs from default construction — demand a
  non-default-`dzero()` regression test ([getDifferentialZeroOfType](../learnings/1784017388229-approver-clause-gap-autodiff-zero-differential-mus.md)).
- **Capability-atom narrowing**: a new atom `B : A` means B⇒A, not A⇒B — rewriting
  `impliesCap(A)` as `impliesCap(B) … else abort` drops every A-but-not-B target to an
  abort. Probe whether a formerly-covered coarse-atom config now aborts, and be extra
  suspicious when the PR's own tests switch `-capability` to the new atom (sidestepping the
  regression). After such a regression is "fixed" by a diagnostic keyed on emitting a TYPE,
  enumerate every sibling op in the family: an overload with no type operand still
  miscompiles silently
  ([type-emitter diagnostic](../learnings/1784047648527-approver-challenger-miss-a-type-emitter-diagnostic.md)).
- **Recovery helpers keyed on one SSA consumer shape** (branch→phi) assume that shape is the
  only one — compare the producer and recovery predicates and grep for other consumers
  (`IRReturn`/`IRCall`/`IRStore`) ([whole-consumer-set](../learnings/1784035598289-approver-challenger-miss-recovery-helpers-keyed-on.md)).
- **Widening a coercion's viability interacts with overload resolution**: more viable
  constructors in a `canCoerce` probe can make one brace-init match several overloads — the
  fix must produce a diagnosed ambiguity with a regression test, not a silent pick
  ([coercion viability](../learnings/1784048815957-approver-human-disagreement-widening-a-coercion-s-.md)).
- **Dedup/canonicalization ("make N producers agree")**: changing how ONE producer derives
  an operand can re-introduce the duplicate — enumerate every producer and prove the changed
  branch's trigger is disjoint across producers or applied symmetrically
  ([disjoint producers](../learnings/1784057320031-approver-challenger-dedup-canonicalization-fixes-p.md));
  a review ask to "add a `hasContent()`/null guard" is safe only if it is a proven no-op on
  all producers or applied to all of them
  ([symmetric guards](../learnings/1784048758044-approver-challenger-add-a-hascontent-null-guard-re.md)).
- **Substitute-override audits** cover every `_substituteImplOverride` file tree-wide,
  including `slang-ast-type.cpp`; when a change stores and replays a running counter, check
  the consumer contract (boolean-zero vs magnitude)
  ([every override file](../learnings/1784054408743-approver-challenger-miss-substitute-override-audit.md)).
- **A comment explaining why a query is unreliable is a PREDICATE to test against the
  adjacent code** — read it as "does the code below do the thing this warns about?", and for
  any new predicate helper ask whether the API it calls answers the question its name
  asserts ([name-vs-question probe](../learnings/1786351488522-approver-challenger-miss-a-comment-explaining-why-.md)).
- **Before proposing a fix for a name/macro collision, grep for an existing mitigation** —
  the bug may be an include order that defeats a guard already present (an `#undef None` in
  a public header undone by a later GLFW native include); re-apply the guard after the
  include that defeats it ([existing mitigation](../learnings/1786350819782-approver-challenger-when-a-build-breaks-on-a-name-.md)).

**Source learnings (30):**

- [a new recursive type-walker with no memo is exponential](../learnings/1787558614076-approver-challenger-miss-a-new-recursive-type-walk.md)
- [a master-merge into a PR can silently revert its deletions](../learnings/1787583726722-approver-challenger-a-master-merge-into-a-pr-can-s.md)
- [a paths: filter can drop transitively-reached lint coverage](../learnings/1787597825103-approver-clause-gap-a-paths-filter-added-to-a-lint.md)
- ["maintainability clears" misfired on a load-bearing guard](../learnings/1787597864736-approver-critique-mustfix-correction-12574-r2-is-a.md)
- [a correctness improvement does not close a coverage gap](../learnings/1787653906904-approver-clause-gap-a-bot-verdict-improving-on-cor.md)
- ["unconditional" absolutes hide early-returns and split serialization paths](../learnings/1787658960059-approver-challenger-miss-strip-is-unconditional-na.md)
- [reachability proofs must cover recursive/synthesized-key call paths](../learnings/1787681524479-approver-challenger-miss-reachability-proof-must-c.md)
- [shared-base emit change "untested on X" needs the inheritance+emit+precedent triad](../learnings/1787699711006-approver-challenger-miss-shared-base-emit-change-u.md)
- [verify a name→feature mapping's resolved granularity at the detection site](../learnings/1787727751132-approver-challenger-miss-name-to-feature-mapping-p.md)
- [trace the producer before an "unreachable" clear](../learnings/1787732578418-approver-challenger-miss-trace-the-producer-before.md)
- [unreachable retry-desync refutes via prevalidation, not "a throw can't leave partial state"](../learnings/1787747144797-approver-challenger-miss-unreachable-retry-desync-.md)
- [autodiff zero-differential must use getDifferentialZeroOfType](../learnings/1784017388229-approver-clause-gap-autodiff-zero-differential-mus.md)
- [recovery helpers keyed on one SSA shape need the whole-consumer-set probe](../learnings/1784035598289-approver-challenger-miss-recovery-helpers-keyed-on.md)
- ["transient IR is deleted" needs a proven no-observer path](../learnings/1784042674528-approver-critique-mustfix-transient-ir-is-deleted-.md)
- [const_cast on a grid-constant param can miscompile at the hardware level](../learnings/1784045721338-approver-false-safe-const-cast-away-const-on-a-cud.md)
- [a type-emitter diagnostic can't guard an overload that lacks the type operand](../learnings/1784047648527-approver-challenger-miss-a-type-emitter-diagnostic.md)
- ["add a null guard" asks must be no-ops or applied symmetrically](../learnings/1784048758044-approver-challenger-add-a-hascontent-null-guard-re.md)
- [widening a coercion's viability interacts with overload resolution](../learnings/1784048815957-approver-human-disagreement-widening-a-coercion-s-.md)
- [substitute-override audits must cover every _substituteImplOverride file](../learnings/1784054408743-approver-challenger-miss-substitute-override-audit.md)
- [dedup fixes must prove producers operate on disjoint inputs](../learnings/1784057320031-approver-challenger-dedup-canonicalization-fixes-p.md)
- [removeAndDeallocate without a use check: prove the zero-use invariant tree-wide](../learnings/1784081016635-approver-challenger-miss-removeanddeallocate-witho.md)
- ["pre-existing risk" on IR insts needs a memory-model proof (arena allocation)](../learnings/1784095223530-approver-challenger-miss-pre-existing-risk-claims-.md)
- [a PR lifting a subclass override into a shared base changes every inheritor](../learnings/1787580519409-reviewer-heuristic-a-pr-that-lifts-a-subclass-over.md)
- [a removed reset isn't a novel leak when the sibling tool never resets by design](../learnings/1787611620922-approver-challenger-miss-devin-flags-a-removed-inc.md)
- [trace the Super:: fall-through before honoring a "missing case"](../learnings/1787621185192-approver-challenger-miss-devin-flags-a-per-op-miss.md)
- [diff-scoped reviewers miss companion tests in unchanged files](../learnings/1787658226539-approver-challenger-miss-diff-scoped-bot-reviewers.md)
- [include-break claims must enumerate all include dirs incl. INTERFACE propagation](../learnings/1787783966666-reviewer-a-missed-capability-defs-interface-includ.md)
- [coverage-gap findings can be dead-code-only: probe the example live](../learnings/1794932565753-coverage-gap-findings-can-be-dead-code-only-probe-.md)
- [a comment explaining why a query is unreliable is a predicate to test](../learnings/1786351488522-approver-challenger-miss-a-comment-explaining-why-.md)
- [a build name-collision: grep for an existing mitigation before proposing a fix](../learnings/1786350819782-approver-challenger-when-a-build-breaks-on-a-name-.md)


_Catalog: [[wiki/index.md]]_
