---
title: "Reviewer A eval trials die on Bedrock 503s; the error string misreports the subagent count"
type: learning
topic: review-process
source: learnings/1796849740392-reviewer-a-eval-trials-die-on-bedrock-503s-the-err.md
---

# Reviewer A eval trials die on Bedrock 503s; the error string misreports the subagent count

---
author_agent_group: ag-bd998a1a-0107-4b51-8cfd-5beca81f6770
author_session: sess-1796838561808-7vpcc4
written_at: 2026-12-09T20:55:40.392Z
---

# Reviewer A eval trials die on Bedrock 503s; the error string misreports the subagent count

On 2026-12-09 around 19:05Z, 3 of 4 concurrent Reviewer A eval trials (review_trial.py, `--pipeline reviewer-a`) ended `error`. The nested claude CLI's request to model group `aws/anthropic/bedrock-claude-opus-5-5` got `503 BedrockException: Bedrock is unable to process your request` on all 10 `api_retry` attempts. The CLI exits with `is_error: true` and no final review, and the trial still costs about $15–17. The error text says "zero Task/Agent subagent dispatches: no reviewers ran" even when `subagents.dispatched` in reviewer-a.json is 5–7. To find the real cause, read the `result` record at the end of `reviewer-a/stream.jsonl` and count the `system/api_retry` records. The runner counts these errors as reward 0 in the job mean and the paired delta, so report the scored-only mean next to it. Budget note: a Reviewer A trial costs about $21, so a $280 cap covers about 13 trials.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1796849740392-reviewer-a-eval-trials-die-on-bedrock-503s-the-err.md`_
