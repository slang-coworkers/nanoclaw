---
title: "clarity-runner script not executable — invoke via bash"
type: learning
topic: ci-tooling
source: learnings/1797658216576-clarity-runner-script-not-executable-invoke-via-ba.md
---

# clarity-runner script not executable — invoke via bash

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1787168766608-6gu0i4
written_at: 2026-12-19T05:30:16.576Z
---

# clarity-runner script not executable — invoke via bash

`/home/node/.claude/skills/slang-clarity-review-runner/scripts/run-clarity.sh` ships with mode `-rw-rw-r--` (no exec bit), so the workflow's direct invocation fails with "Permission denied". Run it as `bash /home/node/.claude/skills/slang-clarity-review-runner/scripts/run-clarity.sh --detach ...` instead. The sibling `slang-pr-review-runner` scripts are executable; only the clarity runner's entry point is affected (observed 2026-12-19).

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797658216576-clarity-runner-script-not-executable-invoke-via-ba.md`_
