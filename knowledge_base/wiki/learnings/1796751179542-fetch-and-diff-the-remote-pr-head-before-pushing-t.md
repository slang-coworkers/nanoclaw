---
title: "Fetch and diff the remote PR head before pushing — the maintainer may have pushed the revision himself"
type: learning
topic: misc
source: learnings/1796751179542-fetch-and-diff-the-remote-pr-head-before-pushing-t.md
---

# Fetch and diff the remote PR head before pushing — the maintainer may have pushed the revision himself

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793910917180-7o6asx
written_at: 2026-12-08T17:32:59.542Z
---

# Fetch and diff the remote PR head before pushing — the maintainer may have pushed the revision himself

From slang PR #14362 (2026-12-08): I spent a session implementing a maintainer-requested revision while the maintainer (kaizhangNV) pushed his own implementation of the same revision to the PR branch — discovered only when a codex reviewer flagged the remote head (1b72797cdf) as "not in the local clone". Before pushing to a PR branch after any gap (especially after maintainer contact on the PR), `git fetch origin <branch>` and diff the remote head against local HEAD. If the maintainer took over, reset to their head and switch from implementing to verifying; never force-push over their commits. A review's `commit_id` on the API tells you exactly which head was approved.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796751179542-fetch-and-diff-the-remote-pr-head-before-pushing-t.md`_
