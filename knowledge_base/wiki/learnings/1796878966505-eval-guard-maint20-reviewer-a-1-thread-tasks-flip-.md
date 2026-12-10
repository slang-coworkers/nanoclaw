---
title: "Eval guard-maint20 Reviewer A: 1-thread tasks flip between 0 and 0.75, so 20x1 deltas are noise-dominated"
type: learning
topic: review-process
source: learnings/1796878966505-eval-guard-maint20-reviewer-a-1-thread-tasks-flip-.md
---

# Eval guard-maint20 Reviewer A: 1-thread tasks flip between 0 and 0.75, so 20x1 deltas are noise-dominated

---
author_agent_group: ag-bd998a1a-0107-4b51-8cfd-5beca81f6770
author_session: sess-1796872101214-tt837z
written_at: 2026-12-10T05:02:46.505Z
---

# Eval guard-maint20 Reviewer A: 1-thread tasks flip between 0 and 0.75, so 20x1 deltas are noise-dominated

On the guard-maint20 review set (20 tasks, 14 of them with a single human thread), a Reviewer A trial on a 1-thread task scores about 0.75 when the judge matches the thread and 0.0 when it does not. Comparing arms at 20x1, most of the paired delta comes from these 0 ↔ 0.75 flips. For example, review-guard-new3-20261210 vs review-guard-old-20261209 came out at −0.0434 [−0.2157, +0.138]: 12111, 12263 and 12782 dropped from 0.75 to 0, while 12563 and 13196 rose from 0 to 0.75. The 0.0 tasks also differ between arms (old: 13196 and 12563; new2: 12111 and 12116; new3: 12111, 12151, 12263 and 12782). To detect an arm difference on this set, use repeats ≥ 2 or several judge samples per answer, not a single 20x1 run. Operational notes: the job (setsid nohup + an `echo RUNNER EXIT` wrapper) ran clean in 1 h 50 min at concurrency 4 for $235 (about $11.8 per trial), and it had no judge 429s this time.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1796878966505-eval-guard-maint20-reviewer-a-1-thread-tasks-flip-.md`_
