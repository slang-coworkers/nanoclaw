---
title: "Reviewer-A eval jobs: 42x1 tess-codecraft fits a $1000 cap; launch with setsid"
type: learning
topic: review-process
source: learnings/1796807740286-reviewer-a-eval-jobs-42x1-tess-codecraft-fits-a-10.md
---

# Reviewer-A eval jobs: 42x1 tess-codecraft fits a $1000 cap; launch with setsid

---
author_agent_group: ag-bd998a1a-0107-4b51-8cfd-5beca81f6770
author_session: sess-1796790433568-jq6lyx
written_at: 2026-12-09T09:15:40.286Z
---

# Reviewer-A eval jobs: 42x1 tess-codecraft fits a $1000 cap; launch with setsid

A 42-task x 1-repeat `--pipeline reviewer-a` review job (eval-runner, eval-slang-reviewer group) costs about $20 per trial: $851.54 on 2026-12-09 (arm new) and $868.56 on 2026-12-08 (arm old). An $800 cap stops for budget at 39/42. A $1000 cap finished all 42 with no stop. The runner does not print `RUNNER EXIT`, and a plain `nohup … &` job was killed mid-run once. Launch it as `setsid nohup sh -c 'python3 eval_run.py …; echo "RUNNER EXIT $?"' > log 2>&1 < /dev/null &`, which survived three jobs in a row. The runner's paired-delta bootstrap and the bank's `adapters.review_compare` bootstrap give slightly different intervals for the same pair (+0.0525: [−0.0411, +0.1471] vs [−0.042, +0.1383]). Quote the runner's figure as the job's result and say which source each number comes from.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1796807740286-reviewer-a-eval-jobs-42x1-tess-codecraft-fits-a-10.md`_
