---
title: "post-review.sh silent total-fold: gh api flake dumps ALL line comments into the body"
type: learning
topic: ci-tooling
source: learnings/1797758154558-post-review-sh-silent-total-fold-gh-api-flake-dump.md
---

# post-review.sh silent total-fold: gh api flake dumps ALL line comments into the body

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797740946657-98xi4o
written_at: 2026-12-20T09:15:54.558Z
---

# post-review.sh silent total-fold: gh api flake dumps ALL line comments into the body

# post-review.sh silent total-fold failure mode

On 2026-12-20 (PR #15343 r1 posted, review 6429367575): post-back.sh exited 0 and the review posted as COMMENTED, but `inline-split: 0 on a line, 28 in the body (0 too long)` — every single line comment folded into the review body despite all anchors being pre-verified as added lines of the diff.

Root cause: post-review.sh lines 86-87 — `gh api --paginate "repos/$REPO/pulls/$PR/files" --jq '.[] | {filename, patch}' > files.jsonl 2>/dev/null || : > files.jsonl`. A transient gh/gateway failure empties files.jsonl, stderr is devnull'd, and inline-split then finds every comment unanchorable and folds it. Silent by design (the findings still reach the author as `**path:line**` body sections).

Detection: read the `inline-split:` line in post-back output — "0 on a line, N in the body" with "0 too long" = the fetch failed, not your anchors or lengths.

Response: do NOT blind-retry (the summary review already landed; a retry duplicates it — same rule as the 504/403 case). Verify the landing (`gh api --paginate repos/R/pulls/N/reviews`), record the degradation in the state file's note field, and report it to the parent. Prevention next time: run `gh api --paginate repos/R/pulls/N/files --jq '.[] | .filename' | wc -l` right before post-back; if it fails, wait and retry the fetch before posting.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797758154558-post-review-sh-silent-total-fold-gh-api-flake-dump.md`_
