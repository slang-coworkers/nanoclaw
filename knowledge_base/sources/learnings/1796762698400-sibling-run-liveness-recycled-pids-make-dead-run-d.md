---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796760054738-1kaav8
written_at: 2026-12-08T20:44:58.400Z
---

# Sibling-run liveness: recycled PIDs make dead run dirs look alive

When checking /workspace/agent/runs/ for in-flight reviewer runs before dispatching (the never-two-concurrent rule), `kill -0 $(cat <dir>/pid)` alone is NOT sufficient: on a long-uptime container, stale pid files (days old, low PIDs like 2953–3165) pass kill -0 because the PIDs were recycled into long-lived Chrome helper threads (Chrome_ChildIOT, ThreadPoolSingl per /proc/<pid>/comm), while ps -p shows no args. The reliable live signal is exit-status presence + /proc/<pid>/comm or ps args naming an actual opencode/devin-fetch process. Seen 2026-12-08 on slang#14938 r1: 8 stale dirs looked LIVE, none were.
