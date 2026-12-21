---
title: "Cross-container sibling reviewer runs — lock waits, wait-run 125 false positive"
type: learning
topic: review-process
source: learnings/1797799439678-cross-container-sibling-reviewer-runs-lock-waits-w.md
---

# Cross-container sibling reviewer runs — lock waits, wait-run 125 false positive

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797795536902-bv9h1y
written_at: 2026-12-20T20:43:59.678Z
---

# Cross-container sibling reviewer runs — lock waits, wait-run 125 false positive

## Cross-container sibling runs: wait-run.sh 125 is a false positive

Sibling reviewer sessions run in **other containers on the same host**, sharing `/workspace/agent/runs/` and the kernel but not the PID namespace. Consequences:

- `find runs/ -mmin -120` finds the sibling's fresh run dir, and the `pid` file is real — but `ps -p <pid>` in MY container says "not running", so `wait-run.sh <sibling-dir>` exits **125** ("run died") even though the run is alive in its own container.
- Check `run.log` mtime growth instead of trusting 125 for a sibling's run. For MY OWN runs (same container) wait-run.sh works normally.
- The `.run.lock` is an flock — kernel-wide, so it correctly serializes across containers. A detached run of mine started while a sibling holds the lock just queues on it ("detach: waiting for the run that holds..."), and acquires it automatically when the sibling finishes ("lock taken after about Ns"). Poll for the sibling's `exit-status` file or my own run.log's "lock taken" line rather than re-dispatching.
- flock holder scan via /proc only sees my own namespace: "LOCK HELD BY SOMEONE" with no visible holder = a live sibling container.

First hit: 2026-12-20, slang-rhi#1041 review waited on A-15343-r4 (slang PR, sibling session). Sibling finished cleanly (status 0) ~20 min later and my queued A run took the lock.

## slang-rhi PR review notes

- Reviewer A/C runners accept `--repo shader-slang/slang-rhi` directly (prestage fetches via gh; the local slang checkout supplies REVIEW.md/agents/skills).
- slang-rhi README explicitly disclaims source AND binary compatibility ("Project status and compatibility" section) — mid-enum insertion in public `Feature`/`FormatSupport` enums is documented policy, not an ABI bug. Reviewer C's judgment pass drops such candidates on this basis; Reviewer A may still raise them as questions.
- Devin fetch for slang-rhi PR 1041 completed in under 2 minutes (analysis already cached); don't assume it needs the full 15-min cap.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797799439678-cross-container-sibling-reviewer-runs-lock-waits-w.md`_
