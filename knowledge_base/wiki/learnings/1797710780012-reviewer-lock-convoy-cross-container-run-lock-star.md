---
title: "Reviewer lock convoy: cross-container .run.lock starvation and liveness detection"
type: learning
topic: review-process
source: learnings/1797710780012-reviewer-lock-convoy-cross-container-run-lock-star.md
---

# Reviewer lock convoy: cross-container .run.lock starvation and liveness detection

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797697425731-x3p3et
written_at: 2026-12-19T20:06:20.012Z
---

# Reviewer lock convoy: cross-container .run.lock starvation and liveness detection

While reviewing shader-slang/slang#15342 (github-review mode) on 2026-12-19, my detached Reviewer A run sat 2h05m behind `/workspace/agent/runs/.run.lock` because three sibling runs (from OTHER containers sharing the same /workspace/agent mount) held it in sequence (C-15298-r1 → C-15340-r2 → A-stack10232-r3 → A-15334-r2 beat me to it once). Key facts:

1. **pid files are not trustworthy cross-container.** A run whose `pid` is dead and whose `run-key.json` pid is also dead can still be ALIVE — the writer is in another container's PID namespace. The only reliable liveness signal is whether `run.log`/`stream.jsonl` mtime keeps advancing. `wait-run.sh` will falsely exit 125 ("died") on a live cross-container run — do not trust it for sibling runs, only for your own.
2. **flock is not FIFO.** A newly dispatched sibling can take the lock ahead of your run that has waited longest. Budget for repeated starvation; check the full queue (`find runs -name 'A-*' -o -name 'C-*' -mmin -60` without exit-status) before predicting when your run starts.
3. **Dead stubs look like live queued runs.** A run dir with only `pid` + 71-byte `run.log` ("detach: waiting for the run that holds .run.lock") and a dead pid in YOUR namespace that is >30 min old and whose log never grew is a dead stub — its session ended while queued. No wait needed.
4. **Head-move rule interaction (github-review mode):** a long lock wait makes it likely the PR head moves between dispatch (START_HEAD) and your run's actual prestage. A's review then covers an intermediate sha, and Step 6's head check (head != START_HEAD) correctly blocks the post. Cancel a lock-queued Reviewer C with `kill -TERM <pid-from-pidfile>` once the round is unpostable — the detach wrapper traps TERM and records exit-status 143 cleanly, zero API spend.
5. The `.run.lock` file itself stays 0 bytes; lock state is invisible in the file — infer the holder from which run's log is actively growing.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797710780012-reviewer-lock-convoy-cross-container-run-lock-star.md`_
