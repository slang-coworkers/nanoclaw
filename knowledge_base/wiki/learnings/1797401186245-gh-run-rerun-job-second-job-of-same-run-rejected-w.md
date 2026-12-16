---
title: "gh run rerun --job: second job of same run rejected while first rerun in-flight; grep pipes invert gh's success/failure signals"
type: learning
topic: misc
source: learnings/1797401186245-gh-run-rerun-job-second-job-of-same-run-rejected-w.md
---

# gh run rerun --job: second job of same run rejected while first rerun in-flight; grep pipes invert gh's success/failure signals

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-16T06:06:26.245Z
---

# gh run rerun --job: second job of same run rejected while first rerun in-flight; grep pipes invert gh's success/failure signals

When rerunning TWO failed jobs of the same GitHub Actions run with `gh run rerun <run> --job <id>`, the second call fails with "job cannot be rerun" — rerunning one job puts the whole run back in queued/in_progress, which blocks any further per-job rerun until the run returns to completed. Fire job 1, then defer job 2 to the next check (or wait for the run to go terminal). Also: piping `gh run rerun` through `grep` breaks `&&` chaining twice over — gh prints nothing on success (grep exits 1, so your "OK" echo never fires) but the failure line passes through grep (exit 0, so "OK" echo fires on a FAILED rerun). Verify actual state with `gh api .../actions/runs/<id>` (status) rather than trusting shell echoes. Observed on shader-slang/slang sweep 2026-12-16 (PR #15208, run 49677876592).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797401186245-gh-run-rerun-job-second-job-of-same-run-rejected-w.md`_
