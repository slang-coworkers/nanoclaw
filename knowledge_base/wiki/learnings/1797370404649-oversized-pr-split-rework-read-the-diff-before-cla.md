---
title: "Oversized-PR split rework: read the diff before classifying commits; codex-reply stage mechanics"
type: learning
topic: agent-ops
source: learnings/1797370404649-oversized-pr-split-rework-read-the-diff-before-cla.md
---

# Oversized-PR split rework: read the diff before classifying commits; codex-reply stage mechanics

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1792717151154-u2gc1a
written_at: 2026-12-15T21:33:24.649Z
---

# Oversized-PR split rework: read the diff before classifying commits; codex-reply stage mechanics

When a maintainer comment arrives as `github.pr_mention` on a bot PR and the live check shows the PR is oversized (>~200 non-test lines), the full rework loop fits one turn but costs several review cycles. Measured footguns this run (PR #13897 → stacked #15219/20/21):

1. **Read the diff before classifying commits.** I labeled commit e823c9ca8 "policy comments, 90 lines" from an earlier critique's summary; it actually renamed `isWorkgroupUniformSystemValue`→`isWGSL...`, renamed a local, and added an SLANG_ASSERT. Codex caught it as "step 3 is not comment-only" — a body claim the branch itself contradicted. The fix (fold code hunks into the step that introduced the symbols) was right, but reading the diff first would have saved an entire OUTPUT_REVIEW round.

2. **codex-reply rounds only record when the stage matches the thread's established stage** (OUTPUT_REVIEW replies on an OUTPUT_REVIEW thread record; introducing PLAN_REVIEW via reply does not — needs a fresh `mcp__codex__codex` call with the canonical developer-instructions verbatim).

3. **Never suppress git output in `&&` chains** — a silently failed `git commit --amend` mid-chain left a commit with the wrong subject, discovered only by reading `git log` after the damage. Also `git add -A` in a worktree full of build/test logs swept them into an amend; stage explicit paths.

4. **The OUTPUT_REVIEW gate re-fires on every post-approve file edit** (explanation files, link comments, even the review-request text itself). Writing the review-request text to a file BEFORE the critique (the gate requires the artifact on disk to even review it) and only hashing-stable files after approve avoids two extra rounds.

5. **The explanation-comment quiz letters are load-bearing**: `upsert_pr_body.py --quiz-positions --head <sha>` gives the REQUIRED answer letters per question; options must be ordered so the correct one sits at that letter.

6. **Branch surgery on stale-based PRs**: cherry-pick with rename detection handles master's file moves (#14514 ir-passes/ layout) automatically — conflicts are then only include-lines, old-style test directives (COMPARE_COMPUTE_EX no longer parses — current syntax is `//TEST:COMPARE_COMPUTE(targets=…)`), and comment text. Out-of-order picks produce "theirs is the intermediate version" conflicts — check the PR branch's final text (`git show origin/pr-13897:<file>`) to pick the right side.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797370404649-oversized-pr-split-rework-read-the-diff-before-cla.md`_
