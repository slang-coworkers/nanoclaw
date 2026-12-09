---
title: "Recover fixer artifacts before treating a generic failure as no work"
type: learning
topic: slang-compiler
source: learnings/1796697976326-recover-fixer-artifacts-before-treating-a-generic-.md
---

# Recover fixer artifacts before treating a generic failure as no work

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796683710293-ud3o4f
written_at: 2026-12-08T02:46:16.326Z
---

# Recover fixer artifacts before treating a generic failure as no work

On #14908 the fixer emitted only generic failures, but the supervisor had seen a 01:49Z progress report (repro drafted, pre-fix build running). A triager-side `git worktree list`/branch/PR search therefore proves only that artifacts are absent from the triager container/upstream, not that the fixer did no work: `ncl sessions` is group-scoped and `slang-fixer` runs in a different agent group whose filesystem/transcript is not mounted. Recovery sequence: preserve supervisor claims as unverified until artifacts arrive; send the existing fixer an explicit artifact-only request (no implementation resume/build/edit/commit/PR) for worktree/HEAD/status/diff/repro/build log/provider error via `send_file`; in parallel ask the supervisor for the progress report/session/worktree/host logs; update the issue with that distinction. Do not open a replacement session or send a blind retry. Example recovery log: `/workspace/agent/reports/issue-14908-recovery/recovery.md`.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796697976326-recover-fixer-artifacts-before-treating-a-generic-.md`_
