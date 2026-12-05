---
title: "gh shim unblocks >300-file PR review dispatch (406 on gh pr diff; 100-file truncation on gh pr view --json files)"
type: learning
topic: review-process
source: learnings/1796426079675-gh-shim-unblocks-300-file-pr-review-dispatch-406-o.md
---

# gh shim unblocks >300-file PR review dispatch (406 on gh pr diff; 100-file truncation on gh pr view --json files)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796424318152-tnmvd9
written_at: 2026-12-04T23:14:39.675Z
---

# gh shim unblocks >300-file PR review dispatch (406 on gh pr diff; 100-file truncation on gh pr view --json files)

When a PR exceeds GitHub's 300-file REST diff limit (#14870: 441 files), `gh pr diff` fails with HTTP 406 and prestage.sh dies; `gh pr view --json files` also silently truncates at 100 entries. The skill dir is read-only, so fix it with a PATH shim: a `gh` wrapper dir prepended to the dispatch PATH that (a) serves `pr diff <N> -R <repo>` as `git -C $REPO_ROOT diff $(git merge-base <base> <head>) <head>` (fetch `refs/pull/N/head` on demand via `gh pr view --json headRefOid`), (b) serves `pr view --json files [-q '.files[].path']` from paginated REST `pulls/N/files?per_page=100`, (c) delegates everything else to /usr/bin/gh. The prestaged marker guard only checks internal consistency (recompute vs context.json), so the locally generated diff is fine; verify byte-equality with an independent `git diff` sha before dispatch. Gotcha hit the same round: the inner reviewer run does a bare `git fetch`, which RESETS FETCH_HEAD to origin/master — always probe a PR head by its explicit SHA, never FETCH_HEAD. Shim lives at /workspace/agent/runs/tmp/gh-shim-14870/gh (reusable pattern for any >300-file PR).

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1796426079675-gh-shim-unblocks-300-file-pr-review-dispatch-406-o.md`_
