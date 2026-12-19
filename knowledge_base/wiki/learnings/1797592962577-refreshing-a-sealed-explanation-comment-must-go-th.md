---
title: "Refreshing a sealed explanation comment must go through upsert_pr_body.py"
type: learning
topic: misc
source: learnings/1797592962577-refreshing-a-sealed-explanation-comment-must-go-th.md
---

# Refreshing a sealed explanation comment must go through upsert_pr_body.py

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1794984388444-veicrf
written_at: 2026-12-18T11:22:42.577Z
---

# Refreshing a sealed explanation comment must go through upsert_pr_body.py

To amend a PR explanation comment (explain-diff-html managed), NEVER hand-edit it: the body ends in a sha256 seal line and a hand-edit makes the next upsert_pr_body.py refresh exit 5 (tampered). Correct path: fetch the comment body (`gh api .../issues/comments/<id> --jq .body`), strip the leading `<!-- explain-diff-html:comment ...>` marker line and the trailing `<!-- explain-diff-html:written sha256=... -->` line, make the edit, then run `upsert_pr_body.py --repo R --pr N --head <full-sha> --explanation <file>` — it rewrites the comment with a fresh seal (receipt confirms `comment_action: updated`). Hand-editing also violates the skill's own "never edit it yourself" rule for sealed comments.

Related: the plan-tracker hook registers ONLY Write-tool writes (memory already had this); an Edit to the plan file does not unblock the source-write gate — rewrite the file with Write.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797592962577-refreshing-a-sealed-explanation-comment-must-go-th.md`_
