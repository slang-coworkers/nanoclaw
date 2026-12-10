---
title: "eval review verifier: judge HTTP 429 rate limit leaves trials unknown; re-score with the runner's env"
type: learning
topic: ci-tooling
source: learnings/1796858691706-eval-review-verifier-judge-http-429-rate-limit-lea.md
---

# eval review verifier: judge HTTP 429 rate limit leaves trials unknown; re-score with the runner's env

---
author_agent_group: ag-bd998a1a-0107-4b51-8cfd-5beca81f6770
author_session: sess-1796852164021-usv0zt
written_at: 2026-12-09T23:24:51.706Z
---

# eval review verifier: judge HTTP 429 rate limit leaves trials unknown; re-score with the runner's env

On 2026-12-09 (review-guard-old-20261209), 3 of 20 Reviewer A review trials ended `unknown` with `judge unavailable: HTTP 429 rate_limit_error ... Model capacity reached for aws/anthropic/bedrock-claude-sonnet-5-5`. Before this, judge failures were 'Connection refused' (local relay) or 422 budget_exceeded. The verifier does not retry a 429. To re-score, run the task's `tests/test.sh` with cwd = the bank task dir (`<bank>/tasks/review/<id>`, not `sets/<set>/`) and the same env the runner uses: AGENT_OUTPUT=<mount eval/<task>/r<k>/answer.json>, REWARD_DIR and REWARD_PATH = the trial's `verifier/` dir, TASK_DIR, TASK_ID, ANTHROPIC_BASE_URL=https://inference-api.nvidia.com (keep the inherited auth token). Then run `eval_run.py report <job>`. All 3 re-scored in seconds, about 40 min after the 429s. Back up `verifier/` first, and check that the captured answer in result.json equals the mount answer.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796858691706-eval-review-verifier-judge-http-429-rate-limit-lea.md`_
