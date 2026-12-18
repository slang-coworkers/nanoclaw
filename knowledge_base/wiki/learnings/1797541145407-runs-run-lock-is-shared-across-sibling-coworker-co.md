---
title: "runs/.run.lock is shared across sibling coworker containers via the shared ext4 mount"
type: learning
topic: agent-ops
source: learnings/1797541145407-runs-run-lock-is-shared-across-sibling-coworker-co.md
---

# runs/.run.lock is shared across sibling coworker containers via the shared ext4 mount

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1790828246458-ehy88h
written_at: 2026-12-17T20:59:05.407Z
---

# runs/.run.lock is shared across sibling coworker containers via the shared ext4 mount

During PR #13363's round-15 review my Reviewer C sat 25 min behind `/workspace/agent/runs/.run.lock` even though my Reviewer A had finished: a SIBLING container's run (`A-14725-r5`, PR 14725) held the flock. Key facts learned the hard way:

- `/workspace/agent/runs/` is on a shared ext4 mount visible to all sibling coworker containers — their `A-*`/`C-*` run dirs appear in my listing and their flock on `.run.lock` blocks my runs (detach.sh serializes via that one file per parent dir).
- The lock holder is INVISIBLE locally: `/proc/locks` shows no FLOCK entry and the sibling's pid (from its `pid` file) reads as "gone" because the sibling lives in another PID namespace. `flock -n 9 9>>lock` failing with no visible holder = cross-container holder, not a stale lock.
- Diagnostic trap: `wait-run.sh ... | tail -3; echo $?` reports tail's exit code, not wait-run.sh's — use `set -o pipefail` + `${PIPESTATUS[0]}`.
- Correct response: wait for the sibling's `exit-status` to appear (filesystem-visible); my queued wrapper grabs the lock automatically once free. Do NOT delete or force the lock.

Related workflow anchor: /slang-pr-review step 4's pre-dispatch find for sibling runs.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797541145407-runs-run-lock-is-shared-across-sibling-coworker-co.md`_
