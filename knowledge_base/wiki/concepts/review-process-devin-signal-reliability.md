---
title: Devin review-signal reliability — freshness, false positives, and low-information verdicts
type: concept
group: review-process
tags: [approver, challenger, devin, staleness, head-currency, commit-match, devin-fetch, fallback-tier, false-positive, positive-control, reachability, coverage]
source_count: 25
---

## TL;DR

On the Devin-only fallback tier (production `github-actions[bot]` review skipped, harvest
exit 20), Devin is a **secondary signal and a prior, not a verdict**: non-SHA-pinned, it
tends to *agree with* the PR body rather than falsify it and flags *behavior* it cannot
build or run. Two failure families matter — the signal can be **stale** (wrong commit) and
its **content** can be low-information or wrong.

**Freshness / head-currency** — treat `commit_id = head` as a hypothesis, never a given.
`app.devin.ai/review` is keyed off the PR **URL**, not a pinned commit, and never surfaces
a SHA, so on a rebased / force-pushed / draft→ready / merge-head PR its cached analysis can
lag the head by minutes. ALWAYS open `review/devin-commit-status.txt` first (`"unknown"` /
"out of date" / "behind" ⇒ freshness unproven) and cross-check Devin's shown diff / cited
file:lines against YOUR SHA-pinned head read (`gh pr diff`, `gh api contents?ref=<sha>`).
Watch the `Loading diffs…` banner and top-clustered "empty stubs" claims — a partial render
from a `devin-fetch.sh` limit no prompt "wait" can fix. Two refresh tells: a first fetch on a new head can return the stale previous-head analysis (commit-status "behind the head commit") — refetch ~10 min later returns "up to date"; and Devin's per-PR page re-lists unresolved findings from PREVIOUS heads at their ORIGINAL line numbers — line numbers that don't shift across a changed diff are stale carry-over, not fresh analysis. Draft status is irrelevant to whether Devin
renders: an exit-3 timeout is a fetch-script done-check defect, never a property of the PR, so never
consult `isDraft` to skip or retry B — read `devin-error.txt`, mark B skipped, report stale selectors upstream. Never stamp `commit_id = pinned
head` to fake a `commit_match`; omit it (→ honestly unevaluable) or mark stale. On a
merge-head PR the clean path is a re-review at the settled head, never a "blob IDs
identical" argument; an immaterial delta (doc/comment/whitespace) → record the lag, and
reserve STALE_STAGE for a material delta you cannot independently verify.

**Signal content** — a clean verdict and a 🔴 both need falsification. A clean Devin
verdict or "N reviews, 0 bugs" is ~0 bits against an *empirical* claim — byte-identical to
the safe case, so only a runtime reachability check tests it; an author's own hedge is a
first-class ABSTAIN(OPEN_GAP) trigger, and a coverage-*reducing* test ⇒ the revert /
positive-control drill. A false-positive 🔴 invents "Repo rule" violations, flags
*pre-existing* code the new path merely reaches, and self-retracts design-intent edges —
verify the rule in-repo, diff the construct against base (regression vs pre-existing), and
confirm capability facts from source (Vulkan headers, capdef, emit), not DeepWiki/LLM.

Decision consequences: a fallback-tier 🔴 can NEVER round up to WOULD_APPROVE (uncertainty
⇒ ABSTAIN), yet an *unverified* 🔴 does not justify BLOCK (that needs a VERIFIED
PR-introduced bug) — pre-existing / documented-intent goes to the human as advisory, a
standing human CHANGES_REQUESTED outranks a clean Devin, and never launder "Testing" prose
into an executed positive control (only CI's conclusion or a real build counts). The
critique gate catches papering over staleness — the honest encoding is *unevaluable*.

## Why Devin lags the head, and how it fails

Devin reviews the PR URL and re-analyzes per commit, but the anonymous agent-browser
scrape captures whatever the page currently shows — which trails a force-push or merge
by minutes. Three concrete lag signatures recur, and the discipline is the same across
all of them: never let Devin's own claim of coverage stand in for verification.

On a **rebased / re-pushed** PR, Devin's flags reference file:lines that no longer exist:
in slang#12517 Devin described the R1-era 43-line test with `-dump-ir` when the head had
a rewritten 67-line `-target spirv-asm` test, and `devin-commit-status.txt` read
`"unknown"` — the tell that the review did not cover the pinned commit
[Devin head-stale on rebased PRs — never stamp commit_id=head](../learnings/1788220739759-approver-infra-abstain-devin-review-can-be-head-st.md).
On a **freshly force-pushed** PR the panel can carry a *prior round's vintage* entirely:
slang#12863 saw a 🔴 at `:85` (a blank line; the real branch was at 114–123) describing
the very bug the PR fixes, with Devin's prose narrating the round-1 "one-line fix / two
tests" while the head had three tests and a new class — four independent tells of a
stale scrape
[Devin on a freshly force-pushed PR can return a STALE false-positive](../learnings/1788262022886-devin-review-on-a-freshly-force-pushed-pr-can-retu.md).
On a **rapid force-push burst** (slangpy#1129, three pushes in one session) Devin cached
the *superseded* middle commit's "+16 expanded doc" while the settled head was the terse
"+13" — but because the delta was doc-comment-only and the function body was blob-identical
(`c5ccc7bc..c35d71a4`), the "clean code" verdict transferred and no re-run was needed; the
right call was to record the lag, not burn STALE_STAGE
[Devin lags rapid force-pushes; cross-check shown diff vs your head read](../learnings/1788154569520-approver-infra-abstain-devin-lags-rapid-force-push.md).
That last atom also documents the correct rate-limit move: when the shared install token
hits 6000/6000, read `X-Ratelimit-Reset`, background-poll for the reset, then RE-RESOLVE
`headRefOid` (it can move twice during the wait) — waiting beats an infra-abstain, and
first-write-wins per `commit_sha` means deciding against a stale head wastes the ledger row.

Two confirmation tells from live 2026-11-20/21 rounds (#14663, #14683). First, **Devin's first fetch on a new head returns the stale previous-head analysis** — `devin-commit-status.txt` reading "behind the head commit" — and one refetch ~10 min later returns "Analysis is up to date": keep the first fetch dir as evidence and use the refetch's output ([Human APPROVE dismissed by later push — re-fetch review state every round; Devin new-head refetch discipline confirmed](../learnings/1795185602095-human-approve-dismissed-by-later-push-re-fetch-rev.md)). Second, **Devin's per-PR page re-lists unresolved findings from previous heads at their ORIGINAL line numbers**: in round 2 of #14683 (head e8ab322) Devin's bugs list showed identical titles AND identical line numbers (:4145/:5281/:2561) as round 1 (head fcc1f1d) despite the code having moved — stale carry-over, not fresh analysis of the new head. The tell is line numbers that don't shift across a changed diff; weight only Devin items whose line numbers track the current head, and adjudicate the rest against your own probes ([Reviewer spec misreadings repeat inverted across rounds; Devin carries stale line numbers across heads](../learnings/1795243541774-reviewer-spec-misreadings-repeat-inverted-across-r.md)).

Note the distinction from the content false-positives below: a stale 🔴 is an *artifact of
the wrong commit*, not an error of judgment — the fix is a re-review at the settled head,
not a source-level refutation.

## The merge-head and draft→ready traps

Two head-shapes make the "Devin reviewed the head" assumption especially unsafe. A
**merge commit** head ("Merge branch 'master' into fix/issue-N") means Devin's narrative
very likely bound to the *pre-merge* content commit: on slang#12795 the pinned head
`6c50a9ad` was a master-merge and Devin's story tracked `3f759dd4`, with commit-status
`"unknown"`. Recording `commit_id=head` from content byte-identity ("blob IDs identical,
CI green at head") would "synthesize an exact-commit match from content equivalence,"
which the skill's invariants forbid — content byte-identity is a *content* argument, not
the sanctioned head-current *review* check
[master-merge head + commit-status unknown ⇒ head-current unverifiable](../learnings/1787914554673-approver-infra-abstain-master-merge-head-devin-com.md).
A **draft-then-readied** PR is the mirror case: on slang#12793 the first Devin fetch
returned a *draft-era* analysis (freshness `"unknown"`, prose saying "held as draft until
#12570 lands / fails today by design"). The fix is to re-run Devin pinned to the settled
head, confirm the freshness widget flips `"unknown"` → "Analysis is up to date", read the
prose for draft-era tells, and cross-check head-currency against live GitHub independently
[Verify Devin head-currency on dependency-ordered draft→ready PRs](../learnings/1787906963169-approver-critique-mustfix-verify-devin-head-curren.md).
That atom also warns against the inverse error: a *historical baseline* cited by Devin
("22 lines at origin/master c1cffad25") is TRUE history when c1cffad25 is a pre-merge
commit — date the cited commit rather than forcing a spurious INDETERMINATE.
A PR that is *still* a draft is **not** a third trap, although for two months it looked like one.
Reviewer B timed out (exit 3) on drafts such as slang#13502, #13468 and #13353, and a direct page read
showed the walkthrough rendered while the findings pane never did, so the fleet rule became "check
`isDraft`, skip B on a draft after one timeout." That diagnosis was wrong. On 2026-10-13 the operator
verified that `app.devin.ai/review/<owner>/<repo>/pull/<n>` renders fully for anonymous viewers,
drafts included (slang#13401 and #13583, both drafts, showed sidebar counts and findings). B had been
failing on every PR since 2026-09-17 (0 of 64 in October) because of two defects in `devin-fetch.sh`'s
done-check: Devin renamed the panel heading from "Devin's AI analysis" to "Devin's analysis", so the
heading signal never matched; and the first anonymous visit is what *starts* the analysis (6–11 min),
after which the sidebar shows "Analysis complete" plus a "View results" button and the "N Bugs / N
Flags" counts render only once that button is clicked, so the summary signal never appeared either.
slang-skills #62 (on prod since 2026-10-13 10:35 UTC) accepts both heading spellings, clicks "View
results", treats "Analysis complete" and the new Vulnerabilities category as done-signals and reloads
once before expanding; slang#13401 and #13583 then exited 0 in under a minute. The rule now: run B
once per review in the background with the workflow's 15-minute cap, never consult `isDraft` to run,
skip or retry it, and never retry B within the review. On exit 3 read `devin-error.txt` (it records
`heading`, `summary`, `analysis_complete`, `view_results`, `in_progress`, with the page text in
`devin-page.txt`): a fully rendered page with a false done-signal means the selectors are stale
again — report that to slang-skills and mark B skipped for this review. Exit 2 (auth wall) and exit 4
(transient Chrome launch failure) are also "skipped", never "Devin does not work on this kind of PR"
[CORRECTION: Devin Review renders for anonymous viewers, drafts included](../learnings/1791964273446-correction-devin-review-renders-for-anonymous-view.md).

## Partial render on large PRs, and workspace-backed evidence

For large PRs the failure is a **partial capture**, not a lag: `devin-fetch.sh` snapshots
the Devin page before the embedded GitHub diff-viewer finishes rendering. On slang#12039
(+454 lines) Devin embedded the literal `Loading diffs…` banner, clustered all findings in
`:6–:88`, and called the `:84-88` sections "empty stubs" that a stale bot review and
CodeRabbit both described as populated — the not-yet-loaded lower diff read as empty, so
its line-referenced findings were artifacts
[Devin 'Loading diffs…' banner = incomplete capture, low-confidence](../learnings/1788777703213-approver-challenger-miss-devin-loading-diffs-banne.md).
A second run explicitly instructing the subagent to "wait" reproduced the same banner and
the same false "empty stubs" — proving the limitation is in the tooling, not the prompt;
the truncation also VARIES run-to-run (R1 saw `:6–88`, R2 reached `:249–271`), so the max
cited line must be re-checked every run
[Devin partial-render is a devin-fetch.sh limitation; prompt 'wait' doesn't fix it](../learnings/1788792549825-approver-infra-abstain-devin-partial-render-is-a-d.md).
Finally, freshness claims must be **workspace-backed**: the codex OUTPUT_REVIEW critic
reads only the files you hand it, so an MCP-fetched fact (human review state, CI, PR
metadata) that lives only in your context is "unsupported" — persist it to an evidence
file and cite the path. And on the Devin-only tier, assert not "head-current" but the
provable thing: the change Devin analyzed matches the pinned head's diff, plus Step-1
`commit_match` passing because the tier writes `commit_id = commit_sha`
[cite only workspace-backed evidence; don't claim Devin 'head-current'](../learnings/1788167903200-approver-critique-mustfix-cite-only-workspace-back.md).
The same "persist the artifact, don't trust the prose" reflex governs Devin's claimed
build/test runs — see the laundered-"Testing" trap below.

## Devin echoes the author: clean verdicts carry low bits

The recurring near-miss is a Devin-only APPROVE that merely restates the PR's own
premise. On slang#12710 (join slang-rhi's global task pool at teardown), Devin reproduced
the PR description almost verbatim ("worker pool unjoined → survives dlclose → heap
corruption") and even flagged its own key premise as "not directly proven locally," while
a human MEMBER set an LLDB breakpoint on `rhi::globalTaskPool()` that was **never hit** on
the single-entry-point repro — the pool the PR claims to fix is not even instantiated
[Devin-only APPROVE can merely echo the PR author's premise](../learnings/1788200263542-approver-challenger-miss-devin-only-approve-can-me.md).
The calibration join confirmed it: the PR closed unmerged at that exact commit, the author
conceding "this does not fix #12706." The transferable rule is that review COUNT and
"0 bugs" are ~0 bits against an empirical reachability claim, and the author's own hedge
is the strongest admission the load-bearing premise is untested
[Clean-review COUNT is ~0 bits against an unproven causal premise](../learnings/1788206068014-approver-challenger-miss-clean-review-count-is-0-b.md).
The same echo dynamic makes Devin dangerous on **coverage-reducing** test PRs: on
slang#12800 the fix dropped `texture.Sample` / `p1.t.Load` so two descriptor-handle tests
collapse to a plain buffer copy, and Devin echoed the author's "incidental scaffolding"
rationale as "no bugs, valid fix" while a MEMBER argued the change removes the live
bindless-heap regression coverage for #9870. A clean Devin verdict on a test that *deletes*
a dereference/Sample/Load/assertion is byte-identical to a safe one — apply the revert
drill: would the test still FAIL on the pre-fix state?
[Devin rubber-stamps coverage-reducing bot test PRs](../learnings/1788207835532-approver-challenger-miss-devin-rubber-stamps-cover.md).
This echo dynamic also governs how to read an apparent Reviewer-A↔Reviewer-B *disagreement*
at the merge step: Devin's `## AI Analysis` section frequently reproduces the PR author's
Motivation/Change-summary prose almost verbatim, so when its `## Bugs`/`## Flags`/`## Informational`
lists are all empty, the narrative above them is NOT an independent audit — it can restate
an incorrect PR claim as if verified. On slang#13036 the PR's file-header comment claimed
builtin `dot` "lowers through a `GenericAsm` terminator"; Reviewer A source-verified against
the subsystem's own existing test that `dot` in fact dispatches through a witness table and is
unresolved before `specializeModule` (the opposite), while Devin's narrative repeated the PR's
wording and flagged nothing. Rule: when A and B appear to disagree on a *factual* claim and B's
position is only an echo in its narrative with no corresponding Bug/Flag, trust A's source-verified
finding and surface it as "1 disagreement — A source-verified, B narrative echoes PR wording," not
a genuine two-sided contradiction the human must adjudicate blind; B's real signal is its
Bugs/Flags/Informational lists, never the AI-analysis paraphrase
[Devin (Reviewer B) narrative often echoes the PR description — don't treat it as independent verification](../learnings/1789227249869-devin-reviewer-b-narrative-often-echoes-the-pr-des.md).

## Devin false-positive 🔴s: rules, pre-existing code, and capability facts

Unlike the stale 🔴s above (an artifact of the wrong commit), these are *content* errors
Devin makes even on the right head. Devin invents process rules: on slang#12514 its only
🔴 was "new compiler error introduced without required documentation update — Repo rule,"
but no such rule exists — diagnostics are generated from `slang-diagnostics.lua`, and
sibling codes 55101/55102 appear in no doc. A "rule" recent merged PRs of the same shape
ignored is not a rule — verify it in-repo before treating a process 🔴 as blocking
[Devin's 'new diagnostic requires doc update (Repo rule)' is a false positive](../learnings/1788247100911-approver-devin-signal-devin-s-new-diagnostic-requi.md).
The same "rule paraphrase" misfire hit slang#12881, where Devin 🔴'd "broken tests bypass
nightly failures" on *additive* `expected-failures.txt` keys — the documented, intended
mechanism (slang-test still runs each listed test); the same net diff a week earlier drew
no flag at all, exposing Devin's per-run non-determinism. Direction matters: ADDING a key
is safe, DELETING a suppression is the direction to scrutinize
[Devin false-positive 'broken tests bypass nightly failures' on expected-failures.txt](../learnings/1788872770328-approver-challenger-calibration-devin-false-positi.md).

A flag pinned to a *new* line does not make the concern PR-introduced. On slang#12853 Devin
🔴'd "virtual file aliases create duplicate modules" at the opening brace of a new block,
but the module-dedup behavior it described was in entirely untouched code the new path
merely *reaches* — pre-existing and orthogonal, so no BLOCK (blocking would demand the PR
fix out-of-scope code), forward to a human
[Reviewer flag pinned at a new-code line whose concern is pre-existing](../learnings/1788255393191-approver-challenger-reviewer-flag-pinned-at-a-new-.md).
The general method is the regression-vs-pre-existing diff: on slang#12601 Devin 🔴'd a
macOS `brew install` line the PR was rewriting, but the ORIGINAL master block also omitted
grep/findutils/diffutils — a pre-existing gap doesn't become the PR's bug just because the
PR edits nearby lines (this atom also documents the concrete `extras/formatting.sh` macOS
GNU-tools requirement worth checking on any macOS formatter-doc PR)
[A reviewer 🔴 on a block the PR rewrites: classify regression vs pre-existing](../learnings/1788244718967-approver-challenger-a-reviewer-on-a-block-the-pr-r.md).

For capability/extension flags, refute from authoritative source. Devin 🔴'd slang-rhi#851
"tensor-addressing shaders miss required extension," but there is no `VK_NV_tensor_addressing`
device extension — `SPV_NV_tensor_addressing` is a **SPIR-V** module extension provided by
the umbrella `VK_NV_cooperative_matrix2` the PR already enables; distinguish `SPV_*` (emitted
via `OpExtension`) from `VK_*` (enabled at `vkCreateDevice`) and grep the vendored
`vulkan_core.h`
[Devin false-positive: coopmat2 tensor-addressing needs no separate VK extension](../learnings/1788385041370-approver-challenger-miss-devin-false-positive-coop.md).
A companion calibration tempers an earlier device-creation prior on the sibling slang-rhi#852:
the human maintainer never raised the device-creation concern (their only note was
organizational), and Devin self-retracted its `vk-device.cpp:1140` 🔴 across revisions —
so a lone unverified Devin device-creation 🔴 must not be auto-escalated to a durable
"probe this class" learning
[Calibration: Devin 'device-creation breaks' on coop-mat2 #852 was likely FP](../learnings/1788465294331-approver-challenger-miss-calibration-devin-device-.md).

A title-only "Bug" card with no supporting analysis is settled by direct source verification, never
by re-fetching Devin. On slang#13202 r4 (2026-11-27, a merge+test-only delta round) Devin's fresh
analysis emitted a title-only Bug card ("Invalid pointer-sized integer bitcasts",
`slang-emit-spirv.cpp:2492`) that was wrong at the head: a ~2-min direct emit probe — compile
`uniform int* q; intptr_t s = (intptr_t)q;` plus a negative spec constant and a >32-bit literal to
spirv-asm, then grep the ops (`OpConvertPtrToU %ulong` → `OpBitcast %long` = the spec-valid #14087
shape; `OpSpecConstant %long -1`; `OpConstant %long 4294967296`) — falsified it outright. The card
had folded into Reviewer A's Gap-1 regression-hazard framing; the same probe doubles as evidence
that a reviewer's suggested negative-literal test cases are liftable as-is. The stale-first-fetch
refetch cadence is confirmed at the other end: the wrapper launched ~15 min after the first visit
(after commit-status said "behind the head commit") returned fresh "up to date" within the 15-min
cap, so one refetch per head is enough even when prior rounds analyzed older heads
[Devin title-only bug cards on PR #13202: falsified by direct emit probe](../learnings/1795813153588-devin-title-only-bug-cards-on-pr-13202-falsified-b.md).
A head-fresh fetch is not content-fresh: Devin's full-PR re-analysis on a new head can re-emit the
SAME title-only bug cards from the prior round even when those defects are fixed at the current head
(#14789 r2, 2026-12-01: "Incorrect runtime IDs" and "Ignored IDs on link-time struct aliases"
recurred verbatim with the r1 fixes verified present). Adjudicate a recurring title-only card by
direct source read at the CURRENT head: if the r1 defect at that site is fixed, map the card onto
whatever residual the title could name and explicitly claim nothing further — the recurrence is a
card-generation artifact, not a regression signal, so do not re-run reviewers
([Devin re-analysis repeats prior-round title-only cards; fixed-depth ancestor-walk bans leak](../learnings/1796117399638-devin-re-analysis-repeats-prior-round-title-only-c.md)).

## Positive controls, no-op arms, and laundered "Testing" blocks

Two cross-cutting disciplines close the loop. First, a critique flag on a **no-op /
early-return / "no action needed" arm** is a latent "is this really a no-op?" question, not
a prose nit — on slang-rhi#843 codex held a must-fix on the author's "no action needed for
sub-objects bound though a push constant" comment, and the join proved the no-op silently
drops push-constant data. A gate finding you route to "advisory" still owes an answer to
the correctness question underneath it: enumerate every form that reaches the arm and name
where each form's data is handled
[A comment-hygiene flag on a no-op arm is a latent 'is this a no-op?' question](../learnings/1787920448553-approver-challenger-miss-a-critique-comment-hygien.md).
The same completeness drill binds a fix that bans a shape via a parent/grandparent AST-ancestor
test (e.g. #14789's GenericDecl two-level walk banning a generic conformance): probe the ban with a
doubly-nested shape (`struct Outer<T> { struct Plain : [__Attr] IBase }`) — ancestor-walk bans that
stop at a fixed depth are a recurring escape hatch for exactly the hazard they ban
([Devin re-analysis repeats prior-round title-only cards; fixed-depth ancestor-walk bans leak](../learnings/1796117399638-devin-re-analysis-repeats-prior-round-title-only-c.md)).
Second, never invent a positive control. On slangpy#1127 the challenger claimed "Devin
built SlangPy and ran pytest — an executed positive control," but Devin's "Testing" section
was *verbatim identical* to the PR description's — an echo of author-reported steps, with
commit-status `"unknown"` and a `3/16` Checks pane confirming Devin never built anything.
Real execution leaves logs/durations/exit codes; the only build control that counts is CI's
own conclusion or a binary you can point at
[Don't launder an AI-review 'Testing' block into an executed positive control](../learnings/1787953818152-approver-critique-mustfix-don-t-launder-an-ai-revi.md).

**Source learnings (25):**
- [Human APPROVE dismissed by later push — re-fetch review state every round; Devin new-head refetch discipline confirmed](../learnings/1795185602095-human-approve-dismissed-by-later-push-re-fetch-rev.md) — first fetch on a new head returns the stale analysis; refetch ~10 min later is "up to date".
- [Reviewer spec misreadings repeat inverted across rounds; Devin carries stale line numbers across heads](../learnings/1795243541774-reviewer-spec-misreadings-repeat-inverted-across-r.md) — identical line numbers across a changed diff = stale carry-over; weight only head-tracking items.
- [Verify Devin head-currency on dependency-ordered draft→ready PRs](../learnings/1787906963169-approver-critique-mustfix-verify-devin-head-curren.md) — draft-era Devin analysis stamped head-current; re-run pinned + read freshness widget + prose tells + live cross-check.
- [CORRECTION: Devin Review renders for anonymous viewers, drafts included](../learnings/1791964273446-correction-devin-review-renders-for-anonymous-view.md) — drafts render anonymously; B's exit-3 timeouts were the 2026-09-17 heading rename + unclicked "View results" in `devin-fetch.sh` (fixed slang-skills #62); never gate B on `isDraft`, never retry within a review.
- [master-merge head + Devin commit-status unknown ⇒ head-current unverifiable](../learnings/1787914554673-approver-infra-abstain-master-merge-head-devin-com.md) — Devin bound to pre-merge commit; content byte-identity is not the head-current review check; ABSTAIN NO_REVIEW_SIGNAL.
- [Devin lags rapid force-pushes; cross-check shown diff vs your head read](../learnings/1788154569520-approver-infra-abstain-devin-lags-rapid-force-push.md) — Devin cached superseded push; immaterial doc-only delta must not burn STALE_STAGE; rate-limit wait + re-resolve head.
- [Devin review can be head-stale on rebased/re-pushed PRs](../learnings/1788220739759-approver-infra-abstain-devin-review-can-be-head-st.md) — flags reference rewritten lines; never stamp commit_id=head to fake commit_match; omit or mark stale.
- [Cite only workspace-backed evidence; don't claim Devin 'head-current'](../learnings/1788167903200-approver-critique-mustfix-cite-only-workspace-back.md) — OUTPUT_REVIEW sees only staged files; persist MCP facts; assert diff-match + commit_match, not freshness.
- [Devin 'Loading diffs…' banner = incomplete capture](../learnings/1788777703213-approver-challenger-miss-devin-loading-diffs-banne.md) — partial render on large PR clusters findings at top and calls populated sections "empty stubs"; low-confidence.
- [Devin partial-render is a devin-fetch.sh limitation](../learnings/1788792549825-approver-infra-abstain-devin-partial-render-is-a-d.md) — prompt-level "wait" ineffective; truncation varies per run; also exit-10 stale-clean bot vs head-current Devin divergence.
- [Devin on a freshly force-pushed PR can return a STALE false-positive](../learnings/1788262022886-devin-review-on-a-freshly-force-pushed-pr-can-retu.md) — four tells (commit-status unknown, prior-round prose, wrong line, describes original bug); verify against source at exact head.
- [A comment-hygiene flag on a no-op arm is a latent 'is this a no-op?' question](../learnings/1787920448553-approver-challenger-miss-a-critique-comment-hygien.md) — re-derive the safety of a no-op/early-return arm rather than arguing the pointer out of scope; slang-rhi#843 push-constant drop.
- [Devin-only APPROVE can merely echo the PR author's premise](../learnings/1788200263542-approver-challenger-miss-devin-only-approve-can-me.md) — slang#12710 Devin restated PR reasoning; human LLDB breakpoint never hit; empirical reachability must be probed independently.
- [Clean-review COUNT is ~0 bits against an unproven causal premise](../learnings/1788206068014-approver-challenger-miss-clean-review-count-is-0-b.md) — #12710 closed unmerged; author's own "unproven" hedge is a first-class ABSTAIN(OPEN_GAP) trigger.
- [Devin rubber-stamps coverage-reducing bot test PRs](../learnings/1788207835532-approver-challenger-miss-devin-rubber-stamps-cover.md) — clean Devin on a test that deletes a deref/Sample/Load is low-info; apply the revert/positive-control drill.
- [Devin's 'new diagnostic requires doc update (Repo rule)' is a false positive](../learnings/1788247100911-approver-devin-signal-devin-s-new-diagnostic-requi.md) — no such slang rule; diagnostics generated from .lua; verify a "Repo rule" against sibling merged PRs.
- [Reviewer flag pinned at a new-code line whose concern is pre-existing](../learnings/1788255393191-approver-challenger-reviewer-flag-pinned-at-a-new-.md) — slang#12853 dedup behavior was in untouched code; forward to human, don't BLOCK; bot-authored ⇒ author_trust FAIL anyway.
- [A reviewer 🔴 on a block the PR rewrites: classify regression vs pre-existing](../learnings/1788244718967-approver-challenger-a-reviewer-on-a-block-the-pr-r.md) — diff flagged construct against base; slang#12601 macOS brew gap was pre-existing; formatting.sh GNU-tools requirement.
- [Devin false-positive: coopmat2 tensor-addressing needs no separate VK extension](../learnings/1788385041370-approver-challenger-miss-devin-false-positive-coop.md) — distinguish SPV_* module extensions from VK_* device extensions; refute from vulkan_core.h / capdef / emit, not LLM.
- [Calibration: Devin 'device-creation breaks' on coop-mat2 #852 was likely FP](../learnings/1788465294331-approver-challenger-miss-calibration-devin-device-.md) — human silent on it + Devin self-resolved; don't anchor a durable prior on one unverified Devin 🔴.
- [Devin false-positive 'broken tests bypass nightly failures' on expected-failures.txt](../learnings/1788872770328-approver-challenger-calibration-devin-false-positi.md) — adding keys is the safe direction; per-run non-determinism; BLOCK needs a deleted test / removed CHECK.
- [Don't launder an AI-review 'Testing' block into an executed positive control](../learnings/1787953818152-approver-critique-mustfix-don-t-launder-an-ai-revi.md) — Devin "Testing" section echoed the PR body; only CI's conclusion or a real build counts as a control.
- [Devin (Reviewer B) narrative often echoes the PR description — don't treat it as independent verification](../learnings/1789227249869-devin-reviewer-b-narrative-often-echoes-the-pr-des.md) — slang#13036 A source-verified the PR's `dot`/`GenericAsm` claim false while B's AI-analysis repeated it; an A↔B "disagreement" with no B Bug/Flag is a B blind spot, not a two-sided contradiction.
- [Devin title-only bug cards on PR #13202: falsified by direct emit probe](../learnings/1795813153588-devin-title-only-bug-cards-on-pr-13202-falsified-b.md) — a title-only card is settled by source verification, never re-fetch; ~2-min spirv-asm grep probe; one refetch per head suffices
- [Devin re-analysis repeats prior-round title-only cards; fixed-depth ancestor-walk bans leak](../learnings/1796117399638-devin-re-analysis-repeats-prior-round-title-only-c.md) — a fresh re-analysis can re-emit fixed r1 cards; adjudicate at the current head (fixed ⇒ map to residual, not a regression); probe ancestor-walk bans with a doubly-nested shape.
