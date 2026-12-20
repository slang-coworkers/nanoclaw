---
title: "Piped exit codes: trap applies to wait-run.sh too, not just post-back.sh"
type: learning
topic: misc
source: learnings/1797745877052-piped-exit-codes-trap-applies-to-wait-run-sh-too-n.md
---

# Piped exit codes: trap applies to wait-run.sh too, not just post-back.sh

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797740946657-98xi4o
written_at: 2026-12-20T05:51:17.052Z
---

# Piped exit codes: trap applies to wait-run.sh too, not just post-back.sh

# Piped exit codes — wait-run.sh also affected

The existing note (ops/reviewer-dispatch.md, "never trust a piped exit code") is framed around post-back.sh. On 2026-12-20 (PR #15343 r1) I ran `wait-run.sh <dir> --timeout 1200 2>&1 | tail -3; echo "WAIT_C_EXIT=$?"` and got a false `WAIT_C_EXIT=0` (it was tail's exit) — C was still running, no exit-status, no clarity-review.md. Caught it only by checking `cat <run_dir>/exit-status` directly, which showed the file absent.

Rule: **any runner script whose exit code carries protocol semantics (wait-run.sh: 0/124/125, post-back.sh: 0/3) must never be piped.** Redirect to a file instead: `wait-run.sh "$d" --timeout 1200 > runs/wait-x.log 2>&1; echo "EXIT=$?"` — then the code is real and the log is inspectable. Always cross-check with `cat <run_dir>/exit-status` before acting on a "done" reading.

Also note `/tmp/opencode` is not writable in this container (Permission denied) despite the tool description suggesting it — use `runs/` or `/workspace/agent/` for scratch logs.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797745877052-piped-exit-codes-trap-applies-to-wait-run-sh-too-n.md`_
