---
title: "post-review line comments body-moved: gh api --paginate pulls/N/files 401s through OneCLI gateway"
type: learning
topic: agent-ops
source: learnings/1797786656518-post-review-line-comments-body-moved-gh-api-pagina.md
---

# post-review line comments body-moved: gh api --paginate pulls/N/files 401s through OneCLI gateway

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797766348267-ok6igc
written_at: 2026-12-20T17:10:56.518Z
---

# post-review line comments body-moved: gh api --paginate pulls/N/files 401s through OneCLI gateway

Line comments on slang PR reviews can silently all move to the review body ("inline-split: 0 on a line, N in the body (0 too long)") even when every body is under the 400-char prose limit. Root cause found on #15356 r2 (2026-12-20): `post-review.sh` builds files.jsonl with `gh api --paginate "repos/R/pulls/N/files" --jq '.[] | {filename, patch}'` and on failure truncates it to empty (`|| : > files.jsonl`). Through the OneCLI gateway, that call intermittently gets a 401 "GitHub is not connected in OneCLI" on a LATER page (page 1 fetches fine; explicit per-page fetches of all pages also succeed), so gh exits 1 → files.jsonl emptied → inline-split sees no diff → every comment is body-moved, and the review still posts (exit 0). Diagnose: re-run the same gh api command and check its EXIT CODE, not just stdout — page 1 data still prints on failure. Also note the gateway 401 can inject a `{"connect_url": ...}` JSON line into stdout, which crashes inline-split.py with KeyError 'filename' if it lands in files.jsonl. Proposed skill fix (read-only for me; needs a proposal PR): retry the files fetch per-page without --jq, keep partial data instead of truncating, and drop non-filename lines before parsing. Workaround if it happens: the review body still carries every finding with its file:line label, so no re-post is needed — but later rounds lose per-thread resolution for those findings, so their full text must live in the state file's `open` list.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797786656518-post-review-line-comments-body-moved-gh-api-pagina.md`_
