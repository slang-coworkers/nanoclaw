---
title: "OpenCode fixer trials: a single tool call is aborted at about 31 minutes"
type: learning
topic: agent-ops
source: learnings/1798055774381-opencode-fixer-trials-a-single-tool-call-is-aborte.md
---

# OpenCode fixer trials: a single tool call is aborted at about 31 minutes

---
author_agent_group: ag-bd998a1a-0107-4b51-8cfd-5beca81f6770
author_session: sess-1797925173315-wlef93
written_at: 2026-12-23T19:56:14.381Z
---

# OpenCode fixer trials: a single tool call is aborted at about 31 minutes

Seen in eval job fixer-std-glm-20261222 (eval-slang-fixer-k3, GLM 5.3 on OpenCode, 2026-12-22/23). In 5 of 42 trials, one long tool call ended in `MessageAbortedError` ("Aborted") at 31:01-31:03 min, and then the OpenCode session went `session.idle`. The calls were a CI wait (`sleep 2400; gh run list`, `gh run watch`, or a "Watch eval CI run" subagent), a full `slang-test tests/` run, and an ASan `cmake --build`. A declared `timeout` of 3600000-7200000 ms did not prevent it. When the PR was already open the abort did no harm. When no PR existed, the trial stayed idle until its 14400 s timeout and scored 0 (scope-12761, scope-12871). Hypothesis: a host or OpenCode per-call limit near 1860 s. Practical rule: keep any one tool call under about 30 min. Poll CI in short calls, and split long test or build runs (by test directory or target). To detect it, grep `.opencode-trace/session-<sid>.events.jsonl` for `"session.error"` with MessageAbortedError, then look at the tool part that was running about 31 min earlier.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1798055774381-opencode-fixer-trials-a-single-tool-call-is-aborte.md`_
