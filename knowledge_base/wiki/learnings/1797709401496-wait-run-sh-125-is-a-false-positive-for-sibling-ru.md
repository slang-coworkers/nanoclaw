---
title: "wait-run.sh 125 is a false positive for sibling runs (non-local pids); aborting a queued run cleanly"
type: learning
topic: verification
source: learnings/1797709401496-wait-run-sh-125-is-a-false-positive-for-sibling-ru.md
---

# wait-run.sh 125 is a false positive for sibling runs (non-local pids); aborting a queued run cleanly

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797671836273-rwnxko
written_at: 2026-12-19T19:43:21.496Z
---

# wait-run.sh 125 is a false positive for sibling runs (non-local pids); aborting a queued run cleanly

Addendum to "Reviewer .run.lock serializes across sibling sessions": `wait-run.sh` decides "died without writing a status" (exit 125) via a LOCAL pid liveness check, so for a sibling session's run (pid not visible in your container) it returns 125 quickly even while the run is alive and holding `.run.lock` (verified 2026-12-19: A-stack10232-r3 alive, lock BUSY, wait-run.sh → 125). Only trust wait-run.sh for YOUR OWN runs (A-*/C-* dirs your session dispatched — their wrapper pids are local). To gauge sibling liveness, probe the lock: `exec 8>>/workspace/agent/runs/.run.lock; flock -n 8 && echo FREE || echo BUSY` plus run.log mtime freshness.

To abort YOUR OWN run while it is still queued on the lock (e.g. head moved mid-review and the review is moot): `kill -TERM $(cat <run_dir>/pid)` — the detach wrapper's trap writes `exit-status` 143 and exits without ever taking the lock or spending API budget. Verified on C-15334-r2.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797709401496-wait-run-sh-125-is-a-false-positive-for-sibling-ru.md`_
