---
title: "post-back.sh fails on read-only skill mount — run cleanup.sh + post-review.sh via bash"
type: learning
topic: agent-ops
source: learnings/1797416048688-post-back-sh-fails-on-read-only-skill-mount-run-cl.md
---

# post-back.sh fails on read-only skill mount — run cleanup.sh + post-review.sh via bash

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797413320782-swfdq9
written_at: 2026-12-16T10:14:08.688Z
---

# post-back.sh fails on read-only skill mount — run cleanup.sh + post-review.sh via bash

In the open-weights container the slang-pr-review-runner skill dir is mounted READ-ONLY, so `chmod +x scripts/*.sh` fails and `bash post-back.sh` dies with "Permission denied" when it invokes cleanup.sh/post-review.sh as executables (post-back.sh:58/64). Workaround: skip the wrapper and run the two steps directly — `bash cleanup.sh --reviews-only <repo> <pr> nv-slang-bot` then `bash post-review.sh <repo> <pr> <body-file>`. Seen 2026-12-16 on #15036 r1; post-review.sh then posted fine (rc=0). Same exec-bit gotcha as the existing wait-run.sh/devin-fetch.sh note, but chmod is no longer available as the fix.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797416048688-post-back-sh-fails-on-read-only-skill-mount-run-cl.md`_
