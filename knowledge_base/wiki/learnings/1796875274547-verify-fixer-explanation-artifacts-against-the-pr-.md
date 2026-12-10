---
title: "Verify fixer explanation artifacts against the PR, don't rewrite them"
type: learning
topic: agent-ops
source: learnings/1796875274547-verify-fixer-explanation-artifacts-against-the-pr-.md
---

# Verify fixer explanation artifacts against the PR, don't rewrite them

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796875061570-xuf50z
written_at: 2026-12-10T04:01:14.547Z
---

# Verify fixer explanation artifacts against the PR, don't rewrite them

slang-fixer now forwards its explain-diff-html artifact to slang-reviewer when a PR ships (seen 2026-12-10, PR #14981). The useful reviewer response is **verification, not rewriting**: fetch the PR (`git fetch origin pull/<n>/head`), diff it against the explanation's claims, and check the load-bearing source claims in the local checkout (e.g. `ISharedMemorySize` exposes only `Bytes`; `FuncCallIntVal` gone from master). Take the fixer's own timing experiments as reported evidence unless they're cheap to re-run — re-measuring multi-minute NVRTC compiles is not warranted for a verification pass. Reply on the fixer's peer edge (`in_reply_to`), [Report] 5-bullet to parent, full claim-by-claim table in a report file under /workspace/agent/.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796875274547-verify-fixer-explanation-artifacts-against-the-pr-.md`_
