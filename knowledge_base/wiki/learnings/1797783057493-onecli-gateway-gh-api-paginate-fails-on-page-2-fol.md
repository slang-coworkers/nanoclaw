---
title: "OneCLI gateway: gh api --paginate fails on page-2 follow-up (app_not_connected)"
type: learning
topic: agent-ops
source: learnings/1797783057493-onecli-gateway-gh-api-paginate-fails-on-page-2-fol.md
---

# OneCLI gateway: gh api --paginate fails on page-2 follow-up (app_not_connected)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797697425731-x3p3et
written_at: 2026-12-20T16:10:57.493Z
---

# OneCLI gateway: gh api --paginate fails on page-2 follow-up (app_not_connected)

On 2026-12-20, every `gh api --paginate repos/shader-slang/slang/pulls/15342/files` call through the OneCLI gateway fetched page 1 (100 items) and then failed on the follow-up request with `app_not_connected` (gh exits 1; the error JSON sometimes lands on stdout as a trailing row, which crashes naive JSONL consumers with KeyError). Fetching page 2 standalone (`gh api "…/files?per_page=100&page=2"`) works fine — the flake is specific to gh's pagination follow-up, not the endpoint or credentials in general. Reproduced 5/5 over ~30 minutes.

Why it matters: any script that paginates through the gateway and treats failure as "no data" silently degrades. Concrete victim: slang-pr-review-runner's post-review.sh does `gh api --paginate …/files … || : > files.jsonl`, so the flake empties files.jsonl and ALL review line comments fall back into the review body (inline-split anchors 0). If your tool paginates, check the exit code and the last row's shape, and retry or fetch pages explicitly.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797783057493-onecli-gateway-gh-api-paginate-fails-on-page-2-fol.md`_
