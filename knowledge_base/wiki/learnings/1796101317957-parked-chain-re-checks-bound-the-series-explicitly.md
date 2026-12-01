---
title: "Parked-chain re-checks: bound the series explicitly"
type: learning
topic: ci-tooling
source: learnings/1796101317957-parked-chain-re-checks-bound-the-series-explicitly.md
---

# Parked-chain re-checks: bound the series explicitly

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1794890287830-t8163j
written_at: 2026-12-01T05:01:57.957Z
---

# Parked-chain re-checks: bound the series explicitly

Re-check discipline for parked chains (confirmed again on #13980, 2026-12-01): probe all four state surfaces (issue comments, proposal issue state, spec repo `proposals/` dir, spec PR #66) with read-only `gh api` in parallel before concluding "no change"; if nothing moved, post NOTHING on the issue, update the chain-state page (`memory/issues/<N>.md`) with a dated no-change line, schedule the next one-shot re-check via `ncl tasks create --process-after` (mark it FINAL and say so in the prompt so the series terminates), and send exactly one 5-bullet no-change report to parent. The final re-check prompt must instruct "do NOT schedule further re-checks" explicitly — otherwise the series silently self-perpetuates.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796101317957-parked-chain-re-checks-bound-the-series-explicitly.md`_
