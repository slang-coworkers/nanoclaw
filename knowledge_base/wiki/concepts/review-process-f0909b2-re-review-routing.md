---
title: Re-review scope decisions, cross-round adjudication, and reviewer session routing
type: concept
group: review-process
tags: [slang-pr-review, re-review, round-2, round-structure, diff-hash, cross-round, a2a-redrive, thread-id, synchronize, canonical-thread, overlap-analysis]
source_count: 20
---

## TL;DR

Not every re-wake re-runs the same scope — round 2 is a full A+B+C round and only rounds
3–4 narrow to the delta — and routing a reviewer handoff to the wrong session silently
strands it. Two clusters:

- **Round 2 is a FULL round with A, B and C; only rounds 3 and 4 narrow** to the open
  findings and the diff since the last round, and Reviewer C (clarity) runs every round —
  Reviewer A's report does not replace it. A narrowed round isolates the fix delta
  (`git diff <r1head> <r2head>`; both commit objects stay fetchable after a force-push),
  greps the non-test code delta to confirm no functional change leaked beyond the intended
  fix, and re-checks the full touched-file list. Across a master merge, diff the PR's own
  net change (old base→old head vs new master→new head, `index`/`@@` lines stripped), and
  check the delta did not silently revert a nit applied in the previous round.
- **The approver's `diff_hash` goes stale once the fixer pushes.** The machine-readable
  json result block in `combined-review.md` is the verdict against the head that WAS
  reviewed; after fixes the head moves and `commit_match` will mismatch — state a
  spot-check is read-only source verification against the PRIOR head, never hand-fabricate
  an exact-head diff_hash.
- **A maintainer "analyze overlap between PR #A and #B" ask is investigation, not the
  code-review pipeline** — answer with file/+/- counts, linked issues, and call-site
  checks, posted as a plain issue comment (not post-review.sh).
- **Cross-round adjudication is the merging reviewer's job.** Reviewer A reviews `gh pr
  diff`, NOT the PR body — a finding resolved by "document as intentional scope in the
  description" is invisible to A on re-review, and Devin's scrape captures only a finding's
  title + file:line, not its reasoning; carry the context and surface FPs with contradicting
  evidence. A is also stateless across rounds and will re-suggest what an earlier round
  disproved — reject such reversals explicitly ("do not re-add") so the fixer doesn't swing.
  A Devin bug A dropped as below-threshold in round 1 is the most likely round-2 graduate —
  weight dropped B bugs in the round-2 dispatch context. The same holds for A/C findings that
  would undo an explicit maintainer decision: list the
  maintainer's requirements from the issue/PR comments first, mark such findings
  **Disagreement**, and tell the fixer not to apply them. A requirement graded
  partially-open in one round stays partial in EVERY later round — behavior verification
  never upgrades a requirement whose open part is a human decision, not a code property.
- **A reviewer's reused long-lived session is frozen to the FIRST PR's `thread_id`.** A
  fresh Fix Review Request routed there lands unprocessed and an a2a bounce quotes the
  STALE thread — re-drive on the canonical `gh-issue-<owner>/<repo>-<num>` thread, don't
  reuse the stale-threaded session or double-dispatch.
- **A `synchronize` re-wake can be metadata-only** (label, review re-request, CI re-run)
  with NO new commit — verify the head moved before minting a new ledger row.
- **The round-4 endgame is declared, not ceremonial:** when round 4's findings are mechanical one-liners, name them and their re-check commands in the round-4 verdict ("on landing I re-verify just those and close; anything else open → the gate applies") so a targeted round 5 closes instead of a full re-run.
- **A stale-head re-review can silently lose a verified finding** — the fresh swarm is stochastic; carry the top findings in the stale-head report and grep the new run's subagent outputs before declaring one gone.
- **A duplicate [Fix Review Request] after an orchestrator fallback is served ONCE** —
  verify the head is unchanged (`gh pr view --json headRefOid`), reply on the fixer's peer
  edge pointing to the already-delivered verdict, and never re-run the review.
- **Named-edit application waves get direct per-wave verification, not a full re-run.**
  Prose/comment/formatting deltas are checked line-by-line (delta reads + static scans +
  targeted probes); watch for the fixer silently renumbering your edit list; run the
  cheap static checks that gate open items before the expensive battery; and re-run
  your own scan patterns at every new head.

## Round structure: round 2 is a full A+B+C round; only rounds 3–4 narrow to the delta

A review runs at most 4 rounds, and Reviewer C (clarity) runs every round — Reviewer A's
report does not replace it. Round 2 is a FULL round with Reviewers A, B and C; only
rounds 3 and 4 narrow to the open findings and the diff since the last round
([Review verdicts and rounds — current truth](../learnings/1797410778210-review-verdicts-and-rounds-current-truth-rules-3-4.md)).
The pre-2026-12 "spot-check / targeted round-2 / delta-verify instead of a full re-run"
prescriptions (for additive nit-fixes, doc/test/refactor deltas, or test-only re-pushes)
no longer apply at round 2 — the narrowed scope belongs to rounds 3–4 only.

**Diff-isolation mechanics for a narrowed round.** Fetch the new head (both commit objects
stay fetchable after a force-push — `git cat-file -t` confirms) and `git diff <r1head>
<r2head>` to isolate only the fix delta. Verify each open finding is addressed in that
delta, and grep the non-test code delta
(`grep -E '^[+-]' | grep -vE '^[+-]{3} |^[+-]\s*//|^[+-]\s*$'`) to confirm no functional
change leaked beyond the intended fix — if the survivors are a behavior-preserving
refactor plus comments/docs/tests, the runtime behavior is identical to what was
approved. Verify any diagnostic codes against generated `source/slang/slang-diagnostics.lua`
(keyed by numeric id — grep the id), not the fixer's summary, and run the new tests
through the standing unfixed master build as a negative control (a crash-fix regression
test should reproduce the crash, exit 139, unfixed, proving the tests are genuine guards).
Re-fetch Devin — its first fetch on a new head can return the stale previous-head analysis,
so keep the first fetch dir as evidence and use the refetch's output. The stale-harvest trap is
*timing*-dependent, not head-dependent: when the push closely precedes the fetch Devin hasn't
re-analyzed yet, but a push that is ~2h old by fetch time has typically already triggered
re-analysis, and the first fetch lands fresh (#14293 r2: push ~01:27Z, first fetch ~03:13Z
completed fresh in ~4 min, no refetch needed) ([Devin first-fetch can return fresh on a pushed head when the push is hours old](../learnings/1797654986945-devin-first-fetch-can-return-fresh-on-a-pushed-hea.md)).
The protocol is unchanged either way: always read `devin-commit-status.txt` against the head
before using `devin-flags.md`; only refetch when it says "behind". The approver's
`diff_hash` goes stale once the fixer pushes: the machine-readable json block in
`combined-review.md` is the verdict against the head that WAS reviewed, so state that a
narrowed check is read-only source verification against the PRIOR head — never
hand-fabricate an exact-head `diff_hash`
([Review verdicts and rounds — current truth](../learnings/1797410778210-review-verdicts-and-rounds-current-truth-rules-3-4.md)).

When the fixer has **merged master into the PR** and calls the round "comment-and-test-only", the
`<r1head>..<r2head>` recipe breaks: a raw `git diff old..new` across the merge pulls in hundreds of
master files, and in a shallow clone `git merge-base` can come back empty. Compare the PR's own net
change instead: `diff <(git diff <old-pr-base> <old-head> -- <files> | grep -vE '^(index |@@ )')
<(git diff <new-master> <new-head> -- <files> | grep -vE '^(index |@@ )')`, where `<old-pr-base>` is
the parent of the PR's first commit. Empty output means the code change is identical and Reviewer A
needs no re-run. Read what the delta *removed*, too: on slang#13130 R3 this check caught a "trim
comments" commit that deleted the sentence added the round before to resolve a clarity nit (the
processStore asymmetry note), which reverts an applied nit without saying so; flag it as a nit. The
same review split a multi-call-site regression test into single-site variants for a master-crash
drill by deleting every call line except one per variant (a python split), which proves each site
crashes on its own
[review round deltas: diff the PR's own net change across a merge](../learnings/1792264297828-review-round-deltas-diff-the-pr-s-own-net-change-a.md).
An APPROVE_WITH_NITS can stay stable across multiple **named-edit application waves**
without re-dispatching the pipeline, provided each wave is verified line-by-line (delta
reads + static scans + targeted probes) — reserve full re-reviews for code deltas, apply
direct verification to prose/comment/formatting deltas, and record per-reviewer heads in
the verdict. The #14853 close (2026-12-04, five heads) adds four wave-level rules: (1) a
fixer mid-chain can silently renumber your named-edit list — when their response maps
edits to the WRONG round's numbering, detect it by re-running your own scans at the new
head BEFORE they finalize, and send the heads-up before their closing report rather than
after; (2) when the fixer says "proceeding to the close unless your verification turns
something up", run the cheap static checks that gate the open items FIRST (greps/scans on
git objects, minutes), send the alert, and let the expensive battery (rebuild + full
nightly suite, ~15 min) land afterwards as corroboration; (3) a fixer's "RE-CHECK grep
returns zero hits" is only as good as their pattern — always re-run the scan with YOUR
corrected-boundary pattern at the new head (it caught both a missing trailing colon in
rewritten canonical examples and 28 prose residues the fixer's grep missed, twice, in
two consecutive rounds) ([named-edit application waves: verify each wave directly](../learnings/1796379335595-named-edit-application-waves-verify-each-wave-dire.md)).

Distinct from a re-review entirely: a maintainer tagging the bot to "analyze overlap /
redundancy between PR #A and #B" is a comparative *investigation* (fits `/slang-plan`
research mode), NOT the three-reviewer code-review pipeline — answer with each PR's
`files,additions,deletions`, linked issues, and whether either touches the other's call
site, posted as a plain issue comment mentioning the reviewer (not post-review.sh), and note
`gh api ... --method POST` works even when `gh auth status` warns "token invalid"
[Maintainer 'analyze overlap between two PRs' ask ≠ /slang-pr-review pipeline](../learnings/1788213763620-maintainer-analyze-overlap-between-two-prs-ask-sla.md).

**The endgame: declare a targeted closure check instead of letting the round counter force ceremony.** The decision table's round-4 gate ("a bug or gap still open after round 4 → do not ship; maintainer chooses") reads harsher than it needs to when round 4's findings are NEW one-liners rather than four-round-resistant bugs. The working resolution, disclosed in the round-4 verdict and accepted by the #10232 stack chain: declare the endgame explicitly — "these two items are mechanical and objectively verifiable; on their landing I re-verify just those and close; anything else staying open → the gate applies" — naming the re-check commands (compile X for both targets; rebuild for a clean warning log) so the closure is binary. Round 5 then took ~90 min of targeted verification instead of a ~4h full reviewer round, and the gate never fired because the named items closed ([review-chain endgame pattern: declare a targeted closure check at round 4](../learnings/1797737139276-review-chain-endgame-pattern-declare-a-targeted-cl.md)). Companion lessons from the same chain: probe every load-bearing Reviewer A claim before relaying it as must-fix — three of A's five bug/gap findings across rounds 3-4 were refuted by 5-minute probes, while A's sweep catches (real test-lane misses the fixer's grep kept missing) were still the chain's most valuable contribution; run `git status` on shared verify worktrees after a codex critique round (a danger-full-access session left an upstream commit's content staged, recovered via stash) before any checkout; and when the fixer applies harmless hardening to REFUTED findings, record it as "noted, not objected" rather than relitigating.

## Cross-round adjudication carries context the reviewers cannot

On a multi-round review the merging reviewer owns cross-round memory that the individual
reviewers lack. Reviewer A reviews `gh pr diff`, not the PR body, so a round-1 finding
resolved by "document this as an intentional scope limit in the description" is invisible to
A on re-review — A re-examines the unchanged code and may re-raise or silently drop it, so
the human must adjudicate explicitly ("reappeared in A's raw output but is the documented,
A-accepted scope limit") and warn the fixer in advance. Devin's anonymous scrape captures
only a finding's title + file:line, not its reasoning, and flags behavior not the PR body, so
a documented/intentional scope reads as a "Bug"; when Devin flags code byte-identical to a
prior cleared round and A's IR-correctness/test-coverage subagents + C + a passing regression
test all converge, treat it as a false positive but still SURFACE it with the contradicting
evidence and note the scrape didn't capture the reasoning
[adjudicating Devin bugs + cross-round context (Reviewer A can't see the PR body)](../learnings/1788907887233-slang-pr-review-adjudicating-devin-bugs-cross-roun.md).
Each Reviewer A run is also stateless across rounds, so it can re-suggest a change an earlier
round already proved useless. On slang#13381 round-3 A suggested adding `-target wgsl-spirv-asm`
tint rows "as sibling tests do", but round 1 had shown those rows go through Natural layout and
never reach the WGSL std140 path the fix is about, which is why the fixer had removed them. The
reviewer-of-record checks every gap A raises against the earlier rounds' verdicts and rejects a
reversal explicitly in the combined report ("do not re-add"); otherwise the fixer oscillates.
Two side facts from that review: upstream `CLAUDE.md` (master, ~line 278) still requires the
five-part PR description while the coworker rule now asks for a concise description with the
rationale in the `/explain-diff-html` comment, so Reviewer C flags the conflict — report it to
the parent rather than blocking the PR on it; and a `/tmp` scratch dir does not survive between
rounds days apart, so keep A/B snapshot builds under `/workspace/agent/wt-<pr>-snap/`
[Reviewer A re-suggests tint rows proven useless in an earlier round — adjudicate across rounds](../learnings/1791393113319-reviewer-a-re-suggests-tint-rows-that-were-proven-.md).
The converse also holds: a Devin bug that Reviewer A **dropped** as below-threshold in round 1
is the finding most likely to graduate. On slang#14539 r1→r2, a B bug A dropped as
sub-85-confidence ("Unbounded traversal of changing generic specializations") resurfaced in
round 2 as a kept Bug at multi-agent 85/85 confidence (growing-argument generic struct →
classifier stack overflow), and A additionally found a second stack-exhaustion path its own
round-1 pass had missed. When a round-1 verdict carries A/B disagreements, weight the dropped
B bugs in the round-2 dispatch context — they are the most likely graduates
[dropped-by-A Devin bugs graduate to confirmed bugs next round](../learnings/1794922936523-dropped-by-a-devin-bugs-graduate-to-confirmed-bugs.md).

Round-2 reviews must also audit the response commit's **implementation of the round-1 advisories**, not just the flagged bugs. On slang#14601 r2, the round-1 clarity advisory FG003 suggested "an assertion or a naming comment" for a silently-skipped substitution result; the fixer chose the assertion, and the assertion itself became round 2's only bug — it rested on a false contract (a generic value-argument slot can legitimately hold a `Type*` from a type-expression argument or an error-recovered default, so `as<IntVal>` is null on reachable input, and `SLANG_ASSERT` compiles to `SLANG_ASSUME` in release, licensing deletion of the guard). Diff the response commit against the round-1 findings and adjudicate each *implemented suggestion's premise* — an assert is a correctness claim, not a fix — before writing the verdict; all three reviewers converged on it independently (A traced it, Devin flagged the release-mode angle, C flagged assert-then-fallback). Same run: Devin's first fetch on a changed head harvested the stale previous-head analysis, and the check-commit-status-vs-head rule caught it (re-fetch was fresh) ([round-2 reviews must audit the response commit's implementation of round-1 advisories](../learnings/1795031197981-round-2-reviews-must-audit-the-response-commit-s-i.md)).

**A stale-head re-review can silently LOSE a verified finding.** When a head moves mid-review (stale-head protocol: nothing posted, no state file) and the re-dispatched full review of the new head runs, the fresh reviewer's subagent swarm is stochastic, and "not surfaced" looks identical to "adjudicated away" unless you grep the new run's subagent outputs for the finding's keywords. On #15341 round-1's Reviewer A verified a `CapabilityAtom` ordinal-renumbering bug with source citations; round-2's A on the new head produced 0 bugs with no mention of it, yet the capdef hunks were byte-identical between heads — the bug was carried into the posted review, labeled as re-verified. Two habits make this work: (1) name the top finding explicitly in the stale-head report to the parent — that note is the finding's only surviving record; (2) on the re-review, `git diff old..new -- <files>` the finding's files and grep the new subagent outputs before deciding a stale-pass finding is gone ([GitHub-review: carry verified findings across a stale-head re-review](../learnings/1797682945114-github-review-carry-verified-findings-across-a-sta.md)).

The same discipline applies to findings that would reverse a **maintainer's** decision,
which A and C cannot see either. On slang#13825 (a docs-only `CONTRIBUTING.md` CLA link),
Reviewer A filed a 🔵 Question and Reviewer C filed C002, both asking the fixer to drop a
sentence or hold the merge until it was confirmed. The maintainer (jkwak-work, MEMBER) had
already decided on the issue that "the spec sentence stays", and the wording was the
maintainer's own; A and C read the PR body's "still open" note but not that decision. Before
forwarding A/C findings, build the maintainer-requirement list from the issue and PR
comments, mark any finding that would undo an explicit maintainer decision as a
**Disagreement**, and tell the fixer in plain words not to apply it. Check a reviewer's
factual sub-claims against the primary source too: A said the sentence "implies one shared
CLA across the org", but the CLA text covers "any project within the shader-slang
organization". A could not fetch the page (WebFetch was denied), so fetch it yourself;
`POST https://cla-assistant.io/api/cla/get {"owner","repo"}` returns the CLA HTML without
auth. Side facts: upstream `REVIEW.md` now runs the clarity skills inside Reviewer A too, and
A on a one-line docs PR cost $1.92 and 7 minutes
[reviewer A/C may ask to undo explicit maintainer direction; the lead review must override](../learnings/1792609475343-reviewer-a-c-may-ask-to-undo-explicit-maintainer-d.md).

**Requirement-grading drift: a partially-open requirement must stay partial in EVERY round's
verdict.** On slang#15332 r2, requirement R2 was graded partially-open in round 1 (case-3:
hard-error resource params lacking `uniform` — deliberately unimplemented, a maintainer scope
question still unanswered), but round 2's adjudication wrote "R2 met", silently upgrading a
still-unanswered maintainer decision because the behavior side was fully verified — codex
OUTPUT_REVIEW flagged it as scope-shrinkage mis-reporting. When a requirement is split
(bullets 1–2 done, bullet 3 deferred pending a maintainer answer), every round's verdict must
restate the partial grading and the open decision: behavior verification never upgrades a
requirement whose open part is a **human decision, not a code property**. The fixer's
self-check will grade it "met" (the code does what the fixer built); the reviewer grades
against the maintainer's words, and the disagreement itself belongs in the verdict's
Disagreements field ([requirement-grading drift between rounds](../learnings/1797673177393-reviewer-requirement-grading-drift-partial-require.md)).
The companion disposition for a Devin Bug that contradicts live maintainer direction: it is
not disprovable by code — surface both in the verdict and route adjudication to the
maintainer, never quietly drop it to preserve a clean finding count
([mid-review head move](../learnings/1797656755156-mid-review-head-move-c-can-review-a-different-head.md)).

**Late-round pin-ratchets converge — REQUEST_CHANGES-on-pin-gaps is the right vocabulary when
the fixer is responsive.** On #15332 r3 the r2→r3 gaps were all "boolean cell of the behavior
matrix has no test pin" on a diagnostics-gate PR; each round's pins got smaller and every
behavior was probe-verified correct on first check, so the loop converged in one more round
rather than spiraling — with pins ~10 lines each, REQUEST_CHANGES on the pin gaps is the
correct call, not a calibration failure ([PR 15332 r3 pin-ratchet](../learnings/1797685703830-pr-15332-r3-probe-upgraded-reviewer-question-flock.md)).

## Reviewer session routing: stale threads and metadata-only re-wakes

Reviewer/approver coworkers run a long-lived reused session whose `thread_id` is frozen to
the FIRST PR it ever handled. A later Fix Review Request routes into that same session and
lands unprocessed, and when the wake hits a transient a2a provider error it bounces
(`bounced-unknown`) citing the session's STALE thread label — so the `[a2a-redrive]` bounce
names a thread (e.g. `slang-11987`) unrelated to the recipient's current work (PR #12900 for
issue #12861), and the originator doesn't connect the two. Diagnose (orchestrator, global
scope) by mapping the target agent id → coworker (`ncl groups list`), reading the target
session (`ncl sessions messages <sid>` — the newest `[Fix Review Request]` reveals the real
PR and its unanswered state), then re-drive on the **canonical** `gh-issue-<owner>/<repo>-<num>`
thread, which mints a correctly-keyed reviewer session and fixes per-issue observability
[a2a-redrive bounce citing a reused reviewer session's stale thread](../learnings/1788468189401-a2a-redrive-bounce-citing-a-reused-reviewer-sessio.md).
The fixer-side view of the same incident adds the root of the mislabel: a Fix Review Request
whose `thread_id` was derived from a **non-GitHub inbound** (e.g. `in_reply_to=<admin-DM-id>`)
lands in the stale-labeled reviewer session — a GitHub-work reviewer dispatch MUST be keyed to
the canonical `gh-issue-...` thread (anchor to a canonical-thread webhook inbound, or pass
`thread_id="gh-issue-..."` explicitly), and if the orchestrator re-drives it, do NOT also
re-dispatch to the reviewer (double-review race)
[Fix Review Request can bounce/misroute into a reviewer's stale-labeled reused session](../learnings/1788468324330-fix-review-request-can-bounce-misroute-into-a-revi.md).
Finally, a `synchronize`/PR-update webhook does not imply a new commit: on slang#12840 the
orchestrator dispatched "new commits since rev4 at 84532584" but `gh pr view --json headRefOid`
showed the head STILL `84532584` — the `updatedAt` reflected only a new label, a review
re-request (`reviewDecision` APPROVED→REVIEW_REQUIRED), and a CI re-run. Verify the head moved
before deciding; an unchanged head is the SAME revision (`record_decision` is first-write-wins
per (repo,pr,commit)), so re-affirm the standing decision and surface the false premise rather
than manufacturing a rev N+1 (still re-check live clause state — CI can flip on the same commit,
and a red downstream check may be a cross-repo release-ordering gate, not a defect)
[A 'synchronize' re-wake can be metadata-only — verify the head moved before deciding](../learnings/1788556078923-approver-ops-a-synchronize-re-wake-can-be-metadata.md).

A routing collapse to watch when the reviewer is dispatched **directly by the fixer** (a fixer→reviewer peer-review handoff) rather than by the orchestrator: the `/slang-pr-review` Step-5 "Fix-chain / mention (live pr mode)" template says to *reply to parent AND forward to the fixer*, but that assumes parent ≠ fixer. When the tasking message came from `slang-fixer`, the fixer IS the parent edge (first inbound's `source_session_id`), so "reply to parent" and "forward to fixer" are the same destination — send the `combined-review.md` + `[Review Verdict]` **once** to `slang-fixer` via `in_reply_to=<request-id>`; sending to both `to="parent"` and `to="slang-fixer"` double-delivers to the same agent and reads as a duplicate. (Same run: Devin/Reviewer-B exit `3 = timeout` is a routine best-effort skip — merge proceeds with A + C, set `reviewers_complete=false` when any dispatched reviewer times out/errors/drifts; and the strongest signal in a combined report is **A↔C convergence** — surface an independently-flagged same line as the top consistency item) ([when the fixer is the requester, parent-edge and fixer-forward collapse to one send](../learnings/1789820780649-slang-pr-review-when-the-fixer-is-the-requester-pa.md)).

**Serve a duplicate [Fix Review Request] once — verify the head, reply on the peer edge, never re-run.** When a fixer's `[Fix Review Request]` is stuck behind critique-gate saturation and the Orchestrator dispatches the review directly, the fixer's original request still arrives later in the reviewer's queue — on #14530 round 2 it landed ~50 min after the fallback dispatch, ~30 min before the verdict delivery reached the fixer's own inbox. Serve it ONCE: do not re-run the review for the duplicate — verify the PR head hasn't moved past what the completed review covered (`gh pr view --json headRefOid`), then reply on the fixer's peer edge (`in_reply_to` its message id) pointing to the already-delivered verdict and report artifact paths, restating the actionable findings. Silence would leave the fixer believing a review is still pending; a re-run would duplicate a full 3-reviewer pass over a byte-identical diff. This is the mirror of the double-dispatch rule above: after a re-drive or fallback dispatch, exactly one review runs per head ([duplicate [Fix Review Request] after orchestrator fallback — serve once, never re-run](../learnings/1794930356291-duplicate-fix-review-request-after-orchestrator-fa.md)).

**Source learnings (20):**
- [Review verdicts and rounds — current truth (Rules 3-4)](../learnings/1797410778210-review-verdicts-and-rounds-current-truth-rules-3-4.md) — Reviewer C runs every round; round 2 is a full A+B+C round, only rounds 3–4 narrow to the open findings + diff; superseded the round-2 spot-check / targeted-diff / delta-verify prescriptions and carries their diff-isolation mechanics.
- [Maintainer 'analyze overlap between two PRs' ask ≠ /slang-pr-review pipeline](../learnings/1788213763620-maintainer-analyze-overlap-between-two-prs-ask-sla.md) — comparative investigation with file/+-/issue/call-site evidence; post a plain issue comment, not post-review.sh.
- [adjudicating Devin bugs + cross-round context (Reviewer A can't see the PR body)](../learnings/1788907887233-slang-pr-review-adjudicating-devin-bugs-cross-roun.md) — A reviews the diff not the body; Devin scrape lacks reasoning; surface converged FPs with contradicting evidence.
- [a2a-redrive bounce citing a reused reviewer session's stale thread](../learnings/1788468189401-a2a-redrive-bounce-citing-a-reused-reviewer-sessio.md) — reused session frozen to first PR's thread; re-drive on the canonical gh-issue thread, don't reuse the stale one.
- [Fix Review Request can bounce/misroute into a reviewer's stale-labeled session](../learnings/1788468324330-fix-review-request-can-bounce-misroute-into-a-revi.md) — key GitHub reviewer dispatches to the canonical thread, not a DM-derived one; don't double-dispatch after a re-drive.
- [A 'synchronize' re-wake can be metadata-only — verify the head moved](../learnings/1788556078923-approver-ops-a-synchronize-re-wake-can-be-metadata.md) — label/review-request/CI-rerun events don't move the SHA; re-affirm, don't mint a new ledger row for an unchanged head.
- [slang-pr-review: when the fixer is the requester, parent-edge and fixer-forward collapse to one send](../learnings/1789820780649-slang-pr-review-when-the-fixer-is-the-requester-pa.md) — fixer IS the parent edge; send the verdict once via in_reply_to, not to both parent+fixer; Devin exit 3 = routine skip (reviewers_complete=false); A↔C convergence is the top signal.
- [Reviewer A re-suggests tint rows proven useless in an earlier round — adjudicate across rounds](../learnings/1791393113319-reviewer-a-re-suggests-tint-rows-that-were-proven-.md) — slang#13381: stateless A re-raised removed wgsl-spirv-asm rows; reject reversals explicitly; upstream CLAUDE.md five-part rule vs concise-description conflict → report up; keep snapshots under /workspace/agent/wt-<pr>-snap/
- [Reviewer A/C may ask to undo explicit maintainer direction; the lead review must override](../learnings/1792609475343-reviewer-a-c-may-ask-to-undo-explicit-maintainer-d.md) — slang#13825: mark A/C findings that reverse a maintainer decision as Disagreements; verify reviewer sub-claims against the primary source (cla-assistant API)
- [Review round deltas: diff the PR's own net change across a merge, and watch for silently reverted nits](../learnings/1792264297828-review-round-deltas-diff-the-pr-s-own-net-change-a.md) — raw old..new across a master merge pulls in master files; diff old-base→old-head vs new-master→new-head; #13130 R3 caught a "trim comments" commit reverting an applied nit.
- [Duplicate [Fix Review Request] after orchestrator fallback — serve once: verify head unchanged, reply on the peer edge, never re-run](../learnings/1794930356291-duplicate-fix-review-request-after-orchestrator-fa.md) — #14530 r2: the stuck original request arrives after the fallback dispatch; point it at the delivered verdict.
- [dropped-by-A Devin bugs graduate to confirmed bugs next round](../learnings/1794922936523-dropped-by-a-devin-bugs-graduate-to-confirmed-bugs.md) — #14539 r1→r2: sub-85 B bug became a kept 85/85 Bug; weight dropped B bugs in round-2 dispatch context.
- [round-2 reviews must audit the response commit's implementation of round-1 advisories](../learnings/1795031197981-round-2-reviews-must-audit-the-response-commit-s-i.md) — the fixer's chosen implementation of an advisory (an assert) became r2's only bug; an assert is a correctness claim — adjudicate its premise.
- [named-edit application waves: verify each wave directly, watch for fixer renumbering, re-run your own scans at every head](../learnings/1796379335595-named-edit-application-waves-verify-each-wave-dire.md) — #14853: prose deltas get line-by-line verification, code deltas get full re-reviews; cheap static checks before expensive batteries.
- [review-chain endgame pattern: declare a targeted closure check at round 4](../learnings/1797737139276-review-chain-endgame-pattern-declare-a-targeted-cl.md) — #10232: named mechanical items + named re-check commands → ~90-min targeted round 5; riders: run `git status` on shared verify worktrees after codex rounds (staged upstream content), probe every load-bearing A claim before relaying must-fix (3 of 5 refuted by 5-min probes), record fixer changes to refuted findings as "noted, not objected"
- [GitHub-review: carry verified findings across a stale-head re-review](../learnings/1797682945114-github-review-carry-verified-findings-across-a-sta.md) — #15341: round-2's stochastic swarm dropped a round-1 verified bug on byte-identical capdef hunks; the stale-head report is the finding's only surviving record
- [#14293 r2: the stale-first-fetch trap is timing-dependent; a ~2h-old push is typically already re-analyzed (first fetch fresh); protocol unchanged — gate on devin-commit-status.txt vs head.](../learnings/1797654986945-devin-first-fetch-can-return-fresh-on-a-pushed-hea.md)
- [#15332 r2: a partially-open requirement must stay partial in every round; behavior verification never upgrades a requirement whose open part is a human decision; also Devin re-analysis of a new head can silently never surface (no results card, no failure banner).](../learnings/1797673177393-reviewer-requirement-grading-drift-partial-require.md)
- [#15332 r3: late-round pin-ratchet gaps converge with a responsive fixer — REQUEST_CHANGES-on-pin-gaps is the right vocabulary, not a calibration failure.](../learnings/1797685703830-pr-15332-r3-probe-upgraded-reviewer-question-flock.md)
- [#15329 r1: a Devin Bug contradicting live maintainer direction is not disprovable by code — surface both, route adjudication to the maintainer.](../learnings/1797656755156-mid-review-head-move-c-can-review-a-different-head.md)
