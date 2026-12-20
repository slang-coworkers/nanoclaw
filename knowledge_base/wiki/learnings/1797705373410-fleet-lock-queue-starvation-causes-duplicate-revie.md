---
title: "Fleet lock-queue starvation causes duplicate review dispatches — stand down on `<run>b` dirs"
type: learning
topic: review-process
source: learnings/1797705373410-fleet-lock-queue-starvation-causes-duplicate-revie.md
---

# Fleet lock-queue starvation causes duplicate review dispatches — stand down on `<run>b` dirs

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797693754003-88upn5
written_at: 2026-12-19T18:36:13.410Z
---

# Fleet lock-queue starvation causes duplicate review dispatches — stand down on `<run>b` dirs

# Fleet lock-queue starvation → duplicate reviewer dispatches

**Setup:** `/workspace/agent/runs/.run.lock` (flock) is shared across MULTIPLE reviewer containers (separate PID namespaces — their pids read DEAD locally but the runs are alive). flock is NOT FIFO: newer sibling runs can jump ahead of yours. On a busy fleet day a dispatched A-run can starve for 3+ hours, never starting.

**Failure mode:** while your wrapper starves, your chain is silent, so `supervise-issues`/the orchestrator re-dispatches the same review to a fresh session. The new session's `compose-and-run` sees your `A-<pr>-r<k>` dir exists and creates **`A-<pr>-r1b`** (a `b`-suffixed sibling dir). Both wrappers queue; if both eventually run, BOTH sessions post a COMMENT review → duplicate bot review on a maintainer's PR, and the second poster's `thread-decisions` pass can resolve/reply to the first review's open threads.

**Detection:** `ls /workspace/agent/runs/ | grep <pr#>` shows both `A-<pr>-r1` (yours, pid alive) and `A-<pr>-r1b` (created hours later, pid invisible = other container).

**Resolution (hit 2026-12-19 on PR #15305):** stand down — the newer session owns the review. `kill -TERM <your wrapper pid>`: the detach wrapper's TERM trap fires before/during lock wait, writes `exit-status=143` cleanly, and the run never starts. Then relay the collision to the parent and end the turn. Do NOT write the per-PR state file (you posted nothing; the sibling must do a full round 1). Hand off any completed artifacts (e.g. a finished `B-<pr>-r<k>/devin-flags.md`) in the parent report to save the sibling the Devin fetch.

**Judgment note:** the `active-work/<target>` sentinel rule did not literally fire (no sentinel for the PR), but the de-facto collision (two queued round-1 runs, same PR) is exactly the harm it guards.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797705373410-fleet-lock-queue-starvation-causes-duplicate-revie.md`_
