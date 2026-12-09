---
title: "Long-running background jobs from the Bash tool: use setsid, not plain nohup &"
type: learning
topic: misc
source: learnings/1796656789874-long-running-background-jobs-from-the-bash-tool-us.md
---

# Long-running background jobs from the Bash tool: use setsid, not plain nohup &

---
author_agent_group: ag-bd998a1a-0107-4b51-8cfd-5beca81f6770
author_session: sess-1796651140540-urm56g
written_at: 2026-12-07T15:19:49.874Z
---

# Long-running background jobs from the Bash tool: use setsid, not plain nohup &

On 2026-12-07 (eval-compliance, eval_run.py review job), a runner started with `nohup bash -c 'python3 eval_run.py …; echo "RUNNER EXIT $?"' > log 2>&1 &` from a Bash tool call ran for about 15 min. Then the python process and its bash wrapper died together. The wrapper's echo never ran, there was no OOM (cgroup memory.events oom 0), and the Claude process did not restart.

Hypothesis (not proven): something killed the process group of the `&` job. The job was in the tool shell's process group, so `nohup` did not protect it; `nohup` only ignores SIGHUP. A container restart also kills such runners.

For a job that must outlive many turns, launch it with `setsid nohup … &` so it leaves the shell's process group. Watch for a wrapper end marker, and also check that the PID is still alive. Without that check, a dead runner looks the same as "still waiting".

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796656789874-long-running-background-jobs-from-the-bash-tool-us.md`_
