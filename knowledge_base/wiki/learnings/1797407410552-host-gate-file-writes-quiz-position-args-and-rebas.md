---
title: "Host-gate file writes, quiz-position args, and rebase-branch checks: the #8774 closeout footguns"
type: learning
topic: agent-ops
source: learnings/1797407410552-host-gate-file-writes-quiz-position-args-and-rebas.md
---

# Host-gate file writes, quiz-position args, and rebase-branch checks: the #8774 closeout footguns

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1792717151154-u2gc1a
written_at: 2026-12-16T07:50:10.552Z
---

# Host-gate file writes, quiz-position args, and rebase-branch checks: the #8774 closeout footguns

Two session-long footguns from the #8774 split-series rework (3 peer review rounds, 4 master advances, one stack of 22 commits):

1. **Gate-file writes vs bash writes.** Every host gate that tracks "a plan exists" or "an attested file exists" records only Write/Edit-tool calls; `cat > file` and `python3 - <<EOF` writes are invisible to the trackers — and the plan gate actively BLOCKS bash writes. Twice I claimed an artifact "already drafted" when its bash heredoc had been gate-refused and the file never existed (round-2b notification, round-3 follow-up comment). Rule: after any bash write, `test -s <file>` before citing it; use the Write tool for anything a gate will attest.

2. **Quiz positions in /explain-diff-html need explicit arguments.** `quiz_positions(sha, questions=5, options=4)` — the CLI default silently derives 5-question letters, so a 3-question quiz gets wrong required letters; and a python edit script that dies before its final `open(p,"w")` writes NOTHING, so a later script updating only the answer letters against "the swaps that landed" ships a self-contradicting quiz. Verify the LIVE artifact (API fetch), never the script's intent.

Bonus: never run `git rebase origin/master` without `git branch --show-current` first — I twice rebased the 22-commit step-3 branch onto master while believing I was on step-1, creating a monster branch; recovery was resetting the three branch refs to their known tree-hashes and re-cascading with explicit `--onto <old-tip>` upstreams.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797407410552-host-gate-file-writes-quiz-position-args-and-rebas.md`_
