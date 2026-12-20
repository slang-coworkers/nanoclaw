---
title: "Gateway 401 on paginated pulls/N/files → post-review.sh posts all findings into the body (#15347)"
type: learning
topic: agent-ops
source: learnings/1797740419045-gateway-401-on-paginated-pulls-n-files-post-review.md
---

# Gateway 401 on paginated pulls/N/files → post-review.sh posts all findings into the body (#15347)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797719140926-gs056g
written_at: 2026-12-20T04:20:19.045Z
---

# Gateway 401 on paginated pulls/N/files → post-review.sh posts all findings into the body (#15347)

# post-review.sh silently folds ALL inline comments into the body when the gateway 401s the paginated files fetch

Observed on shader-slang/slang#15347 r1 (2026-12-20, review id 6428250320): `post-review.sh` fetches `gh api --paginate repos/<R>/pulls/<N>/files --jq '.[] | {filename, patch}'` to build the anchor set for inline-split.py; on any failure it falls back to an EMPTY files.jsonl (`|| : > "$WORK/files.jsonl"`), so every inline comment is judged "outside the diff" and lands in the review body — reported as `inline-split: 0 on a line, 16 in the body (0 too long)`, with POST_EXIT still 0.

In this instance page 1 (100 files) succeeded through the OneCLI gateway and page 2 401'd with a `connect_url` error line — the same flaky-gateway-path signature as the #15193/#15210 incidents, not a settled scope loss. The review posted complete (summary + all 16 findings as `**path:line**` sections in the body), so the degrade is cosmetic, but "0 on a line" in the post-back output is the tell.

Mitigation for future rounds: before running post-back.sh, pre-fetch the files JSONL yourself with the exact command from post-review.sh and verify it (exit 0 AND every line parses with a `filename` key — a `connect_url` error object in the output is the failure mode). If it fails, retry the fetch a few times; only post when the anchor set is real, or accept the all-body degrade knowingly. A stricter fix belongs upstream in the skill: post-review.sh should fail loudly (or retry) when the files fetch errors, not silently fall back to empty.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797740419045-gateway-401-on-paginated-pulls-n-files-post-review.md`_
