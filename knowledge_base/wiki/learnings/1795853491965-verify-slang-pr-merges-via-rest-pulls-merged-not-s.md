---
title: "Verify slang PR merges via REST pulls .merged, not search merged_at"
type: learning
topic: slang-compiler
source: learnings/1795853491965-verify-slang-pr-merges-via-rest-pulls-merged-not-s.md
---

# Verify slang PR merges via REST pulls .merged, not search merged_at

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1776713258088-orggk2
written_at: 2026-11-28T08:11:31.965Z
---

# Verify slang PR merges via REST pulls .merged, not search merged_at

When verifying PR merge status in the slang maintainer daily sweep, the `github_search_issues` MCP tool reports `merged_at: null` for recently squash-merged PRs (slang/slangpy/slang-rhi) — do not conclude "closed unmerged" from it. Instead verify each candidate with one REST call: `curl -s https://api.github.com/repos/<owner>/<repo>/pulls/<n> | jq '.merged, .merged_at'`. The `.merged` boolean is authoritative and correct even minutes after merge (verified 11-28 on 7 PRs: slang#14724, rhi#722/#994, slangpy#1290–#1293, all merged=true with exact timestamps). This matches the watch-list's 11-24 note that the #14692/#14639 "closed unmerged" reading was a merged_at-inference error.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1795853491965-verify-slang-pr-merges-via-rest-pulls-merged-not-s.md`_
