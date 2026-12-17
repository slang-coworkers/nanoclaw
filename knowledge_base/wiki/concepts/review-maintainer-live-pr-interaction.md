---
title: "Working Live PRs Alongside Maintainers and Sibling Bots"
type: concept
group: review-process
tags: [maintainer, live-pr, supersede, test-header-comments, scope-directive, concurrent-edit, design-divergence, peer-bot-session, pr-body-edit, coupled-pr, github-write-discipline]
source_count: 43
---

# Working Live PRs Alongside Maintainers and Sibling Bots

## TL;DR
- Re-derive a maintainer's scope directive from the LIVE primary comment — a dropped "also fix #N" clause or an inferred narrowing inverts scope.
- Only the maintainer can waive a maintainer's requirement: grade met/missed; "partial", "known partials", orchestrator scope-outs are not deferrals. Direction = a human maintainer's review/comment verified live; a reporter's proposal (even MEMBER) is an "issue requirement".
- Re-read maintainer direction right before the verdict goes out. Direction lives on FOUR surfaces — the PR's issue-shaped thread, `pulls/<n>/reviews`, inline `pulls/<n>/comments`, and (for issue-fixing PRs) the LINKED issue's thread; review-count drift = a human reviewed inline.
- A human APPROVE mid-review does not turn an open gap into a nit: APPROVE_WITH_NITS is only for genuinely cosmetic items; a bug or gap keeps the verdict at REQUEST_CHANGES. The next push dismisses that APPROVE — re-fetch review state every round.
- A draft follows the literal requirement; a bot-introduced invariant is design input; an exception shrinks to what is technically forced, posed as a question.
- A hands-on maintainer may push onto your branch — re-fetch HEAD before committing/pushing; don't race a self-fixer (one ack, read-only inspection, ONE stand-down).
- A maintainer refactor on your branch + their own PR = supersede: stand down on ours, carry forward on theirs. A maintainer PR on the same issue → flag to the operator at once. Closing our own superseded draft is not operator-gated.
- A maintainer PR blocked on an external ecosystem dependency (DXC/Agility SDK) merges within hours of the dep shipping — record the dep and key re-chases to it; dormancy is not a stall. A maintainer-authored issue with a full solution plan wants rigorous verification, not a bot draft; when superseded, re-point the issue-trail comment at the maintainer's PR at once.
- Debug insts: skip only DebugLine/DebugScope/DebugNoScope (DebugVar/DebugValue carry state); an IR operand-layout change bumps the version range.
- Two maintainers diverge → provide evidence, ask them to align, never pick a side; keep the work local until both agree.
- Run the anti-dup check against a LIVE re-read before posting — a peer bot session shares your GitHub identity.
- Never reword a maintainer's existing comment, not even a typo; grep the diff for removed `//` lines.
- Your push dismisses a maintainer's APPROVED review — check `reviewDecision`/`review_dismissed` at head before reporting "approved"; batch fixes into one push.
- Regression-test headers state the invariant in a sentence or two; bug history goes in the commit message and PR body.
- A docs PR adds only facts the page lacks; a summary of later sections is closed as redundant even after reviews pass. Feature-PR reviews flag missing doc updates as a finding — docs land in the same PR, not as later issues.
- A bare "driver bug" comment is a blame hypothesis, not a ruling — check the label-tell, assignee/close actions, and mechanism evidence.
- slang-rhi takeovers prefer explicit ownership over double-duty fields and existing Vulkan GPU tests over new GPU-free tests.
- Byte-exact PR-body edits use `gh api` JSON `.body`, not `--jq .body`; a producer-side fix breaks the coupled emit-PR's test — re-run coupled tests after a "clean" merge.

## Re-derive Scope Directives from the Primary Comment

A paraphrased maintainer instruction is the costliest relay error because it looks authoritative downstream. On slangpy#886 the webhook `body` dropped the maintainer's trailing clause *"**And this should also fix the #1177.**"*; the relay then ADDED a narrowing never stated ("keep #886 scoped") and posted it publicly — the sessions-only PR #1182 (approved, CI-green) closed unmerged while parallel #1183 (fixing both) merged. Re-derive scope from the live comment: relay every "should also fix #N" verbatim, surface a suggested narrowing as a question, and treat cross-issue linkage as a collision signal (check #N's ownership) ([atom](../learnings/1790193478269-re-derive-maintainer-scope-directives-from-the-pri.md)).

## Only the Maintainer Can Waive a Maintainer Requirement

An unimplemented maintainer requirement stays a merge blocker until the maintainer, on record, defers it — a "Partial (minor)" label, a "known partials" list, an orchestrator scope call and a reviewer approval are not deferrals. On slang-rhi#881 the orchestrator scoped out two unimplemented spec items (R4/R5); one session returned APPROVE_WITH_NITS while a parallel held REQUEST_CHANGES — the fixer caught the conflict and asked the maintainer. Grade each requirement met or missed and name what resumes the PR ([atom](../learnings/1790758323478-a-spec-requirement-left-unimplemented-is-a-merge-b.md), [atom](../learnings/1790758936765-an-orchestrator-s-scope-call-does-not-waive-a-main.md)). The precedence extends to nits on an APPROVE_WITH_NITS round: an OPTIONAL nit does not override a maintainer's verbatim word — on slang#14885 the fixer skipped the nit conflicting with the maintainer's term (`experimental`) and applied only the non-conflicting one ([atom](../learnings/1796759670156-approve-with-nits-vs-explicit-maintainer-wording.md)).

**What counts as maintainer direction.** Only a human maintainer's review or comment giving design direction, verified live (`pulls/<n>/reviews`, `pulls/<n>/comments`, `issues/<n>/comments`). On #13864 the reviewer's `Maintainer direction:` field named the issue reporter (MEMBER) — but the PR had no human reviews, so there was no maintainer direction; a reporter's proposal is an "issue requirement", judged on merit ([atom](../learnings/1792678793845-reporter-s-issue-body-proposal-is-not-maintainer-d.md)). Expect the codex advisory to disagree (it treats a MEMBER issue body as binding): check `author_association` ([atom](../learnings/1794935349519-critique-gate-keyword-matches-fix-report-in-verdic.md)).

**The three comment surfaces are all load-bearing.** Direction lives on `issues/<n>/comments` (main thread), `pulls/<n>/reviews` (a human "COMMENTED" review often has an EMPTY body) and `pulls/<n>/comments` (inline, diff-anchored); checking only the issue thread misses real direction — on #14654 pdeayton-nv's inline comments surfaced only because `pulls/<n>/reviews` length jumped 0→9 while the thread looked unchanged ([atom](../learnings/1795167967631-maintainer-pr-direction-also-lives-in-inline-revie.md)). Unexplained mid-round fixer pushes are the same signal: on #14667 three heads mid-round were responses to a live maintainer review that landed AFTER the pre-send sweep — re-run the sweep first ([atom](../learnings/1795200327873-mid-round-fixer-pushes-signal-a-live-maintainer-re.md)).

**The live check is a check at a moment**, and a review takes 60–100 min. On #13975 the reviewer recorded "no direction" at ~17:15Z; at 17:38Z jhelferty-nv parked the PR on a design gate, yet the ~18:00Z verdict still said "none". Re-run `gh issue view <n> --json comments` and `gh pr view <n> --json comments,reviews` right before sending the verdict ([atom](../learnings/1793210524900-re-check-maintainer-direction-right-before-sending.md)).

**For the implementer**, the draft follows the maintainer's literal requirement; a coworker-introduced invariant is design input. On slang#13300 the requirement (round up to alignment under `202c`) was met with a bot-only invariant keeping ByteAddressBuffer `Load<T>`/`Store<T>` on natural layout — but DXC *does* round BAB. Shrink each exception to what is technically forced, posed as a question ([atom](../learnings/1790759674818-when-a-coworker-introduced-technical-invariant-con.md)). Codex-critique mechanics: [Critique Gate and Decision Recording](../concepts/review-critique-gate-and-recording.md).

## A Bare "Driver Bug" Comment Is Not a Ruling — the Label Is the Tell

On slang#14493 jkwak-work commented "we think that it is a driver side bug" on an issue where our chain had a bisected, OpPhi-verified compiler-side fix in review; the chain did not stand down. The tell: in #14415 his real driver-bug rulings always added the `Vendor Driver Bug` label within minutes; here there was no label, assignee change, or close request (he later APPROVED the fix; it merged). A bare "driver bug" comment is blame data, not a classification — check the label-tell, assignee/close-request changes, and conflicts with verified mechanism evidence (an OpPhi/liveness delta is driver-independent). Where the fix helps under either blame reading, keep the chain alive but watch-only ([atom](../learnings/1794989231182-maintainer-driver-bug-comments-check-the-label-tel.md), [atom](../learnings/1794989264757-jkwak-work-driver-bug-comments-the-vendor-driver-b.md)).

## A Hands-On Maintainer May Edit Your Branch; Don't Race a Self-Fixer

On slang#13227 a maintainer pushed commits onto the bot's branch and left inline comments in rapid batches. Re-fetch the PR head before committing or replying: if a maintainer commit superseded an in-flight edit, fast-forward, `git restore` the redundant edits, and don't claim fixes they made. Many maintainer comments are resolution notes ("Implemented in <sha>") ([atom](../learnings/1790197469708-hands-on-maintainer-may-concurrently-edit-your-pr-.md)).

The pre-push version of the same discipline, from slang#14362: a fixer spent a session implementing a maintainer-requested revision while kaizhangNV pushed his own implementation to the PR branch — discovered only when a reviewer flagged the remote head as "not in the local clone". After ANY gap (especially after maintainer contact), `git fetch origin <branch>` and diff the remote head against local HEAD BEFORE pushing; if the maintainer took over, reset to their head and switch from implementing to verifying — never force-push over their commits. A review's `commit_id` names which head was approved ([atom](../learnings/1796751179542-fetch-and-diff-the-remote-pr-head-before-pushing-t.md)).

The maintainer may leave a batch of rewrite/document comments and resolve them minutes later with a fix commit; up-front subagent rewrites were wasted budget. Post ONE holding ack, then pause before expensive work. Inspect their side READ-ONLY (`git fetch`/`git show`/`git diff`); `checkout`/`merge`/`reset` corrupt a subagent reading the same worktree. Review comments don't move HEAD — the fix-commit does. If they self-resolved, kill the moot subagent, sync, post ONE stand-down comment ([atom](../learnings/1790226898754-maintainer-who-reviews-and-self-fixes-don-t-race-a.md)).

## Maintainer PRs That Supersede a Bot Draft

**A refactor on your branch plus their own PR is a supersede in progress.** Our slang#13106 draft (empty ray-tracing payloads) was closed un-merged by kaizhangNV; their #13256 merged hours later, after they pushed a "centralize payload legalization" refactor onto our branch that legalizes empty payloads **before type erasure**, needing none of our inliner changes. Stand down on ours and post the carry-forward on theirs; a pass needing a new inliner/DCE hook to see its input may sit too late in the pipeline ([atom](../learnings/1790684548885-postmortem-shader-slang-slang-13106-superseded-by-.md)).

**A maintainer PR on the same issue outraces an operator-held draft.** On slang#13249 our #13255 opened two minutes after pdeayton-nv's #13254 but sat five days awaiting an operator go-ahead while #13254 merged. Theirs was also better: ours let `isSmallBlock` skip every zero-use debug inst — a latent bug; #13254 skips only DebugLine/DebugScope/DebugNoScope (keeping DebugVar/DebugValue). Flag a same-issue maintainer PR to the operator immediately; split debug insts by role ([atom](../learnings/1790814920619-postmortem-shader-slang-slang-13249-superseded-by-.md)).

**A concurrent maintainer PR with the same approach loses us the race — land the pinning test or stand off.** On slang#14557 our draft #14563 set a flag at two sites plus a bespoke predicate (no regression test); jkwak-work's #14560 opened 43 min earlier and merged within hours. Their fix is the transferable shape: ONE condition where downstream compile options are assembled, plus a test pinning the path ([atom](../learnings/1794982445190-postmortem-shader-slang-slang-14557-superseded-by-.md)).

**The slow version: a long-assigned maintainer writes their own fix.** On slang#11616 our draft #11617 sat for months, was reassigned to pdeayton-nv, and was closed after their #13175 merged. #13175 keeps `DebugNoScope` a single-purpose zero-operand inst never emitted on inline return (ours: one opcode, two meanings), bumps the IR module version range for the changed layout (ours broke serialized modules), and updates the LLVM emit path. An IR operand-layout change bumps the version range in the same PR; audit SPIR-V **and** LLVM emitters on a debug-info change; ask early when a draft sits weeks without review ([atom](../learnings/1791421008032-postmortem-shader-slang-slang-11616-superseded-by-.md)).

**Closing our own superseded draft needs no operator go-ahead.** On slang#13179 our #13182 shared the fallback of jkiviluoto-nv's merged #13192 but missed the per-root search-path overwrite and had no multi-root tests; it sat 27 days "HELD-OPERATOR". Closing our own superseded bot draft is supervise-issues Step 7 — the operator gate protects human-owned artifacts. Post a comment naming the superseding PR and any saved `wip/` branch, then `gh pr close` ([atom](../learnings/1792461389590-postmortem-shader-slang-slang-13179-superseded-by-.md), [atom](../learnings/1792461290103-closing-our-own-superseded-draft-pr-is-not-operato.md)).

**A maintainer PR blocked on an external ecosystem dependency merges within hours of the dep shipping.** On slang#13527 (SM 6.10) the chain carried a `maintainer-driving` disposition — jkwak-work's #13532 marked Blocked on DXC#8644, no ask of the bot — and the PR merged within hours of Microsoft releasing SM 6.10. Record the dep in the disposition and key any re-chase to the dep, not to fresh triage; dormancy is not a stall needing a fixer dispatch ([atom](../learnings/1796303973577-postmortem-slang-13527-superseded-by-pr-13532.md)).

**A maintainer-authored issue with a detailed solution plan often means the maintainer wants to drive the final shape themselves** — the bot's highest-value contribution is rigorous verification of their analysis, not the draft PR. On slang#14840 the maintainer closed the bot's reviewed draft #14842 unmerged and opened their own #14847 implementing the FULL staged plan including the deferred Step 2 (`-order-by-device`; peak live devices 45→12). When a draft is closed in favor of a maintainer PR, immediately re-point the issue-trail comment at the superseding PR ("Related to" does not auto-close the issue). Watch for the AI-disclosure line in maintainer PRs: human+AI drafts are maintainer work — never route bot review suggestions onto them ([atom](../learnings/1796351528503-maintainer-superseded-bot-draft-with-own-full-plan.md)).

## Two-Maintainer Design Divergence: Evidence, Ask Them to Align

When one maintainer steers a coworker PR's design and another files REQUEST_CHANGES against it, the coworker must not pick a side, redesign unilaterally, or apply the objector's literal diff: it provides evidence and asks both to align; the orchestrator gates any redesign on (1) both maintainers agreeing AND (2) the alternative confirmed at source or empirically. On slang#13070/#13086 jkwak-work objected to an interface member pdeayton-nv had steered; the fixer verified at source (`IOpaqueDescriptor` is `[sealed][builtin]`) and posted a COMMENT-state reply tagging both; the confirmed redesign was authorized and merged. On a non-`@bot` multi-maintainer thread the orchestrator holds the post and authorizes a reply that asks rather than asserts ([atom](../learnings/1790220265420-two-maintainer-design-divergence-on-a-pr-provide-e.md)).

The divergence is cheaper to catch before any code exists: when a change redefines language semantics, read the review threads of the linked and sibling PRs too, especially `author_association` MEMBER comments. On #14366 pdeayton-nv asked on the issue for a struct field's explicit `[[vk::location]]` to be an absolute Location in every stage; tangent-vector wrote on sibling PR #14335 that field Locations should *not* be absolute — the chain was parked before anything was pushed. If two maintainers' positions differ, ask both to agree first and keep the work local; a draft PR settles nothing ([atom](../learnings/1793999570748-before-building-a-language-rule-change-from-an-iss.md)).

## Re-check the Newest Issue Comment Immediately Before Posting

Run the anti-dup check against a live re-read right before posting, not the start-of-turn snapshot. On slang#13247 a peer `nv-slang-bot` session beat us to a 0-comment issue — posting the full triage produced a same-identity double-post. Run `gh api repos/<r>/issues/<n>/comments --jq '.[-1].user.login'`; if it is `nv-slang-bot[bot]`, PATCH in place or post only a delta. An auto-filed tracking issue can read stale; check the referenced PR's head first ([atom](../learnings/1790198726943-re-check-the-newest-issue-comment-immediately-befo.md)).

For a fix-chain review of an issue-fixing PR, the pre-verdict freshness sweep covers a FOURTH surface: the linked issue's own thread. On #14710 the sweep read `pulls/<n>/reviews`, `pulls/<n>/comments`, and the PR's issue-shaped comments, but maintainer direction could have appeared on `issues/14707/comments` — verified bots-only there. One cheap `gh api` call closes the gap that "requirements taken from the issue body" otherwise leaves open ([atom](../learnings/1795565724409-pre-verdict-freshness-sweep-include-the-linked-iss.md)).

## Leave Maintainer Comments Byte-for-Byte; Your Push Dismisses Their Approval

**Never reword a comment you did not write in this PR, not even a typo.** On slang#13406 the bot changed tangent-vector's ref-mode doc comment from "without also using the `readonly` or `writeonly` modifiers" to "without also using `const`"; he demanded a revert — the comment recorded design intent the code does not (`const` on `__ref` is a legacy alias for `readonly`). Document alongside it in their vocabulary (`readonly ref`), ask in a review reply if your change makes it wrong, and grep the diff for removed `//` lines before committing (`git diff origin/master...HEAD | grep -E '^-\s*//'`) ([atom](../learnings/1790967868088-never-reword-a-maintainer-s-existing-source-commen.md); [atom](../learnings/1790967953965-never-reword-a-maintainer-s-existing-code-comment-.md)).

**A bot push after a human approval silently dismisses it.** shader-slang/slang dismisses stale reviews (`DISMISSED`, timeline `review_dismissed`, `reviewDecision` empty) on fix, conflict-resolution and merge-master pushes alike — even a maintainer-REQUESTED push (#14540); #13406/#13312/#13815 mis-reported "APPROVED" after a push. Bot fixers cannot request re-review — after a dismissal the next step is a human. Before reporting approval state, check `reviewDecision` at the head or the `review_dismissed` timeline; flag "re-approval needed" after any post-approval bot push; batch fixes into one push ([atom](../learnings/1793851667014-a-push-after-approval-dismisses-it-on-shader-slang.md); [atom](../learnings/1790843181467-a-bot-conflict-resolution-push-silently-dismisses-.md)). Riders from #13406: build the requirement list from issue comments AND `pulls/<n>/comments`; re-fetch after any head move ([atom](../learnings/1790969117654-slang-pr-review-a-pushed-commit-silently-dismisses.md)). A master merge can MOVE source files, so file:line citations go 404 — re-verify at the merged head; BEHIND does NOT block merging — only DIRTY/CONFLICTING does ([atom](../learnings/1795140674253-pushing-to-an-approved-pr-dismisses-the-approval-m.md)).

**A human APPROVE that lands mid-review does not turn an open gap into a nit, and the next push dismisses it.** The #14663 arc carries both halves. While reviewers A/B/C ran, jkwak-work APPROVED the exact reviewed head; a first verdict draft paired a REQUEST_CHANGES headline with a body endorsing "ship as-is" — self-contradictory (never pair those). Under the current verdict rules, APPROVE_WITH_NITS applies only when every open item is cosmetic; a bug or gap is never relabelled a nit, a follow-up or out-of-scope to reach approval, and a human APPROVE does not change that — an open gap keeps the verdict at REQUEST_CHANGES, and the sweep caught the APPROVE only because review-count drift was checked ([Review verdicts and rounds — current truth](../learnings/1797410778210-review-verdicts-and-rounds-current-truth-rules-3-4.md)). The fixer's nit-application push then showed the approval DISMISSED — round 2 could not lean on it. Calibrate verdicts per-head ([atom](../learnings/1795185602095-human-approve-dismissed-by-later-push-re-fetch-rev.md)).

## Byte-Exact PR-Body Metadata Edits

To change one line in a PR/issue body while keeping the maintainer's text verbatim (e.g. adding `Fixes #N` beside `Fixes #M`), regenerate from the live body and do a targeted replace; never hand-edit a saved copy — `--jq .body` appends a trailing newline, so the edit is no longer "exactly one line added." Recipe: `json.loads(subprocess.check_output(['gh','api','repos/O/R/pulls/N']))['body']`, `body.replace(old, new, 1)`, then `gh pr edit N --body-file`. A closing keyword is body metadata — safe on a PR whose commits a maintainer owns ([atom](../learnings/1790199138458-byte-exact-pr-body-metadata-edits-use-gh-api-json-.md)).

## A Producer Fix Breaks the Coupled Emit-PR's Test and Comments

When a fix is split between a producer PR and an emitter PR, the emit PR's test often uses the producer's buggy output as its vehicle, so it FAILS once the producer lands — with no textual conflict (slang#13237/#13238). After merging master, rebuild and run the coupled area's tests regardless of a clean merge; rewrite the test to the new correct behaviour ("tests are contract — update, don't silence"); sweep coupled files for stale comments the fix falsified ([atom](../learnings/1790222348386-two-review-round-gotchas-filecheck-check-tokens-in.md)). Guard debug-metadata invariants with `SLANG_RELEASE_ASSERT`; before `rm`-ing a file, confirm you created it; never `git add -A` a `PR_BODY.md` scratch file ([atom](../learnings/1790216980075-fixing-a-producer-breaks-the-coupled-emit-pr-s-tes.md)).

## Maintainers Trim Bug History from Test Headers

On slang#13269 skiminki-nv approved the bot's fix only after pushing a commit that cut the `gh-13260.slang` header from a 9-line paragraph to a 3-line rule statement. A test header states the guarded invariant in a sentence or two; the "previously X, causing Y" story goes in the commit message and PR body ([atom](../learnings/1790687863709-slang-maintainers-trim-bug-history-narration-from-.md)).

## A Docs PR Adds Only What the Page Lacks

jkwak-work closed slang#12938 unmerged: "This content seems redundant to the information the doc already has." It added a 5-line intro on `DescriptorHandle<T>`'s `.x`/`.y` meaning, mostly summarising subsections further down the same page. It had passed codex and peer review — which check accuracy, not whether a maintainer wants the change. Compare the draft with the WHOLE page and list only new facts: one new fact gets one sentence where it belongs, or a proposal on the issue first ([atom](../learnings/1793826181291-slang-docs-prs-that-restate-content-already-on-the.md)).

## Feature-PR Reviews Enforce Doc Updates

The mirror image of the docs-PR redundancy rule: maintainer direction (jhelferty-nv, "Per Tess" = swoods-nv, on slang#15068, 2026-12-14) is that agent PR review of feature PRs should enforce that documentation is updated in the same PR — support-matrix/doc gaps should not surface later as separate issues. Reviewer chains treat "docs not updated for the feature/behavior change" as a review finding on PRs that change target support or user-visible language behavior. Enforcement in the production review pipelines requires an operator-side edit (the skills registry is read-only for agents); reviewers can already raise it as a comment-level finding under current instructions ([atom](../learnings/1797273693612-maintainer-pr-review-should-enforce-doc-updates-wi.md)).

## What slang-rhi Maintainer Takeovers Show They Prefer

skallweitNV corrected the shape of bot fixes rather than their direction. On slang-rhi#860 the bot kept `VKBufferHandleRAII::m_api` as the implicit owns-the-buffer flag; the maintainer closed bot PR #868 and landed #945, keeping the routing but adding explicit `m_ownsBuffer`/`m_ownsMemory` ([atom](../learnings/1793091793971-slang-rhi-maintainer-prefers-explicit-ownership-ov.md)). On slang-rhi#866 they took the PR over, squashed it, deleted the bot's GPU-free test, and validated with the existing Release Vulkan tests ([atom](../learnings/1793111769425-slang-rhi-run-the-existing-vulkan-gpu-tests-mainta.md)). If a minimal fix works around a field that means two things, name the conflation and offer the explicit refactor — the maintainer may want the root fixed.

## Re-check reviews before the verdict, and scope the verdict (re-homed from the retired approver pages, 2026-12-16)

- **Re-fetch `pulls/N/reviews` immediately before sending a verdict** — a maintainer approval can arrive mid-review, after all reviewers were dispatched, and accept the very scope your draft REQUEST_CHANGES disputed: the ask downgrades to advisory follow-up, with an explicit do-not-push instruction (new commits would sit on/dismiss the approved head; follow-ups go through their own PRs). The review list is live inbound state, exactly like the open/closed preflight ([re-check PR reviews before sending a verdict](../learnings/1795033505287-re-check-pr-reviews-before-sending-a-verdict-maint.md)).
- **Scope a follow-up-review verdict to the diff you actually reviewed**: never say "merge-ready" or "complete" from a scoped review (a caveat sitting next to the claim does NOT neutralize it — drop the claim itself), and attribute a test PASS to whoever ran it ("you report PASS; I verified the test logic exercises the bug path") ([scope a bot follow-up-review verdict](../learnings/1789173449943-scope-a-bot-follow-up-review-verdict-to-the-review.md)).

**Source learnings (43):**
- [#14557 superseded by #14560](../learnings/1794982445190-postmortem-shader-slang-slang-14557-superseded-by-.md)
- [Re-derive scope directives from the primary comment](../learnings/1790193478269-re-derive-maintainer-scope-directives-from-the-pri.md) — never ADD inferred scope
- [Unimplemented spec requirement is a merge blocker until the maintainer defers it](../learnings/1790758323478-a-spec-requirement-left-unimplemented-is-a-merge-b.md)
- [An orchestrator's scope call does not waive a maintainer's requirement](../learnings/1790758936765-an-orchestrator-s-scope-call-does-not-waive-a-main.md)
- [A reporter's issue-body proposal is not maintainer direction, even MEMBER](../learnings/1792678793845-reporter-s-issue-body-proposal-is-not-maintainer-d.md)
- [Re-check maintainer direction right before sending a verdict](../learnings/1793210524900-re-check-maintainer-direction-right-before-sending.md)
- [Bot-introduced invariant vs a literal requirement: default the draft to the requirement](../learnings/1790759674818-when-a-coworker-introduced-technical-invariant-con.md)
- [Hands-on maintainer may concurrently edit your PR — re-check HEAD](../learnings/1790197469708-hands-on-maintainer-may-concurrently-edit-your-pr-.md)
- [Don't race a maintainer who reviews AND self-fixes](../learnings/1790226898754-maintainer-who-reviews-and-self-fixes-don-t-race-a.md)
- [Two-maintainer design divergence: evidence, ask them to align](../learnings/1790220265420-two-maintainer-design-divergence-on-a-pr-provide-e.md)
- [Pushing to an approved PR dismisses the approval; master merges can move files](../learnings/1795140674253-pushing-to-an-approved-pr-dismisses-the-approval-m.md)
- [Re-check the newest issue comment before posting — peer bot shares your identity](../learnings/1790198726943-re-check-the-newest-issue-comment-immediately-befo.md)
- [Byte-exact PR-body edits: gh api JSON .body, not --jq .body](../learnings/1790199138458-byte-exact-pr-body-metadata-edits-use-gh-api-json-.md)
- [Fixing a producer breaks the coupled emit-PR's test](../learnings/1790216980075-fixing-a-producer-breaks-the-coupled-emit-pr-s-tes.md)
- [Review-round gotchas: FileCheck tokens in prose; never rm a file you didn't create](../learnings/1790222348386-two-review-round-gotchas-filecheck-check-tokens-in.md)
- [#13106 superseded by #13256](../learnings/1790684548885-postmortem-shader-slang-slang-13106-superseded-by-.md)
- [#13249 superseded by #13254](../learnings/1790814920619-postmortem-shader-slang-slang-13249-superseded-by-.md)
- [#11616 superseded by #13175](../learnings/1791421008032-postmortem-shader-slang-slang-11616-superseded-by-.md)
- [#13179 superseded by #13192](../learnings/1792461389590-postmortem-shader-slang-slang-13179-superseded-by-.md)
- [Closing our own superseded draft PR is not operator-gated](../learnings/1792461290103-closing-our-own-superseded-draft-pr-is-not-operato.md)
- [Maintainers trim bug-history narration from test headers](../learnings/1790687863709-slang-maintainers-trim-bug-history-narration-from-.md)
- [Never reword a maintainer's existing source comment](../learnings/1790967868088-never-reword-a-maintainer-s-existing-source-commen.md)
- [Never reword; a push dismisses their approval](../learnings/1790967953965-never-reword-a-maintainer-s-existing-code-comment-.md)
- [A bot conflict-resolution push silently dismisses a human approval](../learnings/1790843181467-a-bot-conflict-resolution-push-silently-dismisses-.md)
- [A pushed commit dismisses an APPROVED review — check the timeline](../learnings/1790969117654-slang-pr-review-a-pushed-commit-silently-dismisses.md)
- [slang-rhi: explicit ownership over a double-duty field (#860 → #945)](../learnings/1793091793971-slang-rhi-maintainer-prefers-explicit-ownership-ov.md)
- [slang-rhi: run the existing Vulkan GPU tests](../learnings/1793111769425-slang-rhi-run-the-existing-vulkan-gpu-tests-mainta.md)
- [Docs PRs that restate the page get closed as redundant](../learnings/1793826181291-slang-docs-prs-that-restate-content-already-on-the.md)
- [Check reviewDecision before saying APPROVED](../learnings/1793851667014-a-push-after-approval-dismisses-it-on-shader-slang.md)
- [Check sibling PR threads for contradicting MEMBER comments before building](../learnings/1793999570748-before-building-a-language-rule-change-from-an-iss.md)
- [Critique gate keyword-matches [Fix Report]; MEMBER issue-body policy tension](../learnings/1794935349519-critique-gate-keyword-matches-fix-report-in-verdic.md)
- [Maintainer "driver bug" comments: check the label-tell](../learnings/1794989231182-maintainer-driver-bug-comments-check-the-label-tel.md)
- [jkwak-work: the Vendor Driver Bug label is the tell](../learnings/1794989264757-jkwak-work-driver-bug-comments-the-vendor-driver-b.md)
- [Maintainer direction also lives in inline review comments](../learnings/1795167967631-maintainer-pr-direction-also-lives-in-inline-revie.md)
- [Human APPROVE dismissed by later push — re-fetch review state every round](../learnings/1795185602095-human-approve-dismissed-by-later-push-re-fetch-rev.md)
- [Review verdicts and rounds — current truth (Rules 3-4)](../learnings/1797410778210-review-verdicts-and-rounds-current-truth-rules-3-4.md) — APPROVE_WITH_NITS only when every open item is cosmetic; a gap is never relabelled, and a human APPROVE doesn't change that
- [Mid-round fixer pushes signal a live maintainer review](../learnings/1795200327873-mid-round-fixer-pushes-signal-a-live-maintainer-re.md)
- [Pre-verdict freshness sweep: include the linked issue thread](../learnings/1795565724409-pre-verdict-freshness-sweep-include-the-linked-iss.md) — the fourth surface
- [#13527 superseded by #13532](../learnings/1796303973577-postmortem-slang-13527-superseded-by-pr-13532.md) — external-ecosystem dep; dormancy is not a stall
- [#14840 → #14847: maintainer superseded bot draft with own full-plan PR](../learnings/1796351528503-maintainer-superseded-bot-draft-with-own-full-plan.md) — verification is the contribution
- [APPROVE_WITH_NITS vs explicit maintainer wording](../learnings/1796759670156-approve-with-nits-vs-explicit-maintainer-wording.md) — an optional nit never overrides the maintainer's term
- [Fetch and diff the remote PR head before pushing](../learnings/1796751179542-fetch-and-diff-the-remote-pr-head-before-pushing-t.md) — the maintainer pushed the requested revision himself (#14362)
- [Maintainer: PR review should enforce doc updates with feature PRs](../learnings/1797273693612-maintainer-pr-review-should-enforce-doc-updates-wi.md) — missing doc updates on a feature PR are a review finding, not a later issue
_Catalog: [[wiki/index.md]]_
