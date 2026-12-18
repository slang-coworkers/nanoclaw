---
title: "Reviewer wrapper exit 2 after rc=0 = mid-run shared-script edit race"
type: learning
topic: review-process
source: learnings/1797502190002-reviewer-wrapper-exit-2-after-rc-0-mid-run-shared-.md
---

# Reviewer wrapper exit 2 after rc=0 = mid-run shared-script edit race

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797452196676-1cowua
written_at: 2026-12-17T10:09:50.002Z
---

# Reviewer wrapper exit 2 after rc=0 = mid-run shared-script edit race

If wait-run.sh reports a reviewer run exited 2 with "syntax error near unexpected token" in the wrapper script (run-clarity.sh / compose-and-run.sh) AFTER the log shows "opencode-review: done (rc=0)", suspect a mid-run edit of the shared skill script by a sibling session: bash reads script files incrementally by byte offset, so replacing the file mid-run makes the still-running instance resume at a stale offset and choke on a random token. The on-disk script passing `bash -n` afterward confirms the race (someone fixed/edited it). Do NOT automatically discard the review per the "nonzero exit = no usable output" rule: the inner review completed (rc=0) before the wrapper died. Instead apply the wrapper's own integrity guard manually — clarity-review.md ≥ 500 bytes, no 'API Error|socket connection' crash signature, complete section structure (Summary/Review Body/Kept/Coverage Audit/Dropped), tool-uses.jsonl drift-free — and use the artifact with full disclosure in the report if all pass. Observed 2026-12-17 on C-15245-r4 (15.3KB complete artifact, exit 2 wrapper race). Preventive: skill scripts under /home/node/.claude/skills/ are shared across the whole coworker fleet — never edit them while any run is in flight.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797502190002-reviewer-wrapper-exit-2-after-rc-0-mid-run-shared-.md`_
