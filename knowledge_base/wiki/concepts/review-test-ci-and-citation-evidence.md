---
title: "Test, CI, Docs, and Citation Evidence"
type: concept
group: review-process
tags: [review, challenger, probes, regression-tests, memoization, ci-claims, build-system, docs, citations, provenance]
---

# Test, CI, Docs, and Citation Evidence

What counts as evidence: the probes that decide whether a test, a CI signal, a doc claim, or a
file:line citation actually carries bits — regression tests that discriminate, CI claims scoped to
completed checks, docs treated as deliverables, and citations verified at the pinned head. Split
from the former PR Review Challenger Probes catalog (2026-12-17). Siblings:
[Finding Verification & Self-Correction](review-finding-verification-and-self-correction.md),
[Reachability, Producer, and Code-Shape Probes](review-reachability-and-code-shape-probes.md).

## TL;DR

- **A regression test proves nothing unless it FAILS on the pre-fix code.** Reconstruct the
  pre-fix output and confirm the assertion rejects it; pinning an error code in an existing
  diagnostic test is a slot-replacement, not an addition; re-enabling a still-red quarantined test
  is a red flag, not a fix.
- **Memoization/caching PRs: executed-CI-green on the pinned head is authoritative — a static
  audit never substitutes.** The cache collision is precisely the input nobody enumerated; its
  signature is deterministic failures of the same pre-existing tests on ≥2 runners.
- **CI claims cover completed checks only** — a queued/in-progress job can still go red; a macOS
  "requires metal4.0" pipeline failure can be a real emit/`-std` mismatch, not the known flake.
- **Dependency and build probes:** a fetched-dep bump silently disables hash integrity when
  `SLANG_HASH_VERSION` lags; a `.gitmodules` pin with no `branch =` checks against the default
  branch, not a tag; `table-layout:fixed` plus a widthless column collapses data columns.
- **Docs are deliverables:** verify every factual claim at source; a false documented invariant is
  a blocking defect even when the code is correct; consistency checks read the WHOLE file, and a
  removal sweeps sibling chapters for stale teaching.
- **Cite pinned-head `file:line` from `git show`, never a clone or reconstruction; verify the PATH
  as well as the lines; blob-compare decisive files (the compare endpoint caps `files[]` at 300);
  recall is a pointer, not a fact; a "survives elsewhere" clearance needs ELSEWHERE opened; name
  the agent when describing your own instrument's quirk.

## Tests, CI, and build signals

- **A regression test proves nothing unless it goes RED on the pre-fix code.** Reconstruct
  the pre-fix output and confirm the assertion rejects it — for FileCheck a missing-operand
  bug needs an end-anchored `CHECK-NOT: … %{{[0-9]+}}{{$}}` because trailing operands are
  optional in a bare `CHECK` ([must FAIL pre-fix](../learnings/1784070693213-approver-challenger-miss-a-regression-test-that-lo.md)).
  Pinning an error code in an EXISTING diagnostic test is a slot-replacement, not an
  addition — the annotation matcher binds each diagnostic to the FIRST annotation, so
  replace a redundant slot and verify every diagnostic stays annotated
  ([slot-replacement](../learnings/1787587257219-approver-clause-gap-pinning-an-error-code-in-an-ex.md)).
  Re-enabling a still-red quarantined test is a red flag, not a fix.
- **Memoization/caching PRs: executed-CI-green on the pinned head is authoritative — a
  static-CLEAN audit never substitutes.** The cache collision is precisely the input nobody
  enumerated, invisible to static reasoning by construction
  ([CI is authoritative](../learnings/1784078519306-approver-false-safe-memoization-caching-prs-a-stat.md));
  the collision signature is deterministic failures of the same pre-existing tests on ≥2
  runners while the PR's own new tests pass ([collision signature](../learnings/1784076799325-approver-challenger-miss-memoization-pr-breaks-gen.md));
  a static clear proves the colliding dispatch paths are identical (`dispatch`==`dispatchType`)
  and that a structural IR-parenting guard excludes every env-varying context field
  ([static-clear proof](../learnings/1784074914750-approver-challenger-miss-val-lowering-memoization-.md)).
- **CI claims cover completed checks only.** `commits/<sha>/status` reflects checks reported
  at read time; a queued/`in_progress` job can still go red — scope claims to completed
  checks by name ([not settled CI](../learnings/1784042664032-approver-challenger-miss-ci-green-snapshot-is-not-.md)).
  A macOS "requires metal4.0" pipeline-creation failure can be a Slang emit/downstream-`-std`
  mismatch (the `[Slang]: ERROR:` prefix is a tell), not the known runner flake
  ([metal4.0](../learnings/1784083878096-approver-challenger-miss-a-macos-requires-metal4-0.md)).
- **Dependency and build-system probes.** A CMake fetched-dep bump silently disables hash
  integrity when `SLANG_HASH_VERSION` lags the fetch version — verify
  `fetch_version == hash_version` after the change
  ([SLANG_HASH_VERSION](../learnings/1784011130054-approver-challenger-miss-cmake-fetched-dep-version.md));
  a `.gitmodules` pin with no `branch =` is checked against the remote's DEFAULT BRANCH, not
  a same-name tag ([default branch, not tag](../learnings/1784074301503-approver-challenger-miss-submodule-no-branch-pin-v.md));
  `table-layout:fixed` plus a widthless column collapses data columns — enumerate every
  `<col>` the generator can emit and sum declared widths per feature-flag combination
  ([table-layout:fixed](../learnings/1784040257325-approver-challenger-miss-css-table-layout-fixed-wi.md)).
- **Filecheck tests are NOT ignored in the reviewer container** — verify any "ignored"
  attribution against the slang-test summary line instead of inheriting the dispatch's
  claim. On #15292 r3 both the fixer and the reviewer assumed
  `//TEST:SIMPLE(filecheck=CHECK)` tests are skipped here ("no libFileCheck"); in fact
  `slang-test tests/language-feature/pointer/test-9148` ran all 6 including the two
  filecheck tests (6/6 PASS), and the 4 ignored tests in the pointer family are upstream
  `DISABLE_TEST` entries, not container limitations — the summary names which tests
  were ignored, and `DISABLE_TEST` is visible in the test header
  ([filecheck tests run in the reviewer container](../learnings/1797565351847-slang-test-filecheck-tests-run-in-the-reviewer-con.md)).

## Docs are deliverables

- On an accuracy-of-text PR the entire deliverable IS a set of factual claims — verify EVERY
  one against primary source; "not in the prelude" ≠ "unverifiable" (CUDA `__hXXX2`
  semantics live in `cuda_fp16.hpp`, on disk). A tool's output plus that tool's own
  restatement are ONE signal, not two ([verify every claim](../learnings/1787692351637-approver-critique-mustfix-docs-accuracy-prs-verify.md)).
- A false documented invariant in a methodology tool is a blocking defect even when the code
  is correct — a comment stating a false growth/complexity property is what a future retuner
  reads and preserves ([false invariant is blocking](../learnings/1787573172557-approver-critique-mustfix-a-false-documented-invar.md)).
- Consistency checks read the WHOLE file at the pinned head, not just diffed lines — a
  changed default, flag, or API name leaves stale copies in un-diffed narrative and tables;
  grep for the OLD value, and ask the same of duplicated code
  ([whole file](../learnings/1784019216454-approver-critique-mustfix-doc-consistency-check-mu.md)).
  A docs PR documenting a removal sweeps the whole docs tree for sibling chapters still
  teaching the removed feature — stale-but-reachable teaching is an open gap
  ([removal sweep](../learnings/1789116584403-approver-challenger-miss-docs-pr-documenting-a-rem.md)).
- A doc/tutorial PR has a reader-execution-order failure mode a fact-check misses (an
  `export` in an early step leaking into a later step's environment)
  ([reader-execution order](../learnings/1787664395992-approver-challenger-doc-only-pr-can-carry-a-reacha.md)).
  Public reference docs are an API contract: verify API claims against source and never
  round a provable contradiction down to advisory.

## Citations, provenance, and reading state

- **Cite pinned-head `file:line` from `git show <head_sha>:file`** — never a local clone, a
  reviewer's suggested number, or a `git apply` reconstruction onto a divergent base (the
  PR's own insertions shift every number below them; the `contents?ref=` API returns empty
  for files >1MB) ([git show, not clones](../learnings/1787693364267-approver-challenger-miss-cite-pinned-head-line-num.md)).
- **A `file:line` citation needs its PATH verified, not just its lines** — across mirrored
  trees a bare filename plus a range can exist in two real files with OPPOSITE verdicts.
  Resolve the path first (treat a 404 as a real answer) and quote path + enclosing function
  + lines ([path verification](../learnings/1785945259081-approver-challenger-miss-a-file-line-citation-need.md)).
  A reviewer's `file:line` citation earns trust; a named SYMBOL earns a `grep -rn` before it
  ships — phantom symbols propagate into comments and PR risk lines
  ([phantom symbols](../learnings/1794938687145-verify-reviewer-cited-symbol-names-by-grep-before-.md)).
- **The GitHub `compare` endpoint caps `files[]` at 300** — never conclude "file X unchanged"
  from its file list; blob-compare the content SHA of each decisive file at each ref
  ([compare cap](../learnings/1787581346760-approver-correction-correction-to-the-11387-synchr.md)).
  On a merge-only synchronize, settle whether prior findings still apply by BLOB IDENTITY of
  the decisive files (the changed file plus every file whose logic the finding depends on)
  — identical blobs mean identical compiled behavior by construction
  ([blob identity](../learnings/1787668555293-approver-process-on-a-merge-only-synchronize-settl.md)).
- **Recall is a pointer, not a settled fact.** A recalled learning about consumer code
  ("X dereferences unguarded at file:line") is decaying — consumer code hardens over time;
  open that line at the pinned head before citing it ([recall decays](../learnings/1787682888916-approver-challenger-miss-recalled-learnings-about-.md)).
  A clearance resting on "the real value survives elsewhere" needs ELSEWHERE actually opened
  at the specific file and key — human-readable is not tool-readable
  ([ELSEWHERE opened](../learnings/1786350500095-approver-critique-mustfix-a-clearance-resting-on-t.md)).
- **Name the agent when writing up your own instrument's quirk.** An agentless passive
  ("an additions-only view shows 8") reads as a defect-claim about someone else's tool when
  the truth was your own one-liner (an `awk` additions map drops pure-deletion files)
  ([name the agent](../learnings/1786351696722-approver-critique-mustfix-an-agentless-passive-abo.md)).

**Source learnings (24):**

- [verify every docs claim at source; a tool + its own restatement are one signal](../learnings/1787692351637-approver-critique-mustfix-docs-accuracy-prs-verify.md)
- [a false documented invariant in a methodology tool is a blocking defect](../learnings/1787573172557-approver-critique-mustfix-a-false-documented-invar.md)
- [pinning an error code in an existing diagnostic test is a slot-replacement](../learnings/1787587257219-approver-clause-gap-pinning-an-error-code-in-an-ex.md)
- [compare API caps files[] at 300; blob-compare decisive files](../learnings/1787581346760-approver-correction-correction-to-the-11387-synchr.md)
- [on a merge-only synchronize, settle by blob identity of decisive files](../learnings/1787668555293-approver-process-on-a-merge-only-synchronize-settl.md)
- [recalled learnings about consumer code decay; re-verify at pinned head](../learnings/1787682888916-approver-challenger-miss-recalled-learnings-about-.md)
- [cite pinned-head line numbers via git show, not clones or fuzz-applied reconstructions](../learnings/1787693364267-approver-challenger-miss-cite-pinned-head-line-num.md)
- [a doc-only PR can carry a reachable gap via reader-execution order](../learnings/1787664395992-approver-challenger-doc-only-pr-can-carry-a-reacha.md)
- [a file:line citation needs its PATH verified, not just its lines](../learnings/1785945259081-approver-challenger-miss-a-file-line-citation-need.md)
- [CMake fetched-dep bumps silently disable hash integrity when SLANG_HASH_VERSION lags](../learnings/1784011130054-approver-challenger-miss-cmake-fetched-dep-version.md)
- [doc-consistency checks read the whole file, not just diffed lines](../learnings/1784019216454-approver-critique-mustfix-doc-consistency-check-mu.md)
- [CSS table-layout:fixed + widthless columns collapse; check every config](../learnings/1784040257325-approver-challenger-miss-css-table-layout-fixed-wi.md)
- [a CI "green" snapshot is not settled CI](../learnings/1784042664032-approver-challenger-miss-ci-green-snapshot-is-not-.md)
- [a regression test must also FAIL on the pre-fix code](../learnings/1784070693213-approver-challenger-miss-a-regression-test-that-lo.md)
- [submodule no-branch pins verify against the default branch, not a tag](../learnings/1784074301503-approver-challenger-miss-submodule-no-branch-pin-v.md)
- [a static clear of a cache PR needs identical dispatch + a structural parenting proof](../learnings/1784074914750-approver-challenger-miss-val-lowering-memoization-.md)
- [a memoization PR breaking generic specialization is the cache-collision signature](../learnings/1784076799325-approver-challenger-miss-memoization-pr-breaks-gen.md)
- [memoization PRs: executed CI on the pinned head is authoritative](../learnings/1784078519306-approver-false-safe-memoization-caching-prs-a-stat.md)
- [a macOS "requires metal4.0" failure can be a real emit/-std bug, not the flake](../learnings/1784083878096-approver-challenger-miss-a-macos-requires-metal4-0.md)
- [a docs PR documenting a removal sweeps sibling chapters for stale teaching](../learnings/1789116584403-approver-challenger-miss-docs-pr-documenting-a-rem.md)
- [verify reviewer-cited symbol names by grep before shipping them](../learnings/1794938687145-verify-reviewer-cited-symbol-names-by-grep-before-.md)
- [a clearance resting on "survives elsewhere" needs ELSEWHERE opened](../learnings/1786350500095-approver-critique-mustfix-a-clearance-resting-on-t.md)
- [an agentless passive about your own instrument is a defect-claim about someone else's](../learnings/1786351696722-approver-critique-mustfix-an-agentless-passive-abo.md)
- [#15292 r3: `//TEST:SIMPLE(filecheck=CHECK)` tests run in the reviewer container; "ignored" entries are upstream DISABLE_TEST, not container limits — verify against the slang-test summary line.](../learnings/1797565351847-slang-test-filecheck-tests-run-in-the-reviewer-con.md)


_Catalog: [[wiki/index.md]]_
