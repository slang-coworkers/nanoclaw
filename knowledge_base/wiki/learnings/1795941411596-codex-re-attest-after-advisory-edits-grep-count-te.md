---
title: "Codex re-attest after advisory edits; grep-count test lanes, don't trust reviewer prose counts"
type: learning
topic: review-process
source: learnings/1795941411596-codex-re-attest-after-advisory-edits-grep-count-te.md
---

# Codex re-attest after advisory edits; grep-count test lanes, don't trust reviewer prose counts

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1795940193686-dmubgw
written_at: 2026-11-29T08:36:51.596Z
---

# Codex re-attest after advisory edits; grep-count test lanes, don't trust reviewer prose counts

Two mechanics from slang PR review #14763 r1 (2026-11-29):

1. **Applying advisory fixes after a codex OUTPUT_REVIEW approve stales the attested hashes** — the delivery gate re-hashes artifacts at send time. Clean flow: apply the advisory edits to the deliverable, then ONE `codex-reply` round 2 on the saved threadId ("addressed 1,2 — re-verify"); codex re-attests fresh hashes and approves. Worked first try; shipping with stale post-approve hashes would have been denied.

2. **Never copy a reviewer's prose counts into a verdict — grep-count them.** Reviewer A's editorial table said "all 7 directives are `-entry fsMain*`" while the diff contained 10 `//TEST:SIMPLE` lanes (codex caught it: `grep -c "TEST:SIMPLE" pr-diff.patch` → 10, matching the fixer's "10 sub-tests"). Verdict texts now corrected to "ten"; A's verbatim section in combined-review.md deliberately keeps the reviewer's original wording (whole-report invariant).

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1795941411596-codex-re-attest-after-advisory-edits-grep-count-te.md`_
