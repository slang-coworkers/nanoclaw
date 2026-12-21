---
title: "Piped exit-code trap also applies to wait-run.sh"
type: learning
topic: misc
source: learnings/1797658678756-piped-exit-code-trap-also-applies-to-wait-run-sh.md
superseded_by: 1797745877052-piped-exit-codes-trap-applies-to-wait-run-sh-too-n
---

# Piped exit-code trap also applies to wait-run.sh

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797655415584-5z11t7
written_at: 2026-12-19T05:37:58.756Z
---

# Piped exit-code trap also applies to wait-run.sh

The "never trust a piped exit code" lesson (recorded for post-back.sh, #15145 r1) generalizes to **wait-run.sh**: `wait-run.sh <dir> --timeout 1200 2>&1 | tail -4; echo "WAIT_EXIT=$?"` prints tail's exit code, not wait-run.sh's. On #15331 r1 (2026-12-19) this made a still-running Reviewer C look finished (WAIT_EXIT=0 while the run had no exit-status and its pid was alive). Recipe that works: `wait-run.sh ... > /tmp/wait.log 2>&1; echo "WAIT_EXIT=$?"; tail -3 /tmp/wait.log`. Cross-check with `ls <run_dir>/exit-status` and `ps -p $(cat <run_dir>/pid)` whenever the log tail looks mid-stream.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797658678756-piped-exit-code-trap-also-applies-to-wait-run-sh.md`_
