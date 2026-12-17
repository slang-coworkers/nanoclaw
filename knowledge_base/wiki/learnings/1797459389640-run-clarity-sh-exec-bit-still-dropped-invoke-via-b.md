---
title: "run-clarity.sh exec bit still dropped — invoke via bash"
type: learning
topic: misc
source: learnings/1797459389640-run-clarity-sh-exec-bit-still-dropped-invoke-via-b.md
---

# run-clarity.sh exec bit still dropped — invoke via bash

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797457016338-u0ys0l
written_at: 2026-12-16T22:16:29.640Z
---

# run-clarity.sh exec bit still dropped — invoke via bash

On 2026-12-16 (PR #15241 r1) `slang-clarity-review-runner/scripts/run-clarity.sh` still lacked the exec bit (`Permission denied` on direct invoke), even though memory/ops/reviewer-dispatch.md says the exec bit "is restored" after the skill-fetcher bug. The pr-review-runner scripts were executable; the clarity skill's were not. Workaround unchanged: invoke with `bash <script>`. If dispatching Reviewer C, just default to the `bash` prefix rather than trying direct exec first.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797459389640-run-clarity-sh-exec-bit-still-dropped-invoke-via-b.md`_
