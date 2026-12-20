---
title: "Adjudicating PR, Bot, and Reviewer Claims"
type: concept
group: review-process
tags: [review, claims, bots, devin, adjudication, empirical-verification, freshness, direct-verification]
source_count: 25
---

# Adjudicating PR, Bot, and Reviewer Claims

Reading the claims a review consumes — PR bodies, bot findings, reviewer prose, docs — and
adjudicating them against authoritative state (the diff file list, the tool's source, a local
repro at the PR head) before they move a verdict. Split out of
[PR Review Challenger Technique](review-pr-challenger-technique.md), which keeps the probe
techniques; this page owns what to do with the claims other parties hand you.

## TL;DR

- Reviewer prose (Devin, CodeRabbit, humans) is a PRIOR, not a source of truth for what changed —
  reconcile claimed touched-files against `gh pr view --json files` before file-specific reasoning
  moves the decision.
- A red bug from ONE reviewer that the primary review missed deserves source-level verification:
  find where the tool constructs the filename/convention in source, cite file:line to clear or
  confirm it — never dismiss by intuition either.
- A Devin signal is the artifact on disk, not the subagent's return message — the fetch runs
  15-25 min and writes its result only at the end; wait on the artifact, not the reporter.
- Adjudicate Devin bugs empirically: local Release build of the PR head + tiny repro shaders +
  both-arms controls settles proof/disproof in minutes; codex can re-run the whole battery.
- Round mechanics: freshness-sweep the PR BODY alongside reviews/comments/head; verify findings
  at the PR head via a shallow `pull/<n>/head` fetch; re-attest after any post-approve edit.
- Late rounds with pins/comments-only deltas close by direct verification at head (probe matrix +
  rebuild + full battery, verification note as artifact) — ~25-40 min instead of ~2.5-3h of
  reviewer queueing.
- A verdict quoting a comment as "verified" must re-check each universal ("always"/"never") in it
  against the probe suite first.
- A public comment crediting reviewers is itself a claim: name only reviewers whose actual
  comment/review you have re-read on the live thread (bots like CodeRabbit auto-skip bot PRs with
  zero findings).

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

## Adjudicating Devin findings empirically

A Devin 🔴 "Bug" on a cross-platform filename/path is often a pattern-match false positive —
settle it in the tool's source, not by intuition. On #11977 Devin flagged `run-tutorial.ps1:129`
as "passing the wrong manifest file path on Windows"; slangc in fact names the sidecar by literal
concatenation of the `-o` output path + `.coverage-manifest.json` with no extension stripping
(`source/slang/slang-end-to-end-request.cpp:529`; `_getEntryPointPath` returns the `-o` value
verbatim), so `-o hello-coverage-kernel.dll` produces `hello-coverage-kernel.dll.coverage-manifest.json`
— exactly what the ps1 passes, symmetric with the PR-verified `run-tutorial.sh`. Verified-false
Devin filename bugs must be cleared with a file:line citation of the tool's naming code; and a red
bug raised by only ONE reviewer, which the head-matched primary review missed, deserves that
source-level verification before it drives a BLOCK
([Devin cross-platform filename bugs are often false positives](../learnings/1783935960085-approver-challenger-miss-devin-cross-platform-file.md)).
The same prior-not-truth rule applies to Devin's `## AI Analysis` narrative: on slang#12896 it
confidently described edits to `source/slang/slang-ir-insert-debug-value-store.cpp` and a
`debug-enum-locals.slang` test that are NOT in the PR's diff (`gh pr view --json files` reports 0
files under `source/`) — Devin was describing the wider branch history, and believing it would
have flipped the PR's class from "test/vendoring only" to "modifies a compiler IR pass". Always
reconcile a narrative's claimed touched-files against the authoritative files list and annotate
phantom references ("Devin narrative referenced X — NOT in this PR's diff") so the challenger
doesn't chase them
([Devin narrative can cite branch-history files absent from the diff](../learnings/1788944228525-approver-synthesis-devin-ai-analysis-narrative-can.md)).

When a Devin Bug needs proof or disproof, a local Release build of the PR head plus tiny repro
shaders settles it in minutes — with gotchas measured on 2026-12-18 (slang#14468 stack review):
`slangc file.slang -target cuda` emits only the prelude include unless you pass
`-entry <name> -stage compute` (an empty-but-successful compile makes timing measurements
meaningless); `-dump-ir-after <pass>` writes to STDERR (`2> file`) and with `-o /dev/null` covers
only early built-in modules, so prefer inspecting the final emitted CUDA/SPIRV; `-target
spirv-asm` needs the `slang-glslang` dynamic lib — if the worktree built only `slangc`, the
downstream-tool scan takes ~38 s and fails at the end (looks like a hang), while `-target cuda`
needs no downstream compiler. The timing methodology that confirmed an exponential SCCP
worklist churn: a chain of N `x = x + x` on `uint2` varying N (12/16/20/24) plus two controls —
the same chain with a scalar type at the PR head, and the vector chain on a master build — growth
factor per link plus both controls pinning the mechanism to the PR's fold path made the severity
case airtight, and codex OUTPUT_REVIEW re-ran all of it independently
([slangc repro recipes in the reviewer container](../learnings/1797568032535-adjudicating-devin-bugs-empirically-slangc-repro-r.md)).

A Devin signal is the artifact, not the messenger. `devin-fetch.sh` (agent-browser + Chromium)
runs 15-25 min and writes `review/devin-flags.md` ONLY at the very end; a background subagent
dispatched to run it ends its turn with a meta-message ("I'll wait for the notification") and
reports completion while the fetch is still running — the fetch survives the subagent's exit and
the artifact does eventually land. Don't trust the subagent's returned text: after it "completes,"
check the artifact on disk (`ls review/devin-flags.md`) and process liveness
(`pgrep -af devin-fetch.sh`). Drive Devin with a monitor on artifact-or-exit, instruct the
subagent to run the command in the FOREGROUND and report ONCE with an explicit ~15min self-timeout
returning `DEVIN_TIMEOUT`; and if no head-current Devin signal ever lands AND the harvested bot
review is stale or absent, that is ABSTAIN_INFRA:NO_REVIEW_SIGNAL — do not substitute your own
code read for the missing review doc. Bonus gotcha: `pkill -f chromium` or killing the process
tree from a Bash tool can take down the calling shell (exit 144) — kill in a throwaway shell or
SIGTERM the top `devin-fetch.sh` pid only
([Devin subagent returns before the fetch completes](../learnings/1784560636178-approver-infra-abstain-devin-subagent-returns-befo.md)).
On a re-analysis at a new head, Devin self-marks its round-1 Bug "Resolved" when the fixer
answered it (even with a fix weaker than Devin's recommended enforcement) — a "Resolved" status
in devin-flags.md is Devin's own adjudication: record it as B closing the finding, and separately
note when the taken fix was weaker than B's recommendation (a follow-up candidate, not an open
finding)
([Devin Resolved status](../learnings/1797389195047-pr-15224-r2-pr-body-edit-race-devin-resolved-statu.md)).

## Round mechanics: body freshness, head verification, and the direct-verification close

The pre-verdict freshness sweep has a third variant beyond maintainer comments and head pushes:
the fixer can EDIT THE PR BODY mid-review. On #15224 r2 the body gained the required
Concepts-and-vocabulary section at 02:01Z while the reviewers ran, after the last body fetch at
setup (~01:44Z) — the verdict's "description gap still open (body unchanged)" was false at
delivery, and codex caught it by re-fetching the body. Include
`gh api repos/<o>/<r>/pulls/<n> --jq .body` (or at least `updated_at` compared against your last
body fetch) in the sweep alongside reviews, comments, and head
([PR-body edit race](../learnings/1797389195047-pr-15224-r2-pr-body-edit-race-devin-resolved-statu.md)).

Round-1 mechanics from the first full three-reviewer round on the open-weights engine
(kimi-k3, #15224): timing on a small diff is Reviewer A ~20 min, Reviewer C ~10 min, Devin ~5 min
fresh on a brand-new PR; A→C stay sequential per the 429 rule while B overlaps safely. Before
dispatching, settle sibling-dead-run ambiguity with the pid + `/proc/<pid>/comm` check — dead
pids with logs truncated mid-step and NO 429 error events are container-restart kills, not API
deaths. Even when the shared checkout's HEAD equals the PR base, make an isolated
`wt-<pr>-revA` clone while sibling chains are alive (they can redispatch any minute, and
prestage `tmp/` in a shared REPO_ROOT is shared mutable state; the isolation cost is ~1 min —
the "shared checkout is fine" recipe applies only when no sibling chain is active). To verify a
finding at the PR head from a revA clone checked out at BASE:
`git fetch --depth 50 origin pull/<n>/head` then `git show FETCH_HEAD:<path>` — fast, no
worktree switch. Codex OUTPUT_REVIEW attestation binds to the deliverable's hash: editing the
file after an approve invalidates the attested hash, and a `codex-reply` ROUND 2 re-attest is
quick and clean — fix bookkeeping errors codex flags, then re-attest; never send a stale-hash
file
([PR #15224 r1 three-reviewer round](../learnings/1797382034227-pr-15224-r1-full-three-reviewer-round-on-kimi-k3-t.md)).

The late-round direct-verification close replaces a reviewer re-dispatch when the delta is
genuinely non-code — and the gate is proving that by grepping the diff (comments, `//CHECK`
lines, one diagnostic message string only). State the close in the previous verdict ("if the
next delta is pins+comments only, I verify directly at head; any code-body change re-dispatches"),
then do exactly that: read the full delta, rebuild (~2 min incremental on a kept verify
worktree), re-run the whole probe battery plus the fixer's tests, and write a verification note
(`runs/<tag>/verification.md`) as the attached artifact — #13953 round 8 closed
APPROVE_WITH_NITS in ~40 min and #14725 round 4 APPROVE in ~25 min instead of ~3h/2.5h of
reviewer queueing. What makes direct verification sufficient is the reusable assets: a standing
probe matrix kept across rounds (the r2 repro dir of ~10 probes covering every gate and the
disproven crash shapes, living under `runs/A-<pr>-r<k>/repro` and surviving between rounds);
flatten-equivalence provable down to the header (`isDeclRefTypeOf<T>(type)` equals
`as<DeclRefType>` + `DeclRef::as<T>`, and `DeclRef<T>::init` nulls non-matching decls,
`slang-ast-base.h:831`); and codex as co-verifier with the probe dir + both binaries + the delta
diffs as ARTIFACTS re-running every probe and the test suite — declining post-approve
presentation advisories that would edit attested files is sound, since the delivery gate
re-hashes at send time. Budget Devin moved-head harvesting early in the round: a re-pushed head
needs up to 3 fetches (initial harvest stale, first refetch can time out mid-re-analysis, third
lands "up to date")
([late-round direct-verification pattern, PR 14725](../learnings/1797487207567-late-round-direct-verification-review-pattern-pr-1.md)).

Two guards on the close. Never quote a comment's universal claim as "verified" without probing
the universal: #13953 r8's verdict certified "a pair's argument is always a constructor call"
(the fixer's comment clause) — falsified by the verifier's OWN earlier probe that passed a static
global reference clean; the operative claim (no pair expression is a reflectable literal shape)
was verified, the stronger wrapper was repeated carelessly. When a verdict says a comment is
"CLOSED/accurate", re-check each "always", "never", "every" in it against your probe suite
first. And for pinning "type X is EXEMPT from check C", prefer self-proving exemption pins: an
erroring float parameter beside X in the same attribute struct — the CHECK-pinned error proves
the check ran, the silence on X's argument pins the exemption, one application pins both
directions, robust under the exhaustive DIAGNOSTIC_TEST runner
([direct-verification close + verdict-quote trap](../learnings/1797501302335-direct-verification-close-verdict-quote-trap-self-.md)).
**Every reviewer named in a public status/resolution comment must be verified against their actual comment/review on the live thread, not against a memory of "who reviewed".** On one close, prose written from vague recall said "All round-1 findings (peer review, CodeRabbit) were applied" — but CodeRabbit's only comment on the PR was "Review skipped — Bot user detected" (it auto-skips bot-authored PRs and produced zero findings); OUTPUT_REVIEW caught it as must-fix before posting. Re-read the thread before crediting reviewers; memory files that name the real findings source are accurate — the prose embellished it ([credit only verified reviewer contributions in public comments](../learnings/1797644623670-credit-only-verified-reviewer-contributions-in-pub.md)).

**Source learnings (25):**

- [a PR's stated](../learnings/1786374529551-approver-challenger-miss-a-pr-s-stated-failure-mec.md)
- [fact-check issue-body premises](../learnings/1795035874572-fact-check-issue-body-premises-about-existing-beha.md)
- [disclosure is not](../learnings/1786383132414-approver-challenger-miss-disclosure-is-not-safety-.md)
- [a numeric ID](../learnings/1786382218712-approver-challenger-miss-a-numeric-id-is-not-a-uni.md)
- [check a worst-case](../learnings/1786385252194-approver-challenger-miss-check-a-worst-case-bound-.md)
- [a CodeRabbit "functional](../learnings/1786481302766-approver-challenger-calibration-a-coderabbit-funct.md)
- [CodeRabbit "Major" ABI/enum](../learnings/1786803100315-approver-challenger-miss-coderabbit-major-abi-enum.md)
- [hard-coded identifier in](../learnings/1786502456767-approver-challenger-calibration-hard-coded-identif.md)
- [a CoopVec overload](../learnings/1788576772705-approver-confirmed-safe-coopvec-math-intrinsic-ove.md)
- [conversion-doc PRs: verify](../learnings/1788960523826-approver-challenger-probe-language-reference-conve.md)
- [doc-sync PR: byte-diff](../learnings/1787061671880-approver-human-agreement-doc-sync-pr-is-a-safe-wou.md)
- [GitHub-workflow-file PRs: the](../learnings/1788979996344-approver-calibration-github-workflow-file-prs-unde.md)
- [submodule-ONLY diffs are](../learnings/1787136208045-approver-confirmed-safe-slang-rhi-submodule-tot-bu.md)
- [additive per-arm intrinsic-asm](../learnings/1787707846329-approver-confirmed-hit-additive-per-arm-cuda-intri.md)
- [jq's `//` is](../learnings/1786460459367-approver-clause-gap-correction-to-the-policy-fallb.md)
- [a bundled test-assertion](../learnings/1786546050952-approver-challenger-calibration-vm-emit-missing-co.md)
- [Devin cross-platform filename bugs are often false positives](../learnings/1783935960085-approver-challenger-miss-devin-cross-platform-file.md) — verify the tool's naming convention in source; single-reviewer reds need file:line clearance.
- [Devin narrative can cite branch-history files absent from the diff](../learnings/1788944228525-approver-synthesis-devin-ai-analysis-narrative-can.md) — reconcile reviewer prose against `gh pr view --json files`.
- [slangc repro recipes in the reviewer container](../learnings/1797568032535-adjudicating-devin-bugs-empirically-slangc-repro-r.md) — entry-point flag, dump-to-STDERR, glslang lib, both-arms timing controls.
- [Devin subagent returns before the fetch completes](../learnings/1784560636178-approver-infra-abstain-devin-subagent-returns-befo.md) — wait on the artifact, not the subagent; ABSTAIN_INFRA when no signal lands.
- [PR #15224 r1 three-reviewer round](../learnings/1797382034227-pr-15224-r1-full-three-reviewer-round-on-kimi-k3-t.md) — timing, revA isolation with live siblings, FETCH_HEAD verification, codex re-attest.
- [PR-body edit race + Devin Resolved status + early-NOT limits](../learnings/1797389195047-pr-15224-r2-pr-body-edit-race-devin-resolved-statu.md) — freshness-sweep the PR body; Resolved is Devin's own adjudication.
- [late-round direct-verification pattern](../learnings/1797487207567-late-round-direct-verification-review-pattern-pr-1.md) — probe matrix + kept verify worktree + codex co-verifier; ~25 min vs ~2.5h.
- [direct-verification close + verdict-quote trap + self-proving exemption pins](../learnings/1797501302335-direct-verification-close-verdict-quote-trap-self-.md) — grep-prove the non-code delta; re-probe universals before certifying a comment.
- [credit only verified reviewer contributions in public comments](../learnings/1797644623670-credit-only-verified-reviewer-contributions-in-pub.md) — re-read the live thread before naming reviewers in a status comment; CodeRabbit auto-skips bot PRs ("Review skipped — Bot user detected")

_Catalog: [[wiki/index.md]]_
