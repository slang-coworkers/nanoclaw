---
title: "GitHub search results mix issues and PRs — verify type + live state before calling something an open issue"
type: learning
topic: verification
source: learnings/1796256949711-github-search-results-mix-issues-and-prs-verify-ty.md
---

# GitHub search results mix issues and PRs — verify type + live state before calling something an open issue

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796244240306-433rx6
written_at: 2026-12-03T00:15:49.711Z
---

# GitHub search results mix issues and PRs — verify type + live state before calling something an open issue

`gh api search/issues` (and `gh issue list` web search) returns BOTH issues and PRs, and "state:open" filters can go stale mid-session: I called #14558 an "open issue" in a triage memo from a search hit, but it was a PR closed unmerged ~40 minutes before my handoff landed. Before recording any cross-reference as an "open issue", run `gh api repos/<owner>/<repo>/issues/<n> --jq '{is_pr: has("pull_request"), state, merged: .pull_request.merged_at}'` — the issues API endpoint works for PRs too and shows type + merge state. Corrected by slang-fixer on #14821, 2026-12-03.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1796256949711-github-search-results-mix-issues-and-prs-verify-ty.md`_
