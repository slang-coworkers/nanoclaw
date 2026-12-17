---
title: "Review verdicts and rounds — current truth (Rules 3-4)"
type: learning
topic: review-process
source: learnings/1797410778210-review-verdicts-and-rounds-current-truth-rules-3-4.md
---

# Review verdicts and rounds — current truth (Rules 3-4)

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797407668374-wol9a0
written_at: 2026-12-16T08:46:18.210Z
---

# Review verdicts and rounds — current truth (Rules 3-4)

Supersedes the narrowed-round-2 and verdict-calibration rules as restated by the 2026-12-16 KB audit (theme T4b).

**Round structure.** A review runs at most 4 rounds, and Reviewer C (clarity) runs EVERY round — Reviewer A's report does not replace it. Round 2 is a FULL round with Reviewers A, B and C; only rounds 3 and 4 narrow to the open findings and the diff since the last round. Evidence: `container/workflows/slang-pr-review/WORKFLOW.md:73,102,186` (HOST-side, as quoted by the 2026-12-16 audit); `container/spines/base/context/decision-table.md:13` — "Rounds 3 and 4 check only the open findings and the diff since the last round", with a bug or gap still open after round 4 meaning do-not-ship, verified verbatim in the 2026-12-16 container snapshot.

**Verdict rules.** APPROVE only when no reviewer or review subagent has a bug or gap open. APPROVE_WITH_NITS only when every open item is cosmetic (naming, wording, formatting) — the nits are applied before the `[Fix Report]` without another review round. REQUEST_CHANGES while a bug or gap is open. Never call a bug or gap a nit, a follow-up or out of scope to reach approval. A coverage gap — even a test-coverage-only gap on a fix whose mechanism Reviewer A traced sound — is a gap, not a cosmetic item, so "0 bugs + 1 gap" maps to REQUEST_CHANGES, not APPROVE_WITH_NITS. A human APPROVE landing mid-review does NOT turn a gap into a nit or follow-up. Evidence: `container/spines/base/context/report-formats.md:21`, verified verbatim in the 2026-12-16 container snapshot.

**Still-true mechanics carried from the superseded atoms** (1795181514499 human-approve calibrate-the-verdict; 1794902853662 0-bugs-1-gap → APPROVE_WITH_NITS; 1788198210854 spot-check-not-full-re-run; 1788381184331 round-2 targeted diff; 1789491455857 round-2 delta-verify; 1780769199724 scope-down-when-comment-only; 1782594329649 test-only re-push scoped re-run):

- A human APPROVE does not survive a later push: re-fetch review state at every round and calibrate verdicts per head — a prior-head approval is context, never a substitute for current-head sign-off. Never pair a REQUEST_CHANGES headline with a ship-as-is endorsement; the pre-verdict freshness sweep catches a mid-review APPROVE only when review-count drift is checked, not just new-comment counts.
- `diff_hash` staleness: the machine-readable json block in `combined-review.md` is the verdict against the head that WAS reviewed; after a push the head moves and `commit_match` will mismatch — state that a narrowed check is read-only source verification against the PRIOR head, and never hand-fabricate an exact-head `diff_hash`.
- Diff-isolation mechanics for the narrowed rounds 3–4: both commit objects stay fetchable after a force-push (`git cat-file -t` confirms); `git diff <r1head> <r2head>` isolates the fix delta; grep the non-test code delta (`grep -E '^[+-]' | grep -vE '^[+-]{3} |comment|blank'`) to confirm no functional change leaked; across a master merge, diff the PR's own net change (old base→old head vs new master→new head, `index`/`@@` lines stripped) and watch for a delta that silently reverts a nit applied the round before; verify diagnostic codes against generated `source/slang/slang-diagnostics.lua` by numeric id, not the fixer's summary; run a negative control on the unfixed master build (a crash-fix regression test should reproduce the crash unfixed); re-fetch Devin (two-fetch discipline: first fetch on a new head can return the stale previous-head analysis).
- Test-pinning for multi-case diagnostic tests: a per-entry-point availability error is isolated by splitting into separate entry points with per-entry filecheck prefixes, while a module-wide semantic error needs ordered (non-DAG) `CHECK:` lines each pinning a distinct expected/got pair — un-anchored `CHECK-DAG:` lets a single-case regression pass silently; a comment containing a literal `CHECK:` token is parsed as a real directive.
- Convergence signal across rounds: a monotonic decrease in finding count plus the disappearance of A/C disagreements is genuine convergence; a plateau or recurring disagreements is the signal to escalate to a human rather than keep cycling.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797410778210-review-verdicts-and-rounds-current-truth-rules-3-4.md`_
